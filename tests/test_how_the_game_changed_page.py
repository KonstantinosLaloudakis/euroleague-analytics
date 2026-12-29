import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_how_the_game_changed_page_head_nav_and_scripts():
    html = _read("how-the-game-changed.html")
    assert "<title>How the Game Changed — EuroLeague Analytics</title>" in html
    for tag in ('name="viewport"', 'name="theme-color"', 'name="description"', 'property="og:title"',
                'property="og:description"', 'property="og:image"', 'property="og:type"', 'rel="icon"'):
        assert tag in html, tag
    assert '<nav class="site-nav" id="site-nav" aria-label="Main"></nav>' in html
    assert re.search(r'<header class="page-head">.*<h1[^>]*>How the Game Changed</h1>.*id="last-updated".*</header>', html, re.S)
    # async: a slow or blocked chart library must not hold the text back
    assert re.search(r'<script async src="https://cdn\.plot\.ly/plotly-[\d.]+\.min\.js"></script>', html)
    order = ["names.js", "nav.js", "constants.js", "scroll-hint.js", "season-links.js", "error-state.js",
             "how-the-game-changed-core.js", "how-the-game-changed.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)
    for script in re.findall(r'<script src="([^"]+\.js)"', html):
        if not script.startswith("http"):
            assert (DOCS / script).exists(), script


def test_how_the_game_changed_is_last_in_the_season_menu():
    assert re.search(r"'how-the-game-changed\.html', text: 'How the Game Changed',[^}]*\},\s*\] \},\s*\{ label: 'Teams'", _read("nav.js"))


def test_the_season_heading_a_row_does_not_break_in_two():
    """The column heads wrap; a season (a th of its row) must not."""
    rule = re.search(r"\.standings-tbl\.gc-table tbody th \{([^}]*)\}", _read("how-the-game-changed.html")).group(1)
    assert "white-space: nowrap" in rule and "position" not in rule
