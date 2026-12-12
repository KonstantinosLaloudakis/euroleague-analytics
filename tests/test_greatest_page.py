import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_greatest_page_shell_and_scripts_in_order():
    html = _read("greatest.html")
    assert '<nav class="site-nav" id="site-nav" aria-label="Main"></nav>' in html
    assert re.search(r'<header class="page-head">.*id="last-updated".*</header>', html, re.S)
    order = ["names.js", "nav.js", "constants.js", "player-links.js", "team-logos.js",
             "error-state.js", "greatest-core.js", "greatest.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)
    assert "about.html#impact" in html


def test_greatest_in_history_nav_after_big_moments():
    js = _read("nav.js")
    assert "{ href: 'greatest.html', text: 'Greatest Players' }" in js
    assert js.index("'moments.html'") < js.index("'greatest.html'") < js.index("'finder.html'")


def test_greatest_page_loads_season_file_lazily():
    js = _read("greatest.js")
    assert "data/impact/index.json" in js
    assert "data/impact/' + " in js
