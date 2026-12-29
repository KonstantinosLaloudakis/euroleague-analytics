import json
import re
from pathlib import Path

import pytest

import teammate_shots

DOCS = Path(__file__).resolve().parent.parent / "docs"
FORBIDDEN = (r"\bstops\b", r"best defender", r"rim protector", r"makes opponents miss", r"lockdown", r"pure luck")


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def _data():
    return json.loads(_read("data/shots_allowed.json"))


def _raw():
    return _read("about.html").split('<div class="about-section" id="shots-allowed">')[1].split('<p class="about-back">')[0]


def about_section():
    text = re.sub(r"<[^>]+>", " ", _raw()).replace("&rsquo;", "’").replace("&ndash;", "–").replace("&plusmn;", "±").replace("&mdash;", "—")
    return " ".join(text.split())


def test_the_core_loads_before_the_page_script():
    html = _read("onoff.html")
    assert html.index('src="shots-allowed-core.js"') < html.index('src="onoff.js"')
    assert "data/shots_allowed.json" in _read("onoff.js")
    assert f"const SEASON_MIN = {teammate_shots.MIN_SHOTS};" in _read("shots-allowed-core.js")


def test_the_outside_sentence_stands_apart_from_the_third_line():
    # .tm-say comes later in the file with its own top margin: one class would lose to it
    assert re.search(r"\.tm-say\.tm-outside \{ margin-top: \d+px; \}", _read("onoff.html"))


def test_about_lists_use_the_dash_entity():
    assert "—" not in _raw()


def test_neither_card_nor_about_uses_the_forbidden_words():
    card = _read("shots-allowed-core.js") + _read("onoff.js").split("// ── Better shots for teammates")[1].split("// ── Controls")[0]
    card = re.sub(r"/\*.*?\*/|//[^\n]*", "", card, flags=re.S)
    for word in FORBIDDEN:
        assert not re.search(word, card.lower()), word
        assert not re.search(word, about_section().lower()), word


def test_about_says_how_it_is_counted_and_what_is_not_seen():
    text, data = about_section(), _data()
    assert f"{data['min']:,} opponent shots with him on court and {data['min']:,} without" in text
    assert f"{teammate_shots.MIN_SHOTS} of each" in text and "compared with himself" in text
    for unseen in ("how open", "free throws", "turnovers", "rebounds", "teammates he defends with", "not a forecast"):
        assert unseen in text.lower(), unseen


# About states its period. Once a later season is finished it still reads true, and the figures are not checked until
# they are updated.
def test_about_quotes_the_built_figures():
    text = about_section()
    last = int(re.search(r"2007-08 to (\d{4})-\d\d", text).group(1))
    check = _data()["check"]
    if check["to"] != last:
        assert check["to"] > last
        pytest.skip(f"a later season than {last} is finished; About still names its period")
    assert f"{check['listed']} players were listed" in text
    for key, lead, unit in (("pts", "Points scored", "points per 50 shots"),
                            ("q", "Shot quality", "expected points per 50 shots"),
                            ("rim", "Shots at the rim", "shots of every 100")):
        c = check[key]
        r, pairs = c["season_r"]
        both, players = c["halves"]
        assert (f"{lead} — {c['marked']} marked, {c['up']} for more and {c['marked'] - c['up']} for fewer. "
                f"The real differences between listed players are about {c['spread']:.1f} {unit}. "
                f"From one season to the next the correlation is {r:.2f} ({pairs:,} pairs); "
                f"odd against even seasons it is {both:.2f} ({players} players).") in text, key


def test_about_links_both_ways():
    about = _read("about.html")
    toc = re.search(r'<nav class="about-toc".*?</nav>', about, re.S).group(0)
    assert re.search(r'href="#teammate-shots">[^<]*</a></li>\s*<li><a href="#shots-allowed">', toc)
    sections = re.findall(r'<div class="about-section" id="([^"]+)"', about)
    assert sections[sections.index("teammate-shots") + 1] == "shots-allowed"
    for section in ("on-off", "teammate-shots"):
        part = about.split(f'<div class="about-section" id="{section}">')[1].split('<p class="about-back">')[0]
        assert 'href="#shots-allowed"' in part, section
    assert "So this part of the card stops at the quality of the shot." in about
    assert 'href="onoff.html' in _raw() and 'href="#beyond-chance"' in _raw() and 'href="#teammate-shots"' in _raw()
