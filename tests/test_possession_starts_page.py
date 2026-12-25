import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_possession_starts_page_head_nav_and_scripts():
    html = _read("possession-starts.html")
    assert "<title>How Possessions Start — EuroLeague Analytics</title>" in html
    for tag in ('name="viewport"', 'name="theme-color"', 'name="description"', 'property="og:title"',
                'property="og:description"', 'property="og:image"', 'property="og:type"', 'rel="icon"'):
        assert tag in html, tag
    assert '<nav class="site-nav" id="site-nav" aria-label="Main"></nav>' in html
    assert re.search(r'<header class="page-head">.*<h1[^>]*>How Possessions Start</h1>.*id="last-updated".*</header>', html, re.S)
    assert "plotly" not in html.lower()
    order = ["names.js", "nav.js", "constants.js", "team-logos.js", "club-links.js", "error-state.js", "clubs-core.js", "club-ui.js",
             "line-chart.js", "possession-starts-core.js", "possession-starts.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)
    for script in re.findall(r'<script src="([^"]+\.js)"', html):
        assert (DOCS / script).exists(), script


def test_possession_starts_is_in_the_teams_menu_after_pace():
    assert re.search(r"'pace\.html', text: 'Pace' \},\s*\{ href: 'possession-starts\.html', text: 'How Possessions Start' \}", _read("nav.js"))


def test_pace_and_timeouts_link_to_the_page():
    assert _read("pace.html").count('href="possession-starts.html"') == 1
    assert _read("timeouts.js").count('href="possession-starts.html"') == 1
