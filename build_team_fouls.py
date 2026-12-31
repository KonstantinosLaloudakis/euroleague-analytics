"""Build the data of The Bonus: what a team's fifth foul of a quarter changes, by team and coach.

Reads:  PBP via build_lineups.pbp_source(S), data_cache/player_games_{S}.csv, data_cache/coaches_{S}.json (finished
        seasons), data_cache/coach_people.json
Writes: docs/data/team_fouls/{S}.json and docs/data/team_fouls/index.json

  python build_team_fouls.py        # current season + index; earlier season files are read from disk
  python build_team_fouls.py --all  # every season, and the fixed figures of the finished ones

Rules in team_fouls.py. Only --all computes the fixed figures (from finished seasons alone); the default run keeps them
from the index on disk, and leaves an index it cannot use as it is, for --all to repair. Files are rewritten only when their bytes change. Trouble with the current season keeps the old
files (a message, exit 0); a finished season without data stops --all, and so does one whose fifth foul does not bring
two free throws far more often than the fourth (exit 1, nothing written). A season file is not replaced by one with
fewer games (a partial play-by-play): that is trouble like the above.
"""
import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

import build_possession_starts as bps
import clubs
import coach_pages
import coaches
import garbage_time
import team_fouls
import team_totals
import timeouts
from build_lineups import pbp_source
from build_onoff import write_if_changed
from lineup_utils import _garbage_rows
from season_config import ALL_SEASONS, CURRENT_SEASON

OUT_DIR = os.path.join('docs', 'data', 'team_fouls')
PBP_COLUMNS = bps.PBP_COLUMNS
MIN_JUMP = 30       # points of share between the fourth and the fifth foul, or the fouls are miscounted


def build_season(season, cache_dir):
    """{payload, record, finished, notes} of one season; a string that says why when it has no usable game."""
    path = pbp_source(season)
    if not os.path.exists(path):
        return f'no play-by-play ({path})'
    pg = bps.load_box(season, cache_dir)
    if pg is None:
        return 'no box scores'
    pbp = pd.read_csv(path, low_memory=False, usecols=lambda c: c in PBP_COLUMNS)
    lacking = [c for c in PBP_COLUMNS if c not in pbp]
    if lacking:
        return f'play-by-play lacks {", ".join(lacking)} ({path})'

    finished = clubs.open_season(coach_pages.team_games(pg), CURRENT_SEASON) != season
    entries = coaches.load_season(season, cache_dir) if finished else {}
    if finished and not entries:
        return 'no coaches'
    wp = garbage_time.model_wp()
    score = team_totals.scores(pg)
    home = dict(pg.loc[pg['home'].astype(bool), ['gamecode', 'team']].drop_duplicates('gamecode').itertuples(
        index=False))

    games, notes = [], []
    gone = set(score) - set(pbp['Gamecode'].dropna().astype(int))
    gone = sum(len(score[gc]) == 2 and not clubs.is_void(season, *score[gc]) for gc in gone)
    if gone:
        notes.append(f'{season}: games of the box scores without play-by-play: {gone}')
    for gc, g in pbp.groupby('Gamecode', sort=True):
        gc = int(gc)
        final = score.get(gc, {})
        if len(final) != 2 or None in final.values():
            notes.append(f'{season}: game {gc} has no final score in the box scores, left out')
            continue
        if clubs.is_void(season, *final):
            continue
        g = timeouts.prepare_game(g)
        host = home.get(gc)
        if host in final:
            teams = (host, next(t for t in final if t != host))
            by_team = dict(zip(teams, coaches.game_codes(entries.get(gc))))
        else:
            notes.append(f'{season}: game {gc} has no home team in the box scores, left without coaches')
            teams, by_team = tuple(final), {}
        games.append({'gc': gc, 'teams': teams, 'coaches': by_team,
                      **team_fouls.count_game(g, final, _garbage_rows(g, wp))})
    if not games:
        return 'no usable game'
    return {'payload': team_fouls.season_file(season, games), 'record': team_fouls.season_record(season, games),
            'finished': finished, 'notes': notes}


def try_season(season, cache_dir):
    """`build_season`, with unreadable input as the reason."""
    try:
        return build_season(season, cache_dir)
    except ValueError as e:
        return f'{type(e).__name__}: {e}'


def miscounted(record):
    """Why the fouls of a finished season cannot be right, or None."""
    share = [s['share'] for s in team_fouls.shares(record['fouls'])]
    fourth, fifth = share[team_fouls.LIMIT - 1], share[team_fouls.LIMIT]
    if fourth is None or fifth is None or fifth - fourth < MIN_JUMP:
        return f'two free throws after {fourth}% of fourth and {fifth}% of fifth fouls'
    return None


