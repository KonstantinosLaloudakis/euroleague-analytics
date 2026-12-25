import json
import os

import pandas as pd
import pytest

import build_possession_starts as bps
import clubs
import team_totals
from player_games import DTYPES
from season_config import ALL_SEASONS, CURRENT_SEASON

NO_PBP = {2012: {207}, 2018: {21}}      # games the league has a box score of but no play-by-play
ROOT = os.path.join(os.path.dirname(__file__), '..')
DATA = os.path.join(ROOT, 'docs', 'data', 'possession_starts')
PBP_COLS = ['Gamecode', 'NUMBEROFPLAY', 'CODETEAM', 'PLAYTYPE', 'MARKERTIME', 'POINTS_A', 'POINTS_B', 'PERIOD',
            'MINUTE', 'PLAYER_ID']
# home makes two, away misses a three, home rebounds and makes two
PLAYS = [('HOM', '2FGM', '09:30', 2, 0), ('AWY', '3FGA', '09:10', 2, 0), ('HOM', 'D', '09:08', 2, 0),
         ('HOM', '2FGM', '09:03', 4, 0)]


def _write(tmp_path, season, gcs=(1,), box=True):
    rows = [(gc, i, team, ptype, clock, a, b, 1, 1, f'P{i}') for gc in gcs
            for i, (team, ptype, clock, a, b) in enumerate(PLAYS)]
    pd.DataFrame(rows, columns=PBP_COLS).to_csv(tmp_path / f'pbp_{season}.csv', index=False)
    if box:
        pg = []
        for gc in gcs:
            for team, opp, home, pts, against in (('HOM', 'AWY', True, 4, 0), ('AWY', 'HOM', False, 0, 4)):
                row = {c: 0 for c in bps.coach_pages.USECOLS}
                row.update({'season': season, 'gamecode': gc, 'date': f'{season}-10-{gc:02d}', 'phase': 'RS',
                            'team': team, 'opp': opp, 'home': home, 'won': pts > against, 'team_pts': pts,
                            'opp_pts': against, 'starter': True, 'minutes': 200.0})
                pg.append(row)
        pd.DataFrame(pg).to_csv(tmp_path / f'player_games_{season}.csv', index=False)


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Three seasons of one game each, the last one current."""
    monkeypatch.setattr(bps, 'ALL_SEASONS', [2013, 2014, 2015])
    monkeypatch.setattr(bps, 'CURRENT_SEASON', 2015)
    monkeypatch.setattr(bps, 'pbp_source', lambda s: str(tmp_path / f'pbp_{s}.csv'))
    monkeypatch.setattr(bps.garbage_time, 'model_wp', lambda: None)
    monkeypatch.setattr(bps, 'shot_values', lambda *a: {gc: {(1, '3FGA', '1'): (0.9, 'three')} for gc in (1, 2)})
    monkeypatch.setattr(bps.build_shot_quality, 'stored_constants', lambda d: {'k': 25})
    for s in (2013, 2014, 2015):
        _write(tmp_path, s)
    return tmp_path


def run(world, *args):
    return bps.main(['--out', str(world / 'out'), '--cache-dir', str(world), '--jobs', '1', *args])


def read(world, name):
    return json.loads((world / 'out' / name).read_text(encoding='utf-8'))


def test_all_writes_every_season_and_the_index(world):
    assert run(world, '--all') == 0
    assert sorted(os.listdir(world / 'out')) == ['2013.json', '2014.json', '2015.json', 'index.json']
    s = read(world, '2014.json')
    assert list(s) == ['season', 'games', 'timed', 'league', 'second', 'misses', 'teams']
    assert s['season'] == 2014 and s['games'] == 1 and s['timed'] is True
    assert s['misses']['three'] == {'n': 1, 'pts': 2, 'quick': 1.0}
    assert s['teams']['HOM']['margin']['rebound'] == [2, 0]
    index = read(world, 'index.json')
    assert list(index) == ['starts', 'season', 'open', 'seasons', 'all', 'stability', 'gap']
    assert index['season'] == 2015 and index['open'] is True
    assert [r['s'] for r in index['seasons']] == [2013, 2014, 2015]
    assert index['all']['through'] == 2015 and index['all']['league']['rebound']['sec'] == 5


def test_a_second_run_changes_nothing(world):
    run(world, '--all')
    before = {n: ((world / 'out' / n).read_bytes(), os.stat(world / 'out' / n).st_mtime_ns)
              for n in os.listdir(world / 'out')}
    assert run(world, '--all') == 0 and run(world) == 0
    assert before == {n: ((world / 'out' / n).read_bytes(), os.stat(world / 'out' / n).st_mtime_ns) for n in before}


def test_default_run_rebuilds_the_current_season_and_keeps_the_fixed_numbers(world):
    run(world, '--all')
    index = read(world, 'index.json')
    index['gap'], index['stability'] = 9.9, {'often': {'steal': 0.5}, 'worth': {'steal': 0.1}}
    index['all']['through'] = 2014
    index['all']['league']['rebound']['sec'] = 99
    index['all']['misses']['three']['quick'] = 0.123
    (world / 'out' / 'index.json').write_text(json.dumps(index), encoding='utf-8')
    (world / 'out' / '2013.json').write_bytes((world / 'out' / '2013.json').read_bytes() + b'\n')
    old = (world / 'out' / '2013.json').read_bytes()
    _write(world, 2015, gcs=(1, 2))
    assert run(world) == 0
    assert (world / 'out' / '2013.json').read_bytes() == old
    new = read(world, 'index.json')
    assert new['gap'] == 9.9 and new['stability'] == index['stability']
    assert new['all']['through'] == 2014 and new['all']['league']['rebound']['sec'] == 99
    assert new['all']['misses']['three'] == {'n': 4, 'pts': 8, 'quick': 0.123}
    assert new['seasons'][-1]['league']['rebound'] == [2, 4] and new['all']['games'] == 4


@pytest.mark.parametrize('break_it', ['no file', 'no usable game'])
def test_current_season_trouble_keeps_the_old_files(world, capsys, break_it):
    run(world, '--all')
    before = {n: (world / 'out' / n).read_bytes() for n in os.listdir(world / 'out')}
    if break_it == 'no file':
        os.remove(world / 'pbp_2015.csv')
    else:
        os.remove(world / 'player_games_2015.csv')
    assert run(world) == 0
    assert 'old files kept' in capsys.readouterr().out
    assert before == {n: (world / 'out' / n).read_bytes() for n in os.listdir(world / 'out')}
    assert run(world, '--all') == 0
    assert read(world, '2015.json') == json.loads(before['2015.json'])
    assert read(world, 'index.json')['season'] == 2015


def test_between_the_rollover_and_the_first_game_the_latest_file_is_shown_as_over(world):
    os.remove(world / 'pbp_2015.csv')
    assert run(world, '--all') == 0
    index = read(world, 'index.json')
    assert index['season'] == 2014 and index['open'] is False


def test_a_completed_season_without_play_by_play_stops_all(world, capsys):
    os.remove(world / 'pbp_2013.csv')
    assert run(world, '--all') == 1
    assert not (world / 'out').exists() or not os.listdir(world / 'out')
    assert '2013' in capsys.readouterr().err


@pytest.mark.parametrize('missing', ['constants', 'shot file'])
def test_without_shots_there_is_no_value_and_a_warning(world, capsys, monkeypatch, missing):
    if missing == 'constants':
        monkeypatch.setattr(bps.build_shot_quality, 'stored_constants', lambda d: None)
    else:
        monkeypatch.setattr(bps, 'shot_values', lambda *a: None)
    assert run(world) == 0
    s = read(world, '2015.json')
    assert all(v['x'] is None for v in s['league'].values()) and list(s['misses']) == ['ft']
    assert 'WARNING' in capsys.readouterr().out


def test_a_game_that_does_not_add_up_is_named(world, capsys):
    pg = pd.read_csv(world / 'player_games_2015.csv')
    pg.loc[pg['team'] == 'HOM', 'team_pts'] = 5
    pg.to_csv(world / 'player_games_2015.csv', index=False)
    assert run(world) == 0
    assert 'game 1 ' in capsys.readouterr().out
    assert read(world, '2015.json')['teams']['HOM']['margin']['rebound'] == [0, 0]


# ── The committed data ───────────────────────────────────────────────────────

def _load(season, folder=DATA):
    with open(os.path.join(folder, f'{season}.json'), encoding='utf-8') as f:
        return json.load(f)


def _seasons():
    return [s for s in ALL_SEASONS if s < CURRENT_SEASON or os.path.exists(os.path.join(DATA, f'{s}.json'))]


def test_every_season_has_a_file():
    index = _load('index')
    assert [r['s'] for r in index['seasons']] == _seasons()
    for s in _seasons():
        assert _load(s)['season'] == s


def test_margins_are_the_real_point_differences():
    for s in _seasons():
        path = os.path.join(ROOT, 'data_cache', f'player_games_{s}.csv')
        games = pd.read_csv(path, dtype=DTYPES, usecols=['gamecode', 'team', 'opp', 'team_pts', 'opp_pts'])
        games = games.drop_duplicates(['gamecode', 'team'])
        games = games[[not clubs.is_void(s, t, o) for t, o in zip(games['team'], games['opp'])]]
        games = games[~games['gamecode'].isin(NO_PBP.get(s, set()))]
        # the current season's box scores can be a round ahead of the committed page
        scores = team_totals.scores(games)
        payload = _load(s)
        if s == CURRENT_SEASON and payload['games'] < len(scores):
            continue
        real = games.groupby('team')[['team_pts', 'opp_pts']].sum()
        for team, row in payload['teams'].items():
            parts = row['margin'].values()
            assert [sum(v[0] for v in parts), sum(v[1] for v in parts)] == [
                real.at[team, 'team_pts'], real.at[team, 'opp_pts']], (s, team)
        assert sorted(payload['teams']) == sorted(real.index)


def test_after_timeouts_is_what_the_timeouts_page_counts():
    for s in _seasons():
        if s in clubs.VOID:        # that page keeps the annulled games
            continue
        ato = _load(s, os.path.join(ROOT, 'docs', 'data', 'timeouts'))['ato']['ato']
        mine = _load(s)['league']['timeout']
        assert [mine['n'], mine['pts']] == ato, s
