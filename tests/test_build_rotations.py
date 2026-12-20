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
    os.makedirs(os.path.join(out, '2019'))
    with open(os.path.join(out, '2019', '5.json'), 'w') as f:
        f.write('{}')
    build_rotations.build(cache, out, pi, None)
    assert os.path.exists(os.path.join(out, '2019', '5.json'))
    assert json.load(open(os.path.join(out, 'index.json')))['seasons'] == [2019, 2020]
