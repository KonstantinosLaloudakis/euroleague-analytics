"""Clubs page: shell, addresses, sections, and the data its links rely on."""
import json
import re
from pathlib import Path

import season_config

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
             "rotation-heat-core.js", "rotation-heat.js", "clubs-core.js", "clubs.js", "updated-stamp.js"]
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
    js = _read(DOCS / "clubs.js")
    for text in ("TeamLogos.html(", "PlayerLinks.link(", "PlayerNames.", "teamInk(", "teamName(", "ClubsCore"):
        assert text in js, text
    assert "about.html#clubs" in js
    assert "document.title" in js


def test_club_sections_in_the_agreed_order():
    js = _read(DOCS / "clubs.js")
    body = js[js.index("function showClub("):]
    calls = ["tilesHtml(", "storyCard(", "bestCard(", "seasonsCard(", "leadersCard(", "recordsCard(", "coachesCard("]
    pos = [body.index(c) for c in calls]
    assert pos == sorted(pos)


def test_phone_controls_are_44px_and_tables_scroll_inside():
    html, js = _read(DOCS / "clubs.html"), _read(DOCS / "clubs.js")
    for sel in (r"\.cl-btn", r"\.cl-tab", r"\.cl-back"):
        assert re.search(sel + r"\s*\{[^}]*min-height: 44px", html), sel
    assert js.count("data-sticky-cols") >= 1 and 'class="scroll-x"' in js


def _phone_css():
    html = _read(DOCS / "clubs.html")
    return html[html.index("@media (max-width: 640px)"):]


def test_phone_details_of_the_club_page():
    html, phone = _read(DOCS / "clubs.html"), _phone_css()
    assert re.search(r"\.cl-tabs \{[^}]*flex-wrap: wrap", html)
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
        games = [rec[k] for k in ("biggest_win", "biggest_loss", "most_points", "fewest_allowed")] + list(rec["players"].values())
        for g in games:
            if g and g["season"] in season_config.COMPLETED_SEASONS and not (DOCS / "data" / str(g["season"]) / f"{g['gamecode']}.json").exists():
                missing.append((club["code"], g["season"], g["gamecode"]))
    assert missing == []


def test_every_club_has_a_name_and_a_logo():
    block = _read(DOCS / "constants.js").split("const TEAM_NAMES", 1)[1].split("};", 1)[0]
    known = set(re.findall(r"\b([A-Z]{3}):\s*['\"]", block))
    codes = {c["c"] for c in json.loads(_read(CLUBS / "index.json"))["clubs"]}
    assert codes - known == set()
    assert [c for c in codes if not (DOCS / "logos" / "64" / f"{c}.png").exists()] == []


def test_opponent_column_is_as_wide_as_its_longest_word():
    """A max-width let single long words run over the next column on phones."""
    css = re.search(r"\.cl-games td\.opp \{([^}]*)\}", _phone_css()).group(1)
    assert "white-space: normal" in css and "max-width" not in css
