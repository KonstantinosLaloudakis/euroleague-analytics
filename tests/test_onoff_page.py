import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_onoff_page_shell_and_scripts_in_order():
    html = _read("onoff.html")
    assert '<nav class="site-nav" id="site-nav" aria-label="Main"></nav>' in html
    assert re.search(r'<header class="page-head">.*id="last-updated".*</header>', html, re.S)
    order = ["names.js", "nav.js", "constants.js", "player-links.js", "team-logos.js",
             "error-state.js", "onoff-core.js", "teammate-shots-core.js", "shots-allowed-core.js", "onoff.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)


def test_onoff_in_players_nav_after_careers():
    js = _read("nav.js")
    assert js.index("'player.html'") < js.index("'onoff.html'") < js.index("'compare.html'")


def test_careers_page_links_to_onoff():
    js = _read("player.js")
    assert "data/onoff/index.json" in js
    assert "onoff.html?code=" in js


def test_about_has_onoff_section_in_contents():
    html = _read("about.html")
    assert 'id="on-off"' in html
    toc = re.search(r'<nav class="about-toc".*?</nav>', html, re.S).group(0)
    assert 'href="#on-off"' in toc
    assert "Every season since 2007-08" in html


def test_onoff_js_has_no_literal_season_years():
    assert not re.findall(r"\b20[0-2]\d\b", _read("onoff.js"))


def test_hero_onoff_link_hidden_rule_beats_inline_flex():
    html = _read("player.html")
    assert re.search(r"\.hero-onoff\[hidden\]\s*\{\s*display:\s*none", html)
