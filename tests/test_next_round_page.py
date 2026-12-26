"""The Next Round page and its About section. About quotes the figures of `check` in next_round.json and names the
seasons they cover. Once a later season is finished the file moves on; About, a season behind, still reads true because
it names its seasons, so the figure check is skipped. Update About at the season rollover."""
import json
import re
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parent.parent / "docs"
CHECK = json.loads((DOCS / "data" / "current" / "next_round.json").read_text(encoding="utf-8"))["check"]
HTML = (DOCS / "about.html").read_text(encoding="utf-8")
SECTION = HTML.split('<div class="about-section" id="next-round">')[1].split('<p class="about-back">')[0]
TEXT = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", SECTION)).replace("&rsquo;", "'").replace("&mdash;", "-")
PERIOD = re.compile(r"games from (\d{4}-\d\d) to (\d{4}-\d\d)")


def season(year):
    return f"{year}-{(year + 1) % 100:02d}"


def pct(share):
    return f"{int(share + 0.5)}%"


def test_figures_as_built():
    named = PERIOD.search(TEXT)
    assert named, "About must say which seasons its figures cover"
    style, back = CHECK["style"], CHECK["back"]
    assert named.group(1) == season(style["from"])
    if named.group(2) != season(style["to"]):
        assert named.group(2) < season(style["to"])
        pytest.skip("About's figures are from before the latest finished season")
    assert f"Over {style['games']:,} games from" in TEXT
    assert (f"went the predicted way {pct(style['threes']['right'])} of the time for threes and "
            f"{pct(style['pace']['right'])} for pace") in TEXT
    assert f"prediction and game were {style['threes']['r']:.2f} and {style['pace']['r']:.2f}" in TEXT
    assert (f"{pct(back['one']['share'])} of the time after one missed game, {pct(back['two']['share'])} after two and "
            f"{pct(back['more']['share'])} after three to five; when the player had not missed one, {pct(back['none']['share'])}") in TEXT


def test_what_about_says():
    for words in ("10,000 simulated seasons", "rounds 6 to 37 of 2025-26", "within 2.8 points", "of the chance the same simulation gave once the round was over", "not whether the chances themselves are right",
                  "second against third", "first place", "top 8", "at least 3 points more", "in at least five games", "different model",
                  "played 8 games", "Days of rest", "last five games", "the last meeting", "clashes of style",
                  "on the morning of that round"):
        assert words in TEXT, words


def test_the_page_is_listed_and_linked():
    assert 'href="next-round.html"' in SECTION
    assert HTML.count('href="#next-round"') >= 2   # contents and the list of pages
    nav = (DOCS / "nav.js").read_text(encoding="utf-8")
    assert re.search(r"'index\.html', text: 'Season Hub',[^}]*\},\s*\{ href: 'next-round\.html', text: 'Next Round'", nav)
