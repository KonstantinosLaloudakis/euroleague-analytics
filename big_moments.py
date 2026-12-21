"""Big Moments engine: every scoring play valued by its win-probability swing.

A moment is a PBP row where the feed score moves by +1, +2 or +3 for one side. Its swing is
WP_after - WP_before at the play's clock from the scorer's view, in percentage points, using the
same win-probability functions as the Replay data (preprocess_wp_data / wp_model_utils).
Scoring WPA for a player is the sum of his swings.
"""
import numpy as np
import pandas as pd

from lineup_rebuild import player_key
from pbp_order import in_play_order
from preprocess_wp_data import detect_team_a, parse_marker_time
from wp_model_utils import get_elo_diff, predict_wp_batch

SHOT_LABELS = {'3FGM': '3PT', '2FGM': '2PT', 'DUNK': 'Dunk', 'LAYUPMD': 'Layup', 'FTM': 'FT'}
DELTA_LABELS = {1: 'FT', 2: '2PT', 3: '3PT'}
PHASES = ['ALL', 'RS', 'PI', 'PO', 'FF']
BIG_SWING = 20.0
CLUTCH_SECS = 300
CLUTCH_MARGIN = 5
MIN_GAMES = {('ALL', 'career'): 50, ('ALL', 'season'): 10, ('PHASE', 'career'): 10, ('PHASE', 'season'): 3}

COLUMNS = ['season', 'gamecode', 'phase', 'round', 'period', 'clock', 'secs_left', 'player', 'team', 'opp',
           'shot', 'ft', 'swing', 'before', 'after', 'clutch', 'approx']
_COUNT_KEYS = ('scoring_rows', 'skipped_late', 'skipped_bad_delta', 'skipped_no_player', 'baseline_rows',
               'clipped_negative')


def map_phase(value):
    """PBP Phase -> RS / PI / PO / FF. TS (top sixteen) and missing count as regular season."""
    text = '' if value is None or (isinstance(value, float) and np.isnan(value)) else str(value).strip().upper()
    return text if text in ('PI', 'PO', 'FF') else 'RS'


def wp_batch(margin, secs, elo):
    """Win probability of team A for arrays of (margin, seconds left in game, elo diff).

    Same model call as preprocess_wp_data.win_probability, batched; the finished-game edge case matches
    wp_model_utils.predict_wp (seconds <= 0 is deterministic)."""
    m = np.asarray(margin, dtype=float)
    s = np.asarray(secs, dtype=float)
    e = np.asarray(elo, dtype=float)
    out = np.where(m > 0, 1.0, np.where(m < 0, 0.0, 0.5))
    live = s > 0
    if live.any():
        frame = pd.DataFrame({'margin': m[live], 'seconds_remaining': s[live], 'elo_diff': e[live],
                              'is_home': 1.0, 'scoring_run': 0.0, 'lead_changes': 0})
        out[live] = predict_wp_batch(frame)
    return out


def _period_secs(marker):
    """'MM:SS' -> seconds left in the period, or None."""
    if marker is None or (isinstance(marker, float) and np.isnan(marker)):
        return None
    try:
        parts = str(marker).split(':')
        return int(parts[0]) * 60 + int(parts[1])
    except (ValueError, IndexError):
        return None


MINUTE_ONLY_SHARE = 0.95   # a game is minute-only when this share of its clocks read MM:00
MIN_EVAL_SECS = 1          # WP is evaluated with at least this many seconds left (0:00 and 0:01 compare fairly)
_NON_EVENTS = ('BP', 'EP')


def _is_minute_only(markers):
    vals = [str(m) for m in markers if not (isinstance(m, float) and np.isnan(m)) and m is not None]
    return bool(vals) and sum(v.endswith(':00') for v in vals) / len(vals) >= MINUTE_ONLY_SHARE


