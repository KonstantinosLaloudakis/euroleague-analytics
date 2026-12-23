"""Per-game shot battle: expected points per team, a win-probability fit, expected standings, steals.

Pure core (no file I/O).

Method
- Team expected points in a game = sum of xPTS of its field goals + its actual free throws made.
- Expected margin is the home view: home expected points - away expected points.
- P(home wins) = 1 / (1 + exp(-(a + b * margin))): home-court term a and slope b, fitted jointly by maximum
  likelihood. Final Four games (FF) are at a neutral court, so they get no home term (a = 0), in the fit and in p.
- Expected standings count the regular season: RS plus TS (the Top 16, the second group stage up to 2015-16).
  Expected wins = sum of win probabilities.
- A steal is a game won by a team whose expected margin was at most -STEAL_MIN (a clearly lost shot battle).
- Three-point luck = a team's points above expectation on threes minus its opponents', per regular-season game,
  measured against the league's own average that season. It mostly fades (making_carry), so the adjusted margin
  keeps only THREE_KEEP of it.
The model sees only where field goals were taken (no turnovers, offensive rebounds or free-throw trips).
"""
import numpy as np
import pandas as pd
from scipy.optimize import minimize

B_BOUNDS = (0.001, 2)
A_BOUNDS = (-2, 2)
NEUTRAL_PHASES = ('FF',)
REGULAR_PHASES = ('RS', 'TS')
# Share of three-point luck kept in the adjusted margin. Walk-forward over 2013-14 to 2025-26, the weight that
# predicts later games best is 0.4 to 0.6 every season (superpowers/reports/2026-12-23-three-point-luck.md).
# The Oracle uses it too (oracle_model.forecast_net): after changing it, refit with fit_oracle_model.py.
THREE_KEEP = 0.5
MIN_CARRY_GAMES = 6   # regular-season games a team needs for making_carry
STEAL_MIN = 2   # expected-point gap a winner must have trailed by (same as ShotBattle.EVEN on the pages)


def team_games(box):
    """One row per team-game: gamecode, team, opp, home, phase, round, pts, ftm."""
    g = box.groupby(['gamecode', 'team'], sort=False).agg(
        opp=('opp', 'first'), home=('home', 'first'), phase=('phase', 'first'),
        round=('round', 'first'), pts=('team_pts', 'first'), ftm=('ftm', 'sum')).reset_index()
    return g[['gamecode', 'team', 'opp', 'home', 'phase', 'round', 'pts', 'ftm']]


def game_rows(shots, tg):
    """One row per game with shot data for both teams, and the number of skipped games."""
    s = shots.groupby(['Gamecode', 'team']).agg(
        xs=('xpts', 'sum'), ps=('pts', 'sum'), fga=('xpts', 'size')).reset_index()
    s = s.set_index(['Gamecode', 'team'])
    rows, skipped = [], 0
    for gc, grp in tg.groupby('gamecode', sort=True):
        h = grp[grp['home'].astype(bool)]
        a = grp[~grp['home'].astype(bool)]
        if len(h) != 1 or len(a) != 1:
            skipped += 1
            continue
        h, a = h.iloc[0], a.iloc[0]
        if (gc, h['team']) not in s.index or (gc, a['team']) not in s.index:
            skipped += 1
            continue
        hs, as_ = s.loc[(gc, h['team'])], s.loc[(gc, a['team'])]
        rows.append({
            'gc': int(gc), 'phase': h['phase'], 'round': int(h['round']),
            'home': h['team'], 'away': a['team'],
            'hp': int(h['pts']), 'ap': int(a['pts']),
            'hx': float(hs['xs'] + h['ftm']), 'ax': float(as_['xs'] + a['ftm']),
            'hfga': int(hs['fga']), 'afga': int(as_['fga']),
            'hq': float(hs['xs'] / hs['fga']), 'aq': float(as_['xs'] / as_['fga']),
            'hm': float((hs['ps'] - hs['xs']) / hs['fga']),
            'am': float((as_['ps'] - as_['xs']) / as_['fga']),
        })
    cols = ['gc', 'phase', 'round', 'home', 'away', 'hp', 'ap', 'hx', 'ax',
            'hfga', 'afga', 'hq', 'aq', 'hm', 'am']
    return pd.DataFrame(rows, columns=cols), skipped


