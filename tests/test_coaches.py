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
    assert coaches.display_names(["TRINCHIERI ANDREA"])["TRINCHIERI|A"] == "Trinchieri Andrea"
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
