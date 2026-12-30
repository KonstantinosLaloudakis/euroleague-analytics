"""Build the Game Highs lists of All-Time Records: the best single games of every season's box scores.

Reads:  data_cache/player_games_{S}.csv (with coaches_{S}.json, through page_data.load_games, and schedule_{S}.json),
        data_cache/suproleague/ and data_cache/fiba/ (suproleague.load, fiba_seasons.load) when they are there, the
        names of the Replay files in docs/data/{S}/
Writes: docs/data/current/game_highs.json

  python build_game_highs.py [--cache-dir D] [--data-dir D] [--out F]

Not part of calculate_game_records.py: that also runs in the daily replay job, which lacks the box scores of the season
being played. A completed season with missing data is an error (exit 1, nothing written). Trouble with the current season
alone keeps the old file (a message, exit 0), so that none of its records drops off for a night.
"""
import argparse
import os
import sys

import coach_pages
import fiba_seasons
import game_highs
import suproleague
from page_data import DATA_DIR, check_scores, load_games, replay_check
from pbp_games import write_json_if_changed
from season_config import BOX_SEASONS, CURRENT_SEASON

USECOLS = coach_pages.USECOLS + ['player_id', 'player_name', 'pts', 'reb', 'stl', 'blk', 'pir']


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--data-dir', default=DATA_DIR)
    ap.add_argument('--out', help='default: current/game_highs.json in the data folder')
    args = ap.parse_args(argv)
    try:
        loaded = load_games(args.cache_dir, BOX_SEASONS, CURRENT_SEASON, USECOLS)
        if not loaded:
            return 0
        lines = game_highs.lines(loaded[0])
        supro = suproleague.load(args.cache_dir, usecols=USECOLS + ['ot'])
        if supro is not None:
            lines += game_highs.lines(supro, comp=suproleague.COMP)
        fiba = fiba_seasons.load(args.cache_dir, usecols=USECOLS + ['ot'])
        if fiba is not None:
            check_scores(fiba)
            lines += game_highs.lines(fiba)
        out = game_highs.build_output(lines, CURRENT_SEASON, replay_check(args.data_dir, CURRENT_SEASON))
    except ValueError as e:
        print(f'build_game_highs: {e}; nothing written', file=sys.stderr)
        return 0 if getattr(e, 'seasons', None) == [CURRENT_SEASON] else 1
    path = args.out or os.path.join(args.data_dir, 'current', 'game_highs.json')
    write_json_if_changed(path, out, game_highs.CONTENT_KEYS)
    print(f"Game highs: {out['games_scanned']} games")
    if out['points']:
        top = out['points'][0]
        print(f"  Top scoring game: {top['player_name']} {top['value']} "
              f"({top['team']} vs {top['opp']}, {top['season_label']})")
    return 0


if __name__ == '__main__':
    sys.exit(main())
