"""Build the best team games of All-Time Records: the top single games of every season, at all venues, home and away.

Reads:  docs/data/finder/index.json and finder/teams/{S}.json (written by build_player_pages.py), the names of the
        Replay files in docs/data/{S}/
Writes: docs/data/current/team_highs.json

  python build_team_highs.py [--data-dir D] [--out F]

A season of the index that cannot be read is an error (exit 1, nothing written).
"""
import argparse
import os
import sys

import team_highs
from page_data import DATA_DIR, replay_check
from pbp_games import write_json_if_changed
from season_config import CURRENT_SEASON


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data-dir', default=DATA_DIR)
    ap.add_argument('--out', help='default: current/team_highs.json in the data folder')
    args = ap.parse_args(argv)
    try:
        rows = team_highs.load(args.data_dir)
    except ValueError as e:
        print(f'build_team_highs: {e}; nothing written', file=sys.stderr)
        return 1
    out = team_highs.build_output(rows, CURRENT_SEASON, replay_check(args.data_dir, CURRENT_SEASON))
    path = args.out or os.path.join(args.data_dir, 'current', 'team_highs.json')
    write_json_if_changed(path, out, team_highs.CONTENT_KEYS)
    print(f"Team highs: {out['games_scanned']} games")
    if out['all']['points']:
        top = out['all']['points'][0]
        print(f"  Top scoring game: {top['team']} {top['value']} (vs {top['opp']}, {top['season_label']})")
    return 0


if __name__ == '__main__':
    sys.exit(main())
