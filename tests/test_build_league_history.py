import json
import math
import os

import pytest

import build_league_history as blh
import league_history
import team_totals
from page_data import load_games
from season_config import BOX_SEASONS, COMPLETED_BOX_SEASONS, CURRENT_SEASON, FIRST_SEASON
from seasons import shown
from tests.test_build_clubs import coach_file, game, put, write

SEASONS = [2016, 2017, 2018]
CURRENT = 2018


def totals(root, season, rows, leave_out=()):
    """team_totals_{season}.json of the games in `rows` (player rows), without the gamecodes in `leave_out`."""
    games = {}
    for r in rows:
        if r['gamecode'] not in leave_out:
            games.setdefault(r['gamecode'], {})[r['team']] = {
                **{c: 0 for c in team_totals.COLS}, 'pts': r['team_pts'], 'fg2m': 20, 'fg2a': 40, 'fg3m': 8, 'fg3a': 20,
                'ftm': 9, 'fta': 10, 'oreb': 10, 'tov': 12, 'ast': 14}
    team_totals.save(season, games, str(root / 'data_cache'))


def games(season, n=2, final=False):
    rows = [r for gc in range(1, n + 1) for r in game(season, gc, 'AAA', 'BBB', 90, 80)]
    # a champion takes two semifinals and the game between their winners
    four = [(7, 'AAA', 'CCC'), (8, 'BBB', 'DDD'), (9, 'AAA', 'BBB')] if final else []
    return rows + [r for gc, a, b in four for r in game(season, gc, a, b, 70, 60, 'FF')]


def season_files(root, season, rows, leave_out=()):
    write(root, season, rows)
    coach_file(root, season, 10)
    totals(root, season, rows, leave_out)


def pace_file(root, seasons, **values):
    put(root / 'docs' / 'data' / 'current' / 'pace.json', {'league': [
        {'season': s, 'pace': 70.0, 'pts_per_game': 85.0, 'ortg': 110.0, 'games': 2, **values} for s in seasons]})


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(blh, 'BOX_SEASONS', SEASONS)
    monkeypatch.setattr(blh, 'CURRENT_SEASON', CURRENT)
    (tmp_path / 'data_cache').mkdir()
    for s in SEASONS:
        season_files(tmp_path, s, games(s, final=s != CURRENT))
    pace_file(tmp_path, SEASONS)
    return tmp_path


def out(root):
    return root / 'docs' / 'data' / 'league_history.json'


def read(root):
    return json.loads(out(root).read_text(encoding='utf-8'))


def test_the_file(root):
    assert blh.main([]) == 0
    d = read(root)
    assert list(d) == ['current', 'line_moved', 'rows', 'lede', 'parts']
    assert (d['current'], d['line_moved'], [r['s'] for r in d['rows']]) == (2018, 2010, SEASONS)
    assert d['rows'][0]['gp'] == 2 and d['rows'][0]['pts'] == 85.0


def test_a_second_run_writes_nothing(root, capsys):
    blh.main([])
    before = os.stat(out(root)).st_mtime_ns
    capsys.readouterr()
    assert blh.main([]) == 0
    assert os.stat(out(root)).st_mtime_ns == before and 'unchanged' in capsys.readouterr().out


def test_the_season_being_played_keeps_its_own_numbers_while_pace_json_is_behind(root):
    pace_file(root, SEASONS, games=1)
    assert blh.main([]) == 0
    rows = read(root)['rows']
    assert rows[-1]['pts'] == 85.0 and rows[-1]['pace'] != 70.0      # (90 + 80) / 2 from the totals
    assert [r['pace'] for r in rows[:-1]] == [70.0, 70.0]            # completed seasons take pace.json as it is


def test_the_season_being_played_changes_no_sentence(root):
    blh.main([])
    before = read(root)
    season_files(root, CURRENT, [r for gc in (1, 2, 3) for r in game(CURRENT, gc, 'AAA', 'BBB', 150, 140)])
    pace_file(root, SEASONS[:2])
    assert blh.main([]) == 0
    after = read(root)
    assert after['rows'][-1] != before['rows'][-1]
    assert (after['lede'], after['parts']) == (before['lede'], before['parts'])


