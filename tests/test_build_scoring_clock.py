import json
import os

import pandas as pd
import pytest

import build_scoring_clock as bs
import scoring_clock
from season_config import CURRENT_SEASON

ROOT = os.path.join(os.path.dirname(__file__), '..')
DATA = os.path.join(ROOT, 'docs', 'data', 'scoring_clock.json')


def _write(tmp_path, season, gcs=(1,), rotations=True, pbp=None, boxes=None):
    """Games in which A scores 2 in the first block and B nothing; each plays the whole 40 minutes."""
    directory = tmp_path / 'rot' / str(season)
    if rotations:
        directory.mkdir(parents=True, exist_ok=True)
        for gc in gcs:
            players = [{'code': c, 'name': f'NAME, {c}', 'iv': [[0, 2400, 0]]} for c in 'AB']
            (directory / f'{gc}.json').write_text(json.dumps({'gc': gc, 'approx': False, 'players': players}))
    rows = [(gc, 'PA', '2FGM', 3, '07:00', 1, 2) for gc in (gcs if pbp is None else pbp)]
    pd.DataFrame(rows, columns=['Gamecode', 'PLAYER_ID', 'PLAYTYPE', 'MINUTE', 'MARKERTIME', 'PERIOD', 'POINTS_A']
                 ).to_csv(tmp_path / f'pbp_{season}.csv', index=False)
    pg = []
    for gc in (gcs if boxes is None else boxes):
        for c, team, opp, home, pts, against in (('A', 'HOM', 'AWY', True, 2, 0), ('B', 'AWY', 'HOM', False, 0, 2)):
            row = {k: 0 for k in bs.BOX_COLUMNS}
            row.update({'season': season, 'gamecode': gc, 'date': f'{season}-10-{gc:02d}', 'phase': 'RS',
                        'team': team, 'opp': opp, 'home': home, 'won': pts > against, 'team_pts': pts,
                        'opp_pts': against, 'starter': True, 'minutes': 40.0, 'player_id': c,
                        'player_name': f'NAME, {c}', 'ast': 1, 'reb': 2})
            pg.append(row)
    pd.DataFrame(pg).to_csv(tmp_path / f'player_games_{season}.csv', index=False)


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Three seasons of two games each, the last one current."""
    monkeypatch.setattr(bs, 'ALL_SEASONS', [2013, 2014, 2015])
    monkeypatch.setattr(bs, 'CURRENT_SEASON', 2015)
    monkeypatch.setattr(bs, 'pbp_source', lambda s: str(tmp_path / f'pbp_{s}.csv'))
    monkeypatch.setattr(scoring_clock, 'MIN_MINUTES', 0)
    monkeypatch.setattr(scoring_clock, 'MIN_POINTS', 0)
    for s in (2013, 2014, 2015):
        _write(tmp_path, s, gcs=(1, 2))
    return tmp_path


def run(world):
    return bs.main(['--out', str(world / 'out.json'), '--cache-dir', str(world), '--rotations', str(world / 'rot'),
                    '--jobs', '1'])


def read(world):
    return json.loads((world / 'out.json').read_text(encoding='utf-8'))


def test_writes_one_file_from_every_season(world):
    assert run(world) == 0
    out = read(world)
    assert list(out) == ['season', 'listed', 'marked', 'kept', 'check', 'players']
    assert out['season'] == 2015 and out['listed'] == 2
    assert out['players']['A']['g'] == 6 and out['players']['A']['p'][0] == 12
    assert out['check']['league']['all'][0] == 8.0          # completed seasons only, per 40 minutes


def test_a_second_run_changes_nothing(world):
    run(world)
    before = (world / 'out.json').read_bytes(), os.stat(world / 'out.json').st_mtime_ns
    assert run(world) == 0
    assert before == ((world / 'out.json').read_bytes(), os.stat(world / 'out.json').st_mtime_ns)


def test_a_game_in_only_one_source_counts_for_nobody(world):
    _write(world, 2013, gcs=(1, 2, 3), pbp=(1, 2))                    # court times without play-by-play
    _write(world, 2014, gcs=(1, 2), pbp=(1, 2, 3))                    # play-by-play without court times
    assert run(world) == 0
    a = read(world)['players']['A']
    assert a['g'] == 6 and a['p'][0] == 12 and a['m'][0] == 30.0      # game 3 of 2013 adds no minutes
    assert a['out'] == 1                                              # his box score has it


@pytest.mark.parametrize('break_it, said', [
    ('no pbp', 'no play-by-play'), ('no box scores', 'no box scores'), ('half pbp', 'play-by-play for only'),
    ('half box', 'box scores for only'), ('no column', 'lacks PERIOD'), ('empty pbp', 'no play-by-play'),
    ('unforeseen', 'RuntimeError: boom'), ('unforeseen later', 'RuntimeError: boom')])
def test_current_season_trouble_keeps_the_old_file(world, capsys, monkeypatch, break_it, said):
    run(world)
    before = (world / 'out.json').read_bytes()
    _write(world, 2013, gcs=(1,))                                     # something a new file would show
    if break_it == 'no pbp':
        os.remove(world / 'pbp_2015.csv')
    elif break_it == 'no box scores':
        os.remove(world / 'player_games_2015.csv')
    elif break_it == 'half pbp':
        _write(world, 2015, gcs=(1, 2), pbp=(1,))
    elif break_it == 'half box':
        _write(world, 2015, gcs=(1, 2), boxes=(1,))
    elif break_it == 'no column':
        pd.read_csv(world / 'pbp_2015.csv').drop(columns='PERIOD').to_csv(world / 'pbp_2015.csv', index=False)
    elif break_it == 'empty pbp':
        pd.read_csv(world / 'pbp_2015.csv').iloc[:0].to_csv(world / 'pbp_2015.csv', index=False)
    elif break_it == 'unforeseen':
        real = scoring_clock.points

        def boom(df):
            if len(df) and df.attrs.get('season') == 2015:
                raise RuntimeError('boom')
            return real(df)
        monkeypatch.setattr(bs.scoring_clock, 'points', boom)
    else:
        def boom(*a, **k):
            raise RuntimeError('boom')
        monkeypatch.setattr(bs.scoring_clock, 'payload', boom)
    assert run(world) == 0
    out = capsys.readouterr().out
    assert said in out and 'old file kept' in out
    assert (world / 'out.json').read_bytes() == before


def test_before_its_first_game_the_current_season_is_left_out(world, monkeypatch):
    monkeypatch.setattr(bs, 'ALL_SEASONS', [2013, 2014, 2015, 2016])
    monkeypatch.setattr(bs, 'CURRENT_SEASON', 2016)
    assert run(world) == 0
    out = read(world)
    assert out['season'] == 2015 and out['players']['A']['g'] == 6


@pytest.mark.parametrize('break_it, said', [
    ('no rotations', 'no court times'), ('no pbp', 'no play-by-play'), ('no box scores', 'no box scores')])
def test_a_completed_season_without_its_sources_writes_nothing(world, capsys, break_it, said):
    if break_it == 'no rotations':
        for f in (world / 'rot' / '2013').iterdir():
            f.unlink()
    elif break_it == 'no pbp':
        os.remove(world / 'pbp_2013.csv')
    else:
        os.remove(world / 'player_games_2013.csv')
    assert run(world) == 1
    assert not (world / 'out.json').exists()
    err = capsys.readouterr().err
    assert '2013' in err and said in err


# ── The committed data ──

def test_the_committed_file_hangs_together():
    with open(DATA, encoding='utf-8') as f:
        out = json.load(f)
    assert out['season'] <= CURRENT_SEASON and out['listed'] == len(out['players']) > 0
    assert 0 <= out['kept'] <= len(out['marked']) and 0 <= out['check']['kept'] <= out['check']['marked']
    assert 0 <= out['check']['kept_more'] <= out['check']['kept']
    assert [m[1] for m in out['marked']] == sorted(m[1] for m in out['marked'])
    assert {m[0] for m in out['marked']} == {c for c, p in out['players'].items() if p.get('beyond')}
    for code, p in out['players'].items():
        assert p['g'] > 0 and p['out'] >= 0, code
        assert len(p['m']) == len(p['p']) == len(p['f']) == 9 and len(p['l']) == len(p['lf']) == 8, code
        assert sum(p['m']) >= scoring_clock.MIN_MINUTES - 0.5 and sum(p['p']) >= scoring_clock.MIN_POINTS, code
        assert all(0 <= f_ <= total for f_, total in zip(p['f'], p['p'])), code
        assert len(p['last']) == 3 and p['last'][2] > 0, code
    for code, _, side in out['marked']:
        actual, expected, _range = out['players'][code]['last']
        assert (actual > expected) == (side == 1), code
