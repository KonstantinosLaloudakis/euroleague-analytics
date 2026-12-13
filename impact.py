"""
Impact core: box-score-informed RAPM by player code, and wins added.

Pure functions only (no file I/O); build_impact.py and calculate_rapm.py feed
them stints and box-score rows.

Method (two-pass, ported from the original calculate_rapm.py):
  1. Pass 1: Ridge(alpha=100) on overall margin per 100 and on the O/D split.
  2. A box-score model (Ridge alpha=10, trained on pass-1 estimates for players
     with >= 50 box minutes) predicts a prior per player (0 if no box row, or
     for everyone when fewer than 30 players match).
  3. Pass 2: RidgeCV regularises toward that prior (fit on y - X @ prior).

Stint shape: dict(a, b, pa, pb, poss, home) where `poss` is COMBINED possessions
(both teams, as written by lineup_utils.extract_stints). fit_rapm halves it to
team possessions, so ratings are net points per 100 team possessions and the
reported `poss` is team possessions on court.

Wins added (units: rapm in points per 100 possessions, poss in possessions):
    wins_added = (rapm - replacement) * poss / 100 / points_per_win
"""

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.linear_model import Ridge, RidgeCV

BOX_FEATURES = [
    'pts_per_min', 'ast_per_min', 'orb_per_min', 'drb_per_min',
    'stl_per_min', 'blk_per_min', 'tov_per_min',
    'fga_per_min', 'ts_pct',
]
# Denser between 1000 and 10000 (tuning step 2, 2026-12-12): with only 1000 and 5000 the modal pick was 5000,
# which dropped Diamantidis out of the career top 30; the seasons' CV picks spread over 1500-7500 here.
ALPHAS = [0.01, 0.1, 1, 10, 50, 100, 500, 1000, 1500, 2000, 3000, 5000, 7500, 10000]
ALPHA_PASS1 = 100
ALPHA_PRIOR = 10
PRIOR_MIN_PLAYERS = 30
FALLBACK_REPLACEMENT = -2.0


def box_features(box, min_minutes=50):
    """Per-minute box rates keyed by player_id, summed over all rows given."""
    cols = ['minutes', 'pts', 'fg2a', 'fg3a', 'fta', 'oreb', 'dreb', 'ast', 'stl', 'tov', 'blk']
    tot = box.groupby('player_id')[cols].sum()
    tot = tot[tot['minutes'] >= min_minutes]
    out = {}
    for pid, r in tot.iterrows():
        m = float(r['minutes'])
        fga = float(r['fg2a'] + r['fg3a'])
        tsa = fga + 0.44 * float(r['fta'])
        out[pid] = {
            'pts_per_min': r['pts'] / m,
            'ast_per_min': r['ast'] / m,
            'orb_per_min': r['oreb'] / m,
            'drb_per_min': r['dreb'] / m,
            'stl_per_min': r['stl'] / m,
            'blk_per_min': r['blk'] / m,
            'tov_per_min': r['tov'] / m,
            'fga_per_min': fga / m,
            'ts_pct': float(r['pts']) / (2 * tsa) if tsa > 0 else 0.0,
        }
    return out


def _build_prior(codes, target, feats):
    """Fit box features -> pass-1 rating; return (prior per code, R^2 or None)."""
    idx = [i for i, c in enumerate(codes) if c in feats]
    if len(idx) < PRIOR_MIN_PLAYERS:
        return np.zeros(len(codes)), None
    X = np.array([[feats[codes[i]][f] for f in BOX_FEATURES] for i in idx])
    model = Ridge(alpha=ALPHA_PRIOR, fit_intercept=True).fit(X, target[idx])
    r2 = float(model.score(X, target[idx]))
    prior = np.zeros(len(codes))
    prior[idx] = model.predict(X)
    return prior, r2


def _informed_ridge(X, y, w, prior_players, n_players, alpha=None):
    """Ridge centred on the prior. alpha None: RidgeCV picks it; a number: plain Ridge at that alpha."""
    prior_vec = np.concatenate([prior_players, np.zeros(X.shape[1] - n_players)])
    if alpha is None:
        ridge = RidgeCV(alphas=ALPHAS, cv=5, fit_intercept=True)
    else:
        ridge = Ridge(alpha=alpha, fit_intercept=True)
    ridge.fit(X, y - X.dot(prior_vec), sample_weight=w)
    used = float(ridge.alpha_) if alpha is None else float(alpha)
    return prior_vec + ridge.coef_, used


