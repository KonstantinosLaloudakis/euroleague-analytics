"""The Oracle's game forecast: team stats from played games and the pre-game model.

Shared by mvp_oracle.py (this round's forecast) and oracle_accuracy_tracker.py
(the backtest, which rebuilds every input from games played before each round).

The home win probability is a logistic model of the adjusted net rating gap
(trusted more as both teams play more games) and the Elo gap. Its coefficients
live in oracle_model_coefs.json, fitted by fit_oracle_model.py on walk-forward
forecasts of the last five completed seasons.
"""

import json
import math
import os

STARTING_ELO = 1500
COEFS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'oracle_model_coefs.json')

DEFAULT_STATS = {'ORTG': 80, 'DRTG': 80, 'Net': 0, 'HomeNet': 0, 'AwayNet': 0, 'Form': 0, 'GP': 0}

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


def logit_home(adj_diff, elo_diff, games, coefs):
    """Linear predictor (log-odds of a home win)."""
    return (coefs['intercept']
            + coefs['adj'] * adj_diff * adj_weight(games, coefs['k_games'])
            + coefs['elo'] * elo_diff / 25)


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


def game_forecast(local, road, adj_net, elo, team_stats, coefs=None):
    """(home win probability 0-100, predicted home margin) for one game.

    A team without an adjusted rating falls back to its raw net rating; a
    team without an Elo starts at 1500. The margin is the log-odds in points,
    so it always agrees with the pick.
    """
    coefs = coefs or load_coefs()
    l_stat = team_stats.get(local, DEFAULT_STATS)
    r_stat = team_stats.get(road, DEFAULT_STATS)
    adj_diff = adj_net.get(local, l_stat['Net']) - adj_net.get(road, r_stat['Net'])
    elo_diff = elo.get(local, STARTING_ELO) - elo.get(road, STARTING_ELO)
    games = min(l_stat.get('GP', 0), r_stat.get('GP', 0))
    z = logit_home(adj_diff, elo_diff, games, coefs)
    return 100 / (1 + math.exp(-z)), z * coefs['points_per_logit']
