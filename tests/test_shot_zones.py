"""shot_zones: which zone a shot is in, the lists of a season and of careers, and the figures of `check`."""
import json

import pandas as pd
import pytest

import shot_quality as sq
import shot_zones as sz
from season_config import COMPLETED_SEASONS, CURRENT_SEASON

S1, S2 = COMPLETED_SEASONS[-2:]
CLOSE, CORNER, OTHER = (2, 0, 100), (3, 650, 100), (3, 0, 700)   # (value, x, y)


def _frame(rows, season=S2):
    """Prepared shots from rows (code, team, value, x, y, made)."""
    raw = pd.DataFrame([{'ID_PLAYER': f'P{code}', 'TEAM': team, 'ID_ACTION': f"{value}FG{'M' if made else 'A'}",
                         'COORD_X': x, 'COORD_Y': y} for code, team, value, x, y, made in rows])
    df = sq.prepare(raw, season)
    return df.assign(team=df['TEAM'], name='NAME ' + df['code'])


def _shots(code, spot, att, made, team='AAA'):
    return [(code, team, *spot, i < made) for i in range(att)]


def zone_of(value, x, y):
    player, = sz.season_zones(S2, _frame([('A', 'AAA', value, x, y, True)]), 150)['players']
    zone, = set(player) & set(sz.ZONES)
    return zone


def test_a_shot_is_in_one_zone():
    assert zone_of(2, 0, 300) == 'close' and zone_of(2, 0, 301) == 'long'
    assert zone_of(2, 0, 900) == 'long'                       # a two far behind the line is still a two
    assert zone_of(3, 600, 300) == 'corner' and zone_of(3, -650, 0) == 'corner'
    assert zone_of(3, 599, 300) == 'other' and zone_of(3, 600, 301) == 'other'


def test_shots_at_the_origin_or_without_coordinates_are_left_out_and_counted():
    payload = sz.season_zones(S2, _frame([('A', 'AAA', 2, 0, 0, True), ('A', 'AAA', 3, 0, 0, False),
                                          ('A', 'AAA', 2, None, None, True)]), 150)
    assert payload['left_out'] == [3, 2] and payload['players'] == []
    assert payload['league'] == {z: [0, 0] for z in sz.ZONES}
    assert payload['beyond'] == {z: [] for z in sz.ZONES}


def test_season_min_follows_the_main_lists_minimum():
    assert sz.season_min(150) == sz.MIN_SEASON == {'close': 60, 'long': 30, 'corner': 25, 'other': 60}
    assert sz.season_min(75) == {'close': 30, 'long': 15, 'corner': 12, 'other': 30}
    assert sz.season_min(50) == {'close': 20, 'long': 10, 'corner': 8, 'other': 20}


def test_the_league_counts_everyone_and_the_mark_only_the_listed():
    rows = _shots('A', CORNER, 60, 45) + _shots('B', CORNER, 10, 9)
    rows += [s for i in range(31) for s in _shots(f'C{i:02d}', CORNER, 30, 12 if i < 5 else 11)]
    payload = sz.season_zones(S2, _frame(rows), 150)
    assert payload['league']['corner'] == [1000, 400]
    assert payload['beyond']['corner'] == ['A']
    assert payload['season'] == S2 and payload['min'] == sz.MIN_SEASON


def test_a_traded_player_has_one_row_teams_by_attempts():
    rows = _shots('A', CLOSE, 2, 1, team='AAA') + _shots('A', OTHER, 3, 1, team='BBB')
    player, = sz.season_zones(S2, _frame(rows), 150)['players']
    assert player == {'code': 'A', 'name': 'NAME A', 'teams': ['BBB', 'AAA'], 'close': [2, 1], 'other': [3, 1]}


def _file(league, players, zone='corner'):
    """A season file with one zone: league (att, made), players {code: (att, made)}."""
    return {'league': {z: list(league) if z == zone else [0, 0] for z in sz.ZONES},
            'players': [{'code': c, 'name': f'NAME {c}', 'teams': ['AAA'], zone: list(v)}
                        for c, v in sorted(players.items())]}


