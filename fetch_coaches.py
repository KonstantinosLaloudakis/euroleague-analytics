"""Cache each game's head coaches (official person code and name) into data_cache/coaches_{season}.json, and coach
biographies (country, birth date) into data_cache/coach_people.json.

Source: the league's v2 game stats, which name both coaches of every game since 2007-08.
Entry per gamecode: ka/kb = coach code of the home (A) and away (B) team, ca/cb = the names; '' = unknown.

Incremental: only games (in the season's play-by-play or box scores) missing from the cache are fetched, plus, for the
current season, cached games with an unknown coach. The API allows a few hundred quick requests before answering 429
with a Retry-After of about five minutes. With --season or --all it is honoured every time. The default run (the nightly
refresh) loses at most WAIT_BUDGET seconds to rate limits and failed requests, then stops with what it has: the next run
fetches the rest.

The seasons before play-by-play are fetched once, by hand, with --early: a request a second, no limit on waiting, and
only new people are added to coach_people.json.

Usage: python fetch_coaches.py [--season S | --all | --early]
"""
import argparse
import json
import os
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import pandas as pd
import requests

from build_lineups import pbp_source
from season_config import ALL_SEASONS, CURRENT_SEASON, EARLY_SEASONS, FIRST_SEASON

CACHE_DIR = 'data_cache'
PEOPLE_FILE = 'coach_people.json'
BASE = 'https://api-live.euroleague.net/v2/competitions/E/seasons/E{season}'
HEADERS = {'Accept': 'application/json'}
PAUSE = 0.5
EARLY_PAUSE = 1.0    # the one-off download of the seasons before FIRST_SEASON: at most a request a second
TRIES = 3
MAX_WAIT = 600       # longest Retry-After honoured, seconds
DEFAULT_WAIT = 60    # when a 429 has no readable Retry-After
WAIT_BUDGET = 360    # default run: seconds in total that rate limits and failed requests may cost
FLUSH_EVERY = 25


class BudgetSpent(Exception):
    """The wait budget is used up: stop fetching."""


class Budget:
    """Seconds that waiting and failed requests may cost in total; None = no limit."""

    def __init__(self, seconds=None):
        self.left = seconds

    def spend(self, seconds):
        """Book `seconds`; raises BudgetSpent instead when they are more than what is left."""
        if self.left is None:
            return
        if seconds > self.left:
            raise BudgetSpent(f'{seconds:.0f}s more is over the {max(self.left, 0):.0f}s left')
        self.left -= seconds


def season_gamecodes(season, cache_dir=CACHE_DIR):
    """Gamecodes in the season's play-by-play or box scores: a game can be missing from one of them."""
    out = set()
    for path, col in ((pbp_source(season), 'Gamecode'),
                      (os.path.join(cache_dir, f'player_games_{season}.csv'), 'gamecode')):
        if path and os.path.exists(path):
            out.update(int(g) for g in pd.read_csv(path, usecols=[col], low_memory=False)[col].dropna().unique())
    return sorted(out)


def retry_after(value, now=None):
    """Seconds to wait from a Retry-After header (seconds or an HTTP date), 0 to MAX_WAIT."""
    try:
        wait = float(value)
    except (TypeError, ValueError):
        try:
            until = parsedate_to_datetime(value)
            if until.tzinfo is None:
                until = until.replace(tzinfo=timezone.utc)
            wait = (until - (now or datetime.now(timezone.utc))).total_seconds()
        except (TypeError, ValueError):
            wait = DEFAULT_WAIT
    return int(min(max(wait, 0), MAX_WAIT)) if wait == wait else DEFAULT_WAIT


def pause_for(season):
    """Seconds between two requests."""
    return EARLY_PAUSE if season < FIRST_SEASON else PAUSE


