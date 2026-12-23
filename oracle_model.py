"""The Oracle's game forecast: team stats from played games and the pre-game model.

Shared by mvp_oracle.py (this round's forecast) and oracle_accuracy_tracker.py
(the backtest, which rebuilds every input from games played before each round).

The home win probability is a logistic model of the adjusted net rating gap
(trusted more as both teams play more games) and the Elo gap. The adjusted net
rating used here (forecast_net) counts three-point luck at half, because hot and
cold three-point shooting mostly fades; the published ratings and Elo use the real
scores. The coefficients
live in oracle_model_coefs.json, fitted by fit_oracle_model.py on walk-forward
forecasts of the last five completed seasons.
"""

import json
import math
import os

import pandas as pd

from calculate_adjusted_ratings import adjusted_net
from player_games import DTYPES
from shot_games import THREE_KEEP

STARTING_ELO = 1500
NEUTRAL_PHASE = 'FF'   # the Final Four: one venue, and the listed home team has won 46% of its games since 2007-08
COEFS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'oracle_model_coefs.json')

DEFAULT_STATS = {'ORTG': 80, 'DRTG': 80, 'Net': 0, 'HomeNet': 0, 'AwayNet': 0, 'Form': 0, 'GP': 0}

THREE_COLUMNS = ['Local3M', 'Local3A', 'Road3M', 'Road3A']

_coefs = None


def load_coefs(path=None):
    """Model coefficients: intercept, adj, elo, k_games, points_per_logit.

    The default file is read once and cached; an explicit path is always read.
    """
    global _coefs
    if path is not None:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    if _coefs is None:
        with open(COEFS_PATH, encoding='utf-8') as f:
            _coefs = json.load(f)
    return _coefs


def adj_weight(games, k):
    """Share of the adjusted net gap trusted after `games` (fewest of the two teams)."""
    return games / (games + k) if games > 0 else 0.0


def logit_home(adj_diff, elo_diff, games, coefs, neutral=False):
    """Linear predictor (log-odds of a home win; `neutral` drops the home edge)."""
    return ((0.0 if neutral else coefs['intercept'])
            + coefs['adj'] * adj_diff * adj_weight(games, coefs['k_games'])
            + coefs['elo'] * elo_diff / 25)


def add_threes(games, player_games):
    """`games` (GameCode, LocalTeam, RoadTeam) with each side's threes made and attempted
    from the box scores (THREE_COLUMNS); NaN where a side has no box score."""
    made = player_games.groupby(['gamecode', 'team'])[['fg3m', 'fg3a']].sum()
    out = games.copy()
    for side in ('Local', 'Road'):
        keys = pd.MultiIndex.from_arrays([out['GameCode'].astype(int), out[side + 'Team']])
        side_threes = made.reindex(keys)
        out[side + '3M'] = side_threes['fg3m'].to_numpy(dtype=float)
        out[side + '3A'] = side_threes['fg3a'].to_numpy(dtype=float)
    return out


def add_season_threes(games, season, cache_dir='data_cache'):
    """add_threes from the season's box-score cache. Without the file the games come back
    unchanged (forecast_net then uses the real scores), with a warning."""
    if games.empty:
        return games
    path = os.path.join(cache_dir, f'player_games_{season}.csv')
    if not os.path.exists(path):
        print(f'Warning: {path} not found. The Oracle counts three-point luck in full.')
        return games
    out = add_threes(games, pd.read_csv(path, dtype=DTYPES))
    missing = int(out[THREE_COLUMNS].isna().any(axis=1).sum())
    if missing:
        print(f'Warning: {missing} of {len(out)} games have no box score; their real scores are used.')
    return out


def discount_threes(games, keep=THREE_KEEP):
    """Copies of the game dicts whose scores keep only `keep` of the points each side made
    above (or below) the league's three-point percentage over these same games. A game
    without THREE_COLUMNS for both sides keeps its real score."""
    def has_threes(g):
        return all(pd.notna(g.get(c)) for c in THREE_COLUMNS)

    known = [g for g in games if has_threes(g)]
    attempts = sum(g['Local3A'] + g['Road3A'] for g in known)
    if not attempts:
        return [dict(g) for g in games]
    league = sum(g['Local3M'] + g['Road3M'] for g in known) / attempts
    out = []
    for g in games:
        g = dict(g)
        if has_threes(g):
            for side in ('Local', 'Road'):
                luck = 3 * (g[side + '3M'] - league * g[side + '3A'])
                g[side + 'Score'] -= (1 - keep) * luck
        out.append(g)
    return out


def forecast_net(games, keep=THREE_KEEP):
    """{team: adjusted net rating with three-point luck discounted}, the rating
    game_forecast expects; `games` are played-game dicts, each with a 'Round'."""
    return adjusted_net(discount_threes(games, keep))


def home_advantage(played):
    """League home advantage in points: mean home score minus mean road score."""
    return played['LocalScore'].mean() - played['RoadScore'].mean()


def team_split_stats(played):
    """{team: ORTG, DRTG, Net, HomeNet, AwayNet, Form} from played games, in order."""
    teams = {}
    for row in played.itertuples(index=False):
        for team, pts, pa, side in ((row.LocalTeam, row.LocalScore, row.RoadScore, 'Home'),
                                    (row.RoadTeam, row.RoadScore, row.LocalScore, 'Away')):
            s = teams.setdefault(team, {'PTS': 0, 'PA': 0, 'GP': 0,
                                        'HomePTS': 0, 'HomePA': 0, 'HomeGP': 0,
                                        'AwayPTS': 0, 'AwayPA': 0, 'AwayGP': 0,
                                        'GameMargins': []})
            s['PTS'] += pts
            s['PA'] += pa
            s['GP'] += 1
            s[side + 'PTS'] += pts
            s[side + 'PA'] += pa
            s[side + 'GP'] += 1
            s['GameMargins'].append(pts - pa)

    stats = {}
    for t, s in teams.items():
        home_net = (s['HomePTS'] - s['HomePA']) / s['HomeGP'] if s['HomeGP'] else 0
        away_net = (s['AwayPTS'] - s['AwayPA']) / s['AwayGP'] if s['AwayGP'] else 0
        form_margins = s['GameMargins'][-5:]
        stats[t] = {
            'ORTG': s['PTS'] / s['GP'],
            'DRTG': s['PA'] / s['GP'],
            'Net': (s['PTS'] - s['PA']) / s['GP'],
            'HomeNet': home_net,
            'AwayNet': away_net,
            'Form': sum(form_margins) / len(form_margins),
            'GP': s['GP'],
        }
    return stats


def game_forecast(local, road, adj_net, elo, team_stats, coefs=None, neutral=False):
    """(home win probability 0-100, predicted home margin) for one game.

    `adj_net` comes from forecast_net, which the coefficients were fitted on.
    A team without an adjusted rating falls back to its raw net rating; a
    team without an Elo starts at 1500. The margin is the log-odds in points,
    so it always agrees with the pick. `neutral` = no home court (the Final Four).
    """
    coefs = coefs or load_coefs()
    l_stat = team_stats.get(local, DEFAULT_STATS)
    r_stat = team_stats.get(road, DEFAULT_STATS)
    adj_diff = adj_net.get(local, l_stat['Net']) - adj_net.get(road, r_stat['Net'])
    elo_diff = elo.get(local, STARTING_ELO) - elo.get(road, STARTING_ELO)
    games = min(l_stat.get('GP', 0), r_stat.get('GP', 0))
    z = logit_home(adj_diff, elo_diff, games, coefs, neutral)
    return 100 / (1 + math.exp(-z)), z * coefs['points_per_logit']
