import json
import os

import pandas as pd
import pytest

import build_assists as ba
from season_config import ALL_SEASONS, CURRENT_SEASON

ROOT = os.path.join(os.path.dirname(__file__), '..')
DATA = os.path.join(ROOT, 'docs', 'data', 'assists')
PBP_COLS = ['Gamecode', 'NUMBEROFPLAY', 'CODETEAM', 'PLAYER_ID', 'PLAYER', 'PLAYTYPE']
PLAYS = [('HOM', '1', '2FGM'), ('HOM', '2', 'AS'), ('AWY', '3', '3FGM')]


def _write(tmp_path, season, gcs=(1,)):
    rows = [(gc, i, team, f'P{p}', f'NAME, {p}', t) for gc in gcs for i, (team, p, t) in enumerate(PLAYS)]
    pd.DataFrame(rows, columns=PBP_COLS).to_csv(tmp_path / f'pbp_{season}.csv', index=False)
    pg = []
    for gc in gcs:
        for team, opp, home, pts, against in (('HOM', 'AWY', True, 2, 3), ('AWY', 'HOM', False, 3, 2)):
            row = {c: 0 for c in ba.coach_pages.USECOLS}
            row.update({'season': season, 'gamecode': gc, 'date': f'{season}-10-{gc:02d}', 'phase': 'RS',
                        'team': team, 'opp': opp, 'home': home, 'won': pts > against, 'team_pts': pts,
                        'opp_pts': against, 'starter': True, 'minutes': 200.0, 'player_id': '1', 'player_name': 'NAME, 1'})
            pg.append(row)
    pd.DataFrame(pg).to_csv(tmp_path / f'player_games_{season}.csv', index=False)


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Three seasons of one game each, the last one current."""
    monkeypatch.setattr(ba, 'ALL_SEASONS', [2013, 2014, 2015])
    monkeypatch.setattr(ba, 'CURRENT_SEASON', 2015)
    monkeypatch.setattr(ba, 'pbp_source', lambda s: str(tmp_path / f'pbp_{s}.csv'))
    monkeypatch.setattr(ba, 'shot_spots', lambda *a: {(1, 0, '1'): ('rim', 1.5)})
    monkeypatch.setattr(ba.build_shot_quality, 'stored_constants', lambda d: {'k': 25})
    for s in (2013, 2014, 2015):
        _write(tmp_path, s)
    return tmp_path


def run(world, *args):
    return ba.main(['--out', str(world / 'out'), '--cache-dir', str(world), '--jobs', '1', *args])


def read(world, name):
    return json.loads((world / 'out' / name).read_text(encoding='utf-8'))


def files(world):
    return {n: (world / 'out' / n).read_bytes() for n in os.listdir(world / 'out')}


def test_all_writes_every_season_and_the_index(world):
    assert run(world, '--all') == 0
    assert sorted(os.listdir(world / 'out')) == ['2013.json', '2014.json', '2015.json', 'index.json']
    s = read(world, '2014.json')
    assert list(s) == ['season', 'min', 'league', 'names', 'teams', 'players']
    assert s['teams']['HOM']['pairs'] == [['2', '1', 1, 0, 0, 0, 0, 0]] and s['min'] == 60
    assert read(world, '2015.json')['min'] == 20                              # still being played
    index = read(world, 'index.json')
    assert index['season'] == 2015 and index['open'] is True and index['seasons'] == [2013, 2014, 2015]


def test_a_second_run_changes_nothing(world):
    run(world, '--all')
    before = {n: ((world / 'out' / n).read_bytes(), os.stat(world / 'out' / n).st_mtime_ns)
              for n in os.listdir(world / 'out')}
    assert run(world, '--all') == 0 and run(world) == 0
    assert before == {n: ((world / 'out' / n).read_bytes(), os.stat(world / 'out' / n).st_mtime_ns) for n in before}


def test_the_default_run_writes_the_current_season_and_the_index_only(world):
    run(world, '--all')
    (world / 'out' / '2013.json').write_bytes((world / 'out' / '2013.json').read_bytes() + b'\n')
    old = files(world)
    _write(world, 2015, gcs=(1, 2))
    assert run(world) == 0
    assert files(world)['2013.json'] == old['2013.json'] and files(world)['2014.json'] == old['2014.json']
    assert read(world, '2015.json')['teams']['HOM']['players'] == {'1': 2, '2': 2}


@pytest.mark.parametrize('break_it, said', [
    ('no pbp', 'no play-by-play'), ('no box scores', 'no box scores'), ('no shots', 'no shot file'),
    ('no constants', 'no shot constants'), ('no column', 'lacks CODETEAM'), ('no basket', 'no basket'),
    ('unforeseen', 'RuntimeError: boom')])
def test_current_season_trouble_keeps_the_old_files(world, capsys, monkeypatch, break_it, said):
    run(world, '--all')
    before = files(world)
    if break_it == 'no pbp':
        os.remove(world / 'pbp_2015.csv')
    elif break_it == 'no box scores':
        os.remove(world / 'player_games_2015.csv')
    elif break_it == 'no shots':
        monkeypatch.setattr(ba, 'shot_spots', lambda *a: None)
    elif break_it == 'no constants':
        monkeypatch.setattr(ba.build_shot_quality, 'stored_constants', lambda d: None)
    elif break_it == 'no column':
        pd.read_csv(world / 'pbp_2015.csv').drop(columns='CODETEAM').to_csv(world / 'pbp_2015.csv', index=False)
    elif break_it == 'no basket':
        pd.read_csv(world / 'pbp_2015.csv').iloc[:0].to_csv(world / 'pbp_2015.csv', index=False)
    else:
        def boom(*a):
            raise RuntimeError('boom')
        monkeypatch.setattr(ba.assists, 'season_file', boom)
    assert run(world) == 0
    out = capsys.readouterr().out
    assert said in out and 'old files kept' in out
    assert files(world) == before


@pytest.mark.parametrize('break_it, said', [
    ('no pbp', 'no play-by-play'), ('no box scores', 'no box scores'), ('no shots', 'no shot file')])
def test_a_completed_season_without_its_sources_writes_nothing(world, capsys, monkeypatch, break_it, said):
    if break_it == 'no pbp':
        os.remove(world / 'pbp_2013.csv')
    elif break_it == 'no box scores':
        os.remove(world / 'player_games_2013.csv')
    else:
        monkeypatch.setattr(ba, 'shot_spots', lambda season, *a: None if season == 2013 else {})
    assert run(world, '--all') == 1
    assert not (world / 'out').exists()
    err = capsys.readouterr().err
    assert '2013' in err and said in err


def test_between_the_rollover_and_the_first_game_the_latest_file_is_shown_as_over(world, monkeypatch):
    run(world, '--all')
    old = (world / 'out' / '2015.json').read_bytes()
    monkeypatch.setattr(ba, 'ALL_SEASONS', [2013, 2014, 2015, 2016])
    monkeypatch.setattr(ba, 'CURRENT_SEASON', 2016)
    assert run(world) == 0
    index = read(world, 'index.json')
    assert index['season'] == 2015 and index['open'] is False
    assert (world / 'out' / '2015.json').read_bytes() == old and not (world / 'out' / '2016.json').exists()


def test_without_any_file_there_is_no_index(world):
    os.remove(world / 'pbp_2015.csv')
    assert run(world) == 0
    assert not (world / 'out').exists()


def test_shot_spots_splits_the_threes(tmp_path):
    shots = [('1', 'P1', '2FGM', 0, 50), ('2', 'P1', '3FGM', 680, 0), ('3', 'P1', '3FGM', 0, 700),
             ('4', 'P1', '2FGM', 300, 300), ('5', 'P1', '3FGA', 0, 700)]
    (tmp_path / 'data').mkdir()
    pd.DataFrame([(1, 'OLY', p, t, x, y, n, 'N') for n, p, t, x, y in shots],
                 columns=['Gamecode', 'TEAM', 'ID_PLAYER', 'ID_ACTION', 'COORD_X', 'COORD_Y', 'NUM_ANOT', 'PLAYER']
                 ).to_csv(tmp_path / 'data' / 'shot_data_2025_2025.csv', index=False)
    _write(tmp_path, 2025)
    got = ba.shot_spots(2025, str(tmp_path), '.', {'k': 25, 'pooled_rates': [[2, 'middle', 1, 10, 5]]})
    assert {k: v[0] for k, v in got.items()} == {(1, 1, '1'): 'rim', (1, 2, '1'): 'corner', (1, 3, '1'): 'above',
                                                (1, 4, '1'): 'mid'}
    assert all(v[1] > 0 for k, v in got.items() if k[1] in (1, 2))
    assert ba.shot_spots(2024, str(tmp_path), '.', {'k': 25, 'pooled_rates': []}) is None


# ── The committed data ───────────────────────────────────────────────────────

def _load(name):
    with open(os.path.join(DATA, f'{name}.json'), encoding='utf-8') as f:
        return json.load(f)


def test_every_season_has_a_file_and_its_numbers_hang_together():
    index = _load('index')
    expected = [s for s in ALL_SEASONS if s < CURRENT_SEASON or os.path.exists(os.path.join(DATA, f'{s}.json'))]
    assert index['seasons'] == expected and index['season'] == expected[-1]
    for s in expected:
        f = _load(s)
        assert f['season'] == s
        zones = [0] * 5
        totals = {}
        for team in f['teams'].values():
            mine = [sum(p[2 + i] for p in team['pairs']) for i in range(5)]
            assert mine == team['zones']
            zones = [a + b for a, b in zip(zones, mine)]
            for p in team['pairs']:
                assert p[0] != p[1] and {p[0], p[1]} <= set(team['players']) and p[0] in f['names']
                totals[p[0]] = totals.get(p[0], 0) + sum(p[2:7])
        assert zones == f['league']['assisted']
        assert {p for p, n in totals.items() if n >= f['min']} == set(f['players'])
        assert all(sum(v['zones']) == totals[p] for p, v in f['players'].items())
