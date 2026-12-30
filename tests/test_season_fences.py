"""Seasons with box scores only (before 2007-08) stay out of whatever did not ask for them."""
import ast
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
# a call that globs the box-score files to read them, by the pattern or a variable that holds it
# (`not glob.glob(...)` only asks whether a file is there)
BOX_GLOB = re.compile(r'(?<!not glob\.)\bi?glob\([^\n]*(?:player_games_\*\.csv|CSV_GLOB|csv_glob)')


def _fences(source):
    """(box-score globs, the seasons each of_seasons call names)."""
    return len(BOX_GLOB.findall(source)), re.findall(r'of_seasons\([^\n]*, (\w+_SEASONS)\)', source)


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
            globs, listed = _fences(source)
            assert listed == [SEASON_LIST.get(name)], f'{name}: which seasons does it read?'
            assert globs == len(listed), f'{name}: {globs} box-score globs, {len(listed)} of them fenced'
    assert set(readers) == set(SEASON_LIST)


def test_a_second_glob_without_a_fence_is_counted():
    source = ("a = player_games.of_seasons(sorted(glob.glob(csv_glob)), BOX_SEASONS)\n"
              "b = sorted(glob.glob('data_cache/player_games_*.csv'))\n"
              "if not glob.glob(csv_glob): pass\n")
    assert _fences(source) == (2, ['BOX_SEASONS'])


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


# the seasons before FIRST_BOX_SEASON (FIBA's): only these builders may ask for them
FIBA_READERS = {'build_player_pages.py', 'build_game_highs.py', 'build_clubs.py', 'build_seasons.py',
                'build_series.py', 'build_awards.py', 'build_rivalry_notes.py', 'build_round_hooks.py', 'build_aging.py',
                'build_home_court.py'}
# where `load_fiba` and `fiba_seasons.load` / `with_rows` are written
FIBA_DEFINED_IN = {'fiba_seasons.py', 'page_data.py'}


def _reads_fiba(source):
    """Does the code call or import `load_fiba`, `fiba_seasons.load` or `fiba_seasons.with_rows`? Comments and docstrings do not count."""
    nodes = list(ast.walk(ast.parse(source)))
    readers = {'fiba_seasons'} | {a.asname for n in nodes if isinstance(n, ast.Import) for a in n.names
                                  if a.name == 'fiba_seasons' and a.asname}
    for node in nodes:
        if isinstance(node, ast.ImportFrom):
            names = {a.name for a in node.names}
            if 'load_fiba' in names or node.module == 'fiba_seasons' and names & {'load', 'with_rows', '*'}:
                return True
        elif isinstance(node, ast.Name) and node.id == 'load_fiba':
            return True
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            if node.attr == 'load_fiba' or node.attr in ('load', 'with_rows') and node.value.id in readers:
                return True
    return False


def test_only_these_scripts_read_the_nineties():
    tracked = subprocess.run(['git', 'ls-files', '*.py'], cwd=ROOT, capture_output=True, text=True,
                             check=True).stdout.split()
    readers = set()
    for name in tracked:
        if '/' not in name and name not in FIBA_DEFINED_IN:
            with open(os.path.join(ROOT, name), encoding='utf-8') as fh:
                if _reads_fiba(fh.read()):
                    readers.add(name)
    assert readers <= FIBA_READERS, readers - FIBA_READERS


def test_the_fence_sees_each_way_of_reading():
    for source in ('found = load_fiba(cache_dir, USECOLS)', 'pg = fiba_seasons.load(cache_dir)',
                   'found = page_data.load_fiba(cache_dir, USECOLS)', 'from page_data import (DATA_DIR,\n    load_fiba)',
                   'from fiba_seasons import load', 'from fiba_seasons import load as read',
                   'from fiba_seasons import *', 'fiba_seasons.with_rows(pg, cache_dir)', 'import fiba_seasons as fs\nfs.load(cache_dir)',
                   'from page_data import load_fiba as read', 'import page_data as data\ndata.load_fiba(d, c)'):
        assert _reads_fiba(source), source
    assert not _reads_fiba('import fiba_seasons as fs\nfs.people(d)')
    assert not _reads_fiba('"""`fiba_seasons.load`"""\nfiba_seasons.people(d); fiba_seasons.INCOMPLETE  # load_fiba')