def fit_rapm(stints, feats, alpha=None):
    """Two-pass box-informed RAPM. Returns (per-player DataFrame, info dict).

    The pass-2 fit is the O/D one: orapm and drapm come from it and rapm = orapm + drapm exactly. alpha None
    cross-validates it (RidgeCV over ALPHAS); a number fixes it so seasons are comparable. info['alpha'] is the
    alpha used (info['alpha_od'] is kept equal to it). The `prior` column is the overall box prior (pass-1
    overall rating predicted from box features); the O/D fit is centred on the O and D priors.
    """
    # Stints keep raw possessions (zero or negative for rebound-only stretches): no weight, no rate.
    stints = [s for s in stints if s['poss'] > 0]
    codes = sorted({p for s in stints for p in s['a'] + s['b']})
    p2i = {c: i for i, c in enumerate(codes)}
    n, ns = len(codes), len(stints)

    # Overall matrix: +1 side A, -1 side B, last column = home court.
    r, c, v = [], [], []
    y, w = np.zeros(ns), np.zeros(ns)
    poss_on = np.zeros(n)
    # O/D matrix: row 1 = A's offence (A off cols, B def cols), row 2 = B's.
    ro, co, vo = [], [], []
    y_od, w_od = np.zeros(2 * ns), np.zeros(2 * ns)
    for i, s in enumerate(stints):
        poss = s['poss'] / 2  # combined -> team possessions
        y[i] = (s['pa'] - s['pb']) / poss * 100
        w[i] = poss
        ia = [p2i[p] for p in s['a']]
        ib = [p2i[p] for p in s['b']]
        for j in ia:
            r.append(i); c.append(j); v.append(1.0)
            poss_on[j] += poss
            ro.append(2 * i); co.append(j); vo.append(1.0)
            ro.append(2 * i + 1); co.append(n + j); vo.append(1.0)
        for j in ib:
            r.append(i); c.append(j); v.append(-1.0)
            poss_on[j] += poss
            ro.append(2 * i + 1); co.append(j); vo.append(1.0)
            ro.append(2 * i); co.append(n + j); vo.append(1.0)
        h = s['home']
        if h:
            r.append(i); c.append(n); v.append(float(h))
            ro.append(2 * i); co.append(2 * n); vo.append(float(h))
            ro.append(2 * i + 1); co.append(2 * n); vo.append(float(-h))
        y_od[2 * i] = s['pa'] / poss * 100
        y_od[2 * i + 1] = s['pb'] / poss * 100
        w_od[2 * i] = w_od[2 * i + 1] = poss

    X = csr_matrix((v, (r, c)), shape=(ns, n + 1))
    X_od = csr_matrix((vo, (ro, co)), shape=(2 * ns, 2 * n + 1))

    # Pass 1: noisy, low-regularisation estimates to train the box prior.
    p1 = Ridge(alpha=ALPHA_PASS1).fit(X, y, sample_weight=w).coef_[:n]
    p1_od = Ridge(alpha=ALPHA_PASS1).fit(X_od, y_od, sample_weight=w_od).coef_
    p1_o, p1_d = p1_od[:n], -p1_od[n:2 * n]

    basic = RidgeCV(alphas=ALPHAS, cv=5).fit(X, y, sample_weight=w).coef_[:n]

    prior, r2 = _build_prior(codes, p1, feats)
    prior_o, _ = _build_prior(codes, p1_o, feats)
    prior_d, _ = _build_prior(codes, p1_d, feats)

    # Pass 2: regularise toward the prior (D prior negated to points-allowed scale).
    coef_od, alpha_used = _informed_ridge(X_od, y_od, w_od, np.concatenate([prior_o, -prior_d]), 2 * n, alpha)

    df = pd.DataFrame({
        'code': codes,
        'rapm': coef_od[:n] - coef_od[n:2 * n],
        'orapm': coef_od[:n],
        'drapm': -coef_od[n:2 * n],
        'rapm_basic': basic,
        'prior': prior,
        'poss': poss_on,
    })
    info = {'hca': float(coef_od[2 * n]), 'alpha': alpha_used, 'alpha_od': alpha_used,
            'prior_r2': r2, 'n_stints': ns, 'n_players': n}
    return df, info


def points_per_win(team_seasons):
    """No-intercept fit of (wins - games/2) on total point differential."""
    x = team_seasons['diff'].to_numpy(float)
    y = (team_seasons['wins'] - team_seasons['games'] / 2).to_numpy(float)
    wpp = float((x @ y) / (x @ x))
    ss_tot = float((y ** 2).sum())
    r2 = 1 - float(((y - wpp * x) ** 2).sum()) / ss_tot if ss_tot > 0 else 0.0
    return {'wins_per_point': wpp, 'points_per_win': 1 / wpp, 'r2': r2, 'n': int(len(x))}


def replacement_level(rows, bench_rank=10):
    """Possession-weighted mean rapm of players ranked below bench_rank by minutes in their team-season."""
    rank = rows.groupby(['season', 'team'])['min'].rank(method='first', ascending=False)
    bench = rows[rank > bench_rank]
    return float(np.average(bench['rapm'], weights=bench['poss']))


def resolve_replacement(measured):
    if -5 <= measured <= -0.5:
        return measured, 'measured'
    return FALLBACK_REPLACEMENT, 'fallback'


def wins_added(rapm, poss, replacement, points_per_win):
    return (rapm - replacement) * poss / 100 / points_per_win
