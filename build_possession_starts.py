"""Build the data of How Possessions Start: what each kind of possession start is worth, for the league and each team.

Reads:  PBP via build_lineups.pbp_source(S), data_cache/player_games_{S}.csv, data_cache/team_totals_{S}.json,
        data/shot_data_{S}_{S}.csv, docs/data/shots/index.json (constants)
Writes: docs/data/possession_starts/{S}.json and docs/data/possession_starts/index.json

  python build_possession_starts.py        # current season + index; earlier season files are read from disk
  python build_possession_starts.py --all  # every season, and the numbers only every season gives

Numbers in possession_starts.py. Only --all computes the medians of all seasons, what repeats and the gap to the
estimated possessions, from finished seasons; the default run keeps them from the index on disk. Files are rewritten
only when their bytes change. Trouble with the current season keeps the old files (a message, exit 0); a completed season without data
stops --all (exit 1, nothing written).
"""
import argparse
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

import build_shot_quality
import clubs
import coach_pages
import garbage_time
import possession_starts
import team_totals
import timeouts
from build_lineups import pbp_source
from build_onoff import write_if_changed
from lineup_utils import _garbage_rows
from player_games import DTYPES
from season_config import ALL_SEASONS, CURRENT_SEASON

OUT_DIR = os.path.join('docs', 'data', 'possession_starts')
PBP_COLUMNS = ['Gamecode', 'NUMBEROFPLAY', 'CODETEAM', 'PLAYTYPE', 'MARKERTIME', 'POINTS_A', 'POINTS_B', 'PERIOD',
               'MINUTE', 'PLAYER_ID']


def load_box(season, cache_dir):
    """The season's player-games, None without the file or without rows."""
    path = os.path.join(cache_dir, f'player_games_{season}.csv')
    if not os.path.exists(path):
        return None
    pg = pd.read_csv(path, dtype=DTYPES, usecols=coach_pages.USECOLS)
    return None if pg.empty else pg


def shot_values(season, root, cache_dir, constants):
    """{gamecode: {(NUMBEROFPLAY, PLAYTYPE, player code): (xPTS, zone)}}, None without the shot file."""
    shots = build_shot_quality.load_season(season, root, cache_dir)
    if shots is None:
        return None
    pooled = pd.DataFrame(constants['pooled_rates'], columns=build_shot_quality.POOL_COLS)
    shots = build_shot_quality.season_xpts(shots, pooled, constants['k'])
    out = {}
    for gc, n, action, code, x, zone in zip(shots['Gamecode'], shots['NUM_ANOT'], shots['ID_ACTION'].str.strip(),
                                            shots['code'].str.strip(), shots['xpts'], shots['zone']):
        out.setdefault(int(gc), {})[(n, action, code)] = (float(x), zone)
    return out


