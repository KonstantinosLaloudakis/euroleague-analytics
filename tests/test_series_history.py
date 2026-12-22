"""Playoff series of every season: pure helpers and build_series.py, on the real box scores."""
import json
from pathlib import Path

import pandas as pd
import pytest

import build_series as bs
import coach_pages
import player_games
import series_history as sh
from season_config import COMPLETED_SEASONS

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / 'data_cache'
PLAYED = [s for s in COMPLETED_SEASONS if s != 2019]
DASH = json.loads((ROOT / 'docs' / 'data' / 'archive' / '2025' / 'dashboard.json').read_text(encoding='utf-8'))['series']
_cache = {}


def box(season):
    if season not in _cache:
        _cache[season] = pd.read_csv(CACHE / f'player_games_{season}.csv', dtype=player_games.DTYPES, usecols=sh.USECOLS)
    return _cache[season]


def before(pg, gamecode):
    return pg[pg['gamecode'] < gamecode]


# ── Every real season ──

# champion, runner-up, score: checked by hand against the league's list of finals
FINALS = {
    2007: ('CSK', 'TEL', 91, 77), 2008: ('PAN', 'CSK', 73, 71), 2009: ('BAR', 'OLY', 86, 68), 2010: ('PAN', 'TEL', 78, 70),
    2011: ('OLY', 'CSK', 62, 61), 2012: ('OLY', 'MAD', 100, 88), 2013: ('TEL', 'MAD', 98, 86), 2014: ('MAD', 'OLY', 78, 59),
    2015: ('CSK', 'ULK', 101, 96), 2016: ('ULK', 'OLY', 80, 64), 2017: ('MAD', 'ULK', 85, 80), 2018: ('CSK', 'IST', 91, 83),
    2020: ('IST', 'BAR', 86, 81), 2021: ('IST', 'MAD', 58, 57), 2022: ('MAD', 'OLY', 79, 78), 2023: ('PAN', 'MAD', 95, 80),
    2024: ('ULK', 'MCO', 81, 70), 2025: ('OLY', 'MAD', 92, 85),
}


def test_every_final():
    assert set(FINALS) == {s for s in PLAYED if s <= 2025}
    for s, (champion, second, a, b) in FINALS.items():
        row = sh.index_row(s, sh.season_series(box(s), True), False)
        assert (row['champion'], row['runner_up'], row['score']) == (champion, second, [a, b]), s


def test_finals_agree_with_the_coach_pages_rule():
    for s in PLAYED:
        final = sh.season_series(box(s), True)['final']
        assert final['games'][0]['gamecode'] == coach_pages.final_game(box(s)[box(s)['phase'] == 'FF']), s


def test_every_season_has_a_consistent_bracket():
    for s in PLAYED:
        series = sh.season_series(box(s), True)
        assert set(series) - {'third'} == {'qf1', 'qf2', 'qf3', 'qf4', 'sf1', 'sf2', 'final'}, s
        for slot, e in series.items():
            need = {'best_of_5': 3, 'best_of_3': 2, 'single_game': 1}[e['format']]
            side = 'high' if e['winner'] == e['high_seed']['team'] else 'low'
            assert e['id'] == slot and e['status'] == 'completed'
            assert e['wins'][side] == need > e['wins']['low' if side == 'high' else 'high'], (s, slot)
            assert sum(e['wins'].values()) == len(e['games'])
            assert e['games'][0]['home'] == e['high_seed']['team'], (s, slot)
            assert [g['date'] for g in e['games']] == sorted(g['date'] for g in e['games'])
            teams = {e['high_seed']['team'], e['low_seed']['team']}
            assert set(e['players']) == teams and all(len(p) == 5 for p in e['players'].values()), (s, slot)
            assert all({m['home'], m['away']} == teams and m['phase'] in ('RS', 'TS') for m in e['rs_h2h'])
        for sf, qfs in (('sf1', ('qf1', 'qf4')), ('sf2', ('qf2', 'qf3'))):
            assert [series[q]['winner'] for q in qfs] == [series[sf]['high_seed']['team'], series[sf]['low_seed']['team']]
        assert series['sf1']['games'][0]['gamecode'] < series['sf2']['games'][0]['gamecode']
        assert {series['sf1']['winner'], series['sf2']['winner']} == {
            series['final']['high_seed']['team'], series['final']['low_seed']['team']}
        assert ('third' in series) == (s < 2025) or s > 2025, s


def test_formats():
    assert {s for s in PLAYED if sh.season_series(box(s), True)['qf1']['format'] == 'best_of_3'} == {2007}


