"""Coaching decisions (Coaches page): early foul trouble, two-for-one and fouling when up three.

Pure helpers (no file I/O); build_coach_decisions.py reads and writes. Rows are taken in play order, and games with
minute-only clocks are left out of everything.
Design: superpowers/specs/2026-12-26-coaching-decisions-design.md.
"""
import re

import numpy as np

import play_codes
import shot_quality
from big_moments import _is_minute_only
from onoff import player_code
from possessions import SHOTS, game_possessions
from timeouts import FT_TYPES, detect_teams, prepare_game, row_clock
from wp_model_utils import seconds_elapsed

FIRST = 2011            # the first season whose play-by-play clock shows seconds
MIN_CASES = 25          # a coach is listed from this many early second fouls
REPEAT_CASES = 15       # `check`: odd against even seasons, this many in both
RESTED = 60             # taken off within this many seconds of the foul
FOULED_OUT = 5
TFO = (32, 43)          # two-for-one: the possession starts with this many seconds left in quarters 1-3
TFO_EARLY = 28          # ... and is early when the first shot, free throw or turnover has this many or more
ORDINARY = (90, 420)    # the comparison: possessions of ordinary minutes
OVER = 4                # ... valued over themselves and the next three
UP3 = (4, 24)           # fouling when up three: the trailing side gets the ball with this many seconds left
UP3_FOULS = {'CM', 'CMU', 'CMU_FL', 'CMU_DI', 'CMD'}
BETWEEN_FT = {'', 'AS', 'IN', 'OUT', 'TOUT', 'TOUT_TV', 'CCH'}     # rows that can sit between two free throws of a foul
YEARS = 4               # `three.years`: the first and the last this many seasons with cases
Z = 1.96
HALF, GAME = 1200, 2400


# ── One game ─────────────────────────────────────────────────────────────────

def _strings(g, column):
    return [str(v).strip() if isinstance(v, str) else '' for v in g[column].to_numpy()]


def _early_fouls(g, per, rem, margin, kinds, rotation):
    """(cases [home, t, rested, fouls, net], [first fouls of starters in quarter 1, taken off]).

    A case is a starter on court getting his second personal foul in the first quarter. net = his team's margin at
    half-time less its margin RESTED seconds after the foul."""
    players = {p['code']: p for p in rotation['players'] if p.get('code')}
    elapsed = np.array([seconds_elapsed(p, r) for p, r in zip(per, rem)])   # each row by its own clock
    running = np.maximum.accumulate(elapsed)        # for "the score at a time": a misstamped row is not later
    half = np.flatnonzero(np.asarray(per) <= 2)
    half = margin[half[-1]] if len(half) else 0
    info, ids = _strings(g, 'PLAYINFO'), g['PLAYER_ID'].to_numpy()
    fouls, found, one = {}, [], [0, 0]
    for i, kind in enumerate(kinds):
        if kind not in play_codes.FOULS and kind != 'OF':
            continue
        code, count = player_code(ids[i]), re.search(r'\((\d+)\)', info[i])
        if code not in players or not count:
            continue
        n = int(count.group(1))
        seen = fouls.setdefault(code, set())
        new = n not in seen
        seen.add(n)
        player = players[code]
        if not new or n not in (1, 2) or per[i] != 1 or not player['st']:
            continue
        t = int(elapsed[i])
        ends = [iv[1] for iv in player['iv'] if iv[0] <= t <= iv[1]]
        if not ends:
            continue                                # not on court
        rested = int(max(ends) - t <= RESTED)
        if n == 1:
            one[0] += 1
            one[1] += rested
            continue
        home = int(player['t'] == 'a')
        later = np.searchsorted(running, t + RESTED, side='right') - 1
        found.append((code, home, t, rested, int((half - margin[later]) * (1 if home else -1))))
    # with each case his fouls at the end of the game
    return [[home, t, rested, max(fouls[code]), net] for code, home, t, rested, net in found], one


def _add(rows, key, at, value, width):
    row = rows.setdefault(str(key), [0] * width)
    row[at] += 1
    row[at + 1] += value
    row[at + 2] += value * value


def _add_sums(into, two):
    """Adds the two-for-one sums `two` ({win, ctl}) to `into`."""
    for part, rows in two.items():
        for key, row in rows.items():
            have = into[part].setdefault(key, [0] * len(row))
            into[part][key] = [a + b for a, b in zip(have, row)]


