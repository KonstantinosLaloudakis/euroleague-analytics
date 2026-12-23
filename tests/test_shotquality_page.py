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
