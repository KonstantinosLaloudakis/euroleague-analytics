"""Pipeline step: Rivalry Notes for every pair of current teams."""
import glob
import json
import os
import sys

import pandas as pd

import player_games
from build_player_pages import CSV_GLOB, _write_if_changed
from rivalry_notes import build_rivalry_notes, current_teams
from season_config import BOX_SEASONS, CURRENT_SEASON

OUT_PATH = os.path.join('docs', 'data', 'current', 'rivalry_notes.json')
SCHEDULE_PATH = f'schedule_{CURRENT_SEASON}.json'


def _dump(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')


def main(csv_glob=CSV_GLOB, out_path=OUT_PATH, schedule_path=SCHEDULE_PATH):
    paths = player_games.of_seasons(sorted(glob.glob(csv_glob)), BOX_SEASONS)
    frames = [pd.read_csv(p, dtype=player_games.DTYPES) for p in paths]
    games = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=player_games.COLUMNS)
    teams = current_teams(games, CURRENT_SEASON, schedule_path)
    notes = build_rivalry_notes(games, CURRENT_SEASON, teams)
    written = _write_if_changed(out_path, _dump(notes))
    print(f"Rivalry notes: {len(notes['pairs'])} pairs, {'written' if written else 'unchanged'}.")
    return 0


if __name__ == '__main__':
    sys.exit(main())
