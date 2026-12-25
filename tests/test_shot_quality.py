from statistics import NormalDist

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


# ── Beyond chance ─────────────────────────────────────────────────────────────

def test_variance_of_the_points_per_player():
    # a two at 50%: 2^2 * .5 * .5 = 1; a three at 1/3: 3^2 * (1/3) * (2/3) = 2
    df = pd.DataFrame({'code': ['1', '1', '2'], 'value': [2, 3, 2], 'xpts': [1.0, 1.0, 2.0]})   # '2' cannot miss
    assert sq.variance(df).to_dict() == pytest.approx({'1': 3.0, '2': 0.0})


def test_luck_range_per_shot():
    assert sq.luck_range(100.0, 200) == pytest.approx(1.96 * 10 / 200)


def _rows(p_values):
    """Rows whose two-sided normal p-values are the given ones (var 1, the excess points = z)."""
    z = NormalDist()
    return [{'pts': 0.0 if p == 1 else -z.inv_cdf(p / 2), 'xpts': 0.0, 'var': 1.0} for p in p_values]


def _marked(rows):
    sq.mark_beyond(rows)
    return [bool(r.get('beyond')) for r in rows]


def test_mark_beyond_matches_the_worked_benjamini_hochberg_example():
    # Benjamini and Hochberg (1995), section 3.2: 15 p-values, the first 4 are rejected at 5%
    p = [.0001, .0004, .0019, .0095, .0201, .0278, .0298, .0344, .0459, .3240, .4262, .5719, .6528, .7590, 1]
    assert _marked(_rows(p)) == [True] * 4 + [False] * 11
    rows = _rows(p)[::-1]
    assert _marked(rows) == [False] * 11 + [True] * 4   # the order of the rows does not matter


def test_mark_beyond_both_directions_and_no_key_on_the_rest():
    rows = [{'pts': 100, 'xpts': 60.0, 'var': 100.0}, {'pts': 60, 'xpts': 100.0, 'var': 100.0},
            {'pts': 100, 'xpts': 99.0, 'var': 100.0}]
    sq.mark_beyond(rows)
    assert rows[0]['beyond'] is True and rows[1]['beyond'] is True and 'beyond' not in rows[2]


def test_mark_beyond_ties_at_the_cut_go_together():
    # 2 of 4 at p = .02: the cut for the second is .025, so both pass though the first alone (cut .0125) would not
    assert _marked(_rows([.02, .02, .5, .9])) == [True, True, False, False]


def test_mark_beyond_var_zero_missing_var_and_empty():
    rows = [{'pts': 10, 'xpts': 0.0, 'var': 0.0}, {'pts': 10, 'xpts': 0.0}]
    assert _marked(rows) == [False, False]
    assert sq.mark_beyond([]) is None
    # a row without var is not part of the list being tested: .04 alone passes, among two it would not
    rows = _rows([.04]) + [{'pts': 0, 'xpts': 0.0}]
    assert _marked(rows) == [True, False]


def _season(*players):
    """(code, making, q) with var 25 over 100 shots: the range is +-0.098."""
    return [{'code': c, 'fga': 100, 'pts': 100 + 100 * m, 'xpts': 100.0, 'making': m, 'var': 25.0, 'q': q}
            for c, m, q in players]


def test_chance_summary_fade_and_again():
    seasons = {
        2010: _season(('a', .20, True), ('b', .05, True), ('c', .03, True), ('d', -.20, True), ('e', .30, False),
                      ('f', .30, True)),
        2011: _season(('a', .10, True), ('b', .02, True), ('c', -.01, True), ('d', .10, True), ('e', .30, True),
                      ('f', .30, False)),
        2013: _season(('a', .40, True)),   # 2012 is missing: 2011 -> 2013 is not a pair
    }
    out = sq.chance_summary(seasons)
    assert out['z'] == 1.96 and out['fdr'] == 0.05
    assert out['fade'] == {'n': 1, 'now': 0.2, 'next': 0.1}
    assert out['again'] == {'n': 2, 'share': 0.5}


def test_chance_summary_without_pairs_or_var():
    plain = [{k: v for k, v in r.items() if k != 'var'} for r in _season(('a', .2, True))]
    out = sq.chance_summary({2010: plain, 2011: _season(('a', .1, True))})
    assert out['fade'] == {'n': 0, 'now': None, 'next': None}
    assert out['again'] == {'n': 0, 'share': None}
