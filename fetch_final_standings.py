"""Fetch the official final standings of completed seasons into data_cache/final_standings.json:

    {"2011": {"RS": [{"group", "pos", "code", "w", "l"}, ...], "TS": [...]}, ...}

One table per group of the regular season and, where played (to 2015-16), of the Top 16. The league answers the
standings of a round, so the last round of each phase is read from data_cache/player_games_{S}.csv. Only places,
wins and losses are kept: the official points leave out overtime in some seasons.

A season already in the file is not asked again (--season S asks again). If a request fails the file stays as it
was and the script exits 1.

The seasons before play-by-play come only with --early: one request at a time, a second apart, waiting out rate limits.

Usage: python fetch_final_standings.py [--early] [--season S]
"""
import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

import fetch_coaches
from build_onoff import write_if_changed
from player_games import fix_team
from season_config import COMPLETED_SEASONS, EARLY_SEASONS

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


def get_standings_patiently(season, rnd):
    """`get_standings` that waits out a rate limit; None after repeated failures."""
    return fetch_coaches._get_json(requests, URL.format(season=season, rnd=rnd), pause=fetch_coaches.EARLY_PAUSE)


def parse(payload, season=None):
    """Rows {"group", "pos", "code", "w", "l"} of a standings payload, sorted by group and place; with `season`, the
    club codes are fixed (`player_games.TEAM_FIXES`)."""
    rows = [{'group': t['groupName'], 'pos': int(t['position']),
             'code': t['club']['code'] if season is None else fix_team(season, t['club']['code']),
             'w': int(t['gamesWon']), 'l': int(t['gamesLost'])} for t in (payload or {}).get('teams') or []]
    if not rows:
        raise ValueError('no teams in the standings')
    return sorted(rows, key=lambda row: (row['group'], row['pos']))


def last_rounds(season, cache_dir=CACHE_DIR):
    """{phase: its last round} for the regular season and Top 16, from the season's box scores."""
    games = pd.read_csv(os.path.join(cache_dir, f'player_games_{season}.csv'), usecols=['phase', 'round'])
    last = games.groupby('phase')['round'].max()
    return {phase: int(last[phase]) for phase in PHASES if phase in last.index}


def main(argv=None, path=OUT_PATH, cache_dir=CACHE_DIR, get=None, seasons=COMPLETED_SEASONS):
    parser = argparse.ArgumentParser(description='Fetch official final standings')
    parser.add_argument('--season', type=int, help='Fetch this completed season again')
    parser.add_argument('--early', action='store_true', help='The seasons before play-by-play')
    args = parser.parse_args(argv)
    if args.early:
        seasons = EARLY_SEASONS
    if args.season is not None and args.season not in seasons:
        parser.error(f'--season {args.season}: not one of {seasons[0]} to {seasons[-1]}')
    get = get or (get_standings_patiently if args.early else get_standings)

    def fetch_one(job):
        season, _, rnd = job
        payload = get(season, rnd)
        if args.early:
            time.sleep(fetch_coaches.EARLY_PAUSE)
        return parse(payload, season)

    tables = {}
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            tables = json.load(f)
    wanted = [args.season] if args.season is not None else [s for s in seasons if str(s) not in tables]
    try:
        jobs = [(s, phase, rnd) for s in wanted for phase, rnd in last_rounds(s, cache_dir).items()]
        with ThreadPoolExecutor(max_workers=1 if args.early else WORKERS) as pool:
            fetched = list(pool.map(fetch_one, jobs))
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
