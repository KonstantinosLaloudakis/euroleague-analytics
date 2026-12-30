"""Pipeline step: Rivalry Notes for every pair of current teams."""
import glob
import json
import os
import sys

import pandas as pd

import fiba_seasons
import player_games
from build_player_pages import CSV_GLOB, _write_if_changed
from rivalry_notes import build_rivalry_notes, current_teams
import suproleague
from season_config import BOX_SEASONS, CURRENT_SEASON

OUT_PATH = os.path.join('docs', 'data', 'current', 'rivalry_notes.json')
SCHEDULE_PATH = f'schedule_{CURRENT_SEASON}.json'


def _dump(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')


def load_games(csv_glob=CSV_GLOB):
    """The player-games of every season, with the SuproLeague's and FIBA's where their folders are beside them. FIBA's
    games without any player have a row for each team, with the score."""
    paths = player_games.of_seasons(sorted(glob.glob(csv_glob)), BOX_SEASONS)
    frames = [pd.read_csv(p, dtype=player_games.DTYPES) for p in paths]
    games = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=player_games.COLUMNS)
    cache_dir = os.path.dirname(csv_glob) or '.'
    return fiba_seasons.with_rows(suproleague.with_rows(games, cache_dir), cache_dir, placeholders=True)


def main(csv_glob=CSV_GLOB, out_path=OUT_PATH, schedule_path=SCHEDULE_PATH):
    games = load_games(csv_glob)
    teams = current_teams(games, CURRENT_SEASON, schedule_path)
    notes = build_rivalry_notes(games, CURRENT_SEASON, teams)
    written = _write_if_changed(out_path, _dump(notes))
    print(f"Rivalry notes: {len(notes['pairs'])} pairs, {'written' if written else 'unchanged'}.")
    return 0


if __name__ == '__main__':
    sys.exit(main())
