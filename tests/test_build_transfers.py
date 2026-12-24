import json

import pytest

import build_transfers as bt
from tests.test_build_clubs import coach_file, put, round_robin, write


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
    assert list(index) == ['season', 'seasons', 'first_projection', 'wiki', 'over']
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
