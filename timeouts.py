"""Timeouts: run decision points, season summaries and the all-seasons index (pure helpers).

A decision point is the end of a scoring trip (a basket with its and-one, or a trip of free throws) that leaves a
run at RUN_MIN points or more. Each one is judged with and without a timeout by the victim; see
superpowers/specs/2026-12-20-timeouts-design.md.
"""
from collections import Counter

import numpy as np
import pandas as pd

import coaches
from big_moments import _is_minute_only
from lineup_utils import _clock_step

RUN_MIN = 8
WINDOW = 120            # seconds of game clock for the net-points outcome
MIN_LEFT = 120          # decision points with less than this left in the period are excluded
Q4_END = 180            # ... and the last this-many seconds of the 4th quarter
BUCKETS = ['8-9', '10-11', '12-13', '14+']
PRIOR_K = 30
NO_PRIOR_K = 20         # a coach's own no-timeout mean per bucket is shrunk toward the league's with this weight
FT_TYPES = {'FTM', 'FTA'}
# Dead-ball rows that can sit between a basket and the scorer's free throws of the same trip: fouls, foul drawn,
# substitutions, timeouts, assists, coach's challenges.
TRIP_GAP = {'', 'AS', 'RV', 'CM', 'CMU', 'CMT', 'CMTI', 'CMD', 'C', 'B', 'F', 'IN', 'OUT', 'TOUT', 'TOUT_TV', 'CCH'}
# Live-ball rows by either team: after the trip, the first one ends the victim's timeout window (a later timeout
# comes after the victim has used a possession, so the point counts as no timeout). The victim's free throws too.
LIVE_BALL = {'2FGA', '2FGM', '3FGA', '3FGM', '2FGAB', '3FGAB', 'LAYUPATT', 'LAYUPMD', 'DUNK', 'TO', 'ST', 'O', 'D'}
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


def _trip_tail(i, team, ptype, codes, per, rem, minute_only):
    """Index of the last free throw by `team` that belongs to the same trip as scoring row `i` (the basket's
    and-one, the rest of a free-throw trip), or `i` when none follows. The scan crosses only dead-ball rows
    (TRIP_GAP, or the scorer's rebound of its own missed free throw) and needs the same clock unless the game's
    clocks are minute-only."""
    last = i
    for j in range(i + 1, len(ptype)):
        if ptype[j] in FT_TYPES and codes[j] == team:
            if not minute_only and (per[j] != per[i] or rem[j] != rem[i]):
                break
            last = j
        elif ptype[j] not in TRIP_GAP and not (ptype[j] == 'O' and codes[j] == team):
            break               # (the scorer's own rebound row after a missed free throw keeps the trip)
    return last


