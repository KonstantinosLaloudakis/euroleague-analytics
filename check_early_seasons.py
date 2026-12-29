"""Hold the box scores of the seasons before play-by-play against the league's own figures (by hand, needs the API).

Per season, two requests: the game list, whose final scores must be the team points of our rows, and the season
statistics of all players, whose games, points, rebounds and assists must be the sums of our rows. Prints every
difference and exits 1 if there is one. The final scores also go to tests/fixtures/early_scores.json, which
tests/test_early_seasons.py holds the box scores against without the API.

Usage: python check_early_seasons.py
"""
import json
import os
import sys
import time

import pandas as pd

import fetch_coaches
from build_onoff import write_if_changed
from player_games import DTYPES, FORFEITS, fix_code, normalize_player_id
from season_config import EARLY_SEASONS

CACHE_DIR = 'data_cache'
SCORES_PATH = os.path.join('tests', 'fixtures', 'early_scores.json')
API = 'https://api-live.euroleague.net'
GAMES_URL = API + '/v2/competitions/E/seasons/E{season}/games'
PLAYERS_URL = (API + '/v3/competitions/E/statistics/players/traditional'
               '?seasonMode=Single&seasonCode=E{season}&statisticMode=Accumulated&limit=1000')
# our column -> the league's
TOTALS = {'games': 'gamesPlayed', 'pts': 'pointsScored', 'reb': 'totalRebounds', 'ast': 'assists'}


def ask(url):
    """The payload; a second's pause after each request, rate limits waited out."""
    import requests
    payload = fetch_coaches._get_json(requests, url, pause=fetch_coaches.EARLY_PAUSE)
    time.sleep(fetch_coaches.EARLY_PAUSE)
    if payload is None:
        raise SystemExit(f'no answer from {url}')
    return payload


def scores(payload):
    """{gamecode: [home points, away points]} of the played games."""
    return {int(g['gameCode']): [int(g['local']['score']), int(g['road']['score'])]
            for g in payload['data'] if g['played']}


def score_differences(season, final, pg):
    """Lines for games whose team points are not the final score, or that only one side has."""
    def points(rows):
        return int(rows['team_pts'].iloc[0]) if len(rows) else None      # None: we have no rows of that side

    ours = {int(gc): [points(g[g['home']]), points(g[~g['home']])] for gc, g in pg.groupby('gamecode')}
    forfeits = {gc for s, gc in FORFEITS if s == season}
    return [f'{season} game {gc}: final score {final.get(gc)}, ours {ours.get(gc)}'
            for gc in sorted(set(final) | set(ours)) if gc not in forfeits and final.get(gc) != ours.get(gc)]


def player_differences(season, payload, pg):
    """Lines for players whose season totals are not the league's."""
    ours = pg.groupby('player_id').agg(games=('gamecode', 'nunique'), pts=('pts', 'sum'), reb=('reb', 'sum'),
                                       ast=('ast', 'sum'), name=('player_name', 'last'))
    theirs, lines = {}, []
    for p in payload['players']:
        code = fix_code(season, normalize_player_id(p['player']['code']), prefix='')
        if code in theirs:
            lines.append(f'{season} {code}: the league lists it more than once')
        theirs[code] = p
    for code in sorted(set(ours.index) | set(theirs)):
        league = theirs.get(code)
        if league is None:
            lines.append(f"{season} {code} {ours.loc[code, 'name']}: not in the league's season statistics")
            continue
        for column, key in TOTALS.items():
            mine = int(ours.loc[code, column]) if code in ours.index else 0
            if mine != round(league[key]):
                lines.append(f"{season} {code} {league['player']['name']}: {column} {mine}, league {round(league[key])}")
    return lines


def main():
    final, lines = {}, []
    for season in EARLY_SEASONS:
        pg = pd.read_csv(os.path.join(CACHE_DIR, f'player_games_{season}.csv'), dtype=DTYPES)
        final[season] = scores(ask(GAMES_URL.format(season=season)))
        found = score_differences(season, final[season], pg) + player_differences(
            season, ask(PLAYERS_URL.format(season=season)), pg)
        print(f'{season}: {len(final[season])} played games, {pg["gamecode"].nunique()} with box scores, '
              f'{len(found)} difference(s)')
        lines += found
    os.makedirs(os.path.dirname(SCORES_PATH), exist_ok=True)
    write_if_changed(SCORES_PATH, {str(s): {str(gc): v for gc, v in sorted(games.items())}
                                   for s, games in final.items()})
    print('\n'.join(lines) or 'No differences.')
    return 1 if lines else 0


if __name__ == '__main__':
    sys.exit(main())
