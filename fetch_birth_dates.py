"""Keep data_cache/birth_dates.json ({code: {name, birthDate}} of players) and data_cache/origins.json ({code: {name,
birth, nat}}: the league's codes of the birth country and the nationality, '' = none) up to date, from the league's people
list (one request a season for both).

Only adds players and corrects values; the reviewed days of FIXED stand over the league's. A date that gives an age
outside 14 to 50 in the fetched season (a placeholder) is taken as unknown, and a blank country or name never replaces a
known one. When a request fails both files are kept as they are; trouble with one file does not stop the other (a
warning, exit 0).

The seasons before play-by-play are fetched once, by hand, with --early: a request a second, no limit on waiting, and
only new persons are added (an old list must not replace newer values).

Usage: python fetch_birth_dates.py [--all | --early]        (default: the current season)
"""
import argparse
import json
import os
import time
from datetime import date

import requests

import fetch_coaches
from projections import whole_age
from season_config import ALL_SEASONS, CURRENT_SEASON, EARLY_SEASONS, FIRST_SEASON

PATH = os.path.join('data_cache', 'birth_dates.json')
ORIGINS_PATH = os.path.join('data_cache', 'origins.json')
LIMIT = 1000
AGES = range(14, 51)     # on 1 October of the fetched season

# Reviewed: code -> (name, right day, the league's day; None = the league has none)
FIXED = {
    'ABC': ('GUROVIC, MILAN', '1975-06-17', '1976-06-17'),
    'ABE': ('HAMMINK, GERRIT', '1969-07-12', '1969-04-12'),
    'ABZ': ('ANDERSEN, MICHAEL', '1974-01-29', '1976-01-21'),
    'ACC': ('DUNKLEY, SPENCER', '1969-09-05', '1969-05-08'),
    'ADH': ('KARNISOVAS, ARTURAS', '1971-04-27', '1971-04-24'),
    'ADN': ('DAMIAO, MARCELO', '1975-03-19', '1975-09-19'),
    'AEV': ('BRKIC, HARIS', '1974-07-24', '1974-07-29'),
    'AEW': ('KUZMANOVIC, VLADIMIR', '1971-07-31', '1974-07-31'),
    'AGJ': ('KOTNIK, SLAVKO', '1962-11-03', '1962-11-11'),
    'AJA': ('BENNETT, ELMER', '1970-02-13', '1970-02-12'),
    'AJB': ('CORCHIANI, CHRIS', '1968-03-28', '1968-03-23'),
    'AJT': ('WILLIAMS, HENRY', '1970-06-06', '1970-06-01'),
    'APD': ('BESOK, HUSEYIN', '1975-08-02', '1975-02-08'),
    'AQL': ('NEES, TIM', '1971-10-30', '1971-04-30'),
    'AQM': ('FRIGOUT, DAVID', '1973-05-08', '1973-08-05'),
    'AWK': ('ERDENAY, HAKKI HARUN', '1968-05-27', '1968-05-22'),
    'AWO': ('PACHULIA, ZAZA', '1984-02-10', '1984-10-02'),
    'AXE': ('BASHMINOV, ALEXANDR', '1978-06-07', '1978-05-07'),
    'AXT': ('BIGUS, RAFAEL', '1976-07-12', '1976-01-01'),
    'AXU': ('ALANOVIC, VLADAN', '1967-07-03', '1967-07-06'),
    'AYW': ('MIGLIENIKS, RAIMONDS', '1970-07-16', '1970-08-17'),
    'BEZ': ('FOTSIS, ANTONIS', '1981-04-01', '1981-04-02'),
    'BFP': ('MARCACCINI, GIANCARLO', '1972-11-08', '1972-11-11'),
    'BSE': ('MORALES, JUANAN', '1969-04-18', '1969-01-01'),
    'KNI': ('DROBNJAK, PREDRAG', '1975-10-27', '1975-08-09'),
    'TFW': ('TSAKALIDIS, JAKE', '1979-06-10', '1979-01-10'),
    '000936': ('KANTER, ENES', '1992-05-20', None),
}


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
                                {'personType': 'J', 'limit': LIMIT}, budget, fetch_coaches.pause_for(season))
    if season < FIRST_SEASON:
        time.sleep(fetch_coaches.pause_for(season))
    rows = d.get('data') if isinstance(d, dict) else d
    if rows is None:
        raise ValueError(f'no list of players for {season}')
    if len(rows) >= LIMIT:
        raise ValueError(f'{season} has {LIMIT} or more players, the list is cut off')
    return [r.get('person') or {} for r in rows]


def _name(person):
    return ' '.join((person.get('name') or '').split())


