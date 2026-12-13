"""Scoring check for the expected-points (xPTS) model: pure helpers (no file I/O); evaluate_xpts.py reads and reports.

Two checks, reusable for any candidate change to the model:
- Per shot, leave-one-season-out: each season's shots are scored with make rates from every other season
  (log loss and Brier score of make/miss).
- Per game, predictive: within each team-season (regular season, RS + TS), games ordered by date and split in
  two halves; a margin measure's first-half mean is correlated with the second half's actual margin and win share.
"""
import numpy as np
import pandas as pd

import shot_quality as sq
from shot_games import REGULAR_PHASES

CLIP = 1e-6
MIN_GAMES = 6
DEFAULT_FT_PCT = 0.75
SPLIT_COLS = ['season', 'team', 'first', 'second_margin', 'second_win']


def loso_rates(counts_by_season, season, keys=None):
    """Make rate per bin from every season but `season`: DataFrame[*keys, rate].

    counts_by_season: season -> DataFrame[*keys, att, made] (keys default value, sector, dbin; must include value).
    Every bin seen in any season (the held-out one included) gets a row; a bin with no attempts in the other
    seasons falls back to the other seasons' make rate for its value."""
    keys = list(sq.KEYS if keys is None else keys)
    others = [c for s, c in counts_by_season.items() if s != season]
    if not others:
        raise ValueError('no other seasons to take rates from')
    pool = pd.concat(others, ignore_index=True).groupby(keys, as_index=False)[['att', 'made']].sum()
    by_value = pool.groupby('value')[['att', 'made']].sum()
    value_rate = (by_value['made'] / by_value['att']).to_dict()
    overall = pool['made'].sum() / pool['att'].sum()
    bins = pd.concat([c[keys] for c in counts_by_season.values()], ignore_index=True).drop_duplicates()
    out = bins.merge(pool, on=keys, how='left')
    fallback = out['value'].map(value_rate).fillna(overall)
    rate = (out['made'] / out['att']).where(out['att'] > 0)
    out['rate'] = rate.fillna(fallback).astype(float)
    return out[keys + ['rate']].sort_values(keys).reset_index(drop=True)


def shot_scores(made, prob):
    """{log_loss, brier, n} of make/miss outcomes against make probabilities (clipped to [1e-6, 1 - 1e-6])."""
    y = np.asarray(made, dtype=float)
    p = np.clip(np.asarray(prob, dtype=float), CLIP, 1 - CLIP)
    n = int(len(y))
    if n == 0:
        return {'log_loss': None, 'brier': None, 'n': 0}
    ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    return {'log_loss': ll, 'brier': float(np.mean((p - y) ** 2)), 'n': n}


def half_split(team_games, measure, min_games=MIN_GAMES):
    """First-half mean of `measure` vs second-half actual margin and win share, per team-season.

    team_games: one row per team-game with season, team, gamecode, date, phase, margin, won and `measure`.
    Regular season only (RS + TS); games ordered by date then gamecode; the first half is the first n // 2 games.
    Team-seasons with fewer than min_games regular-season games are skipped."""
    tg = team_games[team_games['phase'].isin(REGULAR_PHASES)].copy()
    tg['_date'] = pd.to_datetime(tg['date'])
    tg = tg.sort_values(['season', 'team', '_date', 'gamecode'])
    rows = []
    for (season, team), g in tg.groupby(['season', 'team'], sort=True):
        n = len(g)
        if n < min_games:
            continue
        first, second = g.iloc[:n // 2], g.iloc[n // 2:]
        rows.append({'season': season, 'team': team, 'first': float(first[measure].mean()),
                     'second_margin': float(second['margin'].mean()),
                     'second_win': float(second['won'].astype(float).mean())})
    return pd.DataFrame(rows, columns=SPLIT_COLS)


def team_game_measures(games, ft, ft_pct, season):
    """One row per team-game: season, team, gamecode, date, phase, margin, won, cur, xft.

    games: shot_games.game_rows output (home view; hx and ax include actual free throws made).
    ft: DataFrame[gamecode, team, date, ftm, fta] from the box scores.
    margin = actual margin; cur = current expected margin (field-goal xPTS + actual free throws made);
    xft = expected margin with expected free throws (field-goal xPTS + fta * ft_pct)."""
    f = ft.set_index(['gamecode', 'team'])
    rows = []
    for g in games.itertuples(index=False):
        h, a = f.loc[(g.gc, g.home)], f.loc[(g.gc, g.away)]
        hx_ft = g.hx - h['ftm'] + h['fta'] * ft_pct
        ax_ft = g.ax - a['ftm'] + a['fta'] * ft_pct
        for team, sign in ((g.home, 1), (g.away, -1)):
            rows.append({'season': season, 'team': team, 'gamecode': g.gc, 'date': h['date'], 'phase': g.phase,
                         'margin': sign * (g.hp - g.ap), 'won': sign * (g.hp - g.ap) > 0,
                         'cur': sign * (g.hx - g.ax), 'xft': sign * (hx_ft - ax_ft)})
    return pd.DataFrame(rows, columns=['season', 'team', 'gamecode', 'date', 'phase', 'margin', 'won', 'cur', 'xft'])


def pearson(x, y):
    """Correlation of x and y, or None with fewer than 3 points or no spread."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if len(x) < 3 or x.std() == 0 or y.std() == 0:
        return None
    return float(np.corrcoef(x, y)[0, 1])


def bootstrap_r_diff(a, b, target, n_boot=2000, seed=0):
    """Paired bootstrap of r(b, target) - r(a, target) over rows (team-seasons): {diff, lo, hi, share_ge0}.

    lo and hi are the 2.5th and 97.5th percentiles; share_ge0 is the share of resamples with b at least a."""
    a, b, t = (np.asarray(v, dtype=float) for v in (a, b, target))
    rng = np.random.default_rng(seed)
    n = len(t)
    diffs = np.empty(n_boot)
    for i in range(n_boot):
        idx = rng.integers(0, n, n)
        diffs[i] = np.corrcoef(b[idx], t[idx])[0, 1] - np.corrcoef(a[idx], t[idx])[0, 1]
    return {'diff': pearson(b, t) - pearson(a, t), 'lo': float(np.percentile(diffs, 2.5)),
            'hi': float(np.percentile(diffs, 97.5)), 'share_ge0': float(np.mean(diffs >= 0))}


def league_ft_pct(box):
    """League free-throw percentage: sum of ftm / sum of fta (DEFAULT_FT_PCT when there are no attempts)."""
    fta = float(pd.to_numeric(box['fta'], errors='coerce').fillna(0).sum())
    if fta <= 0:
        return DEFAULT_FT_PCT
    return float(pd.to_numeric(box['ftm'], errors='coerce').fillna(0).sum()) / fta
