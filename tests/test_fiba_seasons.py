"""The seasons 1991-92 to 1999-2000: the committed files in data_cache/fiba/ and the rules that read them."""
import glob
import json
import os
import re
import shutil
import warnings
from pathlib import Path

import pandas as pd
import pytest

import club_story
import clubs
import coach_pages
import fetch_birth_dates
import fetch_fiba_seasons
import fetch_suproleague
import fiba_files
import fiba_seasons
import page_data
import player_games
import season_story
import seasons
import series_history
import story_text
import suproleague
import team_totals
from projections import whole_age
from season_config import BOX_SEASONS, CURRENT_SEASON, FIBA_SEASONS, FIRST_SEASON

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
# our code -> the league has them born on another day than FIBA; FIBA's day stands (fetch_birth_dates.FIXED)
OTHER_BIRTH_DATE = {
    'ABC', 'ABE', 'ABZ', 'ACC', 'ADH', 'ADN', 'AEV', 'AEW', 'AGJ', 'AJA', 'AJB', 'AJT', 'APD', 'AQL', 'AWK', 'AXE',
    'AXU', 'BEZ', 'BFP', 'BSE', 'KNI', 'TFW'}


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


def _surname(name):
    return re.sub('[^A-Z]', '', name.split(',')[0].upper())


def _one_letter_apart(a, b):
    """The same, or one letter changed, added or left out."""
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) <= 1
    short, long = sorted((a, b), key=len)
    return any(long[:i] + long[i + 1:] == short for i in range(len(long)))


# Reviewed: (FIBA-only code, the league's code) that look like one person and are two -> why
LOOK_ALIKES = {}


def test_nobody_new_looks_like_somebody_of_the_league(people, register):
    """One surname (give or take a letter) and two of the three parts of the birth date. Only against players who were
    there by the first season of play-by-play, so that no new player of a later season can trip it."""
    paths = player_games.of_seasons(sorted(glob.glob(os.path.join(CACHE, 'player_games_*.csv'))), BOX_SEASONS)
    first = pd.concat([pd.read_csv(p, usecols=['season', 'player_id']) for p in paths]
                      ).groupby('player_id')['season'].min()
    old = set(first[first <= FIRST_SEASON].index) | set(suproleague.people(CACHE))
    known = fetch_fiba_seasons.league_people(CACHE)
    pairs = set()
    for code, p in people.items():
        if p['known'] or not p['born']:
            continue
        for other in old & set(known):
            name, born = known[other]
            if (born and sum(a == b for a, b in zip(p['born'].split('-'), born.split('-'))) >= 2
                    and _one_letter_apart(_surname(p['name']), _surname(name))):
                pairs.add((code, other))
    assert pairs == set(LOOK_ALIKES)


@pytest.mark.parametrize('born, seasons, kept', [
    ('1980-05-05', [1996, 1999], True), ('2001-12-17', [1996], False), ('1982-10-01', [1996], True),
    ('1982-10-02', [1996], False), ('1945-10-02', [1996, 1997], False), (None, [1996], False)])
def test_a_birth_date_that_cannot_be(born, seasons, kept):
    assert fetch_fiba_seasons.possible_birth_date(born, seasons) == (born if kept else None)


def test_no_birth_date_gives_an_impossible_age(rows, people):
    for code, season in rows[['player_id', 'season']].drop_duplicates().itertuples(index=False):
        born = people[code]['born']
        assert not born or whole_age(born, int(season)) in fetch_birth_dates.AGES, (code, born, season)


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
    other = {c: p for c, p in people.items() if p.get('why', '').startswith('The league has him born ')}
    assert not [c for c, p in people.items() if p.get('why', '').startswith('FIBA has him born ')]   # not reviewed
    assert set(other) == OTHER_BIRTH_DATE
    for code, p in other.items():
        day = re.match(r'The league has him born (\d{4}-\d\d-\d\d)', p['why'])[1]
        assert day == fetch_birth_dates.FIXED[code][2] != p['born'] == fetch_birth_dates.FIXED[code][1], code


