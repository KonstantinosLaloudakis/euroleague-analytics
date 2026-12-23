import json
import os

import pytest

import build_greatest_teams as bg
from season_config import COMPLETED_SEASONS
from tests.test_build_clubs import coach_file, game, put, round_robin, schedule, write

DATA = os.path.join(os.path.dirname(__file__), '..', 'docs', 'data')
ROW = ['t', 's', 'w', 'l', 'f', 'r', 'n', 'st', 'sc', 'a', 'b']
NOW = ['t', 's', 'w', 'l', 'r', 'n', 'st', 'b']


def current(rounds=3):
    """The round robin of 2020 played `rounds` times: four games a team in each."""
    base = round_robin(2020)
    return [{**r, 'gamecode': r['gamecode'] + 6 * i} for i in range(rounds) for r in base]


def final_four(season, first):
    """AAA wins the title against CCC; BBB loses both semifinals (three teams only)."""
    return [r for gc, (a, b) in enumerate((('AAA', 'BBB'), ('CCC', 'BBB'), ('AAA', 'CCC')), first)
            for r in game(season, gc, a, b, 80, 75, phase='FF')]


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(bg, 'ALL_SEASONS', [2016, 2017, 2018, 2020])
    monkeypatch.setattr(bg, 'CURRENT_SEASON', 2020)
    (tmp_path / 'data_cache').mkdir()
    (tmp_path / 'docs' / 'data').mkdir(parents=True)
    for s in (2016, 2017, 2018):
        write(tmp_path, s, round_robin(s) + final_four(s, 7))
        coach_file(tmp_path, s, 9)
    write(tmp_path, 2020, current())
    coach_file(tmp_path, 2020, 18)
    put(tmp_path / 'data_cache' / 'final_standings.json', {})
    put(tmp_path / 'standings_2020.json', {'rounds': {}})
    return tmp_path


def path(root):
    return root / 'docs' / 'data' / 'greatest_teams.json'


def read(root):
    return json.loads(path(root).read_text(encoding='utf-8'))


def test_the_file(root, capsys):
    assert bg.main([]) == 0
    d = read(root)
    assert list(d) == ['seasons', 'bonus', 'sd', 'teams', 'now']
    assert d['seasons'] == [2016, 2018] and d['bonus'] == {'title': 4, 'final': 2, 'ff': 1} and d['sd'] > 0
    assert len(d['teams']) == 9 and all(list(r) == ROW for r in d['teams'])
    assert [r['a'] for r in d['teams']] == list(range(1, 10))
    top = d['teams'][0]
    assert (top['t'], top['s'], top['w'], top['l'], top['f'], top['r'], top['n']) == ('AAA', 2018, 6, 0, 'title', 1, 3)
    assert top['sc'] == pytest.approx(top['st'] + 4)
    assert d['now']['season'] == 2020 and [r['t'] for r in d['now']['teams']] == ['AAA', 'BBB', 'CCC']
    assert all(list(r) == NOW for r in d['now']['teams'])
    assert capsys.readouterr().out.startswith('9 team-seasons')


def test_the_sd_is_of_completed_seasons_only(root):
    assert bg.main([]) == 0
    sd = read(root)['sd']
    write(root, 2020, game(2020, 1, 'AAA', 'BBB', 150, 50) + current()[12:])
    assert bg.main([]) == 0 and read(root)['sd'] == sd


def test_the_current_season_joins_whole_once_it_has_a_champion(root):
    write(root, 2020, current() + final_four(2020, 19))
    coach_file(root, 2020, 21)
    assert bg.main([]) == 0
    d = read(root)
    assert d['seasons'] == [2016, 2020] and d['now'] is None
    assert sorted(r['t'] for r in d['teams'] if r['s'] == 2020) == ['AAA', 'BBB', 'CCC']


def test_before_the_first_game_the_list_stands_and_now_is_null(root):
    (root / 'data_cache' / 'player_games_2020.csv').unlink()
    assert bg.main([]) == 0
    d = read(root)
    assert d['now'] is None and d['seasons'] == [2016, 2018] and len(d['teams']) == 9


def test_a_second_run_rewrites_nothing_and_the_bytes_are_the_same(root, capsys):
    assert bg.main([]) == 0
    before, written = path(root).read_bytes(), path(root).stat().st_mtime_ns
    capsys.readouterr()
    assert bg.main([]) == 0 and path(root).stat().st_mtime_ns == written
    assert 'unchanged' in capsys.readouterr().out
    path(root).unlink()
    assert bg.main([]) == 0 and path(root).read_bytes() == before


def test_it_writes_one_file_and_removes_nothing(root):
    put(root / 'docs' / 'data' / 'other.json', {})
    assert bg.main([]) == 0
    assert sorted(os.listdir(root / 'docs' / 'data')) == ['greatest_teams.json', 'other.json']