def win_prob(margin, b, a=0.0):
    """P(home wins) for an expected home margin and home term a (each scalar or array)."""
    z = a + b * np.asarray(margin, dtype=float)
    p = 1.0 / (1.0 + np.exp(-z))
    return float(p) if np.ndim(p) == 0 else p


def home_terms(phases, a):
    """Per-game home term: a, or 0 for neutral-court phases (Final Four)."""
    return np.where(np.isin(np.asarray(phases), NEUTRAL_PHASES), 0.0, float(a))


def fit_win(margins, home_won, neutral):
    """Maximum-likelihood (a, b): home term a (not applied to neutral rows) and slope b (bounded to 0.001..2)."""
    m = np.asarray(margins, dtype=float)
    y = np.asarray(home_won, dtype=float)
    h = 1.0 - np.asarray(neutral, dtype=float)

    def nll(theta):
        z = theta[0] * h + theta[1] * m
        return float(np.sum(np.logaddexp(0, -z) * y + np.logaddexp(0, z) * (1 - y)))

    r = minimize(nll, [0.0, 0.05], method='L-BFGS-B', bounds=[A_BOUNDS, B_BOUNDS])
    return float(r.x[0]), float(r.x[1])


def _margins(games):
    return (games['hx'] - games['ax']).to_numpy(dtype=float)


def fit_summary(games, b, a):
    m = _margins(games)
    won = (games['hp'] > games['ap']).to_numpy()
    n = len(games)
    head = {'a': round(float(a), 4), 'b': round(float(b), 4)}
    if n == 0:
        return {**head, 'n': 0, 'log_loss': None, 'shot_winner_won': None}
    p = np.clip(win_prob(m, b, home_terms(games['phase'], a)), 1e-12, 1 - 1e-12)
    ll = float(-np.mean(np.where(won, np.log(p), np.log(1 - p))))
    nz = m != 0
    swin = float(np.mean((m[nz] > 0) == won[nz])) if nz.any() else None
    return {**head, 'n': int(n), 'log_loss': round(ll, 4),
            'shot_winner_won': None if swin is None else round(swin, 4)}


def standings(games, b, a):
    """Regular-season (RS and TS) expected standings, sorted by diff (wins minus expected wins) desc."""
    rs = games[games['phase'].isin(REGULAR_PHASES)]
    acc = {}
    for r, ai in zip(rs.itertuples(index=False), home_terms(rs['phase'], a)):
        m = r.hx - r.ax
        p = win_prob(m, b, ai)
        am = r.hp - r.ap
        for team, w, xw, mar, xm in ((r.home, r.hp > r.ap, p, am, m),
                                     (r.away, r.ap > r.hp, 1 - p, -am, -m)):
            t = acc.setdefault(team, [0, 0, 0.0, 0.0, 0.0])
            t[0] += 1
            t[1] += int(w)
            t[2] += xw
            t[3] += mar
            t[4] += xm
    out = [{'team': team, 'gp': t[0], 'w': t[1], 'xw': round(t[2], 1), 'diff': round(t[1] - t[2], 1),
            'margin': round(t[3] / t[0], 1), 'xmargin': round(t[4] / t[0], 1)}
           for team, t in acc.items()]
    out.sort(key=lambda r: (-r['diff'], r['team']))
    return out


def steals(games, b, a, n, season=None):
    """Games won by the side with the lower expected margin, most negative winner margin first.

    p is the winner's win probability (home term included, none in the Final Four)."""
    out = []
    for r, ai in zip(games.itertuples(index=False), home_terms(games['phase'], a)):
        m = r.hx - r.ax
        ph = win_prob(m, b, ai)
        home_won = r.hp > r.ap
        xm = m if home_won else -m
        if xm > -STEAL_MIN:
            continue
        out.append({
            'season': season, 'gc': int(r.gc), 'phase': r.phase, 'round': int(r.round),
            'winner': r.home if home_won else r.away, 'loser': r.away if home_won else r.home,
            'wp': int(r.hp if home_won else r.ap), 'lp': int(r.ap if home_won else r.hp),
            'wx': round(float(r.hx if home_won else r.ax), 1),
            'lx': round(float(r.ax if home_won else r.hx), 1),
            'xmargin': round(float(xm), 1), 'p': round(ph if home_won else 1 - ph, 3)})
    out.sort(key=lambda r: (r['xmargin'], r['gc']))
    return out[:n]


