"""Build the data of "Is it real yet?" (starts.html) and of the Season replay on the season pages.

Reads:  data_cache/player_games_{S}.csv, data_cache/coaches_{S}.json, data_cache/team_totals_{S}.json,
        schedule_{S}.json
Writes: docs/data/starts/{S}.json and docs/data/starts/index.json

  python build_starts.py [--cache-dir D] [--data-dir D] [--out D]

Every season is read on each run; a file is rewritten only when its bytes change. The rules are those of build_clubs.py:
a completed season without box scores or coach codes is an error (exit 1, nothing written). Trouble with the current
season keeps the old files (a message, exit 0).

{S}.json: every season with games; per team its results, and offensive and defensive rating after each game (the means of
`coach_pages.team_games`, as on the club pages, over the games of `starts.games`).
index.json: `teams` = the team-seasons starts are compared with and `seasons` = their seasons; `now` = the open season's
results so far (null without one); `curve` = how much of a start lasts; `last` = the longest start to pick.
"""
import argparse
import os
import sys

import clubs
import coach_pages
import starts
import team_totals
from page_data import DATA_DIR, load_games, write_files
from season_config import ALL_SEASONS, CURRENT_SEASON


def build(pg, codes, schedule, cache_dir):
    """{file name: payload}."""
    tg = coach_pages.add_coaches(coach_pages.team_games(pg, team_totals.frame(ALL_SEASONS, cache_dir)), codes)
    playing = coach_pages.still_playing(tg, CURRENT_SEASON, schedule)
    rows = clubs.season_rows(tg, {}, CURRENT_SEASON, playing)        # only the finishes: no standings needed
    finishes = {(r['season'], t): r['finish'] for t, team_rows in rows.items() for r in team_rows}
    g = starts.games(tg)
    seasons = sorted(int(s) for s in g['season'].unique())
    waiting = clubs.open_season(tg, CURRENT_SEASON)
    sample = starts.sample(g, finishes, [s for s in seasons if s != waiting])
    index = {'first': starts.FIRST, 'last': starts.last_start(sample), 'min_left': starts.MIN_LEFT,
             'min_similar': starts.MIN_SIMILAR, 'stopped': clubs.STOPPED,
             'seasons': sorted({r['s'] for r in sample}), 'teams': sample, 'now': starts.now(g, waiting),
             'curve': starts.curve(g, sample)}
    return {'index.json': index, **{f'{s}.json': starts.season_file(g, s) for s in seasons}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--data-dir', default=DATA_DIR)
    ap.add_argument('--out', help='default: starts/ in the data folder')
    args = ap.parse_args(argv)
    try:
        loaded = load_games(args.cache_dir, ALL_SEASONS, CURRENT_SEASON, coach_pages.USECOLS)
        if not loaded:
            return 0
        files = build(*loaded, args.cache_dir)
    except ValueError as e:
        print(f'build_starts: {e}; nothing written', file=sys.stderr)
        return 0 if getattr(e, 'seasons', None) == [CURRENT_SEASON] else 1
    changed, removed = write_files(args.out or os.path.join(args.data_dir, 'starts'), files)
    index = files['index.json']
    print(f"{len(index['teams'])} team-seasons, starts up to {index['last']} games; "
          f'{changed} files changed, {removed} removed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
