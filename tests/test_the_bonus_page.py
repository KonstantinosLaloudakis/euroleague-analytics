import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_the_bonus_page_head_nav_and_scripts():
    html = _read("the-bonus.html")
    assert "<title>The Bonus — EuroLeague Analytics</title>" in html
    for tag in ('name="viewport"', 'name="theme-color"', 'name="description"', 'property="og:title"',
                'property="og:description"', 'property="og:image"', 'property="og:type"', 'rel="icon"'):
        assert tag in html, tag
    assert '<nav class="site-nav" id="site-nav" aria-label="Main"></nav>' in html
    assert re.search(r'<header class="page-head">.*<h1[^>]*>The Bonus</h1>.*id="last-updated".*</header>', html, re.S)
    assert "plotly" not in html.lower()
    order = ["names.js", "nav.js", "constants.js", "team-logos.js", "share-card.js", "club-links.js", "season-links.js",
             "error-state.js", "clubs-core.js", "the-bonus-core.js", "the-bonus.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)
    for script in re.findall(r'<script src="([^"]+\.js)"', html):
        if not script.startswith("http"):
            assert (DOCS / script).exists(), script


def test_it_follows_how_possessions_start_in_the_teams_menu():
    nav = _read("nav.js")
    assert re.search(r"words: 'steals rebounds' \},\s*\{ href: 'the-bonus\.html', text: 'The Bonus',\s*"
                     r"desc: 'What a team’s fifth foul changes',\s*words: 'team fouls free throws penalty limit' \},", nav)


def test_three_pages_link_to_it():
    for name in ("possession-starts.js", "timeouts.html", "coaches.js"):
        assert re.search(r'href="the-bonus\.html(#\w+)?"', _read(name)), name


def test_the_page_links_to_the_method():
    assert "about.html#the-bonus" in _read("the-bonus.js")