def decision_points(game_df, gt=None):
    """Counted decision points of one game (rows in file order, `gt` = garbage flag per row).

    A scoring trip (a basket and its and-one, or a trip of free throws) is one scoring play, judged from the
    trip's last row, with the run size after the whole trip. The victim's timeout counts from the trip's first row
    until the first live-ball row after the trip (LIVE_BALL, or a victim free throw) or the next score."""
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
    minute_only = _is_minute_only(markers)
    state = (None, None, 0)
    per, rem, clk = [0] * n, [0] * n, [0] * n
    for i in range(n):
        state = _clock_step(state, periods[i], markers[i])
        per[i], rem[i], clk[i] = state[0] or 0, state[1] if state[1] is not None else 0, state[2]
    scoring = [i for i in range(n) if da[i] or db[i]]
    out = []
    run_team, run_pts, run_id = None, 0, 0
    trip_first = None
    for k, i in enumerate(scoring):
        if da[i] and db[i]:
            run_team, run_pts, trip_first = None, 0, None
            continue
        scorer, pts = (team_a, da[i]) if da[i] else (team_b, db[i])
        if scorer == run_team:
            run_pts += pts
        else:
            run_team, run_pts = scorer, pts
            run_id += 1
            trip_first = None
        if trip_first is None:
            trip_first = i
        tail = _trip_tail(i, scorer, ptype, codes, per, rem, minute_only)
        nxt = scoring[k + 1] if k + 1 < len(scoring) else n
        if nxt <= tail and (da[nxt] if scorer == team_a else db[nxt]) and not (da[nxt] and db[nxt]):
            continue                    # mid-trip: the runner's own free throw comes next
        first, trip_first = trip_first, None
        if run_pts < RUN_MIN:
            continue
        if rem[tail] < MIN_LEFT or per[tail] >= 5 or (per[tail] == 4 and rem[tail] <= Q4_END):
            continue
        if gt is not None and bool(gt[tail]):
            continue
        victim = team_b if scorer == team_a else team_a
        called = False
        for j in range(first + 1, nxt):
            if ptype[j] == 'TOUT' and codes[j] == victim:
                called = True
                break
            if j > tail and (ptype[j] in LIVE_BALL or (ptype[j] in FT_TYPES and codes[j] == victim)):
                break           # the victim's timeout window closes at the first live-ball row after the trip
        stop = False
        if k + 1 < len(scoring):
            stop = bool(da[nxt] if victim == team_a else db[nxt]) and not (da[nxt] and db[nxt])
        net = 0
        for j in scoring[k + 1:]:
            if per[j] != per[tail] or clk[j] - clk[tail] > WINDOW:
                break
            vic, run = (da[j], db[j]) if victim == team_a else (db[j], da[j])
            net += int(vic) - int(run)
        out.append({'victim': victim, 'runner': scorer, 'run': int(run_pts), 'bucket': bucket(run_pts),
                    'to': bool(called), 'stop': stop, 'net': int(net), 'run_id': run_id})
    return out


def _blank_row(team, key, name):
    return {'team': team, 'coach': key, 'name': name, 'games': 0, '_runs': set(), 'runs_to': 0, 'trig_sum': 0,
            'to_n': [0] * len(BUCKETS), 'to_stop': 0, 'to_net': 0, 'no_n': 0, 'no_stop': 0, 'no_net': 0,
            'no_b': [[0, 0, 0] for _ in BUCKETS]}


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
                nb = row['no_b'][idx]
                nb[0] += 1
                nb[1] += int(p['stop'])
                nb[2] += p['net']
    out = []
    for (t, key), row in sorted(rows.items(), key=lambda kv: (kv[0][0], kv[0][1] is None, kv[0][1] or '')):
        row = dict(row)
        row['runs'] = len(row.pop('_runs'))
        out.append({k: row[k] for k in ('team', 'coach', 'name', 'games', 'runs', 'runs_to', 'trig_sum', 'to_n',
                                        'to_stop', 'to_net', 'no_n', 'no_stop', 'no_net', 'no_b')})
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
                'no_n': 0, 'no_stop': 0, 'no_net': 0, 'no_b': [[0, 0, 0] for _ in BUCKETS]})
            if r['team'] not in c['teams']:
                c['teams'].append(r['team'])
            if f['season'] not in c['seasons']:
                c['seasons'].append(f['season'])
            for k in ('games', 'runs', 'runs_to', 'trig_sum', 'to_stop', 'to_net', 'no_n', 'no_stop', 'no_net'):
                c[k] += r[k]
            c['to_n'] = [x + y for x, y in zip(c['to_n'], r['to_n'])]
            c['no_b'] = [[x + y for x, y in zip(cb, rb)] for cb, rb in zip(c['no_b'], r['no_b'])]
    for c in coach.values():
        c['seasons'].sort()
        c['teams'].sort()
    coach_list = sorted(coach.values(), key=lambda c: (-c['runs'], c['name'] or ''))
    return {'seasons': [f['season'] for f in files],
            'constants': {'run_min': RUN_MIN, 'window': WINDOW, 'buckets': BUCKETS, 'prior_k': PRIOR_K,
                          'no_prior_k': NO_PRIOR_K, 'coach_first_season': COACH_FIRST_SEASON},
            'league_all': league_all, 'trend': trend, 'coaches': coach_list}
