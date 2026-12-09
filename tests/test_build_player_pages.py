import json
import os

import pandas as pd

import player_games
from build_player_pages import build
from fetch_player_career_stats import normalize_name


def _g(**kw):
    base = dict(season=2008, gamecode=1, date='2008-10-20', phase='RS', round=1, team='IST', opp='BAR',
                home=True, won=True, team_pts=80, opp_pts=70, player_id='P1', player_name='DOE, JOHN',
                starter=True, minutes=20.5, pts=10, fg2m=3, fg2a=4, fg3m=0, fg3a=0, ftm=1, fta=2, oreb=1,
                dreb=2, reb=3, ast=2, stl=1, tov=1, blk=0, blk_against=0, pf=2, fd=1, pir=12, plus_minus=5)
    base.update(kw)
    return base


SCHEDULE = [{'homecode': 'IST', 'hometeam': 'ANADOLU EFES ISTANBUL', 'awaycode': 'BAR', 'awayteam': 'FC BARCELONA'}]


def _setup(tmp_path, rows):
    cache = tmp_path / 'cache'
    cache.mkdir(exist_ok=True)
    pd.DataFrame([_g(**r) for r in rows], columns=player_games.COLUMNS).to_csv(
        cache / 'player_games_2008.csv', index=False)
    career = tmp_path / 'career.json'
    if not career.exists():
        career.write_text(json.dumps({
            'index': [{'code': 'P1', 'name': 'DOE, JOHN', 'current_team': 'IST', 'seasons': 1}],
            'players': {'P1': {'name': 'DOE, JOHN', 'image': None, 'position': '', 'nationality': '',
                               'seasons': [{'season': '2007-08', 'season_code': 'E2007', 'team_code': 'IST',
                                            'team_name': 'X', 'gp': 1, 'ppg': 1.0, 'rpg': 1.0,
                                            'oreb': 0.0, 'dreb': 0.0, 'apg': 1.0, 'spg': 0.0, 'bpg': 0.0,
                                            'tpg': 0.0, 'fg2_pct': None, 'fg3_pct': None, 'ft_pct': None,
                                            'pir': 1.0, 'fg2_made': 0.0, 'fg2_att': 0.0, 'fg3_made': 0.0,
                                            'fg3_att': 0.0, 'ft_made': 0.0, 'ft_att': 0.0}], 'career': {}}}}),
                          encoding='utf-8')
    return dict(players_dir=str(tmp_path / 'players'), career_path=str(career),
                index_path=str(tmp_path / 'index.json'), csv_glob=str(cache / 'player_games_*.csv'),
                schedule_loader=lambda s: SCHEDULE, search_path=str(tmp_path / 'search.json'))


ROWS = [{}, {'player_id': 'P2', 'player_name': 'ROE, RICHARD'}]


def test_build_writes_game_files_and_fills_gaps(tmp_path):
    kw = _setup(tmp_path, ROWS)
    rep = build(**kw)
    assert os.path.exists(tmp_path / 'players' / 'P1.json') and os.path.exists(tmp_path / 'players' / 'P2.json')
    assert rep['files_written'] == 2 and rep['new_players'] == 1 and rep['gap_rows'] == 2
    career = json.loads((tmp_path / 'career.json').read_text(encoding='utf-8'))
    assert any(s['season_code'] == 'E2008' for s in career['players']['P1']['seasons'])
    assert career['players']['P2']['seasons'][0]['team_name'] == 'Anadolu Efes Istanbul'
    assert [e['code'] for e in career['index']] == ['P1', 'P2']
    idx = json.loads((tmp_path / 'index.json').read_text(encoding='utf-8'))
    assert idx[normalize_name('ROE, RICHARD')] == 'P2'
    search = json.loads((tmp_path / 'search.json').read_text(encoding='utf-8'))
    assert 'P2' in {p['c'] for p in search['players']}


def test_build_is_idempotent(tmp_path):
    kw = _setup(tmp_path, ROWS)
    build(**kw)
    before = [(tmp_path / n).read_bytes() for n in ('career.json', 'index.json', 'search.json')]
    rep = build(**kw)
    assert rep['files_written'] == 0 and rep['gap_rows'] == 0
    assert before == [(tmp_path / n).read_bytes() for n in ('career.json', 'index.json', 'search.json')]


def test_build_skips_unchanged_files(tmp_path):
    kw = _setup(tmp_path, ROWS)
    build(**kw)
    p = tmp_path / 'players' / 'P1.json'
    os.utime(p, (1_000_000, 1_000_000))
    build(**kw)
    assert p.stat().st_mtime == 1_000_000


def test_build_reports_unknown_phase(tmp_path):
    kw = _setup(tmp_path, [{'phase': 'XX'}])
    assert 'XX' in build(**kw)['unknown_phases']


def test_build_applies_alias(tmp_path):
    kw = _setup(tmp_path, [{'player_id': 'P9', 'player_name': 'Doe, John'}])
    rep = build(**kw)
    assert rep['aliases'] == {'P9': 'P1'} and rep['new_players'] == 0
    assert os.path.exists(tmp_path / 'players' / 'P1.json')
    assert not os.path.exists(tmp_path / 'players' / 'P9.json')
