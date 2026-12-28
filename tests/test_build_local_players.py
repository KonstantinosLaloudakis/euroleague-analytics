import json
import os

import pandas as pd
import pytest

import build_local_players as bl
import origins
import player_games
from season_config import COMPLETED_SEASONS
from tests.test_build_clubs import coach_file, put, round_robin, schedule, write
from tests.test_build_greatest_teams import current, final_four

ROOT = os.path.join(os.path.dirname(__file__), '..')
DATA = os.path.join(ROOT, 'docs', 'data')

# the two players of each club (`side`): the first is born in the club's country, the second is not
PEOPLE = {f'{t}{i}': {'name': f'{t}, P{i}', 'birth': ('LTU', 'USA')[i], 'nat': ('LTU', 'USA')[i]}
          for t in ('AAA', 'BBB', 'CCC') for i in (0, 1)}


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(bl, 'ALL_SEASONS', [2016, 2018, 2020])
    monkeypatch.setattr(bl, 'CURRENT_SEASON', 2020)
    for club in ('AAA', 'BBB', 'CCC'):
        monkeypatch.setitem(origins.CLUBS, club, {'LTU'})
    (tmp_path / 'data_cache').mkdir()
    (tmp_path / 'docs' / 'data').mkdir(parents=True)
    for s in (2016, 2018):
        write(tmp_path, s, round_robin(s) + final_four(s, 7))
        coach_file(tmp_path, s, 9)
    write(tmp_path, 2020, current())
    coach_file(tmp_path, 2020, 18)
    put(tmp_path / 'data_cache' / 'origins.json', PEOPLE)
    return tmp_path


def out(root):
    return root / 'docs' / 'data' / 'local_players'


def read(root, name='index'):
    return json.loads((out(root) / f'{name}.json').read_text(encoding='utf-8'))


def snapshot(root):
    return {f.name: (f.read_bytes(), f.stat().st_mtime_ns) for f in out(root).iterdir()}


def test_the_files(root, capsys):
    assert bl.main([]) == 0
    assert sorted(os.listdir(out(root))) == ['2016.json', '2018.json', '2020.json', 'index.json']
    d = read(root)
    assert list(d) == ['seasons', 'open', 'steady', 'trend', 'clubs', 'origins', 'countries', 'unknown']
    assert d['seasons'] == [2016, 2018, 2020] and d['open'] == 2020 and d['steady'] == ['AAA', 'BBB', 'CCC']
    assert [list(r) for r in d['trend']] == [['s', 'b', 'n', 'p', 'st']] * 3
    assert list(d['clubs'][0]) == ['s', 't', 'b', 'n', 'p', 'k', 'of', 'f']
    assert [c['f'] for c in d['clubs'] if c['s'] == 2016 and c['t'] == 'AAA'] == ['title']     # all games, as the clubs have them
    assert d['countries'] == {'LTU': 'Lithuania', 'USA': 'USA'} and d['unknown'] == []
    season = read(root, 2018)
    assert list(season) == ['season', 'clubs'] and season['season'] == 2018
    assert list(season['clubs']['AAA'][0]) == ['p', 'n', 'm', 'pts', 's', 'b', 'c', 'l']
    assert [p['p'] for p in season['clubs']['AAA']] == ['AAA0']
    assert capsys.readouterr().out.startswith('3 seasons')


def test_a_second_run_changes_no_bytes(root, capsys):
    assert bl.main([]) == 0
    before = snapshot(root)
    capsys.readouterr()
    assert bl.main([]) == 0 and snapshot(root) == before
    assert '0 files changed' in capsys.readouterr().out


def test_no_open_season_once_there_is_a_champion(root):
    write(root, 2020, current() + final_four(2020, 19))
    coach_file(root, 2020, 21)
    assert bl.main([]) == 0 and read(root)['open'] is None


def test_no_open_season_before_the_first_game(root):
    (root / 'data_cache' / 'player_games_2020.csv').unlink()
    assert bl.main([]) == 0
    d = read(root)
    assert d['open'] is None and d['seasons'] == [2016, 2018] and not (out(root) / '2020.json').exists()


@pytest.mark.parametrize('lost', ['player_games_2018.csv', 'coaches_2018.json'])
def test_a_completed_season_without_box_scores_or_coaches_writes_nothing(root, capsys, lost):
    (root / 'data_cache' / lost).unlink()
    assert bl.main([]) == 1 and not out(root).exists()
    err = capsys.readouterr().err
    assert '2018' in err and 'nothing written' in err


def keeps_the_old_files(root, spoil):
    """A run after spoil() exits 0 and leaves the files of a good run."""
    assert bl.main([]) == 0
    before = snapshot(root)
    spoil()
    assert bl.main([]) == 0 and snapshot(root) == before


@pytest.mark.parametrize('content', [None, ''])
def test_trouble_with_the_current_season_keeps_the_old_files(root, content):
    schedule(root, 18)
    lost = root / 'data_cache' / 'player_games_2020.csv'
    keeps_the_old_files(root, lambda: lost.unlink() if content is None else lost.write_text(content))


def test_box_scores_behind_the_schedule_keep_the_old_files(root):
    keeps_the_old_files(root, lambda: schedule(root, 40))


