"""Build the shot-location quality files: expected points (xPTS) per field goal, from where it was taken.

Reads:  data/shot_data_{S}_{S}.csv (shots with coordinates), data_cache/player_games_{S}.csv (opponents, names),
        data_cache/pbp_{S}.csv (what came before each shot, for clock.json)
Writes: docs/data/shots/{S}.json (players, teams offence and defence, league, per season),
        docs/data/shots/games/{S}.json (per-game shot battle, expected standings, steals, three-point luck; needs constants.win_a and win_b),
        docs/data/shots/index.json (constants, league trend, all-time lists),
        docs/data/shots/players.json (per career code, for the Careers line),
        docs/data/shots/clock.json (make rate against expected by situation: fast break, late clock, buzzer...; shot_timing.py),
        docs/data/shots/zones/{S}.json and zones/career.json (leaders by shot zone; shot_zones.py)

  python build_shot_quality.py          # rebuild the current season, then the index from the season files
  python build_shot_quality.py --all    # every season, recomputing the pooled rates and stability (local, slow)
  python build_shot_quality.py --seasons  # only every season's file and the index, with the stored rates (local)
  python build_shot_quality.py --games  # only every season's games file, with the stored rates and win model (local)
  python build_shot_quality.py --clock  # only clock.json, every season, with the stored rates (local)
  python build_shot_quality.py --zones  # only the zone files of every season and the careers; needs no rates (local)

Method lives in shot_quality.py and shot_zones.py (pure). This script only reads, pools and writes.
"""
import argparse
import json
import math
import os
import re
import sys
import time
from datetime import date

import pandas as pd

import shot_games as sg
import shot_quality as sq
import shot_timing as st
import shot_zones as sz
from build_impact import _gp_max
from build_onoff import write_if_changed
from player_games import DTYPES
from season_config import ALL_SEASONS, COMPLETED_SEASONS, CURRENT_SEASON

CACHE_DIR = 'data_cache'
OUT_DIR = os.path.join('docs', 'data', 'shots')

# Prior weight (shots) pulling each season's bin rate toward the all-seasons rate. 25, not 100: the pool leans on
# recent seasons, and k = 100 left 2007-08 with xPTS 1.6% above its actual points; k = 25 keeps every season
# within 0.5% with the same year-to-year stability (bins under 25 attempts hold 0.25% of shots).
PRIOR_K = 25
MIN_FGA_SEASON = 150
MIN_FGA_CAREER = 1000
MIN_SEASONS_CAREER = 3
MIN_FGA_PLAYERS_FILE = 100
TOP_N = 100
POOL_COLS = ['value', 'sector', 'dbin', 'att', 'made']
PBP_COLS = ['Gamecode', 'NUMBEROFPLAY', 'CODETEAM', 'PLAYER_ID', 'PLAYTYPE', 'MARKERTIME', 'PERIOD', 'MINUTE',
            'POINTS_A', 'POINTS_B']


def min_fga_current(gp_max):
    """Qualifying attempts for the current season: scaled by games played so far, never below 50."""
    return max(50, round(MIN_FGA_SEASON * gp_max / 38))


def _num(x, nd):
    """Rounded float, or None when it is not finite (JSON has no NaN)."""
    if x is None:
        return None
    x = float(x)
    return round(x, nd) if math.isfinite(x) else None


