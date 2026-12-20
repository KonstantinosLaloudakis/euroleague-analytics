import numpy as np
import pandas as pd

import possessions as P
import timeouts as T

A, B = 'AAA', 'BBB'


def game(rows):
    """rows: (period, marker, playtype, team[, player])."""
    df = pd.DataFrame([{'PERIOD': r[0], 'MARKERTIME': r[1], 'PLAYTYPE': r[2], 'CODETEAM': r[3],
                        'PLAYER_ID': r[4] if len(r) > 4 else None} for r in rows])
    df['NUMBEROFPLAY'] = range(len(df))
    df['POINTS_A'] = None
    df['POINTS_B'] = None
    return T.prepare_game(df)


def test_possession_exclusions():
    g = game([(1, '09:00', 'BP', None),
              (1, '09:00', '2FGM', A),        # counted (start)
              (1, '00:30', '2FGM', B),        # 30 s left: counted
              (1, '00:24', '2FGM', A),        # 24 s left: not counted
              (4, '02:00', '2FGM', B),        # last 120 s of period 4: not
              (4, '02:01', '2FGM', A),        # counted
              (5, '04:00', '2FGM', B)])       # overtime: not
    ps = P.counted_possessions(g)
    assert [p['row'] for p in ps] == [1, 2, 5]
    gt = np.zeros(len(g), dtype=bool)
    gt[2] = True
    assert [p['row'] for p in P.counted_possessions(g, gt)] == [1, 5]


def test_trip_exclusions_and_late():
    g = game([(1, '09:00', 'FTM', A, 'p1'), (1, '09:00', 'FTM', A, 'p1'), (1, '08:00', '2FGA', B),
              (1, '00:10', 'FTM', B, 'p2'),               # not excluded by the 24 s rule, not late
              (4, '01:00', '2FGA', A), (4, '01:00', 'FTA', B, 'p2'),    # late
              (5, '03:00', '2FGA', A), (5, '03:00', 'FTM', B, 'p3')])  # late (overtime)
    trips = P.counted_trips(g)
    assert [(t['row'], t['late']) for t in trips] == [(0, False), (3, False), (5, True), (7, True)]
    gt = np.zeros(len(g), dtype=bool)
    gt[3] = True
    assert [t['row'] for t in P.counted_trips(g, gt)] == [0, 5, 7]


def q(team, pts, ato=False, kind='dead'):
    return {'team': team, 'pts': pts, 'ato': ato, 'kind': kind, 'row': 0}


def tr(player, made, iced=False, late=False):
    return {'team': A, 'player': player, 'first_made': made, 'iced': iced, 'late': late, 'row': 0}


def test_ato_dead_live_sums_and_row_split_by_coach():
    cg = {1: {'a': A, 'b': B, 'ca': 'OBRADOVIC, ZELJKO', 'cb': 'XXX, YYY'},
          2: {'a': A, 'b': B, 'ca': '', 'cb': 'XXX, YYY'}}
    ex = {1: ([q(A, 2, True), q(A, 0, True, 'live'), q(A, 3), q(B, 1), q(B, 2, kind='live'), q(A, 2, kind='start')], []),
          2: ([q(A, 1, True), q(A, 2), q(B, 0, True)], [])}
    s = T.season_summary(2020, [(1, []), (2, [])], cg, False, extras=ex)
    assert s['ato'] == {'ato': [4, 3], 'dead': [3, 6], 'live': [1, 2]}
    rows = {(r['team'], r['coach']): r for r in s['rows']}
    ob = rows[(A, 'OBRADOVIC|Z')]
    assert (ob['ato_n'], ob['ato_pts'], ob['dead_n'], ob['dead_pts']) == (2, 2, 1, 3)
    blank = rows[(A, None)]
    assert (blank['ato_n'], blank['ato_pts'], blank['dead_n'], blank['dead_pts']) == (1, 1, 1, 2)
    xx = rows[(B, 'XXX|Y')]
    assert (xx['ato_n'], xx['ato_pts'], xx['dead_n'], xx['dead_pts']) == (1, 0, 1, 1)