@pytest.mark.parametrize('number, reason', [(1, ''), (111816, ': ' + fetch_fiba_seasons.BY_HAND[111816][1])])
def test_the_reason_of_a_corrected_date(number, reason):
    player = {'firstName': 'Tim', 'lastName': 'Nees', 'dateOfBirth': '1971-10-30'}
    ours = {'AQL': ('NEES, TIM', '1971-10-30')}
    people, _ = fetch_fiba_seasons.build_people({number: player}, {number: [{}]}, ours, {})
    assert people['AQL']['why'] == 'The league has him born 1971-04-30' + reason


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


# ── Stages, series and tables of the nine seasons ────────────────────────────

STATS_COLUMNS = clubs.USECOLS + ['stl', 'blk']
TEAM_METRICS = ('pace', 'ortg', 'drtg', 'efg', 'fg3_rate', 'ast_rate', 'tov_rate', 'oreb_rate', 'fta_rate', 'pf_rate',
                'rotation')


@pytest.fixture(scope='module')
def loaded():
    """(player rows, team-games, tables) as page_data.load_fiba gives them."""
    return page_data.load_fiba(CACHE, STATS_COLUMNS)


@pytest.fixture(scope='module')
def everyone():
    """The player rows with one row for each team of the games without any player."""
    return fiba_seasons.load(CACHE, usecols=STATS_COLUMNS + ['ot'], placeholders=True)


@pytest.fixture(scope='module')
def club_rows(loaded):
    """{team: season rows}, as clubs.season_rows gives them."""
    _, tg, tables = loaded
    return clubs.season_rows(tg, tables, CURRENT_SEASON, [])


@pytest.fixture(scope='module')
def series(everyone):
    return {s: series_history.season_series(g, True) for s, g in everyone.groupby('season')}


def _reached(tg, season):
    found = {}
    for team, stage in tg[tg['season'] == season].groupby('team')['stage'].max().items():
        found.setdefault(coach_pages.STAGES[stage], set()).add(team)
    return found


def test_load_fiba(loaded, rows, tmp_path):
    pg, tg, tables = loaded
    assert list(pg.columns) == [c for c in player_games.COLUMNS if c in STATS_COLUMNS] + ['ot']
    assert len(pg) == len(rows) and pg['player_id'].notna().all()
    assert len(tg) == 3046 and tg['coach'].isna().all()
    # the keys of final_standings.json
    assert tables == {str(s): t for s, t in fiba_seasons.tables(CACHE).items()}
    assert 'player_id' not in page_data.load_fiba(CACHE, ['season', 'gamecode', 'date', 'phase', 'round', 'team', 'opp',
                                                           'home', 'won', 'team_pts', 'opp_pts', 'starter',
                                                           'minutes'] + coach_pages.BOX)[0]
    assert page_data.load_fiba(str(tmp_path), STATS_COLUMNS) is None


def test_stages_of_1991_and_1999(loaded):
    tg = loaded[1]
    first, last = _reached(tg, 1991), _reached(tg, 1999)
    assert (first['title'], first['final'], first['ff']) == ({'PAR'}, {'JOV'}, {'MIL', 'EST'})
    assert {k: len(v) for k, v in first.items()} == {'title': 1, 'final': 1, 'ff': 2, 'po': 4, 'rs': 8}
    assert (last['title'], last['final'], last['ff']) == ({'PAN'}, {'TEL'}, {'IST', 'BAR'})
    assert {k: len(v) for k, v in last.items()} == {'title': 1, 'final': 1, 'ff': 2, 'po': 4, 'ts': 8, 'rs': 8}


def test_nine_champions_from_the_stages(loaded, everyone):
    pg, tg, _ = loaded
    for season, (winner, score, lost, loser) in CHAMPIONS.items():
        final = seasons.final(season, pg, tg)
        assert (final['winner'], final['loser'], final['score']) == (winner, loser, [score, lost]), season
        assert _reached(tg, season)['title'] == {winner}
        assert 'best_of' not in final


