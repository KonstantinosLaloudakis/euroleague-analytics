import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_local_players_page_head_nav_and_scripts():
    html = _read("local-players.html")
    assert "<title>Local Players — EuroLeague Analytics</title>" in html
    for tag in ('name="viewport"', 'name="theme-color"', 'name="description"', 'property="og:title"',
                'property="og:description"', 'property="og:image"', 'property="og:type"', 'rel="icon"'):
        assert tag in html, tag
    assert '<nav class="site-nav" id="site-nav" aria-label="Main"></nav>' in html
    assert re.search(r'<header class="page-head">.*<h1[^>]*>Local Players</h1>.*id="last-updated".*</header>', html, re.S)
    order = ["names.js", "nav.js", "constants.js", "team-logos.js", "club-links.js", "season-links.js", "player-links.js",
             "error-state.js", "clubs-core.js", "club-ui.js", "local-players-core.js", "local-players.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)
    for script in re.findall(r'<script src="([^"]+\.js)"', html):
        assert (DOCS / script).exists(), script


def test_local_players_is_in_the_history_menu_after_greatest_teams():
    js = _read("nav.js")
    assert re.search(r"'greatest-teams\.html', text: 'Greatest Teams' \},\s*\{ href: 'local-players\.html', text: 'Local Players' \}", js)
