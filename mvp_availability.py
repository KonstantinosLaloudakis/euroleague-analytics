"""Availability rules for the MVP ladder and the Oracle's player forecasts.

- played_rows: drop box-score rows where the player was listed but did not
  play (0 seconds), so GP means games actually played.
- availability_factor: soft penalty on the MVP score for missed games.
- active_players: players who played in at least one of their team's most
  recent games (an injured player is left out of next-round forecasts).
"""
import json
import math
import os
from datetime import datetime

import pandas as pd

# A player who plays this share of his team's games keeps his full score.
AVAILABILITY_FULL_SHARE = 0.8
# Recent team games a player must have played in to be forecast.
ACTIVE_LAST_N = 2


def played_rows(logs):
    """Rows with time on court. Logs without a Seconds column are kept whole."""
    if 'Seconds' not in logs.columns:
        return logs
    return logs[logs['Seconds'].fillna(0) > 0]


def availability_factor(gp, team_gp, full_share=AVAILABILITY_FULL_SHARE):
    """sqrt(min(1, GP / (full_share * team GP))); 1.0 when team GP is unknown."""
    if not team_gp or team_gp <= 0:
        return 1.0
    return math.sqrt(min(1.0, gp / (full_share * team_gp)))


def schedule_game_dates(path):
    """{game code (int): date} from a schedule_{S}.json; {} if unavailable."""
    if not path or not os.path.exists(path):
        return {}
    with open(path, encoding='utf-8') as f:
        schedule = json.load(f)
    dates = {}
    for g in schedule:
        try:
            code = int(str(g['gamecode']).split('_')[-1])
            dates[code] = datetime.strptime(g['date'], '%b %d, %Y')
        except (KeyError, ValueError):
            continue
    return dates


def active_players(logs, last_n=ACTIVE_LAST_N, game_dates=None):
    """Player codes who played in one of their team's last `last_n` games.

    A team's games are every game it appears in (DNP rows included), ordered
    by schedule date when known, then by game code. A player counts for a
    team's game only if he played in it for that team, so a transfer counts
    with his new club.
    """
    game_dates = game_dates or {}
    team_games = logs[['TeamCode', 'GameCode']].drop_duplicates().copy()
    team_games['Date'] = team_games['GameCode'].map(game_dates)
    team_games = team_games.sort_values(['TeamCode', 'Date', 'GameCode'],
                                        na_position='first')
    recent = team_games.groupby('TeamCode').tail(last_n)
    recent_keys = set(zip(recent['TeamCode'], recent['GameCode']))

    played = played_rows(logs)
    mask = [(t, g) in recent_keys for t, g in zip(played['TeamCode'], played['GameCode'])]
    return set(played.loc[mask, 'PlayerCode'])
