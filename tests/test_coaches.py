import json

import coaches
import fetch_coaches


def test_coach_key_variants():
    assert coaches.coach_key("OBRADOVIC, ZELIMIR") == coaches.coach_key("OBRADOVIC, ZELJKO") == "OBRADOVIC|Z"
    assert coaches.coach_key("OBRADOVIC, SASA") == "OBRADOVIC|S"
    assert coaches.coach_key("TRINCHIERI ANDREA") == coaches.coach_key("TRINCHIERI, ANDREA") == "TRINCHIERI|A"
    assert coaches.coach_key("PASCUAL VIVES XAVIER") == coaches.coach_key("PASCUAL, XAVI") == "PASCUAL|X"
    assert coaches.coach_key("") is None
    assert coaches.coach_key("  ") is None
    assert coaches.coach_key(None) is None


def test_display_names():
    out = coaches.display_names(["OBRADOVIC, ZELJKO", "OBRADOVIC, ZELJKO", "OBRADOVIC, ZELIMIR"])
    assert out["OBRADOVIC|Z"] == "Zeljko Obradovic"
    assert coaches.display_names(["TRINCHIERI ANDREA"])["TRINCHIERI|A"] == "Andrea Trinchieri"
    assert coaches.display_names(["PASCUAL VIVES XAVIER"])["PASCUAL|X"] == "Xavi Pascual"
    assert coaches.display_names(["PASHUTIN EVGENY", "EVGENY PASHUTIN"])["PASHUTIN|E"] == "Evgeny Pashutin"
    assert coaches.display_names(["", "  "]) == {}


def test_load_season(tmp_path):
    assert coaches.load_season(2015, str(tmp_path)) == {}
    (tmp_path / "coaches_2015.json").write_text(json.dumps({"7": {"a": "X", "b": "Y", "ca": "", "cb": ""}}))
    assert list(coaches.load_season(2015, str(tmp_path))) == [7]


def test_coach_for():
    g = {"a": "OLY", "b": "PAN", "ca": "BARTZOKAS, GEORGIOS", "cb": ""}
    assert coaches.coach_for(g, "PAN") is None
    assert coaches.coach_for(g, "OLY") == "BARTZOKAS, GEORGIOS"
    assert coaches.coach_for(g, "BAR") is None


class _Resp:
    def __init__(self, d):
        self.d = d

    def raise_for_status(self):
        pass

    def json(self):
        return self.d


class _Session:
    def __init__(self):
        self.calls = []

    def get(self, url, timeout=None):
        self.calls.append(url)
        return _Resp({"CodeTeamA": "OLY", "CodeTeamB": "PAN", "CoachA": "A, B", "CoachB": ""})


def test_fetch_season_incremental(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch_coaches, "pbp_gamecodes", lambda s: [1, 2])
    monkeypatch.setattr(fetch_coaches, "PAUSE", 0)
    sess = _Session()
    assert fetch_coaches.fetch_season(2020, str(tmp_path), session=sess) == 2
    data = json.loads((tmp_path / "coaches_2020.json").read_text())
    assert data["1"] == {"a": "OLY", "b": "PAN", "ca": "A, B", "cb": ""}
    assert fetch_coaches.fetch_season(2020, str(tmp_path), session=sess) == 0
    assert len(sess.calls) == 2
    assert "gamecode=1" in sess.calls[0] and "seasoncode=E2020" in sess.calls[0]


def test_old_season_skipped(tmp_path):
    assert fetch_coaches.fetch_season(coaches.COACH_FIRST_SEASON - 1, str(tmp_path), session=_Session()) == 0


def test_key_map_both_name_orders():
    assert coaches.key_map(["MRSIC, VELJKO", "VELJKO MRSIC"]) == {"MRSIC, VELJKO": "MRSIC|V", "VELJKO MRSIC": "MRSIC|V"}
    km = coaches.key_map(["PASCUAL VIVES, XAVIER", "PASCUAL VIVES XAVIER", "XAVIER PASCUAL VIVES"])
    assert set(km.values()) == {"PASCUAL|X"} and len(km) == 3
    assert coaches.key_map(["TRINCHIERI ANDREA"]) == {"TRINCHIERI ANDREA": "TRINCHIERI|A"}
    km = coaches.key_map(["OBRADOVIC, SASA", "OBRADOVIC, ZELJKO"])
    assert km["OBRADOVIC, SASA"] == "OBRADOVIC|S" and km["OBRADOVIC, ZELJKO"] == "OBRADOVIC|Z"


def test_display_names_groups_by_key_map():
    assert coaches.display_names(["MRSIC, VELJKO", "VELJKO MRSIC", "VELJKO MRSIC"]) == {"MRSIC|V": "Veljko Mrsic"}


