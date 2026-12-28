import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from player_games import (COLUMNS, FORFEITS, STAT_COLUMNS, fix_team, game_rows, normalize_player_id, parse_minutes,
                          schedule_context, unknown_starters, v2_box)

CTX = {'date': '2007-10-25', 'phase': 'RS', 'round': 1}

_STATS = ['Points', 'FieldGoalsMade2', 'FieldGoalsAttempted2', 'FieldGoalsMade3', 'FieldGoalsAttempted3',
          'FreeThrowsMade', 'FreeThrowsAttempted', 'OffensiveRebounds', 'DefensiveRebounds', 'TotalRebounds',
          'Assistances', 'Steals', 'Turnovers', 'BlocksFavour', 'BlocksAgainst', 'FoulsCommited', 'FoulsReceived',
          'Valuation', 'Plusminus']


def _row(player_id, team, home, minutes, name=None, starter=0.0, **stats):
    row = {'Season': 2007, 'Gamecode': 1, 'Home': home, 'Player_ID': player_id, 'IsStarter': starter,
           'IsPlaying': 0.0, 'Team': team, 'Dorsal': '1', 'Player': name or player_id, 'Minutes': minutes}
    row.update({c: 0.0 for c in _STATS})
    row.update(stats)
    return row


def _box(home_team='OLY', away_team='PAN'):
    return pd.DataFrame([
        _row('PAAA', home_team, 1, '32:03', 'WOODS, QYNTEL', starter=1.0, Points=19.0, Valuation=17.0,
             Plusminus=-3.0),
        _row('PBBB', home_team, 1, '07:57', 'SMITH, JOHN', Points=5.0),
        _row('PCCC', home_team, 1, 'DNP', 'BENCH, DNP'),
        _row('PDDD', away_team, 0, '25:30', 'JONES, TOM', starter=1.0, Points=12.0),
        _row('PEEE', away_team, 0, '00:00', 'ZERO, MIN'),
        _row('Team', home_team, 1, '', 'Team'),
        _row('Total', home_team, 1, '200:00', 'Total', Points=88.0),
        _row('Team', away_team, 0, '', 'Team'),
        _row('Total', away_team, 0, '200:00', 'Total', Points=81.0),
    ])


def test_parse_minutes():
    assert parse_minutes('32:03') == 32.05
    assert parse_minutes('45:30') == 45.5      # overtime
    assert parse_minutes('01:23') == 1.38
    for v in ('DNP', '', None, float('nan'), '00:00'):
        assert parse_minutes(v) is None


def test_normalize_player_id():
    assert normalize_player_id('PBFY') == 'BFY'
    assert normalize_player_id('P003367') == '003367'
    assert normalize_player_id(' PTFV ') == 'TFV'
    assert normalize_player_id('014163') == '014163'


def test_schedule_context():
    ctx = schedule_context([{'gamecode': 'E2007_8', 'date': 'Oct 25, 2007', 'round': 'RS', 'gameday': '1',
                             'played': 'true'}])
    assert ctx == {8: {'date': '2007-10-25', 'phase': 'RS', 'round': 1}}


def test_drops_team_total_and_dnp_rows():
    out = game_rows(_box(), 2007, 1, CTX)
    assert list(out.columns) == COLUMNS
    assert len(out) == 3                                   # 2 home + 1 away who played
    assert not out['player_id'].isin(['Team', 'Total']).any()
    assert out['minutes'].gt(0).all()


def test_game_context_and_result():
    out = game_rows(_box(), 2007, 1, CTX)
    home = out[out['home']].iloc[0]
    assert (home['team_pts'], home['opp_pts'], home['won']) == (88, 81, True)
    assert (home['team'], home['opp']) == ('OLY', 'PAN')
    away = out[~out['home']].iloc[0]
    assert (away['team_pts'], away['opp_pts'], away['won']) == (81, 88, False)
    assert (away['team'], away['opp']) == ('PAN', 'OLY')
    assert (home['season'], home['gamecode'], home['date'], home['phase'], home['round']) == (
        2007, 1, '2007-10-25', 'RS', 1)


def test_stat_mapping():
    stats = {c: float(i + 1) for i, c in enumerate(_STATS)}
    box = pd.concat([pd.DataFrame([_row('PXYZ', 'OLY', 1, '10:30', 'DOE, JANE', starter=1.0, **stats)]),
                     _box().iloc[[5, 6, 7, 8]]], ignore_index=True)
    r = game_rows(box, 2007, 1, CTX).iloc[0]
    expected = {'pts': 'Points', 'fg2m': 'FieldGoalsMade2', 'fg2a': 'FieldGoalsAttempted2',
                'fg3m': 'FieldGoalsMade3', 'fg3a': 'FieldGoalsAttempted3', 'ftm': 'FreeThrowsMade',
                'fta': 'FreeThrowsAttempted', 'oreb': 'OffensiveRebounds', 'dreb': 'DefensiveRebounds',
                'reb': 'TotalRebounds', 'ast': 'Assistances', 'stl': 'Steals', 'tov': 'Turnovers',
                'blk': 'BlocksFavour', 'blk_against': 'BlocksAgainst', 'pf': 'FoulsCommited',
                'fd': 'FoulsReceived', 'pir': 'Valuation', 'plus_minus': 'Plusminus'}
    for out_col, src in expected.items():
        assert r[out_col] == stats[src], out_col
    assert r['starter'] is True or r['starter'] == True  # noqa: E712
    assert r['player_name'] == 'DOE, JANE'
    assert r['player_id'] == 'XYZ'
    assert r['minutes'] == 10.5


