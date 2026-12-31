"""Build the data of Fouls Drawn: who is fouled most, how that compares with the role, and what the fouls lead to.

Reads:  data_cache/player_games_{S}.csv (from 2000-01), PBP via build_lineups.pbp_source(S) (seasons with play-by-play)
Writes: docs/data/fouls_drawn/{S}.json, career.json and index.json

  python build_fouls_drawn.py        # current season, careers and index; earlier season files are read from disk
  python build_fouls_drawn.py --all  # every season, the fit on the role and the fixed figures of the finished seasons

Rules in fouls_drawn.py. Only --all fits the role and computes the fixed figures (from finished seasons alone); the
default run keeps them from the index on disk, and leaves an index it cannot use as it is, for --all to repair. Files
are rewritten only when their bytes change. Trouble with the current season keeps the old files (a message, exit 0); a
finished season without data stops --all, and so does one whose box scores and play-by-play differ by more than 1% in
fouls drawn, or with more offensive fouls drawn than offensive fouls (exit 1, nothing written). A season file is not
replaced by one with fewer games. A game without play-by-play keeps the totals and blanks its players' kinds; in a
season still open, more than max(2, 1% of its games) of them is trouble. With an index that cannot be used the default
run writes nothing at all.
"""
import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

import build_possession_starts as bps
import build_team_fouls as btf
import clubs
import coach_pages
import fouls_drawn
from build_lineups import pbp_source
from build_onoff import write_if_changed
from pbp_order import in_play_order
from player_games import DTYPES, fix_codes
from season_config import BOX_SEASONS, CURRENT_SEASON, FIRST_SEASON

OUT_DIR = os.path.join('docs', 'data', 'fouls_drawn')
BOX_COLUMNS = sorted({*coach_pages.USECOLS, 'player_id', 'player_name', 'fd', 'pts', 'fg3m', *fouls_drawn.ROLE})
PBP_COLUMNS = ['Gamecode', 'CODETEAM', 'PLAYER_ID', 'PLAYER', 'PLAYTYPE', 'PERIOD', 'MINUTE', 'MARKERTIME',
               'POINTS_A']
FIXED_KEYS = ('fit', 'span', 'kinds', 'repeat', 'top')
MAX_APART = 0.01    # how far the fouls drawn of box scores and play-by-play may be apart in a finished season
# games without play-by-play a season still open may have: this many, or this share of its games if that is more
MAX_MISSING_GAMES, MAX_MISSING_SHARE = 2, 0.01


def box_games(pg):
    """The games of the box scores, those with minutes."""
    return set(pg.loc[pg['minutes'] > 0, 'gamecode'])


def play_by_play(season, pg):
    """({gamecode: game_kinds}, fouls drawn, offensive drawn, offensive fouls) over the games of the box scores; a
    string that says why when there is no usable play-by-play."""
    path = pbp_source(season)
    if not os.path.exists(path):
        return f'no play-by-play ({path})'
    pbp = pd.read_csv(path, low_memory=False, usecols=lambda c: c in PBP_COLUMNS)
    lacking = [c for c in PBP_COLUMNS if c not in pbp]
    if lacking:
        return f'play-by-play lacks {", ".join(lacking)} ({path})'
    pbp = pbp[pbp['Gamecode'].isin(box_games(pg))]
    if pbp.empty:
        return 'no usable game'
    pbp = in_play_order(fix_codes(pbp, season, 'PLAYER_ID'), by_game=True)
    kinds = {int(gc): fouls_drawn.game_kinds(g) for gc, g in pbp.groupby('Gamecode', sort=False)}
    counts = [c for game in kinds.values() for c in game.values()]
    return (kinds, sum(c[0] for c in counts), sum(c[2] for c in counts),
            int((pbp['PLAYTYPE'].astype(str).str.strip() == 'OF').sum()))


def build_season(season, cache_dir):
    """{payload, finished} of one season, the payload without `exp`; a string that says why when it cannot be built."""
    path = os.path.join(cache_dir, f'player_games_{season}.csv')
    if not os.path.exists(path):
        return 'no box scores'
    pg = pd.read_csv(path, dtype=DTYPES, usecols=lambda c: c in BOX_COLUMNS)
    lacking = [c for c in BOX_COLUMNS if c not in pg]
    if lacking:
        return f'box scores lack {", ".join(lacking)} ({path})'
    if pg.empty:
        return 'no box scores'
    finished = season != CURRENT_SEASON or clubs.open_season(coach_pages.team_games(pg), season) != season

    kinds = None
    if season >= FIRST_SEASON:
        found = play_by_play(season, pg)
        if isinstance(found, str):
            return found
        kinds, drawn, offensive, offensive_fouls = found
        games = len(box_games(pg))
        missing = games - len(kinds)
        if missing:
            print(f'{season}: games of the box scores without play-by-play: {missing}')
        # a finished season is held to the fouls themselves, below
        if not finished and missing > max(MAX_MISSING_GAMES, MAX_MISSING_SHARE * games):
            return f'{missing} of {games} games of the box scores have no play-by-play'
        box = int(pg.loc[pg['minutes'] > 0, 'fd'].sum())
        if finished and abs(box - drawn) > MAX_APART * box:
            return f'{box} fouls drawn in the box scores, {drawn} in the play-by-play'
        if offensive > offensive_fouls:
            return f'{offensive} offensive fouls drawn, only {offensive_fouls} offensive fouls'

    payload = fouls_drawn.season_rows(pg, kinds)
    if not payload['games']:
        return 'no usable game'
    return {'payload': payload, 'finished': finished}


