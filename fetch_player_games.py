"""Fetch official per-player per-game box scores into data_cache/player_games_{season}.csv.

One row per player per game (see player_games.COLUMNS), for any season since 2007-08.
Past-season schedules are fetched once into data_cache/; the current season reads the
root schedule_{S}.json written by fetch_schedule.py.

A game whose live box score is blank or broken is read from the league's v2 game stats instead
(2018-19 game 21, Khimki - Efes, exists only there). So are the games of WRONG_LIVE, whose live box score looks
complete but is wrong.

The download also carries the official team totals, which count what is credited to no player: they go to
data_cache/team_totals_{season}.json (team_totals.py). A cached game without them is fetched again.

The seasons before play-by-play (--early, by hand) have no live box score: every game is read from the v2 game stats, a
second apart, waiting out rate limits. The forfeits of player_games.FORFEITS are not asked for.

Usage: python fetch_player_games.py [--season S | --all | --early] [--rebuild] [--refetch GC [GC ...]]
"""
import argparse
import json
import os
import time

import pandas as pd
import requests
from euroleague_api.boxscore_data import BoxScoreData

import fetch_coaches
import team_totals
from fetch_schedule import fetch_and_cache_schedule
from incremental_fetch import (NoRetry, fetch_log_path, fetch_missing_games, played_game_dates,
                               played_gamecodes)
from player_games import (COLUMNS, DTYPES, FORFEITS, SCORE_DIFFERENCES, fix_team, game_rows, schedule_context,
                          v2_box)
from season_config import ALL_SEASONS, CURRENT_SEASON, EARLY_SEASONS, FIRST_SEASON

CACHE_DIR = 'data_cache'
V2_STATS = 'https://api-live.euroleague.net/v2/competitions/E/seasons/E{season}/games/{gamecode}/stats'
# (season, gamecode) read from v2 only. 2017-18 game 14, Khimki - Zalgiris: the live box score misses a Khimki
# player and reads 66-77; the game ended 85-77.
WRONG_LIVE = {(2017, 14)}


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


def fetch_v2_stats(season, gamecode):
    """The league's v2 stats payload of one game. Before play-by-play a rate limit is waited out (hundreds of games in
    a row are asked for), and repeated failures give None."""
    url = V2_STATS.format(season=season, gamecode=gamecode)
    if season < FIRST_SEASON:
        return fetch_coaches._get_json(requests, url, pause=fetch_coaches.EARLY_PAUSE)
    r = requests.get(url, headers={'Accept': 'application/json'}, timeout=20)
    r.raise_for_status()
    return r.json()


def fetch_season(season, box=None, sleep=None, rebuild=False, fallback=None):
    """Incrementally cache the season's player-game rows; returns (DataFrame, failed gamecodes). A season before
    play-by-play is read from the v2 stats only.

    rebuild=True deletes the season's CSV first (e.g. to refetch games cached mid-game).
    fallback(season, gamecode) returns the v2 stats of a game without a live box score (default: the league's API,
    unless a `box` is passed).
    """
    if rebuild:
        for p in (cache_path(season), fetch_log_path(cache_path(season))):
            if os.path.exists(p):
                os.remove(p)
    early = season < FIRST_SEASON
    def pause():
        # before every request of an early season: a pause after it would be skipped when a game fails
        (sleep or time.sleep)(fetch_coaches.EARLY_PAUSE)

    if early and not os.path.exists(schedule_path(season)):
        pause()         # the request before it may be the last game of the season before
    path = _ensure_schedule(season)
    gamecodes = [gc for gc in played_gamecodes(path) if (season, gc) not in FORFEITS]
    with open(path, encoding='utf-8') as f:
        context = schedule_context(json.load(f))
    if box is None:
        box, fallback = BoxScoreData('E'), fallback or fetch_v2_stats
    print(f"Player games {season}: {len(gamecodes)} played games in schedule")
    totals = {}

    def fetch_one(gc):
        try:
            wrong = fallback is not None and (season, gc) in WRONG_LIVE
            raw = None if early or wrong else box.get_players_boxscore_stats(season, gc)
        except Exception as e:  # noqa: BLE001 - a blank game raises too
            if fallback is None:
                raise
            print(f"    game {gc}: live box score failed ({type(e).__name__})")
            raw = None
        if (raw is None or raw.empty) and fallback is not None:
            if early:
                pause()
            payload = fallback(season, gc)
            raw = v2_box(payload, check=(season, gc) not in SCORE_DIFFERENCES)
            if raw is not None:
                print(f"    game {gc}: box score from the v2 game stats")
            elif early and payload is not None:     # None: the request itself failed, so it is worth repeating
                raise NoRetry("v2 box score refused (blank, or the players' points miss the team total)")
        if raw is None or raw.empty:
            return pd.DataFrame(columns=COLUMNS)
        raw = raw.assign(Team=raw['Team'].map(lambda code: fix_team(season, code)))
        totals[gc] = team_totals.from_box(raw)
        return game_rows(raw, season, gc, context.get(gc))

    os.makedirs(CACHE_DIR, exist_ok=True)
    kwargs = {} if sleep is None else {'sleep': sleep}
    if early:
        kwargs['delay'] = 0
    if season == CURRENT_SEASON:
        # the league corrects box scores after the game: also refetch recent and longest-unfetched games
        kwargs['refresh_dates'] = played_game_dates(path)
    df, failed = fetch_missing_games(cache_path(season), gamecodes, fetch_one, gamecode_col='gamecode',
                                    dtype=DTYPES, also=set(gamecodes) - set(team_totals.load(season, CACHE_DIR)),
                                    **kwargs)
    kept = team_totals.update(season, totals, df, CACHE_DIR)
    without = sorted(set() if df.empty else set(df['gamecode'].astype(int)) - set(kept))
    if without:
        print(f"  WARNING: no official team totals for {len(without)} games, will retry next run: {without[:10]}")
    return df, failed


def main(argv=None):
    parser = argparse.ArgumentParser(description='Fetch per-game player box scores')
    which = parser.add_mutually_exclusive_group()
    which.add_argument('--season', type=int, default=CURRENT_SEASON, help='Season year (default: current season)')
    which.add_argument('--all', action='store_true', help='Fetch every season in ALL_SEASONS')
    which.add_argument('--early', action='store_true', help='Fetch every season before play-by-play')
    parser.add_argument('--rebuild', action='store_true', help='Delete the season CSV(s) and refetch everything')
    parser.add_argument('--refetch', type=int, nargs='+', metavar='GC',
                        help='Drop these gamecodes from the season CSV, then refetch them')
    args = parser.parse_args(argv)

    for s in (EARLY_SEASONS if args.early else ALL_SEASONS if args.all else [args.season]):
        if args.refetch and not args.rebuild:
            print(f"{s}: dropped {drop_games(s, args.refetch)} rows for games {args.refetch}")
        df, failed = fetch_season(s, rebuild=args.rebuild)
        games = df['gamecode'].nunique() if not df.empty else 0
        print(f"{s}: {len(df)} rows, {games} games, failed: {failed or 'none'}", flush=True)


if __name__ == '__main__':
    main()