def load_season(season, root='.', cache_dir=CACHE_DIR):
    """Prepared shots for a season, or None when the shot file or player_games is missing.

    Adds `team` (shooter's team), `opp` (the other team of the game, keyed by gamecode) and `name`.
    The frame's attrs carry gp_max (most regular-season games by a team).
    """
    shot_path = os.path.join(root, 'data', f'shot_data_{season}_{season}.csv')
    box_path = os.path.join(root, cache_dir, f'player_games_{season}.csv')
    if not (os.path.exists(shot_path) and os.path.exists(box_path)):
        return None
    shots = pd.read_csv(shot_path, dtype={'ID_PLAYER': str})
    box = pd.read_csv(box_path, dtype=DTYPES)
    df = sq.prepare(shots, season).reset_index(drop=True)
    df['team'] = df['TEAM'].astype(str).str.strip()
    df['Gamecode'] = df['Gamecode'].astype(int)

    gt = box.drop_duplicates(['gamecode', 'team'])[['gamecode', 'team']]
    pairs = gt.merge(gt, on='gamecode', suffixes=('', '_o'))
    pairs = pairs[pairs['team'] != pairs['team_o']].rename(columns={'gamecode': 'Gamecode', 'team_o': 'opp'})
    df = df.merge(pairs.drop_duplicates(['Gamecode', 'team']), on=['Gamecode', 'team'], how='left')

    ordered = box.sort_values('date') if 'date' in box.columns else box
    names = ordered.drop_duplicates('player_id', keep='last').set_index('player_id')['player_name'].to_dict()
    df['name'] = df['code'].map(names).fillna(df['PLAYER'])
    df.attrs['gp_max'] = _gp_max(box)
    return df


def load_team_games(season, root='.', cache_dir=CACHE_DIR):
    """One row per team-game from player_games (opponent, home, phase, round, points, free throws made)."""
    box = pd.read_csv(os.path.join(root, cache_dir, f'player_games_{season}.csv'), dtype=DTYPES)
    return sg.team_games(box)


def pooled_counts(prepared_by_season):
    """All-seasons (value, sector, dbin) attempts and makes, from reliable shots only."""
    parts = [sq.bin_rates(p[p['reliable']]) for p in prepared_by_season.values()]
    g = pd.concat(parts, ignore_index=True).groupby(sq.KEYS, as_index=False)[['att', 'made']].sum()
    return g


def _pooled_from_rows(rows):
    return pd.DataFrame(rows, columns=POOL_COLS)


def season_xpts(prepared, pooled, k=None):
    """Shots with xpts, rates shrunk toward the pooled bin rates (prior weight k, default PRIOR_K);
    unreliable shots use the season's value rate."""
    counts = sq.bin_rates(prepared[prepared['reliable']])
    rates = sq.shrunk_rates(counts, pooled, PRIOR_K if k is None else k)
    value_rates = prepared.groupby('value')['made'].mean().to_dict()
    return sq.add_xpts(prepared, rates, value_rates)


def _stats(row):
    return {'fga': int(row.fga), 'pts': int(row.pts), 'xpts': _num(row.xpts, 3), 'quality': _num(row.quality, 4),
            'making': _num(row.making, 4), 'pae': _num(row.pae, 2)}


def season_payload(season, df, min_fga):
    s = sq.summarize(df, ['code'])
    counts = df.groupby(['code', 'team']).size().reset_index(name='n') \
        .sort_values(['code', 'n', 'team'], ascending=[True, False, True])
    teams = counts.groupby('code')['team'].apply(list).to_dict()
    names = df.drop_duplicates('code', keep='last').set_index('code')['name'].to_dict()
    var = sq.variance(df).to_dict()
    players = []
    for r in s.itertuples(index=False):
        t = teams[r.code]
        players.append({'code': r.code, 'name': names[r.code], 'team': t[0], 'teams': t, **_stats(r),
                        'three_share': _num(r.three_share, 3), 'rim_share': _num(r.rim_share, 3),
                        'mid_share': _num(r.mid_share, 3), 'q': bool(r.fga >= min_fga), 'var': _num(var[r.code], 3)})
    sq.mark_beyond([p for p in players if p['q']])
    players.sort(key=lambda p: (-p['pae'], p['code']))

    off = sq.summarize(df, ['team']).set_index('team')
    dfd = df[df['opp'].notna()]
    dfn = sq.summarize(dfd, ['opp']).set_index('opp') if len(dfd) else off.iloc[0:0]
    teams_out = []
    for code in sorted(set(off.index) | set(dfn.index)):
        teams_out.append({'code': code,
                          'off': _stats(next(off.loc[[code]].itertuples())) if code in off.index else None,
                          'def': _stats(next(dfn.loc[[code]].itertuples())) if code in dfn.index else None})
    n = len(df)
    league = {'fga': n, 'pts_per_shot': _num(df['pts'].sum() / n, 4), 'xpts_per_shot': _num(df['xpts'].sum() / n, 4),
              'three_share': _num((df['zone'] == 'three').mean(), 3), 'rim_share': _num((df['zone'] == 'rim').mean(), 3),
              'mid_share': _num((df['zone'] == 'mid').mean(), 3)}
    return {'season': season, 'players': players, 'teams': teams_out, 'league': league}