def test_key_map_surname_then_first_given_name():
    km = coaches.key_map(["BLATT, DAVID MICHAEL", "BLATT DAVID MICHAEL", "HALIL ERGIN ATAMAN", "ATAMAN, HALIL ERGIN"])
    assert km["BLATT DAVID MICHAEL"] == "BLATT|D" and km["HALIL ERGIN ATAMAN"] == "ATAMAN|H"
    assert coaches.key_map(["PASCUAL VIVES XAVIER"]) == {"PASCUAL VIVES XAVIER": "PASCUAL|X"}


def recs(*rows):
    """(season, team, raw, games)"""
    return [(s, t, r) for s, t, r, n in rows for _ in range(n)]


def test_resolve_merges_same_team_season_spellings():
    keys, names, merges = coaches.resolve(recs(
        (2016, "GAL", "ATAMAN, ERGIN", 16), (2016, "GAL", "ATAMAN, HALIL ERGIN", 11),
        (2016, "GAL", "HALIL ERGIN ATAMAN", 1),
        (2016, "BAM", "TRINCHIERI, ANDREA", 13), (2016, "BAM", "TRINCHERIE ANDREA", 1),
        (2015, "BAM", "TINCHIERI ANDREA", 1), (2015, "BAM", "TRINCHIERI ANDREA", 10),
        (2015, "KHI", "IVANOVIC, DUSKO", 2), (2015, "KHI", "IVANOV DUSKO", 1),
        (2016, "PAN", "PASCUAL VIVES, XAVIER", 25), (2016, "PAN", "PASCUAL, VIVES XAVIER", 1)))
    assert {keys[r] for r in ("ATAMAN, ERGIN", "ATAMAN, HALIL ERGIN", "HALIL ERGIN ATAMAN")} == {"ATAMAN|E"}
    assert {keys[r] for r in ("TRINCHIERI, ANDREA", "TRINCHERIE ANDREA", "TINCHIERI ANDREA")} == {"TRINCHIERI|A"}
    assert keys["IVANOV DUSKO"] == "IVANOVIC|D"
    assert keys["PASCUAL, VIVES XAVIER"] == "PASCUAL|X"
    assert names["ATAMAN|E"] == "Ergin Ataman" and names["PASCUAL|X"] == "Xavi Pascual"
    assert ("ATAMAN|H", "ATAMAN|E", [(2016, "GAL")]) in merges
    assert len(merges) == 5


def test_resolve_keeps_two_coaches_of_one_team_apart():
    keys, names, merges = coaches.resolve(recs(
        (2016, "PAN", "PASCUAL VIVES, XAVIER", 25), (2016, "PAN", "PEDOULAKIS, ARGYRIOS", 1),
        (2016, "PAN", "VOVORAS, GEORGIOS", 1), (2016, "TEL", "HADAR, RAMI", 5), (2016, "TEL", "LUBIN, LIOR", 2)))
    assert merges == []
    assert len(set(keys.values())) == 5


def test_resolve_needs_the_same_team_season():
    # a typo seen only with another team or season is not merged by rule (the report lists it instead)
    keys, _, merges = coaches.resolve(recs((2015, "BAM", "TRINCHIERI, ANDREA", 5), (2016, "BAM", "TRINCHERI, ANDREA", 1),
                                           (2016, "IST", "IVKOVIC, DUSAN", 3), (2016, "KHI", "IVANOVIC, DUSKO", 3)))
    assert merges == [] and keys["TRINCHERI, ANDREA"] == "TRINCHERI|A"
    lines = coaches.coach_report(recs((2016, "IST", "IVKOVIC, DUSAN", 3), (2016, "KHI", "IVANOVIC, DUSKO", 3)))
    assert any("IVANOVIC|D" in ln and "IVKOVIC|D" in ln for ln in lines)


def test_aliases_join_swapped_names(monkeypatch):
    keys, names, _ = coaches.resolve(recs((2015, "ULK", "OBRADOVIC, ZELIMIR", 15), (2015, "ULK", "ZELIMIR, OBRADOVIC", 1),
                                          (2015, "ULK", "ZELIMIR OBRADOVIC", 2), (2015, "LMG", "HERVE PHILIPPE", 1),
                                          (2015, "LMG", "PHILIPPE HERVE", 1)))
    assert {keys["ZELIMIR, OBRADOVIC"], keys["ZELIMIR OBRADOVIC"], keys["OBRADOVIC, ZELIMIR"]} == {"OBRADOVIC|Z"}
    assert keys["PHILIPPE HERVE"] == keys["HERVE PHILIPPE"] == "HERVE|P"
    assert names["HERVE|P"] == "Philippe Herve" and names["OBRADOVIC|Z"] == "Zeljko Obradovic"
    monkeypatch.setattr(coaches, "ALIASES", {"SMITH, JOHN": "SMYTHE|J"})
    monkeypatch.setattr(coaches, "DISPLAY_NAMES", {"SMYTHE|J": "Jack Smythe"})
    keys, names, _ = coaches.resolve(recs((2020, "AAA", "SMITH, JOHN", 1), (2021, "BBB", "SMYTHE, JOHN", 4)))
    assert keys["SMITH, JOHN"] == "SMYTHE|J" and names == {"SMYTHE|J": "Jack Smythe"}


