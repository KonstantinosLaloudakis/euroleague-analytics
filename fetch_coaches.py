"""Cache each game's coach names from the league's game header into data_cache/coaches_{season}.json.

Incremental: only games (from the season's play-by-play) missing from the cache are fetched, plus, for the
current season, cached games whose two names are both blank (the header can fill them in later).

Usage: python fetch_coaches.py [--season S] [--all]
"""
import argparse
import json
import os
import time

import pandas as pd
import requests

from build_lineups import pbp_source
from coaches import COACH_FIRST_SEASON
from season_config import CURRENT_SEASON

CACHE_DIR = 'data_cache'
URL = 'https://live.euroleague.net/api/Header?gamecode={gc}&seasoncode=E{season}'
PAUSE = 0.15
TRIES = 3


def pbp_gamecodes(season):
    path = pbp_source(season)
    if not path or not os.path.exists(path):
        return []
    df = pd.read_csv(path, usecols=['Gamecode'], low_memory=False)
    return sorted(int(g) for g in df['Gamecode'].dropna().unique())


def _fetch_header(session, season, gc):
    last = None
    for attempt in range(TRIES):
        try:
            r = session.get(URL.format(gc=gc, season=season), timeout=20)
            r.raise_for_status()
            h = r.json()
            return {'a': h.get('CodeTeamA') or '', 'b': h.get('CodeTeamB') or '',
                    'ca': (h.get('CoachA') or '').strip(), 'cb': (h.get('CoachB') or '').strip()}
        except Exception as e:  # noqa: BLE001 - network/JSON errors alike
            last = e
            time.sleep(PAUSE * (attempt + 1))
    print(f'  game {gc}: giving up ({last})')
    return None


def fetch_season(season, cache_dir=CACHE_DIR, session=None):
    """Fetch coach names for games not yet cached; returns how many were newly fetched."""
    if season < COACH_FIRST_SEASON:
        print(f'{season}: before {COACH_FIRST_SEASON}, skipped')
        return 0
    session = session or requests.Session()
    path = os.path.join(cache_dir, f'coaches_{season}.json')
    data = {}
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    def blank(e):
        return not (e.get('ca') or '').strip() and not (e.get('cb') or '').strip()
    todo = [g for g in pbp_gamecodes(season)
            if str(g) not in data or (season == CURRENT_SEASON and blank(data[str(g)]))]
    got = changed = 0
    for gc in todo:
        entry = _fetch_header(session, season, gc)
        if entry is not None:
            changed += data.get(str(gc)) != entry
            data[str(gc)] = entry
            got += 1
        time.sleep(PAUSE)
    if changed:
        os.makedirs(cache_dir, exist_ok=True)
        tmp = path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=0, sort_keys=True)
        os.replace(tmp, path)
    print(f'{season}: {got} game(s) fetched, {len(data)} cached')
    return got


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--season', type=int, default=CURRENT_SEASON)
    ap.add_argument('--all', action='store_true', help='every season from COACH_FIRST_SEASON to the current one')
    args = ap.parse_args()
    seasons = range(COACH_FIRST_SEASON, CURRENT_SEASON + 1) if args.all else [args.season]
    for s in seasons:
        fetch_season(s)


if __name__ == '__main__':
    main()
