"""The seasons 1991-92 to 1999-2000: the committed files in data_cache/fiba/ and the rules that read them."""
import glob
import json
import os
import re
import shutil
from pathlib import Path

import pandas as pd
import pytest

import fetch_fiba_seasons
import fetch_suproleague
import fiba_seasons
import player_games
import suproleague
from season_config import BOX_SEASONS, FIBA_SEASONS

ROOT = Path(__file__).resolve().parent.parent
CACHE = str(ROOT / 'data_cache')

GAMES = {1991: 126, 1992: 112, 1993: 127, 1994: 127, 1995: 127, 1996: 228, 1997: 225, 1998: 223, 1999: 228}
# (season, club) -> its team-games whose players' points miss the score
SHORT = {(1991, 'ARI'): 12, (1991, 'DHE'): 11, (1993, 'PAN'): 10, (1994, 'OLY'): 1, (1996, 'BAR'): 22,
         (1997, 'PAO'): 19, (1997, 'AEK'): 5, (1997, 'VIR'): 1}
CHAMPIONS = {
    1991: ('PAR', 71, 70, 'JOV'), 1992: ('LMG', 59, 55, 'TRE'), 1993: ('JOV', 59, 57, 'OLY'),
    1994: ('MAD', 73, 61, 'OLY'), 1995: ('PAN', 67, 66, 'BAR'), 1996: ('OLY', 73, 58, 'BAR'),
    1997: ('VIR', 58, 44, 'AEK'), 1998: ('ZAL', 82, 74, 'VIR'), 1999: ('PAN', 73, 67, 'TEL'),
}
NEW_CLUBS = {'ANT', 'BEN', 'CAS', 'KAL', 'LAS', 'MAN', 'SAR', 'SEV', 'TTK', 'VAR', 'BUR',
             'ANB', 'DHE', 'GKI', 'PBR', 'FCP', 'SMR'}
NO_LOGO_CLUBS = {'ANB', 'DHE', 'GKI', 'PBR', 'FCP', 'SMR'}
REBOUND_GAMES = {15670, 15717, 16747, 21365}        # FIBA's ids
SHORT_NAMES = {'D.'}        # FIBA has no more than the initial
# our code -> FIBA has them born on another day (our date stays)
OTHER_BIRTH_DATE = {
    'ABC', 'ABE', 'ABZ', 'ACC', 'ADH', 'AEV', 'AEW', 'AGJ', 'AJA', 'AJB', 'AJT', 'APD', 'AQL', 'AWK', 'AXE', 'AXU',
    'BEZ', 'BFP', 'BSE', 'KNI'}


@pytest.fixture(scope='module')
def rows():
    return fiba_seasons.load(CACHE)


@pytest.fixture(scope='module')
def games():
    return fiba_seasons.games(CACHE)


@pytest.fixture(scope='module')
def people():
    return fiba_seasons.people(CACHE)


@pytest.fixture(scope='module')
def league():
    paths = player_games.of_seasons(sorted(glob.glob(os.path.join(CACHE, 'player_games_*.csv'))), BOX_SEASONS)
    return pd.concat([pd.read_csv(p, dtype=player_games.DTYPES, usecols=['season', 'team', 'player_id'])
                      for p in paths])


def _teams(rows, columns):
    """Sums by team-game; a column in which no row has a figure is NA."""
    return rows.groupby(['season', 'gamecode', 'team'])[columns].sum(min_count=1)


def _constants_block(name):
    js = (ROOT / 'docs' / 'constants.js').read_text(encoding='utf-8')
    return dict(re.findall(r"\b([A-Z]{3}):'([^']*)'", js.split(f'const {name}', 1)[1].split('};', 1)[0]))


def test_games_by_season(games):
    assert FIBA_SEASONS == list(GAMES)
    assert {s: sum(g['season'] == s for g in games) for s in FIBA_SEASONS} == GAMES
    for season, n in GAMES.items():
        played = [g for g in games if g['season'] == season]
        assert [g['gamecode'] for g in played] == list(range(1, n + 1))
        assert [g['date'] for g in played] == sorted(g['date'] for g in played)
    assert all(g['score'][0] != g['score'][1] for g in games)
    assert all((g['group'] is None) == (g['phase'] != 'RS') for g in games)


