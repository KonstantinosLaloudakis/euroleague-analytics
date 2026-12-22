import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from incremental_fetch import played_gamecodes, fetch_missing_games


def test_played_gamecodes(tmp_path):
    p = tmp_path / 'schedule.json'
    p.write_text(json.dumps([
        {'gamecode': 'E2026_3', 'played': 'true'},
        {'gamecode': 'E2026_1', 'played': 'true'},
        {'gamecode': 'E2026_2', 'played': 'false'},
    ]))
    assert played_gamecodes(str(p)) == [1, 3]


def test_only_missing_games_fetched(tmp_path):
    cache = tmp_path / 'c.csv'
    pd.DataFrame({'Gamecode': [1, 1], 'x': [0, 0]}).to_csv(cache, index=False)
    calls = []

    def fetch_one(gc):
        calls.append(gc)
        return pd.DataFrame({'Gamecode': [gc], 'x': [gc]})

    df, failed = fetch_missing_games(str(cache), [1, 2, 3], fetch_one, sleep=lambda s: None)
    assert calls == [2, 3]
    assert failed == []
    assert sorted(df['Gamecode'].unique()) == [1, 2, 3]
    assert sorted(pd.read_csv(cache)['Gamecode'].unique()) == [1, 2, 3]


def test_empty_response_is_retried_then_reported(tmp_path):
    attempts = {'n': 0}

    def flaky(gc):
        attempts['n'] += 1
        if gc == 2:
            return pd.DataFrame()          # what euroleague_api returns on 429
        return pd.DataFrame({'Gamecode': [gc]})

    df, failed = fetch_missing_games(str(tmp_path / 'c.csv'), [1, 2], flaky,
                                     max_retries=3, sleep=lambda s: None)
    assert failed == [2]
    assert attempts['n'] == 1 + (1 + 3)
    assert list(df['Gamecode']) == [1]


def test_exception_then_success(tmp_path):
    state = {'n': 0}

    def fetch_one(gc):
        state['n'] += 1
        if state['n'] == 1:
            raise RuntimeError('429')
        return pd.DataFrame({'Gamecode': [gc]})

    df, failed = fetch_missing_games(str(tmp_path / 'c.csv'), [5], fetch_one, sleep=lambda s: None)
    assert failed == [] and list(df['Gamecode']) == [5]


def test_nothing_missing_no_write(tmp_path):
    df, failed = fetch_missing_games(str(tmp_path / 'none.csv'), [], lambda gc: None, sleep=lambda s: None)
    assert df.empty and failed == [] and not (tmp_path / 'none.csv').exists()


def test_flushes_every_10_games_survives_interrupt(tmp_path):
    import pytest
    cache = tmp_path / 'c.csv'
    n = {'n': 0}

    def fetch_one(gc):
        n['n'] += 1
        if n['n'] == 12:
            raise KeyboardInterrupt()
        return pd.DataFrame({'Gamecode': [gc]})

    with pytest.raises(KeyboardInterrupt):
        fetch_missing_games(str(cache), list(range(1, 21)), fetch_one, sleep=lambda s: None)
    assert sorted(pd.read_csv(cache)['Gamecode']) == list(range(1, 11))
    assert not (tmp_path / 'c.csv.tmp').exists()


# ── Refreshing cached games (late official corrections) ─────────────────────
from datetime import date

from incremental_fetch import (fetch_log_path, load_fetch_log, played_game_dates,
                               refetch_gamecodes)


def test_played_game_dates(tmp_path):
    p = tmp_path / 'schedule.json'
    p.write_text(json.dumps([
        {'gamecode': 'E2026_1', 'played': 'true', 'date': 'Sep 24, 2026'},
        {'gamecode': 'E2026_2', 'played': 'false', 'date': 'Dec 30, 2026'},
        {'gamecode': 'E2026_3', 'played': 'true', 'date': 'bad'},
    ]))
    assert played_game_dates(str(p)) == {1: date(2026, 9, 24)}