def test_after_the_final_the_current_season_is_a_completed_one(root):
    blh.main([])
    before = read(root)
    season_files(root, CURRENT, games(CURRENT, final=True))
    put(root / 'docs' / 'data' / 'current' / 'pace.json', {'league': [
        {'season': s, 'pace': 70.0, 'pts_per_game': 85.0 if s < CURRENT else 99.0, 'ortg': 110.0, 'games': 2}
        for s in SEASONS]})
    assert blh.main([]) == 0
    after = read(root)
    assert after['current'] is None
    assert after['parts']['scoring']['text'] != before['parts']['scoring']['text'] and '99.0' in after['parts']['scoring']['text']


@pytest.mark.parametrize('n', [0, 1])
def test_a_season_that_has_hardly_started(root, n):
    (root / 'data_cache' / f'player_games_{CURRENT}.csv').unlink()
    (root / 'data_cache' / f'team_totals_{CURRENT}.json').unlink()
    if n:
        season_files(root, CURRENT, games(CURRENT, n))
    pace_file(root, SEASONS[:2])
    assert blh.main([]) == 0
    d = read(root)
    assert (d['current'], len(d['rows'])) == (CURRENT if n else None, 2 + n)


def test_the_season_being_played_without_totals_is_left_out_with_a_warning(root, capsys):
    (root / 'data_cache' / f'team_totals_{CURRENT}.json').unlink()
    assert blh.main([]) == 0
    assert read(root)['current'] is None and [r['s'] for r in read(root)['rows']] == SEASONS[:2]
    assert f'WARNING {CURRENT}: 2 game(s) without team totals' in capsys.readouterr().out


def stops(root, capsys, message):
    out(root).write_text('old', encoding='utf-8')
    assert blh.main([]) == 1
    assert out(root).read_text(encoding='utf-8') == 'old' and message in capsys.readouterr().err


def test_a_game_without_totals_stops_the_build(root, capsys):
    totals(root, 2017, games(2017, final=True), leave_out=(2,))
    stops(root, capsys, '2017 game 2')


def test_a_missing_completed_season_stops_the_build(root, capsys):
    (root / 'data_cache' / 'player_games_2016.csv').unlink()
    stops(root, capsys, 'player_games_2016.csv is missing')


def test_a_completed_season_pace_json_lacks_stops_the_build(root, capsys):
    pace_file(root, [2016, 2018])
    stops(root, capsys, 'pace.json lacks 2017')


def test_broken_totals_of_a_completed_season_stop_the_build(root, capsys):
    (root / 'data_cache' / 'team_totals_2016.json').write_text('{', encoding='utf-8')
    stops(root, capsys, 'team_totals_2016.json')


@pytest.mark.parametrize('text', ['{"cols": [], "games": []}', '{"cols": [], "games": {"1": []}}'])
def test_totals_of_the_wrong_shape_are_not_readable(root, capsys, text):
    (root / 'data_cache' / 'team_totals_2016.json').write_text(text, encoding='utf-8')
    stops(root, capsys, 'team_totals_2016.json is not readable')


@pytest.mark.parametrize('name', ['player_games_2018.csv', 'team_totals_2018.json'])
def test_a_broken_current_season_keeps_the_old_file(root, capsys, name):
    out(root).write_text('old', encoding='utf-8')
    (root / 'data_cache' / name).write_text('{', encoding='utf-8')
    assert blh.main([]) == 0
    assert out(root).read_text(encoding='utf-8') == 'old' and name in capsys.readouterr().err


def champion(root):
    """The current season after its final."""
    season_files(root, CURRENT, games(CURRENT, final=True))


def keeps(root, capsys, message):
    out(root).write_text('old', encoding='utf-8')
    assert blh.main([]) == 0
    assert out(root).read_text(encoding='utf-8') == 'old' and message in capsys.readouterr().err


def test_after_the_final_a_game_without_totals_keeps_the_old_file(root, capsys):
    champion(root)
    totals(root, CURRENT, games(CURRENT, final=True), leave_out=(2,))
    keeps(root, capsys, f'{CURRENT} game 2')


def test_after_the_final_a_season_pace_json_lacks_keeps_the_old_file(root, capsys):
    champion(root)
    pace_file(root, SEASONS[:2])
    keeps(root, capsys, f'pace.json lacks {CURRENT}')


@pytest.mark.parametrize('older, newer', [('totals', 'totals'), ('totals', 'pace'), ('pace', 'totals'), ('pace', 'pace')])
def test_an_older_gap_beside_one_of_the_current_season_stops_the_build(root, capsys, older, newer):
    champion(root)
    gaps = {2017: older, CURRENT: newer}
    for s, kind in gaps.items():
        if kind == 'totals':
            totals(root, s, games(s, final=True), leave_out=(2,))
    pace_file(root, [s for s in SEASONS if gaps.get(s) != 'pace'])
    stops(root, capsys, '2017 game 2' if older == 'totals' else 'pace.json lacks 2017')