def test_rounds(games):
    early, late = [g for g in games if g['season'] <= 1995], [g for g in games if g['season'] >= 1996]
    assert {(g['phase'], g['round']) for g in early} == (
        {('RS', r) for r in range(1, 15)} | {('PO', r) for r in (15, 16, 17)} | {('FF', 18)})
    assert {(g['phase'], g['round']) for g in late} == (
        {('RS', r) for r in range(1, 17)} | {('PO', r) for r in range(17, 23)} | {('FF', 23)})


def test_points_equal_the_score_except_on_the_list(rows, games):
    teams = _teams(rows, ['pts'])
    teams['score'] = rows.groupby(['season', 'gamecode', 'team'])['team_pts'].first()
    assert sum(2 for _ in games) == 3046
    missed = teams[teams['pts'] != teams['score']]
    assert (missed['pts'] < missed['score']).all()
    assert len(missed) == 81 == sum(SHORT.values())
    assert missed.groupby(level=['season', 'team']).size().to_dict() == SHORT
    assert set(SHORT) == set(fiba_seasons.INCOMPLETE)
    assert len(teams) == 3046 - 4       # the two games without any player


def test_the_clubs_that_went_on_are_the_top_four(games):
    tables = fiba_seasons.tables(CACHE)
    assert list(tables) == FIBA_SEASONS
    groups = 0
    for season, table in tables.items():
        first = 15 if season <= 1995 else 17
        went_on = {c for g in games if g['season'] == season and g['round'] == first for c in (g['home'], g['away'])}
        top = set()
        for group in sorted({r['group'] for r in table['RS']}):
            ranked = [r for r in table['RS'] if r['group'] == group]
            assert [r['pos'] for r in ranked] == list(range(1, len(ranked) + 1))
            assert {r['w'] + r['l'] for r in ranked} <= ({14, 12} if season <= 1995 else {16}), (season, group)
            top |= {r['code'] for r in ranked[:4]}
            groups += 1
        assert top == went_on, season
    assert groups == 26


def test_champions(games):
    for season, (winner, score, lost, loser) in CHAMPIONS.items():
        g = [g for g in games if g['season'] == season][-1]
        assert g['phase'] == 'FF'
        assert {g['home']: g['score'][0], g['away']: g['score'][1]} == {winner: score, loser: lost}, season


def test_every_club_has_a_name_a_colour_and_one_fiba_number(games, league):
    clubs = {c for g in games for c in (g['home'], g['away'])}
    assert len(clubs) == 58
    numbers = fetch_fiba_seasons.CLUBS
    assert len(numbers) == 58 and set(numbers.values()) == clubs
    known = set(league['team']) | {g['home'] for g in suproleague.games(CACHE)}
    assert clubs - known == NEW_CLUBS
    for block in ('TEAM_NAMES', 'TEAM_COLORS'):
        assert clubs - set(_constants_block(block)) == set(), block
    names = _constants_block('TEAM_NAMES')
    assert {c: player_games.CLUB_NAMES.get(c) for c in NEW_CLUBS} == {c: names[c] for c in NEW_CLUBS}
    no_logo = re.search(r'const NO_LOGO = \[([^\]]*)\]', (ROOT / 'docs' / 'team-logos.js').read_text(encoding='utf-8'))
    no_logo = set(re.findall(r'[A-Z]{3}', no_logo[1]))
    assert NO_LOGO_CLUBS <= no_logo and not (NEW_CLUBS - NO_LOGO_CLUBS) & no_logo
    for code in NEW_CLUBS - NO_LOGO_CLUBS:
        assert (ROOT / 'docs' / 'logos' / '64' / f'{code}.png').exists(), code
    assert {'ULK', 'UKS'} <= {g['home'] for g in games if g['season'] == 1998}


@pytest.fixture(scope='module')
def register():
    """code -> (name, birth date) of the league's register of birth dates, also of codes without a box score."""
    with open(os.path.join(CACHE, 'birth_dates.json'), encoding='utf-8') as f:
        return {c: (p['name'], (p.get('birthDate') or '')[:10]) for c, p in json.load(f).items() if p}


