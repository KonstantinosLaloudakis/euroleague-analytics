import json
import re
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_starts_page_head_nav_and_scripts():
    html = _read("starts.html")
    assert "<title>Is It Real Yet? — EuroLeague Analytics</title>" in html
    for tag in ('name="viewport"', 'name="theme-color"', 'name="description"', 'property="og:title"',
                'property="og:description"', 'property="og:image"', 'property="og:type"', 'rel="icon"'):
        assert tag in html, tag
    assert '<nav class="site-nav" id="site-nav" aria-label="Main"></nav>' in html
    assert re.search(r'<header class="page-head">.*<h1[^>]*>Is It Real Yet\?</h1>.*id="last-updated".*</header>', html, re.S)
    assert 'href="index.html#tab-standings"' in html   # this season's odds; Title Race shows the last playoffs
    order = ["names.js", "nav.js", "constants.js", "team-logos.js", "club-links.js", "season-links.js", "error-state.js",
             "clubs-core.js", "club-ui.js", "starts-core.js", "starts.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)
    for script in re.findall(r'<script src="([^"]+\.js)"', html):
        assert (DOCS / script).exists(), script


def test_starts_is_in_the_season_menu_after_title_race():
    js = _read("nav.js")
    assert re.search(r"'title-race\.html', text: 'Title Race',[^}]*\},\s*\{ href: 'starts\.html', text: 'Is It Real Yet\?'", js)


# ── About ──
# The quoted figures belong to the period About names. The open season changes nothing in them; once it has a champion it
# joins the sample, and About, a season behind, still reads true because it names its seasons. Update About then.

PERIOD = re.compile(r"(\d+) team-seasons from (\d{4}-\d\d) to (\d{4}-\d\d)")


def season(year):
    return f"{year}-{(year + 1) % 100:02d}"


def pct(share):
    return f"{int(share * 100 + 0.5)}%"


def about_section():
    """The text of About's section, without markup."""
    html = _read("about.html").split('<div class="about-section" id="starts">')[1].split('<p class="about-back">')[0]
    text = re.sub(r"<[^>]+>", "", html).replace("&rsquo;", "'").replace("&ndash;", "-")
    return re.sub(r"\s+", " ", text)


def starts_index():
    return json.loads(_read("data/starts/index.json"))


def figures_of_the_named_period():
    """The index, or a skip once it covers a later season than About names."""
    index, named = starts_index(), PERIOD.search(about_section())
    if named.group(3) != season(index["seasons"][-1]):
        pytest.skip("About's figures are from before the latest finished season")
    return index


def test_about_has_the_section_listed_and_linked():
    html = _read("about.html")
    assert "<h3>Is It Real Yet?</h3>" in html
    contents = html.split('id="about-contents"')[1].split("</nav>")[0]
    assert contents.index('href="#greatest-teams"') < contents.index('href="#starts"') < contents.index('href="#projections"')
    assert html.index('id="greatest-teams"') < html.index('id="starts"') < html.index('id="projections"')
    assert html.count('href="#starts"') >= 3          # contents, the list of pages, Seasons
    assert 'href="starts.html"' in html


def test_about_names_the_seasons_its_figures_cover():
    index, named = starts_index(), PERIOD.search(about_section())
    assert named, "About must say how many team-seasons from which seasons"
    assert named.group(2) == season(index["seasons"][0])
    assert named.group(3) <= season(index["seasons"][-1])


def test_about_quotes_the_curve():
    index, text = figures_of_the_named_period(), about_section()
    assert int(PERIOD.search(text).group(1)) == len(index["teams"])
    at = {p["n"]: p for p in index["curve"]}
    for key, name in (("rec", "Record"), ("net", "Net rating")):
        line = f"{name}: {pct(at[5][key][0])} after 5 games, {pct(at[10][key][0])} after 10 and {pct(at[20][key][0])} after 20."
        assert line in text, line


def test_about_on_the_shape_of_the_curve():
    index, text = figures_of_the_named_period(), about_section()
    at = {p["n"]: p for p in index["curve"]}
    assert "at every point from 1 to 20 games" in text
    assert all(p["net"][0] > p["rec"][0] for p in index["curve"]) and len(at) == 20
    assert "at 14 games the record's share is lower than at 12" in text
    assert at[14]["rec"][0] < at[12]["rec"][0]


def test_about_states_the_rules_as_built():
    index, text = starts_index(), about_section()
    for phrase in ("wins within one", f"at least {index['min_left']} games", f"fewer than {index['min_similar']}",
                   "middle 8 in 10", "play-in is not enough", f"from {index['first']} games", "not a forecast", "injuries", "rough guide",
                   "GN Basketball Intelligence", "Not adjusted for opponents", "club page"):
        assert phrase in text, phrase
    assert not re.search(r"chance|probability|\bwill\b", text, re.I)
