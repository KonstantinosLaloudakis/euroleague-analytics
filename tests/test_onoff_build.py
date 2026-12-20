import pandas as pd

from lineup_utils import extract_stints, extract_stints_detailed
from onoff import (STATS, box_triples, build_index, player_code, norm_name, resolve_codes,
                   season_payload, stint_seconds)

A1 = ['A1, X', 'A2, X', 'A3, X', 'A4, X', 'A5, X']
A2 = ['A1, X', 'A2, X', 'A3, X', 'A4, X', 'A6, X']
B1 = ['B1, X', 'B2, X', 'B3, X', 'B4, X', 'B5, X']


def _row(n, team, pid, pt, name, clock, period, pa, pb, la, lb):
    return {'NUMBEROFPLAY': n, 'CODETEAM': team, 'PLAYER_ID': pid, 'PLAYTYPE': pt,
            'PLAYER': name, 'MARKERTIME': clock, 'PERIOD': period,
            'POINTS_A': pa, 'POINTS_B': pb,
            'Lineup_AAA': str(la), 'Lineup_BBB': str(lb)}


def make_game():
    rows = [
        _row(1, None, None, 'BP', None, None, 1, None, None, A1, B1),
        _row(2, 'AAA', 'P000001', '2FGM', 'A1, X', '10:00', 1, 2, 0, A1, B1),
        _row(3, 'AAA', 'P000002', 'AS', 'A2, X', '09:59', 1, 2, 0, A1, B1),
        _row(4, 'BBB', 'P000011', '3FGA', 'B1, X', '09:00', 1, 2, 0, A1, B1),
        _row(5, 'AAA', 'P000003', 'D', 'A3, X', '08:50', 1, 2, 0, A1, B1),
        _row(6, 'BBB', 'P000012', 'ST', 'B2, X', '08:30', 1, 2, 0, A1, B1),
        _row(7, 'AAA', 'P000004', 'TO', 'A4, X', '08:20', 1, 2, 0, A1, B1),
        _row(8, 'BBB', 'P000013', '2FGA', 'B3, X', '07:30', 1, 2, 0, A1, B1),
        _row(9, 'AAA', 'P000005', 'FV', 'A5, X', '07:30', 1, 2, 0, A1, B1),
        _row(10, 'AAA', 'P000006', 'IN', 'A6, X', '07:30', 1, 2, 0, A2, B1),
        _row(11, 'AAA', 'P000004', 'FTM', 'A4, X', '07:00', 1, 3, 0, A2, B1),
        _row(12, 'AAA', 'P000004', 'FTA', 'A4, X', '06:50', 1, 3, 0, A2, B1),
        _row(13, 'BBB', 'P000014', 'O', 'B4, X', '06:40', 1, 3, 0, A2, B1),
        _row(14, 'BBB', None, 'D', None, '06:30', 1, 3, 0, A2, B1),
        _row(15, 'BBB', 'P000015', '3FGM', 'B5, X', '02:00', 1, 3, 3, A2, B1),
        _row(16, 'AAA', 'P000001', '2FGA', 'A1, X', '01:00', 1, 3, 3, A2, B1),
        _row(17, None, None, 'BP', None, None, 2, 3, 3, A2, B1),
        _row(18, 'AAA', 'P000001', '2FGM', 'A1, X', '09:00', 2, 5, 3, A1, B1),
    ]
    return pd.DataFrame(rows)


def strip(s):
    return {k: v for k, v in s.items() if k not in ('sec', 'events', 'start')}


def test_wrapper_output_unchanged():
    df = make_game()
    assert extract_stints(df, 'Lineup_AAA', 'Lineup_BBB') == [
        strip(s) for s in extract_stints_detailed(df, 'Lineup_AAA', 'Lineup_BBB')]
    assert extract_stints(df, 'Lineup_AAA', 'Lineup_BBB')


def test_stint_seconds():
    assert stint_seconds(1, 600, 1, 450) == 150
    assert stint_seconds(1, 120, 2, 540) == 180
    assert stint_seconds(5, 300, 6, 300) == 300
    assert stint_seconds(4, 0, 5, 0) == 300

    st = extract_stints_detailed(make_game(), 'Lineup_AAA', 'Lineup_BBB')
    # first stint: 10:00 -> 07:30 (the substitution row), second 07:30 -> Q2 09:00
    assert st[0]['sec'] == 150
    assert st[1]['sec'] == (7 * 60 + 30) + 60  # 07:30 -> end of Q1, then 01:00 of Q2


def test_box_counts():
    idx = {'000001': 0, '000002': 1}
    events = [('P000001', '2FGM'), ('P000001', '3FGA'), ('P000001', 'D'),
              ('P000001', 'O'), ('P000002', 'AS'), ('P000002', 'ST'),
              ('P000002', 'FV'), ('P000002', 'TO'), ('', 'D'), ('', 'TO'),
              ('P000001', 'FTM'), ('P000001', 'IN')]
    flat = box_triples(events, idx)
    got = {(flat[i], STATS[flat[i + 1]]): flat[i + 2] for i in range(0, len(flat), 3)}
    assert got == {
        (0, '2PM'): 1, (0, '2PA'): 1, (0, '3PA'): 1, (0, 'DREB'): 1, (0, 'OREB'): 1,
        (0, 'FTM'): 1, (0, 'FTA'): 1,
        (1, 'AST'): 1, (1, 'STL'): 1, (1, 'BLK'): 1, (1, 'TOV'): 1}
    assert '3PM' not in {STATS[flat[i + 1]] for i in range(0, len(flat), 3)}


