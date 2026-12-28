import glob
import json
import os

import pandas as pd
import pytest

import origins
import player_games
from season_config import ALL_SEASONS, COMPLETED_SEASONS

CACHE = os.path.join(os.path.dirname(__file__), '..', 'data_cache')


@pytest.mark.parametrize('raw, code', [('UK ', 'GBR'), ('ENG', 'GBR'), ('SCO', 'GBR'), ('GBR', 'GBR'), ('IVO', 'CIV'),
                                       ('ZAI', 'COD'), ('LTU', 'LTU'), ('YUG', None), ('', None), ('   ', None),
                                       (None, None)])
def test_clean(raw, code):
    assert origins.clean(raw) == code


def test_load_cleans_both_countries(tmp_path):
    p = tmp_path / 'origins.json'
    p.write_text(json.dumps({'AAA': {'name': 'A', 'birth': 'UK ', 'nat': 'IVO'},
                             'BBB': {'name': 'B', 'birth': 'YUG', 'nat': ''}}), encoding='utf-8')
    assert origins.load(str(p)) == {'AAA': ('GBR', 'CIV'), 'BBB': (None, None)}


@pytest.mark.parametrize('content', [None, '{', '[]', '{"AAA": 1}', '{"AAA": {"birth": 5, "nat": ""}}'])
def test_load_of_a_file_it_cannot_use_is_a_value_error(tmp_path, content):
    p = tmp_path / 'origins.json'
    if content is not None:
        p.write_text(content, encoding='utf-8')
    with pytest.raises(ValueError, match='origins.json'):
        origins.load(str(p))


def test_births_wins_over_the_league_and_fills_a_blank(tmp_path, monkeypatch):
    monkeypatch.setattr(origins, 'BIRTHS', {'AAA': 'BIH', 'BBB': 'USA', 'ZZZ': 'GRE'})
    p = tmp_path / 'origins.json'
    p.write_text(json.dumps({'AAA': {'name': 'A', 'birth': 'CRO', 'nat': 'CRO'}, 'BBB': {'name': 'B', 'birth': '', 'nat': ''},
                             'CCC': {'name': 'C', 'birth': 'SRB', 'nat': 'IVO'}}), encoding='utf-8')
    # nationality is never touched; a code that is not in the file is ignored
    assert origins.load(str(p)) == {'AAA': ('BIH', 'CRO'), 'BBB': ('USA', None), 'CCC': ('SRB', 'CIV')}


def test_every_birth_correction_has_a_named_country():
    assert origins.BIRTHS and not set(origins.BIRTHS.values()) - set(origins.COUNTRIES)
    assert [origins.COUNTRIES[c] for c in ('HAI', 'UZB', 'KAZ', 'MDA', 'TPE', 'CAM')] == [
        'Haiti', 'Uzbekistan', 'Kazakhstan', 'Moldova', 'Taiwan', 'Cambodia']


def test_kosovo_counts_as_a_country():
    born = origins.load(os.path.join(CACHE, 'origins.json'))
    players = ('001839', '002628', '001471', 'LUR', 'LRU', '005275')     # the first one as the league lists him
    assert {born[c][0] for c in players} == {'KOS'}


def test_every_corrected_player_is_in_the_committed_list():
    """Two have box scores but are not in the league's people list, so `load` ignores their entries: Dijon Thompson and
    Jason Boone."""
    with open(os.path.join(CACHE, 'origins.json'), encoding='utf-8') as f:
        assert set(origins.BIRTHS) - set(json.load(f)) <= {'000134', '002987'}


def test_clubs():
    assert origins.CLUBS['MCO'] == {'MON', 'FRA'} and origins.CLUBS['DUB'] == {'UAE'} and origins.CLUBS['ZAL'] == {'LTU'}


# ── the committed data ──

def box_scores(season):
    return pd.read_csv(os.path.join(CACHE, f'player_games_{season}.csv'), usecols=['player_id', 'team', 'minutes'],
                       dtype=player_games.DTYPES)


@pytest.fixture(scope='module')
def people():
    return origins.load(os.path.join(CACHE, 'origins.json'))


def test_every_country_has_a_name(people):
    codes = {c for pair in people.values() for c in pair if c}
    assert not codes - set(origins.COUNTRIES)
    assert {origins.COUNTRIES[c] for c in ('USA', 'TUR', 'GBR', 'COD', 'MKD', 'CZE')} == {
        'USA', 'Türkiye', 'Great Britain', 'DR Congo', 'North Macedonia', 'Czechia'}


def test_every_club_of_every_season_has_a_country():
    files = player_games.of_seasons(glob.glob(os.path.join(CACHE, 'player_games_*.csv')), ALL_SEASONS)
    clubs = {t for f in files for t in pd.read_csv(f, usecols=['team'])['team']}
    assert clubs and not clubs - set(origins.CLUBS)


@pytest.mark.parametrize('season', COMPLETED_SEASONS)
def test_the_birth_country_is_known_for_almost_every_minute(people, season):
    pg = box_scores(season)
    known = pg['player_id'].map(lambda c: people.get(c, (None, None))[0]).notna()
    assert pg.loc[known, 'minutes'].sum() / pg['minutes'].sum() >= .985
