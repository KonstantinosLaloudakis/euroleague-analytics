"""Rebuild 5-man lineups from play-by-play IN/OUT rows plus box-score starters.

Pure functions; `build_lineups.py` is the script around them.

Per game: start from the five box-score starters per team, apply every IN/OUT
row in play (file) order, and write each team's court as a sorted list of
canonical player names. A game "breaks" at the first non-substitution row where
a side does not hold exactly five players; from there on the lineup cells are
blank (consumers drop rows whose lineup does not parse). A minutes guard blanks
a game from the first lineup containing any player whose on-court seconds
exceed his official minutes by more than GUARD_SECONDS.
"""
from collections import Counter

import numpy as np
import pandas as pd

from lineup_utils import _elapsed, _parse_clock, _period_length
from pbp_order import in_play_order

GUARD_SECONDS = 120
MIN_COVERAGE_MINUTES = 100
MAX_LATE_SHARE = 0.02      # a game that loses more of its rows to the late-row rule is not 'valid all game'
OUT_COLUMNS = ['Season', 'Gamecode', 'GameCode', 'NUMBEROFPLAY', 'PERIOD', 'MARKERTIME', 'CODETEAM',
               'PLAYER_ID', 'PLAYER', 'PLAYTYPE', 'POINTS_A', 'POINTS_B']


def player_key(player_id):
    """'P014102' / ' 014102 ' -> '014102'; blank or NaN -> None."""
    if player_id is None or (isinstance(player_id, float) and np.isnan(player_id)):
        return None
    text = str(player_id).strip()
    if text[:1] == 'P':
        text = text[1:]
    return text or None


def _clean_name(value):
    return value.strip() if isinstance(value, str) and value.strip() else None


def canonical_names(pbp, box):
    """key -> one name per player: box-score name, else the most common PBP spelling."""
    out = {}
    counts = Counter()
    for pid, name in zip(box['player_id'], box['player_name']):
        key, name = player_key(pid), _clean_name(name)
        if key and name:
            counts[(key, name)] += 1
    for key in {k for k, _ in counts}:
        out[key] = max(((c, n) for (k, n), c in counts.items() if k == key))[1]
    counts = Counter()
    for pid, name in zip(pbp['PLAYER_ID'], pbp['PLAYER']):
        key, name = player_key(pid), _clean_name(name)
        if key and name and key not in out:
            counts[(key, name)] += 1
    best = {}
    for (key, name), c in counts.items():
        if key not in best or (c, name) > best[key]:
            best[key] = (c, name)
    out.update({k: v[1] for k, v in best.items()})
    return out


def _is_true(value):
    return value is True or value == 1 or str(value).strip().lower() == 'true'


def _clock_series(periods, markers):
    """Elapsed game seconds per row, monotonic; rows with a lower PERIOD keep the running clock."""
    out = []
    clock, cur_period, remaining = 0, None, None
    for period, marker in zip(periods, markers):
        if (pd.notna(period) and (cur_period is None or int(period) >= cur_period)
                and _plausible(int(period), cur_period)):
            period = int(period)
            rem = _parse_clock(marker)
            if period != cur_period:
                cur_period = period
                remaining = _period_length(period) if rem is None else rem
            elif rem is not None:
                remaining = rem
            clock = max(clock, _elapsed(cur_period, remaining))
        out.append(clock)
    return out


def _plausible(period, top):
    """Periods 1-4, then overtimes one after another; anything further out is a stray value."""
    return top is None or period <= max(4, top + 1)


LATE_SUB_SECONDS = 5       # a same-period substitution run stamped this much before the running clock is late


