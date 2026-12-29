"""Official team totals of every game: data_cache/team_totals_{season}.json.

A team's official total is more than the sum of its players: rebounds and turnovers credited to nobody (3 rebounds a
game) are in it, and they count in the team's PIR. The totals are the box score's own `Total` rows, kept by
fetch_player_games.py from the download it makes for the players.

File: {"cols": [...], "games": {gamecode: {team: [one value per column]}}}, one game per line. Every season's file is
committed, the current one too.
"""
import json
import os

import pandas as pd

from player_games import STAT_COLUMNS

CACHE_DIR = 'data_cache'
COLS = list(STAT_COLUMNS)


def path(season, cache_dir=CACHE_DIR):
    return os.path.join(cache_dir, f'team_totals_{season}.json')


def from_box(box):
    """{team: [values in COLS order]} from a box-score frame's Total rows; None unless there are two complete ones."""
    rows = box[box['Player_ID'].astype(str).str.strip() == 'Total']
    if len(rows) != 2 or not set(STAT_COLUMNS.values()) <= set(rows.columns):
        return None
    out = {}
    for _, r in rows.iterrows():
        values = pd.to_numeric(r[list(STAT_COLUMNS.values())], errors='coerce')
        if values.isna().any() or not values.iloc[0] > 0:
            return None
        out[str(r['Team']).strip()] = [int(v) for v in values]
    return out if len(out) == 2 else None


def load(season, cache_dir=CACHE_DIR):
    """{gamecode (int): {team: {column: value}}}; {} without a file."""
    if not os.path.exists(path(season, cache_dir)):
        return {}
    with open(path(season, cache_dir), encoding='utf-8') as f:
        data = json.load(f)
    return {int(gc): {t: dict(zip(data['cols'], v)) for t, v in teams.items()} for gc, teams in data['games'].items()}


def frame(seasons, cache_dir=CACHE_DIR):
    """The totals of `seasons` as one frame: season, gamecode, team and COLS. Empty without any file."""
    return pd.DataFrame([(s, gc, t, *(v[c] for c in COLS)) for s in seasons for gc, teams in load(s, cache_dir).items()
                         for t, v in teams.items()], columns=['season', 'gamecode', 'team'] + COLS)


def read(season, cache_dir=CACHE_DIR):
    """`frame` of one season; a ValueError naming the file when it cannot be read, with the season in its `seasons`."""
    try:
        return frame([season], cache_dir)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        error = ValueError(f'{path(season, cache_dir)} is not readable ({e})')
        error.seasons = [season]
        raise error from e


def joined(frames):
    """The `frame`s of several seasons as one; those without games add nothing (their columns have no type)."""
    found = [f for f in frames if not f.empty]
    return pd.concat(found, ignore_index=True) if found else frame([])


def save(season, games, cache_dir=CACHE_DIR):
    """Write {gamecode: {team: {column: value}}}, only when the file changes. Returns True if written."""
    lines = [f'{json.dumps(str(gc))}: ' + json.dumps({t: [games[gc][t][c] for c in COLS] for t in sorted(games[gc])},
                                                     separators=(',', ':')) for gc in sorted(games)]
    text = '{"cols": ' + json.dumps(COLS) + ',\n"games": {\n' + ',\n'.join(lines) + '\n}}\n'
    p = path(season, cache_dir)
    if os.path.exists(p):
        with open(p, encoding='utf-8') as f:
            if f.read() == text:
                return False
    os.makedirs(cache_dir, exist_ok=True)
    with open(p + '.tmp', 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    os.replace(p + '.tmp', p)
    return True


def scores(games):
    """{gamecode: {team: points}} of a player-games frame."""
    out = {}
    for gc, team, pts in games[['gamecode', 'team', 'team_pts']].drop_duplicates(['gamecode', 'team']).itertuples(
            index=False):
        out.setdefault(int(gc), {})[team] = None if pd.isna(pts) else int(pts)
    return out


def matches(teams, score):
    """Are these the totals of the game with this {team: points}? A half-filled download is not."""
    return bool(teams) and {t: v['pts'] for t, v in teams.items()} == score


def update(season, fetched, games, cache_dir=CACHE_DIR):
    """Merge newly fetched totals ({gamecode: `from_box` result}) into the season's file. A game in `games` (the
    season's player rows) keeps only totals that match its score. Returns what the file holds."""
    score = {} if games.empty else scores(games)
    new = {gc: {t: dict(zip(COLS, v)) for t, v in teams.items()} for gc, teams in fetched.items() if teams}
    old = load(season, cache_dir)
    merged = dict(old)
    for gc, s in score.items():
        good = next((c for c in (new.get(gc), old.get(gc)) if matches(c, s)), None)
        merged.pop(gc, None)
        if good:
            merged[gc] = good
    if merged or old:
        save(season, merged, cache_dir)
    return merged
