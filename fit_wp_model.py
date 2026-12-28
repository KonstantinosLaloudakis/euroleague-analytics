"""Fit the in-game win-probability formula (wp_model_coefs.json) on completed seasons.

Game states every 30 seconds of clock from data_cache/pbp_{S}.csv (seasons with a real clock, 2011-12 on), regulation
and overtime, with each game's strength gap from data_cache/team_strength.json. Maximum likelihood over the four
coefficients. Run once a season, after the rollover:

    python fit_wp_model.py            # fit and write
    python fit_wp_model.py --check    # also predict each season from the ones before it (takes a minute)

New coefficients change Replay, Big Moments, Game Control, WPA and the garbage-time flags: rebuild every season after
a refit (see "Win probability" in superpowers/reference/models.md).
"""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from pbp_order import in_play_order
from season_config import COMPLETED_SEASONS
from team_strength import STRENGTH_PATH
from wp_model_utils import COEFS_PATH, period_length, predict_wp_batch, pregame_edge

FIRST_REAL_CLOCK = 2011
STEP = 30
NAMES = ('home', 'strength', 'sd', 'c')
CLIP = 1e-4


def game_states(game):
    """(seconds left, home margin) every STEP seconds of one game in play order; None when its clock is minute-only.

    The margin is the score after the last play at or before that moment."""
    a = pd.to_numeric(game['POINTS_A'], errors='coerce').ffill().fillna(0).to_numpy()
    b = pd.to_numeric(game['POINTS_B'], errors='coerce').ffill().fillna(0).to_numpy()
    clock = game['MARKERTIME'].astype(str).str.extract(r'^(\d+):(\d+)$').astype(float)
    secs = (clock[0] * 60 + clock[1]).to_numpy()
    period = pd.to_numeric(game['PERIOD'], errors='coerce').ffill().fillna(1).to_numpy().astype(int)
    known = ~np.isnan(secs)
    if not known.any() or np.mean(secs[known] % 60 == 0) >= 0.95:
        return None
    margin = a - b
    out, before = [], 0.0
    for p in range(1, period.max() + 1):
        rows = np.flatnonzero(known & (period == p))
        ticks = np.arange(period_length(p) - STEP, 0 if p >= 4 else -1, -STEP)
        if len(rows):
            left = np.minimum.accumulate(secs[rows])
            last = np.searchsorted(-left, -ticks, side='right') - 1
            m = np.where(last >= 0, margin[rows][np.maximum(last, 0)], before)
            before = margin[rows[-1]]
        else:
            m = np.full(len(ticks), before)
        out.append(np.column_stack([ticks + (max(4 - p, 0)) * 600, m]))
    return np.vstack(out)


PBP_COLUMNS = ['Gamecode', 'PERIOD', 'MINUTE', 'MARKERTIME', 'PLAYTYPE', 'POINTS_A', 'POINTS_B']


def season_states(season):
    """States of one season: secs, margin, strength, neutral, y (home won), game."""
    with open(STRENGTH_PATH, encoding='utf-8') as f:
        strengths = json.load(f)[str(season)]
    pbp = pd.read_csv(f'data_cache/pbp_{season}.csv', low_memory=False,
                      usecols=PBP_COLUMNS)
    frames = []
    for gc, game in pbp.groupby('Gamecode', sort=False):
        entry = strengths.get(str(int(gc)))
        states = game_states(in_play_order(game))
        won = game['POINTS_A'].max() - game['POINTS_B'].max()
        if entry is None or states is None or won == 0:
            continue
        frames.append(pd.DataFrame({'secs': states[:, 0], 'margin': states[:, 1], 'strength': entry[0],
                                    'neutral': entry[1], 'y': int(won > 0), 'game': season * 1000 + int(gc)}))
    return pd.concat(frames, ignore_index=True)


def predict(states, coefs):
    edge = np.where(states['neutral'] == 1, 0.0, coefs['home']) + coefs['strength'] * states['strength'] / 10
    return predict_wp_batch(states['margin'], states['secs'], edge, coefs)


def log_loss(p, y):
    p = np.clip(p, CLIP, 1 - CLIP)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def fit(states):
    y = states['y'].to_numpy()

    def loss(x):
        return log_loss(predict(states, dict(zip(NAMES, (x[0], x[1], abs(x[2]), abs(x[3]))))), y)

    x = minimize(loss, [3.0, 0.4, 12.0, 0.005], method='Nelder-Mead',
                 options={'maxiter': 800, 'xatol': 1e-4, 'fatol': 1e-8}).x
    return {n: round(abs(float(v)) if n in ('sd', 'c') else float(v), 4) for n, v in zip(NAMES, x)}


def _walk(args):
    states, season = args
    test = states['game'] // 1000 == season
    coefs = fit(states[states['game'] // 1000 < season])
    return season, int(states.loc[test, 'game'].nunique()), log_loss(predict(states[test], coefs), states.loc[test, 'y'])


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--check', action='store_true', help='also predict each season from the ones before it')
    args = parser.parse_args()
    seasons = [s for s in COMPLETED_SEASONS if s >= FIRST_REAL_CLOCK]
    with ProcessPoolExecutor(6) as pool:
        states = pd.concat(pool.map(season_states, seasons), ignore_index=True)
        coefs = fit(states)
        if args.check:
            for season, games, loss in pool.map(_walk, [(states, s) for s in seasons[4:]]):
                print(f'{season}: log loss {loss:.4f} ({games} games, fitted on earlier seasons)')
    out = {**coefs, 'seasons': [seasons[0], seasons[-1]],
           'fit': {'games': int(states['game'].nunique()), 'states': len(states),
                   'log_loss': round(log_loss(predict(states, coefs), states['y']), 4),
                   'home_win_equal_teams': round(100 * float(predict_wp_batch(0, 2400, pregame_edge(coefs=coefs), coefs)), 1)}}
    with open(COEFS_PATH, 'w', encoding='utf-8', newline='') as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out))


if __name__ == '__main__':
    main()
