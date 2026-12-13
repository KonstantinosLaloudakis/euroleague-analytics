import numpy as np
import pandas as pd
import pytest

import shot_games as sg


def box(rows):
    return pd.DataFrame(rows, columns=['gamecode', 'team', 'opp', 'home', 'phase', 'round',
                                       'team_pts', 'ftm'])


def shots(rows):
    return pd.DataFrame(rows, columns=['Gamecode', 'team', 'pts', 'xpts'])


def tg_rows(gc, home, away, hp, ap, hft=0, aft=0, phase='RS', rnd=1):
    return [[gc, home, away, True, phase, rnd, hp, hft], [gc, away, home, False, phase, rnd, ap, aft]]


def games_frame(rows):
    """rows: (gc, phase, hp, ap, hx, ax) -> games with the columns the helpers read."""
    df = pd.DataFrame(rows, columns=['gc', 'phase', 'hp', 'ap', 'hx', 'ax'])
    df['round'] = 1
    df['home'] = 'AAA'
    df['away'] = 'BBB'
    return df


def test_team_games_sums_ftm():
    b = box([[1, 'AAA', 'BBB', True, 'RS', 1, 80, 3], [1, 'AAA', 'BBB', True, 'RS', 1, 80, 4],
             [1, 'BBB', 'AAA', False, 'RS', 1, 70, 2]])
    tg = sg.team_games(b).set_index('team')
    assert len(tg) == 2
    assert tg.loc['AAA', 'ftm'] == 7 and tg.loc['AAA', 'pts'] == 80


def test_game_rows_expected_points_include_free_throws():
    tg = sg.team_games(box([[1, 'AAA', 'BBB', True, 'RS', 1, 80, 5], [1, 'BBB', 'AAA', False, 'RS', 1, 70, 2]]))
    s = shots([[1, 'AAA', 2, 1.0], [1, 'AAA', 0, 0.5], [1, 'BBB', 3, 1.0]])
    g, skipped = sg.game_rows(s, tg)
    assert skipped == 0 and len(g) == 1
    r = g.iloc[0]
    assert r['hx'] == 6.5 and r['hfga'] == 2 and r['hq'] == 0.75 and r['hm'] == 0.25
    assert r['ax'] == 3.0 and r['am'] == 2.0 and r['home'] == 'AAA' and r['away'] == 'BBB'


def test_game_rows_needs_both_teams():
    tg = sg.team_games(box([[1, 'AAA', 'BBB', True, 'RS', 1, 80, 5], [1, 'BBB', 'AAA', False, 'RS', 1, 70, 2]]))
    g, skipped = sg.game_rows(shots([[1, 'AAA', 2, 1.0]]), tg)
    assert len(g) == 0 and skipped == 1


def test_win_prob_symmetric():
    assert sg.win_prob(0, 0.1) == 0.5
    assert sg.win_prob(5, 0.1) + sg.win_prob(-5, 0.1) == pytest.approx(1)


def test_win_prob_home_term():
    a = 0.4
    assert sg.win_prob(0, 0.1, a) == pytest.approx(1 / (1 + np.exp(-a)))
    arr = sg.win_prob(np.array([0.0, 5.0]), 0.1, np.array([0.0, a]))
    assert arr[0] == 0.5 and arr[1] == pytest.approx(1 / (1 + np.exp(-(a + 0.5))))


def test_fit_win_recovers_home_term_and_slope():
    rng = np.random.default_rng(7)
    n = 20000
    m = rng.normal(0, 10, n)
    neutral = rng.random(n) < 0.1
    a_true, b_true = 0.4, 0.07
    won = rng.random(n) < sg.win_prob(m, b_true, np.where(neutral, 0.0, a_true))
    a, b = sg.fit_win(m, won, neutral)
    assert abs(a - a_true) < 0.05 and abs(b - b_true) < 0.01


def test_final_four_has_no_home_term():
    a, b = 0.4, 0.1
    g = games_frame([(1, 'FF', 70, 80, 70, 70), (2, 'RS', 70, 80, 70, 70)])
    terms = sg.home_terms(g['phase'], a)
    assert list(terms) == [0.0, a]
    assert sg.win_prob(0, b, terms[0]) == 0.5
    assert sg.win_prob(0, b, terms[1]) == pytest.approx(1 / (1 + np.exp(-a)))
    # away won both with an even shot battle: not steals (expected margin 0)
    assert sg.steals(g, b, a, 10) == []
    g2 = games_frame([(1, 'FF', 70, 80, 72, 70), (2, 'RS', 70, 80, 72, 70)])  # away won despite -2
    out = {r['phase']: r['p'] for r in sg.steals(g2, b, a, 10)}
    assert out['FF'] == round(1 - sg.win_prob(2, b), 3)
    assert out['RS'] == round(1 - sg.win_prob(2, b, a), 3)


def test_standings_regular_season_and_top16_only():
    g = games_frame([(1, 'RS', 80, 70, 75, 70), (2, 'TS', 60, 70, 65, 60), (3, 'PO', 90, 70, 80, 70),
                     (4, 'PI', 90, 70, 80, 70), (5, 'FF', 90, 70, 80, 70)])
    a = 0.3
    st = sg.standings(g, 0.1, a)
    assert [r['gp'] for r in st] == [2, 2]
    by = {r['team']: r for r in st}
    assert by['AAA']['w'] == 1 and by['BBB']['w'] == 1
    assert by['AAA']['xw'] == pytest.approx(round(2 * sg.win_prob(5, 0.1, a), 1))
    assert by['BBB']['xw'] == pytest.approx(round(2 * (1 - sg.win_prob(5, 0.1, a)), 1))
    assert by['AAA']['margin'] == 0.0 and by['AAA']['xmargin'] == 5.0
    assert by['BBB']['xmargin'] == -5.0


def test_steal_needs_a_clearly_lost_shot_battle():
    g = games_frame([(1, 'RS', 70, 80, 70.4, 70),   # away won, winner xm -0.4: not a steal
                     (2, 'RS', 70, 80, 72, 70)])    # away won, winner xm -2.0: a steal
    assert [r['gc'] for r in sg.steals(g, 0.1, 0.0, 10)] == [2]


def test_steals_ranked_by_winner_expected_margin():
    g = games_frame([(1, 'RS', 80, 70, 62, 70),   # home won, xmargin -8
                     (2, 'PO', 60, 70, 70, 68),   # away won, home xm +2 -> winner -2
                     (3, 'RS', 80, 70, 74, 70),   # home won, +4: no steal
                     (4, 'RS', 70, 75, 70, 70)])  # away won, xm 0: not a steal
    out = sg.steals(g, 0.1, 0.0, 10, season=2020)
    assert [r['gc'] for r in out] == [1, 2]
    assert out[0]['xmargin'] == -8 and out[0]['winner'] == 'AAA' and out[0]['season'] == 2020
    assert out[1]['phase'] == 'PO' and out[1]['winner'] == 'BBB' and out[1]['xmargin'] == -2
    assert out[0]['p'] == round(float(sg.win_prob(-8, 0.1)), 3)
    assert len(sg.steals(g, 0.1, 0.0, 1)) == 1


def test_standings_and_steals_with_few_games():
    g = games_frame([(1, 'RS', 80, 70, 75, 70)])
    st = sg.standings(g, 0.1, 0.3)
    assert len(st) == 2 and all(r['gp'] == 1 for r in st)
    assert sg.steals(g, 0.1, 0.3, 25) == []
