"""Fetch official per-player per-game box scores into data_cache/player_games_{season}.csv.

One row per player per game (see player_games.COLUMNS), for any season since 2007-08.
Past-season schedules are fetched once into data_cache/; the current season reads the
root schedule_{S}.json written by fetch_schedule.py.

Usage: python fetch_player_games.py [--season S] [--all] [--rebuild] [--refetch GC [GC ...]]
"""
import argparse
import json
import os

import pandas as pd
from euroleague_api.boxscore_data import BoxScoreData

from fetch_schedule import fetch_and_cache_schedule
from incremental_fetch import fetch_log_path, fetch_missing_games, played_game_dates, played_gamecodes
from player_games import COLUMNS, DTYPES, game_rows, schedule_context
from season_config import ALL_SEASONS, CURRENT_SEASON

CACHE_DIR = 'data_cache'


def schedule_path(season):
    if season == CURRENT_SEASON:
        return f'schedule_{season}.json'
    return os.path.join(CACHE_DIR, f'schedule_{season}.json')


def _ensure_schedule(season):
    path = schedule_path(season)
    if os.path.exists(path):
        return path
    if season == CURRENT_SEASON:
        fetch_and_cache_schedule(season)
    else:
        os.makedirs(CACHE_DIR, exist_ok=True)
        fetch_and_cache_schedule(season, out_dir=CACHE_DIR)
    return path


def cache_path(season):
    return os.path.join(CACHE_DIR, f'player_games_{season}.csv')


def drop_games(season, gamecodes):
    """Remove these gamecodes from the season's CSV (so the next fetch refetches them); returns rows removed."""
    path = cache_path(season)
    if not os.path.exists(path):
        return 0
    df = pd.read_csv(path, low_memory=False, dtype=DTYPES)
    keep = df[~df['gamecode'].isin([int(g) for g in gamecodes])]
    removed = len(df) - len(keep)
    if removed:
        tmp = path + '.tmp'
        keep.to_csv(tmp, index=False)
        os.replace(tmp, path)
    return removed


def fetch_season(season, box=None, sleep=None, rebuild=False):
    """Incrementally cache the season's player-game rows; returns (DataFrame, failed gamecodes).

    rebuild=True deletes the season's CSV first (e.g. to refetch games cached mid-game).
    """
    if rebuild:
        for p in (cache_path(season), fetch_log_path(cache_path(season))):
            if os.path.exists(p):
                os.remove(p)
    path = _ensure_schedule(season)
    gamecodes = played_gamecodes(path)
    with open(path, encoding='utf-8') as f:
        context = schedule_context(json.load(f))
    box = box or BoxScoreData('E')
    print(f"Player games {season}: {len(gamecodes)} played games in schedule")

    def fetch_one(gc):
        raw = box.get_players_boxscore_stats(season, gc)
        if raw is None or raw.empty:
            return pd.DataFrame(columns=COLUMNS)
        return game_rows(raw, season, gc, context.get(gc))

    os.makedirs(CACHE_DIR, exist_ok=True)
    kwargs = {} if sleep is None else {'sleep': sleep}
    if season == CURRENT_SEASON:
        # the league corrects box scores after the game: also refetch recent and longest-unfetched games
        kwargs['refresh_dates'] = played_game_dates(path)
    df, failed = fetch_missing_games(cache_path(season), gamecodes, fetch_one, gamecode_col='gamecode',
                                    dtype=DTYPES, **kwargs)
    return df, failed


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Fetch per-game player box scores')
    parser.add_argument('--season', type=int, default=CURRENT_SEASON, help='Season year (default: current season)')
    parser.add_argument('--all', action='store_true', help='Fetch every season in ALL_SEASONS')
    parser.add_argument('--rebuild', action='store_true', help='Delete the season CSV(s) and refetch everything')
    parser.add_argument('--refetch', type=int, nargs='+', metavar='GC',
                        help='Drop these gamecodes from the season CSV, then refetch them')
    args = parser.parse_args()

    for s in (ALL_SEASONS if args.all else [args.season]):
        if args.refetch and not args.rebuild:
            print(f"{s}: dropped {drop_games(s, args.refetch)} rows for games {args.refetch}")
        df, failed = fetch_season(s, rebuild=args.rebuild)
        games = df['gamecode'].nunique() if not df.empty else 0
        print(f"{s}: {len(df)} rows, {games} games, failed: {failed or 'none'}")
