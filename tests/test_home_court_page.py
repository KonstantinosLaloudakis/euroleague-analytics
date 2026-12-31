import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_home_court_page_head_nav_and_scripts():
    html = _read("home-court.html")
    assert "<title>Home Court — EuroLeague Analytics</title>" in html
    for tag in ('name="viewport"', 'name="theme-color"', 'name="description"', 'property="og:title"',
                'property="og:description"', 'property="og:image"', 'property="og:type"', 'rel="icon"'):
        assert tag in html, tag
    assert '<nav class="site-nav" id="site-nav" aria-label="Main"></nav>' in html
    assert re.search(r'<header class="page-head">.*<h1[^>]*>Home Court</h1>.*id="last-updated".*</header>', html, re.S)
    # async: a slow or blocked chart library must not hold the text back
    assert re.search(r'<script async src="https://cdn\.plot\.ly/plotly-[\d.]+\.min\.js"></script>', html)
    order = ["names.js", "nav.js", "constants.js", "team-logos.js", "club-links.js", "season-links.js",
             "error-state.js", "clubs-core.js", "home-court-core.js", "home-court.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)
    for script in re.findall(r'<script src="([^"]+\.js)"', html):
        if not script.startswith("http"):
            assert (DOCS / script).exists(), script


def test_home_court_is_last_in_the_teams_menu():
    nav = _read("nav.js")
    assert re.search(r"'home-court\.html', text: 'Home Court',\s*"
                     r"desc: 'What playing at home is worth, and the crowds',\s*"
                     r"words: 'home away advantage crowd attendance arena spectators fans' \},\s*\] \},\s*"
                     r"\{ label: 'Players'", nav)


def test_three_pages_link_to_it():
    for name in ("how-the-game-changed.js", "seasons.js", "clubs.js"):
        assert 'href="home-court.html"' in _read(name), name


def test_the_page_links_to_the_method():
    # the section itself is About's, and its own tests are there
    assert "about.html#home-court" in _read("home-court.js")
