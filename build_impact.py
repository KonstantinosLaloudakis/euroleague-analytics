"""Build the all-time impact ratings: RAPM informed by box scores and teams, and wins added, per player-season.

Reads:  docs/data/onoff/{S}.json (stints), data_cache/player_games_{S}.csv (box scores, home teams, results)
Writes: docs/data/impact/{S}.json (one row per player: single-season and 3-season ratings, wins added),
        docs/data/impact/index.json (constants and all-time lists),
        docs/data/impact/players.json (per career code, for the Careers chart)

  python build_impact.py          # rebuild the current season and its 3-season window, then the index
  python build_impact.py --all    # every season; relearns the box weights (completed seasons only), the
                                  # replacement level and points per win (local, slow)

Method lives in impact.py (pure). This script only reads, pools and writes.
"""
import argparse
import json
import math
import os
import re
import sys
import time
from datetime import date

import numpy as np
import pandas as pd

import impact
from build_onoff import write_if_changed
from player_games import DTYPES
from season_config import ALL_SEASONS, COMPLETED_SEASONS, CURRENT_SEASON

ONOFF_DIR = os.path.join('docs', 'data', 'onoff')
CACHE_DIR = 'data_cache'
OUT_DIR = os.path.join('docs', 'data', 'impact')

MIN_POSS_SEASON = 500
MIN_POSS_3 = 1500
MIN_POSS_LAST = 100      # and at least this many in the window's last season, the one it is listed under
MIN_SEASONS_CAREER = 3
WINDOW = 3
TOP_N = 100


def min_poss_current(gp_max):
    """Qualifying possessions for the current season: scaled by games played so far, never below 150."""
    return min(MIN_POSS_SEASON, max(150, round(MIN_POSS_SEASON * gp_max / 38)))


def min_poss_last_current(gp_max):
    """MIN_POSS_LAST for the current season, scaled by games played so far."""
    return min(MIN_POSS_LAST, round(MIN_POSS_LAST * gp_max / 38))


def window_for(season, all_seasons=None):
    """[first, last] of the 3-season window ending at `season` (shorter at the start of history)."""
    seasons = ALL_SEASONS if all_seasons is None else all_seasons
    first = max(season - WINDOW + 1, seasons[0])
    return [first, season]


def home_by_game(box):
    """(season, gamecode) -> home team code, from the box rows flagged home."""
    h = box[box['home'].astype(bool)].drop_duplicates(['season', 'gamecode'])
    return {(int(s), int(g)): t for s, g, t in zip(h['season'], h['gamecode'], h['team'])}


def load_season(season, onoff_dir=ONOFF_DIR, cache_dir=CACHE_DIR):
    """(stints, box DataFrame) for a season, or None when either file is missing.

    Stints have the impact.fit_rapm shape: g gamecode, a/b career codes, pa/pb points, poss, home = +1 when side A
    is the home team, -1 when side B is, 0 when unknown. Stints without possessions and garbage-time stints
    (gt == 1) are dropped.
    """
    onoff_path = os.path.join(onoff_dir, f'{season}.json')
    box_path = os.path.join(cache_dir, f'player_games_{season}.csv')
    if not (os.path.exists(onoff_path) and os.path.exists(box_path)):
        return None
    with open(onoff_path, encoding='utf-8') as f:
        payload = json.load(f)
    box = pd.read_csv(box_path, dtype=DTYPES)
    box['season'] = season
    homes = home_by_game(box)
    codes = [p['code'] for p in payload['players']]
    st = payload['stints']
    stints = []
    gts = st.get('gt') or [0] * len(st['g'])     # files without the column: every stint counts
    for g, ta, tb, a, b, pa, pb, poss, gt in zip(st['g'], st['ta'], st['tb'], st['a'], st['b'],
                                                 st['pa'], st['pb'], st['poss'], gts):
        if poss <= 0 or gt:
            continue
        la = [codes[i] for i in a if codes[i]]
        lb = [codes[i] for i in b if codes[i]]
        if not la or not lb:
            continue
        home_team = homes.get((season, int(g)))
        home = 1 if ta == home_team else -1 if tb == home_team else 0
        stints.append(dict(g=int(g), a=la, b=lb, pa=float(pa), pb=float(pb), poss=float(poss), home=home))
    names = {p['code']: p['name'] for p in payload['players'] if p['code']}
    box.attrs['onoff_names'] = names
    return stints, box


