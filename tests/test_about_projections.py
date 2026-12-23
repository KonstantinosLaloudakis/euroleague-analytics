"""About quotes the test of the projections as text; these pin the quoted numbers to the built file (completed seasons only,
so nothing here changes with the games being played)."""
import json
import re
from pathlib import Path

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


def test_the_seasons_tested():
    assert f"{season(TEST['first'])} to {season(TEST['last'])}" in TEXT


def test_each_stat_as_built():
    for key, s in TEST["stats"].items():
        line = (f"{NAMES[key]}: average miss {s['proj']:.2f} against {s['same']:.2f}, {pct(1 - s['proj'] / s['same'])} smaller, "
                f"better in {s['won']} of {s['of']} seasons")
        assert line in TEXT, line


def test_the_rest_of_the_season_as_built():
    for key, s in TEST["rest"].items():
        line = f"{NAMES[key]}: {s['mix']:.2f} against {s['now']:.2f}, better in {s['won']} of {s['of']} seasons, {s['k']} games"
        assert line in TEXT, line


def test_ranges_and_directions_as_built():
    inside = [s["inside"] for part in ("stats", "rest") for s in TEST[part].values()]
    assert f"between {pct(min(inside))} and {pct(max(inside))}" in TEXT
    every, big = [v[0] for v in TEST["right"].values()], [v[1] for v in TEST["right"].values()]
    assert f"right for {pct(min(every))} to {pct(max(every))} of players" in TEXT
    assert f"{pct(min(big))} to {pct(max(big))} for the third" in TEXT


def test_the_page_is_listed_and_linked():
    assert 'href="projections.html"' in SECTION
    assert HTML.count('href="#projections"') >= 2   # contents and the list of pages
