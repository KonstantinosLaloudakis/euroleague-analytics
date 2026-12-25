"""How Possessions Start: what a steal, a rebound, a basket or a timeout is worth, for the league and each team.

Pure helpers (no file I/O); build_possession_starts.py writes docs/data/possession_starts/ with them. Possessions come
from possessions.py. The shapes of the files are in superpowers/specs/2026-12-25-possession-starts-design.md.

Worth (points, seconds, shot value, how often) is counted as on the Timeouts page, `counted_possessions`; the margin
takes every possession, so that a team's parts add up to its point difference. Annulled games are left out.
"""
from collections import Counter

import numpy as np

import possessions
from big_moments import _is_minute_only
from clubs import is_void
from shot_timing import BREAK_S, MIN_TIMED, ZONES
from timeouts import row_clock

STARTS = ['steal', 'turnover', 'rebound', 'score', 'timeout', 'other']
MISS_ZONES = ZONES + ['ft']
MIN_HALF = 20       # possessions of a start a team needs in each half of its games for the stability check


def start_of(q):
    """A possession after its own team's timeout is a timeout start, whatever came before it."""
    return 'timeout' if q['ato'] else q['start']


def _text(v):
    return v.strip() if isinstance(v, str) else ''


# ── One game ─────────────────────────────────────────────────────────────────

def game(g, gc, score, gt=None, shots=None, formula=None):
    """One prepared game as {gc, score {team: points}, timed, formula, rows}, a row per possession.

    gt = garbage-time flag per row; shots = {(NUMBEROFPLAY, PLAYTYPE, player code): (xPTS, zone)} or None; formula =
    the estimated possessions of each team, or None. A row has team, start, pts, counted, sec (seconds to the first
    shot), x (its xPTS), miss (rebound starts: where the missed shot was taken) and second."""
    types = [_text(v) for v in g['PLAYTYPE']]
    players = [_text(v).lstrip('P') for v in g['PLAYER_ID']]
    ids = g['NUMBEROFPLAY'].tolist()
    _, rems = row_clock(g)
    timed = not _is_minute_only(g['MARKERTIME'].to_numpy())
    counted = {q['row'] for q in possessions.counted_possessions(g, gt)}

    def shot(row):
        return None if shots is None or row is None else shots.get((ids[row], types[row], players[row]))

    rows = []
    for q in possessions.game_possessions(g):
        start = start_of(q)
        first, began = q['first_shot'], q['began']
        sec = None
        if timed and first is not None and began is not None and rems[began] >= rems[first]:
            sec = rems[began] - rems[first]
        miss = None
        if start == 'rebound' and q['missed'] is not None:
            if types[q['missed']] == 'FTA':
                miss = 'ft'
            elif shot(q['missed']) is not None:
                miss = shot(q['missed'])[1]
        value = shot(first)
        rows.append({'team': q['team'], 'start': start, 'pts': q['pts'], 'counted': q['row'] in counted, 'sec': sec,
                     'x': None if value is None else value[0], 'miss': miss, 'second': q['second']})
    return {'gc': gc, 'score': score, 'timed': timed, 'formula': formula, 'rows': rows}


def adds_up(g):
    """Do the possessions' points equal the final score?"""
    pts = Counter()
    for r in g['rows']:
        pts[r['team']] += r['pts']
    return set(pts) <= set(g['score']) and all(pts[t] == s for t, s in g['score'].items())


def _played(season, games):
    return [g for g in games if not is_void(season, *g['score'])]


def _timed(games):
    """Has the season real clocks?"""
    return sum(g['timed'] for g in games) >= MIN_TIMED * len(games)


def _counted(games):
    return [r for g in games for r in g['rows'] if r['counted']]


# ── One season ───────────────────────────────────────────────────────────────

