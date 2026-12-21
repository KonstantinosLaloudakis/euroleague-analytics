"""Build data_cache/pbp_lineups_{S}.csv from our own play-by-play and box scores.

Reads:  data_cache/pbp_{S}.csv (current season: or the root pbp_{S}.csv from this run's
        fetch_pbp.py, whichever has more games), data_cache/player_games_{S}.csv
Writes: data_cache/pbp_lineups_{S}.csv (event rows plus Lineup_{TEAM} columns)

  python build_lineups.py            # current season
  python build_lineups.py --season S
  python build_lineups.py --all      # every season that has both inputs

Exit code 1 if any built season still has a player-game over the minutes guard.
"""
import argparse
import os
import sys
import time

import pandas as pd

from lineup_rebuild import rebuild_season
from player_games import DTYPES
from season_config import ALL_SEASONS, CURRENT_SEASON

CACHE_DIR = 'data_cache'
ROOT_DIR = '.'   # fetch_pbp.py writes pbp_{S}.csv here


def _n_games(path):
    return pd.read_csv(path, usecols=['Gamecode'])['Gamecode'].nunique()


def pbp_source(season):
    """PBP file to rebuild from: data_cache/pbp_{S}.csv, or for the current season
    the root pbp_{S}.csv when it holds more games (the same run's fresh fetch;
    the cache copy is only refreshed by the daily WP job). None if neither exists."""
    cache = os.path.join(CACHE_DIR, f'pbp_{season}.csv')
    cands = [p for p in ([cache] + ([os.path.join(ROOT_DIR, f'pbp_{season}.csv')]
                                    if season == CURRENT_SEASON else []))
             if os.path.exists(p)]
    if not cands:
        return cache
    best = max(cands, key=_n_games)   # ties keep the cache copy (listed first)
    if len(cands) > 1:
        print(f'{season}: play-by-play from {best} '
              f'({", ".join(f"{p}: {_n_games(p)} games" for p in cands)})')
    return best


def _paths(season):
    return (pbp_source(season),
            os.path.join(CACHE_DIR, f'player_games_{season}.csv'),
            os.path.join(CACHE_DIR, f'pbp_lineups_{season}.csv'))


def build_season(season):
    """Build and write one season; returns the summary dict, or None when an input is missing."""
    pbp_path, box_path, out_path = _paths(season)
    if not (os.path.exists(pbp_path) and os.path.exists(box_path)):
        return None
    pbp = pd.read_csv(pbp_path, low_memory=False)
    box = pd.read_csv(box_path, dtype=DTYPES)
    rows, summary = rebuild_season(pbp, box)
    rows.to_csv(out_path, index=False)
    return summary


def format_summary(season, s):
    games = s['games'] or 1
    return (f"{season}: games {s['games']}, valid all game {s['valid_all_game']} "
            f"({100 * s['valid_all_game'] / games:.1f}%), broken {s['broken']}, "
            f"late sub runs placed {s['late_subs_placed']}, events held for sub batches {s.get('events_held', 0)}, "
            f"guard hits {s['guard_hits']} (remaining {s['guard_remaining']}), "
            f"median coverage {100 * s['median_coverage']:.1f}%")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--season', type=int, help='one season (default: current)')
    parser.add_argument('--all', action='store_true', help='every season with both input files')
    args = parser.parse_args(argv)
    seasons = ALL_SEASONS if args.all else [args.season or CURRENT_SEASON]
    status = 0
    for season in seasons:
        start = time.time()
        summary = build_season(season)
        if summary is None:
            print(f'{season}: pbp_{season}.csv or player_games_{season}.csv missing, skipped')
            if args.season and not args.all:
                status = 1
            continue
        print(f'{format_summary(season, summary)} [{time.time() - start:.0f}s]')
        if summary['guard_remaining'] > 0:
            status = 1
    return status


if __name__ == '__main__':
    sys.exit(main())
