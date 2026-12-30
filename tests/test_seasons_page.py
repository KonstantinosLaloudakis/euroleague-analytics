"""Seasons page: shell, menu, shared pieces, phone rules and the data its links rely on."""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"


def _read(p):
    return p.read_text(encoding="utf-8")


def test_page_shell_and_scripts_in_order():
    html = _read(DOCS / "seasons.html")
    order = ["names.js", "nav.js", "constants.js", "team-logos.js", "player-links.js", "club-links.js", "scroll-hint.js",
             "error-state.js", "clubs-core.js", "club-ui.js", "seasons-core.js", "seasons.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)
    assert html.index('href="style.css"') < html.index('href="club-ui.css"') < html.index("<style>")
    assert 'id="last-updated"' in html
    for tag in ('name="description"', 'property="og:title"', 'property="og:description"', 'property="og:image"', 'property="og:type"'):
        assert tag in html, tag


def test_nav_has_seasons_first_in_history():
    js = _read(DOCS / "nav.js")
    history = js[js.index("label: 'History'"):js.index("const NAV_ABOUT")]
    assert re.findall(r"href: '([^']+)'", history)[0] == "seasons.html"


def test_both_pages_take_the_shared_pieces_from_one_place():
    ui = _read(DOCS / "club-ui.js")
    for name in ("const SHAPES", "function finishHtml", "const storyList", "const table", "const topRow", "function bindTabs"):
        assert name in ui, name
        for page in ("clubs.js", "seasons.js"):
            assert name not in _read(DOCS / page), f"{page}: {name}"
    css = _read(DOCS / "club-ui.css")
    for page in ("clubs.html", "seasons.html"):
        html = _read(DOCS / page)
        assert 'href="club-ui.css"' in html
        for rule in (".cl-card {", ".cl-table {", ".cl-tab {", ".cl-story {"):
            assert rule in css and not re.search(r"^\s*" + re.escape(rule), html, re.M), f"{page}: {rule}"   # a rule of its own


def test_phone_rules_of_the_season_page():
    html = _read(DOCS / "seasons.html")
    phone = html[html.index("@media (max-width: 640px)"):]
    # names in running tables wrap instead of running into the next column, and links can be tapped
    assert re.search(r"\.sn-stand td\.team[^{]*\{[^}]*white-space: normal", phone)
    assert re.search(r"\.sn-page td \.player-link[^{]*\{[^}]*min-height: 44px", phone)
    assert "max-width" not in re.search(r"\.sn-stand td\.team[^{]*\{([^}]*)\}", phone).group(1)


def test_every_team_of_a_season_has_a_name_a_logo_and_a_club_season():
    block = _read(DOCS / "constants.js").split("const TEAM_NAMES", 1)[1].split("};", 1)[0]
    known = set(re.findall(r"\b([A-Z]{3}):\s*['\"]", block))
    clubs = DOCS / "data" / "clubs"
    for path in sorted((DOCS / "data" / "season_pages").glob("[0-9]*.json")):
        d = json.loads(_read(path))
        for code in [r["code"] for r in d["ratings"] + d["standings"]["expelled"]]:
            # some old clubs have no logo: their code is shown instead
            assert code in known and (code in ("ANB", "DHE", "FCP", "GKI", "IRA", "LEV", "LUL", "PBR", "RAA", "SMR", "UKS") or (DOCS / "logos" / "64" / f"{code}.png").exists()), code
            assert (clubs / code / f"{path.stem.rstrip('s')}.json").exists(), (code, path.stem)


def test_the_finish_under_a_team_name_is_hidden_beside_its_own_column():
    """`.cl-table small` shows as a block, so the rule that hides it elsewhere has to outrank that."""
    html = _read(DOCS / "seasons.html")
    wide = html[html.index("<style>"):html.index("@media (max-width: 640px)")]
    assert re.search(r"\.sn-stand \.sn-under \{ display: none", wide)


def test_group_tables_side_by_side_on_wide_screens_only():
    html = _read(DOCS / "seasons.html")
    wide = html[html.index("@media (min-width: 900px)"):html.index("@media (max-width: 640px)")]
    assert re.search(r"\.sn-blocks\.two\s*\{[^}]*grid-template-columns: repeat\(2, minmax\(0, 1fr\)\)", wide)
    # half a card has no room for a finish column: the finish goes under the name, names wrap
    assert re.search(r"\.sn-blocks\.two \.sn-under\s*\{ display: block", wide)
    assert re.search(r"\.sn-blocks\.two td\.team\s*\{[^}]*white-space: normal", wide)
    assert html.count(".sn-blocks.two {") == 1


@pytest.mark.parametrize("page, script", [("index.html", "season.js"), ("records.html", "records.js"),
                                          ("series.html", "series.js"), ("clubs.html", "clubs.js")])
def test_pages_that_link_to_seasons_load_the_helper_first(page, script):
    html = _read(DOCS / page)
    assert html.index('src="season-links.js"') < html.index(f'src="{script}"')


def test_the_hub_has_a_place_for_the_current_season():
    html = _read(DOCS / "index.html")
    assert re.search(r'<p class="hub-season" id="hub-season" hidden></p>', html)
    assert html.index('id="hub-season"') < html.index('id="hub-latest"')


@pytest.mark.parametrize("page, selector", [("index.html", r"\.hub-season-link"), ("series.html", r"\.sr-season-link"),
                                            ("clubs.html", r"\.cl-season-link")])
def test_new_links_are_44px(page, selector):
    assert re.search(selector + r"\s*\{[^}]*min-height: 44px", _read(DOCS / page)), page


def test_season_links_in_records_are_44px_on_phones():
    html = _read(DOCS / "records.html")
    phone = html[html.index("/* season links */"):]
    assert re.search(r"@media \(max-width: 640px\)[^@]*\.season-link\s*\{[^}]*min-height: 44px", phone)


def test_about_has_a_seasons_section():
    about = _read(DOCS / "about.html")
    assert '<li><a href="#seasons">Seasons</a></li>' in about and 'id="seasons"' in about
    assert 'href="seasons.html"' in about
