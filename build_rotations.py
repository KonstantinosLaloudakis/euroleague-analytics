"""
Rotation files: who was on court when, one JSON per game (Replay rotation card).

Reads:  data_cache/pbp_lineups_{season}.csv, data_cache/games_{season}.csv
Writes: docs/data/rotations/{season}/{gamecode}.json for seasons whose CSV exists (stale and
        low-coverage game files in those seasons are removed), and docs/data/rotations/index.json
        over every season directory on disk with at least one game file
"""

import argparse
import glob
import os
import re

import pandas as pd

import garbage_time
from big_moments import _is_minute_only
from build_onoff import (_season_name_codes, load_home_map, load_name_fallback,
                         write_if_changed)
from lineup_utils import extract_stints_detailed, order_lineup_cols
from onoff import resolve_codes
from rotation import game_length, game_rotation


def build_season(season, cache_dir, out_dir, fallback, wp=None):
    """Write the season's game files; returns (written, unchanged, skipped, removed)."""
    df = pd.read_csv(os.path.join(cache_dir, f'pbp_lineups_{season}.csv'), low_memory=False)
    home_map = load_home_map(cache_dir, season)
    name_to_code = dict(fallback)
    name_to_code.update({n: next(iter(c)) for n, c in _season_name_codes(df).items() if len(c) == 1})

    season_dir = os.path.join(out_dir, str(season))
    os.makedirs(season_dir, exist_ok=True)
    keep = set()
    written = unchanged = skipped = 0
    for gc, game_df in df.groupby('Gamecode'):
        lineup_cols = [c for c in game_df.columns
                       if c.startswith('Lineup_') and game_df[c].notna().any()]
        periods = game_df['PERIOD'].dropna()
        if len(lineup_cols) != 2 or periods.empty:
            skipped += 1
            continue
        col_a, col_b = order_lineup_cols(game_df, lineup_cols, home_map.get(gc))
        stints = extract_stints_detailed(game_df, col_a, col_b, wp=wp)
        ev = game_df[game_df['PLAYER_ID'].notna() & game_df['PLAYER'].notna()]
        id_to_name = dict(zip(ev['PLAYER_ID'], ev['PLAYER']))
        names = {n for s in stints for n in s['lineup_a'] + s['lineup_b']}
        codes = resolve_codes(names, id_to_name, name_to_code)
        rot = game_rotation(stints, codes, game_length(periods),
                            _is_minute_only(game_df['MARKERTIME']))
        if rot is None:
            skipped += 1
            continue
        fname = f'{int(gc)}.json'
        keep.add(fname)
        if write_if_changed(os.path.join(season_dir, fname), {'gc': int(gc), **rot}):
            written += 1
        else:
            unchanged += 1

    removed = 0
    for name in os.listdir(season_dir):
        if re.fullmatch(r'\d+\.json', name) and name not in keep:
            os.remove(os.path.join(season_dir, name))
            removed += 1
    return written, unchanged, skipped, removed


def build(cache_dir, out_dir, player_index, wp):
    report = {'seasons': {}, 'games_written': 0, 'games_unchanged': 0,
              'games_skipped': 0, 'removed': 0}
    fallback = load_name_fallback(player_index)
    os.makedirs(out_dir, exist_ok=True)
    for path in sorted(glob.glob(os.path.join(cache_dir, 'pbp_lineups_*.csv'))):
        m = re.search(r'pbp_lineups_(\d+)\.csv$', path)
        if not m:
            continue
        season = int(m.group(1))
        w, u, s, r = build_season(season, cache_dir, out_dir, fallback, wp)
        report['seasons'][season] = {'written': w, 'unchanged': u, 'skipped': s, 'removed': r}
        report['games_written'] += w
        report['games_unchanged'] += u
        report['games_skipped'] += s
        report['removed'] += r
    seasons = sorted(int(n) for n in os.listdir(out_dir)
                     if re.fullmatch(r'\d{4}', n) and os.path.isdir(os.path.join(out_dir, n))
                     and any(f.endswith('.json') for f in os.listdir(os.path.join(out_dir, n))))
    write_if_changed(os.path.join(out_dir, 'index.json'), {'seasons': seasons})
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--out-dir', default=os.path.join('docs', 'data', 'rotations'))
    ap.add_argument('--player-index', default=os.path.join('docs', 'data', 'current', 'player_index.json'))
    a = ap.parse_args()
    if not glob.glob(os.path.join(a.cache_dir, 'pbp_lineups_*.csv')):
        print(f"No pbp_lineups_*.csv files found in {a.cache_dir}/")
        return
    wp = garbage_time.model_wp()   # raises before anything is written when the model is missing
    report = build(a.cache_dir, a.out_dir, a.player_index, wp)
    for season, r in report['seasons'].items():
        print(f"  {season}: {r['written']} written, {r['unchanged']} unchanged, "
              f"{r['skipped']} skipped, {r['removed']} removed")


if __name__ == '__main__':
    main()
