import pandas as pd

from check_player_games import (compare_with_game_highs, compare_with_mvp_stats, coverage, played_or_none,
                                points_mismatches)


def _mvp(players_local, players_road=()):
    def entry(code, points, secs, reb=0, ast=0, val=0):
        return {'player': {'person': {'code': code}},
                'stats': {'points': points, 'timePlayed': secs, 'totalRebounds': reb,
                          'assistances': ast, 'valuation': val}}
    return [{'Gamecode': 5,
             'local.players': [entry(*p) for p in players_local],
             'road.players': [entry(*p) for p in players_road]}]


def _table(rows):
    return pd.DataFrame(rows, columns=['gamecode', 'player_id', 'pts', 'reb', 'ast', 'pir'])


def test_compare_with_mvp_stats_flags_only_differences():
    table = _table([[5, '014163', 11, 0, 0, 0], [5, 'AAA', 7, 0, 0, 0]])
    mvp = _mvp([('014163', 11.0, 1000.0), ('AAA', 9.0, 900.0)], [('BBB', 0.0, 0.0)])
    msgs = compare_with_mvp_stats(table, mvp)
    assert len(msgs) == 1 and 'AAA' in msgs[0] and 'pts' in msgs[0]


def test_compare_with_mvp_stats_reports_missing_player():
    table = _table([[5, '014163', 11, 0, 0, 0]])
    mvp = _mvp([('014163', 11.0, 1000.0), ('CCC', 2.0, 600.0)])
    assert any('CCC' in m for m in compare_with_mvp_stats(table, mvp))


def test_compare_with_mvp_stats_reports_extra_table_player():
    table = _table([[5, '014163', 11, 0, 0, 0], [5, 'ZZZ', 2, 0, 0, 0]])
    mvp = _mvp([('014163', 11.0, 1000.0)])
    assert any('ZZZ' in m for m in compare_with_mvp_stats(table, mvp))


def _highs(points):
    return {'points': [{'season': 2023, 'gamecode': 286, 'player': '008962', 'line': {'points': points}}],
            'rebounds': [], 'assists': [], 'threes': [], 'pir': []}


def _season_table(pts):
    return {2023: pd.DataFrame([{'gamecode': 286, 'player_id': '008962', 'pts': pts, 'reb': 2, 'ast': 0,
                                 'fg3m': 9, 'pir': 46}])}


def test_compare_with_game_highs():
    assert compare_with_game_highs(_season_table(50), _highs(50)) == []
    assert len(compare_with_game_highs(_season_table(48), _highs(50))) == 1


def test_coverage_lists_games_without_dates():
    table = pd.DataFrame({'gamecode': [1, 1, 2], 'date': ['2024-10-01', '2024-10-01', None]})
    assert coverage(table, [1, 2, 3]) == {'games': 2, 'rows': 3, 'missing': [3], 'no_date': [2]}


def test_points_mismatches_flags_team_games_whose_player_points_differ():
    table = pd.DataFrame([
        {'gamecode': 1, 'team': 'OLY', 'pts': 60, 'team_pts': 88},
        {'gamecode': 1, 'team': 'OLY', 'pts': 28, 'team_pts': 88},
        {'gamecode': 1, 'team': 'PAN', 'pts': 71, 'team_pts': 81},
        {'gamecode': 1, 'team': 'PAN', 'pts': 10, 'team_pts': 81},
    ])
    assert points_mismatches(table) == []
    table.loc[3, 'pts'] = 9
    msgs = points_mismatches(table)
    assert len(msgs) == 1 and 'PAN' in msgs[0] and 'game 1' in msgs[0]


def test_played_or_none_reports_missing_schedule(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert played_or_none(1999) is None
