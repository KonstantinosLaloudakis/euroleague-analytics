"""Rotation data: stint start seconds and per-game player runs."""
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from lineup_utils import extract_stints, extract_stints_detailed
from rotation import five_totals, game_length, game_rotation

HOME = str(['H1', 'H2', 'H3', 'H4', 'H5'])
HOME2 = str(['H1', 'H2', 'H3', 'H4', 'H6'])
AWAY = str(['A1', 'A2', 'A3', 'A4', 'A5'])


def _game(rows):
    """rows: (playtype, POINTS_A, POINTS_B, PERIOD, MARKERTIME, home lineup)."""
    return pd.DataFrame({
        'Gamecode': 1,
        'NUMBEROFPLAY': range(len(rows)),
        'CODETEAM': 'HOM',
        'PLAYER_ID': '',
        'PLAYTYPE': [r[0] for r in rows],
        'POINTS_A': [r[1] for r in rows],
        'POINTS_B': [r[2] for r in rows],
        'PERIOD': [r[3] for r in rows],
        'MARKERTIME': [r[4] for r in rows],
        'Lineup_HOM': [r[5] for r in rows],
        'Lineup_AWY': AWAY,
    })


def test_start_field():
    df = _game([
        ('BP', None, None, 1, '10:00', HOME),
        ('2FGM', 2, 0, 1, '08:00', HOME),
        ('2FGM', 4, 0, 1, '05:00', HOME2),
        ('EP', None, None, 1, '00:00', HOME2),
    ])
    assert all('start' not in s for s in extract_stints(df, 'Lineup_HOM', 'Lineup_AWY'))
    st = extract_stints_detailed(df, 'Lineup_HOM', 'Lineup_AWY')
    assert len(st) == 2
    assert all(isinstance(s['start'], int) for s in st)
    assert st[0]['start'] == 0
    assert st[1]['start'] == st[0]['start'] + st[0]['sec']


def S(start, sec, a, b, pa=0, pb=0, gt=0):
    return {'lineup_a': tuple(a), 'lineup_b': tuple(b), 'team_a': 'HOM', 'team_b': 'AWY',
            'pts_a': pa, 'pts_b': pb, 'start': start, 'sec': sec, 'gt': gt}


HA = ['H1', 'H2', 'H3', 'H4', 'H5']
HB = ['H1', 'H2', 'H3', 'H4', 'H6']
AA = ['A1', 'A2', 'A3', 'A4', 'A5']
CODES = {n: 'C' + n for n in HA + HB + AA}


def by_name(rot, name, t):
    return next(p for p in rot['players'] if p['name'] == name and p['t'] == t)


def test_merge_consecutive_stints():
    st = [S(0, 600, HA, AA, 5, 3), S(600, 1800, HA, AA, 10, 4)]
    rot = game_rotation(st, CODES, 2400, False)
    p = by_name(rot, 'H1', 'a')
    assert p['iv'] == [[0, 2400, 8]] and p['sec'] == 2400 and p['pm'] == 8


def test_out_and_back_gives_two_runs():
    st = [S(0, 800, HA, AA, 4, 2), S(800, 800, HB, AA, 1, 5), S(1600, 800, HA, AA, 3, 3)]
    rot = game_rotation(st, CODES, 2400, False)
    p = by_name(rot, 'H5', 'a')
    assert p['iv'] == [[0, 800, 2], [1600, 2400, 0]]
    assert p['sec'] == 1600 and p['pm'] == 2


def test_st_from_first_stint_only():
    st = [S(0, 1200, HA, AA), S(1200, 1200, HB, AA)]
    rot = game_rotation(st, CODES, 2400, False)
    assert by_name(rot, 'H5', 'a')['st'] == 1
    assert by_name(rot, 'H6', 'a')['st'] == 0
    assert by_name(rot, 'A1', 'b')['st'] == 1


