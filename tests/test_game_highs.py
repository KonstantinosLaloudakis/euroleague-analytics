"""Tests for game_highs.py (single-game records from the box scores)."""
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import game_highs
from player_games import DTYPES

ZERO = dict.fromkeys(['starter', 'pts', 'reb', 'ast', 'fg3m', 'stl', 'blk', 'pir', 'fg2m', 'fg2a', 'fg3a', 'ftm',
                      'fta', 'oreb', 'dreb', 'tov', 'pf', 'minutes'], 0)


def box(season=2003, gamecode=1, home=('HOM', 80), away=('AWY', 70), minutes=200, players=()):
    """The player rows of both teams of one game; a filler per team plays the rest of its `minutes`."""
    rows = []
    for (team, pts), (opp, opp_pts), at_home in ((home, away, True), (away, home, False)):
        mine = [(pid, name, stats) for pid, name, t, stats in players if t == team]
        rest = minutes - sum(s.get('minutes', 0) for _, _, s in mine)
        for pid, name, stats in mine + [('X' + team, 'FILLER, ' + team, {'minutes': rest})]:
            rows.append({**ZERO, 'season': season, 'gamecode': gamecode, 'date': f'{season}-11-01', 'phase': 'RS',
                         'round': 4, 'team': team, 'opp': opp, 'home': at_home, 'won': pts > opp_pts,
                         'team_pts': pts, 'opp_pts': opp_pts, 'player_id': pid, 'player_name': name, **stats})
    pg = pd.DataFrame(rows)
    return pg.astype({k: v for k, v in DTYPES.items() if k in pg})


def of(pg, player):
    return next(l for l in game_highs.lines(pg) if l['player'] == player)


def build(pg, **kw):
    return game_highs.build_output(game_highs.lines(pg), 2003, lambda season, gamecode: False, **kw)


def test_a_line_per_player_game():
    pg = box(season=2003, gamecode=113, home=('ZAL', 107), away=('FOR', 117), minutes=200,
             players=[('AAB', 'BEARD, TANOKA', 'ZAL', dict(pts=35, reb=19, ast=0, fg3m=0, stl=2, blk=2, pir=63))])
    line = of(pg, 'AAB')
    assert line['line'] == {'points': 35, 'rebounds': 19, 'assists': 0, 'threes': 0, 'steals': 2, 'blocks': 2,
                            'pir': 63}
    assert (line['team'], line['opp'], line['home'], line['won'], line['final'], line['ot']) == \
        ('ZAL', 'FOR', True, False, '107-117', False)
    assert (line['season'], line['gamecode'], line['phase'], line['round'], line['player_name']) == \
        (2003, 113, 'RS', 4, 'BEARD, TANOKA')
    other = of(pg, 'XFOR')
    assert (other['home'], other['won'], other['final']) == (False, True, '117-107')


def test_a_blank_name_is_none_not_nan():
    """A NaN would make the file unreadable for the browser; the page shows the code instead."""
    out = build(box(players=[('a', float('nan'), 'HOM', dict(pts=20, pir=22))]))
    assert out['points'][0]['player_name'] is None
    json.dumps(out, allow_nan=False)


def test_overtime_comes_from_the_minutes():
    assert of(box(minutes=225), 'XHOM')['ot'] is True and of(box(minutes=225), 'XAWY')['ot'] is True
    assert of(box(minutes=200), 'XHOM')['ot'] is False


def test_numbers_are_plain_json_numbers():
    out = build(box(players=[('a', 'A', 'HOM', dict(pts=20, pir=22))]))
    row = out['points'][0]
    json.dumps(out, allow_nan=False)        # raises on a numpy type or a NaN
    assert all(type(row[k]) is int for k in ('season', 'gamecode', 'round', 'value', 'rank'))
    assert all(type(row[k]) is bool for k in ('home', 'won', 'ot', 'tied', 'has_replay'))
    assert all(type(v) is int for v in row['line'].values())


def test_steals_and_blocks_are_ranked():
    pg = pd.concat([box(season=2001, gamecode=1, players=[('a', 'A', 'HOM', dict(stl=9, blk=5))]),
                    box(season=2002, gamecode=2, players=[('b', 'B', 'HOM', dict(stl=9))]),
                    box(season=2003, gamecode=3, players=[('c', 'C', 'HOM', dict(stl=4))])], ignore_index=True)
    out = build(pg)
    assert [(r['player'], r['rank'], r['tied']) for r in out['steals']] == \
        [('b', 1, True), ('a', 1, True), ('c', 3, False)]
    assert [r['player'] for r in out['blocks']] == ['a']      # the fillers' 0 is on no list


def test_games_scanned_counts_games_not_players():
    pg = pd.concat([box(season=2001, gamecode=1), box(season=2002, gamecode=1), box(season=2002, gamecode=2)],
                   ignore_index=True)
    out = build(pg)
    assert (out['games_scanned'], out['seasons']) == (3, [2001, 2002])


def _line(player, season, gamecode, points, rebounds=0, assists=0, threes=0, pir=0):
    return {'season': season, 'phase': 'RS', 'round': 3, 'gamecode': gamecode,
            'player': player, 'player_name': player, 'team': 'HOM', 'opp': 'AWY',
            'home': True, 'won': True, 'final': '80-70', 'ot': False,
            'line': {'points': points, 'rebounds': rebounds, 'assists': assists,
                     'threes': threes, 'steals': 0, 'blocks': 0, 'pir': pir}}


def test_build_output_ranks_each_stat():
    lines = [_line('a', 2015, 1, 40, rebounds=5, pir=30),
             _line('b', 2016, 2, 40, rebounds=12, threes=8, pir=41),
             _line('c', 2017, 3, 20, assists=15, pir=25)]
    out = game_highs.build_output(lines, current_season=2017, replay=lambda season, gamecode: season == 2016,
                                  generated='2000-01-01')
    assert (out['generated'], out['seasons'], out['current_season'], out['games_scanned']) == \
        ('2000-01-01', [2015, 2017], 2017, 3)
    assert [(r['player'], r['value'], r['rank'], r['tied']) for r in out['points']] == \
        [('b', 40, 1, True), ('a', 40, 1, True), ('c', 20, 3, False)]
    assert [r['player'] for r in out['rebounds']] == ['b', 'a']
    assert [r['player'] for r in out['assists']] == ['c']
    assert [r['player'] for r in out['threes']] == ['b']
    assert [r['player'] for r in out['pir']] == ['b', 'a', 'c']
    assert out['steals'] == out['blocks'] == []
    top = out['points'][0]
    assert (top['season_label'], top['has_replay'], top['line']['rebounds']) == ('2016-17', True, 12)
    assert out['points'][1]['has_replay'] is False
    assert list(top) == ['rank', 'tied', 'season', 'phase', 'round', 'gamecode', 'player', 'player_name', 'team',
                         'opp', 'home', 'won', 'final', 'ot', 'line', 'value', 'season_label', 'has_replay']