def _two_for_one(possessions, per, rem, margin, side):
    """{win: {start second: [n, sum, squares of the early ones, the same of the later]},
    ctl: {seconds to the first event: [n, sum, squares]}} of quarters 1-3."""
    win, ctl = {}, {}
    last = {p: i for i, p in enumerate(per)}
    for k, p in enumerate(possessions):
        began, row = p['began'], p['row']
        if began is None or per[row] > 3:
            continue
        start = rem[began]
        if TFO[0] <= start <= TFO[1]:
            end = last[per[row]]
            _add(win, start, 0 if rem[row] >= TFO_EARLY else 3, int(side[p['team']] * (margin[end] - margin[began])), 6)
        elif ORDINARY[0] <= start <= ORDINARY[1]:
            after = possessions[k + OVER]['row'] if k + OVER < len(possessions) else None
            end = after - 1 if after is not None and per[after] == per[row] else last[per[row]]
            _add(ctl, start - rem[row], 0, int(side[p['team']] * (margin[end] - margin[began])), 3)
    return {'win': win, 'ctl': ctl}


def _free_throws(i, team, kinds, codes):
    """How many free throws `team` takes from row `i` on for one foul (another foul starts a new count)."""
    shots = 1
    for j in range(i + 1, len(kinds)):
        if codes[j] == team and kinds[j] in FT_TYPES:
            shots += 1
        elif kinds[j] not in BETWEEN_FT and not (kinds[j] == 'O' and codes[j] == team):
            break
    return shots


def _fouled(begin, stop, leader, trailing, at, kinds, codes):
    """Whether the leader fouled between rows `begin` and `stop` before the trailing side's shot or turnover, and not
    on a three (which gives three free throws). The last foul before those three is theirs; a foul before that one
    (without free throws) wins over it: the leader did foul first. `at` = (period, seconds left) per row."""
    def by_leader(i):
        return codes[i] == leader and kinds[i] in UP3_FOULS

    foul = False
    for i in range(begin + 1, stop):
        if codes[i] == trailing and (kinds[i] in SHOTS or kinds[i] == 'TO'):
            break
        foul = foul or by_leader(i)
        if codes[i] == trailing and kinds[i] in FT_TYPES:
            # the free throws' foul can be written after them, or before the row that gave the ball
            if _free_throws(i, trailing, kinds, codes) >= 3:
                return sum(map(by_leader, range(begin + 1, i))) > 1
            return foul or any(by_leader(k) and at[k] == at[i] for k in range(len(kinds)))
    return foul


def _up_three(possessions, per, rem, margin, side, kinds, codes):
    """[[fouled, the leader won]] of the possessions that start exactly three behind, late in quarter 4 or overtime."""
    out, at = [], list(zip(per, rem))
    for k, p in enumerate(possessions):
        began, row, team = p['began'], p['row'], p['team']
        if began is None or per[row] < 4 or not UP3[0] <= rem[began] <= UP3[1] or side[team] * margin[began] != -3:
            continue
        stop = possessions[k + 1]['row'] if k + 1 < len(possessions) else len(kinds)
        while per[stop - 1] != per[row]:
            stop -= 1
        leader = next(t for t in side if t != team)
        out.append([int(_fouled(began, stop, leader, team, at, kinds, codes)), int(side[leader] * margin[-1] > 0)])
    return out


def game_totals(game, rotation):
    """One game's cases and sums: {early: [[home, t, rested, fouls, net]] or None without a rotation file,
    one: [n, off], two: {win, ctl}, up3: [[fouled, won]]}; None for a game with a minute-only clock or without two
    teams. `game` = its play-by-play rows, `rotation` = its docs/data/rotations file."""
    if _is_minute_only(game['MARKERTIME'].to_numpy()):
        return None
    g = prepare_game(game).reset_index(drop=True)
    per, rem = row_clock(g)
    kinds, codes = _strings(g, 'PLAYTYPE'), _strings(g, 'CODETEAM')
    teams = detect_teams(g)
    if teams is None:
        return None
    side = dict(zip(teams, (1, -1)))        # the margin is the home side's (points A)
    margin = (g['POINTS_A'] - g['POINTS_B']).to_numpy(dtype=float)
    possessions = [p for p in game_possessions(g) if p['team'] in side]
    cases, one = (None, [0, 0]) if rotation is None else _early_fouls(g, per, rem, margin, kinds, rotation)
    return {'early': cases, 'one': one, 'two': _two_for_one(possessions, per, rem, margin, side),
            'up3': _up_three(possessions, per, rem, margin, side, kinds, codes)}


# ── A season ─────────────────────────────────────────────────────────────────