def test_missing_schedule_row_leaves_context_empty():
    out = game_rows(_box(), 2007, 1, None)
    assert out['date'].isna().all() and out['phase'].isna().all() and out['round'].isna().all()
    assert len(out) == 3


def test_blank_stats_in_object_columns_become_zero():
    box = _box()
    box['Points'] = box['Points'].astype(object)
    box.loc[box['Player_ID'] == 'PBBB', 'Points'] = ''
    box['Plusminus'] = box['Plusminus'].astype(object)
    box.loc[box['Player_ID'] == 'PBBB', 'Plusminus'] = None
    out = game_rows(box, 2007, 1, CTX)
    smith = out[out['player_id'] == 'BBB'].iloc[0]
    assert smith['pts'] == 0
    assert pd.isna(smith['plus_minus'])


def test_schedule_context_skips_malformed_rows():
    good = {'gamecode': 'E2007_8', 'date': 'Oct 25, 2007', 'round': 'RS', 'gameday': '1'}
    bad = [{'gamecode': 'E2007_9', 'date': 'not a date', 'round': 'RS', 'gameday': '1'},
           {'gamecode': 'E2007_10', 'date': 'Oct 25, 2007', 'round': 'RS'},
           {'date': 'Oct 25, 2007', 'round': 'RS', 'gameday': '1'}]
    assert schedule_context(bad + [good]) == {8: {'date': '2007-10-25', 'phase': 'RS', 'round': 1}}


def test_string_typed_total_points_are_coerced():
    box = _box()
    box['Points'] = box['Points'].astype(object)
    box.loc[box['Player_ID'] == 'Total', 'Points'] = ['88', '81']
    out = game_rows(box, 2007, 1, CTX)
    home = out[out['home']].iloc[0]
    assert (home['team_pts'], home['opp_pts'], home['won']) == (88, 81, True)


def test_the_old_seasons_have_no_plus_minus():
    """The box scores before 2007-08 give 0 for everybody: missing, not zero."""
    assert game_rows(_box(), 2004, 1, CTX)['plus_minus'].isna().all()
    box = _box()
    box.loc[box['Player_ID'] == 'PBBB', 'Plusminus'] = 0.0
    assert game_rows(box, 2007, 1, CTX).set_index('player_id').loc['BBB', 'plus_minus'] == 0


def test_fix_team_only_for_the_listed_code_and_seasons():
    assert fix_team(2005, 'ULK') == 'UKS' and fix_team(2001, 'ULK ') == 'UKS'
    assert fix_team(2006, 'ULK') == 'ULK' and fix_team(2005, 'TEL') == 'TEL'
    assert pd.isna(fix_team(2005, float('nan')))


def test_the_forfeits_are_listed():
    assert FORFEITS == {(2001, 264), (2003, 200)}


@pytest.mark.parametrize('marked, unknown', [
    (4, [False] * 4 + [True] * 8),      # nobody can say which of the others started
    (5, [False] * 12),
    (6, [True] * 12),                   # too many marks: none of them can be trusted
    (11, [True] * 12),
])
def test_unknown_starters(marked, unknown):
    rows = [{'season': 2001, 'gamecode': 1, 'team': team, 'starter': i < starters}
            for team, starters in (('AAA', marked), ('BBB', 5)) for i in range(12)]
    assert list(unknown_starters(pd.DataFrame(rows))) == unknown + [False] * 12


def _v2(points, listed):
    stats = {src[0].lower() + src[1:]: 0.0 for src in STAT_COLUMNS.values()}
    stats.update(timePlayed=600.0, points=points, plusMinus=0.0, startFive=True)
    player = {'player': {'person': {'code': 'AAA', 'name': 'X, Y'}, 'club': {'code': 'OLY'}}, 'stats': stats}
    side = {'players': [player], 'total': {'points': listed}}
    return {'local': side, 'road': side}


def test_v2_box_takes_a_score_difference_only_when_told_to():
    assert v2_box(_v2(80.0, 81.0)) is None
    box = v2_box(_v2(80.0, 81.0), check=False)
    assert list(box[box['Player_ID'] == 'Total']['Points']) == [81.0, 81.0]
    assert v2_box(_v2(0.0, 0.0), check=False) is None                       # still blank
    assert v2_box({'local': {'players': [], 'total': {'points': 2.0}}}, check=False) is None
