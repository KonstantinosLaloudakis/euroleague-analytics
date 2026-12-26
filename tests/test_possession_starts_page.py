import json
import re
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_possession_starts_page_head_nav_and_scripts():
    html = _read("possession-starts.html")
    assert "<title>How Possessions Start — EuroLeague Analytics</title>" in html
    for tag in ('name="viewport"', 'name="theme-color"', 'name="description"', 'property="og:title"',
                'property="og:description"', 'property="og:image"', 'property="og:type"', 'rel="icon"'):
        assert tag in html, tag
    assert '<nav class="site-nav" id="site-nav" aria-label="Main"></nav>' in html
    assert re.search(r'<header class="page-head">.*<h1[^>]*>How Possessions Start</h1>.*id="last-updated".*</header>', html, re.S)
    assert "plotly" not in html.lower()
    order = ["names.js", "nav.js", "constants.js", "team-logos.js", "club-links.js", "error-state.js", "clubs-core.js", "club-ui.js",
             "line-chart.js", "possession-starts-core.js", "possession-starts.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)
    for script in re.findall(r'<script src="([^"]+\.js)"', html):
        assert (DOCS / script).exists(), script


def test_possession_starts_is_in_the_teams_menu_after_pace():
    assert re.search(r"'pace\.html', text: 'Pace',[^}]*\},\s*\{ href: 'possession-starts\.html', text: 'How Possessions Start'", _read("nav.js"))


def test_pace_and_timeouts_link_to_the_page():
    assert _read("pace.html").count('href="possession-starts.html"') == 1
    assert _read("timeouts.js").count('href="possession-starts.html"') == 1


# ── About ──
# The quoted figures cover the finished seasons About names. The season being played changes none of them; once a later
# season is finished, About still reads true because it names its seasons, and the figures are not checked until it does.

NAMED = re.compile(r"finished seasons from (\d{4}-\d\d) to (\d{4}-\d\d)")
KINDS = {"steal": "Starts with a steal", "turnover": "After another turnover", "rebound": "After a defensive rebound",
         "score": "After the opponent scores", "timeout": "After its own timeout"}


def season(year):
    return f"{year}-{(year + 1) % 100:02d}"


def percent(share):
    """A whole percentage, halves up as on the page."""
    return f"{int(share * 100 + 0.5 + 1e-9)}%"


def about_section():
    """The text of About's section, without markup."""
    html = _read("about.html").split('<div class="about-section" id="possession-starts">')[1].split('<p class="about-back">')[0]
    text = re.sub(r"<[^>]+>", "", html).replace("&rsquo;", "'").replace("&mdash;", "-").replace("&ndash;", "-")
    return re.sub(r"\s+", " ", text)


def data(name):
    return json.loads(_read(f"data/possession_starts/{name}.json"))


def figures():
    """(index, its finished seasons' rows, their season files), or a skip once a later season is finished than About names."""
    index, named = data("index"), NAMED.search(about_section())
    rows = [r for r in index["seasons"] if not (index["open"] and r["s"] == index["season"])]
    assert named.group(1) == season(rows[0]["s"])
    if named.group(2) != season(rows[-1]["s"]):
        assert named.group(2) < season(rows[-1]["s"])
        pytest.skip("About's figures are from before the latest finished season")
    return index, rows, [data(r["s"]) for r in rows]


def test_about_has_the_section_listed_and_linked():
    html = _read("about.html")
    assert "<h3>How Possessions Start</h3>" in html
    contents = html.split('id="about-contents"')[1].split("</nav>")[0]
    assert contents.index('href="#pace-and-possessions"') < contents.index('href="#possession-starts"') < contents.index('href="#data-pipeline"')
    assert html.index('id="pace-and-possessions"') < html.index('id="possession-starts"') < html.index('id="data-pipeline"')
    pages = html.split('id="dashboard-pages"')[1].split("</ul>")[0]
    line = next(li for li in pages.split("<li>") if '<span class="metric-name">How Possessions Start</span>' in li)
    assert 'href="possession-starts.html"' in line and 'href="#possession-starts"' in line
    pace = html.split('id="pace-and-possessions"')[1].split('<p class="about-back">')[0]
    assert pace.count('href="#possession-starts"') == 1


def test_about_on_each_kind_of_start():
    (index, rows, files), text = figures(), about_section()
    last, z = files[-1], season(rows[-1]["s"])
    every = sum(c["n"] for f in files for c in f["league"].values())
    last_n = sum(c["n"] for c in last["league"].values())
    for start, name in KINDS.items():
        cells = [f["league"][start] for f in files]
        n, pts = sum(c["n"] for c in cells), sum(c["pts"] for c in cells)
        x = sum(c["x"] * c["n"] for c in cells) / sum(c["n"] for c in cells)
        mine = last["league"][start]
        line = (f"{name} - {percent(n / every)} of possessions ({percent(mine['n'] / last_n)} in {z}), "
                f"{pts / n:.2f} points each ({mine['pts'] / mine['n']:.2f}). "
                f"First shot after {index['all']['league'][start]['sec']} seconds ({mine['sec']}). "
                f"Shot value {x:.2f} ({mine['x']:.2f}).")
        assert line in text, line


def test_about_on_second_chances_and_missed_shots():
    (index, rows, files), text = figures(), about_section()
    last, z = files[-1], season(rows[-1]["s"])
    n, pts = (sum(f["second"][k] for f in files) for k in ("n", "pts"))
    every = sum(c["n"] for f in files for c in f["league"].values())
    timed = [f for f in files if f["timed"]]

    def quick(cells):
        return tuple(percent(cells[zone]) for zone in ("three", "mid", "rim"))

    def worth(seasons):
        return tuple(f"{sum(f['misses'][zone]['pts'] for f in seasons) / sum(f['misses'][zone]['n'] for f in seasons):.2f}"
                     for zone in ("three", "mid", "rim"))

    a = quick({zone: sum(r["misses"][zone][2] for r in rows if r["misses"][zone][2] is not None)
               / sum(r["misses"][zone][3] for r in rows if r["misses"][zone][2] is not None)
               for zone in ("three", "mid", "rim")})
    b = quick({zone: c["quick"] for zone, c in last["misses"].items()})
    p, q = worth(timed), worth([last])
    for line in (f"{percent(n / every)} of possessions had an offensive rebound, and from that rebound on they scored {pts / n:.2f} "
                 f"points each ({last['second']['pts'] / last['second']['n']:.2f} in {z}).",
                 f"Since {season(timed[0]['season'])}, after a missed three (the long rebounds), {a[0]} of first shots came within 8 seconds, "
                 f"against {a[1]} after a miss from mid-range and {a[2]} after a miss at the rim ({b[0]}, {b[1]} and {b[2]} in {z}).",
                 f"Those possessions scored {p[0]}, {p[1]} and {p[2]} points ({q[0]}, {q[1]} and {q[2]} in {z})."):
        assert line in text, line


def test_about_on_what_repeats_and_the_gap_to_the_pace_page():
    (index, rows, _), text = figures(), about_section()
    often = [index["stability"]["often"][s] for s in KINDS]
    worth = [index["stability"]["worth"][s] for s in KINDS]
    side = "below" if index["gap"] < 1 else "above"
    for line in (f"finished seasons from {season(rows[0]['s'])} to {season(rows[-1]['s'])}",
                 f"How often a team got a start repeated well: between {min(often):.2f} and {max(often):.2f}.",
                 f"What it scored after that start, compared with its own average, hardly did: {max(worth):.2f} or less.",
                 "So how often a team gets each start is something it mostly keeps doing; how well it scores after it is not.",
                 f"the count is {abs(1 - index['gap']):.1%} {side} the estimate on average"):
        assert line in text, line


def test_about_states_the_rules_as_built():
    text = about_section()
    for phrase in ("GN Basketball Intelligence", "the numbers are our own", "Points per possession", "garbage time",
                   "last 24 seconds of a period", "last 2 minutes of the 4th quarter", "overtime", "playoffs included",
                   "annulled", "The margin counts every possession", "whatever came before", "An offensive rebound keeps the possession going",
                   "only whole minutes", "does not say that the start caused the points"):
        assert phrase in text, phrase


def test_more_games_of_the_open_season_change_nothing_about_quotes(monkeypatch):
    """What a nightly run can change: the open season's file and row, and the sums over all seasons."""
    index, real = data("index"), data
    if not index["open"]:
        pytest.skip("no season is being played")

    def nightly(name):
        d = real(name)
        if name == "index":
            row = d["seasons"][-1]
            row["league"] = {k: [n * 3 + 7, pts * 2 + 1] for k, (n, pts) in row["league"].items()}
            row["misses"] = {z: [v[0] * 3 + 7, v[1] * 2 + 1, v[3] * 3, v[3] * 3 + 500] for z, v in row["misses"].items()}
            for cell in list(d["all"]["league"].values()):
                cell.update(n=cell["n"] * 2, pts=cell["pts"] * 3, x=9.99)     # sec is fixed
            d["all"]["second"] = {"n": 1, "pts": 9}
            d["all"]["misses"] = {z: {"n": 1, "pts": 9, "quick": 0.999} for z in d["all"]["misses"]}
        elif name == str(index["season"]):
            raise AssertionError("About's tests read the open season's file")
        return d

    monkeypatch.setitem(globals(), "data", nightly)
    test_about_on_each_kind_of_start()
    test_about_on_second_chances_and_missed_shots()
    test_about_on_what_repeats_and_the_gap_to_the_pace_page()