def _birth_dates(seasons):
    """{code: (name, day)} of the persons in [(season, persons)] with a believable birth date."""
    found = {}
    for season, people in seasons:
        for p in people:
            code, day = p.get('code'), _day(p.get('birthDate'))
            if code and day and whole_age(day, season) in AGES:
                found[code] = _name(p), day
    return found


def _country(value):
    """The league's code as it is ('UK ' has its space), '' for none."""
    code = (value or {}).get('code') or ''
    return code if code.strip() else ''


def _origins(seasons):
    """{code: {name, birth, nat}} of everyone with a code in [(season, persons)]; a later blank keeps the earlier value."""
    found = {}
    for _, people in seasons:
        for p in people:
            if code := p.get('code'):
                new = {'name': _name(p), 'birth': _country(p.get('birthCountry')), 'nat': _country(p.get('country'))}
                found[code] = {k: v or found.get(code, {}).get(k, '') for k, v in new.items()}
    return found


def _merge(data, found, add_only=False):
    """Put the fetched (name, day) of each code into `data`; returns how many were added or corrected. The reviewed days
    of FIXED (FIBA and Wikidata against the league; Kanter: published biographies) replace the fetched ones and are put in
    for every code of the table, also with add_only."""
    found = {**found, **{code: (found.get(code, (name,))[0], day) for code, (name, day, _) in FIXED.items()}}
    changed = 0
    for code in sorted(found):
        name, day = found[code]
        old = data.get(code)
        if old is None:
            data[code] = {'name': name, 'birthDate': f'{day}T00:00:00'}
        elif (not add_only or code in FIXED) and _day(old.get('birthDate')) != day:
            old['birthDate'] = f'{day}T00:00:00'
        else:
            continue
        changed += 1
    return changed


def _merge_origins(data, found, add_only=False):
    """Put the fetched countries into `data`, kept in order of code; returns how many persons were added or corrected."""
    changed = 0
    for code, new in found.items():
        old = data.get(code)
        if add_only and old is not None:
            continue
        merged = new if old is None else {**old, **{k: v for k, v in new.items() if v}}
        if merged != old:
            data[code] = merged
            changed += 1
    ordered = sorted(data.items())
    data.clear()
    data.update(ordered)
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


def _update(path, merge):
    """Read `path`, let merge(data) change it and write it when something did. Returns (changes, persons); None and a
    warning, with the file as it was, for any trouble: this step must never stop the refresh."""
    try:
        data = _read(path)
        if not isinstance(data, dict):
            raise ValueError('not an object of players')
        changed = merge(data)
        if changed:
            _write(path, data)
        return changed, len(data)
    except Exception as e:  # noqa: BLE001
        print(f'WARNING fetch_birth_dates: {type(e).__name__}: {e}; {path} kept as it is')
        return None


def fetch(seasons, path=PATH, session=None, budget=None, origins_path=None, add_only=False):
    """Add the players of `seasons` to both files and correct their values; returns how many birth dates were added or
    corrected. With add_only a code a file already has is left as it is. origins_path: default origins.json beside
    `path`. Never raises for trouble with the requests, the answers or the files."""
    session = session or requests.Session()
    origins_path = origins_path or os.path.join(os.path.dirname(path), os.path.basename(ORIGINS_PATH))
    try:
        people = [(season, _people(season, session, budget)) for season in seasons]
    except Exception as e:  # noqa: BLE001
        print(f'WARNING fetch_birth_dates: {type(e).__name__}: {e}; {path} and {origins_path} kept as they are')
        return 0
    born = _update(path, lambda data: _merge(data, _birth_dates(people), add_only))
    if born:
        print(f'birth dates: {born[0]} added or corrected, {born[1]} players')
    countries = _update(origins_path, lambda data: _merge_origins(data, _origins(people), add_only))
    if countries:
        print(f'countries: {countries[0]} added or corrected, {countries[1]} players')
    return born[0] if born else 0


def main(argv=None, path=PATH, session=None, origins_path=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    which = ap.add_mutually_exclusive_group()
    which.add_argument('--all', action='store_true', help='every season with play-by-play')
    which.add_argument('--early', action='store_true', help='every season before play-by-play')
    args = ap.parse_args(argv)
    budget = fetch_coaches.Budget(None if args.all or args.early else fetch_coaches.WAIT_BUDGET)
    seasons = EARLY_SEASONS if args.early else ALL_SEASONS if args.all else [CURRENT_SEASON]
    fetch(seasons, path, session, budget, origins_path, add_only=args.early)
    return 0


if __name__ == '__main__':
    main()
