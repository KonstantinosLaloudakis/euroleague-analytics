"""Build the Big Moments data: every scoring play valued by its win-probability swing.

Reads:  PBP via build_lineups.pbp_source(S), data_cache/player_games_{S}.csv
Writes: docs/data/moments/{S}.json (top moments and Scoring WPA leaders for the season),
        docs/data/moments/index.json (the same, careers across all seasons),
        docs/data/moments/players.json (per career code, for the Careers line)

  python build_big_moments.py

Every season is recomputed on each run. Unchanged files are not rewritten.
"""
import json
import os
import sys
import time

import pandas as pd

import big_moments as bm
from build_lineups import pbp_source
from build_onoff import write_if_changed
from fetch_all_seasons import schedule_lookup
from player_games import DTYPES
from season_config import ALL_SEASONS

OUT_DIR = os.path.join('docs', 'data', 'moments')
PBP_COLUMNS = ['Gamecode', 'Phase', 'Round', 'NUMBEROFPLAY', 'CODETEAM', 'PLAYER_ID', 'PLAYTYPE', 'MARKERTIME',
               'POINTS_A', 'POINTS_B', 'PERIOD']
BEST_KEYS = ['swing', 'season', 'gamecode', 'phase', 'round', 'period', 'clock', 'shot', 'ft', 'team', 'opp',
             'before', 'after']


def _schedule_rows(season):
    for path in (f'schedule_{season}.json', os.path.join('data_cache', f'schedule_{season}.json')):
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                return json.load(f)
    return []


def read_pbp(path, season):
    """The PBP rows the engine needs. The root pbp_{S}.csv has no Phase/Round: fill them from the schedule."""
    pbp = pd.read_csv(path, low_memory=False, usecols=lambda c: c in PBP_COLUMNS)
    if 'Phase' not in pbp.columns or 'Round' not in pbp.columns:
        lookup = schedule_lookup(_schedule_rows(season))
        pbp['Phase'] = pbp['Gamecode'].map(lambda gc: lookup.get(int(gc), (None, None))[0])
        pbp['Round'] = pbp['Gamecode'].map(lambda gc: lookup.get(int(gc), (None, None))[1])
    return pbp


def read_box(season):
    box = pd.read_csv(os.path.join('data_cache', f'player_games_{season}.csv'), dtype=DTYPES)
    box = box[box['minutes'].fillna(0) > 0]
    box = box.assign(phase=box['phase'].map(bm.map_phase))
    return box


def _lists(moments, games, scope):
    return {
        'moments': {ph: bm.top_moments(moments, ph) for ph in bm.PHASES},
        'leaders': {ph: {'all': bm.leaders(moments, games, ph, scope),
                         'clutch': bm.leaders(moments, games, ph, scope, by='clutch')} for ph in bm.PHASES},
    }


def _players(moments, games):
    """code -> {wpa, clutch, games, best} over all seasons and phases, for players with a moment."""
    agg = moments.assign(_c=moments['swing'].where(moments['clutch'], 0.0)).groupby('player') \
        .agg(wpa=('swing', 'sum'), clutch=('_c', 'sum'))
    played = games.drop_duplicates(['player', 'season', 'gamecode']).groupby('player').size()
    best = bm._order(moments).groupby('player', sort=False).head(1).set_index('player')
    out = {}
    for code, row in agg.iterrows():
        rec = bm._records(best.loc[[code]].reset_index())[0]
        out[code] = {'wpa': round(float(row['wpa']) / 100, 2), 'clutch': round(float(row['clutch']) / 100, 2),
                     'games': int(played.get(code, 0)), 'best': {k: rec[k] for k in BEST_KEYS if rec[k] is not None}}
    return out


def main(argv=None):
    started = time.time()
    frames, box_frames, seasons = [], [], []
    for season in ALL_SEASONS:
        t = time.time()
        pbp_path = pbp_source(season)
        box_path = os.path.join('data_cache', f'player_games_{season}.csv')
        if not (os.path.exists(pbp_path) and os.path.exists(box_path)):
            print(f'{season}: pbp or player_games missing, skipped')
            continue
        moments, c = bm.season_moments(read_pbp(pbp_path, season), season)
        box = read_box(season)
        frames.append(moments)
        box_frames.append(box)
        seasons.append(season)
        top = moments['swing'].max() if len(moments) else 0.0
        print(f"{season}: games {c['games']}, moments {len(moments)}, skipped late {c['skipped_late']} / "
              f"bad delta {c['skipped_bad_delta']} / no player {c['skipped_no_player']}, "
              f"top swing {top:.1f} [{time.time() - t:.0f}s]")
        print(f"      scoring rows {c['scoring_rows']}, baseline rows {c['baseline_rows']}, "
              f"clipped negative swings {c['clipped_negative']}")
    if not frames:
        print('no seasons built')
        return 1

    names = pd.concat([b[['player_id', 'player_name', 'season']] for b in box_frames]) \
        .sort_values('season').drop_duplicates('player_id', keep='last').set_index('player_id')['player_name']
    games_all = pd.concat([b.rename(columns={'player_id': 'player'})[['player', 'season', 'phase', 'gamecode']]
                           for b in box_frames], ignore_index=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    allm = pd.concat(frames, ignore_index=True)
    allm['name'] = allm['player'].map(names).fillna(allm['player'])

    for season in seasons:
        sm = allm[allm['season'] == season]
        sg = games_all[games_all['season'] == season]
        write_if_changed(os.path.join(OUT_DIR, f'{season}.json'), {'season': season, **_lists(sm, sg, 'season')})
    write_if_changed(os.path.join(OUT_DIR, 'index.json'), {'seasons': seasons, **_lists(allm, games_all, 'career')})
    write_if_changed(os.path.join(OUT_DIR, 'players.json'), _players(allm, games_all))
    print(f'total runtime {time.time() - started:.0f}s')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
