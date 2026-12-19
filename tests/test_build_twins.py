import json

import pandas as pd

import build_twins
import player_games

DEFAULTS = dict(gamecode=1, date='2020-10-01', phase='RS', round=1, team='AAA', opp='ZZZ', home=1,
                won=1, team_pts=80, opp_pts=70, player_id='P1', player_name='Player One', starter=1,
                minutes=30.0, pts=10, fg2m=3, fg2a=6, fg3m=1, fg3a=3, ftm=1, fta=2, oreb=1, dreb=3, reb=4,
                ast=2, stl=1, tov=2, blk=0, blk_against=0, pf=2, fd=3, pir=10, plus_minus=0)

# (player_id, name, per-game overrides): varied so z-scores are not all zero
PLAYERS = [('A', 'Alpha, A', dict(pts=20, ast=1)), ('B', 'Bravo, B', dict(pts=12, ast=5)),
           ('C', 'Charlie, C', dict(pts=8, ast=3, reb=7)), ('D', 'Delta, D', dict(pts=15, ast=2, tov=4))]


def _season_csv(path, season, players=PLAYERS, n=16):
    rows = []
    for pid, name, kw in players:
        for g in range(n):
            rows.append({**DEFAULTS, 'season': season, 'player_id': pid, 'player_name': name,
                         'gamecode': g + 1, 'date': f'{season}-10-{g + 1:02d}', **kw})
    pd.DataFrame(rows)[player_games.COLUMNS].to_csv(path, index=False)


def _setup(tmp_path, with_current=True):
    _season_csv(tmp_path / 'player_games_2020.csv', 2020)
    _season_csv(tmp_path / 'player_games_2021.csv', 2021, [(p, n, dict(kw, pts=kw['pts'] + 2)) for p, n, kw in PLAYERS])
    if with_current:
        _season_csv(tmp_path / 'player_games_2022.csv', 2022)
    career = tmp_path / 'career.json'
    career.write_text(json.dumps({'index': [], 'players': {'B': {'name': 'Career Bravo'}}}), encoding='utf-8')
    return dict(csv_glob=str(tmp_path / 'player_games_*.csv'), career_path=str(career),
                out_dir=str(tmp_path / 'twins'), completed=[2020, 2021])


def test_build_writes_player_files_and_index(tmp_path):
    kw = _setup(tmp_path)
    report = build_twins.build(**kw)
    out = tmp_path / 'twins'
    assert report['players'] == 4 and report['written'] == 5
    assert report['seasons'] == [2020, 2021, 2022]
    for code in 'ABCD':
        assert (out / f'{code}.json').exists()
    index = json.loads((out / 'index.json').read_text(encoding='utf-8'))
    assert index['seasons'] == [2020, 2021, 2022]
    assert index['candidate_seasons'] == [2020, 2021]
    assert index['scale_d'] > 0 and len(index['features']) == 16
    a = json.loads((out / 'A.json').read_text(encoding='utf-8'))
    assert a['code'] == 'A' and set(a['seasons']) == {'2020', '2021', '2022'}
    twins = a['seasons']['2022']['twins']
    assert 1 <= len(twins) <= 5
    assert all(t['code'] != 'A' and isinstance(t['score'], int) for t in twins)
    names = {t['code']: t['name'] for s in a['seasons'].values() for t in s['twins']}
    assert names['B'] == 'Career Bravo'
    assert names['C'] == 'Charlie, C'
    assert set(twins[0]['line']) == {'ppg', 'rpg', 'apg'}


def test_build_prunes_and_is_idempotent(tmp_path):
    kw = _setup(tmp_path)
    out = tmp_path / 'twins'
    out.mkdir()
    (out / 'ZZZ.json').write_text('{}')
    first = build_twins.build(**kw)
    assert first['removed'] == 1
    assert not (out / 'ZZZ.json').exists() and (out / 'index.json').exists()
    second = build_twins.build(**kw)
    assert second['written'] == 0 and second['removed'] == 0
    assert second['unchanged'] == 5


def test_build_no_current_season_rows(tmp_path):
    kw = _setup(tmp_path, with_current=False)
    report = build_twins.build(**kw)
    assert report['seasons'] == [2020, 2021]
    a = json.loads((tmp_path / 'twins' / 'A.json').read_text(encoding='utf-8'))
    assert '2022' not in a['seasons']


def test_build_refuses_to_prune_when_no_profiles(tmp_path):
    import pytest
    out = tmp_path / 'twins'
    out.mkdir()
    (out / 'X.json').write_text('{}', encoding='utf-8')
    with pytest.raises(SystemExit):
        build_twins.build(csv_glob=str(tmp_path / 'nothing_*.csv'), career_path=str(tmp_path / 'c.json'),
                          out_dir=str(out), completed=[2020])
    assert (out / 'X.json').exists()