def build_season(season, cache_dir, constants, root='.'):
    """{payload, numbers, notes} of one season; a string that says why when it has no usable game."""
    path = pbp_source(season)
    if not os.path.exists(path):
        return f'no play-by-play ({path})'
    pg = load_box(season, cache_dir)
    if pg is None:
        return 'no box scores'
    wp = garbage_time.model_wp()
    shots = None if constants is None else shot_values(season, root, cache_dir, constants)
    pbp = pd.read_csv(path, low_memory=False, usecols=lambda c: c in PBP_COLUMNS)
    lacking = [c for c in PBP_COLUMNS if c not in pbp]
    if lacking:
        return f'play-by-play lacks {", ".join(lacking)} ({path})'

    score = team_totals.scores(pg)
    totals = team_totals.load(season, cache_dir)
    tg = coach_pages.team_games(pg, team_totals.frame([season], cache_dir))
    estimated = dict(zip(tg['gamecode'], tg['pace'] * (40 + 5 * tg['ot']) / 40))
    dates = dict(zip(pg['gamecode'], pg['date']))

    games, notes = [], []
    for gc, g in pbp.groupby('Gamecode', sort=True):
        gc = int(gc)
        final = score.get(gc, {})
        if len(final) != 2 or None in final.values():
            notes.append(f'{season}: game {gc} has no final score in the box scores, left out')
            continue
        g = timeouts.prepare_game(g)
        formula = estimated[gc] if team_totals.matches(totals.get(gc), final) else None
        record = possession_starts.game(g, gc, final, _garbage_rows(g, wp), (shots or {}).get(gc), formula)
        if not possession_starts.adds_up(record):
            notes.append(f'{season}: game {gc} possessions do not add up to the final score, left out of the margin')
        games.append(record)
    if not games:
        return 'no usable game'
    games.sort(key=lambda r: (dates[r['gc']], r['gc']))
    if shots is None:
        notes.append(f'WARNING {season}: no shot file or shot constants, no shot values')
    finished = clubs.open_season(tg, CURRENT_SEASON) != season
    return {'payload': possession_starts.season_file(season, games, shots is not None),
            'numbers': possession_starts.season_numbers(season, games, finished), 'notes': notes}


def try_season(season, cache_dir, constants):
    """`build_season`, with unreadable input as the reason."""
    try:
        return build_season(season, cache_dir, constants)
    except ValueError as e:
        return f'{type(e).__name__}: {e}'


def is_open(season, cache_dir):
    """Is `season` still being played? A current season whose box scores cannot be read counts as open."""
    if season != CURRENT_SEASON:
        return False
    try:
        pg = load_box(season, cache_dir)
        return pg is None or clubs.open_season(coach_pages.team_games(pg), season) == season
    except ValueError:
        return True


def season_files(out_dir):
    """{season: payload} of the season files on disk."""
    out = {}
    for name in os.listdir(out_dir):
        if re.fullmatch(r'\d{4}\.json', name):
            with open(os.path.join(out_dir, name), encoding='utf-8') as f:
                out[int(name[:4])] = json.load(f)
    return out


def stored_numbers(out_dir):
    """The fixed numbers of the index on disk; all empty without a readable one."""
    try:
        with open(os.path.join(out_dir, 'index.json'), encoding='utf-8') as f:
            return possession_starts.fixed_from(json.load(f))
    except (OSError, ValueError, KeyError, TypeError):
        return possession_starts.fixed_numbers([])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--all', action='store_true', help='rebuild every season')
    ap.add_argument('--out', default=OUT_DIR)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--jobs', type=int, default=min(6, os.cpu_count() or 1), help='processes for --all')
    args = ap.parse_args(argv)
    garbage_time.model_wp()   # raises before anything is written when the model is missing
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
            print(f'build_possession_starts: {s}: {failed[s]}; nothing written', file=sys.stderr)
        return 1
    if CURRENT_SEASON in failed:
        print(f'{CURRENT_SEASON}: {failed[CURRENT_SEASON]}; old files kept')
    # Nothing built (also between the rollover and the first game): the index is still rewritten from the files on
    # disk, so that `open` follows the season.
    if not built and not (os.path.isdir(args.out) and season_files(args.out)):
        return 0

    os.makedirs(args.out, exist_ok=True)
    changed = 0
    for season, r in built.items():
        for note in r['notes']:
            print(note)
        changed += write_if_changed(os.path.join(args.out, f'{season}.json'), r['payload'])
    files = season_files(args.out)
    fixed = (possession_starts.fixed_numbers([r['numbers'] for r in built.values()]) if args.all
             else stored_numbers(args.out))
    index = possession_starts.index_file(files.values(), is_open(max(files), args.cache_dir), fixed)
    changed += write_if_changed(os.path.join(args.out, 'index.json'), index)
    print(f"{len(built)} season(s) built, {index['all']['games']} games in all; {changed} files changed")
    return 0


if __name__ == '__main__':
    sys.exit(main())
