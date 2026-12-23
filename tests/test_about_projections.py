"""About quotes the test of the projections as text, and states which seasons that test covered. While that is the period of
the built file, the quoted figures must equal the file's. Once a season has finished (its champion crowned) the file moves
on; About, a season behind, still reads true because it names its seasons, so only that naming is checked. Update About
after the final, at the latest at the season rollover."""
import json
import re
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parent.parent / "docs"
TEST = json.loads((DOCS / "data" / "projections.json").read_text(encoding="utf-8"))["test"]
HTML = (DOCS / "about.html").read_text(encoding="utf-8")
SECTION = HTML.split('<div class="about-section" id="projections">')[1].split('<p class="about-back">')[0]
TEXT = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", SECTION)).replace("&ldquo;", '"').replace("&rdquo;", '"')
NAMES = {"impact": "Impact", "min": "Minutes", "pts": "Points", "reb": "Rebounds", "ast": "Assists", "pir": "PIR"}


def season(year):
    return f"{year}-{(year + 1) % 100:02d}"


def pct(share):
    return f"{int(share * 100 + 0.5)}%"


PERIOD = re.compile(r"Each season from (\d{4}-\d\d) to (\d{4}-\d\d) was projected")


def figures_apply():
    """Skips the figure checks once the file's test covers a later season than About names."""
    if PERIOD.search(TEXT).group(2) != season(TEST["last"]):
        pytest.skip("About's figures are from before the latest finished season")


def test_about_names_the_seasons_its_figures_cover():
    named = PERIOD.search(TEXT)
    assert named, "About must say which seasons its figures cover"
    assert named.group(1) == season(TEST["first"])
    assert named.group(2) <= season(TEST["last"])
    assert "All the figures here come from that test" in TEXT


PLAIN = TEXT.replace("&rsquo;", "'")


def test_what_is_fixed_and_what_is_learned():
    assert "Nothing is set by hand" not in TEXT
    assert "5, 4 and 3" in PLAIN and "pulled towards average" in PLAIN
    assert "How much form and age count is learned from all earlier seasons" in PLAIN


def test_the_limits_it_states():
    assert "8 in 10 players who stay regulars" in PLAIN
    assert "from 5 games, until the club has fewer than 8 left" in PLAIN
    assert "Impact starts near average and spreads out as games are played" in PLAIN
    assert "only after the season" in PLAIN
    assert "retirements" in PLAIN


def test_who_is_listed_for_next_season():
    assert "Next season's list has only players who had such a season in the one just finished" in TEXT.replace("&rsquo;", "'")


def test_each_stat_as_built():
    figures_apply()
    for key, s in TEST["stats"].items():
        line = (f"{NAMES[key]}: average miss {s['proj']:.2f} against {s['same']:.2f}, {pct(1 - s['proj'] / s['same'])} smaller, "
                f"better in {s['won']} of {s['of']} seasons")
        assert line in TEXT, line


def test_the_rest_of_the_season_as_built():
    figures_apply()
    for key, s in TEST["rest"].items():
        line = f"{NAMES[key]}: {s['mix']:.2f} against {s['now']:.2f}, better in {s['won']} of {s['of']} seasons, {s['k']} games"
        assert line in TEXT, line


def test_ranges_and_directions_as_built():
    figures_apply()
    inside = [s["inside"] for part in ("stats", "rest") for s in TEST[part].values()]
    assert f"between {pct(min(inside))} and {pct(max(inside))}" in TEXT
    every, big = [v[0] for v in TEST["right"].values()], [v[1] for v in TEST["right"].values()]
    assert f"right for {pct(min(every))} to {pct(max(every))} of players" in TEXT
    assert f"{pct(min(big))} to {pct(max(big))} for the third" in TEXT


def test_the_page_is_listed_and_linked():
    assert 'href="projections.html"' in SECTION
    assert HTML.count('href="#projections"') >= 2   # contents and the list of pages
