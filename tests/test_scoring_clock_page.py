import json
import re
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def _clock():
    return json.loads(_read("data/scoring_clock.json"))


def test_careers_loads_the_core_before_the_page():
    html = _read("player.html")
    assert html.index('src="scoring-clock-core.js"') < html.index('src="player.js"')
    assert "data/scoring_clock.json" in _read("player.js")


def test_the_card_never_judges_the_player():
    text = _read("scoring-clock-core.js") + _read("player.js").split("// ── When he scores")[1].split("async function loadGameCards")[0]
    text = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S).lower()
    for word in (r"clutch", r"\bwill\b", r"skill", r"proven"):
        assert not re.search(word, text), word


# ── About ──
# About states its period. Once a later season is finished it still reads true, and the figures are not checked until
# they are updated.


def _raw():
    return _read("about.html").split('<div class="about-section" id="scoring-clock">')[1].split('<p class="about-back">')[0]


def about_section():
    text = re.sub(r"<[^>]+>", " ", _raw()).replace("&rsquo;", "’").replace("&ndash;", "–")
    return " ".join(text.split())


def test_about_has_the_section_and_links_to_it():
    assert '<li><a href="#scoring-clock">When He Scores</a></li>' in _read("about.html")
    assert 'href="player.html"' in _raw()
    for word in ("clutch", " will ", "skill", "proven"):
        assert word not in about_section().lower(), word


def test_about_says_how_the_test_works_and_since_when():
    text = about_section()
    assert "over the whole career" not in text and "since 2007-08" in text
    assert "divided by what the league would have scored in his minutes" in text
    assert "the gap is the first minus the second" in text
    assert "10% above the league in the rest of the game and 43% above it in the last five minutes" in text


def test_about_quotes_the_built_figures():
    text = about_section()
    last = int(re.search(r"2007-08 to (\d{4})-\d\d", text).group(1))
    check = _clock()["check"]
    if check["to"] != last:
        assert check["to"] > last
        pytest.skip(f"a later season than {last} is finished; About still names its period")
    assert f"{check['listed']} players were listed and {check['marked']} of them marked" in text
    for key, lead in (("all", "from the first: "), ("field", "without free throws: ")):
        assert lead + ", ".join(f"{v:.1f}" for v in check["league"][key]) in text
    r, pairs = check["season_r"]
    assert f"a correlation of {r:.2f} ({pairs} pairs of seasons" in text
    fade = check["fade"]
    assert f"{fade['n']} seasons of {fade['players']} players" in text
    assert f"had been {fade['then']:+.2f}" in text and f"was {fade['now']:+.2f} in that next season" in text
    assert f"in {round(100 * fade['again'])}% of them, against {round(100 * fade['all_above'])}% for all players with a career that long" in text
    assert f"without free throws {check['kept']} of the {check['marked']} marked players would still be marked" in text
    more = check["kept_more"]
    assert (f"{more or 'none'} of them for scoring more late" if not more or more < check["kept"] else "all of them for scoring more late") in text
    assert f"assists a minute (correlation {check['role']['ast']:.2f})" in text
    assert f"rebounds a minute ({check['role']['reb']:.2f})" in text
