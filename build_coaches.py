"""Build the coach pages: one file per head coach since the first season, plus the index.

Reads:  data_cache/player_games_{S}.csv, data_cache/coaches_{S}.json, data_cache/coach_people.json
Writes: docs/data/coaches/{code}.json and docs/data/coaches/index.json

  python build_coaches.py [--cache-dir D] [--out D]

Every season is read on each run (a few seconds). Files are rewritten only when their bytes change, and files of
codes that no longer exist are removed. Nothing is written when a season has games but no coach data.
"""
import argparse
import os
import re
import sys

import pandas as pd

import coach_pages
import coaches
import player_games
from build_onoff import write_if_changed
from season_config import ALL_SEASONS, CURRENT_SEASON

OUT_DIR = os.path.join('docs', 'data', 'coaches')


def load(cache_dir, seasons, current):
    """(player-games of every season, {(season, gamecode): (home coach, away coach)}). Raises ValueError when a
    completed season has no box scores or a season with games has no coach codes."""
    frames, codes = [], {}
    for s in seasons:
        path = os.path.join(cache_dir, f'player_games_{s}.csv')
        if not os.path.exists(path):
            if s == current:
                print(f'{s}: no games yet')
                continue
            raise ValueError(f'{path} is missing')
        pg = pd.read_csv(path, dtype=player_games.DTYPES, usecols=coach_pages.USECOLS)
        if pg.empty:
            continue
        entries = coaches.load_season(s, cache_dir)
        for gc, e in entries.items():
            if e.get('ka') and coaches.canonical(e['ka']) == coaches.canonical(e.get('kb')):
                print(f"  {s} game {gc}: {e['ca']} is listed for both teams, counted as unknown (coaches.CORRECTIONS)")
        season = {(s, gc): coaches.game_codes(e) for gc, e in entries.items()}
        if not any(a or b for a, b in season.values()):
            raise ValueError(f'{s}: no coach codes in {cache_dir}/coaches_{s}.json; run fetch_coaches.py --season {s}')
        frames.append(pg)
        codes.update(season)
    if not frames:
        raise ValueError(f'no player_games files in {cache_dir}')
    return pd.concat(frames, ignore_index=True), codes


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
    except ValueError as e:
        print(f'build_coaches: {e}; nothing written', file=sys.stderr)
        return 1
    tg = coach_pages.add_coaches(coach_pages.team_games(pg), codes)
    people = coaches.load_people(args.cache_dir)
    index, pages = coach_pages.build(tg, coaches.coach_names(args.cache_dir), people, CURRENT_SEASON)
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
