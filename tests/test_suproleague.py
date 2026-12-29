"""The SuproLeague of 2000-01: the committed files in data_cache/suproleague/ and the rules that read them."""
import glob
import json
import os
import re
import shutil
from pathlib import Path

import pandas as pd
import pytest

import player_games
import season_formats
import suproleague
from season_config import BOX_SEASONS

ROOT = Path(__file__).resolve().parent.parent
CACHE = str(ROOT / 'data_cache')
SEASON = season_formats.SPLIT_EUROPE

# our code -> games that FIBA has him born on another day
OTHER_BIRTH_DATE = {'AXU', 'APD', 'KNI', 'AWK', 'BEZ', 'AQM', 'AWO', 'AEV', 'AYW', 'AXT'}
# Haris Brkic left Buducnost for Partizan in the season
IN_BOTH_COMPETITIONS = {'AEV'}
OVERTIME = {3217, 3219, 3319, 3233, 3320, 3329, 3243, 3364, 3298, 3299}      # FIBA's game ids
BROKEN_MINUTES = {3243, 3252, 3392}

GROUPS = {
    'A': [('PAN', 13), ('CSK', 12), ('SPL', 12), ('UKS', 11), ('BER', 9), ('ASV', 9), ('LIE', 7), ('WRO', 7),
          ('SIE', 6), ('RAA', 4)],
    'B': [('TEL', 15), ('IST', 13), ('PAR', 11), ('IRA', 10), ('PES', 9), ('PAU', 9), ('OOS', 8), ('MES', 7),
          ('LEV', 6), ('LUL', 2)],
}


@pytest.fixture(scope='module')
def rows():
    return suproleague.load(CACHE)


@pytest.fixture(scope='module')
def games():
    return suproleague.games(CACHE)


@pytest.fixture(scope='module')
def people():
    return suproleague.people(CACHE)


@pytest.fixture(scope='module')
def league():
    paths = player_games.of_seasons(sorted(glob.glob(os.path.join(CACHE, 'player_games_*.csv'))), BOX_SEASONS)
    return pd.concat([pd.read_csv(p, dtype=player_games.DTYPES, usecols=['season', 'player_id']) for p in paths])


def _by_fiba(games):
    return {g['fiba']: g for g in games}


def test_points_equal_the_score_except_in_the_listed_games(rows):
    teams = rows.groupby(['gamecode', 'team'])[['pts', 'team_pts']].agg({'pts': 'sum', 'team_pts': 'first'})
    assert len(teams) == 426
    missed = teams[teams['pts'] != teams['team_pts']]
    assert set(missed.index.get_level_values('gamecode')) == set(suproleague.INCOMPLETE)
    assert set(missed.index.get_level_values('team')) == {'SIE'}
    assert len(missed) == 13 == len(suproleague.INCOMPLETE)


def test_groups_are_complete(games):
    table = suproleague.tables(CACHE)['RS']
    assert {g: [(r['code'], r['w']) for r in table if r['group'] == g] for g in 'AB'} == GROUPS
    assert [r['pos'] for r in table] == list(range(1, 11)) * 2
    for g in 'AB':
        group = [r for r in table if r['group'] == g]
        assert {r['w'] + r['l'] for r in group} == {18}
        assert sum(r['w'] for r in group) == sum(r['l'] for r in group)


def test_every_club_has_a_name_and_a_colour(games):
    js = (ROOT / 'docs' / 'constants.js').read_text(encoding='utf-8')
    for block in ('TEAM_NAMES', 'TEAM_COLORS'):
        codes = set(re.findall(r"\b([A-Z]{3}):'", js.split(f'const {block}', 1)[1].split('};', 1)[0]))
        assert {g['home'] for g in games} <= codes, block


def test_tied_clubs_are_ordered_by_the_games_among_them():
    def game(home, away, hs, as_):
        return {'home': home, 'away': away, 'score': [hs, as_], 'phase': 'RS', 'group': 'A'}
    # AAA and BBB have 2 wins each; BBB won their game, AAA has by far the better difference
    made = [game('BBB', 'AAA', 71, 70), game('AAA', 'CCC', 100, 50), game('AAA', 'DDD', 100, 50),
            game('BBB', 'CCC', 70, 69), game('DDD', 'BBB', 90, 60), game('CCC', 'DDD', 80, 70)]
    assert [r['code'] for r in suproleague.standings(made)['RS']][:2] == ['BBB', 'AAA']


def test_format(games):
    assert [g['gamecode'] for g in games] == list(range(1001, 1214))
    assert [g['date'] for g in games] == sorted(g['date'] for g in games)
    assert sum(g['phase'] == 'RS' for g in games) == 180
    assert {g['round'] for g in games if g['phase'] == 'RS'} == set(range(1, 19))
    series = {}
    for g in games:
        if g['phase'] == 'PO':
            key = (g['round'] > 21, frozenset((g['home'], g['away'])))
            series.setdefault(key, []).append((g['round'], g['home'] if g['score'][0] > g['score'][1] else g['away']))
    assert [sum(last == quarter for quarter, _ in series) for last in (False, True)] == [8, 4]
    for (quarter, _), played in series.items():
        first = 22 if quarter else 19
        assert [r for r, _ in played] == list(range(first, first + len(played)))
        winners = [w for _, w in played]
        assert max(winners.count(w) for w in winners) == 2 and len(played) <= 3
    finals = [g for g in games if g['phase'] == 'FF']
    assert len(finals) == 4 and {g['round'] for g in finals} == {25}
    assert all(g['group'] in ('A', 'B') if g['phase'] == 'RS' else g['group'] is None for g in games)