def _constants(pooled, stability, gp_max):
    return {
        'k': PRIOR_K, 'bin_edges': {'bin_cm': sq.BIN_CM, 'last_bin': sq.LAST_BIN},
        'sectors': {'three': ['corner', 'above'], 'two': ['left', 'middle', 'right'],
                    'corner_x': sq.CORNER_X, 'corner_y': sq.CORNER_Y, 'angle_deg': sq.ANGLE_DEG},
        'rim_cm': sq.RIM_CM, 'lines': {'to_2009': sq.line_cm(2009), 'from_2010': sq.line_cm(2010)},
        'min_fga_season': MIN_FGA_SEASON, 'min_fga_current': min_fga_current(gp_max),
        'min_fga_career': MIN_FGA_CAREER, 'min_seasons_career': MIN_SEASONS_CAREER,
        'pooled_rates': [[int(r.value), str(r.sector), int(r.dbin), int(r.att), int(r.made)]
                         for r in pooled[POOL_COLS].itertuples(index=False)],
        'stability': stability, 'current_season': CURRENT_SEASON,
    }


def _stability(tables):
    out = {}
    for col in ('making', 'quality'):
        r = sq.stability(tables, col, MIN_FGA_SEASON)
        out[col] = {'r': _num(r['r'], 3), 'n': r['n']}
    return out


GAME_COLS = ['gc', 'phase', 'round', 'home', 'away', 'hp', 'ap', 'hx', 'ax',
             'hfga', 'afga', 'hq', 'aq', 'hm', 'am']
STEALS_SEASON = 25
STEALS_ALL = 50


def stored_games(rows):
    """DataFrame from stored game rows (the p column is dropped; it is derived from the margin)."""
    return pd.DataFrame(rows, columns=GAME_COLS)


def game_records(games):
    """Game rows rounded for JSON: points 1 decimal, per-shot values 3 decimals."""
    g = games.copy()
    g[['hx', 'ax']] = g[['hx', 'ax']].round(1)
    g[['hq', 'aq', 'hm', 'am']] = g[['hq', 'aq', 'hm', 'am']].round(3)
    return g


def games_payload(season, games, skipped, b, a, making):
    g = game_records(games)
    p = sg.win_prob((g['hx'] - g['ax']).to_numpy(dtype=float), b, sg.home_terms(g['phase'], a)) if len(g) else []
    rows = g.to_dict('records')
    for r, pi in zip(rows, p):
        r['p'] = round(float(pi), 3)
    return {'season': season, 'skipped': int(skipped), 'games': rows, 'standings': sg.standings(g, b, a),
            'steals': sg.steals(g, b, a, STEALS_SEASON, season), 'threes': sg.three_luck(making),
            'three_pct': sg.three_pct(making)}


def win_params(constants):
    """(a, b) of the win model, or None when index.json predates it (no win_b, or no win_a)."""
    if not constants.get('win_b') or constants.get('win_a') is None:
        return None
    return constants['win_a'], constants['win_b']


def _write_games(out_dir, season, games, skipped, b, a, making):
    gdir = os.path.join(out_dir, 'games')
    os.makedirs(gdir, exist_ok=True)
    payload = games_payload(season, games, skipped, b, a, making)
    write_if_changed(os.path.join(gdir, f'{season}.json'), payload)
    return payload