def test_refetch_recent_games_and_stalest():
    dates = {1: date(2026, 9, 24), 2: date(2026, 10, 1), 3: date(2026, 12, 12),
             4: date(2026, 12, 17), 5: date(2026, 11, 1)}
    log = {2: '2026-10-02', 5: '2026-12-01', 3: '2026-12-13', 4: '2026-12-18'}
    # recent (within 7 days of Dec 18): 3 (6 days), 4; stalest of the rest: 1 (never logged), then 2
    got = refetch_gamecodes([1, 2, 3, 4, 5], dates, log, date(2026, 12, 18),
                            recent_days=7, stale_per_run=2)
    assert got == [1, 2, 3, 4]


def test_refetch_replaces_cached_rows_and_logs(tmp_path):
    cache = tmp_path / 'pbp_2026.csv'
    pd.DataFrame({'Gamecode': [1, 1, 2, 2], 'x': ['old'] * 4}).to_csv(cache, index=False)
    calls = []

    def fetch_one(gc):
        calls.append(gc)
        return pd.DataFrame({'Gamecode': [gc, gc], 'x': ['new', 'new']})

    dates = {1: date(2026, 12, 17), 2: date(2026, 9, 1), 3: date(2026, 12, 18)}
    df, failed = fetch_missing_games(str(cache), [1, 2, 3], fetch_one, sleep=lambda s: None,
                                     refresh_dates=dates, today=date(2026, 12, 18),
                                     stale_per_run=0)
    assert sorted(calls) == [1, 3]                      # 1 recent, 3 missing; 2 left alone
    assert failed == []
    saved = pd.read_csv(cache)
    assert sorted(saved['Gamecode']) == [1, 1, 2, 2, 3, 3]
    assert set(saved[saved.Gamecode == 1]['x']) == {'new'}
    assert set(saved[saved.Gamecode == 2]['x']) == {'old'}
    log_path = fetch_log_path(str(cache))
    assert log_path.endswith('pbp_2026_fetched.json')
    assert load_fetch_log(log_path) == {1: '2026-12-18', 3: '2026-12-18'}


def test_failed_refetch_keeps_old_rows(tmp_path):
    cache = tmp_path / 'c.csv'
    pd.DataFrame({'Gamecode': [1, 1], 'x': ['old', 'old']}).to_csv(cache, index=False)
    df, failed = fetch_missing_games(str(cache), [1], lambda gc: pd.DataFrame(), sleep=lambda s: None,
                                     max_retries=1, refresh_dates={1: date(2026, 12, 18)},
                                     today=date(2026, 12, 18))
    assert failed == []                                 # a cached game is not a failure
    assert list(pd.read_csv(cache)['x']) == ['old', 'old']
    assert load_fetch_log(fetch_log_path(str(cache))) == {}


def test_much_shorter_refetch_keeps_old_rows(tmp_path):
    cache = tmp_path / 'c.csv'
    pd.DataFrame({'Gamecode': [1] * 10, 'x': ['old'] * 10}).to_csv(cache, index=False)
    df, _ = fetch_missing_games(str(cache), [1], lambda gc: pd.DataFrame({'Gamecode': [1], 'x': ['new']}),
                                sleep=lambda s: None, refresh_dates={1: date(2026, 12, 18)},
                                today=date(2026, 12, 18))
    assert list(pd.read_csv(cache)['x']) == ['old'] * 10


def test_no_refresh_dates_means_no_refetch_and_no_log(tmp_path):
    cache = tmp_path / 'c.csv'
    pd.DataFrame({'Gamecode': [1]}).to_csv(cache, index=False)
    calls = []
    fetch_missing_games(str(cache), [1], lambda gc: calls.append(gc), sleep=lambda s: None)
    assert calls == [] and not os.path.exists(fetch_log_path(str(cache)))


def test_cache_without_the_gamecode_column_is_refused_not_duplicated(tmp_path):
    import pytest
    path = tmp_path / 'c.csv'
    pd.DataFrame({'gamenumber': [1, 2]}).to_csv(path, index=False)
    with pytest.raises(ValueError):
        fetch_missing_games(str(path), [1, 2], lambda gc: pd.DataFrame({'Gamecode': [gc]}), sleep=lambda s: None)
    assert len(pd.read_csv(path)) == 2
