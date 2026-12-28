"""Per-game incremental fetching for the current season.

Re-downloading a whole season every night got CI throttled (HTTP 429), so
fetchers only request played games that are not cached yet, pause between
calls, and back off when the API returns nothing for a game that was played
(euroleague_api turns 429s into empty frames).

The league keeps correcting play-by-play for weeks after a game (foul types,
rebounds, timestamps), so a fetcher can also pass `refresh_dates`: every run
then refetches the games played in the last RECENT_DAYS days plus the
STALE_PER_RUN games fetched longest ago, recording fetch dates in
`<cache>_fetched.json`, so the whole season is refreshed in rotation.
"""
import json
import os
import time
from datetime import date, datetime

import pandas as pd

RECENT_DAYS = 7       # refetch every game played this recently
STALE_PER_RUN = 20    # plus this many of the games fetched longest ago
MIN_ROW_SHARE = 0.5   # a refetch with fewer rows than this share of the cached ones is ignored


def played_gamecodes(schedule_path):
    """Gamecodes (int) of played games from a schedule_{season}.json file."""
    with open(schedule_path, encoding='utf-8') as f:
        rows = json.load(f)
    codes = {int(str(r['gamecode']).split('_')[-1])
             for r in rows if str(r.get('played', '')).lower() == 'true'}
    return sorted(codes)


def played_game_dates(schedule_path):
    """{gamecode (int): date} of played games with a readable date."""
    with open(schedule_path, encoding='utf-8') as f:
        rows = json.load(f)
    dates = {}
    for r in rows:
        if str(r.get('played', '')).lower() != 'true':
            continue
        try:
            dates[int(str(r['gamecode']).split('_')[-1])] = datetime.strptime(r['date'], '%b %d, %Y').date()
        except (KeyError, ValueError):
            continue
    return dates


def fetch_log_path(cache_path):
    """Where a cache's per-game fetch dates live: pbp_2026.csv -> pbp_2026_fetched.json."""
    return os.path.splitext(cache_path)[0] + '_fetched.json'


def load_fetch_log(path):
    """{gamecode (int): 'YYYY-MM-DD' last fetched}; {} when missing or unreadable."""
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding='utf-8') as f:
            return {int(k): v for k, v in json.load(f).items()}
    except (ValueError, OSError):
        return {}


def save_fetch_log(path, log):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump({str(k): log[k] for k in sorted(log)}, f, indent=0)
    os.replace(tmp, path)


def refetch_gamecodes(cached, game_dates, fetch_log, today,
                      recent_days=RECENT_DAYS, stale_per_run=STALE_PER_RUN):
    """Cached games to fetch again: played within `recent_days` of `today`, plus
    the `stale_per_run` others fetched longest ago (never logged counts as oldest)."""
    recent = {gc for gc in cached
              if gc in game_dates and (today - game_dates[gc]).days <= recent_days}
    rest = sorted((gc for gc in cached if gc not in recent),
                  key=lambda gc: (fetch_log.get(gc, ''), gc))
    return sorted(recent | set(rest[:stale_per_run]))


def _is_empty(result):
    if result is None:
        return True
    if isinstance(result, pd.DataFrame):
        return result.empty
    return len(result) == 0


class NoRetry(Exception):
    """Raised by a `fetch_one` whose answer will not change: the game fails without being asked again."""


def fetch_with_retry(fetch_one, gc, max_retries=4, sleep=time.sleep):
    """Call fetch_one(gc), retrying with exponential backoff (4, 8, 16, 32s).

    An exception or an empty result (euroleague_api turns 429s into empty
    frames) counts as a failure. Returns the first non-empty result, or None
    if every attempt failed or `fetch_one` raised NoRetry.
    """
    for attempt in range(1 + max_retries):
        try:
            result = fetch_one(gc)
        except NoRetry as e:
            print(f"    game {gc}: {e}")
            return None
        except Exception as e:
            print(f"    game {gc}: {type(e).__name__}: {e}")
            result = None
        if not _is_empty(result):
            return result
        if attempt < max_retries:
            sleep(4 * 2 ** attempt)
    return None


