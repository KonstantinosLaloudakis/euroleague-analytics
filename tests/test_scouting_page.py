import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_scouting_page_shell_and_scripts_in_order():
    html = _read("scouting.html")
    assert '<nav class="site-nav" id="site-nav" aria-label="Main"></nav>' in html
    assert re.search(r'<header class="page-head">.*id="last-updated".*</header>', html, re.S)
    order = ["names.js", "nav.js", "constants.js", "player-links.js", "team-logos.js", "club-links.js", "error-state.js",
             "clubs-core.js", "club-ui.js", "scouting-core.js", "scouting.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)


def test_scouting_is_in_the_players_menu_after_compare():
    assert re.search(r"'compare\.html', text: 'Compare' \},\s*\{ href: 'scouting\.html', text: 'Scouting Report' \}", _read("nav.js"))


def test_the_page_says_it_is_not_transfer_news():
    assert "A what-if for any player and club, not transfer news." in _read("scouting.html")


def test_the_words_never_judge_a_move():
    banned = r"\bwill\b|upgrade|good signing|bad signing|perfect fit|\bneeds? (him|a)\b|can.t create|can\u2019t create"
    for name in ("scouting.html", "scouting.js", "scouting-core.js"):
        found = re.search(banned, _read(name), re.I)
        assert not found, f"{name}: {found.group(0) if found else ''}"
