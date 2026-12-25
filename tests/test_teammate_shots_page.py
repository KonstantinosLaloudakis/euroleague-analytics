import json
import re
from pathlib import Path

import pytest

import teammate_shots

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def _data():
    return json.loads(_read("data/teammate_shots.json"))


def test_the_card_sits_below_the_results_and_loads_its_core_first():
    html = _read("onoff.html")
    assert html.index('id="oo-content"') < html.index('id="teammates"')
    assert html.index('src="teammate-shots-core.js"') < html.index('src="onoff.js"')
    assert "data/teammate_shots.json" in _read("onoff.js")


def test_the_card_never_judges_the_player():
    text = _read("teammate-shots-core.js") + _read("onoff.js").split("// ── Better shots for teammates")[1].split("// ── Controls")[0]
    text = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S).lower()
    for word in (r"makes teammates better", r"playmaker rating", r"\bwill\b", r"skill", r"proven"):
        assert not re.search(word, text), word


def test_the_unlisted_line_names_the_minimum_of_a_season_at_a_club():
    assert f"const SEASON_MIN = {teammate_shots.MIN_SHOTS};" in _read("teammate-shots-core.js")


# ── About ──
# About states its period. Once a later season is finished it still reads true, and the figures are not checked until
# they are updated.


def _raw():
    return _read("about.html").split('<div class="about-section" id="teammate-shots">')[1].split('<p class="about-back">')[0]


def about_section():
    text = re.sub(r"<[^>]+>", " ", _raw()).replace("&rsquo;", "’").replace("&ndash;", "–").replace("&plusmn;", "±")
    return " ".join(text.split())


def test_about_has_the_section_after_on_off_and_both_link():
    about = _read("about.html")
    toc = re.search(r'<nav class="about-toc".*?</nav>', about, re.S).group(0)
    assert re.search(r'href="#on-off">[^<]*</a></li>\s*<li><a href="#teammate-shots">Better Shots for Teammates</a>', toc)
    sections = re.findall(r'<div class="about-section" id="([^"]+)"', about)
    assert sections[sections.index("on-off") + 1] == "teammate-shots"
    on_off = about.split('<div class="about-section" id="on-off">')[1].split('<p class="about-back">')[0]
    assert 'href="#teammate-shots"' in on_off
    assert 'href="onoff.html' in _raw()
    for word in ("makes teammates better", " will ", "skill", "proven"):
        assert word not in about_section().lower(), word


def test_about_says_who_is_listed_and_what_is_not_seen():
    text, data = about_section(), _data()
    assert f"{data['min']:,} teammate shots with him on court and {data['min']:,} without" in text
    assert "150 shots" in text and "compared with himself" in text
    for unseen in ("how open", "turnovers", "free throws", "who else was on court"):
        assert unseen in text.lower(), unseen


def test_about_does_not_promise_that_a_mark_is_no_luck():
    assert 'href="#beyond-chance"' in _raw()
    assert "larger than luck usually gives, after allowing for how many players are tested" in about_section()
    assert "too large for luck" not in about_section()


def test_about_quotes_the_built_figures():
    text = about_section()
    last = int(re.search(r"2007-08 to (\d{4})-\d\d", text).group(1))
    check = _data()["check"]
    if check["to"] != last:
        assert check["to"] > last
        pytest.skip(f"a later season than {last} is finished; About still names its period")
    assert f"{check['listed']} players were listed and {check['marked']} of them marked" in text
    assert f"{check['up']} for better shots and {check['marked'] - check['up']} for worse" in text
    bar = check["bar"]
    assert (f"With a minimum of {bar['min']:,} shots on each side, {bar['listed']} players are listed and {bar['marked']} marked; "
            f"the other {check['marked'] - bar['marked']} have fewer shots than that.") in text
    assert "depend on the minimum" not in text
    assert f"about {check['spread']:.1f} expected points per 50 shots" in text
    for key, lead in (("quality", "from one season to the next is {r:.2f} ({n} pairs"),
                      ("new_club", "{r:.2f} after a change of club ({n} pairs"),
                      ("making", "it is {r:.2f} ({n} pairs")):
        r, n = check["season_r"][key]
        assert lead.format(r=r + 0.0, n=f"{n:,}") in text, key
    fade = check["fade"]
    assert f"{fade['n']} seasons of {fade['players']} players" in text
    assert f"had been {fade['then']:+.1f}" in text and f"was {fade['now']:+.1f} in that next season" in text
    assert f"in {round(100 * fade['again'])}% of them, against {round(100 * fade['all_above'])}% for all players with a career that long" in text