def _get_json(session, url, params=None, budget=None, pause=PAUSE):
    """Parsed JSON, or None after TRIES failures. A 429 waits for Retry-After. Raises BudgetSpent when waits and
    failed requests cost more than `budget` allows."""
    budget = budget or Budget()
    last = None
    for attempt in range(TRIES):
        start = time.monotonic()
        try:
            r = session.get(url, params=params, headers=HEADERS, timeout=20)
            limited = r.status_code == 429
            if not limited:
                r.raise_for_status()
                return r.json()
            last, wait = 'rate limited', retry_after(r.headers.get('Retry-After')) + 1
        except Exception as e:  # noqa: BLE001 - network/JSON errors alike
            limited, last, wait = False, e, pause * (attempt + 1)
        budget.spend(time.monotonic() - start + wait)
        if limited:
            print(f'  rate limited, waiting {wait}s', flush=True)
        time.sleep(wait)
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


def fetch_season(season, cache_dir=CACHE_DIR, session=None, budget=None):
    """Fetch the coaches of games not yet cached; returns how many were newly fetched. What was fetched is saved even
    when the budget runs out (BudgetSpent)."""
    session = session or requests.Session()
    path = os.path.join(cache_dir, f'coaches_{season}.json')
    data = _load(path)

    def needed(gc):
        e = data.get(str(gc))
        if e is None or 'ka' not in e:
            return True
        return season == CURRENT_SEASON and not (e['ka'] and e['kb'])
    got = unsaved = 0
    try:
        for gc in [g for g in season_gamecodes(season, cache_dir) if needed(g)]:
            payload = _get_json(session, f'{BASE.format(season=season)}/games/{gc}/stats', budget=budget,
                                pause=pause_for(season))
            if payload is not None:
                entry = parse_game(payload)
                unsaved += data.get(str(gc)) != entry
                data[str(gc)] = entry
                got += 1
                if unsaved >= FLUSH_EVERY:
                    _save(path, data)
                    unsaved = 0
            time.sleep(pause_for(season))
    finally:
        if unsaved:
            _save(path, data)
        print(f'{season}: {got} game(s) fetched, {len(data)} cached', flush=True)
    return got


def fetch_people(seasons, cache_dir=CACHE_DIR, session=None, budget=None, add_only=False):
    """Country and birth date of every coach listed in `seasons`, merged into coach_people.json. With add_only a code
    the file already has is left as it is (an old list must not replace newer values)."""
    session = session or requests.Session()
    path = os.path.join(cache_dir, PEOPLE_FILE)
    people = _load(path)
    before = json.dumps(people, sort_keys=True)
    kept = set(people) if add_only else set()
    for season in seasons:
        d = _get_json(session, f'{BASE.format(season=season)}/people', {'personType': 'E', 'limit': 500},
                      budget, pause_for(season))
        rows = d.get('data', []) if isinstance(d, dict) else d or []
        for row in rows:
            p = row.get('person') or {}
            if not p.get('code') or p['code'] in kept:
                continue
            people[p['code']] = {'name': ' '.join((p.get('name') or '').split()),
                                 'country': (p.get('country') or {}).get('name') or '',
                                 'born': (p.get('birthDate') or '')[:10]}
        time.sleep(pause_for(season))
    if json.dumps(people, sort_keys=True) != before:
        _save(path, people)
    print(f'coach people: {len(people)}')
    return people


def main(argv=None, cache_dir=CACHE_DIR, session=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    which = ap.add_mutually_exclusive_group()
    which.add_argument('--season', type=int, help='one season (default: the current one, with a limit on waiting)')
    which.add_argument('--all', action='store_true', help='every season with play-by-play')
    which.add_argument('--early', action='store_true', help='every season before play-by-play')
    args = ap.parse_args(argv)
    seasons = EARLY_SEASONS if args.early else ALL_SEASONS if args.all else [args.season or CURRENT_SEASON]
    budget = Budget(None if args.all or args.early or args.season else WAIT_BUDGET)
    try:
        for s in seasons:       # games first: a coach missing from the people file still has a name
            fetch_season(s, cache_dir, session, budget)
        fetch_people(seasons, cache_dir, session, budget, add_only=max(seasons) < FIRST_SEASON)
    except BudgetSpent as e:
        print(f'fetch_coaches: stopped early, the league API is limiting or failing requests ({e}). '
              'What was fetched is saved; the next run gets the rest.', flush=True)


if __name__ == '__main__':
    main()