def test_the_final(rows, games, people):
    final = games[-1]
    assert (final['date'], final['home'], final['away'], final['score']) == ('2001-05-13', 'TEL', 'PAN', [81, 67])
    code, = [c for c, p in people.items() if p['name'] == 'BODIROGA, DEJAN']
    assert people[code]['known']
    line = rows[(rows['gamecode'] == final['gamecode']) & (rows['player_id'] == code)].iloc[0]
    assert (line['team'], line['pts'], line['reb']) == ('PAN', 27, 8)


def test_overtime_games(rows, games):
    assert {g['fiba'] for g in games if g['ot']} == OVERTIME
    by_code = {g['gamecode']: g['ot'] for g in games}
    assert (rows['ot'] == rows['gamecode'].map(by_code)).all()


def test_people(rows, people, league):
    assert len(people) == 261      # Rowan is left out until his games turn up
    assert set(people) == set(rows['player_id'])
    assert len({p['fiba'] for p in people.values()}) == 261
    known = {c for c, p in people.items() if p['known']}
    assert len(known) == 151
    codes = set(league['player_id'])
    assert known <= codes
    for code in set(people) - known:
        assert code == f"F{people[code]['fiba']}" and code not in codes
    names = rows.drop_duplicates(['player_id', 'player_name'])
    assert dict(zip(names['player_id'], names['player_name'])) == {c: p['name'] for c, p in people.items()}


def test_nobody_else_played_in_both_competitions(people, league):
    in_season = set(league[league['season'] == SEASON]['player_id'])
    assert set(people) & in_season == IN_BOTH_COMPETITIONS


def test_known_players_agree_on_the_birth_date(people):
    with open(os.path.join(CACHE, 'birth_dates.json'), encoding='utf-8') as f:
        ours = json.load(f)
    for code, p in people.items():
        if p['known']:
            assert p['born'] == ours[code]['birthDate'][:10], code
    other = {c for c, p in people.items() if p.get('why', '').startswith('FIBA has him born ')}
    assert other == OTHER_BIRTH_DATE
    for code in other:
        assert people[code]['why'].split()[-1] != people[code]['born'], code


def test_missing_is_empty(rows, games):
    for column in ('pir', 'plus_minus', 'fd', 'blk_against', 'starter'):
        assert rows[column].isna().all(), column
    fouls = rows.groupby(['gamecode', 'team'])['pf'].agg(['count', 'sum', 'size'])
    assert not ((fouls['count'] > 0) & (fouls['sum'] == 0)).any()
    assert (fouls['count'] == 0).sum() == 16
    by_fiba = _by_fiba(games)
    broken = {by_fiba[i]['gamecode'] for i in BROKEN_MINUTES}
    assert rows[rows['gamecode'].isin(broken)]['minutes'].isna().all()
    others = rows[~rows['gamecode'].isin(broken)]
    assert others['minutes'].isna().sum() == 4       # their rows stay: each has a figure
    assert (others['minutes'].dropna() > 0).all()


def test_shooting_adds_up(rows):
    assert (rows['pts'] == 2 * rows['fg2m'] + 3 * rows['fg3m'] + rows['ftm']).all()
    assert (rows['reb'] == rows['oreb'] + rows['dreb']).all()


def test_columns_and_types(rows):
    assert list(rows.columns) == player_games.COLUMNS + ['ot']
    for column in ('season', 'gamecode', 'round', 'pts', 'pir', 'plus_minus', 'ot'):
        assert str(rows[column].dtype) == 'Int64', column
    assert str(rows['starter'].dtype) == 'boolean'
    assert set(rows['season']) == {SEASON}
    some = suproleague.load(CACHE, usecols=['pts', 'gamecode', 'ot'])
    assert list(some.columns) == ['gamecode', 'pts', 'ot']


def test_load_without_the_folder_is_none(tmp_path):
    assert suproleague.load(str(tmp_path)) is None
    assert suproleague.games(str(tmp_path)) == []
    assert suproleague.people(str(tmp_path)) == {}
    assert suproleague.tables(str(tmp_path)) == {}


def _copy(tmp_path):
    shutil.copytree(os.path.join(CACHE, 'suproleague'), tmp_path / 'suproleague')
    return tmp_path / 'suproleague'


@pytest.mark.parametrize('name', ['games.json', 'player_games.csv', 'people.json'])
def test_load_with_one_file_missing_names_it(tmp_path, name):
    folder = _copy(tmp_path)
    (folder / name).unlink()
    for read in (suproleague.load, suproleague.games, suproleague.people, suproleague.tables):
        with pytest.raises(ValueError, match=name):
            read(str(tmp_path))


@pytest.mark.parametrize('name, text', [('games.json', b'[{'), ('people.json', b'\xff\xfe'),
                                        ('player_games.csv', b''), ('player_games.csv', b'a,b\n1,2\n')])
def test_load_with_an_unreadable_file_names_it(tmp_path, name, text):
    (_copy(tmp_path) / name).write_bytes(text)
    with pytest.raises(ValueError, match=name):
        suproleague.load(str(tmp_path))


def test_is_supro():
    assert suproleague.is_supro(SEASON, 1001)
    assert not suproleague.is_supro(SEASON, 169)
    assert not suproleague.is_supro(SEASON + 1, 1001)
