"""Pipeline step: Hub round hooks (milestones, streaks) and On this day data."""
import glob
import json
import os
import sys

import pandas as pd
import requests

import fiba_seasons
import player_games
from build_player_pages import CSV_GLOB, _write_if_changed
from round_hooks import _in_season, build_round_hooks, fetch_birthdays, on_this_day
import suproleague
from season_config import BOX_SEASONS, CURRENT_SEASON

OUT_DIR = os.path.join('docs', 'data', 'current')
ROSTER_CACHE = os.path.join('data_cache', f'roster_{CURRENT_SEASON}.json')


def _dump(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')


def main(csv_glob=CSV_GLOB, out_dir=OUT_DIR, roster_cache=ROSTER_CACHE, get=requests.get):
    paths = player_games.of_seasons(sorted(glob.glob(csv_glob)), BOX_SEASONS)
    frames = [pd.read_csv(p, dtype=player_games.DTYPES) for p in paths]
    games = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=player_games.COLUMNS)
    cache_dir = os.path.dirname(csv_glob) or '.'
    games = fiba_seasons.with_rows(suproleague.with_rows(games, cache_dir), cache_dir)
    cur = _in_season(games, CURRENT_SEASON)
    if cur.empty:
        # new season, no games yet: write the empty shape so last season's cards disappear
        birthdays = []
    else:
        roster = fetch_birthdays(CURRENT_SEASON, roster_cache, get=get)
        active = set(cur['player_id'])
        birthdays = [b for b in roster if b['player_id'] in active]
    hooks = build_round_hooks(games, CURRENT_SEASON)
    written = [_write_if_changed(os.path.join(out_dir, 'round_hooks.json'), _dump(hooks)),
               _write_if_changed(os.path.join(out_dir, 'on_this_day.json'),
                                 _dump(on_this_day(games, birthdays)))]
    print(f'Round hooks: {sum(written)} file(s) written, {len(written) - sum(written)} unchanged.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
