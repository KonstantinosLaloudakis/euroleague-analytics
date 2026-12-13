"""
On/Off stint files: every stint of every game with its ten players, points,
possessions, seconds and per-player box counts.

Reads:  data_cache/pbp_lineups_{season}.csv, data_cache/games_{season}.csv
Writes: docs/data/onoff/{season}.json for seasons whose CSV exists, and
        docs/data/onoff/index.json over every season file on disk
"""

import glob
import json
import os
import re
from collections import defaultdict

import pandas as pd

import garbage_time
from lineup_utils import extract_stints_detailed, order_lineup_cols
from onoff import build_index, norm_name, player_code, season_payload


def load_name_fallback(path):
    """name -> career code from player_index.json ({} if unreadable)."""
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f) or {}
    except (OSError, ValueError):
        return {}
    return {norm_name(k): v for k, v in data.items() if isinstance(v, str) and v}


def _season_name_codes(df):
    """name -> codes seen in the season's event rows."""
    ev = df[df['PLAYER_ID'].notna() & df['PLAYER'].notna()]
    out = defaultdict(set)
    for name, pid in ev[['PLAYER', 'PLAYER_ID']].drop_duplicates().itertuples(index=False):
        code = player_code(pid)
        if code:
            out[norm_name(name)].add(code)
    return out


def load_home_map(cache_dir, season):
    """gamecode -> home team code from games_{season}.csv ({} if absent); same as calculate_lineups."""
    path = os.path.join(cache_dir, f'games_{season}.csv')
    if not os.path.exists(path):
        return {}
    g = pd.read_csv(path)
    if 'gamenumber' not in g.columns or 'homecode' not in g.columns:
        return {}
    return dict(zip(g['gamenumber'], g['homecode']))


def build_season(season, cache_dir, fallback, wp=None):
    df = pd.read_csv(os.path.join(cache_dir, f'pbp_lineups_{season}.csv'), low_memory=False)
    home_map = load_home_map(cache_dir, season)

    # season-level name -> code: event rows first (unique names only), then player_index.json
    name_codes = _season_name_codes(df)
    name_to_code = dict(fallback)
    name_to_code.update({n: next(iter(c)) for n, c in name_codes.items() if len(c) == 1})
    ambiguous = sorted(n for n, c in name_codes.items() if len(c) > 1)
    if ambiguous:
        print(f"  [{season}] names with several PLAYER_IDs (resolved per game): {len(ambiguous)}")

    game_stints = []
    for gc, game_df in df.groupby('Gamecode'):
        lineup_cols = [c for c in game_df.columns
                       if c.startswith('Lineup_') and game_df[c].notna().any()]
        if len(lineup_cols) != 2:
            continue
        col_a, col_b = order_lineup_cols(game_df, lineup_cols, home_map.get(gc))
        stints = extract_stints_detailed(game_df, col_a, col_b, wp=wp)
        ev = game_df[game_df['PLAYER_ID'].notna() & game_df['PLAYER'].notna()]
        id_to_name = dict(zip(ev['PLAYER_ID'], ev['PLAYER']))
        game_stints.append((int(gc), stints, id_to_name))
    return season_payload(season, game_stints, name_to_code)


def write_if_changed(path, obj):
    text = json.dumps(obj, separators=(',', ':'), ensure_ascii=False)
    try:
        with open(path, encoding='utf-8') as f:
            if f.read() == text:
                return False
    except OSError:
        pass
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    return True


def main(cache_dir='data_cache', out_dir=os.path.join('docs', 'data', 'onoff'),
         player_index=os.path.join('docs', 'data', 'current', 'player_index.json')):
    files = sorted(glob.glob(os.path.join(cache_dir, 'pbp_lineups_*.csv')))
    if not files:
        print(f"No pbp_lineups_*.csv files found in {cache_dir}/")
        return
    wp = garbage_time.model_wp()   # raises before anything is written when the model is missing
    os.makedirs(out_dir, exist_ok=True)
    fallback = load_name_fallback(player_index)
    for path in files:
        m = re.search(r'pbp_lineups_(\d+)\.csv$', path)
        if not m:
            continue
        season = int(m.group(1))
        payload = build_season(season, cache_dir, fallback, wp)
        changed = write_if_changed(os.path.join(out_dir, f'{season}.json'), payload)
        nulls = sum(1 for p in payload['players'] if not p['code'])
        print(f"  {season}: {payload['games']} games, {len(payload['box'])} stints, "
              f"{len(payload['players'])} players ({nulls} without code)"
              f"{'' if changed else ' [unchanged]'}")
    # index from every season file on disk, including seasons not rebuilt this run
    payloads = []
    for name in sorted(os.listdir(out_dir)):
        if re.fullmatch(r'\d{4}\.json', name):
            with open(os.path.join(out_dir, name), encoding='utf-8') as f:
                payloads.append(json.load(f))
    write_if_changed(os.path.join(out_dir, 'index.json'), build_index(payloads))


if __name__ == '__main__':
    main()
