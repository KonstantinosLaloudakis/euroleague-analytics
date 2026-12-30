"""Careers, Records, Finder and search since 2000-01."""
import glob
import json
import re
from pathlib import Path

import pandas as pd

import build_player_pages
import player_games
from fetch_player_career_stats import build_name_index, normalize_name, since_first_season
from player_pages import _cell, add_codes, protect_later_names, records_rankings
from season_config import ALL_SEASONS, season_label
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
    assert len(player_games.CLUB_NAMES) == 46
    assert {c: names.get(c) for c in player_games.CLUB_NAMES} == player_games.CLUB_NAMES


def _load(name):
    return json.loads((CURRENT / name).read_text(encoding='utf-8'))


def test_built_careers_reach_back_past_2000():
    players = _load('player_career_stats.json')['players']
    navarro = next(p for p in players.values() if normalize_name(p['name']) == 'NAVARRO, JUAN CARLOS')
    assert round(navarro['career']['total_pts']) == 4319        # 1997-98 and 1999-2000 included


def test_built_name_links_go_where_they_went_without_the_early_seasons():
    players = _load('player_career_stats.json')['players']
    later = since_first_season(players)
    assert len(later) < len(players)
    before, _ = build_name_index(later)
    index = _load('player_index.json')
    assert {n: index.get(n) for n in before} == before


def test_a_later_box_score_spelling_is_not_taken_by_an_early_career():
    players = {'NEW': _player(2022, name='BROWN III, JOHN'), 'OLD': _player(2002, name='BROWN, JOHN')}
    games = pd.DataFrame({'season': [2002, 2022], 'player_name': ['BROWN, JOHN'] * 2, 'player_id': ['OLD', 'NEW']})
    index, _ = build_name_index(players)
    assert protect_later_names(index, players, games) == {'BROWN, JOHN': 'NEW', 'BROWN III, JOHN': 'NEW'}


def test_a_later_spelling_the_index_lacks_is_added():
    players = {'NEW': _player(2022, name='BROWN III, JOHN')}
    games = pd.DataFrame({'season': [2022], 'player_name': ['Brown, John'], 'player_id': ['NEW']})
    assert protect_later_names({'BROWN III, JOHN': 'NEW'}, players, games)['BROWN, JOHN'] == 'NEW'


def test_a_spelling_two_later_players_share_never_leads_to_an_early_career():
    players = {'A': _player(2022, name='A'), 'B': _player(2023, name='B'), 'OLD': _player(2002)}
    games = pd.DataFrame({'season': [2022, 2023], 'player_name': ['DOE, JOHN'] * 2, 'player_id': ['A', 'B']})
    assert protect_later_names({'DOE, JOHN': 'OLD'}, players, games) == {}
    assert protect_later_names({'DOE, JOHN': 'B'}, players, games) == {'DOE, JOHN': 'B'}
    assert protect_later_names({}, players, games) == {}


def test_build_gives_a_later_spelling_to_the_later_player(tmp_path):
    kw = _setup(tmp_path, [{'player_id': 'P1', 'player_name': 'DOE JR, JOHN'},
                           {'season': 2002, 'player_id': 'OLD', 'player_name': 'DOE JR, JOHN', 'date': '2002-10-20'}])
    games = pd.read_csv(tmp_path / 'cache' / 'player_games_2008.csv', dtype=player_games.DTYPES)
    games[games['season'] == 2002].to_csv(tmp_path / 'cache' / 'player_games_2002.csv', index=False)
    games[games['season'] == 2008].to_csv(tmp_path / 'cache' / 'player_games_2008.csv', index=False)
    build_player_pages.build(**kw)
    index = json.loads((tmp_path / 'index.json').read_text(encoding='utf-8'))
    assert index['DOE JR, JOHN'] == 'P1'


def test_a_career_no_name_leads_to_is_a_value_of_the_index():
    players = {'NEW': _player(2022, name='BROWN, JOHN'), 'OLD': _player(2002, name='BROWN, JOHN')}
    assert add_codes({'BROWN, JOHN': 'NEW'}, players) == {'BROWN, JOHN': 'NEW', '#OLD': 'OLD'}


def _lineup_names():
    names = set()
    for path in glob.glob(str(ROOT / 'docs' / 'data' / 'lineups' / '*.json')):
        for rows in json.loads(Path(path).read_text(encoding='utf-8')).values():
            if isinstance(rows, list):
                for r in (r for r in rows if isinstance(r, dict)):
                    players = r.get('players') or []
                    names.update(players if isinstance(players, list) else [players])
    return {normalize_name(n) for n in names}


def test_built_names_of_later_games_never_lead_to_an_early_career():
    players = _load('player_career_stats.json')['players']
    early = players.keys() - since_first_season(players).keys()
    index = _load('player_index.json')
    box = set()
    for path in player_games.of_seasons(glob.glob(str(ROOT / 'data_cache' / 'player_games_*.csv')), ALL_SEASONS):
        box |= {normalize_name(n) for n in pd.read_csv(path, usecols=['player_name'])['player_name']}
    lineups = _lineup_names()
    assert early and box and lineups
    assert {n: index[n] for n in box | lineups if index.get(n) in early} == {}
