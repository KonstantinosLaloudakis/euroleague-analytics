"""Build the coach pages: one file per head coach since the first season, plus the index.

Reads:  data_cache/player_games_{S}.csv, data_cache/coaches_{S}.json, data_cache/coach_people.json,
        schedule_{S}.json (optional: which teams still have games left)
Writes: docs/data/coaches/{code}.json and docs/data/coaches/index.json

  python build_coaches.py [--cache-dir D] [--out D]

Every season is read on each run (a few seconds). Files are rewritten only when their bytes change, and files of
codes that no longer exist are removed. A completed season without box scores or coach codes is an error (exit 1,
nothing written). The current season never stops the nightly refresh: without coach codes its games have unknown
coaches, and with an unknown game phase or an unreadable file the old files stay (a message, exit 0).
"""
import argparse
import json
import os
import re
import sys

import pandas as pd

import coach_pages
import coaches
import player_games
import team_totals
from build_onoff import write_if_changed
from season_config import ALL_SEASONS, CURRENT_SEASON

OUT_DIR = os.path.join('docs', 'data', 'coaches')


def load_season(s, cache_dir, current, usecols):
    """(player-games of season `s`, {(season, gamecode): (home coach, away coach)}); (None, {}) before the current
    season's first game. Raises ValueError when a completed season has no box scores or no coach codes."""
    path = os.path.join(cache_dir, f'player_games_{s}.csv')
    if not os.path.exists(path):
        if s == current:
            print(f'{s}: no games yet')
            return None, {}
        raise ValueError(f'{path} is missing')
    try:
        pg = pd.read_csv(path, dtype=player_games.DTYPES, usecols=usecols)
    except ValueError as e:
        raise ValueError(f'{path} is not readable ({e})') from e
    if pg.empty:
        if s == current:
            print(f'{s}: no games yet')
            return None, {}
        raise ValueError(f'{path} has no games')
    entries = coaches.load_season(s, cache_dir)
    for gc, e in entries.items():
        if e.get('ka') and coaches.canonical(e['ka']) == coaches.canonical(e.get('kb')):
            print(f"  {s} game {gc}: {e['ca']} is listed for both teams, counted as unknown (coaches.CORRECTIONS)")
    codes = {(s, gc): coaches.game_codes(e) for gc, e in entries.items()}
    if not any(a or b for a, b in codes.values()):
        problem = f'{s}: no coach codes in {cache_dir}/coaches_{s}.json; run fetch_coaches.py --season {s}'
        if s != current:
            raise ValueError(problem)
        print(f'WARNING {problem}. Its games count for no coach until then')
    return pg, codes


def load(cache_dir, seasons, current, usecols=coach_pages.USECOLS):
    """`load_season` of all `seasons` together. A ValueError about one season has it in `seasons`."""
    frames, codes = [], {}
    for s in seasons:
        try:
            pg, season = load_season(s, cache_dir, current, usecols)
        except ValueError as e:
            e.seasons = [s]
            raise
        if pg is not None:
            frames.append(pg)
            codes.update(season)
    if not frames:
        raise ValueError(f'no player_games files in {cache_dir}')
    return pd.concat(frames, ignore_index=True), codes


def load_schedule(season, cache_dir):
    """Rows of the season's schedule, None when there is no readable file."""
    for path in (f'schedule_{season}.json', os.path.join(cache_dir, f'schedule_{season}.json')):
        try:
            with open(path, encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            continue
    return None


def report(tg, pages, people):
    """Print what a person should look at: unknown coaches, coaches on the wrong side, shared names."""
    blank = tg[tg['coach'].isna()]
    print(f"{len(pages)} coaches, {len(tg) // 2} games; {blank[['season', 'gamecode']].drop_duplicates().shape[0]} "
          f'game(s) with an unknown coach')
    for s, g in blank.groupby('season'):
        shown = [f'{t} game {gc}' for t, gc in zip(g['team'], g['gamecode'])]
        print(f"  {s}: {', '.join(shown[:12])}" + (f' and {len(shown) - 12} more' if len(shown) > 12 else ''))
    for s, gc, team, c in coach_pages.misplaced(tg):
        print(f"  {s} game {gc}: {pages[c]['name']} with {team} for one game between games with another team")
    for group in coaches.duplicate_names({c: p['name'] for c, p in pages.items()}):
        print('  same name: ' + '; '.join(
            f"{c} {pages[c]['name']} (born {pages[c]['born'] or '?'}, {pages[c]['first']}-{pages[c]['last']}, "
            f"{'/'.join(pages[c]['teams'])})" for c in group))
    missing = sorted(set(pages) - set(people))
    if missing:
        print(f"  not in {coaches.PEOPLE_FILE} (no country or birth date): "
              + ', '.join(f"{c} {pages[c]['name']}" for c in missing))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--out', default=OUT_DIR)
    args = ap.parse_args(argv)
    try:
        pg, codes = load(args.cache_dir, ALL_SEASONS, CURRENT_SEASON)
        tg = coach_pages.add_coaches(coach_pages.team_games(pg, team_totals.frame(ALL_SEASONS, args.cache_dir)), codes)
    except ValueError as e:
        print(f'build_coaches: {e}; nothing written', file=sys.stderr)
        return 0 if getattr(e, 'seasons', None) == [CURRENT_SEASON] else 1
    people = coaches.load_people(args.cache_dir)
    index, pages = coach_pages.build(tg, coaches.coach_names(args.cache_dir), people, CURRENT_SEASON,
                                     load_schedule(int(tg['season'].max()), args.cache_dir))
    report(tg, pages, people)
    os.makedirs(args.out, exist_ok=True)
    changed = sum(write_if_changed(os.path.join(args.out, f'{c}.json'), p) for c, p in pages.items())
    changed += write_if_changed(os.path.join(args.out, 'index.json'), index)
    stale = [f for f in os.listdir(args.out) if re.fullmatch(r'[A-Z0-9]+\.json', f) and f[:-5] not in pages]
    for f in stale:
        os.remove(os.path.join(args.out, f))
    b = index['bounce']
    print(f"{changed} file(s) changed, {len(stale)} removed; {b['n']} coaching changes: before {b['pre']}, "
          f"after {b['post']}, similar teams {b['expected']}, difference {b['diff']} (se {b['se']})")
    return 0


if __name__ == '__main__':
    sys.exit(main())
