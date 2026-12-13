import numpy as np
import pandas as pd
import pytest

import shot_quality as sq
from lineup_utils import FGA_TYPES


def shots(rows):
    return pd.DataFrame(rows, columns=['ID_PLAYER', 'ID_ACTION', 'COORD_X', 'COORD_Y'])


def test_prepare_classifies_all_action_types():
    codes = ['2FGM', '2FGA', '2FGAB', '3FGM', '3FGA', '3FGAB', 'DUNK', 'LAYUPMD', 'LAYUPATT']
    assert set(codes) == FGA_TYPES == sq.MADE | sq.MISSED
    df = shots([['P001', c, 0, 300] for c in codes] + [['P001', 'FTM', 0, 0], ['P001', 'TO', 0, 0]])
    out = sq.prepare(df, 2010).set_index('ID_ACTION')
    assert len(out) == 9
    expect = {'2FGM': (2, True), '2FGA': (2, False), '2FGAB': (2, False),
              '3FGM': (3, True), '3FGA': (3, False), '3FGAB': (3, False),
              'DUNK': (2, True), 'LAYUPMD': (2, True), 'LAYUPATT': (2, False)}
    for c, (v, m) in expect.items():
        assert out.loc[c, 'value'] == v and bool(out.loc[c, 'made']) is m
        assert out.loc[c, 'pts'] == (v if m else 0)
    assert (out['code'] == '001').all()


def test_unreliable_uses_season_line():
    assert sq.line_cm(2008) == 625 and sq.line_cm(2015) == 675
    df = shots([['P1', '3FGM', 0, 600], ['P1', '2FGM', 0, 760], ['P1', '3FGA', 0, 0],
                ['P1', '3FGA', 0, 700]])
    a = sq.prepare(df, 2008)
    assert list(a['reliable']) == [True, False, False, True]  # 760 > 700 in 2008
    b = sq.prepare(df, 2015)
    assert list(b['reliable']) == [False, False, False, True]  # 600 < 625; 760 > 750


def test_zone_by_distance():
    df = shots([['P1', '2FGM', 0, 150], ['P1', '2FGM', 0, 151], ['P1', '3FGM', 0, 700]])
    assert list(sq.prepare(df, 2015)['zone']) == ['rim', 'mid', 'three']


def test_shrunk_rate_formula():
    season = pd.DataFrame({'value': [2], 'sector': ['middle'], 'dbin': [5], 'att': [10], 'made': [5]})
    pooled = pd.DataFrame({'value': [2], 'sector': ['middle'], 'dbin': [5], 'att': [1000], 'made': [400]})
    out = sq.shrunk_rates(season, pooled, 100)
    assert out['rate'].iloc[0] == pytest.approx((5 + 40) / 110)


def test_xpts_sums_match_league_when_rates_are_season_rates():
    rng = np.random.default_rng(1)
    n = 400
    df = pd.DataFrame({
        'ID_PLAYER': 'P1',
        'ID_ACTION': rng.choice(['2FGM', '2FGA', '3FGM', '3FGA'], n),
        'COORD_X': rng.integers(-700, 700, n), 'COORD_Y': rng.integers(0, 900, n)})
    p = sq.prepare(df, 2015)
    counts = sq.bin_rates(p[p['reliable']])
    rates = sq.shrunk_rates(counts, counts, 0)
    out = sq.add_xpts(p, rates, {2: 0.5, 3: 0.35})
    r = out[out['reliable']]
    assert len(r) > 0
    assert r['xpts'].sum() == pytest.approx(r['pts'].sum(), abs=1e-9)
    u = out[~out['reliable']]
    assert np.allclose(u['xpts'], u['value'].map({2: 0.5, 3: 0.35}) * u['value'])


def test_summarize_measures():
    df = pd.DataFrame({
        'code': ['a'] * 4, 'zone': ['rim', 'rim', 'mid', 'three'],
        'pts': [2, 0, 2, 0], 'xpts': [1.2, 1.2, 0.8, 1.0]})
    s = sq.summarize(df, ['code']).iloc[0]
    assert s['fga'] == 4 and s['pts'] == 4 and s['xpts'] == pytest.approx(4.2)
    assert s['quality'] == pytest.approx(1.05)
    assert s['making'] == pytest.approx(-0.2 / 4)
    assert s['pae'] == pytest.approx(-0.2)
    assert (s['three_share'], s['rim_share'], s['mid_share']) == (0.25, 0.5, 0.25)


def test_stability_pairs_consecutive_qualifying_seasons():
    t = lambda codes, fga, v: pd.DataFrame({'code': codes, 'fga': fga, 'making': v})
    tables = {
        2010: t(['a', 'b', 'c', 'd'], [200, 200, 200, 10], [1, 2, 3, 9]),
        2011: t(['a', 'b', 'c', 'd'], [200, 200, 200, 300], [2, 4, 6, 0]),
        2013: t(['a', 'b', 'c'], [200, 200, 200], [5, 1, 2]),  # gap: not paired with 2011
    }
    res = sq.stability(tables, 'making')
    assert res['n'] == 3  # d fails 2010 threshold; 2011->2013 not consecutive
    assert res['r'] == pytest.approx(1.0)


def test_two_at_origin_is_unreliable_but_near_origin_is_rim():
    df = shots([['P1', '2FGM', 0, 0], ['P1', '2FGM', 0, 1]])
    out = sq.prepare(df, 2015)
    assert list(out['reliable']) == [False, True]
    assert out['zone'].iloc[1] == 'rim'