def test_career_weights_the_league_by_his_attempts_in_each_season():
    files = {S1: _file((1000, 400), {'A': (200, 100)}), S2: _file((1000, 500), {'A': (100, 30)})}
    row, = sz.career_zones(files, [S1, S2])['lists']['corner']
    assert (row['fga'], row['made'], row['exp'], row['var']) == (300, 130, 130.0, 73.0)
    assert (row['first'], row['last']) == (S1, S2)
    assert 'beyond' not in row


def test_career_lists_need_the_career_minimum():
    files = {S2: _file((1000, 600), {'A': (299, 200), 'B': (300, 200), 'C': (300, 250)}, zone='close')}
    careers = sz.career_zones(files, [S2])
    assert careers['min'] == sz.MIN_CAREER == {'close': 300, 'long': 150, 'corner': 100, 'other': 300}
    rows = careers['lists']['close']
    assert [r['code'] for r in rows] == ['C', 'B']                     # most accurate first
    assert [r.get('beyond', False) for r in rows] == [True, True]


def test_check_leaves_out_the_season_being_played():
    files = {S1: _file((1000, 400), {'A': (200, 100), 'B': (200, 60)}),
             S2: _file((1000, 400), {'A': (100, 45), 'B': (100, 35)})}
    before = sz.career_zones(files, [S1, S2])
    files[CURRENT_SEASON] = _file((1000, 900), {'A': (300, 300), 'C': (150, 150)})
    after = sz.career_zones(files, [S1, S2])
    assert after['check'] == before['check'] and (after['check']['from'], after['check']['to']) == (S1, S2)
    assert after['lists'] != before['lists']


def test_top5_pairs_only_those_listed_again():
    now = {c: (100, made) for c, made in zip('ABCDEF', (70, 66, 62, 58, 54, 30))}
    again = {c: (100, 50) for c in 'ABCDF'}                             # E is gone, F was never in the five
    check = sz.career_zones({S1: _file((1000, 400), now), S2: _file((1000, 400), again)}, [S1, S2])['check']
    assert check['zones']['corner']['top5'] == {'now': 0.24, 'next': 0.1, 'n': 4}
    assert check['zones']['corner']['next'] == {'r': None, 'n': 5}       # all equal the next season


def test_top5_takes_the_first_code_of_a_tie():
    # 16 of 32 and 14 of 28 are as accurate as each other; (made - n * p) / n puts 14 of 28 ahead by 2e-17
    now = {**{c: (100, 60) for c in 'ABCD'}, 'E': (32, 16), 'F': (28, 14)}
    again = {'E': (100, 50), 'F': (100, 90)}
    files = {S1: _file((2470, 1073), now), S2: _file((1000, 400), again)}
    check = sz.career_zones(files, [S1, S2])['check']
    assert check['zones']['corner']['top5'] == {'now': 0.066, 'next': 0.1, 'n': 1}


def test_a_career_tie_is_listed_by_code():
    files = {S1: _file((2470, 1073), {'A': (128, 64), 'B': (112, 56)})}
    assert [r['code'] for r in sz.career_zones(files, [S1])['lists']['corner']] == ['A', 'B']


def test_check_with_one_finished_season_has_none_not_nan():
    careers = sz.career_zones({S1: _file((1000, 400), {'A': (200, 100)})}, [S1])
    corner = careers['check']['zones']['corner']
    assert corner['next'] == {'r': None, 'n': 0}
    assert corner['top5'] == {'now': None, 'next': None, 'n': 0}
    assert corner['odd_even'] == {'r': None, 'n': 0}
    assert careers['check']['zones']['close']['share'] == 0.0 and careers['check']['zones']['close']['league'] is None
    json.dumps(careers, allow_nan=False)
