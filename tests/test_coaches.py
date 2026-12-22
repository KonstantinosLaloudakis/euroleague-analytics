import json

import coaches


def write(path, obj):
    path.write_text(json.dumps(obj), encoding='utf-8')


def test_canonical_follows_aliases(monkeypatch):
    monkeypatch.setattr(coaches, 'ALIASES', {'AAA': 'BBB', 'BBB': 'CCC', 'X': 'Y', 'Y': 'X'})
    assert coaches.canonical('AAA') == 'CCC' and coaches.canonical('CCC') == 'CCC'
    assert coaches.canonical(' 000264 ') == '000264'
    assert coaches.canonical('') is None and coaches.canonical(None) is None
    assert coaches.canonical('X') in ('X', 'Y')     # a loop ends


def test_display_name():
    assert coaches.display_name('BARTZOKAS, GEORGIOS', '001869') == 'Georgios Bartzokas'
    assert coaches.display_name('CHOULET, JEAN-DENYS') == 'Jean-Denys Choulet'
    assert coaches.display_name('GARCIA RENESES, AITO') == 'Aito Garcia Reneses'
    assert coaches.display_name('JACKSON, JD') == 'JD Jackson'
    assert coaches.display_name("D'ANTONI, MIKE") == "Mike D'Antoni"
    assert coaches.display_name('MCCALL, JO') == 'Jo McCall'
    assert coaches.display_name('PARKER, TERENCE JONATHAN', '000264') == 'TJ Parker'
    assert coaches.display_name('', 'ZZZ') is None and coaches.display_name(None) is None


def test_load_season(tmp_path):
    assert coaches.load_season(2015, str(tmp_path)) == {}
    write(tmp_path / 'coaches_2015.json', {'7': {'ka': 'A', 'kb': '', 'ca': 'X, Y', 'cb': ''}})
    assert list(coaches.load_season(2015, str(tmp_path))) == [7]


def test_game_codes(monkeypatch):
    monkeypatch.setattr(coaches, 'ALIASES', {'OLD': 'NEW'})
    assert coaches.game_codes({'ka': 'OLD', 'kb': '', 'ca': 'X, Y', 'cb': ''}) == ('NEW', None)
    assert coaches.game_codes({'a': 'OLY', 'b': 'PAN', 'ca': 'X, Y', 'cb': 'Z, W'}) == (None, None)   # old format
    assert coaches.game_codes(None) == (None, None)
    assert coaches.game_codes({'ka': 'NEW', 'kb': 'OLD'}) == (None, None)     # one person cannot coach both teams


def test_corrections(tmp_path, monkeypatch):
    monkeypatch.setattr(coaches, 'CORRECTIONS', {(2015, 7): {'ka': '', 'ca': ''}})
    e = {'ka': 'A', 'kb': 'A', 'ca': 'X, Y', 'cb': 'X, Y'}
    write(tmp_path / 'coaches_2015.json', {'7': e, '8': e})
    s = coaches.load_season(2015, str(tmp_path))
    assert coaches.game_codes(s[7]) == (None, 'A') and s[8] == e


def test_coach_names(tmp_path, monkeypatch):
    monkeypatch.setattr(coaches, 'ALIASES', {'OLD': 'NEW'})
    write(tmp_path / 'coach_people.json', {'P1': {'name': 'SMITH, JOHN', 'country': '', 'born': ''},
                                           'OLD': {'name': 'WRONG, NAME', 'country': '', 'born': ''}})
    write(tmp_path / 'coaches_2015.json', {'1': {'ka': 'P1', 'kb': 'OLD', 'ca': 'SMITH, J', 'cb': 'ROE, ANN'},
                                           '2': {'ka': '', 'kb': 'NEW', 'ca': 'GHOST, A', 'cb': 'ROE, ANN'}})
    write(tmp_path / 'coaches_2016.json', {'1': {'a': 'OLY', 'b': 'PAN', 'ca': 'NO, CODE', 'cb': ''},
                                           '2': {'ka': 'NEW', 'kb': '', 'ca': 'ROE, A', 'cb': ''}})
    assert coaches.coach_names(str(tmp_path)) == {'P1': 'John Smith', 'NEW': 'Ann Roe'}


def test_duplicate_names():
    names = {'A': 'Vlada Jovanovic', 'B': 'Vlada Jovanović', 'C': 'Aco Petrovic', 'D': 'Jovanovic Vlada', 'E': None}
    assert coaches.duplicate_names(names) == [['A', 'B', 'D']]
