"""Timeouts: run decision points, season summaries and the all-seasons index (pure helpers).

A decision point is a scoring play that leaves a run at RUN_MIN points or more. Each one is judged
with and without a timeout by the victim; see superpowers/specs/2026-12-20-timeouts-design.md.
"""
from collections import Counter

import numpy as np
import pandas as pd

import coaches
from lineup_utils import _clock_step

RUN_MIN = 8
WINDOW = 120            # seconds of game clock for the net-points outcome
MIN_LEFT = 120          # decision points with less than this left in the period are excluded
Q4_END = 180            # ... and the last this-many seconds of the 4th quarter
BUCKETS = ['8-9', '10-11', '12-13', '14+']
PRIOR_K = 30
COACH_FIRST_SEASON = coaches.COACH_FIRST_SEASON


def bucket(run):
    if run >= 14:
        return '14+'
    if run >= 12:
        return '12-13'
    if run >= 10:
        return '10-11'
    return '8-9'


def prepare_game(game_df):
    """One game in event order with POINTS_A/POINTS_B as forward-filled numbers (the side that has not
    scored yet reads 0)."""
    g = game_df.sort_values('NUMBEROFPLAY', kind='mergesort').copy() if 'NUMBEROFPLAY' in game_df else game_df.copy()
    for col in ('POINTS_A', 'POINTS_B'):
        g[col] = pd.to_numeric(g[col], errors='coerce')
    for col, other in (('POINTS_A', 'POINTS_B'), ('POINTS_B', 'POINTS_A')):
        seen = g[col].notna().cummax()
        g.loc[g[other].notna() & g[col].isna() & ~seen, col] = 0
    g['POINTS_A'] = g['POINTS_A'].ffill().fillna(0)
    g['POINTS_B'] = g['POINTS_B'].ffill().fillna(0)
    return g


def _deltas(g):
    pa = g['POINTS_A'].to_numpy(dtype=float)
    pb = g['POINTS_B'].to_numpy(dtype=float)
    da = np.diff(pa, prepend=0.0)
    db = np.diff(pb, prepend=0.0)
    return np.where(da > 0, da, 0).astype(int), np.where(db > 0, db, 0).astype(int)


def detect_teams(game_df):
    """(code of team A, code of team B) from the scoring rows, or None when either cannot be found."""
    g = prepare_game(game_df)
    da, db = _deltas(g)
    codes = g['CODETEAM'].to_numpy()

    def top(mask):
        c = Counter(str(x).strip() for x in codes[mask] if isinstance(x, str) and x.strip())
        return c.most_common(1)[0][0] if c else None
    a, b = top(da > 0), top(db > 0)
    if not a or not b or a == b:
        return None
    return a, b


def decision_points(game_df, gt=None):
    """Counted decision points of one game (rows in file order, `gt` = garbage flag per row)."""
    teams = detect_teams(game_df)
    if teams is None:
        return []
    team_a, team_b = teams
    g = prepare_game(game_df)
    n = len(g)
    da, db = _deltas(g)
    ptype = [str(t).strip() for t in g['PLAYTYPE'].fillna('').to_numpy()]
    codes = [str(c).strip() if isinstance(c, str) else '' for c in g['CODETEAM'].to_numpy()]
    periods, markers = g['PERIOD'].to_numpy(), g['MARKERTIME'].to_numpy()
    state = (None, None, 0)
    per, rem, clk = [0] * n, [0] * n, [0] * n
    for i in range(n):
        state = _clock_step(state, periods[i], markers[i])
        per[i], rem[i], clk[i] = state[0] or 0, state[1] if state[1] is not None else 0, state[2]
    scoring = [i for i in range(n) if da[i] or db[i]]
    out = []
    run_team, run_pts, run_id = None, 0, 0
    for k, i in enumerate(scoring):
        if da[i] and db[i]:
            run_team, run_pts = None, 0
            continue
        scorer, pts = (team_a, da[i]) if da[i] else (team_b, db[i])
        if scorer == run_team:
            run_pts += pts
        else:
            run_team, run_pts = scorer, pts
            run_id += 1
        if run_pts < RUN_MIN:
            continue
        if rem[i] < MIN_LEFT or per[i] >= 5 or (per[i] == 4 and rem[i] <= Q4_END):
            continue
        if gt is not None and bool(gt[i]):
            continue
        victim = team_b if scorer == team_a else team_a
        nxt = scoring[k + 1] if k + 1 < len(scoring) else n
        called = any(ptype[j] == 'TOUT' and codes[j] == victim for j in range(i + 1, nxt))
        stop = False
        if k + 1 < len(scoring):
            j = scoring[k + 1]
            stop = bool(da[j] if victim == team_a else db[j]) and not (da[j] and db[j])
        net = 0
        for j in scoring[k + 1:]:
            if per[j] != per[i] or clk[j] - clk[i] > WINDOW:
                break
            vic, run = (da[j], db[j]) if victim == team_a else (db[j], da[j])
            net += int(vic) - int(run)
        out.append({'victim': victim, 'runner': scorer, 'run': int(run_pts), 'bucket': bucket(run_pts),
                    'to': bool(called), 'stop': stop, 'net': int(net), 'run_id': run_id})
    return out


def _blank_row(team, key, name):
    return {'team': team, 'coach': key, 'name': name, 'games': 0, '_runs': set(), 'runs_to': 0, 'trig_sum': 0,
            'to_n': [0] * len(BUCKETS), 'to_stop': 0, 'to_net': 0, 'no_n': 0, 'no_stop': 0, 'no_net': 0}


