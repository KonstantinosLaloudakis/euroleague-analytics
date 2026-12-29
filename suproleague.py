"""The SuproLeague of 2000-01: reading data_cache/suproleague/ and its rules. No network.

The files are FIBA's (`fetch_suproleague.py`) and are kept apart from the league's. A game is the SuproLeague's when it
is of season `SEASON` and its code is above `AFTER`. Without the folder every function gives nothing; a folder with a
file missing, unreadable or of another shape raises ValueError, so that half a season is never published.
"""
import json
import os

import pandas as pd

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

_WHOLE = ['season', 'gamecode', 'round', 'team_pts', 'opp_pts', 'pts', 'fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta',
          'oreb', 'dreb', 'reb', 'ast', 'stl', 'tov', 'blk', 'blk_against', 'pf', 'fd', 'pir', 'plus_minus']
_DTYPES = {**player_games.DTYPES, **dict.fromkeys(_WHOLE, 'Int64'), 'starter': 'boolean'}


_GAME_KEYS = {'gamecode', 'fiba', 'date', 'phase', 'round', 'home', 'away', 'score', 'ot', 'group'}
_PERSON_KEYS = {'fiba', 'name', 'born', 'known'}


def is_supro(season, gamecode):
    """For one game, or for two columns at once."""
    return (season == SEASON) & (gamecode > AFTER)


def supro_rows(pg):
    """Which rows of a table with `season` and `gamecode` are the SuproLeague's."""
    return is_supro(pg['season'], pg['gamecode'])


def _json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def _with_keys(found, keys):
    if not all(isinstance(x, dict) and keys <= x.keys() for x in found):
        raise ValueError(f"an entry without {', '.join(sorted(keys))}")


def _games(path):
    found = _json(path)
    if not isinstance(found, list):
        raise ValueError('not a list of games')
    _with_keys(found, _GAME_KEYS)
    return found


def _people(path):
    found = _json(path)
    if not isinstance(found, dict):
        raise ValueError('not an object of people')
    _with_keys(found.values(), _PERSON_KEYS)
    return found


def _table(path):
    table = pd.read_csv(path, dtype=_DTYPES)
    if list(table.columns) != player_games.COLUMNS:
        raise ValueError('other columns than player_games.COLUMNS')
    return table


def _read(cache_dir):
    """{file name: content} of all three files, None without the folder."""
    folder = os.path.join(cache_dir, FOLDER)
    if not os.path.isdir(folder):
        return None
    out = {}
    for name, read in (('games.json', _games), ('player_games.csv', _table), ('people.json', _people)):
        path = os.path.join(folder, name)
        try:
            out[name] = read(path)
        except (OSError, ValueError, TypeError) as e:
            raise ValueError(f'{path}: {e}') from e
    unknown = set(out['player_games.csv']['gamecode']) - {g['gamecode'] for g in out['games.json']}
    if unknown:
        path = os.path.join(folder, 'player_games.csv')
        raise ValueError(f"{path}: rows of game(s) not in games.json: {', '.join(sorted(map(str, unknown)))}")
    return out


def load(cache_dir, usecols=None):
    """The player-game rows in `player_games.COLUMNS` and 'ot' (of the game); None without the folder. `usecols`:
    only these columns, in the table's order."""
    data = _read(cache_dir)
    if data is None:
        return None
    rows = data['player_games.csv']
    rows['ot'] = rows['gamecode'].map({g['gamecode']: g['ot'] for g in data['games.json']}).astype('Int64')
    return rows if usecols is None else rows[[c for c in rows.columns if c in set(usecols)]]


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


def standings(games):
    """{'RS': [{group, pos, code, w, l}, ...]} from the group games: by wins, then wins and point difference in the
    games among the tied clubs, then the difference in all games."""
    out = []
    played = [g for g in games if g['phase'] == 'RS']
    for group in sorted({g['group'] for g in played}):
        results = [(g['home'], g['away'], g['score'][0] - g['score'][1]) for g in played if g['group'] == group]
        clubs = sorted({c for home, away, _ in results for c in (home, away)})

        def record(club, among):
            margins = [m if club == home else -m for home, away, m in results
                       if club in (home, away) and home in among and away in among]
            return sum(m > 0 for m in margins), sum(margins), len(margins)

        wins = {c: record(c, clubs)[0] for c in clubs}

        def place(club):
            tied = {c for c in clubs if wins[c] == wins[club]}
            return (wins[club], *record(club, tied)[:2], record(club, clubs)[1])

        for pos, club in enumerate(sorted(clubs, key=place, reverse=True), 1):
            out.append({'group': group, 'pos': pos, 'code': club, 'w': wins[club],
                        'l': record(club, clubs)[2] - wins[club]})
    return {'RS': out}


def tables(cache_dir):
    """The final group tables in the shape of final_standings.json; {} without the folder."""
    data = _read(cache_dir)
    return {} if data is None else standings(data['games.json'])