def test_player_codes():
    assert player_code('P000898') == '000898'
    assert player_code(None) is None
    out = resolve_codes(['A, X', 'B, X', 'C, X'], {'P000001': 'A, X'}, {'B, X': '000777'})
    assert out == {'A, X': '000001', 'B, X': '000777', 'C, X': None}


def test_spelling_variants_become_one_player():
    a, b = 'ALSTON JR., DERRICK', 'ALSTON JR. , DERRICK'
    assert resolve_codes([a], {'P014005': b}, {}) == {a: '014005'}
    assert resolve_codes([a], {}, {norm_name(b): '014005'}) == {a: '014005'}
    stint = {'team_a': 'AAA', 'team_b': 'BBB', 'pts_a': 0, 'pts_b': 0, 'poss': 1.0,
             'sec': 10, 'events': [],
             'lineup_a': [a, 'P2, X', 'P3, X', 'P4, X', 'P5, X'],
             'lineup_b': ['Q1, X', 'Q2, X', 'Q3, X', 'Q4, X', 'Q5, X']}
    other = dict(stint, lineup_a=[b] + stint['lineup_a'][1:])
    p = season_payload(2099, [(1, [stint], {}), (2, [other], {})], {norm_name(b): '014005'})
    alston = [pl for pl in p['players'] if pl['code'] == '014005']
    assert len(alston) == 1
    assert not [pl for pl in p['players'] if 'ALSTON' in pl['name'] and not pl['code']]
    i = p['players'].index(alston[0])
    assert p['stints']['a'][0][p['stints']['a'][0].index(i)] == i
    assert i in p['stints']['a'][1]


def test_duplicate_indexes_deduped_per_side():
    a, b = 'ALSTON JR., DERRICK', 'ALSTON JR. , DERRICK'
    stint = {'team_a': 'AAA', 'team_b': 'BBB', 'pts_a': 0, 'pts_b': 0, 'poss': 1.0,
             'sec': 10, 'events': [],
             'lineup_a': [a, b, 'P3, X', 'P4, X', 'P5, X'],
             'lineup_b': ['Q1, X', 'Q2, X', 'Q3, X', 'Q4, X', 'Q5, X']}
    p = season_payload(2099, [(1, [stint], {})], {norm_name(a): '014005'})
    assert len(p['stints']['a'][0]) == 4 == len(set(p['stints']['a'][0]))
    assert len(p['stints']['b'][0]) == 5


def _payload():
    df = make_game()
    stints = extract_stints_detailed(df, 'Lineup_AAA', 'Lineup_BBB')
    ids = {'P000001': 'A1, X', 'P000002': 'A2, X', 'P000011': 'B1, X'}
    return season_payload(2099, [(7, stints, ids)], {'A3, X': '000003'}), stints


def test_payload_shape():
    p, stints = _payload()
    assert p['season'] == 2099 and p['games'] == 1 and p['stats'] == STATS
    n = len(p['stints']['g'])
    assert n == len(stints) == len(p['box'])
    for k in ('ta', 'tb', 'a', 'b', 'pa', 'pb', 'poss', 'sec'):
        assert len(p['stints'][k]) == n
    assert all(len(x) == 5 for x in p['stints']['a'] + p['stints']['b'])
    assert all(len(b) % 3 == 0 for b in p['box'])
    by_name = {pl['name']: pl['code'] for pl in p['players']}
    assert by_name['A1, X'] == '000001' and by_name['A3, X'] == '000003'
    assert by_name['A5, X'] is None
    # A1's 2PM in stint 0 is attributed there
    a1 = next(i for i, pl in enumerate(p['players']) if pl['name'] == 'A1, X')
    b0 = p['box'][0]
    assert (a1, STATS.index('2PM'), 1) in [tuple(b0[i:i + 3]) for i in range(0, len(b0), 3)]


def test_index():
    p, _ = _payload()
    q = dict(p, season=2098, players=[{'code': None, 'name': 'Z'}] + p['players'][:0],
             stints={'a': [[0, 0, 0, 0, 0]], 'b': [[0, 0, 0, 0, 0]]})
    idx = build_index([p, q])
    assert idx['seasons'] == [2098, 2099]
    assert idx['players']['000001'] == [2099]
    assert all(k for k in idx['players'])  # no null codes
    assert not any(None in v for v in idx['players'].values())


def test_stray_period_row_keeps_clock_monotonic():
    df = make_game()
    stray = _row(18, 'AAA', 'P000001', '2FGA', 'A1, X', '09:30', 1, 3, 3, A1, B1)
    df = pd.concat([df.iloc[:17], pd.DataFrame([stray]), df.iloc[17:]], ignore_index=True)
    df['NUMBEROFPLAY'] = range(1, len(df) + 1)
    st = extract_stints_detailed(df, 'Lineup_AAA', 'Lineup_BBB')
    assert sum(s['sec'] for s in st) <= 600 + 60
    assert [strip(s) for s in st] == extract_stints(df, 'Lineup_AAA', 'Lineup_BBB')
