"""Player-game box scores of the EuroCup (the ULEB Cup until 2007-08), from the league's v2 game stats, into
data_cache/eurocup/: player_games_{S}.csv (player_games.COLUMNS) and clubs_{S}.json, the clubs' names of that season.

    python fetch_eurocup.py                  # the current season: new games, and the recent ones again
    python fetch_eurocup.py --from S --to S  # these seasons, by hand

A game without a club code or name, whose players' points miss a team's total, or whose totals miss the score of the games list, gets no rows,
unless it is in `SCORE_DIFFERENCES`: its rows carry the list's score and the players keep the points the league gives
them. The games of `NOT_PLAYED` are not asked for, and the lines of `NO_TIME` are kept with empty minutes. A list
that fails, is short of its own total or has fewer played games than the stored file changes nothing. After a 401 or 403
nothing more is asked. Without --from the run ends well whatever happens and in about five minutes at most: it must
not stop the nightly update, whose step has a time limit; what it did not get, it gets another night. With --from it
retries for longer and exits 1 on any trouble.
"""
import argparse
import json
import os
import sys
import time
from datetime import date

import pandas as pd
import requests

from incremental_fetch import NoRetry, fetch_missing_games
from player_games import COLUMNS, DTYPES, game_rows, v2_box
from season_config import CURRENT_SEASON

URL = 'https://api-live.euroleague.net/v2/competitions/U/seasons/U{season}/games'
HEADERS = {'Accept': 'application/json', 'User-Agent': 'stats-client/1.0'}
LIMIT = 500             # games a request
PAUSE = 1.0             # seconds before every request
RETRY_WAIT = 5          # seconds before the second try of a page of the games list
NIGHT = 240             # seconds after which the nightly run starts no request; the last one may still time out

# Reviewed: (season, gamecode) -> why the players' points miss the final score. The game is kept and the score of the
# games list counts; any other such game is refused.
SCORE_DIFFERENCES = {
    (2003, 40): 'Cologne: players 56 of 66, a line missing (179 of 200 minutes)',
    (2004, 14): 'Chalon: players 85, final score 83',
    (2004, 49): 'Maroussi: players 74 of 76, a line missing (183 of 200 minutes)',
    (2004, 81): 'Makedonikos: players 81 of 86, a line missing (203.5 of 225 minutes)',
    (2004, 103): 'Lietuvos Rytas: players 62 of 85, minutes complete',
    (2004, 110): 'Liege: players 59 of 74, a line missing (178 of 200 minutes)',
    (2004, 125): 'Benfica: players 56 of 68, a line missing (168 of 200 minutes)',
    (2004, 138): 'Dynamo Moscow: players 88, final score 83; Fetisov has 4 points without playing time',
    (2005, 4): 'Asvel: players 69, final score 58',
    (2005, 21): 'Charleroi: players 59 of 63, minutes complete',
    (2005, 91): 'Alicante: players 56 of 62, a line missing (173.5 of 200 minutes)',
    (2005, 113): 'Panionios: players 51 of 58, a line missing (179 of 200 minutes)',
}

# Reviewed: games the list calls played although nobody was on court. Not asked for and not counted.
NOT_PLAYED = {(2008, 72): 'Turk Telekom - Bnei Hasharon, 20-0 by forfeit: every line is empty'}

# Reviewed, like `player_games.NO_TIME`: (season, gamecode, code) -> 'mm:ss' of a player with statistics but no playing
# time; None where the league has no time for the line either (the row's minutes stay empty).
NO_TIME = {
    (2024, 106, '009299'): None,        # Mantas Rubstavicius, Lietkabelis: 19 points, 3 rebounds, started
}


class Stop(BaseException):
    """Nothing more is asked: a 401 or 403, or the night's time is used up. Not an Exception, so that no retry on the way
    up asks again."""


def _requester(get, sleep, deadline, clock):
    """The one function that makes requests, as ask(url, params=None)."""
    def ask(url, params=None):
        if deadline is not None and clock() >= deadline:
            raise Stop("the night's time is used up")
        sleep(PAUSE)
        # the league's cache keeps one answer per address whatever Accept says, so XML somebody else asked for comes back
        answer = (get or requests.get)(url, params={**(params or {}), 'format': 'json'}, headers=HEADERS, timeout=30)
        if answer.status_code in (401, 403):
            raise Stop(f'the league refused with {answer.status_code}: {url}')
        answer.raise_for_status()
        return answer.json()
    return ask


def _page(season, offset, ask, sleep):
    for last in (False, True):
        try:
            found = ask(URL.format(season=season), {'limit': LIMIT, 'offset': offset})
            return int(found['total']), list(found['data'])
        except (requests.RequestException, ValueError, KeyError, TypeError):
            if last:
                raise
            sleep(RETRY_WAIT)


def _games(season, ask, sleep):
    """{gamecode: game} of the played games of a season's list."""
    total, data = _page(season, 0, ask, sleep)
    while len(data) < total:
        more = _page(season, len(data), ask, sleep)[1]
        if not more:
            raise ValueError(f'{len(data)} of {total} games in the list')
        data += more
    played = [g for g in data if g.get('played')]
    games = {int(g['gameCode']): g for g in played}
    if len(games) < len(played):
        raise ValueError('a game code twice in the list')
    return {code: g for code, g in games.items() if (season, code) not in NOT_PLAYED}


