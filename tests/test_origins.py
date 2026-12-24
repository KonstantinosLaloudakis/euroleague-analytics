import glob
import json
import os

import pandas as pd
import pytest

import origins
import player_games
from season_config import COMPLETED_SEASONS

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
    files = glob.glob(os.path.join(CACHE, 'player_games_*.csv'))
    clubs = {t for f in files for t in pd.read_csv(f, usecols=['team'])['team']}
    assert clubs and not clubs - set(origins.CLUBS)


@pytest.mark.parametrize('season', COMPLETED_SEASONS)
def test_the_birth_country_is_known_for_almost_every_minute(people, season):
    pg = box_scores(season)
    known = pg['player_id'].map(lambda c: people.get(c, (None, None))[0]).notna()
    assert pg.loc[known, 'minutes'].sum() / pg['minutes'].sum() >= .985
