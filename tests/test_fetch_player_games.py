import csv
import json
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.dirname(__file__))
import team_totals
from fetch_player_games import WRONG_LIVE, drop_games, fetch_season, schedule_path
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
    team_totals.save(PAST, {1: {'OLY': dict.fromkeys(team_totals.COLS, 88)}})       # or game 1 is fetched again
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


def _v2_side(team, points, listed=None):
    """One team of a v2 stats payload: a starter with every point, and a player who didn't play."""
    stats = {'timePlayed': 1181.0, 'points': float(points), 'valuation': 7.0, 'fieldGoalsMade2': 1.0,
             'fieldGoalsAttempted2': 2.0, 'fieldGoalsMade3': 3.0, 'fieldGoalsAttempted3': 4.0, 'freeThrowsMade': 5.0,
             'freeThrowsAttempted': 6.0, 'offensiveRebounds': 1.0, 'defensiveRebounds': 2.0, 'totalRebounds': 3.0,
             'assistances': 4.0, 'steals': 5.0, 'turnovers': 6.0, 'blocksFavour': 7.0, 'blocksAgainst': 8.0,
             'foulsCommited': 2.0, 'foulsReceived': 9.0, 'plusMinus': -3.0, 'startFive': True}

    def player(code, st):
        return {'player': {'person': {'code': code, 'name': f'{code}, X'}, 'club': {'code': team}}, 'stats': st}
    return {'coach': None, 'players': [player(f'00{team}', stats),
                                       player(f'DNP{team}', {k: 0.0 for k in stats} | {'startFive': False})],
            'total': {'points': float(points if listed is None else listed)}}


def test_blank_live_box_score_falls_back_to_v2(season_dir):
    asked = []

    def v2(season, gamecode):
        asked.append((season, gamecode))
        return {'local': _v2_side('KHI', 84), 'road': _v2_side('IST', 85)}
    df, failed = fetch_season(PAST, box=FakeBox(empty_for=[2]), sleep=no_sleep, fallback=v2)
    assert failed == [] and asked == [(PAST, 2)]        # only the blank game
    rows = pd.read_csv(os.path.join('data_cache', f'player_games_{PAST}.csv'), dtype={'player_id': str})
    rows = rows[rows['gamecode'] == 2].set_index('team')
    assert sorted(rows.index) == ['IST', 'KHI']         # players who didn't play are left out
    khi = rows.loc['KHI'].to_dict()
    assert {k: khi[k] for k in ('player_id', 'player_name', 'opp', 'home', 'won', 'team_pts', 'opp_pts', 'starter',
                                'minutes', 'pts', 'fg3a', 'reb', 'ast', 'blk', 'blk_against', 'pf', 'fd', 'pir',
                                'plus_minus', 'date', 'round')} == {
        'player_id': '00KHI', 'player_name': '00KHI, X', 'opp': 'IST', 'home': True, 'won': False, 'team_pts': 84,
        'opp_pts': 85, 'starter': True, 'minutes': 19.68, 'pts': 84, 'fg3a': 4, 'reb': 3, 'ast': 4, 'blk': 7,
        'blk_against': 8, 'pf': 2, 'fd': 9, 'pir': 7, 'plus_minus': -3, 'date': '2007-10-25', 'round': 1}
    assert bool(rows.loc['IST', 'won'])


@pytest.mark.parametrize('payload', [
    {}, {'local': None, 'road': None},
    {'local': _v2_side('KHI', 0), 'road': _v2_side('IST', 0)},              # not filled in yet
    {'local': _v2_side('KHI', 84, listed=90), 'road': _v2_side('IST', 85)},  # players don't add up to the total
])
def test_incomplete_v2_box_score_is_a_failure(season_dir, payload):
    _, failed = fetch_season(PAST, box=FakeBox(empty_for=[2]), sleep=no_sleep, fallback=lambda s, g: payload)
    assert failed == [2]


def test_live_box_score_error_falls_back_to_v2(season_dir):
    class Broken(FakeBox):
        def get_players_boxscore_stats(self, season, gamecode):
            raise NotImplementedError
    _, failed = fetch_season(PAST, box=Broken(), sleep=no_sleep,
                             fallback=lambda s, g: {'local': _v2_side('KHI', 84), 'road': _v2_side('IST', 85)})
    assert failed == []


def test_game_with_a_wrong_live_box_score_is_read_from_v2(season_dir, monkeypatch):
    """A live box score can be complete-looking and wrong (2017-18 game 14 misses a player)."""
    monkeypatch.setattr('fetch_player_games.WRONG_LIVE', {(PAST, 2)})
    live = FakeBox()
    _, failed = fetch_season(PAST, box=live, sleep=no_sleep,
                             fallback=lambda s, g: {'local': _v2_side('KHI', 85), 'road': _v2_side('IST', 77)})
    rows = pd.read_csv(os.path.join('data_cache', f'player_games_{PAST}.csv'))
    assert failed == [] and live.calls == 1         # game 1 only
    assert set(rows[rows['gamecode'] == 2]['team_pts']) == {85, 77}


def test_the_known_wrong_game_is_listed():
    assert (2017, 14) in WRONG_LIVE


def _totals_file(season=PAST):
    return team_totals.load(season)


def test_the_official_team_totals_are_kept(season_dir):
    fetch_season(PAST, box=FakeBox(), sleep=no_sleep)
    totals = _totals_file()
    assert set(totals) == {1, 2} and set(totals[1]) == {'OLY', 'PAN'}
    assert totals[1]['OLY']['pts'] == 88            # the Total row; the players listed have 24


def test_a_cached_game_without_team_totals_is_fetched_again(season_dir):
    fake = FakeBox()
    fetch_season(PAST, box=fake, sleep=no_sleep)
    os.remove(team_totals.path(PAST))
    fetch_season(PAST, box=fake, sleep=no_sleep)
    assert fake.calls == 4 and set(_totals_file()) == {1, 2}
    assert len(pd.read_csv(os.path.join('data_cache', f'player_games_{PAST}.csv'))) == 6      # replaced, not doubled


def test_v2_fallback_gives_team_totals_too(season_dir):
    def side(team, points):
        s = _v2_side(team, points)
        s['total'] = {**s['players'][0]['stats'], 'totalRebounds': 9.0}
        return s
    fetch_season(PAST, box=FakeBox(empty_for=[2]), sleep=no_sleep,
                 fallback=lambda s, g: {'local': side('KHI', 84), 'road': side('IST', 85)})
    assert _totals_file()[2]['KHI']['reb'] == 9 and _totals_file()[2]['IST']['pts'] == 85