def test_every_series_winner_is_in_the_next_round(series):
    for season, found in series.items():
        r16 = [f'r{i}' for i in range(1, 9)] if season >= 1996 else []
        qf = [f'qf{i}' for i in range(1, 5)]
        assert list(found) == r16 + qf + ['sf1', 'sf2', 'final', 'third'], season
        for slot in r16 + qf:
            e = found[slot]
            assert (e['format'], max(e['wins'].values()), e['status']) == ('best_of_3', 2, 'completed'), (season, slot)
        for slot in ('sf1', 'sf2', 'final', 'third'):
            assert found[slot]['format'] == 'single_game'
        teams = {slot: {e['high_seed']['team'], e['low_seed']['team']} for slot, e in found.items()}
        if r16:
            for i, slot in enumerate(qf):
                assert teams[slot] == {found[f'r{2 * i + 1}']['winner'], found[f'r{2 * i + 2}']['winner']}
        for slot, feeders in (('sf1', ('qf1', 'qf4')), ('sf2', ('qf2', 'qf3'))):
            assert teams[slot] == {found[q]['winner'] for q in feeders}
        assert teams['final'] == {found['sf1']['winner'], found['sf2']['winner']}
        assert series_history.index_row(season, found, False)['champion'] == CHAMPIONS[season][0]
        for e in found.values():
            for players in e['players'].values():
                assert players and all(p['pir'] is None for p in players)
                assert [p['pts'] for p in players] == sorted((p['pts'] for p in players), reverse=True)


def test_a_round_of_16_series_missing_is_an_error(everyone, series):
    pg = everyone[everyone['season'] == 1999]
    gone = [g['gamecode'] for g in series[1999]['r1']['games']]
    with pytest.raises(ValueError):
        series_history.season_series(pg[~pg['gamecode'].isin(gone)], True)


def test_a_round_outside_the_table_names_the_season(everyone):
    pg = everyone[everyone['season'] == 1992].copy()
    pg.loc[pg['phase'] == 'PO', 'round'] = 14
    for read in (coach_pages.team_games, lambda p: series_history.season_series(p, False)):
        with pytest.raises(ValueError, match='round.* in 1992') as e:
            read(pg)
        assert e.value.seasons == [1992]


def test_a_mixed_table_is_refused(everyone):
    nineties = everyone[everyone['season'] == 1999]
    league = pd.read_csv(os.path.join(CACHE, 'player_games_2000.csv'), dtype=player_games.DTYPES,
                         usecols=STATS_COLUMNS)
    one_empty = nineties.copy()
    one_empty.loc[one_empty.index[0], 'ot'] = pd.NA
    for table in (nineties.drop(columns='ot'), one_empty, pd.concat([nineties, league], ignore_index=True),
                  pd.concat([nineties, league.assign(ot=0)], ignore_index=True)):
        with pytest.raises(ValueError, match="FIBA's table on its own"):
            coach_pages.team_games(table)


def test_rotation_needs_the_minutes_of_every_player(loaded, rows):
    tg = loaded[1].set_index(['season', 'gamecode', 'team'])
    by = rows.groupby(['season', 'gamecode', 'team'])['minutes']
    partial = (by.count() > 0) & (by.count() < by.size())
    assert partial.sum() == 6 and partial[1995, 111, 'PAU']
    assert tg.loc[partial[partial].index, 'rotation'].isna().all()
    assert tg.loc[partial[~partial & (by.count() > 0)].index, 'rotation'].notna().any()


def test_overtime_comes_from_the_column(loaded, games):
    tg = loaded[1]
    ot = {(g['season'], g['gamecode']): g['ot'] for g in games}
    assert [ot[k] for k in zip(tg['season'], tg['gamecode'])] == list(tg['ot'])
    assert tg['ot'].max() == 3