def test_people(rows, people, league, register):
    assert len(people) == 1086
    assert set(people) == set(rows['player_id'])
    assert len({p['fiba'] for p in people.values()}) == 1086
    supro = suproleague.people(CACHE)
    by_fiba = {p['fiba']: code for code, p in people.items()}
    both = {code: p for code, p in supro.items() if p['fiba'] in by_fiba}
    assert len(both) == 109
    for code, p in both.items():
        assert by_fiba[p['fiba']] == code
        assert (people[code]['name'], people[code]['born'], people[code]['known']) == (p['name'], p['born'], True)
    codes = set(league['player_id']) | set(register)      # the league's codes: of a box score or of the register
    for code, p in people.items():
        if not p['known']:
            assert code == f"F{p['fiba']}" and code not in codes and code not in supro, code
        elif code not in supro:
            assert code in codes, code
    names = rows.drop_duplicates(['player_id', 'player_name'])
    assert dict(zip(names['player_id'], names['player_name'])) == {c: p['name'] for c, p in people.items()}
    assert all(re.fullmatch(r"[A-Z][A-Z '.\-]*, [A-Z][A-Z '.\-]*", p['name']) for p in people.values()
               if not p['known'])


def test_nobody_new_has_a_code_of_the_league(people, register):
    on_record = {}
    for name, born in register.values():
        on_record.setdefault(born, []).append(fetch_suproleague.words(name))
    for code, p in people.items():
        if not p['known']:
            words = fetch_suproleague.words(p['name'])
            assert not any(words & other for other in on_record.get(p['born'], [])), code


@pytest.mark.parametrize('number, code', [
    (102234, 'AYF'), (110119, 'BZY'), (115727, 'BZK'), (125395, 'ANV'), (125396, 'AOR'), (127177, 'BPA'),
    (133623, 'AGN')])
def test_a_code_of_the_register_alone_is_taken(people, league, register, number, code):
    assert code not in set(league['player_id'])
    p = people[code]
    assert (p['fiba'], p['known'], p['name'], p['born']) == (number, True, *register[code])
    assert f'F{number}' not in people


def test_a_split_that_cannot_be_is_empty(rows, people):
    code, = [c for c, p in people.items() if p['fiba'] == 103906]       # Orlando Phillips
    line = rows[(rows['player_id'] == code) & (rows['season'] == 1992) & (rows['gamecode'] == 71)].iloc[0]
    assert line['reb'] == 22 and pd.isna(line['oreb']) and pd.isna(line['dreb'])
    # why: with the emptied 21 offensive (and 1 defensive) put back, more rebounds at Pau's basket than shots missed
    game = rows[(rows['season'] == 1992) & (rows['gamecode'] == 71)]
    pau, oly = game[game['team'] == 'PAU'], game[game['team'] == 'OLY']

    def missed(team):
        return sum(team[a].sum() - team[m].sum() for a, m in (('fg2a', 'fg2m'), ('fg3a', 'fg3m'), ('fta', 'ftm')))

    assert (pau['oreb'].sum() + 21, oly['dreb'].sum(), missed(pau)) == (27, 24, 36)
    # the total of the game is within the limit of 5
    assert game['reb'].sum() - missed(pau) - missed(oly) <= 5


def test_a_first_name_in_two_words_is_not_cut_off(people):
    assert people['F126206']['name'] == 'BAKER, LAMARK'
    for code, p in people.items():
        if not p['known']:
            assert len(p['name'].split(', ')[1]) > 2 or p['name'].split(', ')[1] in SHORT_NAMES, p['name']


def test_a_new_name_that_somebody_on_the_site_has_is_reviewed():
    player = {'firstName': 'Joseph Edward', 'lastName': 'Doe', 'dateOfBirth': '1960-01-01'}
    ours = {'AAA': ('DOE, JOSEPH', '1980-01-01')}
    with pytest.raises(ValueError, match='AAA'):
        fetch_fiba_seasons.build_people({1: player}, {1: [{}]}, ours, {})


