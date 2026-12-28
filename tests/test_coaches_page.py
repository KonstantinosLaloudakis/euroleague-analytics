"""Coaches page: shell, links from the other pages, and its documentation."""
import json
import re
from pathlib import Path

import pandas as pd

from tests import project_docs

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"


def _read(p):
    return p.read_text(encoding="utf-8")


def test_page_shell_and_scripts_in_order():
    html = _read(DOCS / "coaches.html")
    order = ["names.js", "nav.js", "constants.js", "team-logos.js", "scroll-hint.js", "error-state.js", "timeouts-core.js",
             "coaches-core.js", "coaches.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)
    assert 'id="last-updated"' in html


def test_nav_has_coaches_in_the_teams_group():
    js = _read(DOCS / "nav.js")
    teams = js[js.index("label: 'Teams'"):js.index("label: 'Players'")]
    assert "{ href: 'coaches.html', text: 'Coaches'," in teams
    assert "data/coaches/index.json" in js


def test_page_handles_unknown_codes_and_failures():
    js = _read(DOCS / "coaches.js")
    assert "ErrorState.loadFailed()" in js and "showUnknown()" in js
    assert "href: 'coaches.html'" in js


def test_page_reuses_the_timeouts_numbers():
    js = _read(DOCS / "coaches.js")
    assert "TimeoutsCore.coachRows(" in js
    assert "r.coach === code" in js


def test_timeouts_links_coaches_and_drops_the_name_limits():
    js = _read(DOCS / "timeouts.js")
    assert "coaches.html?code=" in js
    assert "coach_first_season" not in js
    assert "2015-16" not in js + _read(DOCS / "timeouts.html")


def test_team_page_links_its_coach():
    assert 'id="dd-coach"' in _read(DOCS / "team.html")
    js = _read(DOCS / "team.js")
    assert "coaches.html?code=" in js and "index.current" in js


def test_about_has_coaches_section():
    html = _read(DOCS / "about.html")
    assert 'href="#coaches"' in html and 'href="coaches.html"' in html
    sec = html[html.index('id="coaches"'):]
    sec = sec[:sec.index("about-back")]
    for text in ("since 2007-08", "Style of play", "Does changing coach help", "8 games", "30 or more games"):
        assert text in sec, text
    timeouts = html[html.index('id="timeouts"'):]
    assert "2015-16" not in timeouts[:timeouts.index("about-back")]


def test_about_numbers_match_the_code():
    import coach_pages
    html = _read(DOCS / "about.html")
    sec = html[html.index('id="coaches"'):]
    sec = sec[:sec.index("about-back")]
    assert f"{coach_pages.MIN_STYLE} or more games" in sec
    assert f"{coach_pages.BOOTSTRAP:,} times" in sec
    assert "similar teams that didn&rsquo;t change coach at that point" in sec
    assert f"{coach_pages.WINDOW} games" in sec
    assert f"{coach_pages.MIN_RANK} or more games" in sec
    assert f"{coach_pages.MIN_MEETINGS} or more times" in sec


def coached_teams():
    """Team codes in the built coach index, or in the box scores it is built from."""
    index = DOCS / "data" / "coaches" / "index.json"
    if index.exists():
        return {t for c in json.loads(_read(index))["coaches"] for t in c["t"]}
    files = sorted((ROOT / "data_cache").glob("player_games_*.csv"))
    return {t for f in files for t in pd.read_csv(f, usecols=["team"])["team"].unique()}


def test_every_coached_team_has_a_name():
    """Seasons since 2007-08 list clubs that no other page shows; a new club needs a name too."""
    js = _read(DOCS / "constants.js")
    block = js.split("const TEAM_NAMES", 1)[1].split("};", 1)[0]
    known = set(re.findall(r"\b([A-Z]{3}):\s*['\"]", block))
    teams = coached_teams()
    assert len(teams) > 50
    assert sorted(teams - known) == []


def test_claude_md_documents_coaches():
    md = project_docs.read_all()
    for text in ("coaches.html", "build_coaches.py", "docs/data/coaches/", "coach_people.json"):
        assert text in md, text
    assert "--coach-report" not in md