def test_ordering():
    st = [S(0, 800, HA, AA), S(800, 800, HB, AA), S(1600, 800, ['H6', 'H1', 'H2', 'H3', 'H4'], AA)]
    rot = game_rotation(st, CODES, 2400, False)
    order = [(p['t'], p['name']) for p in rot['players']]
    assert order[:6] == [('a', n) for n in ['H1', 'H2', 'H3', 'H4', 'H5', 'H6']]
    assert [t for t, _ in order] == ['a'] * 6 + ['b'] * 5
    st = [S(0, 800, HA, AA), S(800, 1600, ['H9', 'H8', 'H1', 'H2', 'H3'], AA)]
    names = [p['name'] for p in game_rotation(st, CODES, 2400, False)['players'] if p['t'] == 'a']
    assert names == ['H1', 'H2', 'H3', 'H4', 'H5', 'H8', 'H9']


def test_skip_rule():
    assert game_rotation([], CODES, 2400, False) is None
    assert game_rotation([S(0, 2000, HA, AA)], CODES, 2400, False) is None
    assert game_rotation([S(0, 2160, HA, AA)], CODES, 2400, False) is not None


def test_gt_and_fields():
    st = [S(0, 2000, HA, AA), S(2000, 400, HA, AA, gt=1)]
    rot = game_rotation(st, CODES, 2400, True)
    assert rot['gt'] == [2000, 2400]
    assert (rot['ta'], rot['tb'], rot['len'], rot['approx']) == ('HOM', 'AWY', 2400, True)
    assert 'gc' not in rot
    assert game_rotation([S(0, 2400, HA, AA)], CODES, 2400, False)['gt'] is None
    p = by_name(rot, 'H1', 'a')
    assert p['code'] == 'CH1' and p['iv'] == [[0, 2400, 0]]


def test_game_length():
    assert game_length([1, 2, 3, 4, 5]) == 2700
    assert game_length([1, 2, 3, 4]) == 2400
    assert game_length([1, 2, 3, 4, 5, 6]) == 3000


def test_team_b_pm_from_b_side():
    rot = game_rotation([S(0, 2400, HA, AA, 10, 4)], CODES, 2400, False)
    assert by_name(rot, 'H1', 'a')['pm'] == 6
    assert by_name(rot, 'A1', 'b')['pm'] == -6


def test_zero_length_stint_gap_merges():
    st = [S(0, 800, HA, AA), S(800, 0, HB, AA, 1, 0), S(800, 800, HA, AA, 2, 0)]
    rot = game_rotation(st, CODES, 1600, False)
    p = by_name(rot, 'H5', 'a')
    assert p['iv'] == [[0, 1600, 2]] and p['sec'] == 1600 and p['pm'] == 2


def test_overtime_bars_past_2400():
    st = [S(0, 2400, HA, AA, 70, 70), S(2400, 300, HB, AA, 5, 3)]
    rot = game_rotation(st, CODES, game_length([1, 2, 3, 4, 5]), False)
    assert rot['len'] == 2700
    assert by_name(rot, 'H6', 'a')['iv'] == [[2400, 2700, 2]]
    assert by_name(rot, 'H1', 'a')['iv'] == [[0, 2700, 2]]


# ---- team_heat ----
from rotation import team_heat


def _pl(code, name, t, st, sec, iv):
    return {'code': code, 'name': name, 't': t, 'st': st, 'sec': sec, 'pm': 0, 'iv': iv}


def _g(gc, ta, tb, players):
    return {'gc': gc, 'ta': ta, 'tb': tb, 'len': 2400, 'approx': False, 'gt': None, 'players': players}


