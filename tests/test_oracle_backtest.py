import json
from datetime import datetime

import pandas as pd

from calculate_adjusted_ratings import adjusted_net
from calculate_elo import STARTING_ELO, elo_ratings
from oracle_accuracy_tracker import backtest, games_before, neutral_games, round_of, round_starts
from oracle_model import forecast_net, game_forecast, team_split_stats

TEAMS = ['AAA', 'BBB', 'CCC', 'DDD']


def _season(n_rounds=4):
    """Round-robin-ish season: 2 games per round, one round per week."""
    pairs = [(('AAA', 'BBB'), ('CCC', 'DDD')), (('AAA', 'CCC'), ('BBB', 'DDD')),
             (('AAA', 'DDD'), ('BBB', 'CCC'))]
    rows, rounds, dates = [], {}, {}
    code = 1
    for r in range(1, n_rounds + 1):
        for i, (home, away) in enumerate(pairs[(r - 1) % 3]):
            home_pts = 85 + (TEAMS.index(away) - TEAMS.index(home)) * 4 + r
            rows.append({'GameCode': code, 'LocalTeam': home, 'RoadTeam': away,
                         'LocalScore': home_pts, 'RoadScore': 80,
                         'Winner': home if home_pts > 80 else away})
            rounds[code] = r
            dates[code] = datetime(2026, 10, 7 * r + i)
            code += 1
    return pd.DataFrame(rows), rounds, dates


def test_round_of_falls_back_for_unscheduled_games():
    assert round_of(7, {7: 3}) == 3
    assert round_of(385, {}) == 39


def test_games_before_cuts_at_round_start():
    results, rounds, dates = _season()
    played = results.assign(Round=[rounds[c] for c in results.GameCode],
                            Date=pd.to_datetime([dates[c] for c in results.GameCode]))
    start = pd.Timestamp(round_starts(rounds, dates)[3])
    assert set(games_before(played, 3, start).GameCode) == {1, 2, 3, 4}


def test_games_before_uses_round_when_date_missing():
    results, rounds, dates = _season()
    dates.pop(2)   # a round-1 game with no date still counts before round 3
    dates.pop(5)   # a round-3 game with no date does not
    played = results.assign(Round=[rounds[c] for c in results.GameCode],
                            Date=pd.to_datetime([dates.get(c) for c in results.GameCode]))
    start = pd.Timestamp(round_starts(rounds, dates)[3])
    assert set(games_before(played, 3, start).GameCode) == {1, 2, 3, 4}


def test_postponed_game_is_not_known_before_its_play_date():
    results, rounds, dates = _season()
    dates[1] = datetime(2026, 11, 30)   # round 1 game played after round 4 started
    played = results.assign(Round=[rounds[c] for c in results.GameCode],
                            Date=pd.to_datetime([dates[c] for c in results.GameCode]))
    start = pd.Timestamp(round_starts(rounds, dates)[3])
    assert 1 not in set(games_before(played, 3, start).GameCode)


def test_backtest_rates_each_round_from_earlier_games_only():
    results, rounds, dates = _season()
    records = backtest(results, rounds, dates, {})
    assert len(records) == len(results)
    assert all(r['KnownGames'] == 2 * (r['Round'] - 1) for r in records)

    # Flipping round 3 and 4 results changes nothing about the round 3 forecast
    flipped = results.copy()
    late = flipped.GameCode >= 5
    flipped.loc[late, 'LocalScore'] = 60
    flipped.loc[late, 'Winner'] = flipped.loc[late, 'RoadTeam']
    again = backtest(flipped, rounds, dates, {})
    r3 = [(r['GameCode'], r['HomeWinProb'], r['PredictedMargin']) for r in records if r['Round'] == 3]
    r3_again = [(r['GameCode'], r['HomeWinProb'], r['PredictedMargin']) for r in again if r['Round'] == 3]
    assert r3 == r3_again


def test_backtest_matches_formula_on_known_games():
    results, rounds, dates = _season()
    rec = next(r for r in backtest(results, rounds, dates, {}) if r['GameCode'] == 5)
    known = results[results.GameCode <= 4].assign(Round=[1, 1, 2, 2])
    adj = adjusted_net(known.to_dict('records'))
    elo, _ = elo_ratings(known.to_dict('records'))
    prob, margin = game_forecast('AAA', 'DDD', adj, elo, team_split_stats(known))
    assert rec['PredictedMargin'] == round(margin, 2)
    assert rec['HomeWinProb'] == round(prob, 1)


def test_backtest_discounts_three_point_luck_of_known_games():
    results, rounds, dates = _season()
    plain = backtest(results, rounds, dates, {})
    threes = results.assign(Local3M=14.0, Local3A=20.0, Road3M=6.0, Road3A=20.0)
    lucky = backtest(threes, rounds, dates, {})
    assert lucky[0] == plain[0]              # round 1: nothing known yet
    rec = next(r for r in lucky if r['GameCode'] == 5)
    known = threes[threes.GameCode <= 4].assign(Round=[1, 1, 2, 2])
    elo, _ = elo_ratings(known.to_dict('records'))
    prob, margin = game_forecast('AAA', 'DDD', forecast_net(known.to_dict('records')), elo, team_split_stats(known))
    assert rec['PredictedMargin'] == round(margin, 2)
    assert rec['PredictedMargin'] != next(r for r in plain if r['GameCode'] == 5)['PredictedMargin']


def test_elo_ratings_start_from_prior():
    games = [{'GameCode': 1, 'LocalTeam': 'AAA', 'RoadTeam': 'BBB',
              'LocalScore': 90, 'RoadScore': 80}]
    elo, history = elo_ratings(games, {'AAA': 1550})
    assert elo['AAA'] > 1550 and elo['BBB'] < STARTING_ELO
    assert history[0]['GameCode'] == 1
    assert elo_ratings([])[0] == {}


def test_adjusted_net_empty():
    assert adjusted_net([]) == {}


def test_first_round_uses_last_season_only():
    results, rounds, dates = _season()
    prior = {'AAA': 1450, 'BBB': 1560}
    rec = next(r for r in backtest(results, rounds, dates, prior) if r['GameCode'] == 1)
    prob, margin = game_forecast('AAA', 'BBB', {}, prior, {})
    assert rec['KnownGames'] == 0
    assert rec['PredictedMargin'] == round(margin, 2)
    assert rec['PredictedWinner'] == 'BBB'


def test_final_four_games_get_no_home_edge(tmp_path):
    path = tmp_path / 'schedule.json'
    assert neutral_games(str(path)) == set()
    path.write_text(json.dumps([{'gamecode': 'E2026_5', 'round': 'PO'}, {'gamecode': 'E2026_6', 'round': 'FF'}]))
    assert neutral_games(str(path)) == {6}

    results, rounds, dates = _season()
    home = {r['GameCode']: r for r in backtest(results, rounds, dates, {})}
    neutral = {r['GameCode']: r for r in backtest(results, rounds, dates, {}, neutral_games(str(path)))}
    assert neutral[6]['HomeWinProb'] < home[6]['HomeWinProb']
    assert {k: v for k, v in neutral.items() if k != 6} == {k: v for k, v in home.items() if k != 6}