def test_ice_expected_rate_with_shrinkage_and_windows():
    # league first-FT rate = 3/6; p1 shoots 3 (1 iced miss, 2 makes), p2 shoots 1, '' unknown shooter
    trips = [tr('p1', False, iced=True), tr('p1', True), tr('p1', True, late=True),
             tr('p2', True, iced=True, late=True), tr('', False), tr('', False)]
    ice = T.ice_summary(trips)
    league = 3 / 6
    e_p1_first = (2 + 20 * league) / (2 + 20)
    e_p1_made = (1 + 20 * league) / (2 + 20)
    e_p2 = league                      # no other free throws
    assert ice['all']['iced'][:2] == [2, 1]
    assert abs(ice['all']['iced'][2] - (e_p1_first + e_p2)) < 1e-3
    assert ice['all']['not'][:2] == [4, 2]
    assert abs(ice['all']['not'][2] - (e_p1_made * 2 + 2 * league)) < 1e-3
    assert ice['late']['iced'][:2] == [1, 1] and abs(ice['late']['iced'][2] - e_p2) < 1e-3
    assert ice['late']['not'][:2] == [1, 1] and abs(ice['late']['not'][2] - e_p1_made) < 1e-3


def test_ice_empty():
    assert T.ice_summary([]) == {w: {k: [0, 0, 0.0] for k in ('iced', 'not')} for w in ('all', 'late')}


def test_season_ice_uses_counted_trips_across_games():
    s = T.season_summary(2020, [(1, []), (2, [])], {}, False,
                         extras={1: ([], [tr('p1', True, iced=True)]), 2: ([], [tr('p1', False)])})
    assert s['ice']['all']['iced'][:2] == [1, 1] and s['ice']['all']['not'][:2] == [1, 0]
    assert s['ice']['late']['iced'] == [0, 0, 0.0]


def test_index_sums_ato_and_ice():
    def f(season, ato_n, coach):
        row = {'team': A, 'coach': coach, 'name': 'N', 'games': 1, 'runs': 1, 'runs_to': 0, 'trig_sum': 0,
               'to_n': [0] * 4, 'to_stop': 0, 'to_net': 0, 'no_n': 0, 'no_stop': 0, 'no_net': 0,
               'no_b': [[0, 0, 0]] * 4, 'ato_n': ato_n, 'ato_pts': 2 * ato_n, 'dead_n': 1, 'dead_pts': 1}
        ice = T.ice_summary([tr('p1', True, iced=True, late=True), tr('p2', False)])
        return {'season': season, 'approx': False, 'league': {b: {'to': [0, 0, 0], 'no': [0, 0, 0]} for b in T.BUCKETS},
                'rows': [row], 'ato': {'ato': [ato_n, 2 * ato_n], 'dead': [1, 1], 'live': [3, 4]}, 'ice': ice}
    idx = T.index_payload([f(2020, 1, 'OB|Z'), f(2021, 2, 'OB|Z')])
    assert idx['ato_all'] == {'ato': [3, 6], 'dead': [2, 2], 'live': [6, 8]}
    assert idx['ice_all']['all']['iced'][:2] == [2, 2] and idx['ice_all']['all']['not'][:2] == [2, 0]
    assert idx['ice_all']['late']['iced'][:2] == [2, 2]
    assert idx['trend'][0]['season'] == 2021 and idx['trend'][0]['ato']['ato'] == [2, 4]
    assert idx['trend'][1]['ice']['all']['iced'][:2] == [1, 1]
    c = idx['coaches'][0]
    assert (c['ato_n'], c['ato_pts'], c['dead_n'], c['dead_pts']) == (3, 6, 2, 2)
    assert (idx['constants']['ft_prior'], idx['constants']['ato_prior_k'], idx['constants']['dead_prior']) == (20, 100, 50)