def _late_sub_runs(periods, markers, ptypes):
    """Runs of consecutive IN/OUT rows (file order) stamped more than LATE_SUB_SECONDS before the
    running clock of their own period, as lists of row positions.

    Only runs that look like an inserted correction qualify: (a) the rows just before and after
    the run don't carry the run's stamp (otherwise it is a misclocked stretch of play), and (b)
    the run does not directly follow End of Period while stamped at the full period length (a
    relabelled period, not a correction).
    """
    n = len(periods)
    cand = [False] * n
    clock, top = 0, None
    for i in range(n):
        period, rem = periods[i], _parse_clock(markers[i])
        if pd.notna(period) and top is not None and int(period) < top and rem is not None:
            continue
        if (pd.notna(period) and top is not None and int(period) == top and rem is not None
                and ptypes[i] in ('IN', 'OUT') and rem <= _period_length(int(period))
                and _elapsed(int(period), rem) < clock - LATE_SUB_SECONDS):
            cand[i] = True
            continue
        if pd.notna(period) and _plausible(int(period), top):
            period = int(period)
            top = period if top is None else max(top, period)
            if rem is not None:
                clock = max(clock, _elapsed(period, rem))
    runs, i = [], 0
    while i < n:
        if not cand[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and cand[j + 1]:
            j += 1
        stamp = (periods[i], markers[i])
        before = (periods[i - 1], markers[i - 1]) if i > 0 else None
        after = (periods[j + 1], markers[j + 1]) if j + 1 < n else None
        after_end = i > 0 and ptypes[i - 1] == 'EP' and _parse_clock(markers[i]) == _period_length(int(periods[i]))
        if before != stamp and after != stamp and not after_end:
            runs.append(list(range(i, j + 1)))
        i = j + 1
    return runs


def _chronological_order(periods, markers, ptypes=None, accepts=None):
    """Row order with late-inserted rows moved to where they belong.

    Rows come in play (file) order, where the league's corrections already sit at their
    real place (pbp_order.py). Should a row still be filed after a later period (a
    correction appended at the end of the game: none in the cached seasons), walking it
    there would leave a player on court for the rest of the game, so such rows (PERIOD
    below the highest seen so far) are placed by their own period and clock, after
    the rows already at that time. Substitution runs written late within their own
    period (see `_late_sub_runs`) get the same treatment when `ptypes` is given and
    `accepts(run, order)` approves the trial order that places the run.
    Returns (order, late, placed): `late` marks moved rows, `placed` counts moved runs.
    """
    keys, late = [], []
    clock, top = 0, None
    for i, (period, marker) in enumerate(zip(periods, markers)):
        rem = _parse_clock(marker)
        if pd.notna(period) and top is not None and int(period) < top and rem is not None:
            keys.append((_elapsed(int(period), rem), i))
            late.append(True)
            continue
        stray = pd.notna(period) and not _plausible(int(period), top)
        if pd.notna(period) and not stray:
            period = int(period)
            top = period if top is None else max(top, period)
            if rem is not None:
                clock = max(clock, _elapsed(period, rem))
        keys.append((clock, i))
        late.append(stray)                  # stray rows stay in place but are blanked, so consumers never see them
    placed = 0
    if ptypes is not None:
        periods, markers, ptypes = list(periods), list(markers), list(ptypes)
        for run in _late_sub_runs(periods, markers, ptypes):
            trial = list(keys)
            for i in run:
                trial[i] = (_elapsed(int(periods[i]), _parse_clock(markers[i])), i)
            if accepts is None or accepts(run, sorted(range(len(trial)), key=trial.__getitem__)):
                keys = trial
                for i in run:
                    late[i] = True
                placed += 1
    return sorted(range(len(keys)), key=keys.__getitem__), late, placed


MAX_OFF_STAMP_HELD = 3   # rows with another clock that may wait inside one substitution batch


def _hold_for_sub_batches(order, file_rows, stamps, starters):
    """`order` with events filed inside an unfinished substitution batch moved to just after it.

    In file order a correction can sit between a batch's OUT and IN rows, where a side briefly
    holds four or six players; its own clock may be the batch's stamp (period, clock) or another
    one (2014 game 93: a rebound stamped 01:00 between substitutions at 00:50). Walking an event
    there would break the game, so a non-substitution row met while a side is not at five waits
    until a later substitution row with the batch's stamp (that of the last substitution walked, or
    the waiting row's own) brings every side back to five. Up to MAX_OFF_STAMP_HELD of the waiting
    rows may carry yet another clock; a substitution at any other stamp ends the search. If no row completes the batch, the
    order stays as it is (and the walk breaks there, as before). Games that never break are untouched.
    Returns (order, held): `held` counts the moved rows.
    """
    on = {t: set(s) for t, s in starters.items()}

    def apply(state, i):
        team, ptype, key = file_rows[i]
        if ptype in ('IN', 'OUT') and key and team in state:
            state[team].add(key) if ptype == 'IN' else state[team].discard(key)

    out, held, pos, n = [], 0, 0, len(order)
    batch = None                                       # stamp of the last substitution walked
    while pos < n:
        i = order[pos]
        if file_rows[i][1] in ('IN', 'OUT') or all(len(v) == 5 for v in on.values()):
            apply(on, i)
            if file_rows[i][1] in ('IN', 'OUT'):
                batch = stamps[i]
            out.append(i)
            pos += 1
            continue
        trial = {t: set(v) for t, v in on.items()}
        end, off, ok = None, 0, (batch, stamps[i])
        for k in range(pos, n):
            j = order[k]
            if file_rows[j][1] in ('IN', 'OUT'):
                if stamps[j] not in ok:
                    break
                apply(trial, j)
                if all(len(v) == 5 for v in trial.values()):
                    end = k
                    break
            elif stamps[j] not in ok:
                off += 1
                if off > MAX_OFF_STAMP_HELD:
                    break
        if end is None:
            out.append(i)
            pos += 1
            continue
        span = order[pos:end + 1]
        subs = [j for j in span if file_rows[j][1] in ('IN', 'OUT')]
        rest = [j for j in span if file_rows[j][1] not in ('IN', 'OUT')]
        for j in subs:
            apply(on, j)
        out += subs + rest
        held += len(rest)
        pos = end + 1
    return out, held


def _walk(rows, clocks, starters, names, cutoff):
    """Apply the substitutions. Rows from `cutoff` on stay blank.

    Returns (cells, seconds, broken_idx, first_seen): cells[i] is None or a
    {team: 'sorted name list'} dict; first_seen maps key -> first row whose cell holds him.
    """
    on = {t: set(s) for t, s in starters.items()}
    seconds = Counter()
    cells = [None] * len(rows)
    first_seen = {}
    broken = None
    text = {}

    def render(team):
        text[team] = str(sorted(names[k] for k in on[team]))

    for team in on:
        render(team)
    prev = 0
    for i, (team, ptype, key) in enumerate(rows):
        if i >= cutoff:
            broken = i if broken is None else broken
            break
        dt = clocks[i] - prev
        prev = clocks[i]
        if dt:
            for side in on.values():
                for k in side:
                    seconds[k] += dt
        if ptype in ('IN', 'OUT'):
            if key and team in on:
                if ptype == 'IN':
                    on[team].add(key)
                else:
                    on[team].discard(key)
                render(team)
            if all(len(s) == 5 for s in on.values()):
                cells[i] = dict(text)
            else:
                continue
        elif any(len(s) != 5 for s in on.values()):
            broken = i
            break
        else:
            cells[i] = dict(text)
        for side in on.values():
            for k in side:
                first_seen.setdefault(k, i)
    return cells, seconds, broken, first_seen


def rebuild_game(game_pbp, game_box, names):
    """One game's rows with Lineup_{TEAM} columns, plus its stats dict."""
    stats = {'skipped': False, 'valid_all_game': False, 'broken_at': None, 'guard_hits': 0,
             'guard_remaining': 0, 'seconds': {}, 'late_subs_placed': 0, 'events_held': 0}
    teams = sorted(set(game_box['team'])) if len(game_box) else []
    starters = {}
    for team in teams:
        tb = game_box[game_box['team'] == team]
        starters[team] = {player_key(p) for p, s in zip(tb['player_id'], tb['starter']) if _is_true(s)}
        starters[team].discard(None)
    if len(teams) != 2 or any(len(s) != 5 for s in starters.values()):
        stats['skipped'] = True
        return pd.DataFrame(columns=OUT_COLUMNS), stats

    g = in_play_order(game_pbp).reset_index(drop=True)
    keys = [player_key(p) for p in g['PLAYER_ID']]
    file_rows = list(zip(g['CODETEAM'], g['PLAYTYPE'], keys))

    def run_fits(run, order):
        """Check (c): at its stamp the run's OUT players are on court and its IN players are off,
        and the run leaves no side further from five players than it found it."""
        on = {t: set(s) for t, s in starters.items()}
        for i in order:
            if i == run[0]:
                break
            team, ptype, key = file_rows[i]
            if key and team in on and ptype in ('IN', 'OUT'):
                on[team].add(key) if ptype == 'IN' else on[team].discard(key)
        gap = {t: abs(len(s) - 5) for t, s in on.items()}
        for i in run:
            team, ptype, key = file_rows[i]
            if not key or team not in on or (key in on[team]) == (ptype == 'IN'):
                return False
            on[team].add(key) if ptype == 'IN' else on[team].discard(key)
        return all(abs(len(on[t]) - 5) <= gap[t] for t in on)

    order, late, placed = _chronological_order(g['PERIOD'], g['MARKERTIME'], g['PLAYTYPE'], run_fits)
    stats['late_subs_placed'] = placed
    order, stats['events_held'] = _hold_for_sub_batches(order, file_rows, list(zip(g['PERIOD'], g['MARKERTIME'])),
                                                        starters)
    chrono = g.iloc[order].reset_index(drop=True)
    names = dict(names)
    for k, n in zip(keys, g['PLAYER']):                # in-game players the caller knew nothing about
        if k and k not in names and _clean_name(n):
            names[k] = _clean_name(n)
    for k in set().union(*starters.values()):
        names.setdefault(k, k)
    for k in {k for k in keys if k}:
        names.setdefault(k, k)
    rows = [(g['CODETEAM'].iat[i], g['PLAYTYPE'].iat[i], keys[i]) for i in order]
    clocks = _clock_series(chrono['PERIOD'], chrono['MARKERTIME'])

    official = {}
    for p, m in zip(game_box['player_id'], game_box['minutes']):
        key = player_key(p)
        if key:
            official[key] = 0.0 if pd.isna(m) else float(m) * 60

    def offenders(seconds):
        return {k for k, s in seconds.items() if k in official and s > official[k] + GUARD_SECONDS}

    cutoff = len(rows)
    cells, seconds, broken, first_seen = _walk(rows, clocks, starters, names, cutoff)
    bad = offenders(seconds)
    stats['guard_hits'] = len(bad)
    while bad:
        cutoff = min([cutoff - 1] + [first_seen[k] for k in bad if k in first_seen])
        cells, seconds, _, first_seen = _walk(rows, clocks, starters, names, cutoff)
        broken = cutoff if broken is None else min(broken, cutoff)
        bad = offenders(seconds)

    stats['guard_remaining'] = len(offenders(seconds))
    stats['seconds'] = dict(seconds)
    stats['valid_all_game'] = broken is None
    stats['broken_at'] = None if broken is None else int(chrono['NUMBEROFPLAY'].iloc[broken])
    by_row = [None] * len(rows)                        # back to file order; moved rows stay blank
    lost = 0
    for pos, i in enumerate(order):
        if late[i]:
            lost += rows[pos][1] not in ('IN', 'OUT')  # a moved event leaves the CSV; moved subs are transient anyway
        else:
            by_row[i] = cells[pos]
    cells = by_row
    stats['late_events_blanked'] = lost
    stats['valid_all_game'] = stats['valid_all_game'] and lost <= MAX_LATE_SHARE * len(rows)

    out = pd.DataFrame({c: g[c] if c in g else np.nan for c in OUT_COLUMNS})
    out['GameCode'] = np.nan
    out['PLAYER'] = [names.get(k, n) if k else n for k, n in zip(keys, g['PLAYER'])]
    for team in teams:
        out[f'Lineup_{team}'] = [c[team] if c else np.nan for c in cells]
    return out, stats


def rebuild_season(pbp, box):
    """All games of one season -> (rows, summary)."""
    names = canonical_names(pbp, box)
    box_games = {gc: b for gc, b in box.groupby('gamecode')}
    frames = []
    games = len(box_games)                              # every game with a box score; none without PBP is valid
    skipped = valid = broken = guard_hits = guard_left = placed = held = 0
    covered = Counter()
    for gc, game_pbp in pbp.groupby('Gamecode'):
        game_box = box_games.get(gc)
        if game_box is None:
            continue
        out, st = rebuild_game(game_pbp, game_box, names)
        if st['skipped']:
            skipped += 1
            continue
        frames.append(out)
        guard_hits += st['guard_hits']
        guard_left += st['guard_remaining']
        valid += st['valid_all_game']
        placed += st['late_subs_placed']
        held += st['events_held']
        broken += not st['valid_all_game']
        for pid, team, m in zip(game_box['player_id'], game_box['team'], game_box['minutes']):
            key = player_key(pid)
            if key is not None and pd.notna(m):
                covered[(key, team)] += min(st['seconds'].get(key, 0), float(m) * 60)

    off = Counter()
    for pid, team, m in zip(box['player_id'], box['team'], box['minutes']):
        key = player_key(pid)
        if key is not None and pd.notna(m):
            off[(key, team)] += float(m) * 60
    ratios = [covered[k] / s for k, s in off.items() if s >= MIN_COVERAGE_MINUTES * 60]
    summary = {
        'games': games, 'no_pbp': len(set(box_games) - set(pbp['Gamecode'])), 'skipped': skipped, 'valid_all_game': int(valid), 'broken': int(broken),
        'guard_hits': guard_hits, 'guard_remaining': guard_left, 'late_subs_placed': placed, 'events_held': held,
        'median_coverage': float(np.median(ratios)) if ratios else 0.0,
    }
    if frames:
        rows = pd.concat(frames, ignore_index=True)
        lineup_cols = sorted(c for c in rows.columns if c.startswith('Lineup_'))
        rows = rows[OUT_COLUMNS + lineup_cols]
    else:
        rows = pd.DataFrame(columns=OUT_COLUMNS)
    return rows, summary
