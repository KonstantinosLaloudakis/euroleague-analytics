"""Arena, crowd and quarter scores of every played game, from the league's games list, into
data_cache/game_info_{season}.csv.

    python fetch_game_info.py                      # the current season (one request, two above 500 games)
    python fetch_game_info.py --from-saved DIR     # E{season}_games.json files instead, for the finished seasons

A failed or incomplete answer keeps the old file and the run still ends well: the figures are no reason to stop the
nightly update. Results and scores are read from the box scores, never from here.
"""
import argparse
import json
import os
import sys
import time

import pandas as pd
import requests

from season_config import BOX_SEASONS, CURRENT_SEASON, season_code

URL = 'https://api-live.euroleague.net/v2/competitions/E/seasons/{code}/games'
HEADERS = {'Accept': 'application/json', 'User-Agent': 'stats-client/1.0'}
LIMIT = 500             # games a request
RETRY_WAIT = 5          # seconds
MOST = 30000            # no arena holds more: a larger figure is a slip

QUARTERS = ['h1', 'h2', 'h3', 'h4', 'a1', 'a2', 'a3', 'a4']
COLUMNS = ['gamecode', 'arena', 'arena_code', 'capacity', 'crowd', *QUARTERS]
TEXT = ['arena', 'arena_code']


def path(season, cache_dir):
    return os.path.join(cache_dir, f'game_info_{season}.csv')


def _mapping(value):
    """`value`, or {} where the list has null or something else than an object."""
    return value if isinstance(value, dict) else {}


def _quarters(game):
    """Both sides' points by quarter; eight empty cells unless each side's four give its final score, or less in a game
    with overtime."""
    sides = game['local'], game['road']
    partials = [_mapping(side.get('partials')) for side in sides]
    overtime = any(p.get('extraPeriods') for p in partials)
    cells = []
    for side, quarters in zip(sides, partials):
        four = [quarters.get(f'partials{i}') for i in (1, 2, 3, 4)]
        if None in four or not (sum(four) == side['score'] or overtime and sum(four) < side['score']):
            return [None] * len(QUARTERS)
        cells += four
    return cells


def _crowd(game):
    """The reported crowd; None for 0, which means not known, and for one that cannot be, which is said."""
    crowd = game.get('audience') or None
    if crowd is None or 1 <= crowd <= MOST:
        return crowd
    print(f"WARNING game {game.get('gameCode')}: a crowd of {crowd} is not from 1 to {MOST:,}, taken as not known")
    return None


def rows(payload):
    """The played games of a games list in `COLUMNS`, by game code. A capacity of 0 is not known."""
    out = []
    for game in payload['data']:
        if not game.get('played'):
            continue
        venue = _mapping(game.get('venue'))
        out.append([game.get('gameCode'), venue.get('name'), venue.get('code'), venue.get('capacity') or None,
                    _crowd(game), *_quarters(game)])
    table = pd.DataFrame(out, columns=COLUMNS).sort_values('gamecode', ignore_index=True)
    return table.astype(dict.fromkeys([c for c in COLUMNS if c not in TEXT], 'Int64'))


def load(season, cache_dir):
    """The stored games of a season; None without the file."""
    file = path(season, cache_dir)
    if not os.path.isfile(file):
        return None
    types = {c: str if c in TEXT else 'Int64' for c in COLUMNS}
    table = pd.read_csv(file, dtype=types, keep_default_na=False, na_values=[''])      # an arena may be called "NA"
    if list(table.columns) != COLUMNS:
        raise ValueError(f'{file}: other columns than fetch_game_info.COLUMNS')
    return table


def _page(season, offset):
    """One request, tried once more after a failure or a refusal."""
    for last in (False, True):
        try:
            answer = requests.get(URL.format(code=season_code(season)), params={'limit': LIMIT, 'offset': offset},
                                  headers=HEADERS, timeout=30)
            answer.raise_for_status()
            found = answer.json()
            return {'total': int(found['total']), 'data': list(found['data'])}
        except (requests.RequestException, ValueError, KeyError, TypeError):
            if last:
                raise
            time.sleep(RETRY_WAIT)


def fetch(season):
    """The whole games list of a season, {total, data}; short of `total` when the league stops answering games."""
    payload = _page(season, 0)
    while len(payload['data']) < payload['total']:
        more = _page(season, len(payload['data']))['data']
        if not more:
            break
        payload['data'] += more
    return payload


def odd_codes(table):
    """Whether a game has no code or a code comes twice: games are joined to the box scores by it."""
    return bool(table['gamecode'].isna().any() or table['gamecode'].duplicated().any())


def store(season, payload, cache_dir):
    """Writes the season's file when its bytes change. Raises ValueError, leaving the file as it is, for a list short of
    its own total, with a game without its code or a code twice, or of fewer games than the file has."""
    if len(payload['data']) < payload['total']:
        raise ValueError(f"{len(payload['data'])} of {payload['total']} games in the list")
    table = rows(payload)
    if odd_codes(table):
        raise ValueError('a played game without its code, or a code twice')
    old = load(season, cache_dir)
    if old is not None and len(table) < len(old):
        raise ValueError(f'{len(table)} played games, the file has {len(old)}')
    new = table.to_csv(index=False, lineterminator='\n').encode('utf-8')
    file = path(season, cache_dir)
    if os.path.isfile(file):
        with open(file, 'rb') as f:
            if f.read().replace(b'\r\n', b'\n') == new:         # a Windows checkout has CRLF
                return
    with open(file, 'wb') as f:
        f.write(new)
    print(f'{file}: {len(table)} games')


def _saved(season, folder):
    with open(os.path.join(folder, f'E{season}_games.json'), encoding='utf-8') as f:
        return json.load(f)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--from-saved', metavar='DIR', help='folder with saved games lists')
    ap.add_argument('--cache-dir', default='data_cache')
    args = ap.parse_args(argv)
    for season in BOX_SEASONS if args.from_saved else [CURRENT_SEASON]:
        try:
            payload = _saved(season, args.from_saved) if args.from_saved else fetch(season)
            store(season, payload, args.cache_dir)
        except Exception as e:      # whatever the answer holds: this step must never stop the nightly update
            print(f'WARNING: game info of {season} not updated, the old file stays: {e!r}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
