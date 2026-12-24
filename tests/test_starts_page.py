import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_starts_page_head_nav_and_scripts():
    html = _read("starts.html")
    assert "<title>Is It Real Yet? — EuroLeague Analytics</title>" in html
    for tag in ('name="viewport"', 'name="theme-color"', 'name="description"', 'property="og:title"',
                'property="og:description"', 'property="og:image"', 'property="og:type"', 'rel="icon"'):
        assert tag in html, tag
    assert '<nav class="site-nav" id="site-nav" aria-label="Main"></nav>' in html
    assert re.search(r'<header class="page-head">.*<h1[^>]*>Is It Real Yet\?</h1>.*id="last-updated".*</header>', html, re.S)
    assert 'href="title-race.html"' in html
    order = ["names.js", "nav.js", "constants.js", "team-logos.js", "club-links.js", "season-links.js", "error-state.js",
             "clubs-core.js", "club-ui.js", "starts-core.js", "starts.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)
    for script in re.findall(r'<script src="([^"]+\.js)"', html):
        assert (DOCS / script).exists(), script


def test_starts_is_in_the_season_menu_after_title_race():
    js = _read("nav.js")
    assert re.search(r"'title-race\.html', text: 'Title Race' \},\s*\{ href: 'starts\.html', text: 'Is It Real Yet\?' \}", js)