def test_a_club_with_a_missing_log_has_results_but_no_team_figures(loaded, club_rows):
    tg = loaded[1]
    mine = tg[(tg['season'] == 1996) & (tg['team'] == 'BAR')]
    assert len(mine) == 23 and mine['margin'].notna().all()
    for stat in TEAM_METRICS:
        assert mine[stat].isna().all(), stat
    against = tg[(tg['season'] == 1996) & (tg['opp'] == 'BAR')]
    assert against['efg'].notna().any() and against['pace'].isna().all()
    stats = clubs.team_stats(tg)
    for season, club in fiba_seasons.INCOMPLETE:
        assert all(s == {'v': None, 'rank': None, 'teams': None} for s in stats[season, club].values()), (season, club)
    assert stats[1996, 'OLY']['ortg']['v'] is not None
    row, = [r for r in club_rows['BAR'] if r['season'] == 1996]
    assert row['gp'] == 23 and row['finish'] == 'final' and row['rating'] is not None


def test_a_row_without_shots_empties_the_shooting_of_the_game(loaded, rows):
    tg = loaded[1].set_index(['season', 'gamecode', 'team'])
    short = rows[rows['fg2a'].isna()].drop_duplicates(['season', 'gamecode', 'team'])
    assert len(short) == 8
    for key in zip(short['season'], short['gamecode'], short['team']):
        assert tg.loc[key][['efg', 'fg3_rate', 'fta_rate', 'pace']].isna().all(), key
    # the one line without the split of its rebounds: no offensive-rebound share for that team in that game
    line = rows[(rows['season'] == 1992) & (rows['gamecode'] == 71) & rows['reb'].notna() & rows['oreb'].isna()]
    assert len(line) == 1 and pd.isna(tg.loc[(1992, 71, line['team'].iloc[0])]['oreb_rate'])


def test_the_two_games_without_players_count_for_the_clubs(loaded, club_rows):
    pg, tg, tables = loaded
    assert len(tg[(tg['season'] == 1991) & (tg['team'] == 'PAR')]) == 19
    row, = [r for r in club_rows['PAR'] if r['season'] == 1991]
    assert (row['gp'], row['finish']) == (19, 'title')
    place, = [r for r in tables['1991']['RS'] if r['code'] == 'PAR']
    assert place['w'] + place['l'] == 14
    assert pg[(pg['season'] == 1991) & (pg['team'] == 'PAR')]['gamecode'].nunique() == 17


def test_the_series_tells_of_the_games_without_players(everyone, series):
    """Partizan's two games without players are in the groups, so they can be among a series' earlier meetings."""
    pg = everyone[everyone['season'] == 1991]
    assert len(series_history.game_rows(pg)) == GAMES[1991]
    assert all(p['code'] == p['code'] for e in series[1991].values() for ps in e['players'].values() for p in ps)


def test_the_club_parts_take_the_rows_without_players(everyone, loaded):
    """With placeholders=True the player lists are the same and the game lists have the scores."""
    pg, tg, _ = loaded
    rows = everyone[everyone['season'] == 1991]
    mine = pg[pg['season'] == 1991]
    tg = tg[tg['season'] == 1991]
    assert clubs.rosters(rows)[1991, 'PAR'] == clubs.rosters(mine)[1991, 'PAR']
    assert clubs.leaders(rows, 'PAR') == clubs.leaders(mine, 'PAR')
    assert seasons.leaders(rows, tg, [], 1991) == seasons.leaders(mine, tg, [], 1991)
    assert seasons.best_games(rows, 1991) == seasons.best_games(mine, 1991)
    listed = clubs.game_lists(rows, tg)[1991, 'PAR']
    assert len(listed) == 19 and all(isinstance(g['pf'], int) for g in listed)
    assert clubs.records(rows, tg, 'PAR')['win_run']['n'] >= 1


# ── Figures that are not there ───────────────────────────────────────────────

