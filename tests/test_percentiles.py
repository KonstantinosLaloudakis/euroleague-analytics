import math

import pandas as pd
import pytest

import percentiles as P
from player_games import COLUMNS


def _games(rows):
    base = {c: 0 for c in COLUMNS}
    base.update(season=2019, phase='RS', round=1, team='AAA', opp='BBB', player_id='001',
                player_name='PLAYER, ONE', date='2020-01-01', gamecode=1, minutes=20.0)
    return pd.DataFrame([{**base, **r} for r in rows])[COLUMNS]


def _tot(rows):
    """Hand-made per-season totals frame, indexed by player_id."""
    base = {'name': 'X', 'team': 'AAA', 'gp': 10, 'fg2a_pg': 5.0, 'fg3a_pg': 3.0, 'fta_pg': 3.0, 'fga_pg': 8.0}
    for s in P.STATS:
        base[s] = 10.0
    data = {k: {**base, **v} for k, v in rows.items()}
    return pd.DataFrame.from_dict(data, orient='index')


def test_percentile_formula():
    assert P.percentile(5, [1, 2, 3, 4, 5]) == 100
    assert P.percentile(1, [1, 2, 3, 4, 5]) == 0
    assert P.percentile(3, [1, 2, 3, 4, 5]) == 50
    assert P.percentile(2, [1, 2, 2, 3]) == 50
    assert P.percentile(7, [7]) == 100
    assert P.percentile(1, [1, 2, 3], lower_better=True) == 100
    assert P.percentile(4, [1, 2, 3], includes_self=False) == 100
    assert P.percentile(0, [1, 2, 3], includes_self=False) == 0


def test_season_totals_traded_and_phases():
    g = _games([
        dict(gamecode=1, date='2020-01-01', pts=10, fg2m=3, fg2a=6, fg3m=0, fg3a=0, ftm=4, fta=5),
        dict(gamecode=2, date='2020-01-08', pts=20, fg2m=5, fg2a=8, fg3m=1, fg3a=2, ftm=2, fta=2),
        dict(gamecode=300, date='2020-05-01', phase='PO', team='BBB', pts=3, fg2m=0, fg2a=1, fg3m=1, fg3a=1,
             ftm=0, fta=0),
    ])
    t = P.season_totals(g)
    assert len(t) == 1
    r = t.loc[(2019, '001')]
    assert r['gp'] == 3 and r['team'] == 'BBB'
    assert r['pts'] == pytest.approx(11.0)
    fga = 6 + 8 + 1 + 2 + 1
    assert r['ts_pct'] == pytest.approx(33 / (2 * (fga + 0.44 * 7)) * 100)
    g2 = _games([dict(fg2m=1, fg2a=2)])
    assert math.isnan(P.season_totals(g2).iloc[0]['fg3_pct'])


def test_season_totals_strips_player_id():
    g = _games([dict(player_id='001 ')])
    assert P.season_totals(g).index[0] == (2019, '001')


def test_min_gp():
    assert P.min_gp(pd.Series([9, 3])) == 5
    assert P.min_gp(pd.Series([39])) == 13
    assert P.min_gp(pd.Series([40])) == 14


def test_qualified_shooting_limits():
    t = _tot({'a': {'gp': 10, 'fg3a_pg': 0.9}, 'b': {'gp': 10}})
    q = P.qualified(t)
    assert q.loc['a', 'games'] and q.loc['a', 'pts']
    assert not q.loc['a', 'fg3_pct'] and q.loc['b', 'fg3_pct']


def test_all_pool_own_thresholds():
    rows = {}
    for i in range(3):
        rows[(2000, f'p{i}')] = {'gp': 30, 'pts': 5.0 + i}
    rows[(2000, 'seven')] = {'gp': 7, 'pts': 99.0}
    rows[(2001, 'seven')] = {'gp': 7, 'pts': 77.0}
    rows[(2001, 'nine')] = {'gp': 9, 'pts': 66.0}
    t = _tot(rows)
    t.index = pd.MultiIndex.from_tuples(t.index, names=['season', 'player_id'])
    pool = P.all_pool(t, [2000, 2001])
    assert sorted(pool['pts']) == [5.0, 6.0, 7.0, 66.0, 77.0]


