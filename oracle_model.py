"""The Oracle's game forecast: team stats from played games and the formula.

Shared by mvp_oracle.py (this round's forecast) and oracle_accuracy_tracker.py
(the backtest, which rebuilds every input from games played before each round).
"""

from wp_model_utils import predict_wp

STARTING_ELO = 1500
ADJ_NET_W = 0.75     # share of the margin from the adjusted net rating gap
ELO_W = 0.25         # share from the Elo gap
ELO_HCA = 50         # Elo points of home advantage
ELO_SCALE = 25       # Elo points per point of margin
HCA_ALPHA = 0.3      # weight of a team's own home boost against the league's

DEFAULT_STATS = {'ORTG': 80, 'DRTG': 80, 'Net': 0, 'HomeNet': 0, 'AwayNet': 0, 'Form': 0}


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
        }
    return stats


def game_forecast(local, road, adj_net, elo, team_stats, hca):
    """(home win probability 0-100, predicted home margin) for one game.

    75% adjusted net rating gap + 25% Elo gap, plus a home advantage that is
    70% the league's and 30% the home team's own home boost, halved. A team
    without an adjusted rating falls back to its raw net rating.
    """
    l_stat = team_stats.get(local, DEFAULT_STATS)
    r_stat = team_stats.get(road, DEFAULT_STATS)
    l_adj = adj_net.get(local, l_stat['Net'])
    r_adj = adj_net.get(road, r_stat['Net'])
    l_elo = elo.get(local, STARTING_ELO)
    r_elo = elo.get(road, STARTING_ELO)

    elo_margin = (l_elo - r_elo + ELO_HCA) / ELO_SCALE
    margin_raw = (l_adj - r_adj) * ADJ_NET_W + elo_margin * ELO_W
    team_hca = l_stat['HomeNet'] - l_stat['Net']
    blended_hca = (hca * (1 - HCA_ALPHA) + team_hca * HCA_ALPHA) * 0.5
    margin = margin_raw + blended_hca

    home_win_prob = predict_wp(
        margin=margin,
        seconds_remaining=2400,
        elo_diff=l_elo - r_elo,
        is_home=True,
    ) * 100
    return home_win_prob, margin
