"""
Win Probability Added (WPA) Calculator — Current Season
Calculates the True Win Probability at every play-by-play event,
and assigns the delta (change) in WP to the player who made the play.

The probability comes from the formula in wp_model_utils.py, with both teams'
strength going into the game.
"""

import pandas as pd
from round_files import round_out
import numpy as np
import os

from pbp_order import in_play_order
from season_config import CURRENT_SEASON, season_label
from wp_model_utils import game_edge, period_length, predict_wp_batch, seconds_left, REGULATION


def period_seconds(df):
    """Seconds left in the period per row of a play-by-play frame in play order.

    The feed leaves the clock of the rows that open and close a period blank: an opening row has the whole period left,
    a closing row none. Any other blank clock takes the one before it in the period."""
    clock = df['MARKERTIME'].astype(str).str.extract(r'^(\d+):(\d+)$').astype(float)
    secs = clock[0] * 60 + clock[1]
    kind = df['PLAYTYPE'].astype(str).str.strip()
    full = df['PERIOD'].map(period_length)
    secs = secs.mask(secs.isna() & (kind == 'BP'), full).mask(secs.isna() & kind.isin(['EP', 'EG']), 0)
    return secs.groupby([df['Gamecode'], df['PERIOD']]).ffill().fillna(full)


def play_wpa(df):
    """Per-play WPA from a play-by-play frame.

    Returns one row per play with a player and team: Gamecode, PLAYER,
    CODETEAM and WPA (percentage points, from that player's team's side),
    in chronological order.
    """
    # Play (file) order, game by game; NUMBEROFPLAY is no order (see pbp_order.py)
    df = in_play_order(df, by_game=True).reset_index(drop=True)
    
    # Forward fill points
    df['POINTS_A'] = df.groupby('Gamecode')['POINTS_A'].ffill().fillna(0)
    df['POINTS_B'] = df.groupby('Gamecode')['POINTS_B'].ffill().fillna(0)
    
    df['PERIOD'] = pd.to_numeric(df['PERIOD'], errors='coerce').groupby(df['Gamecode']).ffill().fillna(1).astype(int)
    secs = [seconds_left(p, s) for p, s in zip(df['PERIOD'], period_seconds(df))]

    # Each game starts from its pre-game probability (season = first Season value in file)
    season = int(df['Season'].iloc[0]) if 'Season' in df.columns else CURRENT_SEASON
    edge = df['Gamecode'].map({gc: game_edge(season, gc) for gc in df['Gamecode'].unique()})
    df['WP_A'] = predict_wp_batch(df['POINTS_A'] - df['POINTS_B'], secs, edge)
    before = pd.Series(predict_wp_batch(0, REGULATION, edge), index=df.index)

    # Calculate ΔWP within the game
    df['Prev_WP_A'] = df.groupby('Gamecode')['WP_A'].shift(1).fillna(before)
    df['Delta_WP_A'] = df['WP_A'] - df['Prev_WP_A']
    
    # Try to identify which Team Code is Local (Team A)
    # We can do this by looking at who scores POINTS_A
    local_team_codes = {}
    for g, group in df.groupby('Gamecode'):
        # Find first row where POINTS_A > 0 and the play changed POINTS_A
        scored_a = group[group['POINTS_A'] > group['POINTS_A'].shift(1).fillna(0)]
        if not scored_a.empty:
            local_team_codes[g] = scored_a.iloc[0]['CODETEAM']
            
    # Assign WPA: positive for the local team (Team A) when Delta_WP_A is
    # positive, mirrored for the road team; in percentage points (-100 to 100).
    plays = df[df['PLAYER'].notna() & df['CODETEAM'].notna()].copy()
    is_local = plays['CODETEAM'] == plays['Gamecode'].map(local_team_codes)
    plays['WPA'] = np.where(is_local, plays['Delta_WP_A'], -plays['Delta_WP_A']) * 100
    return plays[['Gamecode', 'PLAYER', 'CODETEAM', 'WPA']].reset_index(drop=True)


def summarize_wpa(plays):
    """Season WPA per player from play_wpa rows (players with 50+ plays).

    Team is the player's team on his first play.
    """
    player_wpa = {}
    for player, team, wpa_pct in zip(plays['PLAYER'], plays['CODETEAM'], plays['WPA']):
        if player not in player_wpa:
            player_wpa[player] = {'Team': team, 'Action_WPA': 0.0, 'Plays': 0}
        player_wpa[player]['Action_WPA'] += wpa_pct
        player_wpa[player]['Plays'] += 1

    res = []
    for p, d in player_wpa.items():
        if d['Plays'] > 50: # Filter for players with enough tracked actions
            res.append({
                'Player': p,
                'Team': d['Team'],
                'Action_WPA': d['Action_WPA'],
                'Plays': d['Plays']
            })
            
    if not res:
        return pd.DataFrame(columns=['Player', 'Team', 'Action_WPA', 'Plays', 'WPA_Rank'])
    res_df = pd.DataFrame(res).sort_values('Action_WPA', ascending=False).reset_index(drop=True)
    res_df['WPA_Rank'] = res_df.index + 1
    return res_df


def calculate_action_wpa():
    pbp_path = f'pbp_{CURRENT_SEASON}.csv'
    if not os.path.exists(pbp_path):
        print(f"{pbp_path} not found (no games played yet?) - skipping WPA.")
        return None
    print(f"Loading {pbp_path}...")
    df = pd.read_csv(pbp_path)
    season = int(df['Season'].iloc[0]) if 'Season' in df.columns else CURRENT_SEASON
    res_df = summarize_wpa(play_wpa(df))

    print(f"\n{'='*65}")
    print(f"  ACTION WIN PROBABILITY ADDED (WPA) — EuroLeague {season_label()}")
    print(f"{'='*65}")
    print(f"  {'Rank':<4} {'Player':<25} {'Team':<5} {'Total WPA':>10}")
    print(f"  {'-'*55}")
    for _, row in res_df.head(20).iterrows():
        print(f"  {row['WPA_Rank']:<4} {row['Player']:<25} {row['Team']:<5} {row['Action_WPA']:>9.1f}%")
        
    # Save to JSON
    round_suffix = os.environ.get('EUROLEAGUE_ROUND_SUFFIX', '')
    outfile = round_out(f'wpa_ratings{round_suffix}.json')
    res_df.to_json(outfile, orient='records', indent=4)
    print(f"\nSaved Action WPA to {outfile}")

if __name__ == '__main__':
    calculate_action_wpa()