@pytest.mark.parametrize('broken', ['player_games_2018.csv', 'coaches_2018.json'])
def test_a_completed_season_without_data_is_an_error(root, capsys, broken):
    assert bg.main([]) == 0
    before = path(root).read_bytes()
    (root / 'data_cache' / broken).unlink()
    assert bg.main([]) == 1 and path(root).read_bytes() == before
    err = capsys.readouterr().err
    assert '2018' in err and 'nothing written' in err


@pytest.mark.parametrize('games', [None, 6])
def test_lost_box_scores_of_the_current_season_keep_the_old_file(root, capsys, games):
    schedule(root, 18)
    assert bg.main([]) == 0
    before = path(root).read_bytes()
    lost = root / 'data_cache' / 'player_games_2020.csv'
    lost.unlink() if games is None else write(root, 2020, current(1))
    assert bg.main([]) == 0 and path(root).read_bytes() == before
    assert f'WARNING 2020: box scores of {games or 0} games' in capsys.readouterr().out


def test_an_unreadable_current_season_keeps_the_old_file(root, capsys):
    assert bg.main([]) == 0
    before = path(root).read_bytes()
    (root / 'data_cache' / 'player_games_2020.csv').write_text('')
    assert bg.main([]) == 0 and path(root).read_bytes() == before
    assert '2020' in capsys.readouterr().err


def test_missing_standings_only_warn(root, capsys):
    (root / 'data_cache' / 'final_standings.json').unlink()
    (root / 'standings_2020.json').unlink()
    assert bg.main([]) == 0 and len(read(root)['teams']) == 9
    text = capsys.readouterr().out
    assert 'final_standings.json' in text and 'standings_2020.json' in text


# ── the committed file ──

def load(*p):
    with open(os.path.join(DATA, *p), encoding='utf-8') as f:
        return json.load(f)


@pytest.fixture(scope='module')
def built():
    return load('greatest_teams.json')


def completed(d):
    return [r for r in d['teams'] if r['s'] in COMPLETED_SEASONS]


def test_the_committed_file_is_small_and_in_order(built):
    teams = built['teams']
    rows = len(teams) + len((built['now'] or {}).get('teams', []))
    assert os.path.getsize(os.path.join(DATA, 'greatest_teams.json')) < 110 * rows   # about 90 bytes a row
    assert 12.5 < built['sd'] < 16                             # strength gap points, not margin points
    assert [r['a'] for r in teams] == list(range(1, len(teams) + 1)) and sorted(r['b'] for r in teams) == [r['a'] for r in teams]
    assert [r['sc'] for r in teams] == sorted((r['sc'] for r in teams), reverse=True)


def test_every_rated_team_season_of_the_club_pages_is_in(built):
    rated = {(c['c'], row['season']) for c in load('clubs', 'index.json')['clubs']
             for row in load('clubs', f"{c['c']}.json")['seasons']
             if row['rating'] is not None and row['season'] in COMPLETED_SEASONS}
    assert {(r['t'], r['s']) for r in completed(built)} == rated


def test_record_finish_rank_and_strength_equal_the_club_pages(built):
    pages = {(r['t'], r['s']): load('clubs', r['t'], f"{r['s']}.json")['row'] for r in completed(built)}
    ratings = {}
    for (t, s), row in pages.items():
        ratings.setdefault(s, {})[t] = row['rating']
    for r in completed(built):
        row = pages[r['t'], r['s']]
        assert (r['w'], r['l'], r['f'], r['r'], r['n']) == tuple(row[k] for k in ('w', 'l', 'finish', 'rank', 'teams')), r
        others = sorted((v for t, v in ratings[r['s']].items() if t != r['t']), reverse=True)[:7]
        assert r['st'] == pytest.approx(row['rating'] - sum(others) / len(others), abs=0.02), r


def test_the_list_the_design_was_approved_with(built):
    teams = [r for r in built['teams'] if r['s'] <= 2025]
    place = {(r['t'], r['s']): i for i, r in enumerate(teams, 1)}
    top = [('BAR', 2009, 8.8, 12.8), ('MAD', 2013, 8.7, 10.7), ('MAD', 2014, 6.4, 10.4), ('CSK', 2007, 6.2, 10.2),
           ('OLY', 2025, 4.7, 8.7), ('CSK', 2015, 4.1, 8.1), ('IST', 2020, 3.8, 7.8), ('BAR', 2008, 6.7, 7.7),
           ('CSK', 2011, 5.6, 7.6), ('PAN', 2010, 3.2, 7.2)]
    assert [(r['t'], r['s']) for r in teams[:10]] == [(t, s) for t, s, _, _ in top]
    for r, (_, _, st, sc) in zip(teams, top):
        assert (r['st'], r['sc']) == (pytest.approx(st, abs=0.06), pytest.approx(sc, abs=0.06)), r
    assert (teams[0]['w'], teams[0]['l'], teams[0]['f']) == (20, 2, 'title')
    assert [place[k] for k in (('PAN', 2008), ('OLY', 2012), ('OLY', 2011), ('IST', 2019))] == [24, 39, 56, 23]
