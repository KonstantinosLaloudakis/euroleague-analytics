"""Careers, Records, Finder and search since 2000-01."""
import glob
import json
import re
from pathlib import Path

import pandas as pd

import build_player_pages
import player_games
from fetch_player_career_stats import build_name_index, normalize_name
from player_pages import _cell, records_rankings
from season_config import FIRST_SEASON, season_label
from tests.test_build_player_pages import _setup

ROOT = Path(__file__).resolve().parent.parent
CURRENT = ROOT / 'docs' / 'data' / 'current'


def _player(*seasons, name='DOE, JOHN'):
    return {'name': name, 'seasons': [{'season_code': f'E{s}', 'season': season_label(s)} for s in seasons]}


def test_an_early_player_never_takes_a_later_players_name():
    old, new = _player(2003, 2001), _player(2009)
    for players in ({'NEW': new, 'OLD': old}, {'OLD': old, 'NEW': new}):
        index, collisions = build_name_index(players)
        assert index == {'DOE, JOHN': 'NEW'} and collisions == {'DOE, JOHN'}


def test_of_two_early_namesakes_the_later_career_wins():
    early, later = _player(2001), _player(2005, 2000)
    for players in ({'A': early, 'B': later}, {'B': later, 'A': early}):
        assert build_name_index(players)[0] == {'DOE, JOHN': 'B'}


def test_of_two_later_namesakes_the_last_listed_still_wins():
    assert build_name_index({'A': _player(2024), 'B': _player(2008)})[0] == {'DOE, JOHN': 'B'}


def test_an_unknown_starter_is_empty():
    assert _cell('st', pd.NA) is None
    assert _cell('st', True) == 1 and _cell('st', False) == 0


def _team(gamecode, marked, size=7):
    return [{'gamecode': gamecode, 'player_id': f'T{gamecode}_{i}', 'player_name': f'P{i}, {gamecode}',
             'starter': i < marked} for i in range(size)]


def test_build_leaves_unknown_starters_empty_in_game_and_finder_files(tmp_path):
    kw = _setup(tmp_path, _team(1, 4) + _team(2, 6) + _team(3, 5))
    build_player_pages.build(**kw)

    def st(code):
        f = json.loads((tmp_path / 'players' / f'{code}.json').read_text(encoding='utf-8'))
        return f['seasons']['2008'][0][f['cols'].index('st')]
    assert (st('T1_0'), st('T1_6')) == (1, None)      # four marked: who else started is not known
    assert (st('T2_0'), st('T2_6')) == (None, None)   # six marked: nobody knows
    assert (st('T3_0'), st('T3_6')) == (1, 0)
    finder = json.loads((tmp_path / 'finder' / '2008.json').read_text(encoding='utf-8'))
    by_code = dict(zip(finder['data'][0], finder['data'][finder['cols'].index('st')]))
    assert (by_code['T1_6'], by_code['T2_0'], by_code['T3_6']) == (None, None, 0)


def test_a_club_without_an_official_name_takes_the_reviewed_one(tmp_path):
    kw = _setup(tmp_path, [{'team': 'FOR'}])
    kw['schedule_loader'] = lambda s: [{'homecode': 'FOR', 'hometeam': 'CLIMAMIO BOLOGNA'}]
    build_player_pages.build(**kw)
    career = json.loads((tmp_path / 'career.json').read_text(encoding='utf-8'))
    assert career['players']['P1']['seasons'][0]['team_name'] == 'Fortitudo Bologna'


def test_build_refuses_without_the_early_box_scores(tmp_path):
    kw = _setup(tmp_path, [{}])
    del kw['required_seasons']
    assert {2000, 2006} <= set(build_player_pages.build(**kw)['missing_seasons'])


def test_records_name_their_first_season():
    players = {'A': {**_player(2009, 2001), 'career': {}}, 'B': {**_player(2012), 'career': {}}}
    assert records_rankings(players)['first_season'] == 2001


def _constants_block(name):
    js = (ROOT / 'docs' / 'constants.js').read_text(encoding='utf-8')
    block = js.split(f'const {name}', 1)[1].split('};', 1)[0]
    return dict(re.findall(r"\b([A-Z]{3}):'([^']*)'", block))


def _box_codes():
    codes = set()
    for path in glob.glob(str(ROOT / 'data_cache' / 'player_games_*.csv')):
        games = pd.read_csv(path, usecols=['team', 'opp'])
        codes |= set(games['team']) | set(games['opp'])
    return codes


def test_every_club_in_the_box_scores_has_a_name_and_a_colour():
    codes = _box_codes()
    assert {'UKS', 'ZAD'} <= codes
    assert codes - set(_constants_block('TEAM_NAMES')) == set()
    assert set(player_games.CLUB_NAMES) <= set(_constants_block('TEAM_COLORS'))


def test_reviewed_club_names_are_the_sites_names():
    names = _constants_block('TEAM_NAMES')
    assert len(player_games.CLUB_NAMES) == 24
    assert {c: names.get(c) for c in player_games.CLUB_NAMES} == player_games.CLUB_NAMES


def _load(name):
    return json.loads((CURRENT / name).read_text(encoding='utf-8'))


def test_built_careers_reach_back_to_2000():
    players = _load('player_career_stats.json')['players']
    navarro = next(p for p in players.values() if normalize_name(p['name']) == 'NAVARRO, JUAN CARLOS')
    assert round(navarro['career']['total_pts']) == 4150


def test_built_name_links_go_where_they_went_without_the_early_seasons():
    players = _load('player_career_stats.json')['players']
    later = {}
    for code, p in players.items():
        seasons = [s for s in p['seasons'] if int(s['season_code'][1:]) >= FIRST_SEASON]
        if seasons:
            later[code] = {**p, 'seasons': seasons}
    assert len(later) < len(players)
    before, _ = build_name_index(later)
    index = _load('player_index.json')
    assert {n: index.get(n) for n in before} == before
