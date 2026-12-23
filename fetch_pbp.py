import os
import sys

from euroleague_api import play_by_play_data

from incremental_fetch import fetch_log_path, fetch_missing_games, played_game_dates, played_gamecodes
from player_games import fix_codes
from season_config import CURRENT_SEASON


def fetch_and_cache_pbp(season=CURRENT_SEASON):
    file_path = f'pbp_{season}.csv'
    if '--rebuild' in sys.argv:
        for path in (file_path, fetch_log_path(file_path)):
            if os.path.exists(path):
                os.remove(path)
    pbp = play_by_play_data.PlayByPlay()
    schedule_path = f'schedule_{season}.json'
    gamecodes = played_gamecodes(schedule_path)
    print(f"Play-by-play {season}: {len(gamecodes)} played games in schedule")
    # also refetch recent and longest-unfetched games: the league corrects play-by-play for weeks
    df, failed = fetch_missing_games(
        file_path, gamecodes, lambda gc: fix_codes(pbp.get_game_play_by_play_data(season, gc), season, 'PLAYER_ID'),
        refresh_dates=played_game_dates(schedule_path))
    print(f"{file_path}: {len(df)} events, {df['Gamecode'].nunique() if not df.empty else 0} games")
    return df, failed


if __name__ == '__main__':
    df, failed = fetch_and_cache_pbp()
    # exit 1 only if games were played but nothing could be cached
    n_played = len(played_gamecodes(f'schedule_{CURRENT_SEASON}.json'))
    sys.exit(1 if (n_played and df.empty) else 0)