def _line(gc, player, team='AAA', opp='BBB', season=1992, **figures):
    row = {'season': season, 'gamecode': gc, 'date': f'1993-01-{gc:02d}', 'phase': 'RS', 'round': gc, 'team': team,
           'opp': opp, 'home': True, 'won': True, 'team_pts': 80, 'opp_pts': 70, 'player_id': player,
           'player_name': f'{player}, ONE', 'starter': None, 'minutes': 20.0, 'ot': 0, 'pir': None, 'blk': None,
           'pts': 10, 'reb': 2, 'ast': 1, 'stl': 1, 'tov': 1, 'fg2m': 5, 'fg2a': 8, 'fg3m': 0, 'fg3a': 0, 'ftm': 0,
           'fta': 0, 'oreb': 1, 'dreb': 1, 'pf': 2}
    return {**row, **figures}


@pytest.fixture
def made():
    """XXX plays four games, one without his rebounds; nobody has blocks or PIR."""
    lines = [_line(1, 'XXX', reb=6), _line(2, 'XXX', reb=9), _line(3, 'XXX', reb=0), _line(4, 'XXX', reb=None)]
    lines += [_line(gc, 'XXX', 'BBB', 'AAA', won=False, team_pts=70, opp_pts=80, player_id=f'Y{gc}') for gc in range(1, 5)]
    pg = pd.DataFrame(lines).astype({**{c: 'Int64' for c in ('reb', 'blk', 'pir', 'pts', 'ast', 'stl', 'tov')},
                                     'starter': 'boolean'})
    return pg, coach_pages.add_coaches(coach_pages.team_games(pg), {})


def test_a_figure_is_divided_by_the_games_that_have_it(made):
    pg, tg = made
    p, = clubs.rosters(pg)[1992, 'AAA']
    assert (p['gp'], p['reb'], p['have']) == (4, 15, {'reb': 3})
    assert p['reb'] / p['have']['reb'] == 5.0
    assert p['blk'] is None and p['pir'] is None and p['pts'] == 40
    # a player whose figures are all there has no key
    assert all('have' not in q for q in clubs.rosters(pg)[1992, 'BBB'])
    top = clubs.leaders(pg, 'AAA')
    assert top['reb'] == [{'code': 'XXX', 'name': 'XXX, ONE', 'gp': 4, 'v': 15, 'f': 1992, 'l': 1992, 'have': {'reb': 3}}]
    assert 'have' not in top['pts'][0] and top['pir'] == []


def test_a_leader_with_missing_games(made):
    pg, tg = made
    assert seasons.min_gp(tg, 1992) == 2
    top = seasons.leaders(pg, tg, [], 1992)
    x, = [r for r in top['reb'] if r['code'] == 'XXX']
    assert (x['gp'], x['v'], x['have']) == (4, 5.0, {'reb': 3})
    assert top['blk'] == [] and top['pir'] == []
    assert all('have' not in r for r in top['pts'])
    # in FIBA's seasons the minimum is of the games that have the figure: two games, one without it, are not enough
    lines = [_line(1, 'ZZZ', reb=None), _line(2, 'ZZZ', reb=8), _line(3, 'ZZZ', reb=8)]
    mine = lambda n: pd.concat([pg, pd.DataFrame(lines[:n]).astype({'reb': 'Int64'})], ignore_index=True)
    assert not [r for r in seasons.leaders(mine(2), tg, [], 1992)['reb'] if r['code'] == 'ZZZ']
    z, = [r for r in seasons.leaders(mine(3), tg, [], 1992)['reb'] if r['code'] == 'ZZZ']
    assert (z['gp'], z['v'], z['have']) == (3, 8.0, {'reb': 2})


def test_the_top_player_of_a_roster_divides_each_figure(made):
    roster = [{'code': 'XXX', 'name': 'X', 'gp': 4, 'pts': 30, 'pir': None, 'have': {'pts': 3}}]
    assert clubs.top_player(roster) == {'code': 'XXX', 'name': 'X', 'pts': 10.0, 'pir': None}


def test_best_games_by_points_have_an_empty_pir(loaded):
    best = seasons.best_games(loaded[0], 1995)
    assert best['pir'] == [] and best['pts'][0]['v'] == 63 and all(g['pir'] is None for g in best['pts'])