def _games_index(out_dir, constants):
    """(seasons with a games file, top all-time steals) from the stored games files."""
    gdir = os.path.join(out_dir, 'games')
    params = win_params(constants)
    if not os.path.isdir(gdir) or params is None:
        return [], []
    a, b = params
    seasons, allsteals = [], []
    for name in sorted(os.listdir(gdir)):
        m = re.fullmatch(r'(\d{4})\.json', name)
        if not m:
            continue
        with open(os.path.join(gdir, name), encoding='utf-8') as f:
            payload = json.load(f)
        s = int(m.group(1))
        seasons.append(s)
        allsteals += sg.steals(stored_games(payload['games']), b, a, STEALS_ALL, s)
    allsteals.sort(key=lambda r: (r['xmargin'], r['season'], r['gc']))
    return seasons, allsteals[:STEALS_ALL]


def build_index(out_dir, constants):
    """(index, players) from every {S}.json on disk."""
    files = {}
    for name in os.listdir(out_dir):
        m = re.fullmatch(r'(\d{4})\.json', name)
        if m:
            with open(os.path.join(out_dir, name), encoding='utf-8') as f:
                files[int(m.group(1))] = json.load(f)
    seasons = sorted(files)
    series, names = {}, {}
    for s in seasons:
        for r in files[s]['players']:
            series.setdefault(r['code'], []).append((s, r))
            names[r['code']] = r['name']

    careers = {}
    for code, items in series.items():
        fga = sum(r['fga'] for _, r in items)
        pts = sum(r['pts'] for _, r in items)
        xpts = sum(r['xpts'] for _, r in items)
        careers[code] = {
            'code': code, 'name': names[code], 'fga': fga, 'pts': pts, 'xpts': round(xpts, 3),
            'quality': round(xpts / fga, 4), 'making': round((pts - xpts) / fga, 4), 'pae': round(pts - xpts, 2),
            'seasons': len(items), 'first': items[0][0], 'last': items[-1][0]}
        if all('var' in r for _, r in items):
            careers[code]['var'] = round(sum(r['var'] for _, r in items), 3)
    ranked = sorted((c for c in careers.values()
                     if c['fga'] >= constants['min_fga_career'] and c['seasons'] >= constants['min_seasons_career']),
                    key=lambda c: (-c['pae'], c['code']))
    rank = {c['code']: i + 1 for i, c in enumerate(ranked)}
    sq.mark_beyond(ranked)

    qualified = [{'code': r['code'], 'name': r['name'], 'season': s, 'team': r['team'], 'fga': r['fga'],
                  'pts': r['pts'], 'xpts': r['xpts'], 'quality': r['quality'], 'making': r['making'],
                  'pae': r['pae']}
                 for s in seasons for r in files[s]['players'] if r['q']]
    best_pae = sorted(qualified, key=lambda x: (-x['pae'], x['code'], x['season']))
    best_quality = sorted(qualified, key=lambda x: (-x['quality'], x['code'], x['season']))
    league = [{'season': s, **files[s]['league']} for s in seasons]
    index = {'seasons': seasons, 'built': date.today().isoformat(), 'constants': constants, 'league': league,
             'career': ranked, 'seasons_best': best_pae[:TOP_N], 'quality_best': best_quality[:TOP_N],
             'chance': sq.chance_summary({s: files[s]['players'] for s in seasons if s in COMPLETED_SEASONS})}
    index['games_seasons'], index['steals_all'] = _games_index(out_dir, constants)

    players = {}
    for code, items in series.items():
        c = careers[code]
        if c['fga'] < MIN_FGA_PLAYERS_FILE:
            continue
        players[code] = {
            'name': c['name'], 'fga': c['fga'], 'quality': c['quality'], 'making': c['making'], 'pae': c['pae'],
            'rank': rank.get(code),
            'series': [{'s': s, 'fga': r['fga'], 'quality': r['quality'], 'making': r['making'], 'q': r['q']}
                       for s, r in items]}
        if c.get('beyond'):
            players[code]['beyond'] = True
    return index, players


def _write_index(out_dir, constants):
    index, players = build_index(out_dir, constants)
    write_if_changed(os.path.join(out_dir, 'index.json'), index)
    write_if_changed(os.path.join(out_dir, 'players.json'), players)