def test_latest_season_equals_its_dashboard():
    series = sh.season_series(box(2025), True)
    assert set(series) == set(DASH)
    for slot, d in DASH.items():
        e = series[slot]
        for k in ('id', 'round', 'label', 'format', 'status', 'winner', 'wins'):
            assert e[k] == d[k], (slot, k)
        assert [e[k]['team'] for k in ('high_seed', 'low_seed')] == [d[k]['team'] for k in ('high_seed', 'low_seed')]
        played = [g for g in d['games'] if g['status'] == 'completed']
        assert [{**g, 'date': ''} for g in e['games']] == [{**g, 'date': ''} for g in played]
        keys = ('round', 'home', 'away', 'home_score', 'away_score', 'winner')
        # the dashboard lists them by round, which is not the playing order of a postponed game
        assert sorted([m[k] for k in keys] for m in e['rs_h2h']) == [[m[k] for k in keys] for m in d['rs_h2h']]
        assert [m['date'] for m in e['rs_h2h']] == sorted(m['date'] for m in e['rs_h2h'])


def test_teams_of_every_season_have_a_colour_and_a_name():
    js = (ROOT / 'docs' / 'constants.js').read_text(encoding='utf-8')
    colours, names = (js.split(f'const {n} = {{', 1)[1].split('};', 1)[0] for n in ('TEAM_COLORS', 'TEAM_NAMES'))
    teams = {t for s in PLAYED for e in sh.season_series(box(s), True).values() for t in e['players']}
    assert {t for t in teams if f'{t}:' not in colours or f'{t}:' not in names} == set()


# ── Season in progress (2025-26 cut at a game code) ──

def test_no_playoff_games():
    assert sh.season_series(before(box(2025), 384), False) == {}       # the play-in is not a series
    assert sh.season_series(box(2019), True) == {}
    assert sh.index_row(2019, {}, False) == {'season': 2019, 'played': False}


def test_quarterfinals_under_way():
    series = sh.season_series(before(box(2025), 396), False)
    assert list(series) == ['qf1', 'qf2', 'qf3', 'qf4']
    assert [series[q]['games'][0]['gamecode'] for q in series] == [384, 385, 386, 387]
    by_team = {e['high_seed']['team']: e for e in series.values()}
    assert by_team['OLY']['status'] == 'completed' and by_team['OLY']['winner'] == 'OLY'
    assert by_team['PAM']['status'] == 'in_progress' and by_team['PAM']['winner'] is None
    assert by_team['PAM']['wins'] == {'high': 1, 'low': 2} and by_team['PAM']['format'] == 'best_of_5'
    row = sh.index_row(2025, series, False)
    assert row == {'season': 2025, 'champion': None, 'runner_up': None, 'score': None, 'dash': False}


def test_final_four_under_way():
    one = sh.season_series(before(box(2025), 405), False)
    assert 'sf1' in one and 'sf2' not in one
    both = sh.season_series(before(box(2025), 406), False)
    assert 'final' not in both and both['qf1']['winner'] == 'OLY' and both['qf4']['winner'] == 'ULK'


def test_third_place_played_and_final_not():
    pg = box(2024)
    series = sh.season_series(pg[pg['gamecode'] != 330], False)
    assert 'final' not in series and series['third']['winner'] == 'OLY' and series['third']['label'] == 'Third place'


def test_completed_season_with_a_missing_game_is_an_error():
    with pytest.raises(ValueError, match='sf1, sf2'):
        sh.season_series(before(box(2025), 406), True)
    pg = box(2025)
    with pytest.raises(ValueError, match='quarterfinals won by'):
        sh.season_series(pg[pg['gamecode'] != 403], True)       # PAM-PAN tied 2-2


# ── Players ──

def players(rows):
    """rows: (gamecode, code, pir, pts[, minutes])"""
    return pd.DataFrame([{'gamecode': r[0], 'team': 'AAA', 'player_id': r[1], 'player_name': 'X, ' + r[1],
                          'pir': r[2], 'pts': r[3], 'reb': 1, 'ast': 2, 'minutes': (list(r) + [20.0])[4]} for r in rows])


def test_top_players_need_half_of_the_games():
    pg = players([(1, 'a', 10, 5), (2, 'a', 11, 6), (3, 'a', 12, 7), (1, 'b', 40, 30), (1, 'c', 20, 9), (2, 'c', 20, 9),
                  (1, 'd', 50, 9), (2, 'd', 50, 9, 0.0)])
    top = sh.top_players(pg, 'AAA', [1, 2, 3])
    assert [p['code'] for p in top] == ['c', 'a']       # b and d played one game of three
    assert top[1] == {'code': 'a', 'name': 'X, a', 'gp': 3, 'min': 20.0, 'pts': 6.0, 'reb': 1.0, 'ast': 2.0, 'pir': 11.0}