# ── the real files ──

ROOT = os.path.join(os.path.dirname(__file__), '..')
# seasons that are over: sh3, ortg, fg2, ftr, astp, n30, tovp as shown
PINNED = {2000: (30.1, 107.6, 53.2, 40.8, 38.3, 2.2, 19.5), 2010: (32.6, 104.3, 50.9, 33.2, 51.1, 1.4, 19.6),
          2025: (41.3, 116.0, 55.6, 30.8, 61.9, 0.7, 16.8)}


def load(*path):
    with open(os.path.join(ROOT, 'docs', 'data', *path), encoding='utf-8') as f:
        return json.load(f)


@pytest.fixture(scope='module')
def real():
    """(committed file, a fresh build, the formula's own rows, {season: row of pace.json})"""
    cache = os.path.join(ROOT, 'data_cache')
    pg = load_games(cache, BOX_SEASONS, CURRENT_SEASON, blh.USECOLS)[0]
    totals_frame = blh.load_totals(cache)
    pace = load('current', 'pace.json')['league']
    fresh = json.loads(json.dumps(blh.build(pg, totals_frame, pace)))
    # as the season being played, a season needs no pace.json: with none, every season keeps the formula's numbers
    formula = [r for s in BOX_SEASONS for r in league_history.season_rows(
        pg[pg['season'] == s], totals_frame[totals_frame['season'] == s], [], s)]
    return load('league_history.json'), fresh, formula, {r['season']: r for r in pace}


def completed(d):
    return [r for r in d['rows'] if r['s'] != d['current']]


def test_one_full_row_for_every_completed_season(real):
    d = real[0]
    rows = {r['s']: r for r in d['rows']}
    assert set(COMPLETED_BOX_SEASONS) <= set(rows) <= set(BOX_SEASONS) and list(rows) == sorted(rows)
    assert all(v is not None and math.isfinite(v) for r in d['rows'] for v in r.values())


def over(d):
    """The rows of the seasons before the current one. Its own stay out also after its final: the daily job can rewrite
    pace.json after the file was built."""
    return [r for r in d['rows'] if r['s'] in COMPLETED_BOX_SEASONS]


def test_points_pace_and_rating_are_those_of_pace_json(real):
    d, pace = real[0], real[3]
    for r in over(d):
        p = pace.get(r['s'])
        if p:
            assert (r['pts'], r['pace'], r['ortg']) == (p['pts_per_game'], p['pace'], p['ortg']), r['s']


def test_the_committed_file_is_that_of_a_fresh_build(real):
    d, fresh = real[0], real[1]
    assert over(d) == over(fresh)
    found = json.loads(json.dumps(league_history.findings(completed(d))))
    assert (d['line_moved'], d['lede'], d['parts']) == (fresh['line_moved'], found['lede'], found['parts'])


def test_the_formula_leaves_no_step_where_pace_json_takes_over(real):
    formula, pace = real[2], real[3]
    gaps = {r['s']: abs(r['pace'] - pace[r['s']]['pace']) for r in formula if r['s'] in pace and r['s'] in COMPLETED_BOX_SEASONS}
    assert set(gaps) == {s for s in COMPLETED_BOX_SEASONS if s >= FIRST_SEASON}
    assert max(gaps.values()) <= 0.3
    assert max(gaps[s] for s in range(2017, 2026)) <= 0.05


def test_the_numbers_of_seasons_that_are_over(real):
    rows = {r['s']: r for r in real[0]['rows']}
    for s, numbers in PINNED.items():
        keys = ('sh3', 'ortg', 'fg2', 'ftr', 'astp', 'n30', 'tovp')
        assert tuple(float(shown(rows[s][k])) for k in keys) == numbers, s
    old = [rows[s] for s in range(2000, 2026)]
    assert min(old, key=lambda r: r['pts'])['s'] == 2010 and min(old, key=lambda r: r['pace'])['s'] == 2021
    assert int(league_history.scoring_split(rows[2010], rows[2025]) * 10 + 0.5) == 7
    assert next(s for s in range(2011, 2026) if shown(rows[s]['sh3']) > shown(rows[2009]['sh3'])) == 2015
