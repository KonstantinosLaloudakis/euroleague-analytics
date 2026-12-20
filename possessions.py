"""Possession segmentation and free-throw trips from one prepared game (pure helpers).

Input is a game frame already run through `timeouts.prepare_game` (rows in event order). PLAYTYPE and CODETEAM are
stripped here. `row` in every result is the positional index into that frame, so callers can look up the clock,
period and garbage-time flag of the possession's first offensive event or the trip's first free throw. Counting and
exclusions are left to the caller. Rules: superpowers/specs/2026-12-20-ato-icing-design.md.
"""
import pandas as pd

from big_moments import _is_minute_only
from timeouts import ATO_MIN_LEFT, FT_TYPES, TRIP_GAP, _is_late, row_clock

MAKE_POINTS = {'2FGM': 2, '3FGM': 3, 'LAYUPMD': 2, 'DUNK': 2}
SHOTS = {'2FGA', '2FGM', '3FGA', '3FGM', '2FGAB', '3FGAB', 'LAYUPATT', 'LAYUPMD', 'DUNK'}
OFFENSIVE = SHOTS | FT_TYPES | {'TO'}
# Rows that bound the window in which an opponent timeout counts as icing a trip.
BOUNDARY = OFFENSIVE | {'O', 'D', 'EP', 'BP'}


def _clean(g):
    ptype = [str(t).strip() if isinstance(t, str) else '' for t in g['PLAYTYPE'].to_numpy()]
    codes = [str(c).strip() if isinstance(c, str) else '' for c in g['CODETEAM'].to_numpy()]
    periods = g['PERIOD'].tolist() if 'PERIOD' in g else [1] * len(g)
    return ptype, codes, periods


def _ft_after(i, team, ptype, codes):
    """Index of the next free throw by `team` after row `i` reached across dead-ball rows only (plus the team's own
    rebound row of a missed free throw, as in `timeouts._trip_tail`), else None. Play order only: on minute-only
    clocks a same-clock check is unreliable."""
    for j in range(i + 1, len(ptype)):
        if ptype[j] in FT_TYPES and codes[j] == team:
            return j
        if ptype[j] not in TRIP_GAP and not (ptype[j] == 'O' and codes[j] == team):
            return None
    return None


def game_possessions(g):
    """Possessions of one prepared game as dicts {team, pts, ato, kind, row}, in order.

    kind = how the previous possession ended: 'dead' (made basket, made last free throw, turnover without a steal
    within two rows), 'live' (defensive rebound, turnover with a steal, or an unrecorded change of team), 'start'
    (first of a period). ato = a timeout by the possession's own team between the previous possession's end and
    its first offensive event."""
    ptype, codes, periods = _clean(g)
    n = len(ptype)
    out = []
    cur = None
    kind = 'start'
    touts = set()

    def close(next_kind):
        nonlocal cur, kind, touts
        if cur is not None:
            out.append(cur)
            cur = None
            kind = next_kind
            touts = set()

    for i in range(n):
        t, team = ptype[i], codes[i]
        if i and periods[i] != periods[i - 1]:
            close('start')
            kind, touts = 'start', set()
        if t in ('EP', 'BP'):
            close('start')
            kind, touts = 'start', set()
            continue
        if t == 'TOUT':
            if cur is None and team:
                touts.add(team)
            continue
        if t in ('D', 'O'):
            if t == 'D' and cur is not None and cur['team'] != team and team:
                close('live')
            continue
        if t not in OFFENSIVE or not team:
            continue
        if cur is not None and cur['team'] != team:
            close('live')           # the other side's event with no recorded rebound or turnover in between
        if cur is None:
            cur = {'team': team, 'pts': 0, 'ato': team in touts, 'kind': kind, 'row': i}
        if t in MAKE_POINTS:
            cur['pts'] += MAKE_POINTS[t]
            if _ft_after(i, team, ptype, codes) is None:
                close('dead')       # (an and-one keeps the possession open)
        elif t in FT_TYPES:
            if t == 'FTM':
                cur['pts'] += 1
            if _ft_after(i, team, ptype, codes) is None and t == 'FTM':
                close('dead')       # last free throw made; a missed one goes to the rebound
        elif t == 'TO':
            steal = any(ptype[j] == 'ST' for j in range(max(0, i - 2), min(n, i + 3)) if j != i)
            close('live' if steal else 'dead')
    close('start')
    return out


def ft_trips(g):
    """Free-throw trips of one prepared game as dicts {team, player, first_made, iced, row}.

    A trip = consecutive free throws by one team with only dead-ball rows between. `player` is the first free
    throw's PLAYER_ID ('' when the column is missing or empty). iced = an opponent TOUT between the last offensive
    event, rebound, EP or BP before the trip and its first free throw."""
    ptype, codes, _ = _clean(g)
    pids = ['' if pd.isna(p) else str(p).strip() for p in g['PLAYER_ID'].to_numpy()] if 'PLAYER_ID' in g \
        else [''] * len(ptype)
    out = []
    i, n = 0, len(ptype)
    while i < n:
        if ptype[i] not in FT_TYPES or not codes[i]:
            i += 1
            continue
        team = codes[i]
        iced = False
        for j in range(i - 1, -1, -1):
            if ptype[j] in BOUNDARY:
                break
            if ptype[j] == 'TOUT' and codes[j] and codes[j] != team:
                iced = True
                break
        out.append({'team': team, 'player': pids[i], 'first_made': ptype[i] == 'FTM', 'iced': iced, 'row': i})
        last = i
        while True:
            nxt = _ft_after(last, team, ptype, codes)
            if nxt is None:
                break
            last = nxt
        i = last + 1
    return out


def counted_possessions(g, gt=None):
    """`game_possessions` kept where counted: not garbage time at its first event, more than ATO_MIN_LEFT seconds
    left in the period (more than 60 in a minute-only game), not in the last 120 s of period 4, not in overtime."""
    per, rem = row_clock(g)
    min_left = 60 if _is_minute_only(g['MARKERTIME'].to_numpy()) else ATO_MIN_LEFT
    out = []
    for q in game_possessions(g):
        r = q['row']
        if (gt is not None and bool(gt[r])) or rem[r] <= min_left or per[r] >= 5 or _is_late(per[r], rem[r]):
            continue
        out.append(q)
    return out


def counted_trips(g, gt=None):
    """`ft_trips` outside garbage time, each with `late` (last 120 s of period 4, or overtime)."""
    per, rem = row_clock(g)
    return [dict(t, late=_is_late(per[t['row']], rem[t['row']])) for t in ft_trips(g)
            if not (gt is not None and bool(gt[t['row']]))]
