"""Build the playoff series of every season for the Series page.

Reads:  data_cache/player_games_{S}.csv; docs/data/archive/{S}/dashboard.json (only whether it exists)
Writes: docs/data/series/{S}.json and docs/data/series/index.json

  python build_series.py [--cache-dir D] [--archive-dir D] [--out D]

Every season is read on each run (a few seconds); files are rewritten only when their bytes change. A completed
season without box scores, or with playoff games missing, is an error (exit 1, nothing written). The current season
never stops the nightly refresh: it has no file before its first playoff game, and after a problem its old file stays
(a warning, exit 0).
"""
import argparse
import json
import os
import sys

import pandas as pd

import player_games
import series_history
from build_onoff import write_if_changed
from season_config import ALL_SEASONS, CURRENT_SEASON

OUT_DIR = os.path.join('docs', 'data', 'series')
ARCHIVE_DIR = os.path.join('docs', 'data', 'archive')


def load_season(season, cache_dir, complete):
    """{slot: series} of one season. Raises ValueError when a completed season is not complete."""
    path = os.path.join(cache_dir, f'player_games_{season}.csv')
    if not os.path.exists(path):
        if complete:
            raise ValueError(f'{path} is missing')
        return {}
    pg = pd.read_csv(path, dtype=player_games.DTYPES, usecols=series_history.USECOLS)
    try:
        return series_history.season_series(pg, complete)
    except ValueError as e:
        raise ValueError(f'{season}: {e}') from e


def load_current(season, cache_dir, out_dir):
    """The current season's series; whatever goes wrong is a warning and the file of an earlier run is kept."""
    old = {}
    try:
        with open(os.path.join(out_dir, f'{season}.json'), encoding='utf-8') as f:
            old = json.load(f)['series']
        series_history.index_row(season, old, False)
    except FileNotFoundError:
        pass
    except Exception as e:      # noqa: BLE001 - never block the refresh
        print(f'WARNING {season}: old file unusable ({type(e).__name__}: {e})')
        old = {}
    try:
        new = load_season(season, cache_dir, complete=False)
    except Exception as e:      # noqa: BLE001 - never block the refresh
        print(f'WARNING {season}: {type(e).__name__}: {e}; ' + ('old file kept' if old else 'left out'))
        return old
    if old and not new:
        print(f'WARNING {season}: no playoff games in {cache_dir} any more; old file kept')
        return old
    return new


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--archive-dir', default=ARCHIVE_DIR)
    ap.add_argument('--out', default=OUT_DIR)
    args = ap.parse_args(argv)
    seasons = {}
    try:
        for s in ALL_SEASONS:
            if s == CURRENT_SEASON:
                seasons[s] = load_current(s, args.cache_dir, args.out)
            else:
                seasons[s] = load_season(s, args.cache_dir, complete=True)
    except ValueError as e:
        print(f'build_series: {e}; nothing written', file=sys.stderr)
        return 1
    if not seasons.get(CURRENT_SEASON):
        print(f'{CURRENT_SEASON}: no playoff games yet')
        seasons.pop(CURRENT_SEASON, None)

    rows = [series_history.index_row(s, series, os.path.exists(os.path.join(args.archive_dir, str(s), 'dashboard.json')))
            for s, series in sorted(seasons.items(), reverse=True)]
    os.makedirs(args.out, exist_ok=True)
    changed = sum(write_if_changed(os.path.join(args.out, f'{s}.json'), {'season': s, 'series': series})
                  for s, series in seasons.items() if series)
    changed += write_if_changed(os.path.join(args.out, 'index.json'), {'seasons': rows})
    for r in rows:
        print(f"  {r['season']}: " + ('no playoffs' if 'played' in r else 'no champion yet' if not r['champion'] else
                                      f"{r['champion']} beat {r['runner_up']} {r['score'][0]}-{r['score'][1]}"))
    print(f'{sum(len(s) for s in seasons.values())} series, {changed} file(s) changed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
