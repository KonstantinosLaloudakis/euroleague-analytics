"""Build the Transfers files: every club's arrivals and departures, and how the signings turned out.

Reads:  data_cache/player_games_{S}.csv, data_cache/coaches_{S}.json, data_cache/birth_dates.json,
        data_cache/transfers/ (fetch_transfers.py), schedule_{S}.json
Writes: docs/data/transfers/{S}.json, index.json, players.json, results.json

  python build_transfers.py [--cache-dir D] [--data-dir D] [--out D] [--review]

--review prints where the sources disagree (since 2016-17), the largest players first.

The season file: {season, clubs: [{c, in, out, there}], left: [{c, out}]}; players.json: {player: [[season, 'in' | 'out',
club, k, other code, other name, w, via, ts]]}. `via` (rows of both sides) = [code, name] of a club between two EuroLeague
clubs, or null. Rows: transfers.moves.

Every season is read on each run; files are rewritten only when their bytes change. A completed season without box
scores, rosters or (since 2016-17) its Wikipedia file, or missing bios, is an error (exit 1, nothing written). Trouble
with the current season keeps the old files (a message, exit 0), and so does any error nobody foresaw (the traceback,
exit 0): this step never stops the refresh.
"""
import argparse
import json
import os
import sys
import traceback

import clubs
import coach_pages
import fetch_birth_dates
import fetch_transfers
import transfer_clubs as tc
import transfers as tr
from page_data import DATA_DIR, load_games, write_files
from season_config import ALL_SEASONS, CURRENT_SEASON


def check_sources(cache_dir):
    """Raises ValueError (`seasons` = where) for a source file that is missing or broken."""
    folder = os.path.join(cache_dir, fetch_transfers.SUBDIR)
    wanted = [(None, 'bios.json', True)]
    for s in ALL_SEASONS:
        wanted.append((s, f'rosters_{s}.json', True))
        if s >= fetch_transfers.FIRST_WIKI_SEASON:
            wanted.append((s, f'wiki_{s}.json', s != CURRENT_SEASON))     # the article may not exist yet
    for season, name, needed in wanted:
        path = os.path.join(folder, name)
        try:
            if not os.path.exists(path):
                if needed:
                    raise ValueError('missing')
                continue
            with open(path, encoding='utf-8') as f:
                if not json.load(f):
                    raise ValueError('empty')
        except (OSError, ValueError) as e:
            error = ValueError(f'{path}: {e}')
            error.seasons = [season]
            raise error


def fixtures(schedule):
    """The clubs the current season's schedule names."""
    return {r[side] for r in schedule or [] for side in ('homecode', 'awaycode') if r.get(side)}


def season_unknown(data):
    """The clubs a season's rows name that neither table of transfer_clubs knows."""
    names = []
    for lists in [*data['clubs'].values(), *({'out': rows} for rows in data['left'].values())]:
        for rows in lists.values():
            for r in rows:
                names += [r.get('fn'), r.get('tn'), (r.get('via') or [None, None])[1]]
    return sorted(tc.unknown([n for n in names if n and not n.endswith('(youth or second team)')]))


def season_payload(season, data):
    def ordered(rows, stat):
        return sorted(rows, key=lambda r: (-r[stat], r['n'], r['c']))

    new = data.get('new', set())
    return {'season': season,
            'clubs': [{'c': c, 'in': ordered(d['in'], 'mpg'), 'out': ordered(d['out'], 'gp'),
                       'there': ordered(d['there'], 'mpg'), **({'new': True} if c in new else {})}
                      for c, d in sorted(data['clubs'].items())],
            'left': [{'c': c, 'out': ordered(rows, 'gp')} for c, rows in sorted(data['left'].items())]}


def build(pg, schedule, cache_dir, born, review=None, unknown=None):
    """{file name: payload}. `unknown` = a list to collect the current season's unknown club names in."""
    sources = fetch_transfers.load(cache_dir)
    sources['fixtures'] = {CURRENT_SEASON: fixtures(schedule)}
    data = tr.moves(pg, sources, CURRENT_SEASON, review=review)
    records = tr.compare(data, pg, born)
    if unknown is not None and CURRENT_SEASON in data:
        unknown.extend(season_unknown(data[CURRENT_SEASON]))
    waiting = clubs.open_season(coach_pages.team_games(pg), CURRENT_SEASON)
    seasons = sorted(data, reverse=True)
    over = seasons[0] != CURRENT_SEASON or (waiting is None and CURRENT_SEASON in set(pg['season']))
    index = {'season': seasons[0], 'seasons': seasons, 'first_projection': tr.pr.FIRST_TEST,
             'wiki': {str(s): a['url'] for s, a in sorted(sources['wiki'].items()) if s in data}, 'over': bool(over),
             'started': seasons[0] in set(pg['season'])}
    return {'index.json': index, 'players.json': tr.players(data), 'results.json': tr.results(records, waiting),
            **{f'{s}.json': season_payload(s, data[s]) for s in seasons}}


def print_review(rows):
    print(f'{len(rows)} disagreement(s) between sources, most minutes first:')
    for r in sorted(rows, key=lambda r: (-r['min'], r['season'], r['n'])):
        said = ', '.join(f'{source}: {name}' for source, name in r['said'].items())
        print(f"  {r['season']} {r['n']} ({r['min']} min) {r['side']} at {r['c']}: {said} -> {r['chose']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--data-dir', default=DATA_DIR)
    ap.add_argument('--out', help='default: transfers/ in the data folder')
    ap.add_argument('--review', action='store_true', help='print where the sources disagree')
    args = ap.parse_args(argv)
    try:
        return _run(args)
    except Exception:  # noqa: BLE001 - one bad input must not stop the whole site's refresh
        print('WARNING build_transfers failed; old files kept', file=sys.stderr)
        traceback.print_exc()
        return 0


def _run(args):
    review, unknown = [], []
    try:
        loaded = load_games(args.cache_dir, ALL_SEASONS, CURRENT_SEASON, clubs.USECOLS)
        if not loaded:
            return 0
        pg, _, schedule = loaded
        check_sources(args.cache_dir)
    except ValueError as e:
        print(f'build_transfers: {e}; nothing written', file=sys.stderr)
        return 0 if getattr(e, 'seasons', None) == [CURRENT_SEASON] else 1
    born = fetch_birth_dates.load(os.path.join(args.cache_dir, 'birth_dates.json'))
    files = build(pg, schedule, args.cache_dir, born, review, unknown)
    for payload in files.values():
        json.dumps(payload)             # a payload that cannot be written stops the run before the first file
    changed, removed = write_files(args.out or os.path.join(args.data_dir, 'transfers'), files)
    if args.review:
        print_review(review)
    if unknown:
        print(f'{CURRENT_SEASON} club names no table knows ({len(unknown)}): {"; ".join(unknown)}')
    seasons = files['index.json']['seasons']
    moved = sum(len(v) for v in files['players.json'].values())
    print(f'{len(seasons)} seasons, {moved} moves, {len(review)} source disagreements (--review); '
          f'{changed} file(s) changed, {removed} removed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