def _interpolated_secs(periods, markers, types):
    """Minute-only feeds stamp a play with the minute still running (the first basket reads 10:00). Spread
    the rows that share a period and minute evenly through that minute in event order.
    Returns seconds left in the period per row (None where unknown)."""
    groups = {}
    for i, (per, mk, ty) in enumerate(zip(periods, markers, types)):
        if str(ty).strip() in _NON_EVENTS or _period_secs(mk) is None:
            continue
        groups.setdefault((per, _period_secs(mk)), []).append(i)
    out = [None] * len(markers)
    for (per, total), idxs in groups.items():
        for k, i in enumerate(idxs):
            if total <= 0:
                out[i] = 0
            else:
                secs = round(total - (k + 1) * 60 / (len(idxs) + 1))
                out[i] = int(min(max(secs, total - 59), total - 1))
    return out


def _fill_opening_blanks(g):
    """The feed leaves the side that has not scored yet blank (3, NaN, then 6, NaN, then 6, 3): read it as 0."""
    g = g.copy()
    for col, other in (('POINTS_A', 'POINTS_B'), ('POINTS_B', 'POINTS_A')):
        seen = g[col].notna().cummax()
        g.loc[g[other].notna() & g[col].isna() & ~seen, col] = 0
    return g


def _clock(secs):
    return f'{secs // 60:02d}:{secs % 60:02d}'


def _is_clutch(period, period_secs, margin_before):
    return bool((period == 4 and period_secs <= CLUTCH_SECS or period >= 5) and abs(margin_before) <= CLUTCH_MARGIN)


def _raw_game(game_df, season):
    """Walk one game's rows; returns (raw moments without swings, counts, gamecode).

    Each raw moment carries what the WP step needs: game seconds left, team-A margins before/after
    and which side scored."""
    counts = dict.fromkeys(_COUNT_KEYS, 0)
    gamecode = int(game_df['Gamecode'].iloc[0]) if 'Gamecode' in game_df.columns and len(game_df) else 0
    g = _fill_opening_blanks(in_play_order(game_df))
    seen = g.loc[g['PLAYER_ID'].notna() & g['CODETEAM'].notna(), 'CODETEAM'].value_counts()
    if len(seen) < 2:
        return [], counts, gamecode
    teams = list(seen.index[:2])
    team_a = detect_team_a(g, teams)
    team_b = teams[1] if teams[0] == team_a else teams[0]

    phase = map_phase(g['Phase'].dropna().iloc[0]) if 'Phase' in g.columns and g['Phase'].notna().any() else 'RS'
    rnd = None
    if 'Round' in g.columns and g['Round'].notna().any():
        try:
            rnd = int(float(g['Round'].dropna().iloc[0]))
        except (ValueError, TypeError):
            rnd = None

    periods = [int(v) if pd.notna(v) else 0 for v in g['PERIOD'].to_numpy()]
    markers = g['MARKERTIME'].to_numpy()
    types = [str(t).strip() for t in g['PLAYTYPE'].to_numpy()]
    approx = _is_minute_only(markers)
    interp = _interpolated_secs(periods, markers, types) if approx else None

    ra = rb = 0
    max_period = 0
    out = []
    ft_chain = None     # the FT moment that consecutive FT rows by one player keep extending
    chain_player = None
    for i, (pa_v, pb_v, pid) in enumerate(zip(g['POINTS_A'].to_numpy(), g['POINTS_B'].to_numpy(),
                                              g['PLAYER_ID'].to_numpy())):
        period, marker, ptype = periods[i], markers[i], types[i]
        is_ft_row = ptype in ('FTM', 'FTA')
        if not (is_ft_row and player_key(pid) is not None and player_key(pid) == chain_player):
            ft_chain = None     # any other event row ends the trip
        chain_player = player_key(pid) if is_ft_row else None
        if pd.isna(pa_v) or pd.isna(pb_v):
            max_period = max(max_period, period)
            continue
        pa, pb = int(float(pa_v)), int(float(pb_v))
        if pa == ra and pb == rb:
            max_period = max(max_period, period)
            continue
        if ra == 0 and rb == 0 and not ((pa in (1, 2, 3) and pb == 0) or (pb in (1, 2, 3) and pa == 0)):
            # A first feed score that is not a valid step (rare): a baseline, not a play to credit.
            counts['baseline_rows'] += 1
            ra, rb = pa, pb
            max_period = max(max_period, period)
            continue
        counts['scoring_rows'] += 1
        if period < max_period:
            counts['skipped_late'] += 1
            continue
        max_period = period
        da, db = pa - ra, pb - rb
        valid = (da in (1, 2, 3) and db == 0) or (db in (1, 2, 3) and da == 0)
        prev_a, prev_b = ra, rb
        if not valid:
            counts['skipped_bad_delta'] += 1
            if da >= 0 and db >= 0:      # a jump: resync. A decrease is a correction: keep the old score.
                ra, rb = pa, pb
            continue
        ra, rb = pa, pb
        player = player_key(pid)
        if player is None:
            counts['skipped_no_player'] += 1
            continue
        period_secs = interp[i] if approx and interp[i] is not None else _period_secs(marker)
        if period_secs is None or not period:
            counts['skipped_bad_delta'] += 1   # unusable clock: cannot be valued
            continue
        game_secs = period_secs + (4 - period) * 600 if period <= 4 else period_secs
        a_scored = da > 0
        delta = da if a_scored else db
        sb, ob = (prev_a, prev_b) if a_scored else (prev_b, prev_a)
        label = SHOT_LABELS.get(ptype, DELTA_LABELS[delta])
        if label == 'FT' and ft_chain is not None and ft_chain['player'] == player:
            ft_chain['ft'] += 1
            ft_chain['sa'] = sb + delta
            continue
        m = {
            'season': season, 'gamecode': gamecode, 'phase': phase, 'round': rnd, 'period': period,
            'clock': _clock(period_secs), 'secs_left': period_secs, 'player': player,
            'team': team_a if a_scored else team_b, 'opp': team_b if a_scored else team_a,
            'shot': label, 'ft': 1 if label == 'FT' else 0, 'a_scored': a_scored, 'game_secs': game_secs,
            'sb': sb, 'ob': ob, 'sa': sb + delta, 'oa': ob,
            'clutch': _is_clutch(period, period_secs, sb - ob), 'approx': approx,
        }
        out.append(m)
        ft_chain = m if label == 'FT' else None
    return out, counts, gamecode