def test_all_stats_unqualified_gives_null():
    t = _tot({'a': {'fg3a_pg': 0.5}, 'b': {'fg3a_pg': 0.2}})
    out = P.season_payload(2019, t, {s: [] for s in P.STATS}, {'all': 0, 'all_range': 'x'}, True, None, None)
    i = P.STATS.index('fg3_pct')
    for p in out['players'].values():
        assert p['s'][i] is None and p['a'][i] is None
        assert p['v'][i] == 10.0


def test_payload_shape_current_vs_past():
    t = _tot({'a': {'pts': 12.34, 'name': 'A'}, 'b': {'pts': 8.0, 'name': 'B'},
              'z': {'gp': 3, 'pts': 4.06, 'name': 'Z'}})
    pool = {s: [1.0, 20.0] for s in P.STATS}
    info = {'all': 2, 'all_range': '2007-08 to 2018-19'}
    past = P.season_payload(2019, t, pool, info, True, None, None)
    assert past['season'] == 2019 and past['label'] == '2019-20' and past['min_gp'] == 5
    assert 'impact' not in past
    assert 'position' not in past['peers'] and past['peers']['season'] == 2
    assert past['peers']['all'] == 2 and past['peers']['all_range'] == info['all_range']
    for p in past['players'].values():
        assert not {'iv', 'is', 'ip', 'pos', 'p'} & set(p)
    assert list(past['players']) == ['a', 'b', 'z']
    z = past['players']['z']
    assert z['ok'] is False and z['s'] == z['a'] == [None] * 12 and z['v'][1] == 4.1
    assert past['players']['a']['v'][1] == 12.3

    impact = {'a': {'rapm': 1.26, 'wpa': 5.0}, 'b': {'rapm': -1.0}, 'z': {'rapm': 9.0}}
    positions = {'a': 'Guard', 'b': 'Guard', 'z': 'Center'}
    cur = P.season_payload(2026, t, pool, info, False, impact, positions)
    assert cur['impact'] == P.IMPACT
    assert cur['peers']['position'] == {'Guard': 2, 'Center': 0} or cur['peers']['position'] == {'Guard': 2}
    a = cur['players']['a']
    assert a['pos'] == 'Guard' and a['iv'] == [1.3, 5.0, None, None]
    assert a['is'] == [100, 100, None, None] and a['ip'] == [100, 100, None, None]
    assert a['p'][1] == 100 and cur['players']['b']['p'][1] == 0
    z = cur['players']['z']
    assert z['p'] == [None] * 12 and z['is'] == [None] * 4 and z['ip'] == [None] * 4 and z['iv'][0] == 9.0


def test_current_season_ranked_as_added_to_pool():
    t = _tot({'a': {'pts': 30.0}})
    pool = {s: [10.0, 20.0] for s in P.STATS}
    out = P.season_payload(2026, t, {**pool}, {'all': 2, 'all_range': 'r'}, False, None, None)
    assert out['players']['a']['a'][P.STATS.index('pts')] == 100


def test_match_impact_names():
    dash = {
        'season': 2026,
        'player_stats': [{'code': 'A1', 'name': 'x', 'wpa': 2.5, 'mvp_score': 80.0},
                         {'code': 'B2', 'name': 'y', 'wpa': 1.0}],
        'rapm': [{'player': 'ALSTON JR., DERRICK', 'RAPM': 1.5}, {'player': 'TWIN, JOE', 'RAPM': 2.0},
                 {'player': 'Nobody', 'RAPM': 0.1}, {'player': 'EXACT, ONE', 'RAPM': 3.0}],
        'tpm': [{'player': 'EXACT, ONE', 'tpm_40': 4.0}],
    }
    names = {'A1': 'EXACT, ONE', 'B2': 'ALSTON JR. , DERRICK', 'C3': 'TWIN, JOE', 'D4': 'TWIN, JOE'}
    imp, unmatched = P.match_impact(dash, names)
    assert imp['A1'] == {'rapm': 3.0, 'tpm40': 4.0, 'wpa': 2.5, 'mvp': 80.0}
    assert imp['B2'] == {'rapm': 1.5, 'wpa': 1.0}
    assert 'C3' not in imp and 'D4' not in imp
    assert sorted(unmatched) == ['Nobody', 'TWIN, JOE']