def team_seasons(boxes):
    """Regular-season wins, games and total point differential per (season, team)."""
    box = pd.concat(boxes, ignore_index=True)
    games = box[box['phase'] == 'RS'].drop_duplicates(['season', 'gamecode', 'team'])
    games = games.assign(diff=(games['team_pts'] - games['opp_pts']).astype(float),
                         won=games['won'].astype(bool))
    out = games.groupby(['season', 'team']).agg(wins=('won', 'sum'), games=('won', 'size'), diff=('diff', 'sum'))
    return out.reset_index()


def player_meta(box, onoff_names=None):
    """code -> name, team (most minutes), teams (all, most minutes first), gp, min, from one season's box."""
    onoff_names = onoff_names or {}
    meta = {}
    played = box[box['minutes'].fillna(0) > 0]
    by_team = played.groupby(['player_id', 'team'])['minutes'].sum().reset_index() \
        .sort_values(['player_id', 'minutes', 'team'], ascending=[True, False, True])
    teams = by_team.groupby('player_id')['team'].apply(list).to_dict()
    gp = played.groupby('player_id')['gamecode'].nunique().to_dict()
    mins = box.groupby('player_id')['minutes'].sum().to_dict()
    latest = box.sort_values('date').drop_duplicates('player_id', keep='last') \
        .set_index('player_id')['player_name'].to_dict()
    for code in set(box['player_id']) | set(onoff_names):
        t = teams.get(code, [])
        meta[code] = {'name': latest.get(code) or onoff_names.get(code, code),
                      'team': t[0] if t else None, 'teams': t,
                      'gp': int(gp.get(code, 0)), 'min': float(mins.get(code, 0.0))}
    return meta


def _r2(x):
    return round(float(x), 2)


def season_rows(season, single_df, window_df, window_seasons, box, constants, names=None):
    """One row per player rated in `season`.

    single_df / window_df: impact.fit_rapm frames for the season and for the 3-season window ending at it.
    window_seasons: {season: {code: wins}} for the other seasons of the window (this season's wins are computed
    here); wins3 = this season's wins + the sum of those.
    box: this season's player_games frame (names, teams, games, minutes).
    """
    meta = player_meta(box, names)
    win = window_df.set_index('code')
    cur = constants['current_season']
    floor = constants['min_poss_current'] if season == cur else constants['min_poss_season']
    last = constants['min_poss_last_current'] if season == cur else constants['min_poss_last']
    rows = []
    for r in single_df.itertuples(index=False):
        m = meta.get(r.code, {'name': (names or {}).get(r.code, r.code), 'team': None, 'teams': [],
                              'gp': 0, 'min': 0.0})
        wins = _r2(impact.wins_added(r.rapm, r.poss, constants['replacement'], constants['points_per_win']))
        w = win.loc[r.code] if r.code in win.index else None
        wins3 = wins + sum(wm.get(r.code, 0.0) for s, wm in window_seasons.items() if s != season)
        rows.append({
            'code': r.code, 'name': m['name'], 'team': m['team'], 'teams': m['teams'],
            'gp': m['gp'], 'min': int(round(m['min'])), 'poss': int(round(r.poss)),
            'rapm': _r2(r.rapm), 'orapm': _r2(r.orapm), 'drapm': _r2(r.drapm),
            'basic': _r2(r.rapm_basic), 'prior': _r2(r.prior), 'wins': wins,
            'rapm3': _r2(w['rapm']), 'orapm3': _r2(w['orapm']), 'drapm3': _r2(w['drapm']),
            'poss3': int(round(w['poss'])), 'wins3': _r2(wins3),
            'q': bool(round(r.poss) >= floor),
            'q3': bool(round(w['poss']) >= constants['min_poss_3'] and round(r.poss) >= last),
        })
    rows.sort(key=lambda x: (-x['wins'], x['code']))
    return rows


