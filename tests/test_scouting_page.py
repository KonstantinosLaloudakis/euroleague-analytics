import json
import re
from pathlib import Path

import pytest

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
    assert re.search(r"'compare\.html', text: 'Compare Players',[^}]*\},\s*\{ href: 'scouting\.html', text: 'Scouting Report'", _read("nav.js"))


def test_the_page_says_it_is_not_transfer_news():
    assert "A what-if for any player and club, not transfer news." in _read("scouting.html")


def test_the_words_never_judge_a_move():
    banned = r"\bwill\b|upgrade|good signing|bad signing|perfect fit|\bneeds? (him|a)\b|can.t create|can\u2019t create"
    for name in ("scouting.html", "scouting.js", "scouting-core.js"):
        found = re.search(banned, _read(name), re.I)
        assert not found, f"{name}: {found.group(0) if found else ''}"


# ── About ────────────────────────────────────────────────────────────────────
# About quotes the check of the ranges and what happened after earlier moves as text. Both use finished seasons only and
# are recomputed when one more finishes; About, a season behind, still reads true because it names its seasons. So the
# figures are compared only while About's last season is the last finished one (as tests/test_about_projections.py).

LABELS = {"f3": "Threes, share of shots", "reb36": "Rebounds per 36 minutes", "ast36": "Assists per 36 minutes",
          "asd": "Baskets assisted, share", "used": "Share of team's plays used", "pts36": "Points per 36 minutes",
          "mpg": "Minutes a game", "p3": "Three-point %"}
PERIOD = re.compile(r"Each season from (\d{4}-\d\d) to (\d{4}-\d\d) was given ranges")


def _about():
    html = _read("about.html")
    section = html.split('<div class="about-section" id="scouting">')[1].split('<p class="about-back">')[0]
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", section))
    for entity, char in (("&rsquo;", "'"), ("&ldquo;", '"'), ("&rdquo;", '"'), ("&minus;", "-"), ("&times;", "x")):
        text = text.replace(entity, char)
    return html, section, text


def _index():
    return json.loads(_read("data/scouting/index.json"))


def _season(year):
    return f"{year}-{(year + 1) % 100:02d}"


def _pct(share):
    return f"{int(share * 100 + 0.5)}%"


def _finished(index):
    return index["season"] if index["over"] else index["season"] - 1


def _figures_apply(index):
    if PERIOD.search(_about()[2]).group(2) != _season(_finished(index)):
        pytest.skip("About's figures are from before the latest finished season")


def test_about_has_the_entry_and_links_to_the_page():
    html, section, text = _about()
    assert 'href="scouting.html"' in section
    assert html.count('href="#scouting"') >= 2   # contents and the list of pages
    for heading in ("How he plays", "Where he'd fit", "Beside the club", "What usually lasts", "After such moves"):
        assert heading in text, heading


def test_about_says_what_the_page_is_and_is_not():
    text = _about()[2]
    assert "not transfer news" in text and "no score" in text.lower()
    assert "150 minutes and 20 baskets" in text
    assert "about nine in ten assists find a basket" in text
    assert "Moves are counted, not players" in text
    assert "assisted baskets, plays used and threes" in text
    assert "what a coach would ask of him" in text


def test_about_never_judges_a_move():
    text = _about()[2]
    found = re.search(r"\bwill\b|upgrade|good signing|bad signing|perfect fit|can't create", text, re.I)
    assert not found, found.group(0) if found else ""


def test_about_names_the_seasons_its_figures_cover():
    text = _about()[2]
    named = PERIOD.search(text)
    assert named, "About must say which seasons its figures cover"
    assert named.group(1) == _season(2012)
    assert named.group(2) <= _season(_finished(_index()))


def test_about_check_of_the_ranges_as_built():
    index = _index()
    _figures_apply(index)
    _, section, text = _about()
    cells = [[re.sub(r"<[^>]+>", "", c).replace("&rsquo;", "'") for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)]
             for row in re.findall(r"<tr>(.*?)</tr>", section, re.S)]
    assert cells[0] == ["Number", "Changed clubs", "Stayed", "Inside the range"]
    assert cells[1:] == [[LABELS[row["k"]], f"{row['r'][0]:.2f}", f"{row['r'][1]:.2f}", _pct(row["inside"])]
                         for row in index["lasting"]]
    rows = {row["k"]: row for row in index["lasting"]}
    most, few = rows["f3"], rows["p3"]
    assert (f"{most['n']:,} pairs of seasons with a change of club and {most['stayed']:,} without "
            f"(three-point %: {few['n']:,} and {few['stayed']:,})") in text
    assert (f"measured on the {most['checked']:,} moves from 2012-13 on ({few['checked']:,} for three-point %); "
            f"the ranges on the page are fitted on all {most['n']:,} ({few['n']:,})") in text
    inside = [row["inside"] for row in index["lasting"]]
    assert f"held between {_pct(min(inside))} and {_pct(max(inside))} of movers" in text
    quarters = [q for row in index["lasting"] for q in row["quarters"]]
    assert f"runs from {_pct(min(quarters))} to {_pct(max(quarters))}" in text


def test_about_shares_of_assisted_baskets_as_built():
    index = _index()
    _figures_apply(index)
    said = []
    for season in (2007, _finished(index)):
        roles = json.loads((DOCS.parent / "data_cache" / f"roles_{season}.json").read_text(encoding="utf-8")).values()
        said.append(f"{_pct(sum(a for a, _ in roles) / sum(b for _, b in roles))} in {_season(season)}")
    assert f"about {said[0]} and about {said[1]}" in _about()[2]


def test_about_says_how_to_read_the_figures():
    text = _about()[2]
    assert "under 20 minutes a game, or those with 20 or more" in text
    assert "as many minutes as he has" not in text and "a little lower" not in text
    assert "centres stay centres" in text and "also drift for those who stay" in text
    assert "wider for a higher number" in text
    assert "a guide, not a promise" in text


def test_about_moves_as_built():
    index = _index()
    _figures_apply(index)
    text = _about()[2]
    rows = {(r["when"], r["group"], r["kind"]): r for r in index["after"]}
    for when, title in (("during", "During a season"), ("between", "Between seasons")):
        for group, who in (("high", "20 minutes or more"), ("low", "under 20 minutes")):
            moved, stayed = rows[when, group, "moved"], rows[when, group, "stayed"]
            few = " (few cases)" if moved["n"] < 30 else ""     # as the page: MIN_CASES
            line = (f"{title}, {who}: {moved['less']:,} of {moved['n']:,} moves scored less{few}, typical change "
                    f"{moved['pts'][0]:+.1f} points a game; stayed, {stayed['less']:,} of {stayed['n']:,} player seasons "
                    f"scored less, typical change {stayed['pts'][0]:+.1f}")
            assert line in text, line
