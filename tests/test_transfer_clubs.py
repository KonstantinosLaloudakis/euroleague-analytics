import os
import re

import pytest

import fetch_transfers
import transfer_clubs as tc

ROOT = os.path.join(os.path.dirname(__file__), '..')


def team_names():
    with open(os.path.join(ROOT, 'docs', 'constants.js'), encoding='utf-8') as f:
        block = re.search(r'const TEAM_NAMES = \{(.*?)\n\};', f.read(), re.S).group(1)
    return dict(re.findall(r"(\w{3}):'([^']*)'", block))


def rosters():
    return fetch_transfers.load(os.path.join(ROOT, 'data_cache'))['rosters']


@pytest.mark.parametrize('a, b', [
    ('BESIKTAS SOMPO JAPAN', 'Besiktas JK Istanbul'),
    ('CEDEVITA OLIMPIA', 'Cedevita Olimpija Ljubljana'),
    ('IBEROSTAR TENERIFE', 'Tenerife CB Canarias'),
    ('IBEROSTAR TENERIFE', 'CB 1939 CANARIAS'),
    ('Herbalife Gran Canaria Las Palmas', 'CB Gran Canaria 2014'),
    ('CB Gran Canaria 2014', 'CB GRAN CANARIA'),
    ('BERTRAM DERTHONA', 'Derthona Tortona'),
    ('GUANGZHOU LONG-LIONS', 'Guangzhou Long Lions'),
    ('ZENIT, SANKT- PETERBURG', 'Zenit St Petersburg'),
    ('Efes Pilsen', 'Anadolu Efes'),
    ('Panathianikos Athens', 'PANATHINAIKOS BC OPAP'),
    ('C.B. Gran Canaria', 'B.C. Gran Canaria'),
    ('TOFAS, TURKEY', 'Tofaş'),
])
def test_two_spellings_are_one_club(a, b):
    assert tc.same(tc.club(a), tc.club(b)), (tc.club(a), tc.club(b))


@pytest.mark.parametrize('a, b', [
    ('Hapoel Jerusalem', 'Hapoel Tel Aviv'),
    ('Hapoel Jerusalem', 'Maccabi Tel Aviv'),
    ('Hapoel Tel Aviv', 'Maccabi Tel Aviv'),
    ('Olimpia Milano', 'Union Olimpija'),
    ('Virtus Roma', 'Virtus Bologna'),
    ('Spartak St Petersburg', 'Zenit'),
    ('CSKA Moscow', 'Dynamo Moscow'),
    ('Cedevita Zagreb', 'Cibona Zagreb'),
    ('Trefl Sopot', 'Prokom Trefl Sopot'),
    ('Benetton Basket Treviso', 'NUTRIBULLET TREVISO'),
    ('Radnicki Kragujevac', 'Radnicki Belgrade'),
])
def test_two_clubs_stay_apart(a, b):
    x, y = tc.club(a), tc.club(b)
    assert x and y and not tc.same(x, y), (x, y)


def test_our_clubs_carry_our_code_and_plain_name():
    assert tc.club('Efes Pilsen Istanbul') == ('IST', 'Anadolu Efes')
    assert tc.club('TD Systems Baskonia Vitoria-Gasteiz') == ('BAS', 'Baskonia')


def test_outside_clubs_have_one_name_and_unknown_ones_are_tidied():
    assert tc.club('UMANA REYER VENEZIA') == tc.club('Reyer Venice') == (None, 'Reyer Venezia')
    assert tc.club('  SOME  NEW CLUB. ') == (None, 'Some New Club')
    assert tc.same(tc.club('SOME NEW CLUB'), tc.club('BC Some New Club'))


@pytest.mark.parametrize('text', [None, '', ' - ', 'free agent', 'Unattached', 'Turkey', 'USA', 'GONZAGA UNIVERSITY',
                                  'University of North Carolina', 'Duke', 'NBA SUMMER LEAGUE', 'main team'])
def test_no_club(text):
    assert tc.club(text) is None
    assert not tc.same(tc.club(text), tc.club(text))


def test_a_college_in_the_name_of_a_pro_club_is_a_club():
    assert tc.club('Bahcesehir College Istanbul') == (None, 'Bahcesehir Istanbul')


def test_a_bare_name_two_clubs_have_worn_is_read_by_season():
    assert tc.club('Cedevita', 2016)[0] == 'CED'
    assert tc.club('Cedevita', 2021)[0] == 'LJU'
    assert tc.club('Paris', 2024)[0] == 'PRS'
    assert tc.club('Paris', 2010)[0] is None


@pytest.mark.parametrize('text, code', [
    ('ZALGIRIS-2 KAUNAS', 'ZAL'),
    ('BC Zalgiris Kaunas 2nd team', 'ZAL'),
    ('Real Madrid CF junior team', 'MAD'),
    ('U18 PANATHINAIKOS ATHENS', 'PAN'),
    ('FC BARCELONA LASSA B', 'BAR'),
    ('VALENCIA BASKET CLUB - LIGA EBA', 'PAM'),
    ('CEDEVITA JUNIOR', 'CED'),
    ('UNICS-2', 'UNK'),
    ('Clinicas Rincon Axarquia', 'MAL'),
])
def test_own_youth_and_second_teams(text, code):
    assert tc.is_own(text, code)
    assert tc.club(text)[0] is None, 'a youth team is not the first team'


def test_is_own_needs_a_youth_team_of_that_very_club():
    assert not tc.is_own('Zalgiris Kaunas', 'ZAL')
    assert not tc.is_own('Real Madrid junior team', 'BAR')
    assert not tc.is_own('Junior Casale Monferrato', 'MIL')
    assert not tc.is_own('KK Hemofarm Vrsac junior team', 'PAR')
    assert tc.club('KK Hemofarm Vrsac junior team') == (None, 'Hemofarm Vrsac (youth or second team)')
    assert not tc.is_own(None, 'PAR')
    assert not tc.is_own('Zalgiris Kaunas', None) and not tc.is_own('Some Club', None)


def test_unknown_counts_only_names_in_neither_table():
    got = tc.unknown(['Zzz Club', 'ZZZ CLUB', 'Efes Pilsen', 'Reyer Venice', 'free agent', 'Real Madrid junior team', ''])
    assert got == {'Zzz Club': 2}


def test_no_variant_is_listed_twice():
    seen = {}
    for key, variants in list(tc.EUROLEAGUE.items()) + list(tc.OUTSIDE.items()):
        assert isinstance(variants, tuple)
        for v in variants:
            assert tc.fold(v) not in seen, f'{v!r} is under {seen.get(tc.fold(v))!r} and {key!r}'
            seen[tc.fold(v)] = key
    # nor may a variant of one club fold to the plain name of another
    for key in list(tc.EUROLEAGUE) + list(tc.OUTSIDE):
        name = tc.fold(tc.team_name(key) if key in tc.EUROLEAGUE else key)
        assert seen.get(name, key) == key, f'{name!r}: {key!r} and {seen[name]!r}'


def test_our_table_only_has_codes_the_site_knows():
    assert set(tc.EUROLEAGUE) <= set(team_names())
    assert not set(tc.OUTSIDE) & set(team_names().values())


def test_every_roster_name_of_a_euroleague_code_resolves_to_it():
    codes = {row[0] for r in rosters().values() for rows in r.get('E', {}).values() for row in rows}
    assert codes <= set(tc.EUROLEAGUE)
    wrong = {(row[0], row[1]) for season in rosters().values() for comp in season.values() for rows in comp.values()
             for row in rows if row[0] in codes and tc.club(row[1])[0] != row[0]}
    assert wrong == set()