def test_a_birth_date_that_differs_has_a_reason(people):
    with open(os.path.join(CACHE, 'birth_dates.json'), encoding='utf-8') as f:
        ours = json.load(f)
    supro = suproleague.people(CACHE)
    for code, p in people.items():
        if p['known'] and code in ours:
            assert p['born'] == ours[code]['birthDate'][:10], code
        elif p['known'] and code not in supro:
            assert p.get('why'), code       # we have no date: FIBA's, said so
    other = {c: p for c, p in people.items() if p.get('why', '').startswith('FIBA has him born ')}
    assert set(other) == OTHER_BIRTH_DATE
    for code, p in other.items():
        assert re.match(r'FIBA has him born (\d{4}-\d\d-\d\d)', p['why'])[1] != p['born'], code


@pytest.mark.parametrize('code', sorted(c for c, _ in fetch_fiba_seasons.BY_HAND.values()))
def test_a_person_matched_by_hand_has_a_reason(people, code):
    assert people[code]['known'] and people[code]['why']


def test_the_people_kept_apart(people):
    for number in (109119, 112964, 23624):       # Popovic born 1959, Coco, Selores
        assert people[f'F{number}']['fiba'] == number
    assert not {'JMJ', '007398', 'LFY'} & set(people)     # the other Popovics and Delk
    assert people['ARJ']['fiba'] == 118664                  # Chikalkin himself, not Selores


@pytest.mark.parametrize('name, pts, gp', [
    ('ARLAUCKAS, JOE', 1293, 62), ('GALIS, NIKOS', 870, 31), ('DANILOVIC, PREDRAG', 1793, 94),
    ('WILKINS, DOMINIQUE', 676, 35)])
def test_known_careers(rows, people, name, pts, gp):
    code, = [c for c, p in people.items() if p['name'] == name]
    mine = rows[rows['player_id'] == code]
    assert (mine['pts'].sum(), len(mine)) == (pts, gp)


def test_jasikevicius_first_season(rows, people):
    code, = [c for c, p in people.items() if p['name'].startswith('JASIKEVICIUS, ')]
    mine = rows[(rows['player_id'] == code) & (rows['season'] == 1999)]
    assert (mine['pts'].sum(), len(mine)) == (300, 22)


def test_missing_is_empty(rows):
    for column in ('pir', 'plus_minus', 'starter', 'fd', 'blk_against', 'blk'):
        assert rows[column].isna().all(), column
    for column in ('ast', 'stl', 'tov', 'pf', 'reb'):
        assert not (_teams(rows, [column])[column] == 0).any(), column
    assert (rows['minutes'].dropna() > 0).all()
    split = _teams(rows, ['oreb', 'dreb', 'reb'])
    assert (split['oreb'].isna() & split['reb'].notna()).sum() == 4


def test_no_impossible_figure_is_left(rows, games):
    columns = ['fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta', 'reb', 'ast', 'stl', 'tov']
    teams = _teams(rows, columns)
    # a team-game with a row without shots cannot be held against a limit that counts them
    whole = rows.groupby(['season', 'gamecode', 'team'])['fg2a'].count() == rows.groupby(
        ['season', 'gamecode', 'team']).size()
    other = teams.reset_index().merge(teams.reset_index(), on=['season', 'gamecode'], suffixes=('', '_opp'))
    other = other[other['team'] != other['team_opp']].set_index(['season', 'gamecode', 'team'])
    other = other.loc[teams.index]
    both = whole & whole.groupby(level=['season', 'gamecode']).transform('all')
    missed = sum(other[f'fg{n}a{s}'] - other[f'fg{n}m{s}'] for n in (2, 3) for s in ('', '_opp'))
    missed += sum(other[f'fta{s}'] - other[f'ftm{s}'] for s in ('', '_opp'))
    reb_over = (other['reb'] + other['reb_opp'] - missed)[both]
    assert not (reb_over > 5).any()
    assert not ((teams['ast'] - teams['fg2m'] - teams['fg3m'])[whole] > 3).any()
    assert not (other['stl'] - other['tov_opp'] > 5).any()
    fiba = {(g['season'], g['gamecode']): g['fiba'] for g in games}
    blank = teams[teams['reb'].isna()].index
    assert {fiba[s, g] for s, g, _ in blank} == REBOUND_GAMES and len(blank) == 8
    assert teams['ast'].isna().sum() == 8 + 17      # too many, and a whole team's zero
    assert teams['stl'].isna().sum() == 30 + 10