def _blank(value):
    return not str(value or '').strip()


def _named(game):
    """Both sides of a listed game have a club code and name."""
    return not any(_blank((game[side].get('club') or {}).get(key)) for side in ('local', 'road')
                   for key in ('code', 'name'))


def _write_clubs(games, path):
    """Merged into the file: a club the list no longer has keeps its name for the games stored."""
    clubs = {}
    if os.path.isfile(path):
        with open(path, encoding='utf-8') as f:
            clubs = json.load(f)
    clubs.update({g[side]['club']['code']: g[side]['club']['name'] for g in games.values() if _named(g)
                  for side in ('local', 'road')})
    text = json.dumps(clubs, ensure_ascii=False, indent=0, sort_keys=True) + '\n'
    if os.path.isfile(path):
        with open(path, encoding='utf-8') as f:
            if f.read() == text:
                return
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def fetch_season(season, cache_dir='data_cache', get=None, sleep=time.sleep, budget=None, clock=time.monotonic):
    """Fetches the season's missing games (of the current season also the ones the league may have corrected) and returns
    the codes of the new games that failed. Raises when the games list cannot be used, and Stop. With a `budget` of
    seconds (the nightly run) no request starts after it and a failing game is asked twice, not five times, so that a few
    of them do not use up the time of the others."""
    ask = _requester(get, sleep, None if budget is None else clock() + budget, clock)
    folder = os.path.join(cache_dir, 'eurocup')
    path = os.path.join(folder, f'player_games_{season}.csv')
    games = _games(season, ask, sleep)
    if os.path.isfile(path):
        stored = pd.read_csv(path, usecols=['gamecode'])['gamecode'].nunique()
        if len(games) < stored:
            raise ValueError(f'{len(games)} played games in the list, the file has {stored}')
    print(f'EuroCup {season}: {len(games)} played games')
    if not games:
        return []
    os.makedirs(folder, exist_ok=True)
    _write_clubs(games, os.path.join(folder, f'clubs_{season}.json'))

    def fetch_one(code):
        if not _named(games[code]):
            raise NoRetry('a club without a code or name in the games list')
        payload = ask(f'{URL.format(season=season)}/{code}/stats')
        listed = (season, code) in SCORE_DIFFERENCES
        box = v2_box(payload, check=not listed)
        if box is None:
            raise NoRetry("blank, or the players' points miss the team total")
        if box['Team'].map(_blank).any():
            raise NoRetry('a club without a code in the box score')
        game = games[code]
        score = {1: game['local']['score'], 0: game['road']['score']}
        totals = box[box['Player_ID'] == 'Total']
        if listed:
            box.loc[totals.index, 'Points'] = totals['Home'].map(score)        # `game_rows` takes the score from here
        elif any(points != score[home] for home, points in zip(totals['Home'], totals['Points'])):
            raise NoRetry('the team totals miss the score of the games list')
        context = {'date': game['date'][:10], 'phase': game['phaseType']['code'], 'round': game['round']}
        rows = game_rows(box, season, code, context, fixes=False, no_time=NO_TIME)
        if (rows['plus_minus'] == 0).all():         # the older games give 0 for everybody: missing, not zero
            rows.loc[:, 'plus_minus'] = pd.NA        # .loc keeps the column's Int64
        return rows

    dates = None
    if season == CURRENT_SEASON:
        dates = {code: date.fromisoformat(g['date'][:10]) for code, g in games.items()}
    # delay=0: the pause is in `ask`. flush_every=1: after a Stop what came before it is kept.
    _, failed = fetch_missing_games(path, sorted(games), fetch_one, gamecode_col='gamecode', dtype=DTYPES,
                                    delay=0, flush_every=1, sleep=sleep, refresh_dates=dates,
                                    max_retries=4 if budget is None else 1)
    return failed


def main(argv=None, get=None, sleep=time.sleep, clock=time.monotonic):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--from', dest='first', type=int, metavar='S', help='first season, by hand')
    parser.add_argument('--to', dest='last', type=int, metavar='S', help='last season, by hand')
    parser.add_argument('--cache-dir', default='data_cache')
    args = parser.parse_args(argv)
    if (args.first is None) != (args.last is None):
        parser.error('--from and --to go together')
    by_hand = args.first is not None
    trouble = False
    for season in range(args.first, args.last + 1) if by_hand else [CURRENT_SEASON]:
        try:
            failed = fetch_season(season, args.cache_dir, get, sleep, None if by_hand else NIGHT, clock)
        except Stop as e:
            print(f'WARNING: nothing more is asked, what came is kept: {e}')
            trouble = True
            break
        except Exception as e:      # whatever the answer holds: the nightly update must go on
            print(f'WARNING: EuroCup {season} not updated: {e!r}')
            trouble = True
        else:
            if failed:
                print(f'{season}: failed games {failed}')
                trouble = True
    return 1 if by_hand and trouble else 0


if __name__ == '__main__':
    sys.exit(main())