def test_same_coach_rule():
    assert coaches.same_coach("SFAIROPOULUS|I", "SFAIROPOULOS|I")
    assert coaches.same_coach("CALVINI|M", "CALVANI|M")
    assert not coaches.same_coach("HADAR|R", "LUBIN|L")
    assert not coaches.same_coach("PESIC|S", "PASKO|S")      # short names need edit distance 1
    assert coaches.levenshtein("TRINCHERIE", "TRINCHIERI") == 2


class _NamedSession(_Session):
    def __init__(self, coach_b):
        super().__init__()
        self.coach_b = coach_b

    def get(self, url, timeout=None):
        self.calls.append(url)
        return _Resp({"CodeTeamA": "OLY", "CodeTeamB": "PAN", "CoachA": "", "CoachB": self.coach_b})


def test_current_season_refetches_blank_names(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch_coaches, "pbp_gamecodes", lambda s: [1, 2])
    monkeypatch.setattr(fetch_coaches, "PAUSE", 0)
    monkeypatch.setattr(fetch_coaches, "CURRENT_SEASON", 2020)
    cached = {"1": {"a": "OLY", "b": "PAN", "ca": "", "cb": ""}, "2": {"a": "OLY", "b": "PAN", "ca": "X, Y", "cb": ""}}
    for season in (2019, 2020):
        (tmp_path / f"coaches_{season}.json").write_text(json.dumps(cached))
    past = _NamedSession("ATAMAN, ERGIN")
    assert fetch_coaches.fetch_season(2019, str(tmp_path), session=past) == 0 and past.calls == []
    cur = _NamedSession("ATAMAN, ERGIN")
    assert fetch_coaches.fetch_season(2020, str(tmp_path), session=cur) == 1
    assert len(cur.calls) == 1 and "gamecode=1" in cur.calls[0]
    data = json.loads((tmp_path / "coaches_2020.json").read_text())
    assert data["1"]["cb"] == "ATAMAN, ERGIN" and data["2"]["ca"] == "X, Y"


def test_no_merge_keeps_reviewed_pairs_apart(monkeypatch):
    rows = recs((2022, "RED", "JOVANOVIC, VLADIMIR", 7), (2022, "RED", "IVANOVIC, DUSKO", 20))
    keys, names, merges = coaches.resolve(rows)
    assert keys["JOVANOVIC, VLADIMIR"] == "JOVANOVIC|V" and keys["IVANOVIC, DUSKO"] == "IVANOVIC|D"
    assert merges == [] and names["JOVANOVIC|V"] == "Vladimir Jovanovic"
    # blocked through a third key too: neither may reach the other's group
    monkeypatch.setattr(coaches, "NO_MERGE", {frozenset({"IVANOV|D", "IVANOVIC|D"})})
    keys, _, merges = coaches.resolve(recs((2015, "KHI", "IVANOVIC, DUSKO", 2), (2015, "KHI", "IVANOV DUSKO", 1),
                                           (2015, "KHI", "IVANOVC, DUSKO", 1)))
    assert keys["IVANOV DUSKO"] != keys["IVANOVIC, DUSKO"]
    monkeypatch.setattr(coaches, "NO_MERGE", set())
    keys, _, _ = coaches.resolve(rows)
    assert keys["JOVANOVIC, VLADIMIR"] == "IVANOVIC|D"     # what the rule alone would do


def test_round3_aliases_and_display_names():
    keys, names, _ = coaches.resolve(recs(
        (2016, "BAS", "ALONSO, ALFONSO", 30), (2017, "BAR", "ALONSO, SITO", 21), (2020, "MAD", "JESUS, MATEO", 1),
        (2021, "MAD", "MATEO, CHUS", 30), (2023, "PAN", "PITINO, RICHARD ANDREW", 30), (2020, "ASV", "PARKER, TJ", 30),
        (2018, "DAR", "ERNAK, BURAK SELCUK", 20), (2022, "IST", "CAKI, AHMET ARIF", 10),
        (2021, "ULK", "DJORDJEVIC, ALEKSANDAR", 10), (2021, "ULK", "DJORDJEVIC, SASA", 20)))
    assert keys["ALONSO, ALFONSO"] == keys["ALONSO, SITO"] == "ALONSO|S"
    assert keys["JESUS, MATEO"] == keys["MATEO, CHUS"] == "MATEO|C"
    assert {names[k] for k in ("PITINO|R", "PARKER|T", "ERNAK|B", "ALONSO|S", "CAKI|A", "DJORDJEVIC|S")} == {
        "Rick Pitino", "TJ Parker", "Selcuk Ernak", "Sito Alonso", "Ahmet Caki", "Sasa Djordjevic"}
