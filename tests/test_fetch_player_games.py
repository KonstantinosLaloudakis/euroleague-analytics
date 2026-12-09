import json
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.dirname(__file__))
from fetch_player_games import fetch_season, schedule_path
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
