import re
from pathlib import Path

import fouls_drawn

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_the_pages_minimum_of_games_is_the_rules():
    assert f"const MIN_GAMES = {fouls_drawn.MIN_GAMES};   // a season also asks for this many games (fouls_drawn.py)" \
        in _read("fouls-drawn.js")


def test_fouls_drawn_page_head_nav_and_scripts():
    html = _read("fouls-drawn.html")
    assert "<title>Fouls Drawn — EuroLeague Analytics</title>" in html
    for tag in ('name="viewport"', 'name="theme-color"', 'name="description"', 'property="og:title"',
                'property="og:description"', 'property="og:image"', 'property="og:type"', 'rel="icon"'):
        assert tag in html, tag
    assert re.search(r'<header class="page-head">.*<h1[^>]*>Fouls Drawn</h1>.*id="last-updated".*</header>', html, re.S)
    order = ["names.js", "nav.js", "scroll-hint.js", "constants.js", "team-logos.js", "player-links.js", "club-links.js",
             "error-state.js", "fouls-drawn-core.js", "fouls-drawn.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)
    for script in re.findall(r'<script src="([^"]+\.js)"', html):
        if not script.startswith("http"):
            assert (DOCS / script).exists(), script


def test_it_is_between_shot_quality_and_how_players_age_in_the_players_menu():
    assert re.search(r"words: 'shots shot-making luck expected points xpts' \},\s*"
                     r"\{ href: 'fouls-drawn\.html', text: 'Fouls Drawn',\s*"
                     r"desc: 'Who gets fouled most, and how',\s*"
                     r"words: 'fouls foul fouled free throws line offensive charges drawn' \},\s*"
                     r"\{ href: 'how-players-age\.html'", _read("nav.js"))


def test_the_bonus_and_the_player_page_link_to_it():
    assert 'href="fouls-drawn.html"' in _read("the-bonus.js")
    assert 'id="hero-fouls"' in _read("player.js")
    assert "FoulsDrawnCore.careerHref(p)" in _read("player.js")


def test_the_page_links_to_the_method_and_to_the_bonus():
    assert "about.html#fouls-drawn" in _read("fouls-drawn.html")
    assert "the-bonus.html" in _read("fouls-drawn.js")
