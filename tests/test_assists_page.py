import json
import re
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parent.parent / "docs"
ASSISTS = DOCS / "data" / "assists"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def _json(name):
    return json.loads((ASSISTS / name).read_text(encoding="utf-8"))


def test_the_page_has_the_season_menu_the_card_and_its_core():
    html = _read("network.html")
    for part in ('id="season-select"', 'id="land-card"', 'id="land-table"', ">Where assists land</h3>"):
        assert part in html, part
    assert html.index('src="assists-core.js"') < html.index('src="network.js"')
    assert "all 20" not in html
    assert not (DOCS / "data" / "current" / "assist_network.json").exists()
    assert "data/assists/" in _read("network.js") and "assist_network" not in _read("network.js")


def test_the_page_never_judges_the_passer():
    text = (_read("network.html") + _read("network.js") + _read("assists-core.js")).lower()
    for phrase in ("passing quality", "best passer", "better shots"):
        assert phrase not in text, phrase


# ── About ──
# The figures of the latest finished season About names, and how much of a passer's number lasted up to then. Once a later
# season is finished, About still reads true because it names its seasons, and they are not checked until it does.


def about_section():
    """The text of About's section, without markup."""
    html = _read("about.html").split('<div class="about-section" id="assists">')[1].split('<p class="about-back">')[0]
    return " ".join(re.sub(r"<[^>]+>", " ", html).replace("&rsquo;", "’").replace("&ndash;", "–").split())


def test_about_has_the_section_and_links_to_it():
    html = _read("about.html")
    assert '<li><a href="#assists">Where Assists Land</a></li>' in html
    assert 'href="network.html"' in about_raw()
    assert re.search(r"Playmaking Network</span>.{0,900}href=\"#assists\"", html)


def about_raw():
    return _read("about.html").split('<div class="about-section" id="assists">')[1].split('<p class="about-back">')[0]


def test_about_quotes_the_built_figures():
    text = about_section()
    year = int(re.search(r"In (\d{4})-\d\d, the latest finished season", text).group(1))
    index = _json("index.json")
    finished = index["seasons"][:-1] if index["open"] else index["seasons"]
    if finished[-1] != year:
        pytest.skip(f"a later season than {year} is finished; About still names its season")
    file = _json(f"{year}.json")
    league = file["league"]
    assert f"an assisted basket came from a spot worth {league['exp']:.2f} points on average, a basket without an assist {league['unassisted']:.2f}" in text
    rim, corner, above, mid = league["worth"]
    assert f"rim {rim:.2f}, corner three {corner:.2f}, other three {above:.2f}, mid-range {mid:.2f}" in text
    share = sum(league["assisted"]) / sum(league["baskets"])
    assert f"{round(100 * share)}% of baskets were assisted" in text
    listed = [p["exp"] for p in file["players"].values()]
    assert f"the {len(listed)} listed players ranged from {min(listed):.2f} to {max(listed):.2f}" in text
    same, moved = index["lasting"]["same"], index["lasting"]["moved"]
    assert f"{same[0]:.2f} for passers who stayed at their club ({same[1]} pairs of seasons)" in text
    assert f"{moved[0]:.2f} for those at another club ({moved[1]} pairs)" in text
