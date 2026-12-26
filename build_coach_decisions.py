"""Build the data of "Coaching decisions" (the Coaches page).

Reads:  data_cache/pbp_{S}.csv (the current season's: build_lineups.pbp_source), docs/data/rotations/{S}/,
        data_cache/coaches_{S}.json, data_cache/team_strength.json, data_cache/player_games_{S}.csv (is it over?)
Writes: data_cache/coach_decisions_{S}.json (a season's totals, committed) and docs/data/coach_decisions.json

  python build_coach_decisions.py          # the current season's totals; the others are read
  python build_coach_decisions.py --all    # every season since 2011-12

The totals hold no coach, so a corrected coach needs no rebuild; --all is needed after build_rotations.py of past
seasons or a change of the method. Numbers in coach_decisions.py. Files are rewritten only when their bytes change. A
completed season without totals or coaches (--all: without its play-by-play, or rotation files for under 80% of its
games) stops the run (exit 1, nothing written). Trouble with the current season keeps the old files (a message, exit 0).
Before its first game it is left out.

coach_decisions.json
  season, from, min
  early    {n, share taken off, one = the same after a first foul, games, rested and stayed: {n, out = share that fouled
           out}, diff = the team's margin to half-time, rested less stayed, pm}
  coaches  {code: {n, k taken off, lg = the league's share in the seasons of his cases, beyond (1 or -1, when marked)}}
  two      {n, early, per, quick, later, gain, pm}: see coach_decisions.two_for_one
  three    {foul: [n, won], none: [n, won], years: [[from, to, n, share fouled]]}
  check    the same over completed seasons only (from, to, early, two, three), plus listed, marked, more, fewer and
           repeat [r, coaches]; About quotes it
"""
import argparse
import json
import os
import sys
import traceback
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

import clubs
import coach_decisions
import coach_pages
import coaches
from build_lineups import pbp_source
from build_onoff import write_if_changed
from player_games import DTYPES
from season_config import ALL_SEASONS, CURRENT_SEASON
from wp_model_utils import game_edge

OUT_PATH = os.path.join('docs', 'data', 'coach_decisions.json')
ROTATIONS = os.path.join('docs', 'data', 'rotations')
PBP_COLUMNS = ['Gamecode', 'NUMBEROFPLAY', 'CODETEAM', 'PLAYTYPE', 'PLAYER_ID', 'PLAYINFO', 'PERIOD', 'MINUTE',
               'MARKERTIME', 'POINTS_A', 'POINTS_B']
NEEDED = 0.8        # of a season's games: with a rotation file


def totals_path(season, cache_dir):
    return os.path.join(cache_dir, f'coach_decisions_{season}.json')


def load_totals(seasons, cache_dir):
    """{season: totals} of the stored totals that can be read."""
    out = {}
    for season in seasons:
        try:
            with open(totals_path(season, cache_dir), encoding='utf-8') as f:
                out[season] = json.load(f)
            out[season]['early'], out[season]['three']       # a file of another shape counts as none
        except (OSError, ValueError, KeyError, TypeError):
            out.pop(season, None)
    return out


def pbp_path(season, cache_dir):
    """The season's play-by-play: for the current season in the usual folder, the fresher of the two copies (CI)."""
    if season == CURRENT_SEASON and cache_dir == 'data_cache':
        return pbp_source(season)
    return os.path.join(cache_dir, f'pbp_{season}.csv')


def _rotation(folder, season, gamecode):
    path = os.path.join(folder, str(season), f'{gamecode}.json')
    if not os.path.exists(path):
        return None
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def build_season(season, cache_dir, rotations):
    """The season's totals; a string that says why when a source is missing."""
    path = pbp_path(season, cache_dir)
    if not os.path.exists(path):
        return f'no play-by-play ({path})'
    pbp = pd.read_csv(path, low_memory=False, usecols=lambda c: c in PBP_COLUMNS)
    games = [(int(gc), g) for gc, g in pbp.groupby('Gamecode', sort=True)]
    if not games:
        return f'no games in the play-by-play ({path})'
    found = {gc: _rotation(rotations, season, gc) for gc, _ in games}
    have = sum(r is not None for r in found.values())
    if have < NEEDED * len(games):
        return f'rotation files for only {have} of {len(games)} games'
    return coach_decisions.season_totals(season, ((gc, g, found[gc]) for gc, g in games))


