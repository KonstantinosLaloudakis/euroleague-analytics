"""Shot-location quality: expected points (xPTS) per field goal, from where it was taken.

Pure core (no file I/O); build_shot_quality.py does the reading and writing.

Method
- Field goals only (lineup_utils.FGA_TYPES). Value 3 for 3FG*, else 2. d = hypot(X, Y) in cm.
- Zones by distance only: rim = twos with d <= RIM_CM, mid = other twos, three = threes.
- Bins: value x sector x distance bin.
  - Distance bin = d // BIN_CM (30 cm), capped at LAST_BIN (900 cm and beyond share one bin).
  - Threes: sector 'corner' if |x| >= 600 and y <= 300, else 'above' (above the break).
  - Twos: angle from the vertical axis, atan2(x, y): 'left' below -30 degrees,
    'right' above +30, else 'middle'.
- Axes: basket at the origin (0, 0) in cm, y toward mid-court, x across the court.
- Unreliable location: a three with d < line - 50, a two with d > line + 75, any shot at exactly
  (0, 0) (missing coordinates, not a real rim shot) or missing coordinates. These use the season's make rate for their value, not a bin.
  line = 625 cm for seasons <= 2009, 675 cm from 2010.
- Season bin rates are shrunk toward the all-seasons rate for the same bin:
  (made + k * pooled_rate) / (att + k).

Beyond chance
- A shot of value v with expected make rate p = xPTS / v has variance v^2 p (1 - p); `var` is the sum over shots.
- The luck range of a player is +- LUCK_Z * sqrt(var) / FGA points a shot: where an average shooter taking the
  same shots ends up 95 times in 100.
- `beyond` = the two-sided normal p-value of (pts - xpts) / sqrt(var) passes Benjamini-Hochberg at LUCK_FDR
  within one list (the qualifiers of a season, or the ranked careers).
"""
import math

import numpy as np
import pandas as pd

from lineup_utils import FGA_TYPES

MADE = frozenset({'2FGM', '3FGM', 'LAYUPMD', 'DUNK'})
MISSED = frozenset({'2FGA', '3FGA', '2FGAB', '3FGAB', 'LAYUPATT'})
RIM_CM = 150
BIN_CM = 30
LAST_BIN = 30  # 900 cm and beyond
CORNER_X = 600
CORNER_Y = 300
ANGLE_DEG = 30
KEYS = ['value', 'sector', 'dbin']
LUCK_Z = 1.96
LUCK_FDR = 0.05


def line_cm(season):
    return 625 if season <= 2009 else 675


