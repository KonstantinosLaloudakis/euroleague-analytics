import json

import pandas as pd

import build_rivalry_notes
from player_games import COLUMNS
from season_config import CURRENT_SEASON


def _write_csv(path, rows):
    base = {c: 0 for c in COLUMNS}
    base.update(phase='RS', round=1, team='AAA', opp='BBB', player_id='001', player_name='Test Player')
    pd.DataFrame([{**base, **r} for r in rows])[COLUMNS].to_csv(path, index=False)


def _setup(tmp_path):
    d = tmp_path / 'cache'
    d.mkdir()
    _write_csv(d / 'player_games_2019.csv',
               [dict(season=2019, gamecode=1, date='2020-01-05', pts=30, pir=35)])
    _write_csv(d / f'player_games_{CURRENT_SEASON}.csv',
               [dict(season=CURRENT_SEASON, gamecode=1, date='2026-12-05', team='AAA', opp='BBB'),
                dict(season=CURRENT_SEASON, gamecode=1, date='2026-12-05', team='BBB', opp='AAA',
                     player_id='002', player_name='Other Player'),
                dict(season=CURRENT_SEASON, gamecode=2, date='2026-12-06', team='CCC', opp='AAA',
                     player_id='003', player_name='Third Player')])
    return str(d / 'player_games_*.csv')


def _run(tmp_path, glob_):
    return build_rivalry_notes.main(csv_glob=glob_, out_path=str(tmp_path / 'out' / 'rivalry_notes.json'),
                                    schedule_path=str(tmp_path / 'missing.json'))


def test_main_writes_every_pair(tmp_path):
    glob_ = _setup(tmp_path)
    assert _run(tmp_path, glob_) == 0
    data = json.loads((tmp_path / 'out' / 'rivalry_notes.json').read_text(encoding='utf-8'))
    assert data['season'] == CURRENT_SEASON
    assert data['since'] == '2007-08'
    assert sorted(data['pairs']) == ['AAA-BBB', 'AAA-CCC', 'BBB-CCC']


def test_second_run_writes_nothing(tmp_path, capsys):
    glob_ = _setup(tmp_path)
    _run(tmp_path, glob_)
    assert 'written' in capsys.readouterr().out.splitlines()[-1]
    _run(tmp_path, glob_)
    assert 'unchanged' in capsys.readouterr().out.splitlines()[-1]
