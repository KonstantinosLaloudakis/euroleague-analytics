"""Historical twins: pure helpers (no file I/O).

Turns official per-game box scores into one profile per eligible player-season, z-scores each
feature within its season, and finds the closest seasons by other players. ``build_twins.py``
does the reading and writing.
"""
import numpy as np
import pandas as pd

MIN_GP = 15
MIN_MPG = 10
TOP = 5
PAIR_SAMPLE = 20000
PRIORS = {'fg2': 50, 'fg3': 50, 'ft': 30}

PER40 = ['pts', 'fg2a', 'fg3a', 'fta', 'oreb', 'dreb', 'ast', 'tov', 'stl', 'blk', 'pf', 'fd']
FEATURES = PER40 + ['fg2_pct', 'fg3_pct', 'ft_pct', 'mpg']

_SUMMED = PER40 + ['fg2m', 'fg3m', 'ftm', 'minutes', 'reb']
_PCT = {'fg2_pct': ('fg2m', 'fg2a', 'fg2'), 'fg3_pct': ('fg3m', 'fg3a', 'fg3'), 'ft_pct': ('ftm', 'fta', 'ft')}
_IDENTITY = ['name', 'team', 'gp', 'ppg', 'rpg', 'apg']


def season_profiles(games):
    """One row per eligible (player_id, season): identity and per-game line plus the FEATURES."""
    played = games[games['minutes'] > 0].sort_values(['date', 'gamecode'], kind='stable')
    if played.empty:
        return pd.DataFrame(columns=['player_id', 'season'] + _IDENTITY + FEATURES)
    keys = ['player_id', 'season']
    grouped = played.groupby(keys, sort=True)
    totals = grouped[_SUMMED].sum()
    totals['gp'] = grouped.size()
    totals['name'] = grouped['player_name'].last()
    totals['team'] = grouped['team'].agg(lambda s: '/'.join(dict.fromkeys(s)))
    totals = totals.reset_index()
    totals['mpg'] = totals['minutes'] / totals['gp']
    totals = totals[(totals['gp'] >= MIN_GP) & (totals['mpg'] >= MIN_MPG)].reset_index(drop=True)
    if totals.empty:
        return pd.DataFrame(columns=keys + _IDENTITY + FEATURES)

    for stat in PER40:
        totals[stat + '_p40'] = totals[stat] / totals['minutes'] * 40
    league = totals.groupby('season')[['fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta']].transform('sum')
    out = totals[keys + ['name', 'team', 'gp']].copy()
    out['ppg'] = totals['pts'] / totals['gp']
    out['rpg'] = totals['reb'] / totals['gp']
    out['apg'] = totals['ast'] / totals['gp']
    for stat in PER40:
        out[stat] = totals[stat + '_p40']
    for name, (made, att, prior) in _PCT.items():
        rate = (league[made] / league[att].where(league[att] > 0)).fillna(0)
        k = PRIORS[prior]
        out[name] = (totals[made] + k * rate) / (totals[att] + k)
    out['mpg'] = totals['mpg']
    return out[keys + _IDENTITY + FEATURES].reset_index(drop=True)


def zscores(profiles):
    """Within-season z-scores of FEATURES, shape (rows, 16); SD 0 or a single row gives 0."""
    X = profiles[FEATURES].to_numpy(dtype=float)
    Z = np.zeros_like(X)
    seasons = profiles['season'].to_numpy()
    for season in np.unique(seasons):
        sel = seasons == season
        block = X[sel]
        sd = block.std(axis=0)
        safe = np.where(sd > 0, sd, 1.0)
        Z[sel] = np.where(sd > 0, (block - block.mean(axis=0)) / safe, 0.0)
    return Z


def pair_scale(Z, candidate_mask):
    """D: median distance between random pairs of distinct candidate seasons (seed 0)."""
    idx = np.flatnonzero(candidate_mask)
    m = len(idx)
    if m < 2:
        return 1.0
    rng = np.random.default_rng(0)
    first = rng.integers(0, m, PAIR_SAMPLE)
    second = (first + 1 + rng.integers(0, m - 1, PAIR_SAMPLE)) % m
    d = np.linalg.norm(Z[idx[first]] - Z[idx[second]], axis=1)
    return float(np.median(d))


def find_twins(profiles, Z, candidate_mask, D):
    """(player_id, season) -> up to TOP {code, season, team, score, distance}, nearest first.

    Candidates are rows where candidate_mask is True, never the same player; each other player
    appears once, by their closest season. Ties break on (season, code).
    """
    n = len(profiles)
    codes = profiles['player_id'].to_numpy()
    seasons = profiles['season'].to_numpy()
    teams = profiles['team'].to_numpy()
    code_rank = np.unique(codes, return_inverse=True)[1]
    cand = np.flatnonzero(candidate_mask)
    Zc = Z[cand]
    out = {}
    for i in range(n):
        d = np.linalg.norm(Zc - Z[i], axis=1)
        keep = codes[cand] != codes[i]
        rows = cand[keep]
        d = d[keep]
        order = np.lexsort((code_rank[rows], seasons[rows], d))
        picked, seen = [], set()
        for o in order:
            row = rows[o]
            if codes[row] in seen:
                continue
            seen.add(codes[row])
            dist = float(d[o])
            score = max(0, int(round(100 * (1 - dist / D)))) if D > 0 else 0
            picked.append({'code': str(codes[row]), 'season': int(seasons[row]), 'team': str(teams[row]),
                           'score': score, 'distance': dist})
            if len(picked) == TOP:
                break
        out[(str(codes[i]), int(seasons[i]))] = picked
    return out
