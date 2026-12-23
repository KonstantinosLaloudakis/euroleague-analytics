import json
import math

import pandas as pd

from calculate_adjusted_ratings import adjusted_net
from fit_oracle_model import fit, season_games, walk_forward_features
from oracle_model import (COEFS_PATH, THREE_COLUMNS, add_season_threes, add_threes, adj_weight, discount_threes,
                          forecast_net, game_forecast, load_coefs)

COEFS = {'intercept': 0.6, 'adj': 0.05, 'elo': 0.16, 'k_games': 6, 'points_per_logit': 6.4}


def _stats(net_h=0, net_a=0, gp=10):
    return {'H': {'Net': net_h, 'GP': gp}, 'A': {'Net': net_a, 'GP': gp}}


def test_equal_teams_get_home_edge_only():
    prob, margin = game_forecast('H', 'A', {'H': 0, 'A': 0}, {'H': 1500, 'A': 1500}, _stats(), COEFS)
    assert math.isclose(prob, 100 / (1 + math.exp(-0.6)))
    assert math.isclose(margin, 0.6 * 6.4)


def test_adjusted_gap_trusted_by_games_played():
    adj = {'H': 10, 'A': 0}
    elo = {'H': 1500, 'A': 1500}
    p0, _ = game_forecast('H', 'A', adj, elo, _stats(gp=0), COEFS)
    p6, m6 = game_forecast('H', 'A', adj, elo, _stats(gp=6), COEFS)
    p_many, _ = game_forecast('H', 'A', adj, elo, _stats(gp=600), COEFS)
    assert math.isclose(m6, (0.6 + 0.05 * 10 * 0.5) * 6.4)
    assert p0 < p6 < p_many
    assert adj_weight(0, 6) == 0.0 and adj_weight(6, 6) == 0.5


def test_margin_always_agrees_with_pick():
    for elo_gap in (-300, -60, -20, 0, 20, 300):
        prob, margin = game_forecast('H', 'A', {}, {'H': 1500 + elo_gap, 'A': 1500}, _stats(gp=0), COEFS)
        assert (prob >= 50) == (margin >= 0)


def test_missing_teams_fall_back():
    prob, _ = game_forecast('X', 'Y', {}, {}, {}, COEFS)
    assert math.isclose(prob, 100 / (1 + math.exp(-0.6)))


def test_committed_coefficients_are_sane():
    c = load_coefs()
    assert set(COEFS) <= set(c)
    assert c['adj'] > 0 and c['elo'] > 0 and 55 < c['fit']['home_win_equal_teams'] < 75
    with open(COEFS_PATH, encoding='utf-8') as f:
        assert json.load(f)['seasons']


def _player_games():
    threes = {'AAA': (10, 20), 'BBB': (5, 20), 'CCC': (8, 20), 'DDD': (7, 20)}
    rows = []
    games = [(1, '2020-10-01', 'RS', 1, 'AAA', 'BBB', 90, 80), (2, '2020-10-01', 'RS', 1, 'CCC', 'DDD', 70, 75),
             (3, '2020-10-08', 'RS', 2, 'AAA', 'CCC', 88, 80), (4, '2020-10-08', 'RS', 2, 'BBB', 'DDD', 80, 82),
             (5, '2021-04-20', 'PO', 1, 'AAA', 'DDD', 85, 70)]
    for gc, date, phase, rnd, h, a, hp, ap in games:
        for team, opp, home, tp, op in ((h, a, True, hp, ap), (a, h, False, ap, hp)):
            rows.append({'gamecode': gc, 'date': date, 'phase': phase, 'round': rnd, 'team': team, 'opp': opp,
                         'home': home, 'team_pts': tp, 'opp_pts': op,
                         'fg3m': threes[team][0], 'fg3a': threes[team][1]})
    return pd.DataFrame(rows)


def test_discount_keeps_half_of_three_point_luck():
    games = [{'LocalTeam': 'AAA', 'RoadTeam': 'BBB', 'LocalScore': 90, 'RoadScore': 80, 'Round': 1,
              'Local3M': 12, 'Local3A': 20, 'Road3M': 4, 'Road3A': 20}]   # league rate 16/40
    out = discount_threes(games, 0.5)[0]
    assert out['LocalScore'] == 90 - 0.5 * 3 * 4 and out['RoadScore'] == 80 + 0.5 * 3 * 4
    assert games[0]['LocalScore'] == 90      # the input is not changed
    assert discount_threes(games, 1)[0]['LocalScore'] == 90


