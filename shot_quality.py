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
"""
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