def test_shooting_adds_up(rows):
    shots = ['fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta']
    without = rows[shots].isna().any(axis=1)
    assert without.sum() == 8 and rows[without][shots].isna().all().all()
    have = rows[~without]
    assert (have['pts'] == 2 * have['fg2m'] + 3 * have['fg3m'] + have['ftm']).all()
    assert rows['pts'].notna().all()
    split = rows.dropna(subset=['oreb', 'dreb'])
    assert (split['reb'] == split['oreb'] + split['dreb']).all()


def test_overtimes(rows, games):
    assert sum(g['season'] == 1998 and g['ot'] == 2 for g in games) == 5
    assert sum(g['season'] == 1997 and g['ot'] == 3 for g in games) == 1
    by_code = {(g['season'], g['gamecode']): g['ot'] for g in games}
    assert all(by_code[s, g] == ot for s, g, ot in zip(rows['season'], rows['gamecode'], rows['ot']))
    teams = _teams(rows, ['minutes', 'ot'])
    length = 200 + 25 * teams['ot'] / rows.groupby(['season', 'gamecode', 'team']).size()
    assert ((teams['minutes'] - length).abs().dropna() <= 10).all()


def test_columns_and_types(rows):
    assert list(rows.columns) == player_games.COLUMNS + ['ot']
    for column in ('season', 'gamecode', 'round', 'pts', 'pir', 'plus_minus', 'ot'):
        assert str(rows[column].dtype) == 'Int64', column
    assert str(rows['starter'].dtype) == 'boolean'
    assert set(rows['season']) == set(FIBA_SEASONS)
    some = fiba_seasons.load(CACHE, usecols=['pts', 'gamecode', 'ot'])
    assert list(some.columns) == ['gamecode', 'pts', 'ot']
    assert len(some) == len(rows)


def test_placeholders(rows):
    everything = fiba_seasons.load(CACHE, placeholders=True)
    assert rows['player_id'].notna().all()
    extra = everything[everything['player_id'].isna()]
    assert len(everything) == len(rows) + 4 and len(extra) == 4
    assert sorted(zip(extra['team'], extra['opp'], extra['team_pts'], extra['opp_pts'])) == [
        ('ANT', 'PAR', 67, 87), ('PAR', 'ANT', 87, 67), ('PAR', 'VIR', 78, 65), ('VIR', 'PAR', 65, 78)]
    assert extra[['player_name', 'minutes', 'pts', 'reb']].isna().all().all()


def test_load_without_the_folder_is_none(tmp_path):
    assert fiba_seasons.load(str(tmp_path)) is None
    assert fiba_seasons.games(str(tmp_path)) == []
    assert fiba_seasons.people(str(tmp_path)) == {}
    assert fiba_seasons.tables(str(tmp_path)) == {}


def _copy(tmp_path):
    shutil.copytree(os.path.join(CACHE, 'fiba'), tmp_path / 'fiba')
    return tmp_path / 'fiba'


@pytest.mark.parametrize('name, content', [
    ('games.json', None), ('player_games.csv', None), ('people.json', None), ('games.json', b'[{'),
    ('games.json', b'[{"gamecode": 1}]'), ('people.json', b'\xff\xfe'), ('people.json', b'{"AAA": {"name": "X"}}'),
    ('player_games.csv', b''), ('player_games.csv', b'a,b\n1,2\n')])
def test_load_with_one_file_missing_or_of_the_wrong_shape_names_it(tmp_path, name, content):
    path = _copy(tmp_path) / name
    path.unlink() if content is None else path.write_bytes(content)
    for read in (fiba_seasons.load, fiba_seasons.games, fiba_seasons.people, fiba_seasons.tables):
        with pytest.raises(ValueError, match=name):
            read(str(tmp_path))


def test_a_row_of_a_game_that_is_not_in_the_list_names_the_file(tmp_path):
    path = _copy(tmp_path) / 'games.json'
    path.write_text(json.dumps(json.loads(path.read_text(encoding='utf-8'))[:-1]), encoding='utf-8')
    with pytest.raises(ValueError, match=r'player_games\.csv.*228'):
        fiba_seasons.load(str(tmp_path))
