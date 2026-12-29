"""Playoff Series page: shell, links from the other pages, and its documentation."""
import json
import re
from pathlib import Path

from tests import project_docs

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"


def _read(p):
    return p.read_text(encoding="utf-8")


def test_page_shell_and_scripts_in_order():
    html = _read(DOCS / "series.html")
    order = ["names.js", "nav.js", "scroll-hint.js", "constants.js", "error-state.js", "team-logos.js", "player-links.js",
             "series-core.js", "series.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)
    assert "<title>Playoff Series — EuroLeague Analytics</title>" in html


def test_old_name_and_list_markup_are_gone():
    for p in list(DOCS.glob("*.html")) + list(DOCS.glob("*.js")) + [DOCS / "style.css"]:
        text = _read(p)
        assert "Series Hub" not in text and "series-index" not in text, p.name


def test_page_never_parses_dates_or_matches_recaps_by_hand():
    js = _read(DOCS / "series.js")
    assert "new Date(g.date" not in js and "new Date(iso)" in js     # only tip-off instants with an offset
    assert "S.recapsOf(" in js and "S.mergeSeason(" in js
    assert "ErrorState.loadFailed()" in js and "ErrorState.html(" in js


def test_playoffs_page_links_the_history():
    assert re.search(r'<a href="series\.html">Every playoff series since 2000-01', _read(DOCS / "playoffs.html"))


def test_recap_cards_link_their_series_without_nested_links():
    js = _read(DOCS / "playoffs.js")
    assert "recap-card-link" not in js + _read(DOCS / "style.css")
    fn = js[js.index("function _slotIdForRecapRound"):]
    assert "series_label" not in fn[:fn.index("\n}")]       # "OLY leads 2-0" names no round
    rounds = {r["round"] for r in json.loads(_read(DOCS / "data" / "archive" / "2025" / "dashboard.json"))["playoff_recaps"]}
    assert {"QF 1v8 Game 1", "Semi-Final 1", "Final"} <= rounds


def test_bracket_arrows_only_open_the_series_they_show():
    js = _read(DOCS / "playoffs.js")
    assert "if (playoffsStarted(data))" in js       # before that, ?id= is last season's series
    assert "page.includes(teamA.team) && page.includes(teamB.team)" in js


def test_about_and_claude_md():
    about = _read(DOCS / "about.html")
    entry = next(line for line in about.splitlines() if ">Playoff Series</" in line)
    for text in ("2007-08", "Home court", "at least half", "PIR", 'href="series.html"'):
        assert text in entry, text
    md = project_docs.read_all()
    for text in ("series.html", "build_series.py", "docs/data/series/", "playoff_bracket.py", "series_history.py"):
        assert text in md, text