def _median(hist):
    """Median of a {value: count} histogram, None when empty; a whole number stays an int."""
    if not hist:
        return None
    values = sorted(hist)
    upto = np.cumsum([hist[v] for v in values])
    n = int(upto[-1])
    mid = sum(values[int(np.searchsorted(upto, k, side='right'))] for k in ((n - 1) // 2, n // 2)) / 2
    return int(mid) if mid == int(mid) else mid


def _share(k, n):
    return round(k / n, 3) if n else None


def _league(rows, timed):
    out = {}
    for start in STARTS:
        mine = [r for r in rows if r['start'] == start]
        xs = [r['x'] for r in mine if r['x'] is not None]
        out[start] = {'n': len(mine), 'pts': sum(r['pts'] for r in mine),
                      'sec': _median(Counter(r['sec'] for r in mine if r['sec'] is not None)) if timed else None,
                      'x': round(float(np.mean(xs)), 3) if xs else None}
    return out


def _quick_counts(rows):
    """{zone: [timed first shots, of them within BREAK_S of the rebound]}."""
    out = {}
    for r in rows:
        if r['miss'] is not None and r['sec'] is not None:
            c = out.setdefault(r['miss'], [0, 0])
            c[0] += 1
            c[1] += r['sec'] <= BREAK_S
    return out


def _misses(rows, timed, has_shots):
    """{zone: n, pts, quick (share of the timed first shots taken within BREAK_S), timed (how many are timed)}. The
    share has six decimals, so that round(quick * timed) gives the count back."""
    quick = _quick_counts(rows) if timed else {}
    out = {}
    for zone in (MISS_ZONES if has_shots else ['ft']):
        mine = [r for r in rows if r['miss'] == zone]
        n, k = quick.get(zone, (0, 0))
        out[zone] = {'n': len(mine), 'pts': sum(r['pts'] for r in mine), 'quick': round(k / n, 6) if n else None,
                     'timed': n}
    return out


def _teams(games):
    out = {}

    def blank():
        return {s: [0, 0] for s in STARTS}

    for g in games:
        a, b = sorted(g['score'])
        other = {a: b, b: a}
        whole = adds_up(g)
        for t in other:
            out.setdefault(t, {'g': 0, 'off': blank(), 'def': blank(), 'margin': blank()})['g'] += whole   # margin's games
        for r in g['rows']:
            t = r['team']
            if t not in other:
                continue
            if r['counted']:
                for side in (out[t]['off'], out[other[t]]['def']):
                    side[r['start']][0] += 1
                    side[r['start']][1] += r['pts']
            if whole:
                out[t]['margin'][r['start']][0] += r['pts']
                out[other[t]]['margin'][r['start']][1] += r['pts']
    return {t: out[t] for t in sorted(out)}


def season_file(season, games, has_shots):
    """{S}.json from the season's `game`s."""
    games = _played(season, games)
    timed = _timed(games)
    rows = _counted(games)
    second = [r['second'] for r in rows if r['second'] is not None]
    return {'season': season, 'games': len(games), 'timed': timed, 'league': _league(rows, timed),
            'second': {'n': len(second), 'pts': sum(second)}, 'misses': _misses(rows, timed, has_shots),
            'teams': _teams(games)}


# ── What needs every season's possessions ────────────────────────────────────

def halves(season, games):
    """[(first half, second half)] per team, its games taken in the order given: each half {'all': [possessions,
    points], start: [possessions, points]} over the counted possessions."""
    by_team = {}
    for g in _played(season, games):
        for t in sorted(g['score']):
            by_team.setdefault(t, []).append([r for r in g['rows'] if r['team'] == t and r['counted']])
    out = []
    for team_games in by_team.values():
        mid = len(team_games) // 2
        pair = []
        for half in (team_games[:mid], team_games[mid:]):
            sums = {}
            for rows in half:
                for r in rows:
                    for key in ('all', r['start']):
                        c = sums.setdefault(key, [0, 0])
                        c[0] += 1
                        c[1] += r['pts']
            pair.append(sums)
        out.append(tuple(pair))
    return out


def season_numbers(season, games, finished):
    """One season's part of the fixed numbers, which only a run over every season gives and only finished seasons
    enter: seconds per start (timed seasons), the halves of each team-season and [sum, games] of counted over estimated
    possessions."""
    played = _played(season, games)
    sec = {}
    if finished and _timed(played):
        for r in _counted(played):
            if r['sec'] is not None:
                sec.setdefault(r['start'], Counter())[r['sec']] += 1
    ratios = [len(g['rows']) / (2 * g['formula']) for g in played if g['formula']] if finished else []
    return {'season': season, 'finished': finished, 'sec': sec, 'halves': halves(season, games) if finished else [],
            'gap': [sum(ratios), len(ratios)]}


def _r_value(pairs):
    """Correlation of (first half, second half) pairs, None with under 3 pairs or nothing to tell apart."""
    if len(pairs) < 3:
        return None
    x, y = np.array(pairs, dtype=float).T
    if np.ptp(x) < 1e-9 or np.ptp(y) < 1e-9:
        return None
    return round(float(np.corrcoef(x, y)[0, 1]), 3) + 0.0


def stability(team_seasons):
    """{often: {start: r}, worth: {start: r}} between the halves of the team-seasons: the share of possessions with the
    start, and points per possession after it less the team's average. Team-seasons with MIN_HALF possessions of that
    start in each half."""
    often, worth = {}, {}
    for start in STARTS:
        shares, values = [], []
        for pair in team_seasons:
            if all(half.get(start, [0])[0] >= MIN_HALF for half in pair):
                shares.append([half[start][0] / half['all'][0] for half in pair])
                values.append([half[start][1] / half[start][0] - half['all'][1] / half['all'][0] for half in pair])
        often[start], worth[start] = _r_value(shares), _r_value(values)
    return {'often': often, 'worth': worth}


def fixed_numbers(parts):
    """The numbers of the index that the default run keeps, from the `season_numbers` of every season."""
    sec = {}
    for p in parts:
        for start, hist in p['sec'].items():
            sec.setdefault(start, Counter()).update(hist)
    total, games = (sum(p['gap'][i] for p in parts) for i in (0, 1))
    return {'through': max((p['season'] for p in parts if p['finished']), default=None),
            'sec': {s: _median(sec.get(s)) for s in STARTS},
            'stability': stability([pair for p in parts for pair in p['halves']]),
            'gap': round(total / games, 4) if games else None}


def fixed_from(index):
    """The `fixed_numbers` an index file holds."""
    a = index['all']
    return {'through': a['through'], 'sec': {s: a['league'][s]['sec'] for s in STARTS},
            'stability': index['stability'], 'gap': index['gap']}


# ── The index ────────────────────────────────────────────────────────────────

def _quick_row(f, cell):
    """A season's [quick, timed] first shots after a missed zone; quick is None when it has no real clocks."""
    return [round((cell['quick'] or 0) * cell['timed']) if f['timed'] else None, cell['timed']]


def index_file(files, open_, fixed):
    """index.json from the season files and the fixed numbers. `open_` = the latest season is still being played. The
    shot value of all seasons is the mean of the seasons' values, weighted by their possessions. A season row's misses
    are [possessions, points, quick first shots, timed first shots]."""
    files = sorted(files, key=lambda f: f['season'])
    league = {}
    for start in STARTS:
        cells = [f['league'][start] for f in files]
        valued = [c for c in cells if c['x'] is not None]
        weight = sum(c['n'] for c in valued)
        league[start] = {'n': sum(c['n'] for c in cells), 'pts': sum(c['pts'] for c in cells),
                         'sec': fixed['sec'].get(start),
                         'x': round(sum(c['x'] * c['n'] for c in valued) / weight, 3) if weight else None}
    misses = {}
    for zone in MISS_ZONES:
        cells = [(f, f['misses'][zone]) for f in files if zone in f['misses']]
        if cells:
            quick = [_quick_row(f, c) for f, c in cells if f['timed']]
            misses[zone] = {'n': sum(c['n'] for _, c in cells), 'pts': sum(c['pts'] for _, c in cells),
                            'quick': _share(sum(k for k, _ in quick), sum(n for _, n in quick))}
    return {'starts': STARTS, 'season': files[-1]['season'], 'open': open_,
            'seasons': [{'s': f['season'],
                         'league': {s: [f['league'][s]['n'], f['league'][s]['pts']] for s in STARTS},
                         'misses': {z: [c['n'], c['pts'], *_quick_row(f, c)] for z, c in f['misses'].items()}}
                        for f in files],
            'all': {'league': league, 'second': {k: sum(f['second'][k] for f in files) for k in ('n', 'pts')},
                    'misses': misses, 'games': sum(f['games'] for f in files), 'through': fixed['through']},
            'stability': fixed['stability'], 'gap': fixed['gap']}
