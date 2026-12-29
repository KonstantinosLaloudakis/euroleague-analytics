"""Build the Greatest Teams page's file: every team-season that is over, with its strength and score.

Reads:  data_cache/player_games_{S}.csv, data_cache/coaches_{S}.json, data_cache/final_standings.json,
        standings_{S}.json (current season), schedule_{S}.json
Writes: docs/data/greatest_teams.json

  python build_greatest_teams.py [--cache-dir D] [--data-dir D] [--out F]

Every season but those of greatest_teams.LEFT_OUT is read on each run; the file is rewritten only when its bytes change.
The rules are those of build_clubs.py, so ratings, records and finishes equal the club pages: a completed season without box scores or coach codes is an error
(exit 1, nothing written). Trouble with the current season keeps the old file (a message, exit 0). Missing standings only
give a warning.

In the file: `teams` in score order, `a` = place by score, `b` = by strength alone, `r` = rating place of `n` teams in the
season; the current season is in once it has a champion. `now` = its teams so far while it has none. `sd` = how many points of
strength gap make one standard deviation of a game (greatest_teams.gap_sd, completed seasons), for the odds of one team-season
against another: Phi(gap / sd).
"""
import argparse
import os
import sys

import clubs
import coach_pages
import greatest_teams
from build_onoff import write_if_changed
from page_data import DATA_DIR, load_games, load_standings
from season_config import BOX_SEASONS, CURRENT_SEASON


def build(pg, codes, schedule, cache_dir):
    """The payload of the file."""
    tg = coach_pages.add_coaches(coach_pages.team_games(pg), codes)
    played = sorted(int(s) for s in tg['season'].unique())
    standings = load_standings(cache_dir, CURRENT_SEASON, CURRENT_SEASON in played)
    playing = coach_pages.still_playing(tg, CURRENT_SEASON, schedule)
    rows = clubs.season_rows(tg, standings, CURRENT_SEASON, playing)
    strength = greatest_teams.strengths(rows)
    waiting = clubs.open_season(tg, CURRENT_SEASON)
    teams = greatest_teams.ranked(rows, strength, waiting)
    sd = greatest_teams.gap_sd(tg, [s for s in played if s != CURRENT_SEASON])
    return {'seasons': [min(r['s'] for r in teams), max(r['s'] for r in teams)], 'bonus': greatest_teams.BONUS,
            'sd': round(sd, 2), 'teams': teams, 'now': greatest_teams.now(rows, strength, teams, waiting)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--data-dir', default=DATA_DIR)
    ap.add_argument('--out', help='default: greatest_teams.json in the data folder')
    args = ap.parse_args(argv)
    try:
        seasons = [s for s in BOX_SEASONS if s not in greatest_teams.LEFT_OUT]
        loaded = load_games(args.cache_dir, seasons, CURRENT_SEASON, clubs.USECOLS)
        if not loaded:
            return 0
        payload = build(*loaded, args.cache_dir)
    except ValueError as e:
        print(f'build_greatest_teams: {e}; nothing written', file=sys.stderr)
        return 0 if getattr(e, 'seasons', None) == [CURRENT_SEASON] else 1
    changed = write_if_changed(args.out or os.path.join(args.data_dir, 'greatest_teams.json'), payload)
    print(f"{len(payload['teams'])} team-seasons, sd {payload['sd']}; file {'changed' if changed else 'unchanged'}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
