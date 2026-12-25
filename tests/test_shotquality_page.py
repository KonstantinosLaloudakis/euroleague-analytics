import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_shotquality_page_shell_and_scripts_in_order():
    html = _read("shotquality.html")
    assert '<nav class="site-nav" id="site-nav" aria-label="Main"></nav>' in html
    assert re.search(r'<header class="page-head">.*id="last-updated".*</header>', html, re.S)
    order = ["names.js", "nav.js", "scroll-hint.js", "constants.js", "player-links.js", "team-logos.js",
             "shotquality-core.js", "shot-battle.js", "shotquality.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)
    assert "about.html#shot-quality" in html
    assert "scroll-x" in _read("shotquality.js")


def test_shotquality_in_players_nav_after_shot_lab():
    js = _read("nav.js")
    assert "{ href: 'shotquality.html', text: 'Shot Quality' }" in js
    assert js.index("'shots.html'") < js.index("'shotquality.html'") < js.index("'moments.html'")


def test_shot_lab_links_to_shot_quality():
    html = _read("shots.html")
    assert 'href="shotquality.html"' in html
    assert "Expected points and shot-making since 2007-08: Shot Quality" in html


def test_shotquality_page_loads_season_file_lazily():
    js = _read("shotquality.js")
    assert "data/shots/index.json" in js
    assert "'data/shots/' + " in js


def test_careers_line_reads_players_file():
    js = _read("player.js")
    assert "hero-shots" in js and "data/shots/players.json" in js and "loadShotsLine" in js
    assert 'src="shotquality-core.js"' in _read("player.html")


def test_about_has_shot_quality_section_with_stability_numbers():
    import json
    html = _read("about.html")
    assert 'id="shot-quality"' in html and 'href="#shot-quality"' in html
    section = html[html.index('id="shot-quality"'):]
    section = section[:section.index("about-back")]
    st = json.loads((DOCS / "data/shots/index.json").read_text(encoding="utf-8"))["constants"]["stability"]
    assert f"{st['making']['r']:.2f}" in section and f"{st['quality']['r']:.2f}" in section
    assert str(st["making"]["n"]) in section
    assert "difficulty" not in section.lower() and "contested" not in section.lower()


def test_games_tab_and_caveat():
    html, js = _read("shotquality.html"), _read("shotquality.js")
    assert 'data-tab="games"' in html and 'src="shot-battle.js"' in html
    assert html.index('id="sq-tab-teams"') < html.index('id="sq-tab-games"') < html.index('id="sq-tab-league"')
    assert "does not see turnovers or offensive rebounds" in js
    assert "most of the expected margin comes from taking more shots" in js
    assert "won despite losing the shot battle by" in js and "upset" not in js.lower()
    assert "replay.html?season=" in js and "data/shots/games/" in js


def test_three_point_luck_tab_and_about_numbers():
    import json
    html, js, about = _read("shotquality.html"), _read("shotquality.js"), _read("about.html")
    assert 'data-tab="luck"' in html and "about.html#three-point-luck" in js
    section = about[about.index('id="three-point-luck"'):]
    section = section[:section.index("</ul>")]
    c = json.loads((DOCS / "data/shots/index.json").read_text(encoding="utf-8"))["constants"]
    for k in ("own3", "opp3", "own2", "opp2"):
        assert f"{c['making_carry'][k]['r']:.2f}" in section
    assert f"{c['making_carry']['own3']['n']} completed team-seasons" in section


def test_clock_card_and_about():
    import json
    import shot_timing as st
    js, core, about = _read("shotquality.js"), _read("shotquality-core.js"), _read("about.html")
    assert "data/shots/clock.json" in js and "about.html#shot-clock" in js and 'id="shot-clock"' in about
    d = json.loads((DOCS / "data/shots/clock.json").read_text(encoding="utf-8"))
    assert d["situations"] == st.SITUATIONS and d["zones"] == st.ZONES
    for k in st.SITUATIONS:
        assert re.search(rf"^    {k}: {{ label: ", core, re.M)
    for t in d["seasons"].values():
        assert sum(c[0] for r in t["rows"].values() for c in r.values()) == t["timed"] <= t["shots"]


def test_about_beyond_chance_figures():
    """About names the season its figures go up to, so they are computed from the seasons up to that one only. The
    nightly run cannot change them; `build_shot_quality.py --all` can, slightly (it pools every season's shots)."""
    import json
    import shot_quality as sq
    html = _read("about.html")
    section = html[html.index('id="beyond-chance"'):]
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", section[:section.index("</ul>")]))
    last = int(re.search(r"In (\d{4})-\d\d, \d+ of \d+ players", text).group(1))
    index = json.loads((DOCS / "data/shots/index.json").read_text(encoding="utf-8"))
    seasons = {s: json.loads((DOCS / f"data/shots/{s}.json").read_text(encoding="utf-8"))["players"]
               for s in index["seasons"] if s <= last}
    season = f"{last}-{(last + 1) % 100:02d}"

    q = [r for r in seasons[last] if r["q"]]
    out = sum(abs(r["pts"] - r["xpts"]) > sq.LUCK_Z * r["var"] ** .5 for r in q)
    marked = sum(bool(r.get("beyond")) for r in q)
    assert (f"In {season}, {out} of {len(q)} players were outside their luck range, where luck alone would put "
            f"about {round(len(q) / 20)}; {marked} is marked") in text.replace(" are marked", " is marked")

    careers = {}
    for rows in seasons.values():
        for r in rows:
            c = careers.setdefault(r["code"], {"fga": 0, "pts": 0, "xpts": 0, "var": 0, "seasons": 0})
            for k in ("fga", "pts", "xpts", "var"):
                c[k] += r[k]
            c["seasons"] += 1
    ranked = [c for c in careers.values() if c["fga"] >= index["constants"]["min_fga_career"]
              and c["seasons"] >= index["constants"]["min_seasons_career"]]
    sq.mark_beyond(ranked)
    above = sum(bool(c.get("beyond")) and c["pts"] > c["xpts"] for c in ranked)
    below = sum(bool(c.get("beyond")) and c["pts"] < c["xpts"] for c in ranked)
    assert (f"seasons up to {season}, {above + below} of {len(ranked)} ranked careers are marked: "
            f"{above} above expected and {below} below") in text

    chance = sq.chance_summary(seasons)
    fade, again = chance["fade"], chance["again"]
    assert (f"+{fade['now']:.2f} points a shot, then +{fade['next']:.2f} in the next one ({fade['n']} pairs") in text
    assert f"{round(again['share'] * 100)}% of the time ({again['n']} pairs)" in text

    # the comparison: below expected but inside the range, and above it the next season
    low = []
    for s, rows in seasons.items():
        following = {r["code"]: r for r in seasons.get(s + 1, []) if r["q"]}
        low += [following[r["code"]]["making"] > 0 for r in rows if r["q"] and r["code"] in following
                and -sq.luck_range(r["var"], r["fga"]) <= r["making"] < 0]
    assert (f"below expected but inside their range were above expected the next season "
            f"{round(100 * sum(low) / len(low))}% of the time ({len(low)} pairs)") in text
    assert not re.search(r"proven|lucky player|could be chance|\bskill\b|\breal\b", text, re.I)