def test_no_roster_of_the_nineties_has_an_invented_zero(loaded):
    for players in clubs.rosters(loaded[0]).values():
        assert all(p['blk'] is None and p['pir'] is None and p['gs'] is None for p in players)


# ── Beside the league's table ────────────────────────────────────────────────

def test_the_rows_join_the_league_without_new_types(loaded):
    frames = [pd.read_csv(os.path.join(CACHE, f'player_games_{s}.csv'), dtype=player_games.DTYPES,
                          usecols=STATS_COLUMNS) for s in (2000, 2001)]
    league = pd.concat(frames, ignore_index=True)
    with warnings.catch_warnings():
        warnings.simplefilter('error', FutureWarning)
        pg = pd.concat([loaded[0], league], ignore_index=True)
        for c, dtype in league.dtypes.items():
            if dtype.kind in 'ib':
                assert pg[c].dtype.kind == dtype.kind, c
            elif dtype.kind == 'f':
                assert pg[c].dtype.kind == 'f', c
        tg = pd.concat([loaded[1], coach_pages.add_coaches(coach_pages.team_games(league), {})], ignore_index=True)
        clubs.rosters(pg), clubs.leaders(pg, 'OLY'), clubs.records(pg, tg, 'OLY'), clubs.team_stats(tg)
        seasons.leaders(pg, tg, [], 2000), seasons.best_games(pg, 2000)
    assert clubs.rosters(pg)[2001, 'OLY'] == clubs.rosters(league)[2001, 'OLY']


def test_the_trend_does_not_see_the_nineties(loaded):
    league = pd.read_csv(os.path.join(CACHE, 'player_games_2000.csv'), dtype=player_games.DTYPES, usecols=STATS_COLUMNS)
    totals = team_totals.frame([2000], CACHE)
    alone = seasons.trend(2000, [], league, totals)
    assert seasons.trend(2000, [], pd.concat([loaded[0], league], ignore_index=True), totals) == alone
    assert alone['pts']['prev'] is None


# ── Stories ──────────────────────────────────────────────────────────────────

def _club(code, rows, pg, finals):
    return {f['kind']: f['text'] for f in club_story.story(
        {'code': code, 'rows': rows, 'leaders': clubs.leaders(pg, code), 'finals': finals, 'current': CURRENT_SEASON,
         'active': False, 'names': {}})}


def _final_of(season, pg, tg):
    f = seasons.final(season, pg, tg)
    return {'winner': f['winner'], 'loser': f['loser'], 'score': f['score'], 'best_of': None, 'ot': f['ot']}


def _row(season, finish='po', po=(1, 2)):
    return {'season': season, 'gp': 20, 'w': 10, 'l': 10, 'po': list(po), 'finish': finish, 'reached': finish,
            'rating': 1.0, 'rank': 5, 'coaches': [], 'place': 3}


def test_story_words(loaded, club_rows, everyone):
    pg, tg, _ = loaded
    assert story_text.since(1991) == 'since 1991-92' and story_text.since(2000) == 'since 2000-01'
    finals = {s: _final_of(s, pg, tg) for s in FIBA_SEASONS}
    out = sorted(_reached(tg, 1999)['ts'])
    told = [_club(c, [r for r in club_rows[c] if r['season'] == 1999], pg[pg['season'] == 1999], finals) for c in out]
    words = ' '.join(t for club in told for t in club.values())
    assert 'round of 16' in words and 'Top 16' not in words and '2000-01' not in words
    assert all('{s:1999}' in ' '.join(club.values()) for club in told if club)
    # the start of the data is the first season of the finals it was given
    scorer = _club('PAN', club_rows['PAN'], pg, finals)['scorer']
    assert 'since 1991-92' in scorer
    assert 'since 2000-01' in _club('PAN', club_rows['PAN'], pg, {})['scorer']


def _rated(season, finish, rating, w):
    return {**_row(season, finish), 'rating': rating, 'w': w, 'l': 20 - w}


