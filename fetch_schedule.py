"""Fetch and cache the EuroLeague season schedule (date + tip-off time per game).

Used by export_dashboard_data.py to populate scheduled dates/times for upcoming
playoff games on the Series page.
"""
import argparse
import json
import os
import sys
import time

import pandas as pd
import requests
import xmltodict

from player_games import fix_team
from season_config import CURRENT_SEASON, FIRST_SEASON, season_code


SCHEDULE_COLUMNS = [
    'gameday', 'round', 'date', 'startime', 'gamecode',
    'hometeam', 'homecode', 'awayteam', 'awaycode',
    'arenaname', 'confirmeddate', 'confirmedtime', 'played',
]


SCHEDULE_URL = 'https://api-live.euroleague.net/v1/schedules'


def _download_schedule_xml(season, retries=3, wait=10):
    for attempt in range(1, retries + 1):
        r = requests.get(SCHEDULE_URL, params={'seasonCode': season_code(season)}, timeout=30)
        if r.status_code == 200:
            return r.text
        print(f"Schedule request failed (HTTP {r.status_code}), attempt {attempt}/{retries}")
        if attempt < retries:
            pause = wait
            if r.status_code == 429 and season < FIRST_SEASON:     # the one-off download waits as long as it is told to
                from fetch_coaches import retry_after
                pause = retry_after(r.headers.get('Retry-After')) + 1
            time.sleep(pause)
    raise RuntimeError(f"Could not fetch schedule for {season} after {retries} attempts")


def fetch_and_cache_schedule(season=CURRENT_SEASON, out_dir='.'):
    out_path = os.path.join(out_dir, f'schedule_{season}.json')
    force_fetch = '--force' in sys.argv

    if os.path.exists(out_path) and not force_fetch:
        print(f"Loading cached schedule from {out_path}")
        with open(out_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    print(f"Fetching schedule for {season} season...")
    xml_text = _download_schedule_xml(season)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, f'official_schedule_{season}.xml'), 'w', encoding='utf-8') as f:
        f.write(xml_text)
    df = pd.DataFrame(xmltodict.parse(xml_text)['schedule']['item'])

    keep = [c for c in SCHEDULE_COLUMNS if c in df.columns]
    df = df[keep].copy()

    for col in ('gameday', 'gamecode'):
        if col in df.columns:
            df[col] = df[col].astype(str)

    for col in ('homecode', 'awaycode'):
        if col in df.columns:
            df[col] = df[col].map(lambda code: fix_team(season, code))

    records = df.to_dict(orient='records')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    print(f"Saved {len(records)} schedule rows to {out_path}")
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Fetch EuroLeague schedule')
    parser.add_argument('--season', type=int, default=CURRENT_SEASON, help='Season year (default: current season)')
    parser.add_argument('--force', action='store_true', help='Force re-fetch even if cached')
    args = parser.parse_args()
    fetch_and_cache_schedule(season=args.season)