def _finish(moments, elo):
    """Compute swings for raw moments (elo: scalar or per-moment array) and shape the public dicts."""
    if not moments:
        return [], 0
    n = len(moments)
    a_scored = np.array([m['a_scored'] for m in moments])
    sign = np.where(a_scored, 1, -1)
    before = sign * np.array([m['sb'] - m['ob'] for m in moments])      # team-A margin
    after = sign * np.array([m['sa'] - m['oa'] for m in moments])
    secs = np.maximum(np.array([m['game_secs'] for m in moments], dtype=float), MIN_EVAL_SECS)
    elos = np.broadcast_to(np.asarray(elo, dtype=float), (n,))
    wp = wp_batch(np.concatenate([before, after]), np.concatenate([secs, secs]), np.concatenate([elos, elos]))
    wp_before, wp_after = wp[:n], wp[n:]
    swing = np.where(a_scored, wp_after - wp_before, wp_before - wp_after) * 100.0
    # The WP model is not strictly monotone in the margin, so a basket can come out slightly negative.
    # A made basket never hurts the scorer: clip at 0 and count it.
    negative = int((swing < 0).sum())
    swing = np.maximum(swing, 0.0)
    result = []
    for m, s in zip(moments, swing):
        rec = {k: m[k] for k in COLUMNS if k not in ('swing', 'before', 'after')}
        rec['swing'] = round(float(s), 1)
        rec['before'] = f"{m['sb']}-{m['ob']}"
        rec['after'] = f"{m['sa']}-{m['oa']}"
        result.append({k: rec[k] for k in COLUMNS})
    return result, negative


def game_moments(game_df, season, elo_diff):
    """Moments for one game plus the counts dict (scoring_rows, skipped_late, skipped_bad_delta,
    skipped_no_player; plus baseline_rows and clipped_negative)."""
    raw, counts, _ = _raw_game(game_df, season)
    result, counts['clipped_negative'] = _finish(raw, elo_diff)
    return result, counts