def _write_season(out_dir, season, df, min_fga):
    payload = season_payload(season, df, min_fga)
    write_if_changed(os.path.join(out_dir, f'{season}.json'), payload)
    return payload


def _write_zones(out_dir, season, df, floor):
    zdir = os.path.join(out_dir, 'zones')
    os.makedirs(zdir, exist_ok=True)
    write_if_changed(os.path.join(zdir, f'{season}.json'), sz.season_zones(season, df, floor))


def _season_files(folder):
    """{season: path} of the {S}.json files in a folder."""
    matches = (re.fullmatch(r'(\d{4})\.json', name) for name in os.listdir(folder))
    return {int(m.group(1)): os.path.join(folder, m.group(0)) for m in matches if m}


def _write_zone_careers(out_dir):
    """zones/career.json from the zone files, unless a season has no zone file: then the old careers stay."""
    zdir = os.path.join(out_dir, 'zones')
    os.makedirs(zdir, exist_ok=True)
    zones = _season_files(zdir)
    missing = sorted(set(_season_files(out_dir)) - set(zones))
    if missing:
        print(f"no zone file for {', '.join(map(str, missing))} (run build_shot_quality.py --zones), "
              'zones/career.json not rebuilt')
        return
    files = {}
    for s, path in zones.items():
        with open(path, encoding='utf-8') as f:
            files[s] = json.load(f)
    write_if_changed(os.path.join(zdir, 'career.json'), sz.career_zones(files, COMPLETED_SEASONS))


def build_zones(root, cache_dir, out_dir):
    """Every season's zone file and the careers; nothing else is touched."""
    for s in ALL_SEASONS:
        df = load_season(s, root, cache_dir)
        if df is None:
            print(f'{s}: shot or player_games file missing, skipped')
            continue
        floor = min_fga_current(df.attrs['gp_max']) if s == CURRENT_SEASON else MIN_FGA_SEASON
        _write_zones(out_dir, s, df, floor)
        print(f'{s}: zones written')
    _write_zone_careers(out_dir)
    return 0


def _carry_constants(making):
    done = [making[s] for s in sorted(making) if s in COMPLETED_SEASONS]
    return {'three_keep': sg.THREE_KEEP, 'making_carry': sg.making_carry(done)}


def clock_table(season, df, root='.', cache_dir=CACHE_DIR):
    """A season's situations table from shots with xpts, or None without play-by-play or real clocks."""
    path = os.path.join(root, cache_dir, f'pbp_{season}.csv')
    if not os.path.exists(path):
        print(f'{season}: {path} missing, clock.json keeps what it has for the season')
        return None
    return st.season_table(df, pd.read_csv(path, usecols=PBP_COLS, low_memory=False))


def write_clock(out_dir, tables, keep=True):
    """clock.json: the seasons in `tables` (None = nothing new) over the ones already in the file when `keep`."""
    path = os.path.join(out_dir, 'clock.json')
    seasons = {}
    if keep and os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            seasons = json.load(f)['seasons']
    seasons.update({str(s): t for s, t in tables.items() if t is not None})
    if seasons:
        write_if_changed(path, {'situations': st.SITUATIONS, 'zones': st.ZONES,
                                'seasons': {s: seasons[s] for s in sorted(seasons)}})


def build_clock(root, cache_dir, out_dir, constants):
    """clock.json for every season, with the stored rates."""
    pooled = _pooled_from_rows(constants['pooled_rates'])
    tables = {}
    for s in ALL_SEASONS:
        df = load_season(s, root, cache_dir)
        if df is None:
            print(f'{s}: shot or player_games file missing, skipped')
            continue
        tables[s] = clock_table(s, season_xpts(df, pooled, constants['k']), root, cache_dir)
        print(f'{s}: ' + (f"{tables[s]['timed']} of {tables[s]['shots']} shots timed" if tables[s] else 'no real clocks'))
    write_clock(out_dir, tables)
    return 0


