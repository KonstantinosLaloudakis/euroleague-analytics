"""A folder of FIBA's data (games.json, player_games.csv, people.json): reading, shape checks and group tables, for
`suproleague.py` and `fiba_seasons.py`. No network.
crowds.csv beside them is read on its own.

Without the folder `read` gives None; a folder with a file missing, unreadable or of another shape raises ValueError, so
that half a season is never published.
"""
import json
import os

import pandas as pd

import player_games

WHOLE = ['season', 'gamecode', 'round', 'team_pts', 'opp_pts', 'pts', 'fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta',
          'oreb', 'dreb', 'reb', 'ast', 'stl', 'tov', 'blk', 'blk_against', 'pf', 'fd', 'pir', 'plus_minus']
DTYPES = {**player_games.DTYPES, **dict.fromkeys(WHOLE, 'Int64'), 'starter': 'boolean'}

PERSON_KEYS = {'fiba', 'name', 'born', 'known'}

# crowds.csv: a file of its own beside the three, so that they stay as they are
CROWD_COLUMNS = ['season', 'gamecode', 'arena', 'city', 'crowd']
_CROWD_DTYPES = {'season': 'Int64', 'gamecode': 'Int64', 'arena': str, 'city': str, 'crowd': 'Int64'}


def _json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def _with_keys(found, keys):
    if not all(isinstance(x, dict) and keys <= x.keys() for x in found):
        raise ValueError(f"an entry without {', '.join(sorted(keys))}")


def _games(path, keys):
    found = _json(path)
    if not isinstance(found, list):
        raise ValueError('not a list of games')
    _with_keys(found, keys)
    return found


def _people(path):
    found = _json(path)
    if not isinstance(found, dict):
        raise ValueError('not an object of people')
    _with_keys(found.values(), PERSON_KEYS)
    return found


def _table(path):
    table = pd.read_csv(path, dtype=DTYPES)
    if list(table.columns) != player_games.COLUMNS:
        raise ValueError('other columns than player_games.COLUMNS')
    return table


def read(folder, game_keys, game_id):
    """{file name: content} of all three files, None without the folder. `game_keys`: what every game has; `game_id`: the
    columns that name a game, in the table and in games.json."""
    if not os.path.isdir(folder):
        return None
    out = {}
    for name, load in (('games.json', lambda p: _games(p, game_keys)), ('player_games.csv', _table),
                       ('people.json', _people)):
        path = os.path.join(folder, name)
        try:
            out[name] = load(path)
        except (OSError, ValueError, TypeError) as e:
            raise ValueError(f'{path}: {e}') from e
    listed = {tuple(g[k] for k in game_id) for g in out['games.json']}
    unknown = set(out['player_games.csv'][list(game_id)].itertuples(index=False, name=None)) - listed
    if unknown:
        path = os.path.join(folder, 'player_games.csv')
        named = ', '.join(' '.join(map(str, key)) for key in sorted(unknown))
        raise ValueError(f'{path}: rows of game(s) not in games.json: {named}')
    return out


def crowd_rows(fiba_games, ours):
    """The table of crowds.csv. `fiba_games`: FIBA's games by id; `ours`: (season, gamecode, FIBA's id) of the games. A
    crowd of 0 is not known."""
    rows = []
    for season, gamecode, i in sorted(ours):
        game = fiba_games[i]
        rows.append([season, gamecode, game['venueName'], game['hostCity'], game['spectators'] or None])
    table = pd.DataFrame(rows, columns=CROWD_COLUMNS)
    return table.astype(dict.fromkeys(['season', 'gamecode', 'crowd'], 'Int64'))     # a name that is None stays empty


def write_crowds(folder, table):
    table.to_csv(os.path.join(folder, 'crowds.csv'), index=False, lineterminator='\n')


def read_crowds(folder):
    """The table of crowds.csv; empty without the folder or the file."""
    path = os.path.join(folder, 'crowds.csv')
    if not os.path.isfile(path):
        return pd.DataFrame(columns=CROWD_COLUMNS).astype(_CROWD_DTYPES)
    try:
        table = pd.read_csv(path, dtype=_CROWD_DTYPES, keep_default_na=False, na_values=[''])
    except (OSError, ValueError, TypeError) as e:
        raise ValueError(f'{path}: {e}') from e
    if list(table.columns) != CROWD_COLUMNS:
        raise ValueError(f'{path}: other columns than fiba_files.CROWD_COLUMNS')
    return table


def with_ot(data, game_id):
    """The table of `read` with 'ot' (of the row's game)."""
    rows = data['player_games.csv']
    ot = {tuple(g[k] for k in game_id): g['ot'] for g in data['games.json']}
    rows['ot'] = pd.array([ot[key] for key in rows[list(game_id)].itertuples(index=False, name=None)], dtype='Int64')
    return rows


def only(rows, usecols):
    """Only these columns, in the table's order."""
    return rows if usecols is None else rows[[c for c in rows.columns if c in set(usecols)]]


def ranking(clubs, games):
    """[{pos, code, w, l}, ...] of `clubs` from every game of theirs in `games`: by wins, then wins and point difference
    in the games among the tied clubs, then the difference in all their games."""
    results = [(g['home'], g['away'], g['score'][0] - g['score'][1]) for g in games]
    clubs = sorted(clubs)

    def record(club, among=None):
        margins = [m if club == home else -m for home, away, m in results
                   if club in (home, away) and (among is None or (home in among and away in among))]
        return sum(m > 0 for m in margins), sum(margins), len(margins)

    wins = {c: record(c)[0] for c in clubs}

    def place(club):
        tied = {c for c in clubs if wins[c] == wins[club]}
        return (wins[club], *record(club, tied)[:2], record(club)[1])

    return [{'pos': pos, 'code': club, 'w': wins[club], 'l': record(club)[2] - wins[club]}
            for pos, club in enumerate(sorted(clubs, key=place, reverse=True), 1)]
