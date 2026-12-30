"""Clubs page: shell, addresses, sections, and the data its links rely on."""
import json
import re
from pathlib import Path

import season_config
import team_highs

from tests import project_docs

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
CLUBS = DOCS / "data" / "clubs"


def _read(p):
    return p.read_text(encoding="utf-8")


def _clubs():
    return [json.loads(_read(p)) for p in sorted(CLUBS.glob("[A-Z][A-Z][A-Z].json"))]


def test_page_shell_and_scripts_in_order():
    html = _read(DOCS / "clubs.html")
    order = ["names.js", "nav.js", "constants.js", "team-logos.js", "player-links.js", "scroll-hint.js", "error-state.js",
             "rotation-heat-core.js", "rotation-heat.js", "season-links.js", "clubs-core.js", "club-ui.js", "clubs.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)
    assert 'id="last-updated"' in html
    for tag in ('name="description"', 'property="og:title"', 'property="og:description"', 'property="og:image"', 'property="og:type"'):
        assert tag in html, tag


def test_nav_has_clubs_second_in_the_teams_group():
    js = _read(DOCS / "nav.js")
    teams = js[js.index("label: 'Teams'"):js.index("label: 'Players'")]
    assert re.findall(r"href: '([^']+)'", teams)[:2] == ["team.html", "clubs.html"]


def test_page_handles_bad_addresses_and_failures():
    js = _read(DOCS / "clubs.js")
    assert "ErrorState.loadFailed()" in js
    assert "showUnknownClub()" in js and "showUnknownSeason(" in js
    assert "await renderSeason(" in js      # a failed season file must reach the error box


def test_page_uses_the_shared_helpers():
    js, ui = _read(DOCS / "clubs.js"), _read(DOCS / "club-ui.js")
    for text in ("TeamLogos.html(", "PlayerNames.escape(", "about.html#clubs", "window.ClubUI"):
        assert text in ui, text
    for text in ("= ClubUI;", "PlayerLinks.link(", "PlayerNames.", "teamInk(", "teamName(", "ClubsCore", "document.title", "RATING_NOTE"):
        assert text in js, text
    assert "TeamLogos.html(" not in js      # logos come from the shared helper


def test_club_sections_in_the_agreed_order():
    js = _read(DOCS / "clubs.js")
    body = js[js.index("function showClub("):]
    calls = ["tilesHtml(", "storyCard(", "bestCard(", "seasonsCard(", "leadersCard(", "recordsCard(", "coachesCard("]
    pos = [body.index(c) for c in calls]
    assert pos == sorted(pos)


def test_phone_controls_are_44px_and_tables_scroll_inside():
    html, js = _read(DOCS / "club-ui.css"), _read(DOCS / "clubs.js")
    for sel in (r"\.cl-btn", r"\.cl-tab", r"\.cl-back"):
        assert re.search(sel + r"\s*\{[^}]*min-height: 44px", html), sel
    assert js.count("data-sticky-cols") >= 1 and 'class="scroll-x"' in js


def _phone_css():
    html = _read(DOCS / "clubs.html")
    return html[html.index("@media (max-width: 640px)"):]


def test_phone_details_of_the_club_page():
    phone = _phone_css()
    assert re.search(r"\.cl-tabs \{[^}]*flex-wrap: wrap", _read(DOCS / "club-ui.css"))
    # one line instead of a stack of coaches
    assert re.search(r"\.cl-coach-all \{ display: none", phone) and re.search(r"\.cl-coach-main \{ display: inline", phone)
    # the player's tap area ends where the link to the game begins
    assert re.search(r"\.cl-rec \.player-link::after \{ inset: -\d+px -6px 0; \}", phone)


def test_season_picker_of_the_rotation_card_is_44px_on_phones():
    css = _read(DOCS / "style.css")
    assert re.search(r"@media \(max-width: 600px\) \{[^@]*select\.rh-season \{[^}]*min-height:\s*44px", css)


def test_every_record_of_a_completed_season_has_a_replay():
    """The page links each record to Replay without asking whether the file exists."""
    missing = []
    for club in _clubs():
        rec = club["records"]
        games = [rec[k] for k in ("biggest_win", "biggest_loss", "fewest_allowed")] + list(rec["players"].values())
        games += [g for venue in rec["team_games"].values() for g in venue.values()]
        for g in games:
            if g and g["season"] in season_config.COMPLETED_SEASONS and not (DOCS / "data" / str(g["season"]) / f"{g['gamecode']}.json").exists():
                missing.append((club["code"], g["season"], g["gamecode"]))
    assert missing == []


def test_the_best_team_games_are_the_top_of_the_finder_files():
    """Against the finished seasons: the season being played can have a newer Finder file than the club files."""
    finished = team_highs.club_bests(
        [r for r in team_highs.load(str(DOCS / "data")) if r["season"] != season_config.CURRENT_SEASON])
    files = {c["code"]: c["records"]["team_games"] for c in _clubs()}
    assert set(finished) <= set(files)
    for code, venues in files.items():
        for venue in team_highs.VENUES:
            listed, older = venues.get(venue, {}), finished.get(code, {}).get(venue, {})
            assert set(older) <= set(listed), (code, venue)
            for key, best in listed.items():
                top = older.get(key)
                if best["season"] == season_config.CURRENT_SEASON:
                    assert top is None or best["v"] > top["v"], (code, venue, key)
                else:
                    assert {**best, "n": top["n"]} == top and best["n"] >= top["n"], (code, venue, key)


def test_every_club_has_a_name_and_a_logo():
    block = _read(DOCS / "constants.js").split("const TEAM_NAMES", 1)[1].split("};", 1)[0]
    known = set(re.findall(r"\b([A-Z]{3}):\s*['\"]", block))
    codes = {c["c"] for c in json.loads(_read(CLUBS / "index.json"))["clubs"]}
    assert codes - known == set()
    missing = sorted(c for c in codes if not (DOCS / "logos" / "64" / f"{c}.png").exists())
    assert missing == ["ANB", "DHE", "FCP", "GKI", "IRA", "LEV", "LUL", "PBR", "RAA", "SMR", "UKS"]     # their codes are shown


def test_opponent_column_is_as_wide_as_its_longest_word():
    """A max-width let single long words run over the next column on phones."""
    css = re.search(r"\.cl-games td\.opp \{([^}]*)\}", _phone_css()).group(1)
    assert "white-space: normal" in css and "max-width" not in css


# ── Links to the club pages ──────────────────────────────────────────────────

def _pages():
    """{club: seasons with a page} from the files on disk."""
    return {p.name: {int(f.stem) for f in p.glob("*.json")} for p in CLUBS.iterdir() if p.is_dir()}


def test_club_index_and_season_files_agree():
    """club-links.js links a season between a club's first and last one."""
    pages = _pages()
    clubs = json.loads(_read(CLUBS / "index.json"))["clubs"]
    assert {c["c"] for c in clubs} == set(pages) == {p.stem for p in CLUBS.glob("[A-Z][A-Z][A-Z].json")}
    for c in clubs:
        assert (min(pages[c["c"]]), max(pages[c["c"]]), len(pages[c["c"]])) == (c["f"], c["l"], c["n"]), c["c"]


def test_every_season_the_other_pages_link_exists():
    """The index does not say which seasons a club missed, so the rows that get a link must not name one."""
    pages, linked = _pages(), set()
    for p in (DOCS / "data" / "careers").glob("*.json"):
        for s in json.loads(_read(p))["seasons"]:
            linked |= {("career", t, int(s["season_code"][1:])) for t in re.split("[;/]", s["team_code"])}
    for p in (DOCS / "data" / "coaches").glob("*.json"):
        if p.stem != "index":
            linked |= {("coach", s["team"], s["season"]) for s in json.loads(_read(p))["seasons"]}
    for p in (DOCS / "data" / "series").glob("[0-9]*.json"):
        d = json.loads(_read(p))
        linked |= {("series", e[side]["team"], d["season"]) for e in d["series"].values() for side in ("high_seed", "low_seed") if e.get(side)}
    assert {kind for kind, _, _ in linked} == {"career", "coach", "series"}
    # a current season the club has not played yet ends after `l`, so it gets no link
    assert [x for x in sorted(linked) if x[2] in season_config.COMPLETED_SEASONS and x[2] not in pages.get(x[1], ())] == []


def test_pages_load_the_link_helper_before_they_use_it():
    users = set()
    for page in sorted(DOCS.glob("*.html")):
        srcs = re.findall(r'<script\s+src="([^"/:?]+\.js)"', _read(page))
        for i, src in enumerate(srcs):
            if src != "club-links.js" and (DOCS / src).exists() and "ClubLinks" in _read(DOCS / src):
                assert "club-links.js" in srcs[:i], f"{page.name}: {src}"
                users.add(page.name)
    assert {"team.html", "player.html", "coaches.html", "series.html"} <= users


def test_search_has_club_names_on_every_page():
    """nav.js takes the names of former clubs from constants.js."""
    for page in sorted(DOCS.glob("*.html")):
        html = _read(page)
        if 'src="nav.js"' in html:
            assert 'src="constants.js"' in html, page.name


# ── Documentation ────────────────────────────────────────────────────────────

def _about(section):
    html = _read(DOCS / "about.html")
    sec = html[html.index(f'id="{section}"'):]
    return html, sec[:sec.index("about-back")]


def _names():
    block = _read(DOCS / "constants.js").split("const TEAM_NAMES", 1)[1].split("};", 1)[0]
    return dict(re.findall(r"\b([A-Z]{3}):\s*'([^']+)'", block))


def test_about_has_the_clubs_entry_and_section():
    html, sec = _about("clubs")
    assert 'href="#clubs"' in html
    entry = next(line for line in html.splitlines() if ">Clubs</span>" in line)
    assert 'href="clubs.html"' in entry and 'href="#clubs"' in entry
    assert "former clubs" in next(line for line in html.splitlines() if "Menus &amp; Search" in line)
    for text in ("Rating", "home court", "Best seasons", "2019-20", "2021-22", "Coaches", "Careers", "Player totals", "since 1991-92", "Wikipedia"):
        assert text in sec, text
    assert not re.search(rf"\b{season_config.CURRENT_SEASON}\b|{season_config.season_label(season_config.CURRENT_SEASON)}", sec)


def test_about_facts_match_the_code():
    import clubs
    import club_history
    _, sec = _about("clubs")
    names = _names()
    (void_season, expelled), = clubs.VOID.items()
    for code in expelled:
        assert names[code] in sec, code
    assert season_config.season_label(void_season) in sec
    assert season_config.season_label(clubs.STOPPED) in sec
    ((season, team), wins), = clubs.PENALTIES.items()
    row = next(r for r in json.loads(_read(CLUBS / f"{team}.json"))["seasons"] if r["season"] == season)
    table = json.loads(_read(ROOT / "data_cache" / "final_standings.json"))[str(season)]["RS"]
    official = next(r for r in table if r["code"] == team)
    assert (official["w"], official["l"]) == (row["w"] - wins, row["l"])
    assert f"{row['w']}&ndash;{row['l']}" in sec and f"{official['w']}&ndash;{official['l']}" in sec
    assert names[team] in sec and season_config.season_label(season) in sec
    assert "nobody, or the same coach for both teams" in sec      # both leave a game without a coach (coaches.py)
    assert f"{['', 'one', 'two', 'three', 'four'][clubs.MIN_RANKED]} or more" in sec
    # the same split of the sources as in club_history.py
    assert "2000-01 to 2006-07" in club_history.__doc__ and "Wikipedia" in club_history.__doc__
    # About counts FIBA's titles from the games too
    assert "1991-92 to 2006-07" in sec and club_history.NOTES[("TEL", 2000)] in sec


def test_claude_md_documents_the_clubs():
    md = project_docs.read_all()
    for text in ("clubs.html", "build_clubs.py", "docs/data/clubs/", "final_standings.json", "clubs.VOID", "clubs.PENALTIES", "club_history.py", "WRONG_LIVE",
                 "club-links.js"):
        assert text in md, text
    rollover = _read(project_docs.REFERENCE / "season-rollover.md")
    assert "fetch_final_standings.py" in rollover