def try_season(*args):
    """`build_season`, with any error as the reason."""
    try:
        return build_season(*args)
    except Exception as e:
        traceback.print_exc()
        return f'{type(e).__name__}: {e}'


def _box(cache_dir):
    path = os.path.join(cache_dir, f'player_games_{CURRENT_SEASON}.csv')
    if not os.path.exists(path):
        return None
    box = pd.read_csv(path, dtype=DTYPES, usecols=coach_pages.USECOLS)
    return None if box.empty else box


def open_season(cache_dir):
    """The current season while it has no champion (also without box scores that say)."""
    box = _box(cache_dir)
    return CURRENT_SEASON if box is None else clubs.open_season(coach_pages.team_games(box), CURRENT_SEASON)


def not_started(cache_dir):
    """The current season without a game: no play-by-play, box scores or totals yet."""
    try:
        return (_box(cache_dir) is None and not os.path.exists(pbp_path(CURRENT_SEASON, cache_dir))
                and not os.path.exists(totals_path(CURRENT_SEASON, cache_dir)))
    except Exception:
        return False


def coach_lookup(seasons, cache_dir):
    """coach_of(season, gamecode, home) over the cached games (`coaches.game_codes`)."""
    codes = {s: {gc: coaches.game_codes(e) for gc, e in coaches.load_season(s, cache_dir).items()} for s in seasons}
    return lambda season, gc, home: codes[season].get(gc, (None, None))[0 if home else 1]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--all', action='store_true', help='make the totals of every season again')
    ap.add_argument('--out', default=OUT_PATH)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--rotations', default=ROTATIONS)
    ap.add_argument('--jobs', type=int, default=min(8, os.cpu_count() or 1), help='processes for --all')
    args = ap.parse_args(argv)
    seasons = [s for s in ALL_SEASONS if s >= coach_decisions.FIRST]
    if not_started(args.cache_dir):
        seasons = [s for s in seasons if s != CURRENT_SEASON]

    build = seasons if args.all else [s for s in seasons if s == CURRENT_SEASON]
    rest = ([v] * len(build) for v in (args.cache_dir, args.rotations))
    jobs = min(args.jobs, len(build))
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            results = dict(zip(build, pool.map(try_season, build, *rest)))
    else:
        results = dict(zip(build, map(try_season, build, *rest)))

    built = {s: r for s, r in results.items() if not isinstance(r, str)}
    failed = {s: r for s, r in results.items() if isinstance(r, str)}
    stored = load_totals([s for s in seasons if s not in results], args.cache_dir)
    failed.update({s: f'no totals ({totals_path(s, args.cache_dir)})'
                   for s in seasons if s not in results and s not in stored})
    for s in seasons:
        if s not in failed and not os.path.exists(os.path.join(args.cache_dir, f'coaches_{s}.json')):
            failed[s] = 'no coach cache'
    broken = sorted(s for s in failed if s != CURRENT_SEASON)
    if broken:
        for s in broken:
            print(f'build_coach_decisions: {s}: {failed[s]}; nothing written', file=sys.stderr)
        return 1
    if failed:
        print(f'{CURRENT_SEASON}: {failed[CURRENT_SEASON]}; old files kept')
        return 0
    try:
        totals = {**stored, **built}
        opened = open_season(args.cache_dir) if CURRENT_SEASON in totals else None
        payload = coach_decisions.payload(totals, coach_lookup(seasons, args.cache_dir), game_edge, opened)
    except Exception as e:
        if CURRENT_SEASON not in seasons:
            raise
        traceback.print_exc()
        print(f'{CURRENT_SEASON}: {type(e).__name__}: {e}; old files kept')
        return 0
    written = 0
    for season, t in sorted(built.items()):
        written += write_if_changed(totals_path(season, args.cache_dir), t)
    os.makedirs(os.path.dirname(args.out) or '.', exist_ok=True)
    written += write_if_changed(args.out, payload)
    early, two, three = payload['early'], payload['two'], payload['three']
    print(f"{early['n']} early second fouls, {len(payload['coaches'])} coaches, {two['n']} two-for-one chances, "
          f"{three['foul'][0] + three['none'][0]} up-three possessions; {written} file(s) changed")
    return 0


if __name__ == '__main__':
    sys.exit(main())
