"""build_teammate_shots.py on a tiny made-up world, and the committed files."""
import json
import os

import pandas as pd
import pytest

import build_shot_quality
import build_teammate_shots as bt
import shots_allowed
import teammate_shots
from season_config import ALL_SEASONS, CURRENT_SEASON

ROOT = os.path.join(os.path.dirname(__file__), '..')
DATA = os.path.join(ROOT, 'docs', 'data', 'teammate_shots.json')
ALLOWED = os.path.join(ROOT, 'docs', 'data', 'shots_allowed.json')

HOME = ['H1', 'H2', 'H3', 'H4', 'H5', 'H6']
AWAY = ['V1', 'V2', 'V3', 'V4', 'V5']


def _write(tmp_path, season, gcs=(1, 2), lineups=True, box=True, shots=True, unmatched=(), lost=0, shotless=(),
           decided=False, away=False):
    """Each game: H2 takes four twos, with H1 on court for two of them (a rim shot each) and H6 for the other two.
    Games of `unmatched` have no lineup rows, nor have the first `lost` shots; games of `shotless` are not in the shot
    file. `decided`: every game gets a fifth shot, 80 points ahead in the last quarter. `away`: V2 takes four twos too, H1
    on court for two of them."""
    plays, shot_rows, box_rows = [], [], []
    for gc in gcs:
        for n, on in enumerate((True, False, True, False) + ((False,) if decided else ())):
            five = ['H1' if on else 'H6', 'H2', 'H3', 'H4', 'H5']
            if gc not in unmatched:
                plays.append({'Gamecode': gc, 'NUMBEROFPLAY': n, 'PLAYTYPE': '2FGM', 'PLAYER_ID': 'PH2',
                              'PLAYER': 'H2, A', 'CODETEAM': 'HOM', 'Lineup_HOM': str([f'{c}, A' for c in five]),
                              'Lineup_AWY': str([f'{c}, A' for c in AWAY]), 'POINTS_A': 2 * (n + 1), 'POINTS_B': 0,
                              'PERIOD': 4 if n == 4 else 1, 'MARKERTIME': f'0{9 - n}:00'})
                if n == 4:
                    plays[-1]['POINTS_A'] = 80
            shot_rows.append({'Gamecode': gc, 'NUM_ANOT': n, 'ID_ACTION': '2FGM', 'ID_PLAYER': 'PH2', 'TEAM': 'HOM',
                              'PLAYER': 'H2, A', 'COORD_X': 0 if on else 300, 'COORD_Y': 50 if on else 300})
        for n, on in enumerate((True, False, True, False) if away else ()):
            five = ['H1' if on else 'H6', 'H2', 'H3', 'H4', 'H5']
            if gc not in unmatched:
                plays.append({'Gamecode': gc, 'NUMBEROFPLAY': 10 + n, 'PLAYTYPE': '2FGM', 'PLAYER_ID': 'PV2',
                              'PLAYER': 'V2, A', 'CODETEAM': 'AWY', 'Lineup_HOM': str([f'{c}, A' for c in five]),
                              'Lineup_AWY': str([f'{c}, A' for c in AWAY]), 'POINTS_A': 8, 'POINTS_B': 2 * (n + 1),
                              'PERIOD': 2, 'MARKERTIME': f'0{9 - n}:00'})
            shot_rows.append({'Gamecode': gc, 'NUM_ANOT': 10 + n, 'ID_ACTION': '2FGM', 'ID_PLAYER': 'PV2',
                              'TEAM': 'AWY', 'PLAYER': 'V2, A', 'COORD_X': 0 if on else 300,
                              'COORD_Y': 50 if on else 300})
        for team, opp, home, players, pts in (('HOM', 'AWY', True, HOME, 8), ('AWY', 'HOM', False, AWAY, 0)):
            for c in players:
                row = {k: 0 for k in bt.BOX_COLUMNS}
                row.update({'season': season, 'gamecode': gc, 'date': f'{season}-10-{gc:02d}', 'phase': 'RS',
                            'team': team, 'opp': opp, 'home': home, 'won': home, 'team_pts': pts, 'opp_pts': 8 - pts,
                            'starter': True, 'minutes': 40.0, 'player_id': c, 'player_name': f'{c}, A'})
                box_rows.append(row)
    if lineups:
        pd.DataFrame(plays[lost:]).to_csv(tmp_path / f'pbp_lineups_{season}.csv', index=False)
    if box:
        pd.DataFrame(box_rows).to_csv(tmp_path / f'player_games_{season}.csv', index=False)
    if shots:
        (tmp_path / 'data').mkdir(exist_ok=True)
        pd.DataFrame([r for r in shot_rows if r['Gamecode'] not in shotless]).to_csv(tmp_path / 'data' / f'shot_data_{season}_{season}.csv', index=False)


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Three seasons of two games each, the last one current."""
    monkeypatch.setattr(bt, 'ALL_SEASONS', [2013, 2014, 2015])
    monkeypatch.setattr(bt, 'CURRENT_SEASON', 2015)
    monkeypatch.setattr(teammate_shots, 'MIN_SHOTS', 1)
    monkeypatch.setattr(teammate_shots, 'LISTED', 1)
    constants = {'k': 25, 'pooled_rates': [[2, 'middle', 2, 100, 60], [2, 'right', 14, 100, 40]]}
    monkeypatch.setattr(build_shot_quality, 'stored_constants', lambda *a: constants)
    for s in (2013, 2014, 2015):
        _write(tmp_path, s)
    return tmp_path


def run(world, *args):
    return bt.main(['--out', str(world / 'out.json'), '--cache-dir', str(world), '--root', str(world), '--jobs', '1',
                    *args])


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def total(world, s):
    return world / f'teammate_shots_{s}.json'


def allowed(world, s):
    return world / f'shots_allowed_{s}.json'


def snapshot(world):
    files = [world / 'out.json', world / 'shots_allowed.json']
    files += [f(world, s) for f in (total, allowed) for s in (2013, 2014, 2015)]
    return {f.name: (f.read_bytes(), os.stat(f).st_mtime_ns) for f in files if f.exists()}


def test_all_writes_the_totals_of_every_season_and_one_file(world):
    assert run(world, '--all') == 0
    season = read(total(world, 2013))
    assert season['season'] == 2013
    h1 = season['players']['H1']
    assert h1['name'] == 'H1, A' and h1['clubs']['HOM']['on'] == 4 and h1['clubs']['HOM']['off'] == 4
    out = read(world / 'out.json')
    assert list(out) == ['season', 'listed', 'min', 'marked', 'check', 'players']
    p = out['players']['H1']
    assert out['season'] == 2015 and p['on'] == 12 and p['off'] == 12
    assert p['rim'] == 100.0 and p['mid'] == -100.0 and p['three'] == 0.0 and p['d'] > 0
    assert out['check']['from'] == 2013 and out['check']['to'] == 2014      # 2015 is still being played


def test_lineups_can_be_elsewhere(world):
    (world / 'lu').mkdir()
    for s in (2013, 2014, 2015):
        os.replace(world / f'pbp_lineups_{s}.csv', world / 'lu' / f'pbp_lineups_{s}.csv')
    assert run(world, '--all', '--lineups', str(world / 'lu')) == 0
    assert read(world / 'out.json')['players']['H1']['on'] == 12


def test_the_default_run_needs_one_lineup_file_and_changes_nothing(world):
    run(world, '--all')
    before = snapshot(world)
    for s in (2013, 2014):
        os.remove(world / f'pbp_lineups_{s}.csv')                     # CI has none of the past seasons
        os.remove(world / 'data' / f'shot_data_{s}_{s}.csv')
    assert run(world) == 0
    assert snapshot(world) == before


def test_the_default_run_rewrites_the_current_season(world):
    run(world, '--all')
    old = read(total(world, 2013))
    _write(world, 2015, gcs=(1, 2, 3))
    _write(world, 2013, gcs=(1, 2, 3))                                # not read by the default run
    assert run(world) == 0
    assert read(total(world, 2015))['players']['H1']['clubs']['HOM']['on'] == 6
    assert read(total(world, 2013)) == old
    assert read(world / 'out.json')['players']['H1']['on'] == 14


@pytest.mark.parametrize('break_it, said', [
    ('no lineups', 'no lineup file'), ('no shots', 'no shot file or box scores'), ('no box', 'no shot file or box scores'),
    ('few matched', 'only 8 of 16 shots matched'), ('no constants', 'no shot constants'),
    ('no column', 'lacks NUMBEROFPLAY'), ('unforeseen', 'RuntimeError: boom'),
    ('unforeseen later', 'RuntimeError: boom')])
def test_current_season_trouble_keeps_the_old_files(world, capsys, monkeypatch, break_it, said):
    run(world, '--all')
    before = snapshot(world)
    _write(world, 2015, gcs=(1, 2, 3))                                # something new files would show
    if break_it == 'no lineups':
        os.remove(world / 'pbp_lineups_2015.csv')
    elif break_it == 'no shots':
        os.remove(world / 'data' / 'shot_data_2015_2015.csv')
    elif break_it == 'no box':
        os.remove(world / 'player_games_2015.csv')
    elif break_it == 'few matched':
        _write(world, 2015, gcs=(1, 2, 3, 4), unmatched=(3, 4))
    elif break_it == 'no constants':
        monkeypatch.setattr(build_shot_quality, 'stored_constants', lambda *a: None)
        for s in (2013, 2014):
            assert read(total(world, s))                              # past totals need no constants
    elif break_it == 'no column':
        pd.read_csv(world / 'pbp_lineups_2015.csv').drop(columns='NUMBEROFPLAY').to_csv(
            world / 'pbp_lineups_2015.csv', index=False)
    elif break_it == 'unforeseen':
        def boom(*a, **k):
            raise RuntimeError('boom')
        monkeypatch.setattr(bt.teammate_shots, 'match', boom)
    else:
        def boom(*a, **k):
            raise RuntimeError('boom')
        monkeypatch.setattr(bt.teammate_shots, 'payload', boom)
    assert run(world) == 0
    out = capsys.readouterr().out
    assert said in out and 'old files kept' in out
    assert snapshot(world) == before


def test_before_its_first_game_the_current_season_is_left_out(world, monkeypatch):
    run(world, '--all')
    monkeypatch.setattr(bt, 'ALL_SEASONS', [2013, 2014, 2015, 2016])
    monkeypatch.setattr(bt, 'CURRENT_SEASON', 2016)
    for args in ((), ('--all',)):
        assert run(world, *args) == 0
        assert read(world / 'out.json')['season'] == 2015
        assert not total(world, 2016).exists()


@pytest.mark.parametrize('args, break_it, said', [
    ((), 'no totals', 'no totals'), ((), 'broken totals', 'no totals'), (('--all',), 'no lineups', 'no lineup file'),
    (('--all',), 'no shots', 'no shot file or box scores'), (('--all',), 'unforeseen', 'RuntimeError: boom')])
def test_a_completed_season_without_its_sources_writes_nothing(world, capsys, monkeypatch, args, break_it, said):
    run(world, '--all')
    if break_it == 'no totals':
        os.remove(total(world, 2013))
    elif break_it == 'broken totals':
        total(world, 2013).write_text('{', encoding='utf-8')
    elif break_it == 'no lineups':
        os.remove(world / 'pbp_lineups_2013.csv')
    elif break_it == 'no shots':
        os.remove(world / 'data' / 'shot_data_2013_2013.csv')
    else:
        real = teammate_shots.match

        def boom(shots, lineups, *a, **k):
            if str(lineups.attrs.get('season')) == '2013':
                raise RuntimeError('boom')
            return real(shots, lineups, *a, **k)
        monkeypatch.setattr(bt.teammate_shots, 'match', boom)
    before = snapshot(world)
    _write(world, 2015, gcs=(1, 2, 3))
    assert run(world, *args) == 1
    err = capsys.readouterr().err
    assert '2013' in err and said in err
    assert snapshot(world) == before


def test_garbage_time_is_not_counted(world):
    for season in (2013, 2014, 2015):
        _write(world, season, decided=True)
    assert run(world, '--all') == 0
    h1 = read(total(world, 2013))['players']['H1']['clubs']['HOM']
    assert (h1['on'], h1['off']) == (4, 4)


@pytest.mark.parametrize('broken, kept', [({'lost': 20}, False), ({'lost': 21}, True),
                                          ({'shotless': range(1, 6)}, False), ({'shotless': range(1, 7)}, True)])
def test_the_current_season_needs_80_percent_of_its_shots_and_games(world, capsys, broken, kept):
    run(world, '--all')
    before = snapshot(world)
    _write(world, 2015, gcs=range(1, 26), **broken)            # 100 shots in 25 games
    assert run(world) == 0
    assert ('old files kept' in capsys.readouterr().out) is kept
    assert (snapshot(world) == before) is kept


def test_box_scores_without_lineups_or_totals_are_trouble_not_a_season_to_come(world, capsys, monkeypatch):
    run(world, '--all')
    before = snapshot(world)
    monkeypatch.setattr(bt, 'ALL_SEASONS', [2013, 2014, 2015, 2016])
    monkeypatch.setattr(bt, 'CURRENT_SEASON', 2016)
    _write(world, 2016, lineups=False, shots=False)
    assert run(world) == 0
    assert 'no lineup file' in capsys.readouterr().out and snapshot(world) == before


# ── Opponents' shots ──

@pytest.fixture
def both(world):
    for s in (2013, 2014, 2015):
        _write(world, s, away=True)
    return world


def test_all_writes_both_totals_and_both_files(both, capsys):
    assert run(both, '--all') == 0
    season = read(allowed(both, 2013))
    assert season['season'] == 2013
    h1 = season['players']['H1']
    assert h1['name'] == 'H1, A' and list(h1['clubs']['HOM']) == ['on', 'off', 'g', 'w', 'p', 'q', 'rim']
    assert (h1['clubs']['HOM']['on'], h1['clubs']['HOM']['off']) == (4, 4)
    out = read(both / 'shots_allowed.json')
    p = out['players']['H1']
    assert out['season'] == 2015 and (p['on'], p['off']) == (12, 12) and p['rim'][0] == 100.0 and p['q'][0] > 0
    assert out['check']['to'] == 2014
    mine = read(both / 'out.json')['players']['H1']
    assert (mine['on'], mine['off']) == (12, 12)                # the opponents' shots are not his teammates'
    said = capsys.readouterr().out
    assert 'out.json' in said and 'shots_allowed.json' in said and '8 file(s) changed' in said


@pytest.mark.parametrize('break_it', ['no lineups', 'few matched', 'unforeseen later'])
def test_current_season_trouble_keeps_all_four_files(both, capsys, monkeypatch, break_it):
    run(both, '--all')
    before = snapshot(both)
    assert {'out.json', 'shots_allowed.json', 'teammate_shots_2015.json', 'shots_allowed_2015.json'} <= set(before)
    _write(both, 2015, gcs=(1, 2, 3, 4), away=True, unmatched=(3, 4) if break_it == 'few matched' else ())
    if break_it == 'no lineups':
        os.remove(both / 'pbp_lineups_2015.csv')
    elif break_it == 'unforeseen later':
        def boom(*a, **k):
            raise RuntimeError('boom')
        monkeypatch.setattr(bt.shots_allowed, 'payload', boom)
    assert run(both) == 0
    assert 'old files kept' in capsys.readouterr().out
    assert snapshot(both) == before


@pytest.mark.parametrize('lose', [total, allowed])
def test_a_completed_season_without_allowed_totals_stops_the_run(both, capsys, lose):
    run(both, '--all')
    os.remove(lose(both, 2013))
    before = snapshot(both)
    _write(both, 2015, gcs=(1, 2, 3), away=True)
    assert run(both) == 1
    err = capsys.readouterr().err
    assert '2013' in err and lose(both, 2013).name in err
    assert snapshot(both) == before


# ── The committed data ──

def test_the_committed_files_hang_together():
    with open(DATA, encoding='utf-8') as f:
        out = json.load(f)
    assert out['season'] <= CURRENT_SEASON and out['listed'] == len(out['players']) > 0
    assert [m[1] for m in out['marked']] == sorted(m[1] for m in out['marked'])
    assert {m[0] for m in out['marked']} == {c for c, p in out['players'].items() if p.get('beyond')}
    for code, _, side in out['marked']:
        assert (out['players'][code]['d'] > 0) == (side == 1), code
    for code, p in out['players'].items():
        assert p['on'] >= out['min'] and p['off'] >= out['min'] and p['r'] > 0, code
        assert abs(p['rim'] + p['three'] + p['mid']) < 0.016, code
    check = out['check']
    assert 0 <= check['up'] <= check['marked'] <= check['listed']


def test_the_committed_file_is_what_the_committed_totals_give():
    with open(DATA, encoding='utf-8') as f:
        out = json.load(f)
    totals = bt.load_totals(ALL_SEASONS, os.path.join(ROOT, 'data_cache'))
    assert all(s in totals for s in ALL_SEASONS if s < CURRENT_SEASON)
    totals = {s: t for s, t in totals.items() if s <= out['season']}
    open_season = None if out['check']['to'] == out['season'] else out['season']
    assert teammate_shots.payload(totals, open_season) == out


def test_the_committed_allowed_file_is_what_its_totals_give():
    with open(ALLOWED, encoding='utf-8') as f:
        out = json.load(f)
    totals = bt.load_totals(ALL_SEASONS, os.path.join(ROOT, 'data_cache'), bt.allowed_path)
    assert all(s in totals for s in ALL_SEASONS if s < CURRENT_SEASON)
    totals = {s: t for s, t in totals.items() if s <= out['season']}
    open_season = None if out['check']['to'] == out['season'] else out['season']
    assert shots_allowed.payload(totals, open_season) == out


def test_the_workflow_commits_the_new_totals():
    with open(os.path.join(ROOT, '.github', 'workflows', 'refresh_data.yml'), encoding='utf-8') as f:
        adds = [line for line in f if line.lstrip().startswith('git add docs/data/')]
    assert len(adds) == 1 and 'data_cache/shots_allowed_*.json' in adds[0]
    with open(os.path.join(ROOT, 'refresh_all.py'), encoding='utf-8') as f:
        src = f.read()
    assert 'docs/data/shots_allowed.json' in src[src.index('PHASE 5: GIT AUTOMATION'):]