def try_season(season, cache_dir):
    """`build_season`, with unreadable input as the reason."""
    try:
        return build_season(season, cache_dir)
    except ValueError as e:
        return f'{type(e).__name__}: {e}'


def stored_fixed(out_dir):
    """The fit and the fixed figures of the index on disk; None without a readable index that has them all."""
    try:
        index = btf.read_json(out_dir, 'index.json')
        return {k: index[k] for k in FIXED_KEYS}
    except (KeyError, TypeError):
        return None


def write_careers_and_index(out_dir, cache_dir, fixed):
    """career.json and index.json from the season files on disk; the number of files changed. With a season file that
    cannot be read both are left as they are."""
    seasons = {s: btf.read_json(out_dir, f'{s}.json') for s in btf.season_numbers(out_dir)}
    damaged = [s for s, payload in seasons.items() if payload is None]
    if damaged:
        print(f'build_fouls_drawn: cannot read the season file of {damaged}; careers and index are left as they are; '
              'repair it with `build_fouls_drawn.py --all`')
        return 0
    changed = write_if_changed(os.path.join(out_dir, 'career.json'), fouls_drawn.careers(seasons.values()))
    span = fixed.get('span')        # the finished seasons; `most` is of these alone
    most = span and fouls_drawn.most([p for s, p in seasons.items() if s <= span['to']])
    index = {'seasons': [s for s, p in seasons.items() if any(x['l'] for x in p['players'])],
             'all': list(seasons), 'open': bps.is_open(max(seasons), cache_dir), **fixed,
             'most': most, 'findings': fouls_drawn.findings(fixed)}
    return changed + write_if_changed(os.path.join(out_dir, 'index.json'), index)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--all', action='store_true', help='rebuild every season')
    ap.add_argument('--out', default=OUT_DIR)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--jobs', type=int, default=min(6, os.cpu_count() or 1), help='processes for --all')
    args = ap.parse_args(argv)
    seasons = BOX_SEASONS if args.all else [CURRENT_SEASON]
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
        new, old = r['payload']['games'], btf.games_on_disk(args.out, s)
        if new < old:
            failed[s] = f'{new} games, the file on disk has {old}'
            del built[s]
    broken = {s: r for s, r in failed.items()
              if s != CURRENT_SEASON or args.all and btf.current_finished(args.cache_dir, args.out)}
    if broken:
        for s, why in sorted(broken.items()):
            print(f'build_fouls_drawn: {s}: {why}; nothing written', file=sys.stderr)
        return 1
    if CURRENT_SEASON in failed:
        print(f'{CURRENT_SEASON}: {failed[CURRENT_SEASON]}; old files kept')
    had_files = bool(btf.season_numbers(args.out))
    # Nothing built (also between the rollover and the first game): careers and index are still rewritten from the
    # files on disk, so that `open` follows the season.
    if not built and not had_files:
        return 0

    if args.all:
        finished = [r['payload'] for r in built.values() if r['finished']]
        fit = fouls_drawn.fit_role(finished)
        fixed = {**dict.fromkeys(FIXED_KEYS), **fouls_drawn.fixed(finished, fit)}
    else:
        fixed = stored_fixed(args.out)
        if fixed is None and os.path.exists(os.path.join(args.out, 'index.json')):
            # without its fit, the expected figures of the good files would be blanked
            print('build_fouls_drawn: the index cannot be used, nothing written; repair it with '
                  '`build_fouls_drawn.py --all`')
            return 0
        fit = fixed and fixed['fit']
        if fixed is None:
            print('build_fouls_drawn: no index yet, its figures of the finished seasons stay empty until '
                  '`build_fouls_drawn.py --all`')
            fixed = dict.fromkeys(FIXED_KEYS)

    os.makedirs(args.out, exist_ok=True)
    changed = 0
    for season, r in built.items():
        changed += write_if_changed(os.path.join(args.out, f'{season}.json'),
                                    fouls_drawn.add_expected(r['payload'], fit))
    changed += write_careers_and_index(args.out, args.cache_dir, fixed)
    print(f'{len(built)} season(s) built; {changed} files changed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
