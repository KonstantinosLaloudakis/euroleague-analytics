import json
from pathlib import Path

import pandas as pd

import build_percentiles
from player_games import COLUMNS
from season_config import CURRENT_SEASON


def _write_csv(path, season, players):
    """players: {player_id: (name, pts)}; five games each so everyone qualifies."""
    base = {c: 0 for c in COLUMNS}
    base.update(phase='RS', round=1, team='AAA', opp='BBB', minutes=20.0, fg2a=4, fg2m=2, season=season)
    rows = []
    for pid, (name, pts) in players.items():
        for g in range(5):
            rows.append({**base, 'player_id': pid, 'player_name': name, 'pts': pts, 'gamecode': g + 1,
                         'date': f'{season + 1}-01-{g + 1:02d}'})
    pd.DataFrame(rows)[COLUMNS].to_csv(path, index=False)


def _setup(tmp_path, career=None, dashboard=None):
    d = tmp_path / 'cache'
    d.mkdir()
    _write_csv(d / 'player_games_2019.csv', 2019, {'001': ('ONE, PLAYER', 10), '002': ('TWO, PLAYER', 20)})
    _write_csv(d / f'player_games_{CURRENT_SEASON}.csv', CURRENT_SEASON,
               {'001': ('ONE, PLAYER', 15), 'B9': ('NINE, PLAYER', 25)})
    cp = tmp_path / 'career.json'
    cp.write_text(json.dumps({'players': career or {}}), encoding='utf-8')
    dp = tmp_path / 'dashboard.json'
    if dashboard is not None:
        dp.write_text(json.dumps(dashboard), encoding='utf-8')
    return dict(csv_glob=str(d / 'player_games_*.csv'), career_path=str(cp), dashboard_path=str(dp),
                out_dir=str(tmp_path / 'out'))


def _load(tmp_path, season):
    return json.loads((tmp_path / 'out' / f'{season}.json').read_text(encoding='utf-8'))


def test_writes_one_file_per_season(tmp_path):
    kw = _setup(tmp_path)
    r = build_percentiles.main(**kw)
    assert r['written'] == 2
    assert _load(tmp_path, 2019)['peers']['all'] == 2
    assert _load(tmp_path, CURRENT_SEASON)['peers']['all'] == 2
    assert _load(tmp_path, 2019)['peers']['all_range'] == '2019-20 to 2019-20'


def test_every_published_season_ranks_fouls_drawn():
    import percentiles as P
    from season_config import ALL_SEASONS
    files = [Path('docs/data/percentiles') / f'{s}.json' for s in ALL_SEASONS]
    files = [f for f in files if f.exists()]
    assert files
    for f in files:
        d = json.loads(f.read_text(encoding='utf-8'))
        assert d['stats'] == P.STATS, f.name
        i = d['stats'].index('fd')
        assert all(len(p['v']) == len(P.STATS) and p['v'][i] is not None for p in d['players'].values()), f.name
        assert max(p['v'][i] for p in d['players'].values() if p['ok']) > 4, f.name


def test_second_run_unchanged(tmp_path):
    kw = _setup(tmp_path)
    build_percentiles.main(**kw)
    before = {s: (tmp_path / 'out' / f'{s}.json').read_bytes() for s in (2019, CURRENT_SEASON)}
    r = build_percentiles.main(**kw)
    assert r['written'] == 0 and r['unchanged'] == 2
    assert before == {s: (tmp_path / 'out' / f'{s}.json').read_bytes() for s in (2019, CURRENT_SEASON)}


def test_alias_maps_box_code(tmp_path):
    kw = _setup(tmp_path, career={'P009': {'name': 'NINE, PLAYER', 'seasons': []}})
    build_percentiles.main(**kw)
    players = _load(tmp_path, CURRENT_SEASON)['players']
    assert 'P009' in players and 'B9' not in players


def test_dashboard_missing_or_other_season(tmp_path):
    kw = _setup(tmp_path)
    r = build_percentiles.main(**kw)
    cur = _load(tmp_path, CURRENT_SEASON)
    assert r['impact'] is False and 'impact' not in cur
    assert all('pos' not in p for p in cur['players'].values())
    (tmp_path / 'b').mkdir()
    kw = _setup(tmp_path / 'b',
                dashboard={'season': CURRENT_SEASON - 1, 'player_stats': [{'code': '001', 'position': 'Guard'}]})
    r = build_percentiles.main(**kw)
    assert r['impact'] is False and 'impact' not in _load(tmp_path / 'b', CURRENT_SEASON)


def test_dashboard_current_adds_impact(tmp_path):
    dash = {'season': CURRENT_SEASON,
            'player_stats': [{'code': '001', 'position': 'Guard', 'wpa': 1.0, 'mvp_score': 50.0},
                             {'code': 'B9', 'position': 'Forward', 'wpa': 2.0, 'mvp_score': 60.0}],
            'rapm': [{'player': 'ONE, PLAYER', 'RAPM': 1.0}, {'player': 'Mystery, Man', 'RAPM': 2.0}],
            'tpm': [{'player': 'NINE, PLAYER', 'tpm_40': 3.0}]}
    kw = _setup(tmp_path, dashboard=dash)
    r = build_percentiles.main(**kw)
    cur = _load(tmp_path, CURRENT_SEASON)
    assert r['impact'] is True and r['unmatched_impact'] == ['Mystery, Man']
    assert cur['impact'] == ['rapm', 'wpa', 'tpm40', 'mvp']
    assert cur['peers']['position'] == {'Guard': 1, 'Forward': 1}
    p = cur['players']['001']
    assert p['pos'] == 'Guard' and p['iv'][0] == 1.0 and 'is' in p and 'p' in p


def test_a_retired_namesake_does_not_stop_an_alias(tmp_path):
    kw = _setup(tmp_path, career={'P009': {'name': 'NINE, PLAYER', 'seasons': [{'season_code': f'E{CURRENT_SEASON}'}]},
                                  'OLD': {'name': 'NINE, PLAYER', 'seasons': [{'season_code': 'E2001'}]}})
    build_percentiles.main(**kw)
    players = _load(tmp_path, CURRENT_SEASON)['players']
    assert 'P009' in players and 'B9' not in players
