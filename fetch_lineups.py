"""Fetch current-season game metadata into data_cache/.

Output (consumed by calculate_rapm.py, calculate_lineups.py and build_onoff.py):
  data_cache/games_{season}.csv        - game metadata (gamenumber, homecode, ...)

Lineups no longer come from the upstream lineup endpoint: build_lineups.py
rebuilds data_cache/pbp_lineups_{season}.csv from our own play-by-play
substitutions and box scores. to_team_lineup_columns is kept for the old format.
"""
import os
import sys

import pandas as pd
from euroleague_api.game_metadata import GameMetadata

from incremental_fetch import fetch_missing_games, played_gamecodes
from season_config import CURRENT_SEASON

CACHE_DIR = 'data_cache'


def _team_for(lineup_col, df):
    names = set()
    for lineup in df[lineup_col].dropna():
        names.update(lineup)
    owners = df.loc[df['PLAYER'].isin(names), 'CODETEAM'].dropna()
    return owners.mode().iloc[0] if not owners.empty else None


def to_team_lineup_columns(df):
    """Rename Lineup_A/Lineup_B to Lineup_{TEAMCODE}.

    euroleague_api 0.1 labels lineups A/B and leaves IsHomeTeam empty, so
    each side's team is the CODETEAM most often attached to its players.
    """
    df = df.copy()
    if 'Lineup_A' in df.columns and 'Lineup_B' in df.columns:
        rename = {}
        for col in ('Lineup_A', 'Lineup_B'):
            team = _team_for(col, df)
            if team and f'Lineup_{team}' not in rename.values():
                rename[col] = f'Lineup_{team}'
            else:
                gc = df['Gamecode'].iloc[0] if 'Gamecode' in df.columns and len(df) else '?'
                print(f"  WARNING: game {gc}: could not resolve a unique team for {col} "
                      f"(got {team!r}); leaving it unrenamed")
        df = df.rename(columns=rename)
    if 'Gamecode' in df.columns and 'GameCode' not in df.columns:
        df['GameCode'] = df['Gamecode']
    return df


def normalize_games_metadata(df):
    """Add the gamenumber/homecode/awaycode columns calculate_rapm.py reads.

    GameMetadata (0.1.0) returns Gamecode, CodeTeamA (home), CodeTeamB (away).
    """
    df = df.copy()
    if 'gamenumber' not in df.columns and 'Gamecode' in df.columns:
        df['gamenumber'] = df['Gamecode']
    if 'homecode' not in df.columns and 'CodeTeamA' in df.columns:
        df['homecode'] = df['CodeTeamA']
    if 'awaycode' not in df.columns and 'CodeTeamB' in df.columns:
        df['awaycode'] = df['CodeTeamB']
    return df


def fetch_games_metadata(season=CURRENT_SEASON, meta=None, gamecodes=None, sleep=None):
    """Incrementally cache per-game metadata in data_cache/games_{season}.csv.

    Only played games missing from the cache are requested (one Header call
    each, with retry/backoff), so a throttled run can only add rows - it never
    replaces the file with fewer games. API errors leave the cache untouched.
    """
    path = os.path.join(CACHE_DIR, f'games_{season}.csv')
    meta = meta or GameMetadata()
    if gamecodes is None:
        gamecodes = played_gamecodes(f'schedule_{season}.json')

    def fetch_one(gc):
        g = meta.get_game_metadata(season, gc)
        return normalize_games_metadata(g) if g is not None and not g.empty else g

    os.makedirs(CACHE_DIR, exist_ok=True)
    kwargs = {} if sleep is None else {'sleep': sleep}
    try:
        df, _failed = fetch_missing_games(path, gamecodes, fetch_one, **kwargs)
    except Exception as e:
        print(f"  WARNING: game metadata fetch failed ({type(e).__name__}: {e}); "
              f"keeping existing {path}")
        df = pd.read_csv(path) if os.path.exists(path) else pd.DataFrame()
    print(f"{path}: {len(df)} games")
    return df


if __name__ == '__main__':
    n_played = len(played_gamecodes(f'schedule_{CURRENT_SEASON}.json'))
    if not n_played:
        print("No played games yet; nothing to fetch.")
        sys.exit(0)
    games = fetch_games_metadata()
    # exit 1 only if games were played but nothing could be cached
    sys.exit(1 if games.empty else 0)
