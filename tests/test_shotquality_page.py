import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_shotquality_page_shell_and_scripts_in_order():
    html = _read("shotquality.html")
    assert '<nav class="site-nav" id="site-nav" aria-label="Main"></nav>' in html
    assert re.search(r'<header class="page-head">.*id="last-updated".*</header>', html, re.S)
    order = ["names.js", "nav.js", "scroll-hint.js", "constants.js", "player-links.js", "team-logos.js",
             "shotquality-core.js", "shotquality.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)
    assert "about.html#shot-quality" in html
    assert "scroll-x" in _read("shotquality.js")


def test_shotquality_in_players_nav_after_shot_lab():
    js = _read("nav.js")
    assert "{ href: 'shotquality.html', text: 'Shot Quality' }" in js
    assert js.index("'shots.html'") < js.index("'shotquality.html'") < js.index("'moments.html'")


def test_shot_lab_links_to_shot_quality():
    html = _read("shots.html")
    assert 'href="shotquality.html"' in html
    assert "Expected points and shot-making since 2007-08: Shot Quality" in html


def test_shotquality_page_loads_season_file_lazily():
    js = _read("shotquality.js")
    assert "data/shots/index.json" in js
    assert "'data/shots/' + " in js