def _replacement(frames):
    """Possession-weighted bench rating over all single-season rows; NaN when it cannot be measured."""
    df = pd.concat(frames, ignore_index=True)
    df = df[df['team'].notna()]
    try:
        if df.empty:
            return float('nan')
        return impact.replacement_level(df)
    except (ValueError, KeyError, ZeroDivisionError):
        return float('nan')


def compute_constants(singles, metas, boxes, gp_max, box_model):
    frames = []
    for s, df in singles.items():
        meta = metas[s]
        frames.append(pd.DataFrame({
            'season': s, 'team': [meta.get(c, {}).get('team') for c in df['code']], 'code': df['code'],
            'min': [meta.get(c, {}).get('min', 0.0) for c in df['code']], 'poss': df['poss'], 'rapm': df['rapm']}))
    measured = _replacement(frames)
    repl, source = impact.resolve_replacement(measured)
    ppw = impact.points_per_win(team_seasons(boxes))
    return {
        'replacement': round(repl, 3), 'replacement_measured': None if math.isnan(measured) else round(measured, 3),
        'replacement_source': source,
        'points_per_win': round(ppw['points_per_win'], 3), 'wins_per_point': round(ppw['wins_per_point'], 6),
        'ppw_r2': round(ppw['r2'], 4), 'ppw_n': ppw['n'],
        'min_poss_season': MIN_POSS_SEASON, 'min_poss_current': min_poss_current(gp_max),
        'min_poss_3': MIN_POSS_3, 'min_poss_last': MIN_POSS_LAST,
        'min_poss_last_current': min_poss_last_current(gp_max), 'min_seasons_career': MIN_SEASONS_CAREER, 'current_season': CURRENT_SEASON,
        **impact.SETTINGS, 'box_model': box_model,
    }


def _gp_max(box):
    g = box[box['phase'] == 'RS'].drop_duplicates(['gamecode', 'team'])
    return int(g.groupby('team').size().max()) if len(g) else 0


