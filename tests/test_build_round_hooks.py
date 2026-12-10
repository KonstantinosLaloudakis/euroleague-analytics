import json
import os

import pandas as pd

import build_round_hooks
from player_games import COLUMNS
from season_config import CURRENT_SEASON


def _write_csv(path, rows):
    base = {c: 0 for c in COLUMNS}
    base.update(phase='RS', round=1, team='AAA', opp='BBB', player_id='001', player_name='Test Player')
    pd.DataFrame([{**base, **r} for r in rows])[COLUMNS].to_csv(path, index=False)


def _setup(tmp_path, current=True):
    d = tmp_path / 'cache'
    d.mkdir()
    _write_csv(d / 'player_games_2019.csv',
               [dict(season=2019, gamecode=1, date='2020-01-05', pts=30, pir=35)])
    if current:
        _write_csv(d / f'player_games_{CURRENT_SEASON}.csv',
                   [dict(season=CURRENT_SEASON, gamecode=1, date='2026-12-05', pts=12, pir=10)])
    return str(d / 'player_games_*.csv')


class Resp:
    def raise_for_status(self):
        pass

    def json(self):
        return {'data': [{'person': {'code': '001', 'name': 'TEST', 'birthDate': '1990-01-05T00:00:00'}},
                         {'person': {'code': '999', 'name': 'GONE', 'birthDate': '1985-01-05T00:00:00'}}]}


def _run(tmp_path, glob_):
    return build_round_hooks.main(csv_glob=glob_, out_dir=str(tmp_path / 'out'),
                                  roster_cache=str(tmp_path / 'roster.json'),
                                  get=lambda url, timeout: Resp())


def test_build_script_writes_once(tmp_path):
    glob_ = _setup(tmp_path)
    assert _run(tmp_path, glob_) == 0
    paths = [tmp_path / 'out' / 'round_hooks.json', tmp_path / 'out' / 'on_this_day.json']
    assert all(p.exists() for p in paths)
    before = [(p.read_bytes(), os.stat(p).st_mtime_ns) for p in paths]
    assert _run(tmp_path, glob_) == 0
    after = [(p.read_bytes(), os.stat(p).st_mtime_ns) for p in paths]
    assert before == after
    day = json.loads(paths[1].read_text(encoding='utf-8'))
    assert [b['player_id'] for b in day['01-05']['birthdays']] == ['001']


def test_build_script_no_current_games(tmp_path):
    glob_ = _setup(tmp_path, current=False)
    def no_fetch(url, timeout):
        raise AssertionError('roster must not be fetched without current games')

    assert build_round_hooks.main(csv_glob=glob_, out_dir=str(tmp_path / 'out'),
                                  roster_cache=str(tmp_path / 'roster.json'), get=no_fetch) == 0
    hooks = json.loads((tmp_path / 'out' / 'round_hooks.json').read_text(encoding='utf-8'))
    assert hooks == {'season': CURRENT_SEASON, 'phase': None, 'round': None,
                     'milestones': [], 'streaks': []}
    day = json.loads((tmp_path / 'out' / 'on_this_day.json').read_text(encoding='utf-8'))
    assert all(v['birthdays'] == [] for v in day.values())


def test_build_script_fetch_fails_no_cache(tmp_path):
    glob_ = _setup(tmp_path)

    def boom(url, timeout):
        raise RuntimeError('offline')

    assert build_round_hooks.main(csv_glob=glob_, out_dir=str(tmp_path / 'out'),
                                  roster_cache=str(tmp_path / 'roster.json'), get=boom) == 0
    day = json.loads((tmp_path / 'out' / 'on_this_day.json').read_text(encoding='utf-8'))
    assert (tmp_path / 'out' / 'round_hooks.json').exists()
    assert all(v['birthdays'] == [] for v in day.values())