def test_discount_leaves_games_without_threes_alone():
    base = {'LocalTeam': 'AAA', 'RoadTeam': 'BBB', 'LocalScore': 90, 'RoadScore': 80, 'Round': 1}
    full = {**base, 'Local3M': 12, 'Local3A': 20, 'Road3M': 4, 'Road3A': 20}
    half_missing = {**full, 'Road3M': float('nan'), 'Road3A': float('nan')}
    out = discount_threes([full, base, half_missing])
    assert out[0]['LocalScore'] == 84        # the league rate comes from the complete game only
    assert [(g['LocalScore'], g['RoadScore']) for g in out[1:]] == [(90, 80), (90, 80)]
    assert discount_threes([base]) == [base] and discount_threes([]) == []


def test_forecast_net_equals_the_published_rating_without_box_scores():
    games = season_games(_player_games()).drop(columns=THREE_COLUMNS).to_dict('records')
    assert forecast_net(games) == adjusted_net(games)
    games = season_games(_player_games()).to_dict('records')
    assert forecast_net(games, 1) == adjusted_net(games)
    lucky = forecast_net(games)
    assert lucky['AAA'] < adjusted_net(games)['AAA'] and lucky['BBB'] > adjusted_net(games)['BBB']


def test_add_threes_sums_players_and_marks_missing_games():
    pg = pd.concat([_player_games(), _player_games()])    # two players a side
    games = pd.DataFrame({'GameCode': [1, 99], 'LocalTeam': ['AAA', 'AAA'], 'RoadTeam': ['BBB', 'BBB']})
    out = add_threes(games, pg)
    assert list(out.loc[0, THREE_COLUMNS]) == [20, 40, 10, 40]
    assert out.loc[1, THREE_COLUMNS].isna().all()


def test_add_season_threes_without_a_cache_returns_the_games(tmp_path, capsys):
    games = pd.DataFrame({'GameCode': [1], 'LocalTeam': ['AAA'], 'RoadTeam': ['BBB']})
    assert add_season_threes(games, 1999, tmp_path) is games
    assert 'not found' in capsys.readouterr().out
    assert add_season_threes(pd.DataFrame(), 1999, tmp_path).empty     # before the first game


def test_season_games_orders_rounds_across_phases():
    g = season_games(_player_games())
    assert list(g['Round']) == [1, 1, 2, 2, 3]
    assert list(g['LocalTeam']) == ['AAA', 'CCC', 'AAA', 'BBB', 'AAA']


def test_walk_forward_features_use_only_earlier_games():
    f = walk_forward_features(season_games(_player_games()), {'AAA': 1550})
    assert list(f['games']) == [0, 0, 1, 1, 2]
    assert f['elo_diff'][0] == 50          # round 1: last season's Elo only
    assert list(f['y']) == [1, 0, 1, 0, 1]


def test_fit_recovers_signs():
    import numpy as np
    rng = np.random.default_rng(1)
    n = 3000
    adj = rng.normal(0, 8, n)
    elo = rng.normal(0, 70, n)
    z = 0.5 + 0.06 * adj + 0.15 * elo / 25
    y = (rng.random(n) < 1 / (1 + np.exp(-z))).astype(int)
    feats = pd.DataFrame({'adj_diff': adj, 'elo_diff': elo, 'games': 1000, 'y': y, 'margin': z * 6,
                          'neutral': False})
    c = fit(feats)
    assert abs(c['adj'] - 0.06) < 0.02 and abs(c['elo'] - 0.15) < 0.05 and abs(c['intercept'] - 0.5) < 0.15
    assert abs(c['points_per_logit'] - 6) < 0.5


def test_the_home_edge_is_not_learned_from_the_final_four():
    import numpy as np
    rng = np.random.default_rng(2)
    n = 6000
    neutral = np.arange(n) % 2 == 1
    adj = rng.normal(0, 8, n)
    z = 0.6 * ~neutral + 0.06 * adj
    y = (rng.random(n) < 1 / (1 + np.exp(-z))).astype(int)
    feats = pd.DataFrame({'adj_diff': adj, 'elo_diff': rng.normal(0, 70, n), 'games': 1000, 'y': y, 'margin': z * 6,
                          'neutral': neutral})
    assert abs(fit(feats)['intercept'] - 0.6) < 0.12
    assert fit(feats.assign(neutral=False))['intercept'] < 0.42      # half the games would pull it down


def test_walk_forward_marks_only_final_four_games_as_neutral():
    pg = _player_games()
    assert not walk_forward_features(season_games(pg), {})['neutral'].any()       # a playoff series has a home team
    pg.loc[pg['gamecode'] == 5, 'phase'] = 'FF'
    assert list(walk_forward_features(season_games(pg), {})['neutral']) == [False] * 4 + [True]


def test_equal_teams_are_even_on_a_neutral_court():
    prob, margin = game_forecast('H', 'A', {'H': 0, 'A': 0}, {'H': 1500, 'A': 1500}, _stats(), COEFS, neutral=True)
    assert prob == 50 and margin == 0
