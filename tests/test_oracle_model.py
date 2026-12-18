import json
import math

import pandas as pd

from fit_oracle_model import fit, season_games, walk_forward_features
from oracle_model import COEFS_PATH, adj_weight, game_forecast, load_coefs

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
    rows = []
    games = [(1, '2020-10-01', 'RS', 1, 'AAA', 'BBB', 90, 80), (2, '2020-10-01', 'RS', 1, 'CCC', 'DDD', 70, 75),
             (3, '2020-10-08', 'RS', 2, 'AAA', 'CCC', 88, 80), (4, '2020-10-08', 'RS', 2, 'BBB', 'DDD', 80, 82),
             (5, '2021-04-20', 'PO', 1, 'AAA', 'DDD', 85, 70)]
    for gc, date, phase, rnd, h, a, hp, ap in games:
        for team, opp, home, tp, op in ((h, a, True, hp, ap), (a, h, False, ap, hp)):
            rows.append({'gamecode': gc, 'date': date, 'phase': phase, 'round': rnd, 'team': team, 'opp': opp,
                         'home': home, 'team_pts': tp, 'opp_pts': op})
    return pd.DataFrame(rows)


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
    feats = pd.DataFrame({'adj_diff': adj, 'elo_diff': elo, 'games': 1000, 'y': y, 'margin': z * 6})
    c = fit(feats)
    assert abs(c['adj'] - 0.06) < 0.02 and abs(c['elo'] - 0.15) < 0.05 and abs(c['intercept'] - 0.5) < 0.15
    assert abs(c['points_per_logit'] - 6) < 0.5
