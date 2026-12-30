import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_how_players_age_page_head_nav_and_scripts():
    html = _read("how-players-age.html")
    assert "<title>How Players Age — EuroLeague Analytics</title>" in html
    for tag in ('name="viewport"', 'name="theme-color"', 'name="description"', 'property="og:title"',
                'property="og:description"', 'property="og:image"', 'property="og:type"', 'rel="icon"'):
        assert tag in html, tag
    assert '<nav class="site-nav" id="site-nav" aria-label="Main"></nav>' in html
    assert re.search(r'<header class="page-head">.*<h1[^>]*>How Players Age</h1>.*id="last-updated".*</header>', html, re.S)
    # async: a slow or blocked chart library must not hold the text back
    assert re.search(r'<script async src="https://cdn\.plot\.ly/plotly-[\d.]+\.min\.js"></script>', html)
    order = ["names.js", "nav.js", "constants.js", "team-logos.js", "player-links.js", "club-links.js", "season-links.js",
             "error-state.js", "how-the-game-changed-core.js", "how-players-age-core.js", "how-players-age.js",
             "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)
    for script in re.findall(r'<script src="([^"]+\.js)"', html):
        if not script.startswith("http"):
            assert (DOCS / script).exists(), script


def test_how_players_age_is_last_in_the_players_menu():
    nav = _read("nav.js")
    assert re.search(r"'how-players-age\.html', text: 'How Players Age',\s*"
                     r"desc: 'When players peak, and the youngest and oldest',\s*"
                     r"words: 'age youngest oldest young old aging' \},\s*\] \},\s*\{ label: 'History'", nav)


def test_three_pages_link_to_it():
    for name in ("how-the-game-changed.js", "projections.js", "records.html"):
        assert 'href="how-players-age.html' in _read(name), name


def test_the_link_on_records_says_since_when():
    assert 'since 1991-92: <a href="how-players-age.html#records">' in _read("records.html")


def test_the_link_to_the_method_has_a_target():
    assert '<div class="about-section" id="how-players-age">' in _read("about.html")
    assert "about.html#how-players-age" in _read("how-players-age.js")
