import ast
from collections import Counter

import pandas as pd
import numpy as np

from garbage_time import flags as garbage_flags
from pbp_order import in_play_order

# 2008-2014 feeds record 2-pt shots as LAYUPMD/LAYUPATT/DUNK; blocked attempts
# (2FGAB/3FGAB) appear in every season.
FGA_TYPES = frozenset({'2FGM', '2FGA', '2FGAB', '3FGM', '3FGA', '3FGAB',
                       'DUNK', 'LAYUPMD', 'LAYUPATT'})
TO_TYPES = {'TO'}
FTA_TYPES = {'FTM', 'FTA'}
OREB_TYPES = {'O'}
SUB_TYPES = frozenset({'IN', 'OUT'})


def parse_lineup(val):
    """Parse a lineup column value into a sorted tuple of player names."""
    if pd.isna(val):
        return None
    try:
        players = ast.literal_eval(val) if isinstance(val, str) else val
        if isinstance(players, list) and len(players) == 5 and len(set(players)) == 5:
            return tuple(sorted(players))
    except Exception:
        pass
    return None


def infer_team_a(game_df, teams):
    """Team whose baskets move POINTS_A (the home side in the EuroLeague feed).

    Votes over every scoring event: a basket by team T that raises only
    POINTS_A means T is side A; one that raises only POINTS_B means the other
    team is. Returns None if the game has no usable scoring events.
    """
    teams = list(teams)
    if len(teams) != 2 or 'POINTS_A' not in game_df or 'POINTS_B' not in game_df:
        return None
    game_df = in_play_order(game_df)
    pa = pd.to_numeric(game_df['POINTS_A'], errors='coerce')
    pb = pd.to_numeric(game_df['POINTS_B'], errors='coerce')
    votes = Counter()
    prev_a = prev_b = 0.0
    for team, a, b in zip(game_df['CODETEAM'], pa, pb):
        if pd.isna(a) and pd.isna(b):
            continue
        a = prev_a if pd.isna(a) else a
        b = prev_b if pd.isna(b) else b
        if team in teams:
            other = teams[1] if team == teams[0] else teams[0]
            if a > prev_a and b == prev_b:
                votes[team] += 1
            elif b > prev_b and a == prev_a:
                votes[other] += 1
        prev_a, prev_b = a, b
    return votes.most_common(1)[0][0] if votes else None


def order_lineup_cols(game_df, lineup_cols, home_code=None):
    """Return (col_a, col_b): the POINTS_A (home) team's lineup column first.

    CSV column order is first-appearance order across the season, not
    home/away, so it must not be trusted. Uses the known home team when
    `home_code` names one of the two columns, else infers it from scoring.
    """
    by_team = {c.replace('Lineup_', ''): c for c in lineup_cols}
    if len(by_team) != 2:
        return tuple(lineup_cols)
    team_a = home_code if home_code in by_team else infer_team_a(game_df, list(by_team))
    if team_a is None:
        return tuple(lineup_cols)
    team_b = next(t for t in by_team if t != team_a)
    return by_team[team_a], by_team[team_b]


PERIOD_SECONDS = 600
OVERTIME_SECONDS = 300


def _period_length(period):
    return PERIOD_SECONDS if period <= 4 else OVERTIME_SECONDS


def _elapsed(period, remaining):
    """Game seconds elapsed at `remaining` seconds left in `period`."""
    before = sum(_period_length(p) for p in range(1, period))
    return before + _period_length(period) - remaining


def _parse_clock(val):
    """'mm:ss' remaining -> seconds, or None when blank/unparseable."""
    if not isinstance(val, str) or ':' not in val:
        return None
    try:
        m, s = val.strip().split(':')[:2]
        return int(m) * 60 + int(float(s))
    except ValueError:
        return None


def _clock_step(state, period, marker):
    """Advance the game clock state (cur_period, remaining, clock) by one row.

    A blank MARKERTIME carries the last known value; a row whose PERIOD moves backwards is stray
    data and leaves the clock alone. `clock` (elapsed game seconds) never goes back."""
    cur_period, remaining, clock = state
    if pd.notna(period) and (cur_period is None or int(period) >= cur_period):
        period = int(period)
        rem = _parse_clock(marker)
        if period != cur_period:
            cur_period = period
            remaining = _period_length(period) if rem is None else rem
        elif rem is not None:
            remaining = rem
        clock = max(clock, _elapsed(cur_period, remaining))
    return cur_period, remaining, clock


def _garbage_rows(game_df, wp):
    """Per row (in game_df order), whether the game is in garbage time after it.

    Every row counts, whether or not its lineup parses: margin is the running team-A margin
    (scores already forward-filled), seconds left are those the win-probability model expects
    (regulation: game seconds left; overtime: the period's)."""
    n = len(game_df)
    if wp is None or n == 0 or 'POINTS_A' not in game_df or 'POINTS_B' not in game_df:
        return np.zeros(n, dtype=bool)
    margins = (game_df['POINTS_A'] - game_df['POINTS_B']).to_numpy(dtype=float)
    secs = np.empty(n)
    state = (None, None, 0)
    for i, (period, marker) in enumerate(zip(game_df.get('PERIOD', pd.Series([np.nan] * n)),
                                             game_df.get('MARKERTIME', pd.Series([None] * n)))):
        state = _clock_step(state, period, marker)
        cur_period, _, clock = state
        end = _elapsed(max(cur_period or 4, 4), 0)    # end of regulation, or of this overtime
        secs[i] = max(end - clock, 0)
    return garbage_flags(margins, secs, wp)


