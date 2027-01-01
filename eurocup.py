"""The EuroCup seasons (the ULEB Cup at first) of every player of data_cache/eurocup/ (`fetch_eurocup.py`), for the
career files. No network.

`same_person.json` there, kept by hand, joins our code (most are `F` codes: FIBA's seasons, the SuproLeague) to the league's code of the
same person: our code -> {code, name, born, why}.
"""
import glob
import json
import os

import pandas as pd

import player_games
from fetch_player_career_stats import career_summary
from player_pages import _AVERAGES, _pct, box_season_row
from season_config import CURRENT_SEASON, EUROCUP_SEASONS

FOLDER = 'eurocup'


def _json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def careers(cache_dir, aliases=None, required=None):
    """Our code -> {'seasons': rows newest first, 'career'}; `aliases` are the builder's. None without the folder, or a
    file of a `required` season (the finished ones by default): part of a history must not replace a whole one. The files
    hold games with playing time (`player_games.game_rows`), and a reviewed line without one (`fetch_eurocup.NO_TIME`),
    which counts as a game."""
    folder = os.path.join(cache_dir, FOLDER)
    if required is None:
        required = [s for s in EUROCUP_SEASONS if s < CURRENT_SEASON]
    csv = lambda s: os.path.join(folder, f'player_games_{s}.csv')
    clubs = lambda s: os.path.join(folder, f'clubs_{s}.json')
    stored = player_games.of_seasons(glob.glob(csv('*')), EUROCUP_SEASONS)
    seasons = sorted({*required, *(s for s in EUROCUP_SEASONS if csv(s) in stored)})
    missing = [s for s in seasons if not (os.path.isfile(csv(s)) and os.path.isfile(clubs(s)))]
    if missing or not os.path.isdir(folder):
        what = f'files of season(s) {missing} missing in {folder}' if os.path.isdir(folder) else f'no folder {folder}'
        print(f'EuroCup: {what}; the published EuroCup tables stay')
        return None
    if not seasons:
        return {}

    same = os.path.join(folder, 'same_person.json')
    joined = {v['code']: ours for ours, v in _json(same).items()} if os.path.isfile(same) else {}
    games = pd.concat([pd.read_csv(csv(s), dtype=player_games.DTYPES) for s in seasons], ignore_index=True)
    games['player_id'] = games['player_id'].replace({**joined, **(aliases or {})})
    names = {s: {code: name.strip() for code, name in _json(clubs(s)).items()} for s in seasons}

    out = {}
    for code, pg in games.groupby('player_id'):
        rows = [box_season_row(sg, int(s), names[int(s)]) for s, sg in reversed(list(pg.groupby('season')))]
        career = career_summary(rows)
        # from the games' sums, not from the rows' rounded averages
        for key, (col, decimals) in _AVERAGES.items():
            if key in career and (count := int(pg[col].count())):
                career[key] = round(float(pg[col].sum()) / count, decimals)
        for kind in ('fg2', 'fg3', 'ft'):
            career[f'{kind}_pct'] = _pct(float(pg[f'{kind}m'].sum()), float(pg[f'{kind}a'].sum()))
        out[code] = {'seasons': rows, 'career': career}
    return out
