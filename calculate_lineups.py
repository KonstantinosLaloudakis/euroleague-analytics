"""
Lineup Net Ratings — All available seasons.
Computes offensive, defensive, and net rating per 100 possessions
for every 5-man lineup and 2-man pair that meets a minimum possession threshold.

Reads:  data_cache/pbp_lineups_{season}.csv  (all available seasons)
Writes: docs/data/lineups/{season}.json and docs/data/lineups/index.json
        (a season's file is rewritten only when its CSV exists, so seasons
        absent from the cache, as in CI, keep their published file)
"""

import os
import re
import json
import glob
from collections import defaultdict
from itertools import combinations

import pandas as pd

import garbage_time
from build_onoff import write_if_changed
from lineup_utils import extract_stints, order_lineup_cols

CACHE_DIR    = "data_cache"
OUT_DIR      = os.path.join("docs", "data", "lineups")
OLD_FILE     = os.path.join("docs", "data", "current", "lineups.json")
MIN_POSS_5   = 75
MIN_POSS_2   = 150


def load_home_map(season, cache_dir=None):
    """gamecode -> home team code from data_cache/games_{season}.csv ({} if absent)."""
    path = os.path.join(cache_dir or CACHE_DIR, f"games_{season}.csv")
    if not os.path.exists(path):
        return {}
    gdf = pd.read_csv(path)
    if 'gamenumber' not in gdf.columns or 'homecode' not in gdf.columns:
        return {}
    return dict(zip(gdf['gamenumber'], gdf['homecode']))


def process_season(season, cache_dir=None, wp=None):
    cache_dir = cache_dir or CACHE_DIR
    path = os.path.join(cache_dir, f"pbp_lineups_{season}.csv")
    df = pd.read_csv(path, low_memory=False)
    print(f"  Season {season}: {len(df):,} rows, {df['Gamecode'].nunique()} games")
    home_map = load_home_map(season, cache_dir)

    fiveman = defaultdict(lambda: {'poss': 0.0, 'pts_for': 0.0, 'pts_against': 0.0, 'games': set()})
    pairs   = defaultdict(lambda: {'poss': 0.0, 'pts_for': 0.0, 'pts_against': 0.0, 'games': set()})

    for gc, game_df in df.groupby('Gamecode'):
        lineup_cols = [c for c in game_df.columns
                       if c.startswith('Lineup_') and game_df[c].notna().any()]
        if len(lineup_cols) != 2:
            continue

        # POINTS_A (home) team first - CSV column order is not home/away
        col_a, col_b = order_lineup_cols(game_df, lineup_cols, home_map.get(gc))
        stints = extract_stints(game_df, col_a, col_b, wp=wp)
        gamecode = int(gc)

        for s in stints:
            if s['gt']:     # garbage time stays out of Lineups
                continue
            # ── 5-man: team A ──
            ka = (s['team_a'], s['lineup_a'])
            fiveman[ka]['poss']       += s['poss']
            fiveman[ka]['pts_for']    += s['pts_a']
            fiveman[ka]['pts_against']+= s['pts_b']
            fiveman[ka]['games'].add(gamecode)

            # ── 5-man: team B ──
            kb = (s['team_b'], s['lineup_b'])
            fiveman[kb]['poss']       += s['poss']
            fiveman[kb]['pts_for']    += s['pts_b']
            fiveman[kb]['pts_against']+= s['pts_a']
            fiveman[kb]['games'].add(gamecode)

            # ── Pairs: team A ──
            for pair in combinations(s['lineup_a'], 2):
                pk = (s['team_a'], tuple(sorted(pair)))
                pairs[pk]['poss']       += s['poss']
                pairs[pk]['pts_for']    += s['pts_a']
                pairs[pk]['pts_against']+= s['pts_b']
                pairs[pk]['games'].add(gamecode)

            # ── Pairs: team B ──
            for pair in combinations(s['lineup_b'], 2):
                pk = (s['team_b'], tuple(sorted(pair)))
                pairs[pk]['poss']       += s['poss']
                pairs[pk]['pts_for']    += s['pts_b']
                pairs[pk]['pts_against']+= s['pts_a']
                pairs[pk]['games'].add(gamecode)

    def to_records(agg, min_poss):
        records = []
        for (team, lineup), d in agg.items():
            # combined poss from extract_stints counts both teams' plays;
            # divide by 2 to get per-team possession estimate
            team_poss = d['poss'] / 2
            if team_poss <= 0 or team_poss < min_poss:
                continue
            ortg = d['pts_for']    / team_poss * 100
            drtg = d['pts_against']/ team_poss * 100
            records.append({
                'season': season,
                'team':   team,
                'players': list(lineup),
                'poss':   round(team_poss, 1),
                'ortg':   round(ortg, 1),
                'drtg':   round(drtg, 1),
                'netrtg': round(ortg - drtg, 1),
                'gp':     len(d['games']),
            })
        return records

    return to_records(fiveman, MIN_POSS_5), to_records(pairs, MIN_POSS_2)


def main(cache_dir=None, out_dir=None):
    cache_dir = cache_dir or CACHE_DIR
    out_dir = out_dir or OUT_DIR
    files = sorted(glob.glob(os.path.join(cache_dir, "pbp_lineups_*.csv")))

    if not files:
        print(f"No pbp_lineups_*.csv files found in {cache_dir}/")
        return

    wp = garbage_time.model_wp()   # raises before anything is written when the model is missing
    os.makedirs(out_dir, exist_ok=True)
    n_five = n_pairs = 0
    for f in files:
        m = re.search(r'pbp_lineups_(\d{4})\.csv$', f)
        if not m:
            continue
        season = int(m.group(1))
        fiveman, pairs = process_season(season, cache_dir, wp)
        changed = write_if_changed(os.path.join(out_dir, f"{season}.json"),
                                   {'season': season, 'fiveman': fiveman, 'pairs': pairs})
        n_five += len(fiveman)
        n_pairs += len(pairs)
        print(f"    -> {len(fiveman)} lineups, {len(pairs)} pairs qualifying"
              f"{'' if changed else ' [unchanged]'}")

    # index from every season file on disk, including seasons not rebuilt this run
    seasons = sorted(int(m.group(1)) for n in os.listdir(out_dir)
                     if (m := re.fullmatch(r'(\d{4})\.json', n)))
    write_if_changed(os.path.join(out_dir, 'index.json'), {'seasons': seasons})

    if os.path.exists(OLD_FILE) and out_dir == OUT_DIR:
        os.remove(OLD_FILE)

    print(f"\nDone: {n_five} lineups + {n_pairs} pairs; "
          f"{len(seasons)} seasons published in {out_dir}")


if __name__ == '__main__':
    main()
