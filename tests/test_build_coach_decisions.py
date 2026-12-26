"""build_coach_decisions.py on a tiny made-up world, and the committed files."""
import json
import os
import sys

import pytest

import build_coach_decisions as bc
import coach_decisions
import coaches
from season_config import ALL_SEASONS, CURRENT_SEASON
sys.path.insert(0, os.path.dirname(__file__))
from test_coach_decisions import OPENING, game, fouls  # noqa: E402
from wp_model_utils import game_edge

ROOT = os.path.join(os.path.dirname(__file__), '..')
DATA = os.path.join(ROOT, 'docs', 'data', 'coach_decisions.json')


def write(tmp_path, season, gcs=(1, 2), rotations=None, coach=True, pbp=True):
    """Each game: the home starter h1 gets his second foul at 100 s and is taken off at 110."""
    rows = OPENING + fouls('h1', 'HOM', 100)
    if pbp:
        frames = [game(rows).assign(Gamecode=gc) for gc in gcs]
        import pandas as pd
        pd.concat(frames).to_csv(tmp_path / f'pbp_{season}.csv', index=False)
    folder = tmp_path / 'rot' / str(season)
    folder.mkdir(parents=True, exist_ok=True)
    for gc in (gcs if rotations is None else rotations):
        (folder / f'{gc}.json').write_text(json.dumps(
            {'ta': 'HOM', 'tb': 'AWY', 'players': [{'code': 'h1', 't': 'a', 'st': 1, 'iv': [[0, 110, 0]]}]}), encoding='utf-8')
    if coach:
        (tmp_path / f'coaches_{season}.json').write_text(
            json.dumps({str(gc): {'ka': 'AAA', 'kb': 'BBB'} for gc in gcs}), encoding='utf-8')


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Three seasons of two games each, the last one current."""
    monkeypatch.setattr(bc, 'ALL_SEASONS', [2013, 2014, 2015])
    monkeypatch.setattr(bc, 'CURRENT_SEASON', 2015)
    monkeypatch.setattr(bc, 'pbp_path', lambda season, cache_dir: os.path.join(cache_dir, f'pbp_{season}.csv'))
    monkeypatch.setattr(bc, 'open_season', lambda cache_dir: 2015)
    monkeypatch.setattr(bc, 'game_edge', lambda season, gc: 0.0)
    for s in (2013, 2014, 2015):
        write(tmp_path, s)
    return tmp_path


def run(world, *args):
    return bc.main(['--out', str(world / 'out.json'), '--cache-dir', str(world), '--rotations', str(world / 'rot'),
                    '--jobs', '1', *args])


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def total(world, s):
    return world / f'coach_decisions_{s}.json'


def snapshot(world):
    files = [world / 'out.json'] + [total(world, s) for s in (2013, 2014, 2015)]
    return {f.name: (f.read_bytes(), os.stat(f).st_mtime_ns) for f in files if f.exists()}


def test_all_writes_the_totals_of_every_season_and_one_file(world):
    assert run(world, '--all') == 0
    season = read(total(world, 2013))
    assert season['season'] == 2013 and season['games'] == 2 and len(season['early']) == 2
    out = read(world / 'out.json')
    assert out['season'] == 2015 and out['early']['n'] == 6 and out['coaches']['AAA'] == {'n': 6, 'k': 6, 'lg': 1.0}
    assert out['check']['to'] == 2014 and out['check']['early']['n'] == 4


def test_parallel_gives_the_same(world):
    assert run(world, '--all') == 0
    one = read(world / 'out.json')
    assert run(world, '--all', '--jobs', '2') == 0
    assert read(world / 'out.json') == one


def test_the_default_run_needs_one_season_and_changes_nothing(world):
    run(world, '--all')
    before = snapshot(world)
    for s in (2013, 2014):
        os.remove(world / f'pbp_{s}.csv')                             # not needed for the past
    assert run(world) == 0
    assert snapshot(world) == before


def test_the_default_run_rewrites_the_current_season(world):
    run(world, '--all')
    old = read(total(world, 2013))
    write(world, 2015, gcs=(1, 2, 3))
    write(world, 2013, gcs=(1, 2, 3))                                 # not read by the default run
    assert run(world) == 0
    assert len(read(total(world, 2015))['early']) == 3 and read(total(world, 2013)) == old
    assert read(world / 'out.json')['early']['n'] == 7


def test_a_corrected_coach_needs_no_rebuild_of_the_totals(world, monkeypatch):
    run(world, '--all')
    monkeypatch.setitem(coaches.ALIASES, 'AAA', 'ZZZ')
    before = read(total(world, 2013))
    assert run(world) == 0
    assert read(world / 'out.json')['coaches']['ZZZ']['n'] == 6 and read(total(world, 2013)) == before


@pytest.mark.parametrize('break_it, said', [
    ('no play-by-play', 'no play-by-play'), ('no coaches', 'no coach cache'), ('broken csv', 'KeyError'),
    ('few rotations', 'rotation files for only 3 of 5 games'), ('unforeseen', 'RuntimeError: boom'),
    ('unforeseen later', 'RuntimeError: boom')])
def test_current_season_trouble_keeps_the_old_files(world, capsys, monkeypatch, break_it, said):
    run(world, '--all')
    before = snapshot(world)
    write(world, 2015, gcs=(1, 2, 3))                                 # something new files would show
    if break_it == 'no play-by-play':
        os.remove(world / 'pbp_2015.csv')
    elif break_it == 'no coaches':
        os.remove(world / 'coaches_2015.json')
    elif break_it == 'broken csv':
        (world / 'pbp_2015.csv').write_text('a,b\n1,2\n', encoding='utf-8')
    elif break_it == 'few rotations':
        for f in (world / 'rot' / '2015').glob('*.json'):
            f.unlink()
        write(world, 2015, gcs=(1, 2, 3, 4, 5), rotations=(1, 2, 3))
    elif break_it == 'unforeseen':
        def boom(*a):
            raise RuntimeError('boom')
        monkeypatch.setattr(bc.coach_decisions, 'season_totals', boom)
    else:
        def boom(*a, **k):
            raise RuntimeError('boom')
        monkeypatch.setattr(bc.coach_decisions, 'payload', boom)
    assert run(world) == 0
    out = capsys.readouterr().out
    assert said in out and 'old files kept' in out
    assert snapshot(world) == before


def test_80_percent_of_the_games_with_rotation_files_is_enough(world):
    write(world, 2015, gcs=(1, 2, 3, 4, 5), rotations=(1, 2, 3, 4))
    for f in (world / 'rot' / '2015').glob('5.json'):
        f.unlink()
    assert run(world, '--all') == 0
    assert read(total(world, 2015))['early_games'] == 4


def test_before_its_first_game_the_current_season_is_left_out(world, monkeypatch):
    run(world, '--all')
    monkeypatch.setattr(bc, 'ALL_SEASONS', [2013, 2014, 2015, 2016])
    monkeypatch.setattr(bc, 'CURRENT_SEASON', 2016)
    for args in ((), ('--all',)):
        assert run(world, *args) == 0
        assert read(world / 'out.json')['season'] == 2015
        assert not total(world, 2016).exists()


@pytest.mark.parametrize('args, break_it, said', [
    ((), 'no totals', 'no totals'), ((), 'broken totals', 'no totals'), ((), 'no coaches', 'no coach cache'),
    (('--all',), 'no play-by-play', 'no play-by-play'), (('--all',), 'no rotations', 'rotation files for only'),
    (('--all',), 'unforeseen', 'RuntimeError: boom')])
def test_a_completed_season_without_its_sources_writes_nothing(world, capsys, monkeypatch, args, break_it, said):
    run(world, '--all')
    if break_it == 'no totals':
        os.remove(total(world, 2013))
    elif break_it == 'broken totals':
        total(world, 2013).write_text('{', encoding='utf-8')
    elif break_it == 'no coaches':
        os.remove(world / 'coaches_2013.json')
    elif break_it == 'no play-by-play':
        os.remove(world / 'pbp_2013.csv')
    elif break_it == 'no rotations':
        for f in (world / 'rot' / '2013').glob('*.json'):
            f.unlink()
    else:
        real = coach_decisions.season_totals

        def boom(season, games):
            if season == 2013:
                raise RuntimeError('boom')
            return real(season, games)
        monkeypatch.setattr(bc.coach_decisions, 'season_totals', boom)
    before = snapshot(world)
    write(world, 2015, gcs=(1, 2, 3))
    assert run(world, *args) == 1
    err = capsys.readouterr().err
    assert '2013' in err and said in err
    assert snapshot(world) == before


# ── The committed data ──

def committed():
    with open(DATA, encoding='utf-8') as f:
        return json.load(f)


def test_the_committed_file_hangs_together():
    out = committed()
    assert out['season'] <= CURRENT_SEASON and out['from'] == coach_decisions.FIRST and out['min'] == 25
    early = out['early']
    assert early['rested']['n'] + early['stayed']['n'] == early['n']
    assert sum(c['n'] for c in out['coaches'].values()) <= early['n']
    for code, c in out['coaches'].items():
        assert 0 <= c['k'] <= c['n'] and 0 < c['lg'] < 1, code
        assert 'beyond' not in c or (c['n'] >= out['min'] and (c['k'] / c['n'] > c['lg']) == (c['beyond'] == 1)), code
    check = out['check']
    assert check['marked'] == check['more'] + check['fewer'] <= check['listed']


def test_the_committed_file_is_what_the_committed_totals_give():
    out = committed()
    cache = os.path.join(ROOT, 'data_cache')
    seasons = [s for s in ALL_SEASONS if coach_decisions.FIRST <= s <= out['season']]
    totals = bc.load_totals(seasons, cache)
    assert sorted(totals) == seasons
    open_season = None if out['check']['to'] == out['season'] else out['season']
    built = coach_decisions.payload(totals, bc.coach_lookup(seasons, cache), game_edge, open_season)
    # team strength is rewritten by every refresh and can move the edge-adjusted figures in the last places
    for new, old in ((built['early'], out['early']), (built['check']['early'], out['check']['early'])):
        assert new.pop('diff') == pytest.approx(old.pop('diff'), abs=0.05)
        assert new.pop('pm') == pytest.approx(old.pop('pm'), abs=0.05)
    assert built == out