def newcomers(n):
    """The current season with a player the league does not list yet, in `n` of its 72 box score rows."""
    rows = current()
    for r in [r for r in rows if r['player_id'] == 'AAA0'][:n]:
        r['player_id'] = 'NEW'
    return rows


def test_too_many_unknown_minutes_in_the_current_season_keep_the_old_files(root, capsys):
    keeps_the_old_files(root, lambda: write(root, 2020, newcomers(4)))       # 4 of 72 rows: 94.4% known
    assert 'birth country known for 94.4%' in capsys.readouterr().err


def test_a_few_unknown_minutes_are_listed_not_counted_as_born_elsewhere(root):
    write(root, 2020, newcomers(1))
    assert bl.main([]) == 0
    d = read(root)
    assert [(u['p'], u['s'], u['t'], u['m']) for u in d['unknown']] == [('NEW', 2020, 'AAA', 100)]
    assert [c['b'] for c in d['clubs'] if c['s'] == 2020 and c['t'] == 'AAA'] == [.478]      # 11 of 23 known rows


def completed_with_newcomers(n):
    """2018 with a player the league does not list, in `n` of its box score rows."""
    rows = round_robin(2018) + final_four(2018, 7)
    for r in [r for r in rows if r['player_id'] == 'AAA0'][:n]:
        r['player_id'] = 'NEW'
    return rows


def test_a_few_unknown_minutes_in_a_completed_season_do_not_stop_the_build(root):
    write(root, 2018, completed_with_newcomers(1))
    assert bl.main([]) == 0 and [u['s'] for u in read(root)['unknown']] == [2018]


def test_too_many_unknown_minutes_in_a_completed_season_are_an_error(root, capsys):
    """A lost origins.json would be refilled with this season's players only."""
    assert bl.main([]) == 0
    before = snapshot(root)
    capsys.readouterr()
    put(root / 'data_cache' / 'origins.json', {k: v for k, v in PEOPLE.items() if k != 'AAA1'})
    write(root, 2020, [{**r, 'player_id': r['player_id'].replace('AAA1', 'AAA0')} for r in current()])
    assert bl.main([]) == 1 and snapshot(root) == before
    err = capsys.readouterr().err
    assert '2016: birth country known' in err and '2018: birth country known' in err and 'nothing written' in err


def test_unknown_minutes_in_a_completed_and_the_current_season_are_an_error(root):
    put(root / 'data_cache' / 'origins.json', {})
    assert bl.main([]) == 1 and not out(root).exists()


@pytest.mark.parametrize('content', [None, '{', '[]'])
def test_an_unreadable_origins_file_keeps_the_old_files(root, capsys, content):
    path = root / 'data_cache' / 'origins.json'
    keeps_the_old_files(root, lambda: path.unlink() if content is None else path.write_text(content))
    assert 'origins.json' in capsys.readouterr().err


def test_a_new_club_without_a_country_in_the_current_season_keeps_the_old_files(root, capsys):
    rows = [{**r, 'team': r['team'].replace('CCC', 'NEW'), 'opp': r['opp'].replace('CCC', 'NEW')} for r in current()]
    keeps_the_old_files(root, lambda: write(root, 2020, rows))
    assert 'NEW' in capsys.readouterr().err


def test_a_club_without_a_country_in_a_completed_season_is_an_error(root, monkeypatch, capsys):
    monkeypatch.delitem(origins.CLUBS, 'CCC')
    assert bl.main([]) == 1 and not out(root).exists()
    assert 'CCC' in capsys.readouterr().err


# ── the committed files ──

def load(*p):
    with open(os.path.join(DATA, *p), encoding='utf-8') as f:
        return json.load(f)


def club(d, season, team):
    return next(c for c in d['clubs'] if (c['s'], c['t']) == (season, team))


def test_every_season_page_has_its_file():
    d = load('local_players', 'index.json')
    for row in load('season_pages', 'index.json')['seasons']:
        if row['season'] < d['seasons'][0]:
            continue        # seasons with box scores only
        s = load('local_players', f"{row['season']}.json")
        assert s['season'] == row['season'] and row['season'] in d['seasons']
        assert set(s['clubs']) == {c['t'] for c in d['clubs'] if c['s'] == row['season']}


def test_the_committed_index():
    d = load('local_players', 'index.json')
    assert club(d, 2010, 'ZAL')['b'] > .6
    assert all(c['b'] == 0 for c in d['clubs'] if c['t'] == 'DUB')
    assert any(c['t'] == 'DUB' for c in d['clubs'])


@pytest.mark.parametrize('season', [2010, COMPLETED_SEASONS[-1]])
def test_the_trend_is_the_sum_over_the_box_scores(season):
    people = origins.load(os.path.join(ROOT, 'data_cache', 'origins.json'))          # with the corrections in origins.py
    pg = pd.read_csv(os.path.join(ROOT, 'data_cache', f'player_games_{season}.csv'), dtype=player_games.DTYPES)
    local = total = 0.0
    for code, team, minutes in zip(pg['player_id'], pg['team'], pg['minutes']):
        born = people.get(code, (None, None))[0]
        if born and minutes > 0:
            total += minutes
            local += minutes if born in origins.CLUBS[team] else 0
    row = next(r for r in load('local_players', 'index.json')['trend'] if r['s'] == season)
    assert row['b'] == round(local / total, 3)