def build_seasons(root, cache_dir, out_dir, constants):
    """Every season's file and the index, keeping the stored rates, win model and games files."""
    pooled = _pooled_from_rows(constants['pooled_rates'])
    for s in ALL_SEASONS:
        df = load_season(s, root, cache_dir)
        if df is None:
            print(f'{s}: shot or player_games file missing, skipped')
            continue
        floor = MIN_FGA_SEASON
        if s == CURRENT_SEASON:
            floor = min_fga_current(df.attrs['gp_max'])
            constants = {**constants, 'current_season': s, 'min_fga_current': floor}
        payload = _write_season(out_dir, s, season_xpts(df, pooled, constants['k']), floor)
        _write_zones(out_dir, s, df, floor)
        print(f"{s}: {len(payload['players'])} players, "
              f"{sum('beyond' in p for p in payload['players'])} beyond chance")
    _write_index(out_dir, constants)
    _write_zone_careers(out_dir)
    return 0


def build_games(root, cache_dir, out_dir, constants):
    """Every season's games file and the carry-over numbers, keeping the stored rates, win model and season files."""
    params = win_params(constants)
    if params is None:
        print('no win_b / win_a in index.json (run build_shot_quality.py --all), nothing written')
        return 1
    a, b = params
    pooled = _pooled_from_rows(constants['pooled_rates'])
    frames, making = {}, {}
    for s in ALL_SEASONS:
        df = load_season(s, root, cache_dir)
        if df is None:
            print(f'{s}: shot or player_games file missing, skipped')
            continue
        df = season_xpts(df, pooled, constants['k'])
        frames[s] = sg.game_rows(df, load_team_games(s, root, cache_dir))
        making[s] = sg.making_games(df, frames[s][0])
    for s in sorted(frames):
        _write_games(out_dir, s, *frames[s], b, a, making[s])
        print(f'{s}: {len(frames[s][0])} games')
    carry = _carry_constants(making)
    print(f"making carry-over: {carry['making_carry']}")
    _write_index(out_dir, {**constants, **carry})
    return 0


def build_all(root, cache_dir, out_dir):
    loaded = {}
    for s in ALL_SEASONS:
        df = load_season(s, root, cache_dir)
        if df is None:
            print(f'{s}: shot or player_games file missing, skipped')
        else:
            loaded[s] = df
    if not loaded:
        print('no seasons built')
        return 1
    pooled = pooled_counts(loaded)
    os.makedirs(out_dir, exist_ok=True)
    tables, game_frames, making, clock = {}, {}, {}, {}
    for s in sorted(loaded):
        t = time.time()
        df = season_xpts(loaded[s], pooled)
        game_frames[s] = sg.game_rows(df, load_team_games(s, root, cache_dir))
        making[s] = sg.making_games(df, game_frames[s][0])
        floor = min_fga_current(loaded[s].attrs['gp_max']) if s == CURRENT_SEASON else MIN_FGA_SEASON
        payload = _write_season(out_dir, s, df, floor)
        _write_zones(out_dir, s, df, floor)
        tables[s] = sq.summarize(df, ['code'])
        clock[s] = clock_table(s, df, root, cache_dir)
        print(f"{s}: {len(df)} shots, {len(payload['players'])} players [{time.time() - t:.0f}s]")
    gp_max = loaded[CURRENT_SEASON].attrs['gp_max'] if CURRENT_SEASON in loaded else 38
    constants = _constants(pooled, _stability(tables), gp_max)
    print(f"stability: making r {constants['stability']['making']}, quality r {constants['stability']['quality']}")
    all_games = pd.concat([g for g, _ in game_frames.values()], ignore_index=True)
    if len(all_games):
        all_games = game_records(all_games)
        margins = (all_games['hx'] - all_games['ax']).to_numpy(dtype=float)
        a, b = sg.fit_win(margins, (all_games['hp'] > all_games['ap']).to_numpy(),
                          all_games['phase'].isin(sg.NEUTRAL_PHASES).to_numpy())
        constants['win_a'], constants['win_b'] = round(a, 4), round(b, 4)
        constants['win_fit'] = sg.fit_summary(all_games, constants['win_b'], constants['win_a'])
        print(f"win model: a {constants['win_a']}, b {constants['win_b']}, {constants['win_fit']}")
        constants.update(_carry_constants(making))
        for s in sorted(game_frames):
            _write_games(out_dir, s, *game_frames[s], constants['win_b'], constants['win_a'], making[s])
    else:
        print('no games with shot data for both teams, no games files written')
    write_clock(out_dir, clock, keep=False)
    _write_index(out_dir, constants)
    _write_zone_careers(out_dir)
    return 0