def test_no_story_compares_the_last_season_of_fiba_with_the_first_of_the_league():
    def swing(before, after):
        rows = [_rated(after, 'ff', 6.0, 15), _rated(before, 'rs', -4.0, 4)]        # newest first
        return club_story._swing({'rows': rows, 'current': CURRENT_SEASON, 'finals': {}})

    assert swing(1999, 2000) is None
    for before, after in ((1998, 1999), (2000, 2001)):
        assert [r['season'] for r in swing(before, after)] == [before, after]


def test_a_quarterfinal_of_the_nineties_is_called_that():
    club = {'code': 'AAA', 'leaders': {'pts': [{'code': 'P', 'v': 90, 'gp': 9, 'l': 1993}]}, 'finals': {}, 'current': CURRENT_SEASON, 'active': False, 'names': {}}
    early = club_story.story({**club, 'rows': [_row(1993), _row(1992, 'rs', (0, 0))]})
    told = ' '.join(f['text'] for f in early)
    assert 'the quarterfinals' in told and 'one win short of the Final Four' in told
    # 1996 to 1999: the playoff record holds the round of 16, so it does not tell how close the quarterfinal was
    late = club_story.story({**club, 'rows': [_row(1998, po=(2, 3)), _row(1997, 'rs', (0, 0))]})
    told = ' '.join(f['text'] for f in late)
    assert 'the quarterfinals' in told and 'one win short' not in told


def test_the_season_story_of_1999(loaded, club_rows):
    pg, tg, _ = loaded
    finals = {s: _final_of(s, pg, tg) for s in FIBA_SEASONS}
    data = {'season': 1999, 'status': 'done', 'teams': seasons.teams(1999, club_rows), 'finals': finals,
            'scorers': seasons.scorers(pg, tg, 1999), 'regular': {}}
    told = ' '.join(f['text'] for f in season_story.summary(data))
    assert 'Top 16' not in told and '2000-01' not in told and 'title' in told
    best = {'code': 'AAA', 'rank': 1, 'reached': 'ts', 'finish': 'ts'}
    fact, = season_story._best({**data, 'teams': [best]})
    assert fact['text'].endswith('which lost in the round of 16.')
    fact, = season_story._the_final({**data, 'season': 1997, 'finals': {**finals, 1997: {**finals[1997], 'ot': 1}}})
    assert fact['text'] == 'It was the only final since 1991-92 that went to overtime.'


def test_the_crowds(games):
    crowds = fiba_seasons.crowds(CACHE)
    assert list(crowds.columns) == ['season', 'gamecode', 'arena', 'city', 'crowd']
    assert list(zip(crowds['season'], crowds['gamecode'])) == sorted((g['season'], g['gamecode']) for g in games)
    assert (crowds['crowd'].dropna() > 0).all()             # a crowd of 0 is not known
    final_four = {(g['season'], g['gamecode']) for g in games if g['phase'] == 'FF'}
    outside = [key not in final_four for key in zip(crowds['season'], crowds['gamecode'])]
    assert crowds.loc[outside, 'crowd'].notna().sum() == 1476


def test_crowd_rows():
    fiba = {7: {'venueName': "O'Hall", 'hostCity': 'Pau', 'spectators': 800},
            8: {'venueName': None, 'hostCity': None, 'spectators': 0}}
    out = fiba_files.crowd_rows(fiba, [(1991, 2, 8), (1991, 1, 7)])
    assert out['gamecode'].tolist() == [1, 2]
    assert out.iloc[0].tolist() == [1991, 1, "O'Hall", 'Pau', 800]
    assert out.iloc[1][['arena', 'city', 'crowd']].isna().all()


def test_crowds_without_the_file(tmp_path):
    for _ in range(2):                                      # without the folder, then without the file
        out = fiba_seasons.crowds(str(tmp_path))
        assert out.empty and list(out.columns) == fiba_files.CROWD_COLUMNS
        os.makedirs(tmp_path / 'fiba', exist_ok=True)
    (tmp_path / 'fiba' / 'crowds.csv').write_text('season,gamecode\n1991,1\n', encoding='utf-8')
    with pytest.raises(ValueError):
        fiba_seasons.crowds(str(tmp_path))
