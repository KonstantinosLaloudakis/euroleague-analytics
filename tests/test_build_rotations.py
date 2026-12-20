"""build_rotations: one rotation JSON per game, pruning, index."""
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import build_rotations

HOME = str(['H1, X', 'H2, X', 'H3, X', 'H4, X', 'H5, X'])
AWAY = str(['A1, X', 'A2, X', 'A3, X', 'A4, X', 'A5, X'])


def _rows(gc, periods=(1, 2, 3, 4)):
    rows = []
    for p in periods:
        for t, clock in (('BP', '10:00'), ('2FGM', '05:00'), ('EP', '00:00')):
            rows.append({'Gamecode': gc, 'NUMBEROFPLAY': len(rows), 'CODETEAM': 'HOM',
                         'PLAYER_ID': 'P000001' if t == '2FGM' else None,
                         'PLAYER': 'H1, X' if t == '2FGM' else None,
                         'PLAYTYPE': t, 'POINTS_A': 2 * p if t != 'BP' else 2 * (p - 1),
                         'POINTS_B': 0, 'PERIOD': p, 'MARKERTIME': clock,
                         'Lineup_HOM': HOME, 'Lineup_AWY': AWAY})
    return rows


def _setup(tmp_path, games):
    cache = tmp_path / 'cache'
    cache.mkdir()
    rows = []
    for gc, periods in games.items():
        rows += _rows(gc, periods)
    pd.DataFrame(rows).to_csv(cache / 'pbp_lineups_2020.csv', index=False)
    pd.DataFrame({'gamenumber': list(games), 'homecode': 'HOM'}).to_csv(cache / 'games_2020.csv', index=False)
    return str(cache), str(tmp_path / 'out'), str(tmp_path / 'player_index.json')


def test_writes_game_and_index(tmp_path):
    cache, out, pi = _setup(tmp_path, {1: (1, 2, 3, 4)})
    rep = build_rotations.build(cache, out, pi, None)
    assert rep['games_written'] == 1 and rep['games_skipped'] == 0
    g = json.load(open(os.path.join(out, '2020', '1.json'), encoding='utf-8'))
    assert g['gc'] == 1 and g['ta'] == 'HOM' and g['tb'] == 'AWY' and g['len'] == 2400
    assert len(g['players']) == 10 and all(p['st'] == 1 for p in g['players'])
    assert json.load(open(os.path.join(out, 'index.json')))['seasons'] == [2020]
    rep2 = build_rotations.build(cache, out, pi, None)
    assert rep2['games_written'] == 0 and rep2['games_unchanged'] == 1


def test_prunes_stale_and_skipped(tmp_path):
    cache, out, pi = _setup(tmp_path, {1: (1, 2, 3, 4), 2: (1,)})
    os.makedirs(os.path.join(out, '2020'))
    for n in ('999.json', '2.json'):
        with open(os.path.join(out, '2020', n), 'w') as f:
            f.write('{}')
    rep = build_rotations.build(cache, out, pi, None)
    assert rep['games_skipped'] == 1 and rep['removed'] == 2
    assert sorted(os.listdir(os.path.join(out, '2020'))) == ['1.json']


def test_other_season_dirs_untouched_and_indexed(tmp_path):
    cache, out, pi = _setup(tmp_path, {1: (1, 2, 3, 4)})
    _game_file(out, 2019, 5, 'AAA', 'BBB')
    build_rotations.build(cache, out, pi, None)
    assert os.path.exists(os.path.join(out, '2019', '5.json'))
    assert json.load(open(os.path.join(out, 'index.json')))['seasons'] == [2019, 2020]


def _game_file(out, season, gc, ta, tb):
    d = os.path.join(out, str(season))
    os.makedirs(d, exist_ok=True)
    players = [{'code': 'P1', 'name': 'One', 't': 'a', 'st': 1, 'sec': 600, 'pm': 0, 'iv': [[0, 600, 0]]},
               {'code': None, 'name': 'Two', 't': 'b', 'st': 0, 'sec': 60, 'pm': 0, 'iv': [[600, 660, 0]]}]
    with open(os.path.join(d, f'{gc}.json'), 'w', encoding='utf-8') as f:
        json.dump({'gc': gc, 'ta': ta, 'tb': tb, 'len': 2400, 'approx': False, 'gt': None,
                   'players': players}, f)