def _payload(season, window, rows):
    return {'season': season, 'window': window, 'rows': rows}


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
        for r in files[s]['rows']:
            series.setdefault(r['code'], []).append((s, files[s]['window'][0], r))
            names[r['code']] = r['name']

    # a window's start is the player's first season inside it, not the pool's first season
    for code, items in series.items():
        seen = [s for s, _, _ in items]
        series[code] = [(s, min(y for y in seen if y >= st), r) for s, st, r in items]

    careers, windows = [], []
    for code, items in series.items():
        poss = sum(r['poss'] for _, _, r in items)
        wins = round(sum(r['wins'] for _, _, r in items), 2)
        qual = [(s, st, r) for s, st, r in items if r['q']]
        q3 = [(s, st, r) for s, st, r in items if r['q3']]
        peak = max(q3, key=lambda x: (x[2]['rapm3'], -x[0]), default=None)
        careers.append({
            'code': code, 'name': names[code], 'wins': wins,
            'rapm': _r2(sum(r['rapm'] * r['poss'] for _, _, r in items) / poss) if poss else 0.0,
            'peak3': peak[2]['rapm3'] if peak else None, 'peak3_season': peak[0] if peak else None,
            'seasons': len(qual), 'first': items[0][0], 'last': items[-1][0], 'poss': poss})
        for s, st, r in q3:
            windows.append({'code': code, 'name': names[code], 'season': s, 'start': st, 'rapm3': r['rapm3'],
                            'orapm3': r['orapm3'], 'drapm3': r['drapm3'], 'poss3': r['poss3'], 'wins3': r['wins3']})

    ranked = sorted((c for c in careers if c['seasons'] >= MIN_SEASONS_CAREER), key=lambda c: (-c['wins'], c['code']))
    rank = {c['code']: i + 1 for i, c in enumerate(ranked)}
    windows.sort(key=lambda w: (-w['rapm3'], w['code'], w['season']))
    best = {}
    for w in windows:
        best.setdefault(w['code'], w)
    best_seasons = sorted(
        ({'code': r['code'], 'name': r['name'], 'season': s, 'team': r['team'], 'rapm': r['rapm'],
          'orapm': r['orapm'], 'drapm': r['drapm'], 'poss': r['poss'], 'wins': r['wins']}
         for s in seasons for r in files[s]['rows'] if r['q']),
        key=lambda x: (-x['wins'], x['code'], x['season']))
    index = {'seasons': seasons, 'built': date.today().isoformat(), 'constants': constants,
             'career': ranked[:TOP_N], 'seasons_best': best_seasons[:TOP_N],
             'peaks': list(best.values())[:TOP_N], 'windows_all': windows[:TOP_N]}

    players = {}
    for code, items in series.items():
        pk = best.get(code)
        players[code] = {
            'name': names[code],
            'series': [{'s': s, 'team': r['team'], 'poss': r['poss'], 'rapm': r['rapm'], 'orapm': r['orapm'],
                        'drapm': r['drapm'], 'rapm3': r['rapm3'], 'wins': r['wins'], 'q': r['q']}
                       for s, _, r in items],
            'wins': round(sum(r['wins'] for _, _, r in items), 2),
            'rank': rank.get(code),
            'peak3': {'rapm3': pk['rapm3'], 's': pk['season'], 'start': pk['start']} if pk else None}
    return index, players


def _write_index(out_dir, constants):
    index, players = build_index(out_dir, constants)
    write_if_changed(os.path.join(out_dir, 'index.json'), index)
    write_if_changed(os.path.join(out_dir, 'players.json'), players)
    return index


def _pool(loaded, seasons):
    stints = [s for y in seasons for s in loaded[y][0]]
    box = pd.concat([loaded[y][1] for y in seasons], ignore_index=True)
    return stints, box


def build_all(onoff_dir, cache_dir, out_dir):
    loaded = {}
    for s in ALL_SEASONS:
        data = load_season(s, onoff_dir, cache_dir)
        if data is None:
            print(f'{s}: on/off or player_games missing, skipped')
        else:
            loaded[s] = data
    if not loaded:
        print('no seasons built')
        return 1
    seasons = sorted(loaded)
    t = time.time()
    # The season being played never enters its own weights: they would move with every round.
    learned_from = [s for s in seasons if s in COMPLETED_SEASONS]
    box_model = impact.fit_box_model([loaded[s] for s in learned_from])
    if box_model is None:
        print('no completed season to learn box weights from: ratings use teams and stints only')
    else:
        print(f'box weights learned from {len(learned_from)} seasons [{time.time() - t:.0f}s]')
    singles, metas = {}, {}
    for s in seasons:
        t = time.time()
        singles[s], info = impact.fit_rapm(*loaded[s], box_model)
        metas[s] = player_meta(loaded[s][1], loaded[s][1].attrs.get('onoff_names'))
        print(f"{s}: {info['n_stints']} stints, {info['n_players']} players [{time.time() - t:.0f}s]")
    gp_max = _gp_max(loaded[CURRENT_SEASON][1]) if CURRENT_SEASON in loaded else 38
    constants = compute_constants(singles, metas, [loaded[s][1] for s in seasons], gp_max, box_model)
    if not np.isfinite(constants['points_per_win']):
        print('points per win could not be fitted')
        return 1
    print(f"replacement {constants['replacement']} ({constants['replacement_source']}, measured "
          f"{constants['replacement_measured']}), points per win {constants['points_per_win']} "
          f"(R2 {constants['ppw_r2']}, n {constants['ppw_n']})")
    os.makedirs(out_dir, exist_ok=True)
    wins_by_season = {}
    for s in seasons:
        t = time.time()
        wseasons = [y for y in range(window_for(s)[0], s + 1) if y in loaded]
        if wseasons == [s]:
            window_df = singles[s]
        else:
            window_df, _ = impact.fit_rapm(*_pool(loaded, wseasons), box_model)
        rows = season_rows(s, singles[s], window_df, {y: wins_by_season[y] for y in wseasons if y != s},
                           loaded[s][1], constants, loaded[s][1].attrs.get('onoff_names'))
        wins_by_season[s] = {r['code']: r['wins'] for r in rows}
        write_if_changed(os.path.join(out_dir, f'{s}.json'), _payload(s, [wseasons[0], s], rows))
        print(f'{s}: {len(rows)} rows, window {wseasons[0]}-{s} [{time.time() - t:.0f}s]')
    _write_index(out_dir, constants)
    return 0