def play_rows(game_df, wp=None):
    """(one game in play order with clean running scores, per row whether it is garbage time).

    Scores are forward-filled and never go down: a row written late with a stale (lower) score must not take points back
    from one stint and hand them to the next."""
    game_df = in_play_order(game_df).copy()                 # file order is play order (pbp_order.py)
    for col in ['POINTS_A', 'POINTS_B']:
        if col in game_df.columns:
            game_df[col] = pd.to_numeric(game_df[col], errors='coerce')
            game_df[col] = game_df[col].ffill().fillna(0).cummax()
    return game_df, _garbage_rows(game_df, wp)


def extract_stints(game_df, lineup_col_a, lineup_col_b, wp=None):
    """
    Extract stints from a single game's play-by-play data.
    A stint = contiguous stretch where the same 10 players are on court.
    Returns list of stint dicts with lineup, points, possession info and `gt`.
    """
    return [{k: v for k, v in s.items() if k not in ('sec', 'events', 'start')}
            for s in extract_stints_detailed(game_df, lineup_col_a, lineup_col_b, wp=wp)]


def extract_stints_detailed(game_df, lineup_col_a, lineup_col_b, wp=None):
    """
    Same walk as `extract_stints`, plus per stint `sec` (seconds of game clock,
    from PERIOD + MARKERTIME) and `events` ((PLAYER_ID, PLAYTYPE) of every row
    inside the stint; PLAYER_ID is '' when the row has none).

    `gt` is 1 for stints in garbage time (see garbage_time.py), judged with `wp(margins, secs_left)`,
    the team-A (home) win probability; `wp=None` flags nothing. The row where garbage time starts
    is a stint boundary, so no stint is part garbage.
    """
    team_a = lineup_col_a.replace('Lineup_', '')
    team_b = lineup_col_b.replace('Lineup_', '')

    game_df, garbage = play_rows(game_df, wp)

    stints = []
    prev_key = None
    cur_a = None
    cur_b = None
    start_score_a = 0.0
    start_score_b = 0.0
    last_a = 0.0
    last_b = 0.0
    stint_fga = 0
    stint_fta = 0
    stint_to = 0
    stint_oreb = 0
    stint_start = 0
    stint_events = []
    cur_gt = False
    clock_state = (None, None, 0)    # (period, seconds left in it, elapsed game seconds) at the latest row

    def flush(end_clock):
        # Raw possessions: no floor and no minimum, so a short stint keeps its
        # points and may carry fractional, zero or negative possessions.
        poss = stint_fga + 0.44 * stint_fta + stint_to - stint_oreb
        # Mid-substitution state of a double sub (IN, OUT, IN, OUT): nothing happened in it, and
        # its lineup never played. Every other stint is kept, however short.
        if (end_clock - stint_start <= 0 and poss == 0 and last_a == start_score_a
                and last_b == start_score_b
                and all(pt in SUB_TYPES for _, pt in stint_events)):
            return
        stints.append({
            'lineup_a': cur_a,
            'lineup_b': cur_b,
            'team_a': team_a,
            'team_b': team_b,
            'pts_a': last_a - start_score_a,
            'pts_b': last_b - start_score_b,
            'poss': poss,
            'start': int(stint_start),
            'sec': max(int(end_clock - stint_start), 0),
            'events': stint_events,
            'gt': int(cur_gt),
        })

    for i, (_, row) in enumerate(game_df.iterrows()):
        la = parse_lineup(row.get(lineup_col_a))
        lb = parse_lineup(row.get(lineup_col_b))

        if la is None or lb is None:
            continue

        # Garbage time is part of the key: the row where it starts opens a new stint
        key = (la, lb, bool(garbage[i]))

        # Track the game clock (lineup rows only, as the stint seconds always have)
        clock_state = _clock_step(clock_state, row.get('PERIOD'), row.get('MARKERTIME'))
        clock = clock_state[2]

        # A row's clock is when it happened, so the old stint ends and the new one starts at it. Its score is
        # the state after it, so the stint boundary uses the score before it (updated below).
        if key != prev_key:
            # Flush previous stint
            if prev_key is not None:
                flush(clock)

            # Start new stint
            prev_key = key
            cur_a, cur_b, cur_gt = key
            start_score_a = last_a
            start_score_b = last_b
            stint_fga = 0
            stint_fta = 0
            stint_to = 0
            stint_oreb = 0
            stint_start = clock
            stint_events = []

        # Running score after this row: its points belong to the stint it starts or continues
        sa = row.get('POINTS_A', np.nan)
        sb = row.get('POINTS_B', np.nan)
        if pd.notna(sa):
            last_a = float(sa)
        if pd.notna(sb):
            last_b = float(sb)

        # Count possession components
        pt = row.get('PLAYTYPE', '')
        if pt in FGA_TYPES:
            stint_fga += 1
        elif pt in FTA_TYPES:
            stint_fta += 1
        elif pt in TO_TYPES:
            stint_to += 1
        elif pt in OREB_TYPES:
            stint_oreb += 1

        pid = row.get('PLAYER_ID', '')
        stint_events.append((pid if isinstance(pid, str) else '',
                             pt if isinstance(pt, str) else ''))

    # Final stint
    if prev_key is not None:
        flush(clock_state[2])

    return stints
