"""Build the Timeouts page data: runs of 8+ points and what a timeout by the victim does.

Reads:  PBP via build_lineups.pbp_source(S), data_cache/coaches_{S}.json (optional), data_cache/coach_people.json
Writes: docs/data/timeouts/{S}.json and docs/data/timeouts/index.json

  python build_timeouts.py        # current season + index; earlier season files are read from disk
  python build_timeouts.py --all  # every season with play-by-play (after a change in coaches.py too)

Files are rewritten only when their bytes change.
"""
import argparse
import json
import os
import re
import sys

import pandas as pd

import big_moments
import coaches
import garbage_time
import possessions
import timeouts
from build_lineups import pbp_source
from build_onoff import write_if_changed
from lineup_utils import _garbage_rows
from season_config import ALL_SEASONS, CURRENT_SEASON

OUT_DIR = os.path.join('docs', 'data', 'timeouts')
PBP_COLUMNS = ['Gamecode', 'NUMBEROFPLAY', 'CODETEAM', 'PLAYTYPE', 'MARKERTIME', 'POINTS_A', 'POINTS_B', 'PERIOD', 'MINUTE',
               'PLAYER_ID']


def build_season(season, wp, cache_dir='data_cache', names=None):
    path = pbp_source(season)
    if not os.path.exists(path):
        return None
    pbp = pd.read_csv(path, low_memory=False, usecols=lambda c: c in PBP_COLUMNS)
    cached = coaches.load_season(season, cache_dir)
    games, coach_games, approx, extras = [], {}, False, {}
    for gc, g in pbp.groupby('Gamecode', sort=True):
        teams = timeouts.detect_teams(g)
        if teams is None:
            continue
        g = timeouts.prepare_game(g)
        approx = approx or big_moments._is_minute_only(g['MARKERTIME'].to_numpy())
        gt = _garbage_rows(g, wp)
        games.append((int(gc), timeouts.decision_points(g, gt)))
        extras[int(gc)] = (possessions.counted_possessions(g, gt), possessions.counted_trips(g, gt))
        # side A of the play-by-play is the home team, as in the coach cache
        coach_games[int(gc)] = dict(zip(teams, coaches.game_codes(cached.get(int(gc)))))
    return timeouts.season_summary(season, games, coach_games, approx, names, extras)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--all', action='store_true', help='rebuild every season with play-by-play')
    ap.add_argument('--out', default=OUT_DIR)
    ap.add_argument('--cache-dir', default='data_cache')
    args = ap.parse_args(argv)
    wp = garbage_time.model_wp()   # raises before anything is written when the model is missing
    os.makedirs(args.out, exist_ok=True)
    names = coaches.coach_names(args.cache_dir)
    seasons = ALL_SEASONS if args.all else [CURRENT_SEASON]
    for season in seasons:
        payload = build_season(season, wp, args.cache_dir, names)
        if payload is None:
            print(f'{season}: no play-by-play, skipped')
            continue
        changed = write_if_changed(os.path.join(args.out, f'{season}.json'), payload)
        pts = sum(v[side][0] for v in payload['league'].values() for side in ('to', 'no'))
        print(f"{season}: {pts} decision points, {len(payload['rows'])} rows{'' if changed else ' [unchanged]'}")
    files = []
    for name in sorted(os.listdir(args.out)):
        if re.fullmatch(r'\d{4}\.json', name):
            with open(os.path.join(args.out, name), encoding='utf-8') as f:
                files.append(json.load(f))
    if not files:
        print('no season files', file=sys.stderr)
        return 1
    write_if_changed(os.path.join(args.out, 'index.json'), timeouts.index_payload(files))
    return 0


if __name__ == '__main__':
    sys.exit(main())
