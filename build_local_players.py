"""Build the data of Local Players (local-players.html).

Reads:  data_cache/player_games_{S}.csv, data_cache/coaches_{S}.json, data_cache/origins.json, schedule_{S}.json
Writes: docs/data/local_players/{S}.json and docs/data/local_players/index.json

  python build_local_players.py [--cache-dir D] [--data-dir D] [--out D]

Every season is read on each run; a file is rewritten only when its bytes change. The rules are those of build_clubs.py:
a completed season without box scores or coach codes is an error (exit 1, nothing written), and so is one with birth
countries known for under 95% of its minutes: a lost origins.json would be refilled by the fetch with this season's
players only. Trouble with the current season keeps the old files (a message, exit 0), also birth countries known for
under 95% of its minutes, a club without a country in origins.py and an unreadable origins.json. In a completed season
such a club is an error.

index.json: every season's share of local players (by birth and by nationality), every club's in every season with its
place and finish, where the minutes come from, and the players without a birth country.
{S}.json: per club of the season its local players.
"""
import argparse
import os
import sys

import clubs
import coach_pages
import local_players
import origins
from page_data import DATA_DIR, load_games, write_files
from season_config import ALL_SEASONS, CURRENT_SEASON

USECOLS = coach_pages.USECOLS + ['player_id', 'player_name', 'pts']
KNOWN = .95             # of a season's minutes, the least share with a known birth country


def build(pg, codes, schedule, people):
    """{file name: payload}."""
    tg = coach_pages.add_coaches(coach_pages.team_games(pg), codes)          # only the results: no totals needed
    playing = coach_pages.still_playing(tg, CURRENT_SEASON, schedule)
    rows = clubs.season_rows(tg, {}, CURRENT_SEASON, playing)        # only the finishes: no standings needed
    finishes = {(r['season'], t): r['finish'] for t, team_rows in rows.items() for r in team_rows}
    tagged = local_players.tag(pg, people)
    known = (tagged['minutes'].where(tagged['birth'].notna(), 0).groupby(tagged['season']).sum()
             / tagged.groupby('season')['minutes'].sum())
    low = known[known < KNOWN]
    if len(low):
        e = ValueError('; '.join(f'{s}: birth country known for {x:.1%} of the minutes' for s, x in low.items()))
        e.seasons = [int(s) for s in low.index]
        raise e
    index = local_players.index(tagged, finishes, clubs.open_season(tg, CURRENT_SEASON))
    return {'index.json': index, **{f'{s}.json': local_players.season_file(tagged, s) for s in index['seasons']}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--data-dir', default=DATA_DIR)
    ap.add_argument('--out', help='default: local_players/ in the data folder')
    args = ap.parse_args(argv)
    try:
        people = origins.load(os.path.join(args.cache_dir, 'origins.json'))
    except ValueError as e:
        print(f'build_local_players: {e}; old files kept, nothing written', file=sys.stderr)
        return 0
    try:
        loaded = load_games(args.cache_dir, ALL_SEASONS, CURRENT_SEASON, USECOLS)
        if not loaded:
            return 0
        files = build(*loaded, people)
    except ValueError as e:
        print(f'build_local_players: {e}; nothing written', file=sys.stderr)
        return 0 if getattr(e, 'seasons', None) == [CURRENT_SEASON] else 1
    changed, removed = write_files(args.out or os.path.join(args.data_dir, 'local_players'), files)
    index = files['index.json']
    print(f"{len(index['seasons'])} seasons, {len(index['clubs'])} club seasons, "
          f"{len(index['unknown'])} without a birth country; {changed} files changed, {removed} removed")
    return 0


if __name__ == '__main__':
    sys.exit(main())
