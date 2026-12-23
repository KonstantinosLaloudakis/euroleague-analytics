"""Team strength going into every game, for the win-probability formula (wp_model_utils.py).

A running rating per team, updated after each game by the result and the margin: 60 points of home edge (none in the
Final Four), and each new season starts from 75% of last season's distance to the average. It also keeps the plain Elo
at the end of each completed season, which calculate_elo.py starts the new season from.

Results come from the official box scores (data_cache/player_games_{S}.csv). Games of the current season that are not
there yet (the daily replay workflow has no box scores) are read from the play-by-play and the schedule.

Writes data_cache/team_strength.json ({season: {gamecode: [home minus away before the game, neutral court 0/1]}}) and
data_cache/elo_season_snapshots.json. Every season is recomputed on each run (a few seconds), so neither can go stale.

Usage:
    python team_strength.py
"""
import json
import math
import os

import pandas as pd

from player_games import DTYPES
from season_config import ALL_SEASONS, COMPLETED_SEASONS, CURRENT_SEASON

START = 1500
CARRY = 0.75
HOME = 60            # rating points
MOV_K = 16           # step for a one-log-point margin
PLAIN_K = 10         # the plain Elo of calculate_elo.py
STRENGTH_PATH = os.path.join('data_cache', 'team_strength.json')
SNAPSHOT_PATH = os.path.join('data_cache', 'elo_season_snapshots.json')
COLUMNS = ['season', 'gamecode', 'date', 'phase', 'home', 'away', 'home_pts', 'away_pts']


def box_results(season, cache_dir='data_cache'):
    """One row per game with a box score (empty without the file)."""
    path = os.path.join(cache_dir, f'player_games_{season}.csv')
    if not os.path.exists(path):
        return pd.DataFrame(columns=COLUMNS)
    pg = pd.read_csv(path, dtype=DTYPES,
                     usecols=['gamecode', 'date', 'phase', 'team', 'opp', 'home', 'team_pts', 'opp_pts'])
    h = pg[pg['home'] == True].dropna(subset=['team_pts', 'opp_pts']).drop_duplicates('gamecode')  # noqa: E712
    return pd.DataFrame({'season': season, 'gamecode': h['gamecode'].astype(int), 'date': h['date'].astype(str).str[:10],
                         'phase': h['phase'], 'home': h['team'], 'away': h['opp'],
                         'home_pts': h['team_pts'].astype(int), 'away_pts': h['opp_pts'].astype(int)})[COLUMNS]


def pbp_results(pbp, schedule, season):
    """The same rows from play-by-play final scores, for the games the schedule marks as played."""
    final = pbp.groupby('Gamecode')[['POINTS_A', 'POINTS_B']].max().dropna()
    rows = []
    for g in schedule:
        gc = int(str(g['gamecode']).split('_')[-1])
        if str(g.get('played', '')).lower() != 'true' or gc not in final.index:
            continue
        a, b = final.loc[gc]
        rows.append((season, gc, pd.to_datetime(g['date']).strftime('%Y-%m-%d'), g['round'], g['homecode'],
                     g['awaycode'], int(a), int(b)))
    return pd.DataFrame(rows, columns=COLUMNS)


def current_results(season=CURRENT_SEASON):
    """Box scores first, then the games only the play-by-play has."""
    frames = [box_results(season)]
    schedule = f'schedule_{season}.json'
    if os.path.exists(schedule):
        with open(schedule, encoding='utf-8') as f:
            rows = json.load(f)
        for path in (f'pbp_{season}.csv', os.path.join('data_cache', f'pbp_{season}.csv')):
            if os.path.exists(path):
                pbp = pd.read_csv(path, usecols=['Gamecode', 'POINTS_A', 'POINTS_B'], low_memory=False)
                frames.append(pbp_results(pbp, rows, season))
    frames = [f for f in frames if len(f)]
    if not frames:
        return pd.DataFrame(columns=COLUMNS)
    return pd.concat(frames, ignore_index=True).drop_duplicates('gamecode')


def _expected(gap):
    return 1 / (1 + 10 ** (-gap / 400))


def _new_season(ratings):
    return {team: START + CARRY * (r - START) for team, r in ratings.items()}


def rate(results):
    """({season: {gamecode: [strength gap before the game, neutral]}}, {season: {team: plain Elo at its end}})."""
    rating, plain = {}, {}
    strengths, snapshots = {}, {}
    for season, games in results.groupby('season', sort=True):
        rating, plain = _new_season(rating), _new_season(plain)
        out = strengths[str(season)] = {}
        for g in games.sort_values(['date', 'gamecode'], kind='mergesort').itertuples(index=False):
            neutral = g.phase == 'FF'
            margin = g.home_pts - g.away_pts
            won = margin > 0
            h, a = rating.get(g.home, START), rating.get(g.away, START)
            out[str(int(g.gamecode))] = [round(h - a, 1), int(neutral)]
            gap = h - a + (0 if neutral else HOME)
            # a big margin counts for more, less so when the winner was expected to win big
            k = MOV_K * math.log(abs(margin) + 1) * 2.2 / ((gap if won else -gap) * 0.001 + 2.2)
            step = k * (won - _expected(gap))
            rating[g.home], rating[g.away] = h + step, a - step

            h, a = plain.get(g.home, START), plain.get(g.away, START)
            step = PLAIN_K * (won - _expected(h - a))
            plain[g.home], plain[g.away] = h + step, a - step
        snapshots[str(season)] = {team: round(r, 2) for team, r in plain.items()}
    return strengths, snapshots


def _write(path, data):
    """Write JSON only when it changed, so an unchanged run leaves no diff."""
    text = json.dumps(data, separators=(',', ':'))
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            if f.read() == text:
                return False
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    return True


def main():
    frames = []
    for season in ALL_SEASONS:
        frame = current_results(season) if season == CURRENT_SEASON else box_results(season)
        if frame.empty and season in COMPLETED_SEASONS:
            raise SystemExit(f'data_cache/player_games_{season}.csv is missing: nothing written.')
        if len(frame):
            frames.append(frame)
    strengths, snapshots = rate(pd.concat(frames, ignore_index=True))
    _write(STRENGTH_PATH, strengths)
    _write(SNAPSHOT_PATH, {s: v for s, v in snapshots.items() if int(s) in COMPLETED_SEASONS})
    n = {s: len(g) for s, g in strengths.items()}
    print(f'Team strength: {sum(n.values())} games, {n.get(str(CURRENT_SEASON), 0)} this season.')


if __name__ == '__main__':
    main()
