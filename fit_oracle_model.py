"""
Fit the Oracle's pre-game model (oracle_model_coefs.json).

Replays the Oracle walk-forward over past seasons from the official box scores
(data_cache/player_games_{S}.csv): every round is rated only from games played
before its first day (adjusted net with three-point luck at half, Elo from last
season's carry-over, games played), then a logistic regression of the home result on the adjusted net gap
(scaled by games / (games + k)) and the Elo gap is fitted, plus the points per
log-odds unit used for the displayed margin.

Run once a season, after the rollover (fits the last five completed seasons):
    python fit_oracle_model.py
    python fit_oracle_model.py --seasons 5 --k 6
"""

import argparse
import contextlib
import io
import json
import math

import numpy as np
import pandas as pd

from calculate_elo import _load_prior_season_elos, elo_ratings
from oracle_accuracy_tracker import games_before
from oracle_model import COEFS_PATH, NEUTRAL_PHASE, STARTING_ELO, THREE_KEEP, add_threes, adj_weight, forecast_net, team_split_stats
from player_games import DTYPES
from season_config import COMPLETED_SEASONS

PHASE_ORDER = {'RS': 0, 'TS': 1, 'PI': 2, 'PO': 3, 'FF': 4}
K_GAMES = 6   # adjusted net counts half after 6 games (chosen by leave-one-season-out, 2008-2025)


def season_games(player_games):
    """One row per game (home side) from a player_games frame, with a running
    round number across phases (regular season, top 16, play-in, playoffs, Final Four)."""
    h = player_games[player_games['home'] == True].drop_duplicates('gamecode')  # noqa: E712
    g = pd.DataFrame({
        'GameCode': h['gamecode'].astype(int).values,
        'LocalTeam': h['team'].values,
        'RoadTeam': h['opp'].values,
        'LocalScore': h['team_pts'].astype(int).values,
        'RoadScore': h['opp_pts'].astype(int).values,
        'Phase': h['phase'].values,
        'PhaseRound': h['round'].astype(int).values,
        'Date': pd.to_datetime(h['date']).values,
    })
    keys = sorted({(PHASE_ORDER.get(p, 9), r) for p, r in zip(g['Phase'], g['PhaseRound'])})
    order = {k: i + 1 for i, k in enumerate(keys)}
    g['Round'] = [order[(PHASE_ORDER.get(p, 9), r)] for p, r in zip(g['Phase'], g['PhaseRound'])]
    return add_threes(g, player_games)


def walk_forward_features(games, prior_elos, keep=THREE_KEEP):
    """Per game: adjusted net gap, Elo gap and fewest games played, all from
    games before the round, plus the result and the actual home margin. `keep` is
    the share of three-point luck counted in the adjusted net (1 = real scores)."""
    starts = games.groupby('Round')['Date'].min()
    rows = []
    for rnd in sorted(games['Round'].unique()):
        known = games_before(games, rnd, starts[rnd]).sort_values('GameCode')
        with contextlib.redirect_stdout(io.StringIO()):
            adj = forecast_net(known.to_dict('records'), keep)
        elo = dict(prior_elos)
        elo.update(elo_ratings(known.to_dict('records'), prior_elos)[0])
        stats = team_split_stats(known)
        for row in games[games['Round'] == rnd].itertuples(index=False):
            h = stats.get(row.LocalTeam, {'Net': 0, 'GP': 0})
            a = stats.get(row.RoadTeam, {'Net': 0, 'GP': 0})
            rows.append({
                'adj_diff': adj.get(row.LocalTeam, h['Net']) - adj.get(row.RoadTeam, a['Net']),
                'elo_diff': elo.get(row.LocalTeam, STARTING_ELO) - elo.get(row.RoadTeam, STARTING_ELO),
                'games': min(h['GP'], a['GP']),
                'neutral': row.Phase == NEUTRAL_PHASE,
                'y': int(row.LocalScore > row.RoadScore),
                'margin': row.LocalScore - row.RoadScore,
            })
    return pd.DataFrame(rows)


def fit(features, k=K_GAMES):
    """Coefficients of the pre-game model from a walk-forward feature table. The home edge
    (`intercept`) is learned from, and given to, every game but the neutral ones."""
    from sklearn.linear_model import LogisticRegression

    w = np.array([adj_weight(g, k) for g in features['games']])
    X = np.c_[~features['neutral'].astype(bool), features['adj_diff'] * w, features['elo_diff'] / 25]
    model = LogisticRegression(C=1e4, max_iter=3000, fit_intercept=False).fit(X, features['y'])
    home, adj, elo = (float(c) for c in model.coef_[0])
    z = model.decision_function(X)
    p = np.clip(1 / (1 + np.exp(-z)), 1e-6, 1 - 1e-6)
    y = features['y'].values
    return {
        'intercept': round(home, 4),
        'adj': round(adj, 4),
        'elo': round(elo, 4),
        'k_games': k,
        # least squares through the origin: actual margin ~ points_per_logit * z
        'points_per_logit': round(float((z * features['margin']).sum() / (z * z).sum()), 2),
        'fit': {
            'games': int(len(features)),
            'log_loss': round(float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean()), 4),
            'home_win_equal_teams': round(100 / (1 + math.exp(-home)), 1),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    parser.add_argument('--seasons', type=int, default=5, help='last N completed seasons (default 5)')
    parser.add_argument('--k', type=int, default=K_GAMES, help='games for half trust in the adjusted net gap')
    args = parser.parse_args()

    seasons = COMPLETED_SEASONS[-args.seasons:]
    tables = []
    for s in seasons:
        pg = pd.read_csv(f'data_cache/player_games_{s}.csv', dtype=DTYPES)
        with contextlib.redirect_stdout(io.StringIO()):
            prior = _load_prior_season_elos(s)
        tables.append(walk_forward_features(season_games(pg), prior))
        print(f'{s}: {len(tables[-1])} games')
    coefs = fit(pd.concat(tables, ignore_index=True), args.k)
    coefs['seasons'] = seasons
    with open(COEFS_PATH, 'w', encoding='utf-8') as f:
        json.dump(coefs, f, indent=2)
    print(json.dumps(coefs, indent=2))


if __name__ == '__main__':
    main()
