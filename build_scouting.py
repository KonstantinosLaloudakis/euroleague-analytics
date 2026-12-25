"""Build the Scouting Report's files: so far the assisted baskets of each player and season.

Reads:  data_cache/pbp_{S}.csv (current season: the file build_lineups.pbp_source picks)
Writes: data_cache/roles_{S}.json = {player code: [baskets followed by a teammate's assist, baskets]}

  python build_scouting.py [--all] [--cache-dir D]

Reading every season of play-by-play is too slow for every run, so the files are committed: the default run rewrites the
current season, --all every season. Files are rewritten only when their bytes change. A completed season that cannot be
read is an error (exit 1). Trouble with the current season keeps the old file (a message, exit 0).
"""
import argparse
import json
import os
import sys

import pandas as pd

import build_lineups
import scouting
from build_onoff import write_if_changed
from season_config import ALL_SEASONS, CURRENT_SEASON

CACHE_DIR = build_lineups.CACHE_DIR
PBP_COLUMNS = ['Gamecode', 'CODETEAM', 'PLAYER_ID', 'PLAYTYPE']


def _roles_path(season, cache_dir):
    return os.path.join(cache_dir, f'roles_{season}.json')


def _pbp_path(season, cache_dir):
    """The current season of the real cache is read from the same file as the lineups."""
    if season == CURRENT_SEASON and os.path.realpath(cache_dir) == os.path.realpath(CACHE_DIR):
        return build_lineups.pbp_source(season)
    return os.path.join(cache_dir, f'pbp_{season}.csv')


def write_roles(season, cache_dir=CACHE_DIR):
    """Count one season's assisted baskets; True when its file changed. Raises when the play-by-play cannot be read
    or has no baskets."""
    path = _pbp_path(season, cache_dir)
    roles = scouting.assisted(pd.read_csv(path, usecols=PBP_COLUMNS, low_memory=False))
    if not roles:
        raise ValueError(f'no baskets in {path}')
    return write_if_changed(_roles_path(season, cache_dir), dict(sorted(roles.items())))


def load_roles(season, cache_dir=CACHE_DIR):
    """{player code: [assisted, baskets]} as stored; {} when the season has no file."""
    try:
        with open(_roles_path(season, cache_dir), encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--all', action='store_true', help='every season, not only the current one')
    parser.add_argument('--cache-dir', default=CACHE_DIR)
    args = parser.parse_args(argv)
    failed = []
    for season in ALL_SEASONS if args.all else [CURRENT_SEASON]:
        try:
            changed = write_roles(season, args.cache_dir)
        except (OSError, ValueError) as e:
            print(f'{season}: assisted baskets not counted, old file kept ({e})')
            if season != CURRENT_SEASON:
                failed.append(season)
            continue
        print(f'{season}: {"written" if changed else "unchanged"}')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