def _two_games():
    g1 = _g(1, 'X', 'Y', [
        _pl('P1', 'One', 'a', 1, 600, [[0, 600, 0]]),
        _pl('P2', 'Two', 'a', 1, 1200, [[0, 1230, 0]]),
        _pl(None, 'Nocode', 'a', 0, 0, []),
        _pl('Q1', 'Que', 'b', 1, 60, [[0, 60, 0]]),
    ])
    g2 = _g(2, 'Z', 'X', [
        _pl('P1', 'One', 'b', 1, 300, [[0, 300, 0]]),
        _pl('P2', 'Two', 'b', 0, 1230, [[1230, 2460, 0]]),
        _pl('Z1', 'Zed', 'a', 1, 60, [[0, 60, 0]]),
    ])
    return [g1, g2]


def test_team_heat_minute_zero_and_gp_gs_mpg():
    out = team_heat(_two_games())
    x = out['X']
    assert x['games'] == 2
    by = {p['name']: p for p in x['players']}
    assert by['One']['heat'][0] == 100 and len(by['One']['heat']) == 40
    assert by['One']['gp'] == 2 and by['One']['gs'] == 2
    assert by['One']['mpg'] == 7.5            # (600 + 300) / 2 / 60
    assert by['Two']['gs'] == 1 and by['Two']['heat'][0] == 50


def test_team_heat_run_end_exclusive_start_inclusive():
    ends = _g(1, 'X', 'Y', [_pl('PE', 'End', 'a', 1, 1230, [[0, 1230, 0]])])
    starts = _g(2, 'X', 'Y', [_pl('PS', 'Start', 'a', 0, 1170, [[1230, 2400, 0]])])
    by = {p['name']: p for p in team_heat([ends, starts])['X']['players']}
    assert by['End']['heat'][19] == 50 and by['End']['heat'][20] == 0      # end exclusive
    assert by['Start']['heat'][19] == 0 and by['Start']['heat'][20] == 50  # start inclusive


def test_team_heat_zero_second_player_counts_in_gp_not_heat():
    by = {p['name']: p for p in team_heat(_two_games())['X']['players']}
    n = by['Nocode']
    assert n['code'] is None and n['gp'] == 1 and n['gs'] == 0 and n['mpg'] == 0
    assert max(n['heat']) == 0


def test_team_heat_ordering_and_traded_player():
    games = _two_games()
    out = team_heat(games)
    assert [p['name'] for p in out['X']['players']] == ['Two', 'One', 'Nocode']
    # Two (mpg 13.7) > One (7.5) > Nocode (0)
    games.append(_g(3, 'Y', 'W', [_pl('P1', 'One', 'a', 1, 600, [[0, 600, 0]])]))
    out = team_heat(games)
    assert out['Y']['games'] == 2 and out['W']['games'] == 1
    assert [p['gp'] for p in out['Y']['players'] if p['name'] == 'One'] == [1]
    assert [p['gp'] for p in out['X']['players'] if p['name'] == 'One'] == [2]


# ── Top Lineups (`lu`) ───────────────────────────────────

def fives(rot, side):
    """The file's lineups of a side as (names, seconds, margin)."""
    return [({rot['players'][i]['name'] for i in x['p']}, x['s'], x['n']) for x in rot['lu'][side]]


def five(n):
    """The five H1-H4 plus one more."""
    return ['H1', 'H2', 'H3', 'H4', n]


def test_lineups_count_the_opening_stretch_and_add_up_a_five_that_returns():
    st = [S(0, 600, HA, AA, 5, 0), S(600, 600, HB, AA, 1, 2), S(1200, 1200, HA, AA, 4, 1)]
    rot = game_rotation(st, CODES, 2400, False)
    assert fives(rot, 'a') == [(set(HA), 1800, 8), (set(HB), 600, -1)]
    assert fives(rot, 'b') == [(set(AA), 2400, -7)]


def test_teammates_with_one_surname_are_two_players():
    one, two = five('JONES, CARLIK'), five('JONES, TYRIQUE')
    rot = game_rotation([S(0, 1200, one, AA, 6, 0), S(1200, 1200, two, AA, 0, 2)], CODES, 2400, False)
    assert fives(rot, 'a') == [(set(one), 1200, 6), (set(two), 1200, -2)]


