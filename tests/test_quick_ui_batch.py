"""Static checks for the quick UI fix batch."""
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_lineups_uses_surname_on_phones():
    assert "PlayerNames.surname(" in _read("lineups.js")
    assert "@media (max-width: 640px)" in _read("lineups.html")


def test_players_filters_selects_not_full_width_on_phones():
    assert ".players-filters select { min-width: 100%; }" not in _read("players.html")


def test_replay_charts_phone_layout():
    js = _read("app.js")
    assert "matchMedia('(max-width: 640px)')" in js
    assert js.count("_phoneLayout(layout)") >= 2


def test_records_legend_not_hardcoded_slate():
    assert "#334155" not in _read("records.html")


def test_season_banner_links_styled():
    assert ".season-banner a" in _read("style.css")


def test_shots_vs_avg_league_dash():
    js = _read("shots.js")
    assert "renderZoneTable(zones, label)" in js
    assert "const isLeague = label === 'League Average'" in js
    assert "!isLeague && att >= 5" in js


def test_recap_odds_delta_rounds_before_sign():
    assert "const diff = +(after - before).toFixed(1) || 0;" in _read("playoffs.js")


def test_playoffs_and_gc_load_team_logos():
    for html, page in (("playoffs.html", "playoffs.js"), ("game-control.html", "game-control.js")):
        text = _read(html)
        assert 'src="team-logos.js"' in text
        assert text.index('src="team-logos.js"') < text.index(f'src="{page}"')


def test_gc_no_colour_dots():
    assert "border-radius:50%;background:${color}" not in _read("game-control.js")


def test_bracket_seed_logo_and_fit():
    js = _read("playoffs.js")
    assert "TeamLogos.html(" in js
    assert "function fitSeedNames" in js
    assert "fitSeedNames();" in js


def test_fit_seed_names_repeats_until_stable():
    js = _read("playoffs.js")
    body = js[js.index("function fitSeedNames"):js.index("function renderMatchup")]
    assert "for (let pass" in body and "changed" in body


def test_phone_select_min_width_and_tablet_bracket_column():
    assert "min-width: 0; width: auto; }" not in _read("players.html")
    assert "min-width: 7.5rem; width: auto;" in _read("players.html")
    assert ".bracket-round { min-width: 170px; }" not in _read("playoffs.html")
