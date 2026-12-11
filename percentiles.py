"""Percentile ranking logic for the player percentile cards (pure functions)."""
import math

import pandas as pd

from fetch_player_career_stats import normalize_name
from season_config import season_label

STATS = ['min', 'pts', 'reb', 'ast', 'stl', 'blk', 'tov', 'fg2_pct', 'fg3_pct', 'ft_pct', 'ts_pct', 'pir']
IMPACT = ['rapm', 'wpa', 'tpm40', 'mvp']
LOWER_BETTER = {'tov'}

# stat -> (per-game attempts column, minimum attempts per game)
SHOOTING_LIMITS = {'fg2_pct': ('fg2a_pg', 1.5), 'fg3_pct': ('fg3a_pg', 1.0), 'ft_pct': ('fta_pg', 1.0),
                   'ts_pct': ('fga_pg', 2.0)}
_COUNT_STATS = {'pts': 'pts', 'reb': 'reb', 'ast': 'ast', 'stl': 'stl', 'blk': 'blk', 'tov': 'tov', 'pir': 'pir'}


def _ratio(num, den):
    return (num / den.where(den > 0)) * 100


def season_totals(games):
    """Per-season, per-player per-game stats. Index (season, player_id)."""
    g = games.copy()
    g['player_id'] = g['player_id'].astype(str).str.strip()
    g = g.sort_values(['date', 'gamecode'], kind='stable')
    key = ['season', 'player_id']
    sums = g.groupby(key)[['minutes', 'pts', 'fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta',
                           'reb', 'ast', 'stl', 'blk', 'tov', 'pir']].sum()
    gp = g.groupby(key).size()
    last = g.groupby(key)[['team', 'player_name']].last()
    out = pd.DataFrame({'name': last['player_name'], 'team': last['team'], 'gp': gp})
    out['min'] = sums['minutes'] / gp
    for k, c in _COUNT_STATS.items():
        out[k] = sums[c] / gp
    out['fg2_pct'] = _ratio(sums['fg2m'], sums['fg2a'])
    out['fg3_pct'] = _ratio(sums['fg3m'], sums['fg3a'])
    out['ft_pct'] = _ratio(sums['ftm'], sums['fta'])
    fga = sums['fg2a'] + sums['fg3a']
    out['ts_pct'] = sums['pts'] / (2 * (fga + 0.44 * sums['fta']).where(lambda d: d > 0)) * 100
    out['fg2a_pg'] = sums['fg2a'] / gp
    out['fg3a_pg'] = sums['fg3a'] / gp
    out['fta_pg'] = sums['fta'] / gp
    out['fga_pg'] = fga / gp
    return out[['name', 'team', 'gp'] + STATS + ['fg2a_pg', 'fg3a_pg', 'fta_pg', 'fga_pg']]


def min_gp(gp):
    return max(5, math.ceil(int(gp.max()) / 3))


def percentile(x, peers, lower_better=False, includes_self=True):
    """Mid-rank percentile 0-100 of x among peers (see spec)."""
    n = len(peers) + (0 if includes_self else 1)
    if n <= 1:
        return 100
    if lower_better:
        below = sum(1 for p in peers if p > x)
    else:
        below = sum(1 for p in peers if p < x)
    equal = sum(1 for p in peers if p == x) + (0 if includes_self else 1)
    # floor(100 * (below + 0.5 * (equal - 1)) / (n - 1) + 0.5), in exact integer arithmetic
    d = 2 * (n - 1)
    return (100 * (2 * below + equal - 1) + (n - 1)) // d


def _flat(tot_season):
    if isinstance(tot_season.index, pd.MultiIndex):
        return tot_season.droplevel('season') if 'season' in tot_season.index.names else tot_season.droplevel(0)
    return tot_season


def qualified(tot_season):
    t = _flat(tot_season)
    games = t['gp'] >= min_gp(t['gp'])
    q = pd.DataFrame({'games': games})
    for s in STATS:
        ok = games & t[s].notna()
        if s in SHOOTING_LIMITS:
            col, lim = SHOOTING_LIMITS[s]
            ok = ok & (t[col] >= lim)
        q[s] = ok
    return q


def all_pool(totals, seasons):
    pool = {s: [] for s in STATS}
    for season in seasons:
        if season not in totals.index.get_level_values('season'):
            continue
        t = totals.xs(season, level='season')
        q = qualified(t)
        for s in STATS:
            pool[s].extend(float(v) for v in t.loc[q[s], s])
    return pool


