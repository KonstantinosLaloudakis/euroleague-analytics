import json
import os

import pandas as pd
import pytest

import build_game_highs as bgh
import fiba_seasons
import game_highs
import suproleague
from build_coaches import load
from pbp_games import rank_by
from season_config import (BOX_SEASONS, COMPLETED_BOX_SEASONS, CURRENT_SEASON, FIBA_SEASONS, FIRST_BOX_SEASON,
                           season_label)
from tests.test_build_clubs import coach_file, put
from tests.test_game_highs import box

SEASONS = [2016, 2017, 2018]
CURRENT = 2018


def table(root, season, games=(1, 2), pts=20):
    pg = pd.concat([box(season=season, gamecode=gc, players=[(f'p{season}', 'P', 'HOM', dict(pts=pts, pir=pts))])
                    for gc in games], ignore_index=True)
    pg.to_csv(root / 'data_cache' / f'player_games_{season}.csv', index=False)


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(bgh, 'BOX_SEASONS', SEASONS)
    monkeypatch.setattr(bgh, 'CURRENT_SEASON', CURRENT)
    (tmp_path / 'data_cache').mkdir()
    for s in SEASONS:
        table(tmp_path, s)
        coach_file(tmp_path, s)
    return tmp_path


def out(root):
    return root / 'docs' / 'data' / 'current' / 'game_highs.json'


def read(root):
    return json.loads(out(root).read_text(encoding='utf-8'))


def old_file(root):
    out(root).parent.mkdir(parents=True, exist_ok=True)
    out(root).write_bytes(b'old')


def test_the_file(root):
    assert bgh.main([]) == 0
    d = read(root)
    assert list(d) == ['generated', 'seasons', 'current_season', 'games_scanned', *game_highs.STATS]
    assert (d['seasons'], d['current_season'], d['games_scanned']) == ([2016, 2018], CURRENT, 6)
    assert [r['season'] for r in d['points']] == [2018, 2018, 2017, 2017, 2016, 2016]


def test_a_missing_finished_season_stops_the_step(root, capsys):
    (root / 'data_cache' / 'player_games_2016.csv').unlink()
    old_file(root)
    assert bgh.main([]) == 1
    assert out(root).read_bytes() == b'old' and 'player_games_2016.csv is missing' in capsys.readouterr().err


@pytest.mark.parametrize('empty', [False, True])
def test_without_games_of_the_season_being_played(root, empty):
    path = root / 'data_cache' / f'player_games_{CURRENT}.csv'
    if empty:
        path.write_text(path.read_text(encoding='utf-8').splitlines()[0] + '\n', encoding='utf-8')
    else:
        path.unlink()
    assert bgh.main([]) == 0
    assert (read(root)['seasons'], read(root)['games_scanned']) == ([2016, 2017], 4)


def test_box_scores_behind_the_schedule_keep_the_old_file(root, capsys):
    put(root / f'schedule_{CURRENT}.json', [{'played': 'true'}] * 10)
    old_file(root)
    assert bgh.main([]) == 0
    assert out(root).read_bytes() == b'old' and 'old files kept' in capsys.readouterr().out


def test_an_error_in_the_season_being_played_keeps_the_old_file(root, capsys):
    (root / 'data_cache' / f'player_games_{CURRENT}.csv').write_text('{', encoding='utf-8')
    old_file(root)
    assert bgh.main([]) == 0
    assert out(root).read_bytes() == b'old' and f'player_games_{CURRENT}.csv' in capsys.readouterr().err


def test_replay_links(root):
    put(root / 'docs' / 'data' / '2016' / '1.json', {})
    assert bgh.main([]) == 0
    found = {(r['season'], r['gamecode']): r['has_replay'] for r in read(root)['points']}
    assert found == {(2016, 1): True, (2016, 2): False, (2017, 1): False, (2017, 2): False,
                     (CURRENT, 1): True, (CURRENT, 2): True}


def test_an_unchanged_result_keeps_its_date(root):
    bgh.main([])
    d = read(root)
    put(out(root), {**d, 'generated': '2000-01-01'})
    assert bgh.main([]) == 0
    assert read(root)['generated'] == '2000-01-01'
    table(root, CURRENT, pts=30)
    assert bgh.main([]) == 0
    assert read(root)['generated'] != '2000-01-01'


# ── the real files ──

ROOT = os.path.join(os.path.dirname(__file__), '..')


@pytest.fixture(scope='module')
def real():
    with open(os.path.join(ROOT, 'docs', 'data', 'current', 'game_highs.json'), encoding='utf-8') as f:
        return json.load(f)


@pytest.fixture(scope='module')
def finished():
    """The lines of every finished season's box scores, FIBA's included."""
    pg = load(os.path.join(ROOT, 'data_cache'), COMPLETED_BOX_SEASONS, CURRENT_SEASON, bgh.USECOLS)[0]
    supro = suproleague.load(os.path.join(ROOT, 'data_cache'), usecols=bgh.USECOLS + ['ot'])
    fiba = fiba_seasons.load(os.path.join(ROOT, 'data_cache'), usecols=bgh.USECOLS + ['ot'])
    return (game_highs.lines(pg) + (game_highs.lines(supro, comp=suproleague.COMP) if supro is not None else [])
            + (game_highs.lines(fiba) if fiba is not None else []))


def test_the_lists_are_the_top_of_the_box_scores(real, finished):
    """Without the season being played, whose box scores can be newer than the committed file."""
    for stat in game_highs.STATS:
        rows = [r for r in real[stat] if r['season'] != CURRENT_SEASON]
        top = rank_by([{**l, 'value': l['line'][stat]} for l in finished if l['line'][stat] is not None], 'value',
                      limit=len(rows))
        keys = ('season', 'phase', 'round', 'gamecode', 'player', 'player_name', 'team', 'opp', 'home', 'won', 'final',
                'ot', 'line', 'value', 'comp')
        assert rows and [[r.get(k) for k in keys] for r in rows] == [[r.get(k) for k in keys] for r in top], stat
        assert [r['season_label'] for r in rows] == [season_label(r['season']) for r in rows], stat
        assert len(real[stat]) == 25
        for r in rows:
            replay = os.path.join(ROOT, 'docs', 'data', str(r['season']), f"{r['gamecode']}.json")
            assert r['has_replay'] == os.path.exists(replay), (stat, r['season'], r['gamecode'])


def test_the_records_of_the_early_seasons(real):
    best = {k: real[k][0]['value'] for k in game_highs.STATS}
    assert best['rebounds'] >= 24 and best['pir'] >= 63 and best['steals'] >= 11 and best['blocks'] >= 10
    assert real['seasons'][0] == FIBA_SEASONS[0]
    assert set(real['seasons']) <= set(FIBA_SEASONS + BOX_SEASONS)
