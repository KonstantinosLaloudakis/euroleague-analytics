import math
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import xpts_eval as xe  # noqa: E402


def _counts(rows):
    return pd.DataFrame(rows, columns=['value', 'sector', 'dbin', 'att', 'made'])


def test_loso_rates_exclude_held_out_season():
    counts = {
        1: _counts([[2, 'middle', 0, 10, 10]]),
        2: _counts([[2, 'middle', 0, 10, 5]]),
        3: _counts([[2, 'middle', 0, 30, 6]]),
    }
    r = xe.loso_rates(counts, 1)
    assert list(r.columns) == ['value', 'sector', 'dbin', 'rate']
    row = r[(r['value'] == 2) & (r['sector'] == 'middle') & (r['dbin'] == 0)]
    assert row['rate'].iloc[0] == pytest.approx(11 / 40)   # seasons 2 and 3 only


def test_loso_rates_fall_back_for_unseen_bins():
    counts = {
        1: _counts([[2, 'middle', 0, 10, 5], [2, 'left', 9, 4, 4], [3, 'corner', 20, 5, 2]]),
        2: _counts([[2, 'middle', 0, 10, 6], [2, 'middle', 1, 10, 4], [3, 'above', 22, 10, 3]]),
    }
    r = xe.loso_rates(counts, 1).set_index(['value', 'sector', 'dbin'])['rate']
    assert not r.isna().any()
    # bins only the held-out season has fall back to the other seasons' make rate for the value
    assert r[(2, 'left', 9)] == pytest.approx(10 / 20)
    assert r[(3, 'corner', 20)] == pytest.approx(3 / 10)
    assert r[(2, 'middle', 0)] == pytest.approx(6 / 10)


def test_shot_scores_perfect_and_coin():
    made = np.array([True, False, True, False])
    perfect = xe.shot_scores(made, made.astype(float))
    assert perfect['n'] == 4
    assert perfect['brier'] == pytest.approx(0.0, abs=1e-9)
    assert perfect['log_loss'] == pytest.approx(-math.log(1 - 1e-6), abs=1e-9)   # clipped, finite
    coin = xe.shot_scores(made, np.full(4, 0.5))
    assert coin['log_loss'] == pytest.approx(math.log(2))
    assert coin['brier'] == pytest.approx(0.25)


def _team_games(rows):
    return pd.DataFrame(rows, columns=['season', 'team', 'gamecode', 'date', 'phase', 'margin', 'won', 'xm'])


def test_half_split_orders_by_date():
    # gamecodes run against the dates: the first half by date is gamecodes 6, 5, 4
    rows = []
    for i, gc in enumerate([6, 5, 4, 3, 2, 1]):
        first = i < 3
        rows.append([2000, 'AAA', gc, f'2000-10-{i + 1:02d}', 'RS',
                     -5 if first else 10, not first, 1.0 if first else 9.0])
    rows.append([2000, 'AAA', 99, '2000-09-01', 'PO', 50, True, 100.0])   # playoffs are left out
    out = xe.half_split(_team_games(rows), 'xm')
    assert list(out.columns) == ['season', 'team', 'first', 'second_margin', 'second_win']
    assert len(out) == 1
    r = out.iloc[0]
    assert r['first'] == pytest.approx(1.0)
    assert r['second_margin'] == pytest.approx(10.0)
    assert r['second_win'] == pytest.approx(1.0)


def test_half_split_orders_ties_by_gamecode_and_parses_dates():
    # same date: gamecode decides; '2000-10-09' < '2000-10-10' as dates
    rows = [[2000, 'AAA', gc, d, 'TS', m, m > 0, float(m)]
            for gc, d, m in [(3, '2000-10-01', 1), (1, '2000-10-01', 2), (2, '2000-10-09', 3),
                             (4, '2000-10-10', 4), (5, '2000-10-11', 5), (6, '2000-10-12', 6)]]
    out = xe.half_split(_team_games(rows), 'xm')
    assert out.iloc[0]['first'] == pytest.approx((2 + 1 + 3) / 3)
    assert out.iloc[0]['second_margin'] == pytest.approx(5.0)


def test_half_split_skips_short_team_seasons():
    rows = [[2000, 'AAA', gc, f'2000-10-{gc:02d}', 'RS', 1, True, 1.0] for gc in range(1, 7)]
    rows += [[2000, 'BBB', gc, f'2000-10-{gc:02d}', 'RS', 1, True, 1.0] for gc in range(1, 6)]
    rows += [[2000, 'BBB', 9, '2000-11-01', 'PO', 1, True, 1.0]]   # a playoff game does not count
    out = xe.half_split(_team_games(rows), 'xm')
    assert list(out['team']) == ['AAA']
    empty = xe.half_split(_team_games(rows[6:]), 'xm')
    assert empty.empty and list(empty.columns) == ['season', 'team', 'first', 'second_margin', 'second_win']


def test_league_ft_pct():
    box = pd.DataFrame({'ftm': [3, 5, 0], 'fta': [4, 6, 2]})
    assert xe.league_ft_pct(box) == pytest.approx(8 / 12)
    assert xe.league_ft_pct(pd.DataFrame({'ftm': [0], 'fta': [0]})) == 0.75


def test_team_game_measures_swaps_actual_for_expected_free_throws():
    games = pd.DataFrame([{'gc': 1, 'phase': 'RS', 'round': 1, 'home': 'AAA', 'away': 'BBB',
                           'hp': 80, 'ap': 75, 'hx': 78.0, 'ax': 70.0}])
    ft = pd.DataFrame([{'gamecode': 1, 'team': 'AAA', 'date': '2000-10-01', 'ftm': 18, 'fta': 20},
                       {'gamecode': 1, 'team': 'BBB', 'date': '2000-10-01', 'ftm': 5, 'fta': 10}])
    out = xe.team_game_measures(games, ft, 0.8, 2000).set_index('team')
    # home: 60 field-goal xPTS + 16 expected FT; away: 65 + 8
    assert out.loc['AAA', 'xft'] == pytest.approx(76 - 73)
    assert out.loc['BBB', 'xft'] == pytest.approx(73 - 76)
    assert out.loc['AAA', 'cur'] == pytest.approx(8.0)
    assert out.loc['BBB', 'margin'] == -5 and not out.loc['BBB', 'won'] and out.loc['AAA', 'won']
    assert (out['season'] == 2000).all() and (out['date'] == '2000-10-01').all()


def test_bootstrap_r_diff_is_paired_and_reproducible():
    rng = np.random.default_rng(1)
    t = rng.normal(size=200)
    good, noisy = t + rng.normal(scale=0.5, size=200), rng.normal(size=200)
    r1 = xe.bootstrap_r_diff(noisy, good, t, n_boot=200, seed=3)
    assert r1 == xe.bootstrap_r_diff(noisy, good, t, n_boot=200, seed=3)
    assert r1['diff'] > 0 and r1['lo'] > 0 and r1['share_ge0'] == 1.0
    assert r1['lo'] <= r1['diff'] <= r1['hi']
