"""Fetch per-game box scores for the current season into mvp_all_game_stats_{S}.json.

Incremental: only played games that are missing are requested (with retry/backoff
from incremental_fetch), so a throttled run can never replace a good file with a
partial one. Because the league corrects box scores after the game, each run also
refetches the games played in the last week and the ones fetched longest ago
(`incremental_fetch.refetch_gamecodes`; fetch dates in mvp_all_game_stats_{S}_fetched.json);
a refetch that fails keeps the cached record.
The JSON keeps the nested player lists, so it is never round-tripped via CSV.
"""
import json
import os
import sys
import time
from datetime import date

from euroleague_api import game_stats

from incremental_fetch import (RECENT_DAYS, STALE_PER_RUN, save_fetch_log, fetch_log_path, fetch_with_retry,
                               load_fetch_log, played_game_dates, played_gamecodes, refetch_gamecodes)
from season_config import CURRENT_SEASON


def _gamecode(record):
    gc = record.get('GameCode', record.get('Gamecode'))
    try:
        return int(gc)
    except (TypeError, ValueError):
        return None


def game_codes_in(records):
    return {gc for gc in map(_gamecode, records) if gc is not None}


def load_records(path):
    if not os.path.exists(path):
        return []
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        print(f"  WARNING: could not read {path} ({e}); starting from empty")
        return []
    return data if isinstance(data, list) else []


def _write_atomic(records, path):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(records, f, indent=4)
    os.replace(tmp, path)


def _save(records, path, floor):
    """Write records unless that would leave fewer games than `floor`."""
    n = len(game_codes_in(records))
    if n < floor:
        print(f"  WARNING: refusing to write {n} games over existing {floor}")
        return False
    _write_atomic(records, path)
    return True


def update_game_stats(path, gamecodes, fetch_one, delay=0.5, max_retries=4,
                      sleep=time.sleep, flush_every=10, refresh_dates=None, today=None,
                      recent_days=RECENT_DAYS, stale_per_run=STALE_PER_RUN):
    """Append box scores for games in `gamecodes` missing from the JSON at `path`.

    fetch_one(gc) returns a DataFrame (one row per game). With `refresh_dates`
    ({gamecode: date played}), cached games chosen by `refetch_gamecodes` are
    fetched again and replace their records (fetch dates in `fetch_log_path(path)`).
    Returns (records, failed gamecodes). The file never ends up with fewer games
    than it started with.
    """
    records = load_records(path)
    have = game_codes_in(records)
    floor = len(have)
    missing = [gc for gc in gamecodes if gc not in have]
    if missing:
        print(f"  {len(have)} games cached, fetching {len(missing)} new: "
              f"{missing[:10]}{'...' if len(missing) > 10 else ''}")

    log_path, log, refetch = None, {}, []
    if refresh_dates is not None:
        today = today or date.today()
        log_path = fetch_log_path(path)
        log = load_fetch_log(log_path)
        refetch = refetch_gamecodes([gc for gc in gamecodes if gc in have], refresh_dates, log,
                                    today, recent_days, stale_per_run)
        if refetch:
            print(f"  refreshing {len(refetch)} cached games: {refetch[:10]}{'...' if len(refetch) > 10 else ''}")

    def save():
        if _save(records, path, floor) and log_path:   # survive CI kill mid-backfill
            save_fetch_log(log_path, log)

    failed, pending = [], 0
    for gc in missing + refetch:
        df = fetch_with_retry(fetch_one, gc, max_retries=max_retries, sleep=sleep)
        if df is None:
            if gc in have:
                print(f"    game {gc}: refetch failed, keeping cached record")
            else:
                failed.append(gc)
            continue
        df = df.copy()
        df['GameCode'] = gc
        if gc in have:
            records[:] = [r for r in records if _gamecode(r) != gc]
        records.extend(json.loads(df.to_json(orient='records')))
        if log_path:
            log[gc] = today.isoformat()
        pending += 1
        if pending >= flush_every:
            save()
            pending = 0
        sleep(delay)

    if pending:
        save()
    if failed:
        print(f"  WARNING: {len(failed)} games failed, will retry next run: {failed}")
    return records, failed


def main():
    season = CURRENT_SEASON
    schedule_path = f'schedule_{season}.json'
    if not os.path.exists(schedule_path):
        print(f"{schedule_path} not found - run fetch_schedule.py first")
        return 1
    # The API returns non-empty frames with no players for unplayed games, so
    # only request games the schedule marks as played (Fetch Schedule runs first).
    game_codes = played_gamecodes(schedule_path)
    if not game_codes:
        print("No games played yet.")
        return 0

    out_path = f'mvp_all_game_stats_{season}.json'
    print(f"Box scores {season}: {len(game_codes)} played games in schedule")
    gst = game_stats.GameStats()
    records, _failed = update_game_stats(
        out_path, game_codes, lambda gc: gst.get_game_stats(season, gc),
        refresh_dates=played_game_dates(schedule_path))
    print(f"{out_path}: {len(game_codes_in(records))} games")
    # exit 1 only if games were played but nothing could be cached
    return 1 if not records else 0


if __name__ == "__main__":
    sys.exit(main())
