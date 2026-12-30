"""The SuproLeague of 2000-01: reading data_cache/suproleague/ and its rules. No network.

The files are FIBA's (`fetch_suproleague.py`) and are kept apart from the league's. A game is the SuproLeague's when it
is of season `SEASON` and its code is above `AFTER`. Without the folder every function gives nothing; a folder with a
file missing, unreadable or of another shape raises ValueError, so that half a season is never published.
"""
import os

import pandas as pd

import fiba_files
import player_games
import season_formats

SEASON = season_formats.SPLIT_EUROPE
COMP = 'S'                      # `comp` of a row or file in JSON; the league's have none
PAGE_ID = f'{SEASON}s'          # seasons.html?season=, series.html?season=
AFTER = 1000                    # game codes start above it
FOLDER = 'suproleague'

_SIENA = "Siena: the players' points miss the final score, the log of one player (Ron Rowan) is empty"
# Reviewed: game code -> why the players' points miss the final score. The game is kept and the official score counts.
INCOMPLETE = {code: _SIENA for code in (1026, 1034, 1042, 1053, 1066, 1074, 1085, 1091, 1101, 1117, 1126, 1136, 1143)}
# Siena lacks a player's line in all but one of its games (points or minutes), so no team figure of its box scores counts.
NO_TEAM_FIGURES = {'SIE'}

_GAME_KEYS = {'gamecode', 'fiba', 'date', 'phase', 'round', 'home', 'away', 'score', 'ot', 'group'}


def is_supro(season, gamecode):
    """For one game, or for two columns at once."""
    return (season == SEASON) & (gamecode > AFTER)


def supro_rows(pg):
    """Which rows of a table with `season` and `gamecode` are the SuproLeague's."""
    return is_supro(pg['season'], pg['gamecode'])


def _read(cache_dir):
    return fiba_files.read(os.path.join(cache_dir, FOLDER), _GAME_KEYS, ['gamecode'])


def load(cache_dir, usecols=None):
    """The player-game rows in `player_games.COLUMNS` and 'ot' (of the game); None without the folder. `usecols`:
    only these columns, in the table's order."""
    data = _read(cache_dir)
    if data is None:
        return None
    return fiba_files.only(fiba_files.with_ot(data, ['gamecode']), usecols)


def games(cache_dir):
    """Every game: gamecode, fiba, date, phase, round, home, away, score [home, away], ot (0 or 1), group."""
    data = _read(cache_dir)
    return [] if data is None else data['games.json']


def people(cache_dir):
    """Our code -> {fiba, name, born, known, why?}; `known`: on the site before the SuproLeague."""
    data = _read(cache_dir)
    return {} if data is None else data['people.json']


def with_rows(pg, cache_dir):
    """The league's player-games with the SuproLeague's rows after them; `pg` itself without the folder."""
    rows = load(cache_dir)
    return pg if rows is None else pd.concat([pg, rows.drop(columns='ot')], ignore_index=True)


def crowds(cache_dir):
    """season, gamecode, arena, city and crowd of every game, as FIBA has them; empty without the folder or the file."""
    return fiba_files.read_crowds(os.path.join(cache_dir, FOLDER))


def standings(games):
    """{'RS': [{group, pos, code, w, l}, ...]} from the group games: by wins, then wins and point difference in the
    games among the tied clubs, then the difference in all games."""
    out = []
    played = [g for g in games if g['phase'] == 'RS']
    for group in sorted({g['group'] for g in played}):
        mine = [g for g in played if g['group'] == group]
        clubs = {c for g in mine for c in (g['home'], g['away'])}
        out += [{'group': group, **row} for row in fiba_files.ranking(clubs, mine)]
    return {'RS': out}


def tables(cache_dir):
    """The final group tables in the shape of final_standings.json; {} without the folder."""
    data = _read(cache_dir)
    return {} if data is None else standings(data['games.json'])
