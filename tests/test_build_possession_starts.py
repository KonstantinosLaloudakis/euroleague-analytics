import json
import os

import pandas as pd
import pytest

import build_possession_starts as bps
import clubs
from player_games import DTYPES
from season_config import ALL_SEASONS, CURRENT_SEASON

MAX_SHORT = 4      # team-seasons of a finished season with a game without play-by-play (two such games)
ROOT = os.path.join(os.path.dirname(__file__), '..')
DATA = os.path.join(ROOT, 'docs', 'data', 'possession_starts')
PBP_COLS = ['Gamecode', 'NUMBEROFPLAY', 'CODETEAM', 'PLAYTYPE', 'MARKERTIME', 'POINTS_A', 'POINTS_B', 'PERIOD',
            'MINUTE', 'PLAYER_ID']
# home makes two, away misses a three, home rebounds and makes two
PLAYS = [('HOM', '2FGM', '09:30', 2, 0), ('AWY', '3FGA', '09:10', 2, 0), ('HOM', 'D', '09:08', 2, 0),
         ('HOM', '2FGM', '09:03', 4, 0)]


SLOW = PLAYS[:3] + [('HOM', '2FGM', '08:50', 4, 0)]   # the shot after the rebound takes 18 seconds


def _write(tmp_path, season, gcs=(1,), box=True, slow=()):
    rows = [(gc, i, team, ptype, clock, a, b, 1, 1, f'P{i}') for gc in gcs
            for i, (team, ptype, clock, a, b) in enumerate(SLOW if gc in slow else PLAYS)]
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
    monkeypatch.setattr(bps, 'shot_values', lambda *a: {gc: {(1, '3FGA', '1'): (0.9, 'three')} for gc in (1, 2, 3)})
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
    assert s['misses']['three'] == {'n': 1, 'pts': 2, 'quick': 1.0, 'timed': 1}
    assert s['teams']['HOM']['margin']['rebound'] == [2, 0]
    index = read(world, 'index.json')
    assert list(index) == ['starts', 'season', 'open', 'seasons', 'all', 'stability', 'gap']
    assert index['season'] == 2015 and index['open'] is True
    assert [r['s'] for r in index['seasons']] == [2013, 2014, 2015]
    assert index['all']['through'] == 2014 and index['all']['league']['rebound']['sec'] == 5    # 2015 is open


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
    index['all']['through'] = 2013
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
    assert new['all']['through'] == 2013 and new['all']['league']['rebound']['sec'] == 99
    assert new['all']['misses']['three'] == {'n': 4, 'pts': 8, 'quick': 1.0}    # never kept: summed every run
    assert new['seasons'][-1]['league']['rebound'] == [2, 4] and new['all']['games'] == 4


def test_a_default_run_after_new_games_moves_the_share_with_the_counts(world):
    run(world, '--all')
    assert read(world, 'index.json')['all']['misses']['three'] == {'n': 3, 'pts': 6, 'quick': 1.0}
    _write(world, 2015, gcs=(1, 2), slow=(2,))
    assert run(world) == 0
    index = read(world, 'index.json')
    assert index['seasons'][-1]['misses']['three'] == [2, 4, 1, 2]
    assert index['all']['misses']['three'] == {'n': 4, 'pts': 8, 'quick': 0.75}


def test_a_mid_season_all_does_not_move_the_fixed_numbers(world):
    run(world, '--all')
    before = read(world, 'index.json')
    _write(world, 2015, gcs=(1, 2, 3), slow=(2, 3))       # most of the open season's shots are now slow
    assert run(world, '--all') == 0
    after = read(world, 'index.json')
    assert after['all']['through'] == before['all']['through'] == 2014
    assert [v['sec'] for v in after['all']['league'].values()] == [v['sec'] for v in before['all']['league'].values()]
    assert after['stability'] == before['stability'] and after['gap'] == before['gap']
    assert after['all']['misses']['three']['quick'] == 0.6