def season_totals(season, games):
    """The season's totals from (gamecode, play-by-play, rotation or None): {season, games = games with a clock in
    seconds, early_games = those with a rotation file, early: [[gc, home, t, rested, fouls, net]], one: [n, off],
    two: {win, ctl}, three: [[gc, fouled, won]]}."""
    out = {'season': season, 'games': 0, 'early_games': 0, 'early': [], 'one': [0, 0], 'two': {'win': {}, 'ctl': {}},
           'three': []}
    for gc, game, rotation in games:
        one = game_totals(game, rotation)
        if one is None:
            continue
        gc = int(gc)
        out['games'] += 1
        if one['early'] is not None:
            out['early_games'] += 1
            out['early'] += [[gc] + case for case in one['early']]
        out['one'] = [a + b for a, b in zip(out['one'], one['one'])]
        out['three'] += [[gc] + case for case in one['up3']]
        _add_sums(out['two'], one['two'])
    return out


# ── The file ─────────────────────────────────────────────────────────────────

def _round(x, places):
    return None if x is None else round(float(x), places) + 0.0


def _share(k, n, places=4):
    return _round(k / n, places) if n else None


def _mean_var(n, total, squares):
    """(mean, variance of the mean) from sums; None for what there are too few cases for."""
    if not n:
        return None, None
    mean = total / n
    return mean, (max(0.0, squares - n * mean * mean) / (n - 1) / n if n > 1 else None)


def two_for_one(sums, team_games):
    """{n, early = the share, per = chances a team and game, quick, later = points to the end of the quarter, gain =
    quick less later, less the same difference in ordinary minutes, pm}.

    A possession of ordinary minutes with its first event after s seconds counts as early with weight w(s) = the share
    of the window's possessions whose start second less TFO_EARLY is at least s, and as later with 1 - w(s)."""
    win = [[int(t), *row] for t, row in sorted(sums['win'].items())]
    early = [sum(r[i] for r in win) for i in (1, 2, 3)]
    late = [sum(r[i] for r in win) for i in (4, 5, 6)]
    n = early[0] + late[0]
    quick, quick_var = _mean_var(*early)
    later, later_var = _mean_var(*late)
    gain = pm = None
    ctl = np.array([[int(s), *row] for s, row in sorted(sums['ctl'].items())], dtype=float).reshape(-1, 4)
    if n and early[0] and late[0] and len(ctl):
        s, count, total, squares = ctl.T
        starts = np.array([r[0] - TFO_EARLY for r in win])
        cases = np.array([r[1] + r[4] for r in win])
        w = np.array([cases[starts >= x].sum() / n for x in s])
        w_early, w_late = (w * count).sum(), ((1 - w) * count).sum()
        if w_early > 1e-9 and w_late > 1e-9:
            mean_early, mean_late = (w * total).sum() / w_early, ((1 - w) * total).sum() / w_late
            gain = (quick - later) - (mean_early - mean_late)
            # each possession's influence on the ordinary difference is alpha * value - beta
            alpha = w / w_early - (1 - w) / w_late
            beta = w * mean_early / w_early - (1 - w) * mean_late / w_late
            ordinary = (alpha ** 2 * squares - 2 * alpha * beta * total + beta ** 2 * count).sum()
            if quick_var is not None and later_var is not None:
                pm = Z * np.sqrt(quick_var + later_var + max(0.0, ordinary))
    return {'n': n, 'early': _share(early[0], n), 'per': _share(n, team_games, 3), 'quick': _round(quick, 3),
            'later': _round(later, 3), 'gain': _round(gain, 3), 'pm': _round(pm, 3)}


def _rest_effect(cases):
    """(diff, pm) from [(net, rested, edge x share of the game left to half-time)]: least squares of net on
    [1, rested, edge], so the cases set how many points the edge is worth. diff = the coefficient of rested, pm = 1.96
    of its standard errors. None for what cannot be worked out. Without any edge the column is left out."""
    if not cases:
        return None, None
    net, rested, edge = np.array(cases, dtype=float).T
    columns = [np.ones(len(cases)), rested]
    if np.any(edge):
        columns.append(edge)
    x = np.column_stack(columns)
    if np.linalg.matrix_rank(x) < x.shape[1]:
        return None, None
    beta = np.linalg.lstsq(x, net, rcond=None)[0]
    spare = len(cases) - x.shape[1]
    if spare <= 0:
        return beta[1], None
    residual = net - x @ beta
    return beta[1], Z * np.sqrt(residual @ residual / spare * np.linalg.inv(x.T @ x)[1, 1])