def _clean(name):
    return ''.join(normalize_name(name).split())


def match_impact(dashboard, names_by_code):
    steps = [lambda n: n, normalize_name, _clean]
    lookups = []
    for f in steps:
        d = {}
        for code, name in names_by_code.items():
            d.setdefault(f(name), set()).add(code)
        lookups.append(d)

    def find(name):
        for f, d in zip(steps, lookups):
            codes = d.get(f(name))
            if codes:
                return next(iter(codes)) if len(codes) == 1 else None
        return None

    def num(v):
        return None if v is None or (isinstance(v, float) and math.isnan(v)) else float(v)

    impact, unmatched = {}, []
    for rows, field, key in ((dashboard.get('rapm') or [], 'RAPM', 'rapm'),
                             (dashboard.get('tpm') or [], 'tpm_40', 'tpm40')):
        for r in rows:
            name = r.get('player')
            if name is None:
                continue
            code = find(name)
            if code is None:
                if name not in unmatched:
                    unmatched.append(name)
                continue
            v = num(r.get(field))
            if v is not None:
                impact.setdefault(code, {})[key] = v
    for r in dashboard.get('player_stats') or []:
        code = r.get('code')
        for field, key in (('wpa', 'wpa'), ('mvp_score', 'mvp')):
            v = num(r.get(field))
            if code is not None and v is not None:
                impact.setdefault(code, {})[key] = v
    return impact, unmatched


def _r1(v):
    if v is None:
        return None
    v = float(v)
    return None if math.isnan(v) else round(v, 1)


def season_payload(season, tot_season, pool, pool_info, in_pool, impact, positions):
    t = _flat(tot_season)
    q = qualified(t)
    mg = min_gp(t['gp'])
    peers = {'season': int(q['games'].sum()), 'all': pool_info['all'], 'all_range': pool_info['all_range']}
    out = {'season': season, 'label': season_label(season), 'min_gp': mg, 'stats': list(STATS)}
    if impact is not None:
        out['impact'] = list(IMPACT)
    if positions is not None:
        counts = {}
        for code in t.index[q['games']]:
            pos = positions.get(code)
            if pos:
                counts[pos] = counts.get(pos, 0) + 1
        peers['position'] = counts
    out['peers'] = peers

    def peer_vals(stat, mask):
        return [float(v) for v in t.loc[mask & q[stat], stat]]

    imp = impact or {}
    games_q = q['games']
    players = {}
    for code in sorted(t.index):
        r = t.loc[code]
        ok = bool(games_q[code])
        pos = positions.get(code) if positions is not None else None
        e = {'name': r['name'], 'team': r['team'], 'gp': int(r['gp'])}
        if positions is not None:
            e['pos'] = pos
        e['ok'] = ok
        e['v'] = [_r1(r[s]) for s in STATS]
        s_r, a_r, p_r = [], [], []
        for s in STATS:
            if not (ok and q.loc[code, s]):
                s_r.append(None), a_r.append(None), p_r.append(None)
                continue
            lb = s in LOWER_BETTER
            x = float(r[s])
            s_r.append(percentile(x, peer_vals(s, games_q), lb))
            a_r.append(percentile(x, pool.get(s, []), lb, includes_self=in_pool))
            if positions is not None and pos:
                same = pd.Series([positions.get(c) == pos for c in t.index], index=t.index)
                p_r.append(percentile(x, peer_vals(s, same), lb))
            else:
                p_r.append(None)
        e['s'], e['a'] = s_r, a_r
        if positions is not None:
            e['p'] = p_r
        if impact is not None:
            vals = imp.get(code, {})
            e['iv'] = [_r1(vals.get(k)) for k in IMPACT]
            is_r, ip_r = [], []
            for k in IMPACT:
                x = vals.get(k)
                if not ok or x is None:
                    is_r.append(None), ip_r.append(None)
                    continue
                peers_all = [imp[c][k] for c in t.index[games_q] if k in imp.get(c, {})]
                is_r.append(percentile(x, peers_all))
                if pos:
                    peers_pos = [imp[c][k] for c in t.index[games_q]
                                 if k in imp.get(c, {}) and positions.get(c) == pos]
                    ip_r.append(percentile(x, peers_pos))
                else:
                    ip_r.append(None)
            e['is'], e['ip'] = is_r, ip_r
        players[code] = e
    out['players'] = players
    return out
