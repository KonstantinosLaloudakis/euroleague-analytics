"""
Best team games: single-game team records from the Game Finder's team files.

load() reads docs/data/finder/teams/{S}.json, one row per team and game. build_output()
ranks the top rows per venue and stat for docs/data/current/team_highs.json (written by
build_team_highs.py), club_bests() picks each club's best game per venue and stat.
"""
import json
import os
from datetime import date

import game_highs
import suproleague
from pbp_games import rank_by, season_span
from season_config import season_label

VENUES = ('all', 'home', 'away')
# list name -> Finder column, in the order of game_highs' lists; a team's points are its score
COLUMNS = {stat: 'tp' if col == 'pts' else col for stat, col in game_highs.STATS.items()}
CONTENT_KEYS = ('seasons', 'current_season', 'games_scanned') + VENUES


def _read(path, decode):
    try:
        with open(path, encoding='utf-8') as f:
            return decode(json.load(f))
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ValueError(f'cannot read {path} ({type(e).__name__}: {e})') from e


def load(data_dir):
    """One dict per team and game of every season in finder/index.json: the season file's `cols` and `season`.
    ValueError when the index or a listed season cannot be read."""
    finder = os.path.join(data_dir, 'finder')
    rows = []
    for season in _read(os.path.join(finder, 'index.json'), lambda d: d['seasons']):
        rows += _read(os.path.join(finder, 'teams', f'{season}.json'),
                      lambda d: [{**dict(zip(d['cols'], values)), 'season': season} for values in zip(*d['data'])])
    return rows


def at(rows, venue):
    """The rows of one venue. A Final Four game is on neutral ground: neither home nor away."""
    if venue == 'all':
        return rows
    home = venue == 'home'
    return [r for r in rows if r['ph'] != 'FF' and bool(r['home']) is home]


def _row(r):
    supro = suproleague.is_supro(r['season'], r['gc'])
    return {
        'season': r['season'], 'phase': r['ph'], 'round': r['rd'], 'gamecode': r['gc'], 'team': r['team'],
        'opp': r['opp'], 'home': bool(r['home']), 'won': bool(r['won']), 'final': f"{r['tp']}-{r['op']}",
        'ot': r['ot'], 'line': {stat: r[col] for stat, col in COLUMNS.items()},
        **({'comp': suproleague.COMP} if supro else {}),
    }


def build_output(rows, current_season, replay, generated=None):
    """`replay(season, gamecode)`: is there a Replay page for the game?"""
    out = {
        'generated': generated or date.today().isoformat(),
        'seasons': season_span(rows),
        'current_season': current_season,
        'games_scanned': len({(r['season'], r['gc']) for r in rows}),
    }
    for venue in VENUES:
        lines = [_row(r) for r in at(rows, venue)]
        out[venue] = {}
        for stat in COLUMNS:
            top = rank_by([{**l, 'value': l['line'][stat]} for l in lines if l['line'][stat] is not None], 'value')
            for r in top:
                r['season_label'] = season_label(r['season'])
                r['has_replay'] = replay(r['season'], r['gamecode'])
            out[venue][stat] = top
    return out


def _best(rows, col):
    """The earliest of the games with the highest figure above 0, None without one."""
    top = max((r[col] for r in rows if r[col] is not None), default=0)
    if top <= 0:
        return None
    games = [r for r in rows if r[col] == top]
    first = min(games, key=lambda r: (r['season'], r['date'], r['gc']))
    return {'v': top, 'n': len(games), 'season': first['season'], 'gamecode': first['gc'], 'date': first['date'],
            'opp': first['opp'], 'home': bool(first['home']), 'score': [first['tp'], first['op']], 'ot': first['ot']}


def club_bests(rows):
    """{team: {venue: {stat: game}}}, the stats named as the box scores' columns; a stat without a figure is left out."""
    clubs = {}
    for r in rows:
        clubs.setdefault(r['team'], []).append(r)
    out = {}
    for team, games in clubs.items():
        out[team] = {}
        for venue in VENUES:
            there = at(games, venue)
            bests = {key: _best(there, col) for key, col in zip(game_highs.STATS.values(), COLUMNS.values())}
            out[team][venue] = {key: best for key, best in bests.items() if best}
    return out
