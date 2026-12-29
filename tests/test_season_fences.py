"""Seasons with box scores only (before 2007-08) stay out of whatever did not ask for them."""
import glob
import os
import re
import subprocess

import build_percentiles
import build_twins
import player_games
from season_config import FIRST_BOX_SEASON, FIRST_SEASON
from tests.test_build_percentiles import _write_csv
from tests.test_build_twins import PLAYERS, _season_csv

ROOT = os.path.join(os.path.dirname(__file__), '..')
# every root script that globs the box-score files, and the seasons it may read
SEASON_LIST = {
    **dict.fromkeys(['build_percentiles.py', 'build_twins.py', 'check_birth_countries.py', 'fetch_transfers.py'],
                    'ALL_SEASONS'),
    **dict.fromkeys(['build_player_pages.py', 'build_rivalry_notes.py', 'build_round_hooks.py'], 'BOX_SEASONS'),
}


def test_of_seasons_picks_by_the_year_in_the_name():
    paths = ['c/player_games_2000.csv', 'c/player_games_2007.csv', 'c/player_games_2007_fetched.json']
    assert player_games.of_seasons(paths, [2007, 2008]) == ['c/player_games_2007.csv']


def test_nobody_reads_every_box_score_file_unasked():
    """A root script that globs player_games_*.csv passes the result through of_seasons."""
    tracked = subprocess.run(['git', 'ls-files', '*.py'], cwd=ROOT, capture_output=True, text=True,
                             check=True).stdout.split()
    readers = []
    for name in tracked:
        if '/' in name:
            continue
        with open(os.path.join(ROOT, name), encoding='utf-8') as fh:
            source = fh.read()
        if 'player_games_*.csv' in source or 'CSV_GLOB' in source:
            readers.append(name)
            listed = re.findall(r'of_seasons\([^\n]*, (\w+_SEASONS)\)', source)
            assert listed == [SEASON_LIST.get(name)], f'{name}: which seasons does it read?'
    assert set(readers) == set(SEASON_LIST)


def _outputs(folder):
    out = {}
    for path in glob.glob(os.path.join(str(folder), '*.json')):
        with open(path, 'rb') as fh:
            out[os.path.basename(path)] = fh.read()
    return out


def test_twins_leave_out_a_box_only_season(tmp_path):
    def run(name, seasons):
        folder = tmp_path / name
        folder.mkdir()
        for season in seasons:
            players = PLAYERS if season == FIRST_SEASON else [
                (p, n, dict(kw, pts=kw['pts'] + 7)) for p, n, kw in PLAYERS]
            _season_csv(folder / f'player_games_{season}.csv', season, players)
        build_twins.build(csv_glob=str(folder / 'player_games_*.csv'), career_path=str(folder / 'none.json'),
                          out_dir=str(folder / 'out'))
        return _outputs(folder / 'out')

    without = run('without', [FIRST_SEASON])
    assert len(without) == 5
    assert run('with', [FIRST_BOX_SEASON, FIRST_SEASON]) == without


def test_percentiles_leave_out_a_box_only_season(tmp_path):
    def run(name, seasons):
        folder = tmp_path / name
        folder.mkdir()
        for season in seasons:
            _write_csv(folder / f'player_games_{season}.csv', season,
                       {'001': ('ONE, PLAYER', 10), str(season): ('OTHER, PLAYER', 20)})
        build_percentiles.main(csv_glob=str(folder / 'player_games_*.csv'),
                               career_path=str(folder / 'none.json'),
                               dashboard_path=str(folder / 'none.json'), out_dir=str(folder / 'out'))
        return _outputs(folder / 'out')

    without = run('without', [FIRST_SEASON])
    assert list(without) == [f'{FIRST_SEASON}.json']
    assert run('with', [FIRST_BOX_SEASON, FIRST_SEASON]) == without