def stored_constants(out_dir=OUT_DIR):
    """constants from index.json, or None when the file or its pooled rates are missing."""
    try:
        with open(os.path.join(out_dir, 'index.json'), encoding='utf-8') as f:
            constants = json.load(f)['constants']
    except (OSError, ValueError, KeyError):
        return None
    return constants if constants.get('pooled_rates') else None


def build_current(root, cache_dir, out_dir, constants):
    s = CURRENT_SEASON
    cur = load_season(s, root, cache_dir)
    pooled = _pooled_from_rows(constants['pooled_rates'])
    floor = min_fga_current(cur.attrs['gp_max'])
    os.makedirs(out_dir, exist_ok=True)
    df = season_xpts(cur, pooled, constants['k'])
    payload = _write_season(out_dir, s, df, floor)
    _write_zones(out_dir, s, df, floor)
    print(f"{s}: {len(cur)} shots, {len(payload['players'])} players")
    params = win_params(constants)
    if params is not None:
        a, b = params
        games, skipped = sg.game_rows(df, load_team_games(s, root, cache_dir))
        _write_games(out_dir, s, games, skipped, b, a, sg.making_games(df, games))
    else:
        print('no win_b / win_a in index.json (run build_shot_quality.py --all), games file not written')
    write_clock(out_dir, {s: clock_table(s, df, root, cache_dir)})
    _write_index(out_dir, {**constants, 'current_season': s, 'min_fga_current': floor})
    _write_zone_careers(out_dir)
    return 0


def main(argv=None, root='.', cache_dir=CACHE_DIR, out_dir=OUT_DIR):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--all', action='store_true', help='rebuild every season and recompute pooled rates')
    parser.add_argument('--seasons', action='store_true',
                        help="rebuild only every season's file and the index, with the stored rates")
    parser.add_argument('--games', action='store_true',
                        help="rebuild only every season's games file, with the stored rates and win model")
    parser.add_argument('--clock', action='store_true', help='rebuild only clock.json, every season, with the stored rates')
    parser.add_argument('--zones', action='store_true',
                        help="rebuild only every season's zone file and the zone careers")
    args = parser.parse_args(argv)
    started = time.time()
    if args.all:
        code = build_all(root, cache_dir, out_dir)
    elif args.zones:
        code = build_zones(root, cache_dir, out_dir)
    elif args.seasons or args.games or args.clock:
        constants = stored_constants(out_dir)
        if constants is None:
            print('no index.json with pooled rates (run build_shot_quality.py --all), nothing written')
            return 1
        build = build_seasons if args.seasons else build_games if args.games else build_clock
        code = build(root, cache_dir, out_dir, constants)
    elif not (os.path.exists(os.path.join(root, 'data', f'shot_data_{CURRENT_SEASON}_{CURRENT_SEASON}.csv'))
              and os.path.exists(os.path.join(root, cache_dir, f'player_games_{CURRENT_SEASON}.csv'))):
        print(f'{CURRENT_SEASON}: shot or player_games file missing, nothing to build')
        return 0
    else:
        constants = stored_constants(out_dir)
        if constants is None:
            print('no index.json with pooled rates, computing them for every season')
            code = build_all(root, cache_dir, out_dir)
        else:
            code = build_current(root, cache_dir, out_dir, constants)
    print(f'total runtime {time.time() - started:.0f}s')
    return code


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
