"""Per-game shot battle: expected points per team, a win-probability fit, expected standings, steals.

Pure core (no file I/O).

Method
- Team expected points in a game = sum of xPTS of its field goals + its actual free throws made.
- Expected margin is the home view: home expected points - away expected points.
- P(home wins) = 1 / (1 + exp(-b * margin)): one coefficient b, no intercept, fitted by maximum likelihood.
- Expected standings count regular season (RS) games only; expected wins = sum of win probabilities.
- A steal is a game won by the team with the lower expected margin.
The model sees only where field goals were taken (no turnovers, offensive rebounds or free-throw trips).
"""
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar

B_BOUNDS = (0.001, 2)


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


def win_prob(margin, b):
    """P(home wins) for an expected home margin (scalar or array)."""
    return 1.0 / (1.0 + np.exp(-b * np.asarray(margin, dtype=float))) if np.ndim(margin) else \
        float(1.0 / (1.0 + np.exp(-b * float(margin))))


def fit_win_b(margins, home_won):
    """Maximum-likelihood slope b (no intercept), bounded to 0.001..2."""
    m = np.asarray(margins, dtype=float)
    y = np.asarray(home_won, dtype=float)

    def nll(b):
        z = b * m
        return float(np.sum(np.logaddexp(0, -z) * y + np.logaddexp(0, z) * (1 - y)))

    return float(minimize_scalar(nll, bounds=B_BOUNDS, method='bounded').x)


def _margins(games):
    return (games['hx'] - games['ax']).to_numpy(dtype=float)


def fit_summary(games, b):
    m = _margins(games)
    won = (games['hp'] > games['ap']).to_numpy()
    n = len(games)
    if n == 0:
        return {'b': round(float(b), 4), 'n': 0, 'log_loss': None, 'shot_winner_won': None}
    p = np.clip(win_prob(m, b), 1e-12, 1 - 1e-12)
    ll = float(-np.mean(np.where(won, np.log(p), np.log(1 - p))))
    nz = m != 0
    swin = float(np.mean((m[nz] > 0) == won[nz])) if nz.any() else None
    return {'b': round(float(b), 4), 'n': int(n), 'log_loss': round(ll, 4),
            'shot_winner_won': None if swin is None else round(swin, 4)}


def standings(games, b):
    """Regular-season expected standings, sorted by diff (wins minus expected wins) desc."""
    rs = games[games['phase'] == 'RS']
    acc = {}
    for r in rs.itertuples(index=False):
        m = r.hx - r.ax
        p = float(win_prob(m, b))
        am = r.hp - r.ap
        for team, w, xw, mar, xm in ((r.home, r.hp > r.ap, p, am, m),
                                     (r.away, r.ap > r.hp, 1 - p, -am, -m)):
            a = acc.setdefault(team, [0, 0, 0.0, 0.0, 0.0])
            a[0] += 1
            a[1] += int(w)
            a[2] += xw
            a[3] += mar
            a[4] += xm
    out = [{'team': t, 'gp': a[0], 'w': a[1], 'xw': round(a[2], 1), 'diff': round(a[1] - a[2], 1),
            'margin': round(a[3] / a[0], 1), 'xmargin': round(a[4] / a[0], 1)}
           for t, a in acc.items()]
    out.sort(key=lambda r: (-r['diff'], r['team']))
    return out


def steals(games, b, n, season=None):
    """Games won by the side with the lower expected margin, most negative winner margin first."""
    out = []
    for r in games.itertuples(index=False):
        m = r.hx - r.ax
        home_won = r.hp > r.ap
        xm = m if home_won else -m
        if xm >= 0:
            continue
        out.append({
            'season': season, 'gc': int(r.gc), 'phase': r.phase, 'round': int(r.round),
            'winner': r.home if home_won else r.away, 'loser': r.away if home_won else r.home,
            'wp': int(r.hp if home_won else r.ap), 'lp': int(r.ap if home_won else r.hp),
            'wx': round(float(r.hx if home_won else r.ax), 1),
            'lx': round(float(r.ax if home_won else r.hx), 1),
            'xmargin': round(float(xm), 1), 'p': round(float(win_prob(xm, b)), 3)})
    out.sort(key=lambda r: (r['xmargin'], r['gc']))
    return out[:n]