def season_summary(season, games, coach_games, approx, keys=None, names=None):
    """Per-team-coach rows and the league sums of one season.

    games = [(gamecode, decision points)]; coach_games = coaches.load_season shape (a, b, ca, cb); a game
    absent from it takes its teams from the points and has no coach.
    `keys`/`names` (coaches.key_map / display_names over every season) keep keys consistent across seasons."""
    raws = [r for cg in coach_games.values() for r in (cg.get('ca'), cg.get('cb')) if r]
    keys = keys if keys is not None else coaches.key_map(raws)
    names = names if names is not None else coaches.display_names(raws, keys)
    league = {b: {'to': [0, 0, 0], 'no': [0, 0, 0]} for b in BUCKETS}
    rows = {}
    for gc, points in games:
        cg = coach_games.get(gc)
        teams = []
        if cg:
            teams = [t for t in (cg.get('a'), cg.get('b')) if t]
        for p in points:
            for t in (p['victim'], p['runner']):
                if t not in teams:
                    teams.append(t)
        tkeys = {}
        for t in teams:
            raw = coaches.coach_for(cg, t) if cg else None
            key = keys.get(coaches._norm(raw)) if raw else None
            tkeys[t] = key
            row = rows.setdefault((t, key), _blank_row(t, key, names.get(key) if key else None))
            row['games'] += 1
        seen_to = set()
        for p in points:
            row = rows[(p['victim'], tkeys[p['victim']])]
            row['_runs'].add((gc, p['run_id']))
            idx = BUCKETS.index(p['bucket'])
            side = 'to' if p['to'] else 'no'
            lg = league[p['bucket']][side]
            lg[0] += 1
            lg[1] += int(p['stop'])
            lg[2] += p['net']
            if p['to']:
                row['to_n'][idx] += 1
                row['to_stop'] += int(p['stop'])
                row['to_net'] += p['net']
                if (gc, p['run_id']) not in seen_to:
                    seen_to.add((gc, p['run_id']))
                    row['runs_to'] += 1
                    row['trig_sum'] += p['run']
            else:
                row['no_n'] += 1
                row['no_stop'] += int(p['stop'])
                row['no_net'] += p['net']
    out = []
    for (t, key), row in sorted(rows.items(), key=lambda kv: (kv[0][0], kv[0][1] is None, kv[0][1] or '')):
        row = dict(row)
        row['runs'] = len(row.pop('_runs'))
        out.append({k: row[k] for k in ('team', 'coach', 'name', 'games', 'runs', 'runs_to', 'trig_sum', 'to_n',
                                        'to_stop', 'to_net', 'no_n', 'no_stop', 'no_net')})
    return {'season': season, 'approx': bool(approx), 'league': league, 'rows': out}


def _rate(num, den, nd):
    return round(num / den, nd) if den else None


def index_payload(season_files):
    """The all-seasons index from season payloads (each `season_summary` output)."""
    files = sorted(season_files, key=lambda f: -f['season'])
    league_all = {b: {'to': [0, 0, 0], 'no': [0, 0, 0]} for b in BUCKETS}
    trend, coach = [], {}
    for f in files:
        tn = ts = tt = nn = ns = nt = 0
        for b in BUCKETS:
            for side in ('to', 'no'):
                v = f['league'][b][side]
                for i in range(3):
                    league_all[b][side][i] += v[i]
            t, n = f['league'][b]['to'], f['league'][b]['no']
            tn, ts, tt, nn, ns, nt = tn + t[0], ts + t[1], tt + t[2], nn + n[0], ns + n[1], nt + n[2]
        trend.append({'season': f['season'], 'n': tn + nn, 'to_n': tn, 'to_share': _rate(tn, tn + nn, 4),
                      'to_stop': _rate(ts, tn, 4), 'no_stop': _rate(ns, nn, 4),
                      'to_net': _rate(tt, tn, 3), 'no_net': _rate(nt, nn, 3)})
        if f['season'] < COACH_FIRST_SEASON:
            continue
        for r in f['rows']:
            if not r['coach']:
                continue
            c = coach.setdefault(r['coach'], {
                'coach': r['coach'], 'name': r['name'], 'teams': [], 'seasons': [], 'games': 0, 'runs': 0,
                'runs_to': 0, 'trig_sum': 0, 'to_n': [0] * len(BUCKETS), 'to_stop': 0, 'to_net': 0,
                'no_n': 0, 'no_stop': 0, 'no_net': 0})
            if r['team'] not in c['teams']:
                c['teams'].append(r['team'])
            if f['season'] not in c['seasons']:
                c['seasons'].append(f['season'])
            for k in ('games', 'runs', 'runs_to', 'trig_sum', 'to_stop', 'to_net', 'no_n', 'no_stop', 'no_net'):
                c[k] += r[k]
            c['to_n'] = [x + y for x, y in zip(c['to_n'], r['to_n'])]
    for c in coach.values():
        c['seasons'].sort()
        c['teams'].sort()
    coach_list = sorted(coach.values(), key=lambda c: (-c['runs'], c['name'] or ''))
    return {'seasons': [f['season'] for f in files],
            'constants': {'run_min': RUN_MIN, 'window': WINDOW, 'buckets': BUCKETS, 'prior_k': PRIOR_K,
                          'coach_first_season': COACH_FIRST_SEASON},
            'league_all': league_all, 'trend': trend, 'coaches': coach_list}
