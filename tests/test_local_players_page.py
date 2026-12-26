import json
import re
from pathlib import Path

import pandas as pd
import pytest

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_local_players_page_head_nav_and_scripts():
    html = _read("local-players.html")
    assert "<title>Local Players — EuroLeague Analytics</title>" in html
    for tag in ('name="viewport"', 'name="theme-color"', 'name="description"', 'property="og:title"',
                'property="og:description"', 'property="og:image"', 'property="og:type"', 'rel="icon"'):
        assert tag in html, tag
    assert '<nav class="site-nav" id="site-nav" aria-label="Main"></nav>' in html
    assert re.search(r'<header class="page-head">.*<h1[^>]*>Local Players</h1>.*id="last-updated".*</header>', html, re.S)
    order = ["names.js", "nav.js", "constants.js", "team-logos.js", "club-links.js", "season-links.js", "player-links.js",
             "error-state.js", "clubs-core.js", "club-ui.js", "line-chart.js", "local-players-core.js", "local-players.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)
    for script in re.findall(r'<script src="([^"]+\.js)"', html):
        assert (DOCS / script).exists(), script


def test_local_players_is_in_the_history_menu_after_greatest_teams():
    js = _read("nav.js")
    assert re.search(r"'greatest-teams\.html', text: 'Greatest Teams',[^}]*\},\s*\{ href: 'local-players\.html', text: 'Local Players'", js)


# ── About ──
# The quoted figures cover the finished seasons About names. The season being played changes none of them; once a later
# season is finished, About still reads true because it names its seasons, and the figures are not checked until it does.

NAMED = re.compile(r"finished seasons from (\d{4}-\d\d) to (\d{4}-\d\d)")


def season(year):
    return f"{year}-{(year + 1) % 100:02d}"


def pct(share):
    return f"{share * 100:.1f}%"


def about_section():
    """The text of About's section, without markup."""
    html = _read("about.html").split('<div class="about-section" id="local-players">')[1].split('<p class="about-back">')[0]
    text = re.sub(r"<[^>]+>", "", html).replace("&rsquo;", "'").replace("&mdash;", "-")
    return re.sub(r"\s+", " ", text)


def local_index():
    return json.loads(_read("data/local_players/index.json"))


def named_seasons():
    """(index, its finished seasons), or a skip once it has a later finished season than About names."""
    index, named = local_index(), NAMED.search(about_section())
    finished = [s for s in index["seasons"] if s != index["open"]]
    assert named.group(1) == season(finished[0])
    if named.group(2) != season(finished[-1]):
        assert named.group(2) < season(finished[-1])
        pytest.skip("About's figures are from before the latest finished season")
    return index, finished


def test_about_has_the_section_listed_and_linked():
    html = _read("about.html")
    assert "<h3>Local Players</h3>" in html
    contents = html.split('id="about-contents"')[1].split("</nav>")[0]
    assert contents.index('href="#starts"') < contents.index('href="#local-players"') < contents.index('href="#projections"')
    assert html.index('id="starts"') < html.index('id="local-players"') < html.index('id="projections"')
    pages = html.split('id="dashboard-pages"')[1].split("</ul>")[0]
    names = re.findall(r'<span class="metric-name">([^<]*)</span>', pages)
    assert names.index("Greatest Teams") + 1 == names.index("Local Players") == names.index("Awards") - 1
    assert 'href="#local-players"' in pages
    clubs_line = next(li for li in pages.split("<li>") if '<span class="metric-name">Clubs</span>' in li)
    assert "local players" in clubs_line and "A club's season page also says" in clubs_line.replace("&rsquo;", "'")


def steady_words(index, finished):
    """Over the finished seasons: in the first days of a new one not every club has played yet."""
    every = all(sum(c["t"] == t and c["s"] in finished for c in index["clubs"]) == len(finished) for t in index["steady"])
    return f"{len(index['steady'])} clubs that {'played every season' if every else 'have missed one season at most'}"


def test_about_on_the_trend():
    (index, finished), text = named_seasons(), about_section()
    trend = {r["s"]: r for r in index["trend"] if r["s"] in finished}
    first, last = trend[finished[0]], trend[finished[-1]]
    top = max(trend.values(), key=lambda r: r["b"])
    a, z = season(first["s"]), season(last["s"])
    usa = lambda s: dict(index["origins"][str(s)])["USA"]
    for line in (f"finished seasons from {a} to {z}",
                 f"Local players by birth had {pct(first['b'])} of the minutes in {a}.",
                 f"The highest share was {pct(top['b'])}, in {season(top['s'])}.",
                 f"In {z} it was {pct(last['b'])}.",
                 f"By nationality the share was {pct(first['n'])} in {a} and {pct(last['n'])} in {z}.",
                 f"The {steady_words(index, finished)} had {pct(first['st'])} by birth in {a} and {pct(last['st'])} in {z}.",
                 f"Players born in the USA had {pct(usa(first['s']))} of the minutes in {a} and {pct(usa(last['s']))} in {z}."):
        assert line in text, line


def test_about_on_unknown_birth_countries():
    (index, finished), text = named_seasons(), about_section()
    unknown = [u for u in index["unknown"] if u["s"] in finished]
    last = season(max(u["s"] for u in unknown))
    n = len({u['p'] for u in unknown})
    who = "player has" if n == 1 else "players have"
    assert f"{n} {who} no known birth country, all in seasons up to {last}." in text
    most = 0
    for s in {u["s"] for u in unknown}:
        minutes = pd.read_csv(DOCS.parent / "data_cache" / f"player_games_{s}.csv", usecols=["minutes"])["minutes"]
        most = max(most, sum(u["m"] for u in unknown if u["s"] == s) / minutes[minutes > 0].sum())
    quoted = float(re.search(r"never had more than ([\d.]+)% of a season's minutes", text).group(1))
    assert quoted - .1 < most * 100 <= quoted


def test_about_states_the_rules_as_built():
    text = about_section()
    for phrase in ("born in the club's country", "not about where a player was trained", "whose birth country is known",
                   "playoffs included", "annulled", "one nationality per player, today's", "Sarajevo",
                   "Monaco counts France as well, because the club plays in the French league.",
                   "Dubai's country is the United Arab Emirates.",
                   "all clubs' local minutes out of all minutes of players whose birth country is known",
                   "Birth countries come from the league's player list. Where it had none or a wrong one, often the "
                   "player's nationality, we filled it in or corrected it from Wikidata and Wikipedia.",
                   "Kosovo counts as a country, as it does in the league's own list.", "Rytis Davidovicius", "from our own data",
                   "no claim about whether local players help a team"):
        assert phrase in text, phrase
    assert not re.search(r"foreigner|home-?grown", text, re.I)