def prepare(shots, season):
    df = shots[shots['ID_ACTION'].isin(FGA_TYPES)].copy()
    df['code'] = df['ID_PLAYER'].astype(str).str.replace(r'^P', '', regex=True)
    df['value'] = np.where(df['ID_ACTION'].str.startswith('3'), 3, 2)
    df['made'] = df['ID_ACTION'].isin(MADE)
    df['pts'] = np.where(df['made'], df['value'], 0)
    x = pd.to_numeric(df['COORD_X'], errors='coerce')
    y = pd.to_numeric(df['COORD_Y'], errors='coerce')
    d = np.hypot(x, y)
    df['d'] = d
    three = df['value'] == 3
    corner = (x.abs() >= CORNER_X) & (y <= CORNER_Y)
    angle = np.degrees(np.arctan2(x, y))
    two_sector = np.where(angle < -ANGLE_DEG, 'left', np.where(angle > ANGLE_DEG, 'right', 'middle'))
    df['sector'] = np.where(three, np.where(corner, 'corner', 'above'), two_sector)
    df['dbin'] = np.minimum((d // BIN_CM).fillna(LAST_BIN), LAST_BIN).astype(int)
    df['zone'] = np.where(three, 'three', np.where(d <= RIM_CM, 'rim', 'mid'))
    line = line_cm(season)
    bad = (three & (d < line - 50)) | (~three & (d > line + 75)) | ((x == 0) & (y == 0)) | d.isna()
    df['reliable'] = ~bad
    return df


def bin_rates(prepared):
    g = prepared.groupby(KEYS)['made'].agg(att='size', made='sum').reset_index()
    g['made'] = g['made'].astype(int)
    return g


def shrunk_rates(season_counts, pooled_counts, k):
    pooled = pooled_counts.assign(pooled_rate=pooled_counts['made'] / pooled_counts['att'])
    out = season_counts.merge(pooled[KEYS + ['pooled_rate']], on=KEYS, how='left')
    own = out['made'] / out['att']
    out['pooled_rate'] = out['pooled_rate'].fillna(own)  # bin unseen in the pool: use own rate
    out['rate'] = (out['made'] + k * out['pooled_rate']) / (out['att'] + k)
    return out.drop(columns='pooled_rate')


def add_xpts(prepared, rates, season_value_rates):
    df = prepared.merge(rates[KEYS + ['rate']], on=KEYS, how='left')
    df.index = prepared.index
    fallback = df['value'].map(season_value_rates)
    rate = df['rate'].where(df['reliable'], fallback).fillna(fallback)
    df['xpts'] = rate * df['value']
    return df.drop(columns='rate')


def summarize(df, by):
    g = df.assign(
        _three=df['zone'] == 'three', _rim=df['zone'] == 'rim', _mid=df['zone'] == 'mid'
    ).groupby(by)
    out = g.agg(fga=('pts', 'size'), pts=('pts', 'sum'), xpts=('xpts', 'sum'),
                three_share=('_three', 'mean'), rim_share=('_rim', 'mean'),
                mid_share=('_mid', 'mean')).reset_index()
    out['quality'] = out['xpts'] / out['fga']
    out['making'] = (out['pts'] - out['xpts']) / out['fga']
    out['pae'] = out['pts'] - out['xpts']
    return out[by + ['fga', 'pts', 'xpts', 'quality', 'making', 'pae',
                     'three_share', 'rim_share', 'mid_share']]


def stability(season_tables, col, min_fga=150):
    """Correlation of `col` between consecutive seasons for players with >= min_fga in both.

    Each table has columns code, fga and `col`.
    """
    xs, ys = [], []
    for s, t in season_tables.items():
        nxt = season_tables.get(s + 1)
        if nxt is None:
            continue
        m = (t[t['fga'] >= min_fga][['code', col]]
             .merge(nxt[nxt['fga'] >= min_fga][['code', col]], on='code'))
        xs += list(m[col + '_x'])
        ys += list(m[col + '_y'])
    n = len(xs)
    r = float(np.corrcoef(xs, ys)[0, 1]) if n >= 3 else None
    return {'r': r, 'n': n}


def variance(df, by='code'):
    """Variance of the points scored from these shots, per player: v^2 p (1 - p) summed over the shots."""
    p = df['xpts'] / df['value']
    return (df['value'] ** 2 * p * (1 - p)).groupby(df[by]).sum()


def luck_range(var, fga):
    return LUCK_Z * math.sqrt(var) / fga


def mark_beyond(rows):
    """Sets beyond = True on the rows of one list that luck does not explain (Benjamini-Hochberg).

    Rows have pts, xpts and var; a row without var (an older file) is not part of the list.
    """
    tested = []
    for r in rows:
        if 'var' not in r:
            continue
        # var 0: no shot could have gone another way, so there is nothing to test
        p = math.erfc(abs(r['pts'] - r['xpts']) / math.sqrt(2 * r['var'])) if r['var'] > 0 else 1.0
        tested.append((p, r))
    tested.sort(key=lambda x: x[0])
    cut = max((p for i, (p, _) in enumerate(tested, 1) if p <= LUCK_FDR * i / len(tested)), default=None)
    for p, r in tested:
        if cut is not None and p <= cut:
            r['beyond'] = True


def chance_summary(seasons):
    """What happened next. seasons: {season: player rows} of completed seasons.

    Pairs of consecutive seasons with q in both. fade: players above their luck range in the first, with their
    average shot-making then and next. again: above zero but inside the range, with the share above zero next.
    """
    above, inside = [], []
    for s, rows in seasons.items():
        following = {r['code']: r for r in seasons.get(s + 1, []) if r['q']}
        for r in rows:
            nxt = following.get(r['code'])
            if nxt is None or not r['q'] or 'var' not in r or r['making'] <= 0:
                continue
            (above if r['making'] > luck_range(r['var'], r['fga']) else inside).append((r['making'], nxt['making']))
    mean = lambda xs: round(sum(xs) / len(xs), 4) if xs else None
    return {'z': LUCK_Z, 'fdr': LUCK_FDR,
            'fade': {'n': len(above), 'now': mean([a for a, _ in above]), 'next': mean([b for _, b in above])},
            'again': {'n': len(inside), 'share': mean([b > 0 for _, b in inside])}}
