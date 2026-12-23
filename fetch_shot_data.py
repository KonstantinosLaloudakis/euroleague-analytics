import argparse
import os
import shutil
import sys

from euroleague_api import shot_data

from incremental_fetch import fetch_log_path, fetch_missing_games, played_game_dates, played_gamecodes
from player_games import fix_codes
from season_config import CURRENT_SEASON


def fetch_and_cache_shot_data(season=CURRENT_SEASON):
    # Save both in data folder and in root to ensure compatibility with all scripts
    file_path_data = f'data/shot_data_{season}_{season}.csv'
    file_path_root = f'shot_data_{season}_{season}.csv'

    if '--rebuild' in sys.argv:
        for p in (file_path_data, file_path_root, fetch_log_path(file_path_data)):
            if os.path.exists(p):
                os.remove(p)
    os.makedirs('data', exist_ok=True)
    # Seed the data/ cache from the root copy if only that exists
    if not os.path.exists(file_path_data) and os.path.exists(file_path_root):
        shutil.copyfile(file_path_root, file_path_data)

    shots = shot_data.ShotData()
    gamecodes = played_gamecodes(f'schedule_{season}.json')
    print(f"Shot data {season}: {len(gamecodes)} played games in schedule")
    # also refetch recent and longest-unfetched games: the league corrects shot data after the game
    df, failed = fetch_missing_games(
        file_path_data, gamecodes, lambda gc: fix_codes(shots.get_game_shot_data(season, gc), season, 'ID_PLAYER'),
        refresh_dates=played_game_dates(f'schedule_{season}.json') if season == CURRENT_SEASON else None)

    if os.path.exists(file_path_data):
        shutil.copyfile(file_path_data, file_path_root)
    print(f"{file_path_data}: {len(df)} shots, {df['Gamecode'].nunique() if not df.empty else 0} games")
    return df, failed


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Fetch EuroLeague shot data')
    parser.add_argument('--season', type=int, default=CURRENT_SEASON,
                        help=f'Season year to fetch (default: {CURRENT_SEASON})')
    parser.add_argument('--force', action='store_true', help='No-op (kept for compatibility)')
    parser.add_argument('--rebuild', action='store_true', help='Discard cache and re-fetch everything')
    args = parser.parse_args()
    df, failed = fetch_and_cache_shot_data(season=args.season)
    # exit 1 only if games were played but nothing could be cached
    n_played = len(played_gamecodes(f'schedule_{CURRENT_SEASON}.json'))
    sys.exit(1 if (n_played and df.empty) else 0)
