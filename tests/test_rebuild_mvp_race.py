import pandas as pd

from calculate_mvp_scores import FINAL_COLS, compute_mvp_rankings
from calculate_wpa import summarize_wpa
from parse_mvp_data import compute_standings
from rebuild_mvp_race import games_through, schedule_rounds


def test_schedule_rounds_keeps_played_regular_season():
    schedule = [
        {'round': 'RS', 'played': 'true', 'gamecode': 'E2026_7', 'gameday': '1'},
        {'round': 'RS', 'played': 'false', 'gamecode': 'E2026_200', 'gameday': '20'},
        {'round': 'PO', 'played': 'true', 'gamecode': 'E2026_390', 'gameday': '39'},
    ]
    assert schedule_rounds(schedule) == {7: 1}


def test_games_through():
    assert games_through({1: 1, 2: 1, 11: 2, 21: 3}, 2) == {1, 2, 11}


def test_compute_standings():
    results = [
        {'GameCode': 1, 'LocalTeam': 'OLY', 'RoadTeam': 'PAN', 'Winner': 'OLY'},
        {'GameCode': 2, 'LocalTeam': 'PAN', 'RoadTeam': 'OLY', 'Winner': 'OLY'},
        {'GameCode': 390, 'LocalTeam': 'PAN', 'RoadTeam': 'OLY', 'Winner': 'PAN'},
    ]
    s = compute_standings(results)
    assert s['OLY'] == {'W': 2, 'L': 0, 'GP': 2, 'WinPct': 1.0}
    assert s['PAN'] == {'W': 0, 'L': 2, 'GP': 2, 'WinPct': 0.0}


def test_summarize_wpa_with_too_few_plays_is_empty():
    plays = pd.DataFrame({'Gamecode': [1], 'PLAYER': ['A'], 'CODETEAM': ['OLY'], 'WPA': [1.0]})
    assert summarize_wpa(plays).empty


def _games(players):
    rows = []
    for code, team, gp, pir in players:
        for g in range(1, gp + 1):
            rows.append({'PlayerCode': code, 'PlayerName': code, 'TeamCode': team,
                         'GameCode': g, 'GmSc': pir, 'PIR': pir + g % 2, 'PTS': pir,
                         'Seconds': 600})
    return pd.DataFrame(rows)


def test_rankings_empty_before_anyone_has_five_games():
    out = compute_mvp_rankings(_games([('A', 'OLY', 4, 20)]), {'OLY': {'GP': 4, 'WinPct': 1.0}},
                               pd.DataFrame(), {})
    assert out.empty and list(out.columns) == FINAL_COLS


def test_rankings_apply_availability():
    games = _games([('A', 'OLY', 10, 20), ('B', 'PAN', 5, 20), ('C', 'PAN', 10, 10)])
    standings = {'OLY': {'GP': 10, 'WinPct': 0.5}, 'PAN': {'GP': 10, 'WinPct': 0.5}}
    out = compute_mvp_rankings(games, standings, pd.DataFrame(), {}).set_index('PlayerName')
    assert out.loc['A', 'Availability'] == 1.0
    assert round(out.loc['B', 'Availability'], 3) == round((5 / 8) ** 0.5, 3)
    # Same per-game numbers, but B missed half the games.
    assert out.loc['A', 'MVP_Score'] > out.loc['B', 'MVP_Score']
