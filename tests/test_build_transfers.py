import json

import pytest

import build_transfers as bt
from tests.test_build_clubs import coach_file, game, put, round_robin, write


def sources(root, season):
    put(root / 'data_cache' / 'transfers' / f'rosters_{season}.json', {'E': {}, 'U': {}})
    put(root / 'data_cache' / 'transfers' / f'wiki_{season}.json',
        {'url': f'https://example.org/{season}', 'rows': []})


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(bt, 'ALL_SEASONS', [2016, 2017, 2018])
    monkeypatch.setattr(bt, 'CURRENT_SEASON', 2018)
    (tmp_path / 'data_cache' / 'transfers').mkdir(parents=True)
    (tmp_path / 'docs' / 'data').mkdir(parents=True)
    for s in (2016, 2017, 2018):
        write(tmp_path, s, round_robin(s))
        coach_file(tmp_path, s, 9)
        sources(tmp_path, s)
    put(tmp_path / 'data_cache' / 'transfers' / 'bios.json',
        {'x': {'at': '2018-01-01', 'rows': [], 'retired': None}})
    put(tmp_path / 'data_cache' / 'birth_dates.json', {'x': {'name': 'x', 'birthDate': '1990-01-01'}})
    return tmp_path


def out(root):
    return root / 'docs' / 'data' / 'transfers'


def read(root, name):
    return json.loads((out(root) / name).read_text(encoding='utf-8'))


def stamps(root):
    return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in out(root).iterdir()}


def test_the_files(root, monkeypatch):
    monkeypatch.setattr(bt.tr, 'FIRST', 2017)
    assert bt.main([]) == 0
    assert sorted(p.name for p in out(root).iterdir()) == ['2017.json', '2018.json', 'index.json', 'players.json',
                                                          'results.json']
    index = read(root, 'index.json')
    assert list(index) == ['season', 'seasons', 'first_projection', 'wiki', 'over', 'started']
    assert (index['season'], index['seasons'], index['first_projection'], index['over']) == (2018, [2018, 2017], 2012,
                                                                                           False)
    assert index['wiki']['2017'] == 'https://example.org/2017'
    season = read(root, '2017.json')
    assert list(season) == ['season', 'clubs', 'left']
    assert [c['c'] for c in season['clubs']] == sorted(c['c'] for c in season['clubs'])
    assert list(season['clubs'][0]) == ['c', 'in', 'out', 'there']
    assert list(read(root, 'results.json')) == ['first', 'last', 'groups', 'above', 'below']


def test_unchanged_files_are_not_touched(root):
    assert bt.main([]) == 0
    before = stamps(root)
    assert bt.main([]) == 0
    assert stamps(root) == before


def test_a_finished_season_without_rosters_stops_the_build(root, capsys):
    (root / 'data_cache' / 'transfers' / 'rosters_2017.json').unlink()
    assert bt.main([]) == 1
    assert not out(root).exists()
    assert 'rosters_2017' in capsys.readouterr().err


@pytest.mark.parametrize('break_it', ['missing', 'broken'])
def test_current_season_trouble_keeps_the_old_files(root, break_it, capsys):
    assert bt.main([]) == 0
    before = stamps(root)
    path = root / 'data_cache' / 'transfers' / 'rosters_2018.json'
    path.unlink() if break_it == 'missing' else path.write_text('{', encoding='utf-8')
    assert bt.main([]) == 0
    assert stamps(root) == before
    assert 'rosters_2018' in capsys.readouterr().err


def test_review_prints_the_disagreements(root, capsys):
    assert bt.main([]) == 0
    assert len(capsys.readouterr().out.strip().splitlines()) == 1
    assert bt.main(['--review']) == 0
    assert 'disagreement' in capsys.readouterr().out


def test_an_unexpected_error_keeps_the_old_files(root, monkeypatch, capsys):
    assert bt.main([]) == 0
    before = stamps(root)

    def boom(*args, **kwargs):
        raise KeyError('ZZX')

    monkeypatch.setattr(bt.tr, 'moves', boom)
    assert bt.main([]) == 0
    assert stamps(root) == before
    err = capsys.readouterr().err
    assert 'WARNING' in err and 'Traceback' in err and 'ZZX' in err


def test_nothing_is_half_written(root, monkeypatch, capsys):
    assert bt.main([]) == 0
    before = stamps(root)
    monkeypatch.setattr(bt.tr, 'players', lambda data: {'x': []})
    monkeypatch.setattr(bt.tr, 'results', lambda *a: {'x': object()})
    assert bt.main([]) == 0
    assert stamps(root) == before
    assert 'Traceback' in capsys.readouterr().err


def test_a_club_new_this_season_is_marked(root, monkeypatch):
    monkeypatch.setattr(bt.tr, 'FIRST', 2017)
    write(root, 2018, round_robin(2018) + game(2018, 99, 'DDD', 'AAA', 70, 60))
    assert bt.main([]) == 0
    clubs_ = {c['c']: c.get('new', False) for c in read(root, '2018.json')['clubs']}
    assert clubs_ == {'AAA': False, 'BBB': False, 'CCC': False, 'DDD': True}
    assert read(root, 'index.json')['started'] is True


def test_unknown_club_names_of_this_season_are_printed(root, capsys):
    put(root / 'data_cache' / 'transfers' / 'bios.json',
        {'x': {'at': '2018-01-01', 'rows': [], 'retired': None}})
    assert bt.season_unknown({'clubs': {'AAA': {'in': [{'fn': 'Zzyx Town', 'via': [None, 'Qwop']}],
                                                'out': [{'tn': 'Olympiacos', 'via': None}], 'there': []}},
                              'left': {}}) == ['Qwop', 'Zzyx Town']
