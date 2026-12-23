"""Keep data_cache/birth_dates.json up to date: {code: {name, birthDate}} of players, from the league's people list
(one request a season).

Only adds players and corrects dates. A date that gives an age outside 14 to 50 in the fetched season (a placeholder) is
taken as unknown. When a request or the file fails, the file is kept as it is (a warning, exit 0).

Usage: python fetch_birth_dates.py [--all]        (default: the current season)
"""
import argparse
import json
import os
from datetime import date

import requests

import fetch_coaches
from projections import whole_age
from season_config import ALL_SEASONS, CURRENT_SEASON

PATH = os.path.join('data_cache', 'birth_dates.json')
LIMIT = 1000
AGES = range(14, 51)     # on 1 October of the fetched season


def _day(value):
    """'YYYY-MM-DD' of a stored or fetched birth date, None when there is no readable one."""
    try:
        return date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError:
        return None


def _read(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def load(path=PATH):
    """{code: 'YYYY-MM-DD'} of the players with a readable birth date; {} and a warning without a readable file."""
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        return {code: day for code, p in data.items() if (day := _day(p.get('birthDate')))}
    except (OSError, ValueError, AttributeError) as e:
        print(f'WARNING {path}: {type(e).__name__}: {e}')
        return {}


def _people(season, session, budget):
    """The season's players; ValueError when the request fails or the list may be cut off."""
    d = fetch_coaches._get_json(session, f'{fetch_coaches.BASE.format(season=season)}/people',
                                {'personType': 'J', 'limit': LIMIT}, budget)
    rows = d.get('data') if isinstance(d, dict) else d
    if rows is None:
        raise ValueError(f'no list of players for {season}')
    if len(rows) >= LIMIT:
        raise ValueError(f'{season} has {LIMIT} or more players, the list is cut off')
    return [r.get('person') or {} for r in rows]


def _merge(data, found):
    """Put the fetched (name, day) of each code into `data`; returns how many were added or corrected."""
    changed = 0
    for code in sorted(found):
        name, day = found[code]
        old = data.get(code)
        if old is None:
            data[code] = {'name': name, 'birthDate': f'{day}T00:00:00'}
        elif _day(old.get('birthDate')) != day:
            old['birthDate'] = f'{day}T00:00:00'
        else:
            continue
        changed += 1
    return changed


def _write(path, data):
    tmp = path + '.tmp'
    try:
        with open(tmp, 'w', encoding='utf-8', newline='') as f:
            json.dump(data, f, separators=(',', ':'), ensure_ascii=False)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def fetch(seasons, path=PATH, session=None, budget=None):
    """Add the players of `seasons` and correct their birth dates; returns how many were added or corrected. Never
    raises for trouble with the requests, the answers or the file: a warning, and the file stays as it was."""
    session = session or requests.Session()
    try:
        data = _read(path)
        if not isinstance(data, dict):
            raise ValueError('not an object of players')
        found = {}
        for season in seasons:
            for p in _people(season, session, budget):
                code, day = p.get('code'), _day(p.get('birthDate'))
                if code and day and whole_age(day, season) in AGES:
                    found[code] = ' '.join((p.get('name') or '').split()), day
        changed = _merge(data, found)
        if changed:
            _write(path, data)
    except Exception as e:  # noqa: BLE001 - this step must never stop the refresh
        print(f'WARNING fetch_birth_dates: {type(e).__name__}: {e}; {path} kept as it is')
        return 0
    print(f'birth dates: {changed} added or corrected, {len(data)} players')
    return changed


def main(argv=None, path=PATH, session=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--all', action='store_true', help='every season')
    args = ap.parse_args(argv)
    budget = fetch_coaches.Budget(None if args.all else fetch_coaches.WAIT_BUDGET)
    fetch(ALL_SEASONS if args.all else [CURRENT_SEASON], path, session, budget)
    return 0


if __name__ == '__main__':
    main()
