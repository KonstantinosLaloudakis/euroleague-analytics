"""Fetch the official final standings of completed seasons into data_cache/final_standings.json:

    {"2011": {"RS": [{"group", "pos", "code", "w", "l"}, ...], "TS": [...]}, ...}

One table per group of the regular season and, where played (to 2015-16), of the Top 16. The league answers the
standings of a round, so the last round of each phase is read from data_cache/player_games_{S}.csv. Only places,
wins and losses are kept: the official points leave out overtime in some seasons.

A season already in the file is not asked again (--season S asks again). If a request fails the file stays as it
was and the script exits 1.

Usage: python fetch_final_standings.py [--season S]
"""
import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

from build_onoff import write_if_changed
from season_config import COMPLETED_SEASONS

CACHE_DIR = 'data_cache'
OUT_PATH = os.path.join(CACHE_DIR, 'final_standings.json')
URL = 'https://api-live.euroleague.net/v3/competitions/E/seasons/E{season}/rounds/{rnd}/basicstandings'
PHASES = ('RS', 'TS')
WORKERS = 4


def get_standings(season, rnd):
    """The league's standings payload after round `rnd`."""
    r = requests.get(URL.format(season=season, rnd=rnd), headers={'Accept': 'application/json'}, timeout=30)
    r.raise_for_status()
    return r.json()


def parse(payload):
    """Rows {"group", "pos", "code", "w", "l"} of a standings payload, sorted by group and place."""
    rows = [{'group': t['groupName'], 'pos': int(t['position']), 'code': t['club']['code'],
             'w': int(t['gamesWon']), 'l': int(t['gamesLost'])} for t in (payload or {}).get('teams') or []]
    if not rows:
        raise ValueError('no teams in the standings')
    return sorted(rows, key=lambda row: (row['group'], row['pos']))


def last_rounds(season, cache_dir=CACHE_DIR):
    """{phase: its last round} for the regular season and Top 16, from the season's box scores."""
    games = pd.read_csv(os.path.join(cache_dir, f'player_games_{season}.csv'), usecols=['phase', 'round'])
    last = games.groupby('phase')['round'].max()
    return {phase: int(last[phase]) for phase in PHASES if phase in last.index}


def main(argv=None, path=OUT_PATH, cache_dir=CACHE_DIR, get=get_standings, seasons=COMPLETED_SEASONS):
    parser = argparse.ArgumentParser(description='Fetch official final standings')
    parser.add_argument('--season', type=int, choices=seasons, help='Fetch this completed season again')
    args = parser.parse_args(argv)

    tables = {}
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            tables = json.load(f)
    wanted = [args.season] if args.season is not None else [s for s in seasons if str(s) not in tables]
    jobs = [(s, phase, rnd) for s in wanted for phase, rnd in last_rounds(s, cache_dir).items()]
    try:
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            fetched = list(pool.map(lambda job: parse(get(job[0], job[2])), jobs))
    except Exception as e:  # noqa: BLE001 - any failed or unreadable answer
        print(f'Final standings not written: {type(e).__name__}: {e}')
        return 1
    for season in wanted:
        tables[str(season)] = {phase: rows for (s, phase, _), rows in zip(jobs, fetched) if s == season}
    if jobs:
        write_if_changed(path, {s: tables[s] for s in sorted(tables, key=int)})
    print(f'Final standings: {len(wanted)} season(s) fetched, {len(tables)} in {path}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