def build_current(onoff_dir, cache_dir, out_dir, constants):
    s = CURRENT_SEASON
    cur = load_season(s, onoff_dir, cache_dir)
    if not cur[0]:
        print(f'{s}: no stints, nothing to build')
        return 0
    loaded = {s: cur}
    gp_max = _gp_max(cur[1])
    constants = {**constants, 'current_season': s, 'min_poss_current': min_poss_current(gp_max),
                 'min_poss_last': MIN_POSS_LAST, 'min_poss_last_current': min_poss_last_current(gp_max)}
    wseasons = [s]
    past_wins = {}
    for y in range(window_for(s)[0], s):
        path = os.path.join(out_dir, f'{y}.json')
        data = load_season(y, onoff_dir, cache_dir)
        if data is None or not os.path.exists(path):
            continue
        with open(path, encoding='utf-8') as f:
            past_wins[y] = {r['code']: r['wins'] for r in json.load(f)['rows']}
        loaded[y] = data
        wseasons.append(y)
    wseasons.sort()
    box_model = constants['box_model']
    single_df, _ = impact.fit_rapm(*cur, box_model)
    window_df = single_df if wseasons == [s] else impact.fit_rapm(*_pool(loaded, wseasons), box_model)[0]
    rows = season_rows(s, single_df, window_df, past_wins, cur[1], constants, cur[1].attrs.get('onoff_names'))
    write_if_changed(os.path.join(out_dir, f'{s}.json'), _payload(s, [wseasons[0], s], rows))
    print(f'{s}: {len(rows)} rows, window {wseasons[0]}-{s}')
    _write_index(out_dir, constants)
    return 0


def stored_constants(out_dir=OUT_DIR):
    """constants from index.json, or None when it is missing or was built with other features or settings."""
    try:
        with open(os.path.join(out_dir, 'index.json'), encoding='utf-8') as f:
            constants = json.load(f)['constants']
    except (OSError, ValueError, KeyError):
        return None
    model = constants.get('box_model') or {}
    same = all(constants.get(k) == v for k, v in impact.SETTINGS.items())
    return constants if same and model.get('features') == impact.FEATURES else None


def main(argv=None, onoff_dir=ONOFF_DIR, cache_dir=CACHE_DIR, out_dir=OUT_DIR):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--all', action='store_true', help='rebuild every season and recompute constants')
    args = parser.parse_args(argv)
    started = time.time()
    if args.all:
        code = build_all(onoff_dir, cache_dir, out_dir)
    elif load_season(CURRENT_SEASON, onoff_dir, cache_dir) is None:
        print(f'{CURRENT_SEASON}: on/off or player_games missing, nothing to build')
        return 0
    else:
        constants = stored_constants(out_dir)
        if constants is None:
            print('no index.json with a box model, computing constants for every season')
            code = build_all(onoff_dir, cache_dir, out_dir)
        else:
            code = build_current(onoff_dir, cache_dir, out_dir, constants)
    print(f'total runtime {time.time() - started:.0f}s')
    return code


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