def test_top_players_ties_by_points_then_code():
    pg = players([(1, 'b', 10, 5), (1, 'a', 10, 5), (1, 'c', 10, 9)] + [(1, f'z{i}', 1, 1) for i in range(5)])
    assert [p['code'] for p in sh.top_players(pg, 'AAA', [1])] == ['c', 'a', 'b', 'z0', 'z1']


# ── build_series.py ──

@pytest.fixture
def small(tmp_path, monkeypatch):
    """Cache with 2019 and 2024 complete and 2025 as the current season."""
    monkeypatch.setattr(bs, 'ALL_SEASONS', [2019, 2024, 2025])
    monkeypatch.setattr(bs, 'CURRENT_SEASON', 2025)
    for s in (2019, 2024, 2025):
        box(s).to_csv(tmp_path / f'player_games_{s}.csv', index=False)
    (tmp_path / 'archive' / '2024').mkdir(parents=True)
    (tmp_path / 'archive' / '2024' / 'dashboard.json').write_text('{}')
    return tmp_path


def run(d):
    return bs.main(['--cache-dir', str(d), '--archive-dir', str(d / 'archive'), '--out', str(d / 'out')])


def index(d):
    return json.loads((d / 'out' / 'index.json').read_text(encoding='utf-8'))['seasons']


def test_build_writes_seasons_and_index_and_is_idempotent(small, capsys):
    assert run(small) == 0
    assert sorted(p.name for p in (small / 'out').iterdir()) == ['2024.json', '2025.json', 'index.json']
    assert [r['season'] for r in index(small)] == [2025, 2024, 2019]
    assert [r.get('dash') for r in index(small)] == [False, True, None]
    assert '3 file(s) changed' in capsys.readouterr().out
    assert run(small) == 0
    assert ' 0 file(s) changed' in capsys.readouterr().out


def test_current_season_before_its_playoffs_has_no_file_and_no_row(small):
    before(box(2025), 384).to_csv(small / 'player_games_2025.csv', index=False)
    assert run(small) == 0 and not (small / 'out' / '2025.json').exists()
    assert [r['season'] for r in index(small)] == [2024, 2019]
    (small / 'player_games_2025.csv').unlink()
    assert run(small) == 0


def test_missing_completed_season_writes_nothing(small, capsys):
    (small / 'player_games_2024.csv').unlink()
    assert run(small) == 1 and not (small / 'out').exists()
    assert 'player_games_2024.csv is missing' in capsys.readouterr().err


def test_completed_season_with_a_missing_final_writes_nothing(small, capsys):
    pg = box(2024)
    pg[pg['gamecode'] != 330].to_csv(small / 'player_games_2024.csv', index=False)
    assert run(small) == 1 and not (small / 'out').exists()
    assert '2024: 4 quarterfinals' in capsys.readouterr().err


@pytest.mark.parametrize('content', ['season,gamecode\n2025,1\n', '', None])
def test_a_problem_in_the_current_season_keeps_its_old_file(small, capsys, content):
    assert run(small) == 0
    old = (small / 'out' / '2025.json').read_bytes()
    path = small / 'player_games_2025.csv'
    path.unlink() if content is None else path.write_text(content)
    assert run(small) == 0
    assert 'WARNING 2025' in capsys.readouterr().out
    assert (small / 'out' / '2025.json').read_bytes() == old and index(small)[0]['champion'] == 'OLY'


@pytest.mark.parametrize('old', ['[]', '{', '{"series": {"final": {"winner": "OLY", "games": []}}}'])
def test_a_damaged_old_file_never_stops_the_refresh(small, capsys, old):
    assert run(small) == 0
    (small / 'out' / '2025.json').write_text(old)
    (small / 'player_games_2025.csv').write_text('')
    assert run(small) == 0
    assert 'old file unusable' in capsys.readouterr().out
    assert [r['season'] for r in index(small)] == [2024, 2019]


def test_committed_files_are_current():
    """docs/data/series of the completed seasons is what the box scores give."""
    out = ROOT / 'docs' / 'data' / 'series'
    for s in PLAYED:
        assert json.loads((out / f'{s}.json').read_text(encoding='utf-8')) == {
            'season': s, 'series': sh.season_series(box(s), True)}, s
    rows = {r['season']: r for r in json.loads((out / 'index.json').read_text(encoding='utf-8'))['seasons']}
    assert set(COMPLETED_SEASONS) <= set(rows)
    assert rows[2025]['dash'] is True and rows[2024]['dash'] is False and rows[2019] == {'season': 2019, 'played': False}