def _write_atomic(df, cache_path):
    tmp = cache_path + '.tmp'
    df.to_csv(tmp, index=False)
    os.replace(tmp, cache_path)


def fetch_missing_games(cache_path, gamecodes, fetch_one, gamecode_col='Gamecode',
                        delay=0.5, max_retries=4, sleep=time.sleep, flush_every=10, dtype=None,
                        refresh_dates=None, today=None,
                        recent_days=RECENT_DAYS, stale_per_run=STALE_PER_RUN, also=()):
    """Fetch games in `gamecodes` that aren't in the CSV at `cache_path`.

    `dtype` is passed to read_csv when re-reading the cache (keeps ids as text, nullable ints).
    With `refresh_dates` ({gamecode: date played}), cached games chosen by
    `refetch_gamecodes` are fetched again and replace their rows; a refetch that
    fails or comes back with far fewer rows keeps the cached rows. Fetch dates
    are kept in `fetch_log_path(cache_path)`. The cached games in `also` are fetched again too.
    Returns (full DataFrame, list of gamecodes not in the cache that still failed).
    """
    existing = pd.DataFrame()
    if os.path.exists(cache_path):
        existing = pd.read_csv(cache_path, low_memory=False, dtype=dtype)
    have = set()
    if not existing.empty and gamecode_col not in existing.columns:
        # Without it every cached game looks missing and would be appended a second time.
        raise ValueError(f'{cache_path} has rows but no {gamecode_col} column')
    if not existing.empty:
        have = set(existing[gamecode_col].dropna().astype(int))

    missing = [gc for gc in gamecodes if gc not in have]
    if missing:
        print(f"  {len(have)} games cached, fetching {len(missing)} new: {missing[:10]}{'...' if len(missing) > 10 else ''}")

    log_path, log, refetch = None, {}, []
    if refresh_dates is not None:
        today = today or date.today()
        log_path = fetch_log_path(cache_path)
        log = load_fetch_log(log_path)
        refetch = refetch_gamecodes([gc for gc in gamecodes if gc in have], refresh_dates, log,
                                    today, recent_days, stale_per_run)
    refetch = sorted(set(refetch) | (set(also) & have & set(gamecodes)))
    if refetch:
        print(f"  refreshing {len(refetch)} cached games: {refetch[:10]}{'...' if len(refetch) > 10 else ''}")

    def flush(frames):
        nonlocal existing
        replaced = {gc for gc, _ in frames if gc in have}
        if replaced:
            existing = existing[~existing[gamecode_col].isin(replaced)]
        existing = pd.concat([existing, *(df for _, df in frames)], ignore_index=True)
        _write_atomic(existing, cache_path)       # survive CI kill mid-backfill
        if log_path:
            save_fetch_log(log_path, log)

    new_frames, failed = [], []
    for gc in missing + refetch:
        df = fetch_with_retry(fetch_one, gc, max_retries=max_retries, sleep=sleep)
        if df is None:
            if gc in have:
                print(f"    game {gc}: refetch failed, keeping cached rows")
            else:
                failed.append(gc)
            continue
        if gc in have:
            old_rows = int((existing[gamecode_col] == gc).sum())
            if len(df) < MIN_ROW_SHARE * old_rows:
                print(f"    game {gc}: refetch has {len(df)} rows vs {old_rows} cached, keeping cached rows")
                continue
        if gamecode_col not in df.columns:
            df[gamecode_col] = gc
        new_frames.append((gc, df))
        if log_path:
            log[gc] = today.isoformat()
        if len(new_frames) >= flush_every:
            flush(new_frames)
            new_frames = []
        sleep(delay)

    if new_frames:
        flush(new_frames)
    if failed:
        print(f"  WARNING: {len(failed)} games failed, will retry next run: {failed}")
    return existing, failed