def _early(totals, seasons, coach_of, edge_of):
    """The league's early-foul numbers and {coach: [cases, rested, expected, variance]}."""
    n = k = games = 0
    one = [0, 0]
    cases = []                              # (net, rested, edge x share of the game left to half-time)
    taken, out = [0, 0], [0, 0]             # by rested: cases, fouled out
    coaches = {}
    for season in seasons:
        t = totals[season]
        games += t['early_games']
        one = [a + b for a, b in zip(one, t['one'])]
        if not t['early']:
            continue
        share = sum(c[3] for c in t['early']) / len(t['early'])
        for gc, home, at, rested, fouls, net in t['early']:
            n += 1
            k += rested
            edge = edge_of(season, gc) * (1 if home else -1)
            cases.append((net, rested, edge * (HALF - at - RESTED) / GAME))
            taken[rested] += 1
            out[rested] += fouls >= FOULED_OUT
            coach = coach_of(season, gc, home)
            if coach:
                row = coaches.setdefault(coach, [0, 0, 0.0, 0.0])
                row[0] += 1
                row[1] += rested
                row[2] += share
                row[3] += share * (1 - share)
    diff, pm = _rest_effect(cases)
    league = {'n': n, 'share': _share(k, n), 'one': _share(one[1], one[0]), 'games': games,
              'rested': {'n': taken[1], 'out': _share(out[1], taken[1])},
              'stayed': {'n': taken[0], 'out': _share(out[0], taken[0])},
              'diff': _round(diff, 2), 'pm': _round(pm, 2)}
    return league, coaches


def _marked(coaches):
    """{coach: 1 rests more often or -1 less often} of the listed coaches whom luck does not explain."""
    rows = [{'code': c, 'pts': k, 'xpts': e, 'var': v} for c, (n, k, e, v) in sorted(coaches.items())
            if n >= MIN_CASES]
    shot_quality.mark_beyond(rows)
    return {r['code']: 1 if r['pts'] > r['xpts'] else -1 for r in rows if r.get('beyond')}


def _three(totals, seasons):
    cases = {s: totals[s]['three'] for s in seasons if totals[s]['three']}
    rows = [c for s in cases for c in cases[s]]
    years = []
    with_cases = sorted(cases)
    for part in (with_cases[:YEARS], with_cases[-YEARS:]):
        if part:
            n = sum(len(cases[s]) for s in part)
            years.append([part[0], part[-1], n, _share(sum(c[1] for s in part for c in cases[s]), n)])
    return {**{name: [sum(1 for c in rows if c[1] == f), sum(c[2] for c in rows if c[1] == f)]
               for name, f in (('foul', 1), ('none', 0))}, 'years': years}


def _numbers(totals, seasons, coach_of, edge_of):
    """(early, coaches, marks, two, three) over `seasons`."""
    early, coaches = _early(totals, seasons, coach_of, edge_of)
    sums = {'win': {}, 'ctl': {}}
    for season in seasons:
        _add_sums(sums, totals[season]['two'])
    two = two_for_one(sums, 2 * sum(totals[s]['games'] for s in seasons))
    return early, coaches, _marked(coaches), two, _three(totals, seasons)


def _repeat(totals, seasons, coach_of, edge_of):
    """[r, coaches]: each coach's share in odd seasons against even ones, with REPEAT_CASES+ in both."""
    halves = [_early(totals, [s for s in seasons if s % 2 == odd], coach_of, edge_of)[1] for odd in (0, 1)]
    both = [c for c in sorted(halves[0]) if all(h.get(c, [0])[0] >= REPEAT_CASES for h in halves)]
    x, y = (np.array([h[c][1] / h[c][0] for c in both]) for h in halves)
    if len(both) < 3 or np.ptp(x) < 1e-9 or np.ptp(y) < 1e-9:
        return [None, len(both)]
    return [_round(np.corrcoef(x, y)[0, 1], 2), len(both)]


def payload(totals, coach_of, edge_of, open_season=None):
    """coach_decisions.json. `totals` = {season: season_totals(...)}; `coach_of(season, gc, home)` = the coach's code
    or None; `edge_of(season, gc)` = the home side's expected margin; `open_season` = the unfinished one, left out of
    `check`."""
    seasons = sorted(totals)
    early, coaches, marks, two, three = _numbers(totals, seasons, coach_of, edge_of)
    done = [s for s in seasons if s != open_season]
    c_early, c_coaches, c_marks, c_two, c_three = _numbers(totals, done, coach_of, edge_of)
    sides = list(c_marks.values())
    rows = {}
    for code, (n, k, e, _) in sorted(coaches.items()):
        rows[code] = {'n': n, 'k': k, 'lg': _round(e / n, 4)}
        if code in marks:
            rows[code]['beyond'] = marks[code]
    return {'season': seasons[-1] if seasons else None, 'from': FIRST, 'min': MIN_CASES, 'early': early,
            'coaches': rows, 'two': two, 'three': three,
            'check': {'from': done[0] if done else None, 'to': done[-1] if done else None, 'early': c_early,
                      'two': c_two, 'three': c_three,
                      'listed': sum(1 for r in c_coaches.values() if r[0] >= MIN_CASES), 'marked': len(sides),
                      'more': sides.count(1), 'fewer': sides.count(-1),
                      'repeat': _repeat(totals, done, coach_of, edge_of)}}
