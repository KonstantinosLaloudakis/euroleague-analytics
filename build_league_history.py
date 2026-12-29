"""Build the data of How the Game Changed: league averages of every season and the findings about them.

Reads:  data_cache/player_games_{S}.csv (with coaches_{S}.json, through page_data.load_games, and schedule_{S}.json),
        data_cache/team_totals_{S}.json, docs/data/current/pace.json (from calculate_game_records.py)
Writes: docs/data/league_history.json

  python build_league_history.py [--cache-dir D] [--data-dir D] [--out F]

The season being played is the current one while it has no champion: it is in `rows` but in no sentence, and `current`
names it. A completed season with missing data is an error (exit 1, nothing written). Trouble with the current season
keeps the old file (a message, exit 0); its games without team totals are only left out (a warning).
"""
import argparse
import os
import sys

import pandas as pd

import clubs
import coach_pages
import league_history
import team_totals
from build_onoff import write_if_changed
from game_pace import REGULAR_PHASES
from page_data import DATA_DIR, load_games, read_json
from season_config import BOX_SEASONS, CURRENT_SEASON

USECOLS = coach_pages.USECOLS + ['player_id']


def _league(d):
    return [{k: r[k] for k in ('season', 'pace', 'pts_per_game', 'ortg')} for r in d['league']]


def load_totals(cache_dir):
    """`team_totals.frame` of all seasons; a ValueError about a file that cannot be read has its season in `seasons`."""
    frames = []
    for s in BOX_SEASONS:
        try:
            frames.append(team_totals.frame([s], cache_dir))
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            error = ValueError(f'{team_totals.path(s, cache_dir)} is not readable ({e})')
            error.seasons = [s]
            raise error from e
    found = [f for f in frames if not f.empty]
    return pd.concat(found, ignore_index=True) if found else team_totals.frame([])


def build(pg, totals, pace_league):
    """The payload of league_history.json."""
    mine = pg[pg['season'] == CURRENT_SEASON]
    playing = None if mine.empty else clubs.open_season(coach_pages.team_games(mine), CURRENT_SEASON)
    rows = league_history.season_rows(pg, totals, pace_league, playing)
    current = next((r for r in rows if r['s'] == playing), None)
    if playing is not None:
        games = pg[(pg['season'] == playing) & pg['phase'].isin(REGULAR_PHASES)]['gamecode'].nunique()
        left_out = games - (current['gp'] if current else 0)
        if left_out:
            print(f'WARNING {playing}: {left_out} game(s) without team totals left out')
    return {'current': current and playing, 'line_moved': league_history.LINE_MOVED, 'rows': rows,
            **league_history.findings([r for r in rows if r['s'] != playing])}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--data-dir', default=DATA_DIR)
    ap.add_argument('--out', help='default: league_history.json in the data folder')
    args = ap.parse_args(argv)
    try:
        loaded = load_games(args.cache_dir, BOX_SEASONS, CURRENT_SEASON, USECOLS)
        if not loaded:
            return 0
        pace = read_json(os.path.join(args.data_dir, 'current', 'pace.json'), _league, [])
        payload = build(loaded[0], load_totals(args.cache_dir), pace)
    except ValueError as e:
        print(f'build_league_history: {e}; nothing written', file=sys.stderr)
        return 0 if getattr(e, 'seasons', None) == [CURRENT_SEASON] else 1
    changed = write_if_changed(args.out or os.path.join(args.data_dir, 'league_history.json'), payload)
    print(f"{len(payload['rows'])} seasons; league_history.json {'written' if changed else 'unchanged'}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