def making_games(shots, games):
    """One row per regular-season team-game in play order: team, margin, won, and for threes and twos the points
    above expectation of the team (own3, own2) and of its opponent (opp3, opp2), plus threes made and taken.

    Points above expectation are relative to the season's average per shot of that value, so a season sums to 0."""
    s = shots[['Gamecode', 'team', 'value', 'made', 'pts', 'xpts']].copy()
    s['above'] = s['pts'] - s['xpts']
    s['above'] -= s.groupby('value')['above'].transform('mean')
    t = s.groupby(['Gamecode', 'team', 'value']).agg(above=('above', 'sum'), made=('made', 'sum'), att=('made', 'size'))
    rs = games[games['phase'].isin(REGULAR_PHASES)].copy()
    rs['_p'] = rs['phase'].map(REGULAR_PHASES.index)
    rows = []

    def get(gc, team, value):
        return t.loc[(gc, team, value)] if (gc, team, value) in t.index else {'above': 0.0, 'made': 0, 'att': 0}

    for r in rs.sort_values(['_p', 'round', 'gc']).itertuples(index=False):
        for team, opp, margin in ((r.home, r.away, r.hp - r.ap), (r.away, r.home, r.ap - r.hp)):
            o3, d3 = get(r.gc, team, 3), get(r.gc, opp, 3)
            rows.append({'team': team, 'margin': int(margin), 'won': margin > 0,
                         'own3': float(o3['above']), 'opp3': float(d3['above']),
                         'own2': float(get(r.gc, team, 2)['above']), 'opp2': float(get(r.gc, opp, 2)['above']),
                         'm3': int(o3['made']), 'a3': int(o3['att']), 'om3': int(d3['made']), 'oa3': int(d3['att'])})
    return pd.DataFrame(rows, columns=['team', 'margin', 'won', 'own3', 'opp3', 'own2', 'opp2',
                                       'm3', 'a3', 'om3', 'oa3'])


def three_luck(mg, keep=THREE_KEEP):
    """Per team from making_games, luckiest first. Points per game: margin, own (its threes), opp (its opponents'
    threes, positive = they shot below expectation), luck = own + opp, adj = margin - (1 - keep) * luck.
    p3 and opp_p3 are three-point percentages (None with no attempts)."""
    out = []
    for team, g in mg.groupby('team', sort=True):
        n = len(g)
        own, opp, margin = g['own3'].sum() / n, -g['opp3'].sum() / n, g['margin'].sum() / n
        a3, oa3 = int(g['a3'].sum()), int(g['oa3'].sum())
        out.append({'team': team, 'gp': n, 'w': int(g['won'].sum()), 'margin': round(float(margin), 2),
                    'own': round(float(own), 2), 'opp': round(float(opp), 2), 'luck': round(float(own + opp), 2),
                    'adj': round(float(margin - (1 - keep) * (own + opp)), 2),
                    'p3': round(100 * int(g['m3'].sum()) / a3, 1) if a3 else None,
                    'opp_p3': round(100 * int(g['om3'].sum()) / oa3, 1) if oa3 else None})
    out.sort(key=lambda r: (-r['luck'], r['team']))
    return out


def three_pct(mg):
    """League three-point percentage over the making_games rows, or None with no attempts."""
    att = int(mg['a3'].sum())
    return round(100 * int(mg['m3'].sum()) / att, 1) if att else None


def making_carry(by_season):
    """How much of a team's points above expectation carries over within a season: correlation of the per-game
    mean in the first half of its regular season with the second half, over all team-seasons with at least
    MIN_CARRY_GAMES games. {own3, opp3, own2, opp2: {r, n}}; r is None with fewer than 3 team-seasons
    or no spread."""
    cols = ['own3', 'opp3', 'own2', 'opp2']
    first, second = [], []
    for mg in by_season:
        for _, g in mg.groupby('team', sort=True):
            n = len(g)
            if n >= MIN_CARRY_GAMES:
                first.append(g[cols].iloc[:n // 2].mean().to_numpy())
                second.append(g[cols].iloc[n // 2:].mean().to_numpy())
    n = len(first)
    if n < 3:
        return {c: {'r': None, 'n': n} for c in cols}
    a, b = np.array(first), np.array(second)
    out = {}
    for i, c in enumerate(cols):
        flat = a[:, i].std() == 0 or b[:, i].std() == 0
        out[c] = {'r': None if flat else round(float(np.corrcoef(a[:, i], b[:, i])[0, 1]), 3), 'n': n}
    return out
