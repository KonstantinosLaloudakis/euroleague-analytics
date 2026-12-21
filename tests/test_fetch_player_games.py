import csv
import json
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.dirname(__file__))
from fetch_player_games import drop_games, fetch_season, schedule_path
from player_games import COLUMNS
from season_config import ALL_SEASONS, CURRENT_SEASON
from test_player_games import _box

PAST = ALL_SEASONS[0]


class FakeBox:
    def __init__(self, empty_for=()):
        self.calls = 0
        self.empty_for = set(empty_for)

    def get_players_boxscore_stats(self, season, gamecode):
        self.calls += 1
        if gamecode in self.empty_for:
            return pd.DataFrame()
        return _box()


def no_sleep(_seconds):
    pass


@pytest.fixture
def season_dir(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    os.makedirs('data_cache')
    rows = [{'gamecode': f'E{PAST}_{n}', 'date': 'Oct 25, 2007', 'round': 'RS', 'gameday': '1', 'played': 'true'}
            for n in (1, 2)]
    with open(schedule_path(PAST), 'w', encoding='utf-8') as f:
        json.dump(rows, f)
    return tmp_path


def test_schedule_path_current_vs_past():
    assert schedule_path(CURRENT_SEASON) == f'schedule_{CURRENT_SEASON}.json'
    assert schedule_path(PAST) == os.path.join('data_cache', f'schedule_{PAST}.json')


def test_fetch_season_writes_normalized_csv(season_dir):
    df, failed = fetch_season(PAST, box=FakeBox(), sleep=no_sleep)
    assert failed == []
    on_disk = pd.read_csv(os.path.join('data_cache', f'player_games_{PAST}.csv'))
    assert list(on_disk.columns) == COLUMNS
    assert set(on_disk['gamecode']) == {1, 2}
    assert set(on_disk['date']) == {'2007-10-25'}


def test_rerun_complete_season_makes_no_calls(season_dir):
    fake = FakeBox()
    fetch_season(PAST, box=fake, sleep=no_sleep)
    calls = fake.calls
    fetch_season(PAST, box=fake, sleep=no_sleep)
    assert fake.calls == calls


def test_empty_api_result_is_reported_not_written(season_dir):
    df, failed = fetch_season(PAST, box=FakeBox(empty_for=[2]), sleep=no_sleep)
    assert failed == [2]
    csv_path = os.path.join('data_cache', f'player_games_{PAST}.csv')
    assert set(pd.read_csv(csv_path)['gamecode']) == {1}


def _seed_numeric_ids(path):
    row = {c: 0 for c in COLUMNS}
    row.update({'season': PAST, 'gamecode': 1, 'date': '2007-10-25', 'phase': 'RS', 'round': '',
                'team': 'OLY', 'opp': 'PAN', 'home': True, 'won': True, 'team_pts': 88, 'opp_pts': 81,
                'player_name': 'X', 'starter': False, 'minutes': 10.0, 'plus_minus': ''})
    rows = [dict(row, player_id='003367'), dict(row, player_id='014163')]
    pd.DataFrame(rows, columns=COLUMNS).to_csv(path, index=False)


def test_resume_preserves_ids_and_integer_columns(season_dir):
    path = os.path.join('data_cache', f'player_games_{PAST}.csv')
    _seed_numeric_ids(path)
    fetch_season(PAST, box=FakeBox(), sleep=no_sleep)
    with open(path, encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))                     # raw text, no pandas dtype inference
    assert {r['player_id'] for r in rows if r['gamecode'] == '1'} == {'003367', '014163'}
    assert {r['round'] for r in rows if r['gamecode'] == '2'} == {'1'}      # not 1.0
    assert {r['round'] for r in rows if r['gamecode'] == '1'} == {''}
    assert {r['team_pts'] for r in rows if r['gamecode'] == '2'} == {'88', '81'}
    assert 'AAA' in {r['player_id'] for r in rows}
    assert {r['plus_minus'] for r in rows if r['player_id'] == 'AAA'} == {'-3'}


def test_drop_games_removes_rows_and_keeps_dtypes(season_dir):
    fetch_season(PAST, box=FakeBox(), sleep=no_sleep)
    assert drop_games(PAST, [2]) == 3
    path = os.path.join('data_cache', f'player_games_{PAST}.csv')
    text = open(path, encoding='utf-8').read()
    assert set(pd.read_csv(path)['gamecode']) == {1}
    assert '1.0' not in text.split('\n')[1].split(',')[4:5]
    assert drop_games(PAST, [99]) == 0
    assert drop_games(PAST + 100, [1]) == 0          # no file: nothing to drop


def test_refetch_games_replaces_them(season_dir):
    fake = FakeBox()
    fetch_season(PAST, box=fake, sleep=no_sleep)
    calls = fake.calls
    drop_games(PAST, [2])
    fetch_season(PAST, box=fake, sleep=no_sleep)
    assert fake.calls == calls + 1
    assert set(pd.read_csv(os.path.join('data_cache', f'player_games_{PAST}.csv'))['gamecode']) == {1, 2}


def test_rebuild_deletes_csv_then_refetches(season_dir):
    fake = FakeBox()
    fetch_season(PAST, box=fake, sleep=no_sleep)
    calls = fake.calls
    df, failed = fetch_season(PAST, box=fake, sleep=no_sleep, rebuild=True)
    assert fake.calls == calls + 2 and failed == []
    assert df['gamecode'].nunique() == 2


def test_current_season_refetches_recent_games(tmp_path, monkeypatch):
    from datetime import date
    from incremental_fetch import fetch_log_path, load_fetch_log
    monkeypatch.chdir(tmp_path)
    os.makedirs('data_cache')
    today = date.today().strftime('%b %d, %Y')
    rows = [{'gamecode': f'E{CURRENT_SEASON}_{n}', 'date': today, 'round': 'RS', 'gameday': '1', 'played': 'true'}
            for n in (1, 2)]
    with open(schedule_path(CURRENT_SEASON), 'w', encoding='utf-8') as f:
        json.dump(rows, f)
    fake = FakeBox()
    fetch_season(CURRENT_SEASON, box=fake, sleep=no_sleep)
    assert fake.calls == 2
    fetch_season(CURRENT_SEASON, box=fake, sleep=no_sleep)
    assert fake.calls == 4                       # both played this week: fetched again
    log = load_fetch_log(fetch_log_path(os.path.join('data_cache', f'player_games_{CURRENT_SEASON}.csv')))
    assert set(log) == {1, 2}
    assert set(pd.read_csv(os.path.join('data_cache', f'player_games_{CURRENT_SEASON}.csv'))['gamecode']) == {1, 2}