def read_json(out_dir, name):
    """The file of the output folder, None without a readable one."""
    try:
        with open(os.path.join(out_dir, name), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def games_on_disk(out_dir, season):
    try:
        return int(read_json(out_dir, f'{season}.json')['games'])
    except (KeyError, TypeError, ValueError):
        return 0


def current_finished(cache_dir, out_dir):
    """Is the current season over? When its box scores cannot tell: does the index on disk count it as finished?"""
    try:
        pg = bps.load_box(CURRENT_SEASON, cache_dir)
        if pg is not None:
            return clubs.open_season(coach_pages.team_games(pg), CURRENT_SEASON) != CURRENT_SEASON
    except ValueError:
        pass
    try:
        span = read_json(out_dir, 'index.json')['span']
        return span['from'] <= CURRENT_SEASON <= span['to']
    except (KeyError, TypeError):
        return False


def stored_fixed(out_dir):
    """The fixed figures of the index on disk; None without a readable one that has them all."""
    try:
        index = read_json(out_dir, 'index.json')
        return {k: index[k] for k in team_fouls.FIXED_KEYS}
    except (KeyError, TypeError):
        return None


def season_numbers(out_dir):
    """The seasons with a file, newest first."""
    if not os.path.isdir(out_dir):
        return []
    return sorted((int(n[:4]) for n in os.listdir(out_dir) if n[:4].isdigit() and n[4:] == '.json'), reverse=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--all', action='store_true', help='rebuild every season')
    ap.add_argument('--out', default=OUT_DIR)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--jobs', type=int, default=min(6, os.cpu_count() or 1), help='processes for --all')
    args = ap.parse_args(argv)
    garbage_time.model_wp()   # raises before anything is written when the model is missing
    seasons = ALL_SEASONS if args.all else [CURRENT_SEASON]
    jobs = min(args.jobs, len(seasons))
    dirs = [args.cache_dir] * len(seasons)
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            results = dict(zip(seasons, pool.map(try_season, seasons, dirs)))
    else:
        results = dict(zip(seasons, map(try_season, seasons, dirs)))

    built = {s: r for s, r in results.items() if not isinstance(r, str)}
    failed = {s: r for s, r in results.items() if isinstance(r, str)}
    for s, r in list(built.items()):
        for note in r['notes']:
            print(note)
        new, old = r['payload']['games'], games_on_disk(args.out, s)
        if new < old:
            failed[s] = f'{new} games, the file on disk has {old}'
            del built[s]
    broken = {s: r for s, r in failed.items()
              if s != CURRENT_SEASON or args.all and current_finished(args.cache_dir, args.out)}
    broken.update({s: miscounted(r['record']) for s, r in built.items() if r['finished'] and miscounted(r['record'])})
    if broken:
        for s, why in sorted(broken.items()):
            print(f'build_team_fouls: {s}: {why}; nothing written', file=sys.stderr)
        return 1
    if CURRENT_SEASON in failed:
        print(f'{CURRENT_SEASON}: {failed[CURRENT_SEASON]}; old files kept')
    # Nothing built (also between the rollover and the first game): the index is still rewritten, so that `open`
    # follows the season.
    if not built and not season_numbers(args.out):
        return 0

    had_files = bool(season_numbers(args.out))
    os.makedirs(args.out, exist_ok=True)
    changed = 0
    for season, r in built.items():
        changed += write_if_changed(os.path.join(args.out, f'{season}.json'), r['payload'])
    if args.all:
        fixed = team_fouls.fixed([r['record'] for r in built.values() if r['finished']],
                                 coaches.coach_names(args.cache_dir))
    else:
        fixed = stored_fixed(args.out)
        if fixed is None and had_files:
            print('build_team_fouls: the index cannot be used and is left as it is; repair it with '
                  '`build_team_fouls.py --all`')
        elif fixed is None:
            print('build_team_fouls: no index yet, its figures of the finished seasons stay empty until --all')
            fixed = team_fouls.fixed([])
    if fixed is not None:
        on_disk = season_numbers(args.out)
        index = {'seasons': on_disk, 'open': bps.is_open(on_disk[0], args.cache_dir), **fixed,
                 **team_fouls.findings(fixed)}
        changed += write_if_changed(os.path.join(args.out, 'index.json'), index)
    print(f'{len(built)} season(s) built; {changed} files changed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
