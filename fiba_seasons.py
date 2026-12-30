"""The seasons before FIRST_BOX_SEASON, which FIBA ran: reading data_cache/fiba/ and its rules. No network.

The files are FIBA's (`fetch_fiba_seasons.py`) and are kept apart from the league's. Game codes start at 1 in each
season, so a game is (season, gamecode). Without the folder every function gives nothing; a folder with a file missing,
unreadable or of another shape raises ValueError.
"""
import os

import pandas as pd

import fiba_files
import player_games
from season_config import FIRST_FIBA_SEASON

FOLDER = 'fiba'
FIRST_EDITION = 2159        # FIBA's id of the competition of FIRST_FIBA_SEASON; each later season has the next one


def season_of(edition):
    return FIRST_FIBA_SEASON + edition - FIRST_EDITION


# Reviewed: (season, club) -> why the players' points of some of its games miss the final score. The games are kept and
# the official score counts.
INCOMPLETE = {
    (season, club): f'FIBA has no figures for {who}one of the club’s players'
    for season, club, who in [
        (1991, 'ARI', ''), (1991, 'DHE', 'Marco de Waard, '), (1993, 'PAN', ''), (1994, 'OLY', ''),      # '' = a player
        (1996, 'BAR', 'Ramon Rivas, '), (1997, 'PAO', 'Ron Rowan, '), (1997, 'AEK', 'Ramon Rivas, '),     # FIBA does
        (1997, 'VIR', '')]                                                                               # not list
}


_GAME_KEYS = {'season', 'gamecode', 'fiba', 'date', 'phase', 'round', 'home', 'away', 'score', 'ot', 'group'}
_GAME_ID = ['season', 'gamecode']


def _read(cache_dir):
    return fiba_files.read(os.path.join(cache_dir, FOLDER), _GAME_KEYS, _GAME_ID)


def load(cache_dir, usecols=None, placeholders=False):
    """The player-game rows in `player_games.COLUMNS` and 'ot' (of the game); None without the folder. `usecols`: only
    these columns, in the table's order. `placeholders`: also the rows of the games without any player, one for a team,
    with the score and no player or figure."""
    data = _read(cache_dir)
    if data is None:
        return None
    rows = fiba_files.with_ot(data, _GAME_ID)
    if not placeholders:
        rows = rows[rows['player_id'].notna()].reset_index(drop=True)
    return fiba_files.only(rows, usecols)


def with_rows(pg, cache_dir, placeholders=False):
    """The league's player-games with FIBA's rows after them; `pg` itself without the folder."""
    rows = load(cache_dir, usecols=player_games.COLUMNS, placeholders=placeholders)
    return pg if rows is None else pd.concat([pg, rows], ignore_index=True)


def games(cache_dir):
    """Every game: season, gamecode, fiba, date, phase, round, home, away, score [home, away], ot (0 to 3), group."""
    data = _read(cache_dir)
    return [] if data is None else data['games.json']


def people(cache_dir):
    """Our code -> {fiba, name, born, known, why?}. `known`: the league has a code for the person (box score or register
    of birth dates), which does not mean that the site already has a page for them."""
    data = _read(cache_dir)
    return {} if data is None else data['people.json']


def crowds(cache_dir):
    """season, gamecode, arena, city and crowd of every game, as FIBA has them; empty without the folder or the file."""
    return fiba_files.read_crowds(os.path.join(cache_dir, FOLDER))


def standings(games):
    """{season: {'RS': [{group, pos, code, w, l}, ...]}}: the groups of each season's last group stage. A club's line
    counts all its group games of the season, so from 1996-97 also those of the first stage."""
    out = {}
    for season in sorted({g['season'] for g in games}):
        played = [g for g in games if g['season'] == season and g['phase'] == 'RS']
        last = max(g['round'] for g in played)
        rows = []
        for group in sorted({g['group'] for g in played if g['round'] == last}):
            clubs = {c for g in played if g['group'] == group for c in (g['home'], g['away'])}
            rows += [{'group': group, **row} for row in fiba_files.ranking(clubs, played)]
        out[season] = {'RS': rows}
    return out


def tables(cache_dir):
    """season -> its final group tables, in the shape of final_standings.json; {} without the folder."""
    data = _read(cache_dir)
    return {} if data is None else standings(data['games.json'])
