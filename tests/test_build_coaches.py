import json

import pandas as pd
import pytest

import build_coaches as bc
import coach_pages
import team_totals
from tests.test_coach_pages import box


def season_csv(d, season, n=2):
    frames = []
    for gc in range(1, n + 1):
        frames += [box(season, gc, fg2a=60), box(season, gc, 'BBB', 'AAA', False, 70, 80, fg2a=60)]
    pd.concat(frames)[coach_pages.USECOLS].to_csv(d / f'player_games_{season}.csv', index=False)


def coach_json(d, season, entries):
    (d / f'coaches_{season}.json').write_text(json.dumps(entries))


def e(ka, kb):
    return {'ka': ka, 'kb': kb, 'ca': 'SMITH, JOHN' if ka else '', 'cb': 'ROE, ANN' if kb else ''}


@pytest.fixture
def cache(tmp_path, monkeypatch):
    monkeypatch.setattr(bc, 'ALL_SEASONS', [2019, 2020])
    monkeypatch.setattr(bc, 'CURRENT_SEASON', 2020)
    for s in (2019, 2020):
        season_csv(tmp_path, s)
        coach_json(tmp_path, s, {'1': e('X1', 'Y1'), '2': e('X1', '')})
    return tmp_path


def run(cache):
    return bc.main(['--cache-dir', str(cache), '--out', str(cache / 'out')])


def test_writes_pages_and_index_and_removes_stale_files(cache, capsys):
    out = cache / 'out'
    out.mkdir()
    (out / 'GONE.json').write_text('{}')
    assert run(cache) == 0
    assert sorted(p.name for p in out.iterdir()) == ['X1.json', 'Y1.json', 'index.json']
    assert json.loads((out / 'X1.json').read_text())['career']['gp'] == 4
    index = json.loads((out / 'index.json').read_text())
    assert index['current'] == {'AAA': 'X1', 'BBB': 'Y1'} and index['coaches'][0]['n'] == 'John Smith'
    text = capsys.readouterr().out
    assert '2 game(s) with an unknown coach' in text and '2019: BBB game 2' in text
    before = {p.name: p.stat().st_mtime_ns for p in out.iterdir()}
    assert run(cache) == 0
    assert before == {p.name: p.stat().st_mtime_ns for p in out.iterdir()}


def test_team_games_get_the_official_totals(cache, monkeypatch):
    totals = {t: {**{c: 0 for c in team_totals.COLS}, 'pts': p, 'fg2a': 60, 'tov': 9} for t, p in (('AAA', 80), ('BBB', 70))}
    team_totals.save(2019, {1: totals}, str(cache))
    seen, build = [], coach_pages.build
    monkeypatch.setattr(coach_pages, 'build', lambda tg, *a: seen.append(tg) or build(tg, *a))
    assert run(cache) == 0
    rate = seen[0].set_index(['season', 'gamecode', 'team'])['tov_rate']
    assert rate[2019, 1, 'AAA'] == pytest.approx(9 / 69) and rate[2019, 2, 'AAA'] == rate[2020, 1, 'AAA'] == 0


def test_same_coach_on_both_sides_is_unknown_and_printed(cache, capsys):
    coach_json(cache, 2020, {'1': e('X1', 'Y1'), '2': e('X1', 'X1')})
    assert run(cache) == 0
    assert '2020 game 2: SMITH, JOHN is listed for both teams' in capsys.readouterr().out
    assert json.loads((cache / 'out' / 'X1.json').read_text())['career']['gp'] == 3


@pytest.mark.parametrize('entries', [None, {}, {'1': {'a': 'AAA', 'b': 'BBB', 'ca': 'SMITH, JOHN', 'cb': ''}}])
def test_season_without_coach_codes_is_an_error(cache, capsys, entries):
    (cache / 'coaches_2019.json').unlink()
    if entries is not None:
        coach_json(cache, 2019, entries)
    assert run(cache) == 1 and not (cache / 'out').exists()
    assert '2019: no coach codes' in capsys.readouterr().err


def test_current_season_without_coach_codes_is_a_warning(cache, capsys):
    (cache / 'coaches_2020.json').unlink()
    assert run(cache) == 0
    assert 'WARNING 2020: no coach codes' in capsys.readouterr().out
    index = json.loads((cache / 'out' / 'index.json').read_text())
    assert index['season'] == 2020 and index['current'] == {} and index['playing'] == ['AAA', 'BBB']
    assert not any(c['a'] for c in index['coaches']) and index['coaches'][0]['gp'] == 2


@pytest.mark.parametrize('season, code', [(2020, 0), (2019, 1)])
def test_unknown_phase_keeps_the_old_files(cache, capsys, season, code):
    assert run(cache) == 0
    before = (cache / 'out' / 'index.json').read_text()
    path = cache / f'player_games_{season}.csv'
    path.write_text(path.read_text().replace(',RS,', ',XX,'))
    assert run(cache) == code       # only a completed season may fail the refresh
    assert f'unknown game phase(s) XX in {season}; nothing written' in capsys.readouterr().err
    assert (cache / 'out' / 'index.json').read_text() == before


def test_between_seasons_the_latest_season_with_games_is_shown(cache):
    (cache / 'player_games_2020.csv').unlink()
    assert run(cache) == 0
    index = json.loads((cache / 'out' / 'index.json').read_text())
    assert index['season'] == 2019 and all(c['a'] for c in index['coaches']) and index['current'] == {}


def test_missing_box_scores(cache, capsys):
    (cache / 'player_games_2020.csv').unlink()
    assert run(cache) == 0      # the current season has not started
    (cache / 'player_games_2019.csv').unlink()
    assert run(cache) == 1 and 'player_games_2019.csv is missing' in capsys.readouterr().err


def test_current_season_with_an_unreadable_file_keeps_the_old_files(cache, capsys):
    assert run(cache) == 0
    before = (cache / 'out' / 'index.json').read_text()
    (cache / 'player_games_2020.csv').write_text('')
    assert run(cache) == 0 and 'player_games_2020.csv is not readable' in capsys.readouterr().err
    assert (cache / 'out' / 'index.json').read_text() == before
    (cache / 'player_games_2019.csv').write_text('')
    assert run(cache) == 1


def test_only_the_current_season_may_be_without_games(cache, capsys):
    for season, code in ((2020, 0), (2019, 1)):
        path = cache / f'player_games_{season}.csv'
        path.write_text(path.read_text().splitlines()[0] + '\n')
        assert run(cache) == code
    assert 'player_games_2019.csv has no games' in capsys.readouterr().err