def test_summaries_from_disk_without_lineup_csvs(tmp_path):
    out = str(tmp_path / 'out')
    cache = tmp_path / 'cache'
    cache.mkdir()
    _game_file(out, 2019, 1, 'AAA', 'BBB')
    _game_file(out, 2019, 2, 'BBB', 'AAA')
    rep = build_rotations.build(str(cache), out, str(tmp_path / 'pi.json'), None)
    assert rep['teams_written'] == 1 and rep['teams_unchanged'] == 0
    t = json.load(open(os.path.join(out, 'teams', '2019.json'), encoding='utf-8'))
    assert t['season'] == 2019 and sorted(t['teams']) == ['AAA', 'BBB']
    assert t['teams']['AAA']['games'] == 2
    assert t['teams']['AAA']['players'][0]['heat'][0] == 50
    assert json.load(open(os.path.join(out, 'index.json'))) == {'seasons': [2019]}
    rep2 = build_rotations.build(str(cache), out, str(tmp_path / 'pi.json'), None)
    assert rep2['teams_written'] == 0 and rep2['teams_unchanged'] == 1
    assert json.load(open(os.path.join(out, 'index.json'))) == {'seasons': [2019]}


def test_stale_summary_removed(tmp_path):
    out = str(tmp_path / 'out')
    cache = tmp_path / 'cache'
    cache.mkdir()
    _game_file(out, 2019, 1, 'AAA', 'BBB')
    os.makedirs(os.path.join(out, 'teams'))
    for n in ('2018.json', '2019.json'):
        with open(os.path.join(out, 'teams', n), 'w') as f:
            f.write('{}')
    build_rotations.build(str(cache), out, str(tmp_path / 'pi.json'), None)
    assert sorted(os.listdir(os.path.join(out, 'teams'))) == ['2019.json', 'index.json']
    assert json.load(open(os.path.join(out, 'index.json')))['seasons'] == [2019]


def test_team_index_lists_seasons_per_team(tmp_path):
    out = str(tmp_path / 'out')
    cache = tmp_path / 'cache'
    cache.mkdir()
    _game_file(out, 2018, 1, 'AAA', 'BBB')
    _game_file(out, 2019, 2, 'AAA', 'CCC')   # BBB absent in 2019, CCC new
    _game_file(out, 2020, 3, 'AAA', 'BBB')
    build_rotations.build(str(cache), out, str(tmp_path / 'pi.json'), None)
    path = os.path.join(out, 'teams', 'index.json')
    idx = json.load(open(path, encoding='utf-8'))
    assert idx == {'AAA': [2018, 2019, 2020], 'BBB': [2018, 2020], 'CCC': [2019]}
    assert json.load(open(os.path.join(out, 'index.json'))) == {'seasons': [2018, 2019, 2020]}
    before = open(path, 'rb').read()
    build_rotations.build(str(cache), out, str(tmp_path / 'pi.json'), None)
    assert open(path, 'rb').read() == before
    assert os.path.exists(os.path.join(out, 'teams', '2019.json'))


def test_team_summary_approx_from_game_files(tmp_path):
    out = str(tmp_path / 'out')
    cache = tmp_path / 'cache'
    cache.mkdir()
    _game_file(out, 2018, 1, 'AAA', 'BBB')
    _game_file(out, 2019, 2, 'AAA', 'BBB')
    p = os.path.join(out, '2018', '1.json')
    g = json.load(open(p)); g['approx'] = True
    json.dump(g, open(p, 'w'))
    build_rotations.build(str(cache), out, str(tmp_path / 'pi.json'), None)
    t = lambda s: json.load(open(os.path.join(out, 'teams', f'{s}.json')))
    assert t(2018)['approx'] is True and t(2019)['approx'] is False
