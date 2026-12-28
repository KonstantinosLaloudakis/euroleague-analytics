import os
import re

import pytest

import fetch_transfers
import player_games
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
    ('Fundacion 5+11', 'BAS'),
    ('Foundation 5+11', 'BAS'),
    ('Fenerbahce Koleji Novotel', 'ULK'),
    ('REAL MADRID BALONCESTO B', 'MAD'),
    ('Olympiacos Piraeus B team', 'OLY'),
    ('CSKA MOSCOW 2 TEAM', 'CSK'),
    ('Zalgiris-Sabonio mokykla Kaunas', 'ZAL'),
    ('Zalgiris-Sabonis Kaunas', 'ZAL'),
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


@pytest.mark.parametrize('a, b', [
    ('Palma Air Europe', 'UB La Palma'),
    ('Palma Aqua Magica', 'AB La Palma'),
    ('Ionikos NF', 'Ionikos Nikaias'),
    ('LIONES DE SANTO DOMINGO', 'Leones de Ponce'),
    ('BC Sparta Prague', 'USK Prague'),
    ('Juvi Cremona', 'Vanoli Cremona'),
    ('CB Tizona Burgos', 'San Pablo Burgos'),
    ('CB Tizona Burgos', 'CB Miraflores Burgos'),
    ('Aurora Desio', 'Aurora Jesi'),
    ('Al-Ahli Manama', 'Al Manama'),
    ('Paleo Faliro Piraeus', 'Olympiacos Piraeus'),
    ('ABAJAS DE LEON', 'Leon CB'),
    ('Unelco Tenerife', 'CB Canarias'),
    ('Tenerife Rural', 'CB Canarias'),
    ('Auna Canarias', 'CB Canarias'),
    ('RHEINSTARS KOELN', 'RheinEnergie Cologne'),
    ('Galil Gilboa Elyon', 'Hapoel Gilboa Galil'),
    ('Galil Gilboa Elyon', 'Hapoel Galil Elyon'),
    ('Don Bosco Livorno', 'Basket Livorno'),
    ('Polonia 2011 Warszawa', 'Polonia Warszawa'),
    ('Bld Antalya', 'Kepez Bld Antalya'),
])
def test_look_alikes_stay_apart(a, b):
    x, y = tc.club(a), tc.club(b)
    assert x and y and not tc.same(x, y), (x, y)


@pytest.mark.parametrize('a, b', [
    ('PAO ATHENS', 'Panathinaikos'),
    ('NETS', 'Brooklyn Nets'),
    ('Jiangsu Tongxi', 'Nanjing Monkey Kings'),
    ('Jiangsu Tongxi Monkey Kings', 'Nanjing Tong Monkey Kings'),
    ('Beikong Fly Dragons', 'Beijing Royal Fighters'),
    ('PRB', 'Paris Racing Basket'),
])
def test_a_new_name_is_not_a_new_club(a, b):
    assert tc.same(tc.club(a), tc.club(b)), (tc.club(a), tc.club(b))


def test_triumph_is_not_shown_as_the_club_it_later_became():
    assert tc.club('BC Triumph Lyubertsy', 2010) == (None, 'Triumph Lyubertsy')
    assert not tc.same(tc.club('Triumph Lyubertsy'), tc.club('Zenit'))


def test_granada_is_read_by_season():
    assert tc.club('CB Granada', 2010) == (None, 'CB Granada')
    assert tc.club('Granada', 2024) == (None, 'Fundacion CB Granada') == tc.club('COVIRAN GRANADA', 2024)


@pytest.mark.parametrize('text, name', [
    ('Akasvayu Girona', 'CB Girona'),
    ('Akasvayu Ferrer Vic', 'CB Vic'),
    ('ORANGE1 BASKET BASSANO', 'Bassano'),
    ('Lukoil Academic', 'Academic Sofia'),
    ('DonGuan New Century Leopards', 'Dongguan New Century Leopards'),
    ('Benetton Basket', 'Pallacanestro Treviso'),
    ('Torku Konyaspor', 'Konyaspor'),
    ('Pamesa Castellon', 'Castellon'),
    ('VITEN GETAFE', 'Getafe'),
    ('CEZ Nymburk', 'Nymburk'),
])
def test_names_carry_no_sponsor(text, name):
    assert tc.club(text) == (None, name)


@pytest.mark.parametrize('text, code', [
    ('KAZAN', 'UNK'),
    ('AVSEL', 'ASV'),
    ('AVSEL Villeurbanne', 'ASV'),
    ('AVSEL Lyon Villeurbanne', 'ASV'),
    ('KHIMIKI MOSCOW REGION', 'KHI'),
    ('REAL MADRID BALONCESTO', 'MAD'),
    ('ESTRELLA ROJA', 'RED'),
    ('ESTRELLA ROJA DE BELGRADO', 'RED'),
    ('Banca di Sardegna Sassari', 'SAS'),
])
def test_odd_spellings_of_our_clubs(text, code):
    assert tc.club(text)[0] == code


def test_paris_basket_is_read_by_season_like_paris():
    assert tc.club('PARIS BASKET', 2025) == tc.club('Paris', 2025)
    assert tc.club('PARIS BASKET', 2010)[0] is None


def test_not_applicable_is_no_club():
    assert tc.club('N/A') is None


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
    # a club that played only before 2007-08 is outside the EuroLeague for every move on the site
    assert not set(tc.OUTSIDE) & (set(team_names().values()) - set(player_games.CLUB_NAMES.values()))


def test_every_roster_name_of_a_euroleague_code_resolves_to_it():
    codes = {row[0] for r in rosters().values() for rows in r.get('E', {}).values() for row in rows}
    assert codes <= set(tc.EUROLEAGUE)
    wrong = {(row[0], tc.club(row[1])[1]) for season in rosters().values() for comp in season.values()
             for rows in comp.values() for row in rows if row[0] in codes and tc.club(row[1])[0] != row[0]}
    # The one exception: the EuroCup rosters give Triumph Lyubertsy the code of Zenit, which it became in 2014,
    # years before Zenit played in the EuroLeague. "Zenit" for a move of 2010 would mislead.
    assert wrong == {('DYR', 'Triumph Lyubertsy')}