@pytest.mark.parametrize('break_it, said', [
    ('no file', 'no play-by-play'), ('no box scores', 'no box scores'), ('no usable game', 'no usable game'),
    ('no Gamecode', 'lacks Gamecode'), ('no CODETEAM', 'lacks CODETEAM'), ('no NUMBEROFPLAY', 'lacks NUMBEROFPLAY')])
def test_current_season_trouble_keeps_the_old_files(world, capsys, break_it, said):
    run(world, '--all')
    before = {n: (world / 'out' / n).read_bytes() for n in os.listdir(world / 'out')}
    if break_it == 'no file':
        os.remove(world / 'pbp_2015.csv')
    elif break_it == 'no box scores':
        os.remove(world / 'player_games_2015.csv')
    elif break_it == 'no usable game':       # play-by-play of a game the box scores don't have
        _write(world, 2015, gcs=(9,), box=False)
    else:
        path = world / 'pbp_2015.csv'
        pd.read_csv(path).drop(columns=break_it.split()[1]).to_csv(path, index=False)
    assert run(world) == 0
    out = capsys.readouterr().out
    assert said in out and 'old files kept' in out
    assert before == {n: (world / 'out' / n).read_bytes() for n in os.listdir(world / 'out')}
    assert run(world, '--all') == 0
    assert read(world, '2015.json') == json.loads(before['2015.json'])
    assert read(world, 'index.json')['season'] == 2015


def test_between_the_rollover_and_the_first_game_the_latest_file_is_shown_as_over(world):
    os.remove(world / 'pbp_2015.csv')
    assert run(world, '--all') == 0
    index = read(world, 'index.json')
    assert index['season'] == 2014 and index['open'] is False


def test_after_the_rollover_a_default_run_says_the_season_is_over(world, monkeypatch):
    run(world, '--all')
    before = read(world, 'index.json')
    old = (world / 'out' / '2015.json').read_bytes()
    monkeypatch.setattr(bps, 'ALL_SEASONS', [2013, 2014, 2015, 2016])
    monkeypatch.setattr(bps, 'CURRENT_SEASON', 2016)
    assert before['open'] is True and run(world) == 0
    assert read(world, 'index.json') == dict(before, open=False)
    assert (world / 'out' / '2015.json').read_bytes() == old


def test_without_any_file_there_is_no_index(world):
    os.remove(world / 'pbp_2015.csv')
    assert run(world) == 0
    assert not (world / 'out').exists()


def test_a_completed_season_without_a_column_stops_all(world, capsys):
    path = world / 'pbp_2013.csv'
    pd.read_csv(path).drop(columns='PLAYER_ID').to_csv(path, index=False)
    assert run(world, '--all') == 1
    assert not (world / 'out').exists()
    assert 'lacks PLAYER_ID' in capsys.readouterr().err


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
    team = read(world, '2015.json')['teams']['HOM']
    assert team['margin']['rebound'] == [0, 0] and team['g'] == 0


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
        real = games.groupby('team')[['team_pts', 'opp_pts']].sum()
        played = games['team'].value_counts().to_dict()
        teams = _load(s)['teams']
        # A team whose page has other games than its box scores: a game left out of the margin (no play-by-play, or possessions that do not add up), or, in the season
        # being played, box scores a round ahead of the committed page.
        short = {t for t in set(teams) | set(played) if teams.get(t, {}).get('g') != played.get(t)}
        if s != CURRENT_SEASON:
            assert len(short) <= MAX_SHORT and sorted(teams) == sorted(played), (s, sorted(short))
        for team, row in teams.items():
            if team in short:
                continue
            parts = row['margin'].values()
            assert [sum(v[0] for v in parts), sum(v[1] for v in parts)] == [
                real.at[team, 'team_pts'], real.at[team, 'opp_pts']], (s, team)


def test_after_timeouts_is_what_the_timeouts_page_counts():
    for s in _seasons():
        if s in clubs.VOID or s == CURRENT_SEASON:     # that page keeps annulled games, and games whose box score is late
            continue
        ato = _load(s, os.path.join(ROOT, 'docs', 'data', 'timeouts'))['ato']['ato']
        mine = _load(s)['league']['timeout']
        assert [mine['n'], mine['pts']] == ato, s
