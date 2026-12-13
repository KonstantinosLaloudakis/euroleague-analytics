"""Rebuild 5-man lineups from play-by-play IN/OUT rows plus box-score starters.

Pure functions; `build_lineups.py` is the script around them.

Per game: start from the five box-score starters per team, apply every IN/OUT
row in NUMBEROFPLAY order, and write each team's court as a sorted list of
canonical player names. A game "breaks" at the first non-substitution row where
a side does not hold exactly five players; from there on the lineup cells are
blank (consumers drop rows whose lineup does not parse). A minutes guard blanks
a game from the first lineup containing any player whose on-court seconds
exceed his official minutes by more than GUARD_SECONDS.
"""
from bisect import bisect_left
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from lineup_utils import _elapsed, _parse_clock, _period_length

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


def _chronological_order(periods, markers):
    """Row order with late-inserted rows moved to where they belong.

    The feed sometimes appends a correction (usually an IN/OUT pair) at the end of
    the game with a high NUMBEROFPLAY but an earlier PERIOD. Walking those in file
    order leaves a player on court for the rest of the game, so such rows (PERIOD
    below the highest seen so far) are placed by their own period and clock, after
    the rows already at that time. Returns (order, late): `late` marks moved rows.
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
    return sorted(range(len(keys)), key=keys.__getitem__), late


def _repair_side(on_team, roster, group_end, rows, own_rows):
    """Fix one team's court after a substitution group dropped a row, or return it unchanged.

    A player's own next row after the group tells whether he is on court: an event or OUT
    means on, an IN means off, none means unknown (never moved). With 5 + k players the
    off players are removed if exactly k are off; with 5 - k the off-court roster players
    classified on are added if exactly k are. Anything else is left for the caller to break on.
    """
    def status(key):
        rows_of = own_rows.get(key, ())
        j = bisect_left(rows_of, group_end)
        if j == len(rows_of):
            return None
        return 'off' if rows[rows_of[j]][1] == 'IN' else 'on'

    gap = len(on_team) - 5
    if gap > 0:
        off = {k for k in on_team if status(k) == 'off'}
        return on_team - off if len(off) == gap else on_team
    if gap < 0:
        back = {k for k in roster - on_team if status(k) == 'on'}
        return on_team | back if len(back) == -gap else on_team
    return on_team


def _walk(rows, clocks, starters, names, cutoff, rosters):
    """Apply the substitutions. Rows from `cutoff` on stay blank.

    A run of consecutive IN/OUT rows is a substitution group; when it ends with a side
    not at five, `_repair_side` tries to fix that side (a dropped IN or OUT row).

    Returns (cells, seconds, broken_idx, first_seen, repairs): cells[i] is None or a
    {team: 'sorted name list'} dict; first_seen maps key -> first row whose cell holds him;
    repairs counts groups repaired.
    """
    on = {t: set(s) for t, s in starters.items()}
    seconds = Counter()
    cells = [None] * len(rows)
    first_seen = {}
    broken = None
    text = {}
    repairs = 0
    in_group = False
    own_rows = defaultdict(list)
    for i, (_, _, key) in enumerate(rows):
        if key:
            own_rows[key].append(i)

    def render(team):
        text[team] = str(sorted(names[k] for k in on[team]))

    for team in on:
        render(team)
    prev = 0
    for i, (team, ptype, key) in enumerate(rows):
        if i >= cutoff:
            broken = i if broken is None else broken
            break
        if in_group and ptype not in ('IN', 'OUT'):
            in_group = False
            if any(len(s) != 5 for s in on.values()):
                fixed = {t: _repair_side(s, rosters.get(t, set()), i, rows, own_rows) for t, s in on.items()}
                if all(len(s) == 5 for s in fixed.values()):
                    on = fixed
                    for t in on:
                        render(t)
                    repairs += 1
        dt = clocks[i] - prev
        prev = clocks[i]
        if dt:
            for side in on.values():
                for k in side:
                    seconds[k] += dt
        if ptype in ('IN', 'OUT'):
            in_group = True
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
    return cells, seconds, broken, first_seen, repairs


def rebuild_game(game_pbp, game_box, names):
    """One game's rows with Lineup_{TEAM} columns, plus its stats dict."""
    stats = {'skipped': False, 'valid_all_game': False, 'broken_at': None, 'guard_hits': 0,
             'guard_remaining': 0, 'seconds': {}, 'repairs': 0}
    teams = sorted(set(game_box['team'])) if len(game_box) else []
    starters = {}
    for team in teams:
        tb = game_box[game_box['team'] == team]
        starters[team] = {player_key(p) for p, s in zip(tb['player_id'], tb['starter']) if _is_true(s)}
        starters[team].discard(None)
    if len(teams) != 2 or any(len(s) != 5 for s in starters.values()):
        stats['skipped'] = True
        return pd.DataFrame(columns=OUT_COLUMNS), stats

    g = game_pbp.sort_values('NUMBEROFPLAY', kind='stable').reset_index(drop=True)
    order, late = _chronological_order(g['PERIOD'], g['MARKERTIME'])
    chrono = g.iloc[order].reset_index(drop=True)
    keys = [player_key(p) for p in g['PLAYER_ID']]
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

    rosters = {team: {k for k in map(player_key, game_box.loc[game_box['team'] == team, 'player_id']) if k}
               for team in teams}
    official = {}
    for p, m in zip(game_box['player_id'], game_box['minutes']):
        key = player_key(p)
        if key:
            official[key] = 0.0 if pd.isna(m) else float(m) * 60

    def offenders(seconds):
        return {k for k, s in seconds.items() if k in official and s > official[k] + GUARD_SECONDS}

    cutoff = len(rows)
    cells, seconds, broken, first_seen, repairs = _walk(rows, clocks, starters, names, cutoff, rosters)
    bad = offenders(seconds)
    stats['guard_hits'] = len(bad)
    while bad:
        cutoff = min([cutoff - 1] + [first_seen[k] for k in bad if k in first_seen])
        cells, seconds, _, first_seen, repairs = _walk(rows, clocks, starters, names, cutoff, rosters)
        broken = cutoff if broken is None else min(broken, cutoff)
        bad = offenders(seconds)

    stats['guard_remaining'] = len(offenders(seconds))
    stats['repairs'] = repairs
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
    skipped = valid = broken = guard_hits = guard_left = repairs = repaired_games = 0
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
        repairs += st['repairs']
        repaired_games += bool(st['repairs'] and st['valid_all_game'])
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
        'guard_hits': guard_hits, 'guard_remaining': guard_left,
        'repairs': repairs, 'repaired_games': repaired_games,
        'median_coverage': float(np.median(ratios)) if ratios else 0.0,
    }
    if frames:
        rows = pd.concat(frames, ignore_index=True)
        lineup_cols = sorted(c for c in rows.columns if c.startswith('Lineup_'))
        rows = rows[OUT_COLUMNS + lineup_cols]
    else:
        rows = pd.DataFrame(columns=OUT_COLUMNS)
    return rows, summary
