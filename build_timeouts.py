"""Build the Timeouts page data: runs of 8+ points and what a timeout by the victim does.

Reads:  PBP via build_lineups.pbp_source(S), data_cache/coaches_{S}.json (optional)
Writes: docs/data/timeouts/{S}.json and docs/data/timeouts/index.json

  python build_timeouts.py                # seasons with coach names (2015-16 on) + index; earlier season
                                          # files are read from disk
  python build_timeouts.py --all          # every season with play-by-play
  python build_timeouts.py --coach-report # print the coach merges and identities to check, then exit

Files are rewritten only when their bytes change.
"""
import argparse
import glob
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
from season_config import ALL_SEASONS

OUT_DIR = os.path.join('docs', 'data', 'timeouts')
PBP_COLUMNS = ['Gamecode', 'NUMBEROFPLAY', 'CODETEAM', 'PLAYTYPE', 'MARKERTIME', 'POINTS_A', 'POINTS_B', 'PERIOD', 'PLAYER_ID']


def _game_coaches(entry, team_a, team_b):
    """A cached header entry re-keyed to the play-by-play team codes (A = home, as in the header)."""
    if not entry:
        return {'a': team_a, 'b': team_b, 'ca': None, 'cb': None}
    if entry.get('a') == team_b and entry.get('b') == team_a:
        return {'a': team_a, 'b': team_b, 'ca': entry.get('cb'), 'cb': entry.get('ca')}
    return {'a': team_a, 'b': team_b, 'ca': entry.get('ca'), 'cb': entry.get('cb')}


def coach_records(cache_dir='data_cache'):
    """(season, team, raw coach name) per team per game over every data_cache/coaches_*.json present."""
    recs = []
    for path in sorted(glob.glob(os.path.join(cache_dir, 'coaches_*.json'))):
        season = int(re.search(r'coaches_(\d+)\.json$', path).group(1))
        for entry in coaches.load_season(season, cache_dir).values():
            recs += [(season, entry.get('a'), entry.get('ca')), (season, entry.get('b'), entry.get('cb'))]
    return [r for r in recs if r[2] and r[2].strip()]


def all_coach_names(cache_dir='data_cache'):
    """(raw name -> key, key -> display name) over every season's cached names (coaches.resolve)."""
    keys, names, _ = coaches.resolve(coach_records(cache_dir))
    return keys, names


def build_season(season, wp, cache_dir='data_cache', keys=None, names=None):
    path = pbp_source(season)
    if not os.path.exists(path):
        return None
    pbp = pd.read_csv(path, low_memory=False, usecols=lambda c: c in PBP_COLUMNS)
    cached = coaches.load_season(season, cache_dir) if season >= coaches.COACH_FIRST_SEASON else {}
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
        coach_games[int(gc)] = _game_coaches(cached.get(int(gc)), *teams)
    return timeouts.season_summary(season, games, coach_games, approx, keys, names, extras)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--all', action='store_true', help='rebuild every season with play-by-play')
    ap.add_argument('--out', default=OUT_DIR)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--coach-report', action='store_true', help='print coach merges and keys to check, then exit')
    args = ap.parse_args(argv)
    if args.coach_report:
        print('\n'.join(coaches.coach_report(coach_records(args.cache_dir))))
        return 0
    wp = garbage_time.model_wp()   # raises before anything is written when the model is missing
    os.makedirs(args.out, exist_ok=True)
    keys, names = all_coach_names(args.cache_dir)
    # the default run rebuilds every season with coach names, so one key map holds across their files
    seasons = ALL_SEASONS if args.all else [s for s in ALL_SEASONS if s >= coaches.COACH_FIRST_SEASON]
    for season in seasons:
        payload = build_season(season, wp, args.cache_dir, keys, names)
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
