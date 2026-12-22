"""Cache each game's head coaches (official person code and name) into data_cache/coaches_{season}.json, and coach
biographies (country, birth date) into data_cache/coach_people.json.

Source: the league's v2 game stats, which name both coaches of every game since 2007-08.
Entry per gamecode: ka/kb = coach code of the home (A) and away (B) team, ca/cb = the names; '' = unknown.

Incremental: only games (from the season's play-by-play) missing from the cache are fetched, plus, for the current
season, cached games with an unknown coach. The API allows a few hundred quick requests before answering 429 with a
Retry-After of about five minutes, which is honoured.

Usage: python fetch_coaches.py [--season S] [--all]
"""
import argparse
import json
import os
import time

import pandas as pd
import requests

from build_lineups import pbp_source
from season_config import ALL_SEASONS, CURRENT_SEASON

CACHE_DIR = 'data_cache'
PEOPLE_FILE = 'coach_people.json'
BASE = 'https://api-live.euroleague.net/v2/competitions/E/seasons/E{season}'
HEADERS = {'Accept': 'application/json'}
PAUSE = 0.5
TRIES = 3
MAX_WAIT = 600       # longest Retry-After honoured, seconds
FLUSH_EVERY = 25


def pbp_gamecodes(season):
    path = pbp_source(season)
    if not path or not os.path.exists(path):
        return []
    df = pd.read_csv(path, usecols=['Gamecode'], low_memory=False)
    return sorted(int(g) for g in df['Gamecode'].dropna().unique())


def _get_json(session, url, params=None):
    """Parsed JSON, or None after TRIES failures. A 429 waits for Retry-After."""
    last = None
    for attempt in range(TRIES):
        try:
            r = session.get(url, params=params, headers=HEADERS, timeout=20)
            if r.status_code == 429:
                wait = min(int(r.headers.get('Retry-After') or 60), MAX_WAIT)
                print(f'  rate limited, waiting {wait}s', flush=True)
                time.sleep(wait + 1)
                last = 'rate limited'
                continue
            r.raise_for_status()
            return r.json()
        except Exception as e:  # noqa: BLE001 - network/JSON errors alike
            last = e
            time.sleep(PAUSE * (attempt + 1))
    print(f'  {url}: giving up ({last})')
    return None


def parse_game(payload):
    """Cache entry from a v2 game stats payload."""
    def coach(side):
        c = (payload.get(side) or {}).get('coach') or {}
        return (c.get('code') or '').strip(), ' '.join((c.get('name') or '').split())
    (ka, ca), (kb, cb) = coach('local'), coach('road')
    return {'ka': ka, 'kb': kb, 'ca': ca, 'cb': cb}


def _load(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def _save(path, data):
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=0, sort_keys=True, ensure_ascii=False)
    os.replace(tmp, path)


def fetch_season(season, cache_dir=CACHE_DIR, session=None):
    """Fetch the coaches of games not yet cached; returns how many were newly fetched."""
    session = session or requests.Session()
    path = os.path.join(cache_dir, f'coaches_{season}.json')
    data = _load(path)

    def needed(gc):
        e = data.get(str(gc))
        if e is None or 'ka' not in e:
            return True
        return season == CURRENT_SEASON and not (e['ka'] and e['kb'])
    got = unsaved = 0
    for gc in [g for g in pbp_gamecodes(season) if needed(g)]:
        payload = _get_json(session, f'{BASE.format(season=season)}/games/{gc}/stats')
        if payload is not None:
            entry = parse_game(payload)
            unsaved += data.get(str(gc)) != entry
            data[str(gc)] = entry
            got += 1
            if unsaved >= FLUSH_EVERY:
                _save(path, data)
                unsaved = 0
        time.sleep(PAUSE)
    if unsaved:
        _save(path, data)
    print(f'{season}: {got} game(s) fetched, {len(data)} cached', flush=True)
    return got


def fetch_people(seasons, cache_dir=CACHE_DIR, session=None):
    """Country and birth date of every coach listed in `seasons`, merged into coach_people.json."""
    session = session or requests.Session()
    path = os.path.join(cache_dir, PEOPLE_FILE)
    people = _load(path)
    before = json.dumps(people, sort_keys=True)
    for season in seasons:
        d = _get_json(session, f'{BASE.format(season=season)}/people', {'personType': 'E', 'limit': 500})
        rows = d.get('data', []) if isinstance(d, dict) else d or []
        for row in rows:
            p = row.get('person') or {}
            if not p.get('code'):
                continue
            people[p['code']] = {'name': ' '.join((p.get('name') or '').split()),
                                 'country': (p.get('country') or {}).get('name') or '',
                                 'born': (p.get('birthDate') or '')[:10]}
        time.sleep(PAUSE)
    if json.dumps(people, sort_keys=True) != before:
        _save(path, people)
    print(f'coach people: {len(people)}')
    return people


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--season', type=int, default=CURRENT_SEASON)
    ap.add_argument('--all', action='store_true', help='every season')
    args = ap.parse_args()
    seasons = ALL_SEASONS if args.all else [args.season]
    fetch_people(seasons)
    for s in seasons:
        fetch_season(s)


if __name__ == '__main__':
    main()
