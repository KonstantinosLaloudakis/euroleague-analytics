"""Build the data of Where assists land (Playmaking page): the spot of every assisted basket and what it is worth.

Reads:  PBP via build_lineups.pbp_source(S), data/shot_data_{S}_{S}.csv, data_cache/player_games_{S}.csv,
        docs/data/shots/index.json (constants)
Writes: docs/data/assists/{S}.json and docs/data/assists/index.json

  python build_assists.py        # current season + index; earlier season files are read from disk
  python build_assists.py --all  # every season

Numbers in assists.py. Files are rewritten only when their bytes change. Trouble with the current season keeps the old
files (a message, exit 0); a completed season without play-by-play, shots or box scores stops --all (exit 1, nothing
written).

Player codes are without the leading P. A zone list is [rim, corner 3, three above the break, mid-range, no shot row];
the shares of a page come from the first four, the counts from all five. `exp` = expected points per assisted basket
with a zone, null without one.

{S}.json
  season  starting year
  min     matched assists needed to be listed in `players`
  league  assisted: zone list of the assisted baskets
          baskets: zone list of all baskets
          worth: [rim, corner, above, mid] expected points of an assisted basket of that zone, null without one
          exp: expected points per assisted basket
          unassisted: the same of a basket without an assist
  names   {code: "SURNAME, FIRST" as in the play-by-play of the latest game by game code}, everyone in a pair
  teams   {CODE: players: {code: games he appears in for this club}, everyone in a pair of the club
                 pairs: [[passer, scorer, rim, corner, above, mid, no shot row, threes]], most assists first, then by codes;
                        assists = the sum of the five, threes = how many of them were three-pointers
                 zones, exp: the club's line, all its pairs}
  players {code: t: his clubs in game code order, zones, exp}: passers with `min` assists, all clubs together

A pair whose passer is the scorer or has no code has no known passer: it is in `baskets` but not in `assisted`,
`unassisted` or any pair.

index.json
  season   the latest season with a file
  open     it is still being played
  seasons  the seasons with a file
  lasting  {same: [r, n], moved: [r, n]} between consecutive finished seasons (assists.lasting)
"""
import argparse
import json
import os
import re
import sys
import traceback
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

import assists
import build_shot_quality
import clubs
import coach_pages
from build_lineups import pbp_source
from build_onoff import write_if_changed
from player_games import DTYPES
from season_config import ALL_SEASONS, CURRENT_SEASON

OUT_DIR = os.path.join('docs', 'data', 'assists')
PBP_COLUMNS = ['Gamecode', 'NUMBEROFPLAY', 'CODETEAM', 'PLAYER_ID', 'PLAYER', 'PLAYTYPE']


def load_box(season, cache_dir):
    """The season's player-games, None without the file or without rows."""
    path = os.path.join(cache_dir, f'player_games_{season}.csv')
    if not os.path.exists(path):
        return None
    pg = pd.read_csv(path, dtype=DTYPES, usecols=coach_pages.USECOLS)
    return None if pg.empty else pg


def shot_spots(season, root, cache_dir, constants):
    """{(gamecode, NUMBEROFPLAY, player code): (zone, xPTS)} of the made shots, None without the shot file."""
    shots = build_shot_quality.load_season(season, root, cache_dir)
    if shots is None:
        return None
    pooled = pd.DataFrame(constants['pooled_rates'], columns=build_shot_quality.POOL_COLS)
    shots = build_shot_quality.season_xpts(shots, pooled, constants['k'])
    made = shots[shots['made']]
    return {(int(gc), int(n), code): (assists.zone_of(zone, sector), float(x))
            for gc, n, code, zone, sector, x in zip(made['Gamecode'], made['NUM_ANOT'], made['code'].str.strip(),
                                                    made['zone'], made['sector'], made['xpts'])}


def is_open(season, cache_dir):
    """Is `season` still being played? A current season whose box scores cannot be read counts as open."""
    if season != CURRENT_SEASON:
        return False
    try:
        pg = load_box(season, cache_dir)
        return pg is None or clubs.open_season(coach_pages.team_games(pg), season) == season
    except Exception:
        return True


def build_season(season, cache_dir, constants, root='.'):
    """The payload of one season's file; a string that says why when it cannot be made."""
    path = pbp_source(season)
    if not os.path.exists(path):
        return f'no play-by-play ({path})'
    if load_box(season, cache_dir) is None:
        return 'no box scores'
    if constants is None:
        return 'no shot constants (docs/data/shots/index.json)'
    spots = shot_spots(season, root, cache_dir, constants)
    if spots is None:
        return 'no shot file'
    pbp = pd.read_csv(path, low_memory=False, usecols=lambda c: c in PBP_COLUMNS)
    lacking = [c for c in PBP_COLUMNS if c not in pbp]
    if lacking:
        return f'play-by-play lacks {", ".join(lacking)} ({path})'
    payload = assists.season_file(season, pbp, spots, is_open(season, cache_dir))
    if not sum(payload['league']['baskets']):
        return f'no basket in {path}'
    return payload


def try_season(season, cache_dir, constants):
    """`build_season`, with any error as the reason."""
    try:
        return build_season(season, cache_dir, constants)
    except Exception as e:
        traceback.print_exc()
        return f'{type(e).__name__}: {e}'


def season_files(out_dir):
    """{season: payload} of the season files on disk."""
    out = {}
    if os.path.isdir(out_dir):
        for name in os.listdir(out_dir):
            if re.fullmatch(r'\d{4}\.json', name):
                with open(os.path.join(out_dir, name), encoding='utf-8') as f:
                    out[int(name[:4])] = json.load(f)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--all', action='store_true', help='rebuild every season')
    ap.add_argument('--out', default=OUT_DIR)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--jobs', type=int, default=min(6, os.cpu_count() or 1), help='processes for --all')
    args = ap.parse_args(argv)
    constants = build_shot_quality.stored_constants(os.path.join('docs', 'data', 'shots'))
    seasons = ALL_SEASONS if args.all else [CURRENT_SEASON]
    jobs = min(args.jobs, len(seasons))
    rest = ([args.cache_dir] * len(seasons), [constants] * len(seasons))
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            results = dict(zip(seasons, pool.map(try_season, seasons, *rest)))
    else:
        results = dict(zip(seasons, map(try_season, seasons, *rest)))

    built = {s: r for s, r in results.items() if not isinstance(r, str)}
    failed = {s: r for s, r in results.items() if isinstance(r, str)}
    broken = [s for s in failed if s != CURRENT_SEASON]
    if broken:
        for s in broken:
            print(f'build_assists: {s}: {failed[s]}; nothing written', file=sys.stderr)
        return 1
    if CURRENT_SEASON in failed:
        print(f'{CURRENT_SEASON}: {failed[CURRENT_SEASON]}; old files kept')
    # Nothing built (also between the rollover and the first game): the index is still rewritten from the files on
    # disk, so that `open` follows the season.
    if not built and not season_files(args.out):
        return 0

    os.makedirs(args.out, exist_ok=True)
    changed = sum(write_if_changed(os.path.join(args.out, f'{s}.json'), payload) for s, payload in built.items())
    files = season_files(args.out)
    index = assists.index_file(files.values(), is_open(max(files), args.cache_dir))
    changed += write_if_changed(os.path.join(args.out, 'index.json'), index)
    print(f"{len(built)} season(s) built; {changed} files changed")
    return 0


if __name__ == '__main__':
    sys.exit(main())