def test_lineups_listed_two_best_and_the_worst_from_ninety_seconds():
    st = [S(0, 900, five('A'), AA, 9, 0), S(900, 700, five('B'), AA, 4, 0), S(1600, 500, five('C'), AA, 1, 2),
          S(2100, 211, five('D'), AA, 0, 5), S(2311, 89, five('E'), AA, 0, 20)]
    rot = game_rotation(st, CODES, 2400, False)
    assert [x[2] for x in fives(rot, 'a')] == [9, 4, -5]      # the 89 seconds at -20 are not listed


def test_equal_margins_go_to_the_longer_time_then_to_the_order_of_players():
    st = [S(0, 300, five('A'), AA, 2, 0), S(300, 500, five('B'), AA, 2, 0), S(800, 300, five('C'), AA, 2, 0),
          S(1100, 400, five('D'), AA, 0, 3), S(1500, 900, five('E'), AA, 0, 3)]
    rot = game_rotation(st, CODES, 2400, False)
    assert [(x[1], x[2]) for x in fives(rot, 'a')] == [(500, 2), (300, 2), (900, -3)]
    assert 'A' in fives(rot, 'a')[1][0]      # A comes before C among the players


def test_the_worst_is_not_listed_twice():
    rot = game_rotation([S(0, 1200, HA, AA, 0, 4), S(1200, 1200, HB, AA, 0, 2)], CODES, 2400, False)
    assert [x[2] for x in fives(rot, 'a')] == [-2, -4]


def test_margin_follows_the_order_of_plays_at_one_clock():
    # free throws after a substitution at the same clock belong to the five that came on
    df = _game([('BP', None, None, 1, '10:00', HOME), ('2FGM', 2, 0, 1, '08:00', HOME),
                ('CM', None, None, 1, '05:00', HOME), ('IN', None, None, 1, '05:00', HOME2),
                ('FTM', 3, 0, 1, '05:00', HOME2), ('FTM', 4, 0, 1, '05:00', HOME2),
                ('EP', None, None, 4, '00:00', HOME2)])
    rot = game_rotation(extract_stints_detailed(df, 'Lineup_HOM', 'Lineup_AWY'), CODES, 2400, False)
    assert [(x[1], x[2]) for x in fives(rot, 'a')] == [(2100, 2), (300, 2)]      # equal margins: the longer first


@pytest.mark.parametrize('season', [2007, 2016])
def test_lineups_add_up_to_the_players_and_the_final_margin(season):
    path = os.path.join(os.path.dirname(__file__), '..', 'data_cache', f'pbp_lineups_{season}.csv')
    if not os.path.exists(path):
        pytest.skip('no cached season')
    df = pd.read_csv(path, low_memory=False)
    checked = 0
    for _, game in df[df['Gamecode'] <= 30].groupby('Gamecode'):
        cols = [c for c in game.columns if c.startswith('Lineup_') and game[c].notna().any()]
        if len(cols) != 2:
            continue
        stints = extract_stints_detailed(game, *cols)
        rot = game_rotation(stints, {}, game_length(game.loc[game['POINTS_A'].notna(), 'PERIOD']), False)
        if rot is None or any(len(s[k]) != 5 for s in stints for k in ('lineup_a', 'lineup_b')):
            continue
        totals = five_totals(stints, rot['players'])
        for i, p in enumerate(rot['players']):
            assert sum(n for (_, who), (_, n) in totals.items() if i in who) == p['pm']
            assert sum(sec for (_, who), (sec, _) in totals.items() if i in who) == p['sec']
        margin = int(game['POINTS_A'].dropna().iloc[-1] - game['POINTS_B'].dropna().iloc[-1])
        assert sum(n for (side, _), (_, n) in totals.items() if side == 'a') == (
            margin if cols[0].endswith(rot['ta']) else -margin)
        checked += 1
    assert checked >= 20