def season_moments(pbp, season):
    """All moments of one season as a DataFrame (COLUMNS), plus summed counts and `games`."""
    counts = dict.fromkeys(_COUNT_KEYS, 0)
    counts['games'] = 0
    raws, elos = [], []
    for gamecode, game in pbp.groupby('Gamecode', sort=True):
        raw, c, _ = _raw_game(game, season)
        counts['games'] += 1
        for k in _COUNT_KEYS:
            counts[k] += c[k]
        raws.extend(raw)
        elos.extend([get_elo_diff(season, int(gamecode))] * len(raw))
    rows, counts['clipped_negative'] = _finish(raws, np.array(elos, dtype=float))
    return pd.DataFrame(rows, columns=COLUMNS), counts


# ── lists ─────────────────────────────────────────────────────

def _clean(value):
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return None if np.isnan(value) else float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if value is pd.NA or (isinstance(value, float) and np.isnan(value)):
        return None
    return value


def _records(df):
    cols = list(df.columns)
    return [{c: _clean(v) for c, v in zip(cols, row)} for row in df.itertuples(index=False, name=None)]


PHASE_RANK = {'FF': 0, 'PO': 1, 'PI': 2, 'RS': 3}


def _order(df):
    """Best first: swing, then phase importance (FF > PO > PI > RS), then the larger pre-shot deficit
    for the scorer, then less time left in the game, then the later season (gamecode: deterministic)."""
    margin = df['before'].str.split('-', n=1, expand=True).astype(int)
    k = df.assign(
        _rank=df['phase'].map(PHASE_RANK).fillna(3),
        _margin=margin[0] - margin[1],
        _left=df['secs_left'] + np.where(df['period'] <= 4, (4 - df['period']) * 600, 0))
    k = k.sort_values(['swing', '_rank', '_margin', '_left', 'season', 'gamecode'],
                      ascending=[False, True, True, True, False, True], kind='mergesort')
    return k.drop(columns=['_rank', '_margin', '_left'])


def _in_phase(df, phase):
    return df if phase == 'ALL' else df[df['phase'] == phase]


def top_moments(df, phase, n=25):
    d = _in_phase(df, phase)
    return _records(_order(d).head(n)) if len(d) else []


def leaders(df, games, phase, scope, n=25, by='wpa'):
    """Top scorers by Scoring WPA (by='wpa') or clutch-time Scoring WPA (by='clutch').

    games: columns player, season, phase, gamecode (box-score appearances). Minimum games within the
    phase filter: ALL career 50 / season 10; a phase career 10 / season 3."""
    d = _in_phase(df, phase)
    if not len(d):
        return []
    g = _in_phase(games, phase).drop_duplicates(['player', 'season', 'gamecode'])
    played = g.groupby('player').size()
    agg = d.assign(_clutch=np.where(d['clutch'], d['swing'], 0.0), _big=(d['swing'] >= BIG_SWING).astype(int)) \
        .groupby('player').agg(wpa=('swing', 'sum'), clutch=('_clutch', 'sum'), big=('_big', 'sum'))
    agg['games'] = played.reindex(agg.index).fillna(0).astype(int)
    minimum = MIN_GAMES[('ALL' if phase == 'ALL' else 'PHASE', scope)]
    agg = agg[agg['games'] >= minimum]
    agg['wpa'] = (agg['wpa'] / 100).round(2)      # wins: sum of swings (pp) / 100
    agg['clutch'] = (agg['clutch'] / 100).round(2)
    if by == 'clutch':
        agg = agg[agg['clutch'] > 0]
    agg = agg.reset_index().sort_values([by, 'wpa', 'player'], ascending=[False, False, True], kind='mergesort').head(n)
    if agg.empty:
        return []
    mine = d[d['player'].isin(agg['player'])]
    ordered = _order(mine)
    best = ordered.groupby('player', sort=False).head(1).set_index('player')
    out = []
    for row in agg.itertuples(index=False):
        p = mine[mine['player'] == row.player]
        latest = p.sort_values(['season', 'gamecode'], ascending=False)['team']
        teams = list(dict.fromkeys(latest))
        best_rec = _records(best.loc[[row.player]].reset_index()[list(df.columns)])[0]
        name = best_rec.get('name') or row.player
        out.append({'player': row.player, 'name': name, 'teams': teams, 'games': int(row.games),
                    'wpa': float(row.wpa), 'clutch': float(row.clutch), 'big': int(row.big), 'best': best_rec})
    return out
