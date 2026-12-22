import json

import pandas as pd

import build_timeouts as bt

LEAGUE = {b: {'to': [0, 0, 0], 'no': [0, 0, 0]} for b in bt.timeouts.BUCKETS}


def test_default_run_rebuilds_the_current_season_only(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(bt.garbage_time, 'model_wp', lambda: None)
    monkeypatch.setattr(bt, 'ALL_SEASONS', [2013, 2014, 2015])
    monkeypatch.setattr(bt, 'CURRENT_SEASON', 2015)

    def fake(season, wp, cache_dir, names):
        seen.append(season)
        return {'season': season, 'approx': False, 'rows': [], 'league': LEAGUE}
    monkeypatch.setattr(bt, 'build_season', fake)
    args = ['--out', str(tmp_path), '--cache-dir', str(tmp_path)]
    assert bt.main(['--all'] + args) == 0
    assert seen == [2013, 2014, 2015]
    seen.clear()
    assert bt.main(args) == 0
    assert seen == [2015]
    assert json.loads((tmp_path / 'index.json').read_text())['seasons'] == [2015, 2014, 2013]


def test_build_season_takes_coach_codes_by_side(tmp_path, monkeypatch):
    rows = [(7, i, team, ptype, clock, a, b, 1, 'P') for i, (team, ptype, clock, a, b) in enumerate([
        ('HOM', '2FGM', '09:30', 2, None), ('AWY', '2FGM', '09:10', 2, 2), ('HOM', '2FGM', '08:50', 4, 2)])]
    pd.DataFrame(rows, columns=['Gamecode', 'NUMBEROFPLAY', 'CODETEAM', 'PLAYTYPE', 'MARKERTIME', 'POINTS_A', 'POINTS_B',
                                'PERIOD', 'PLAYER_ID']).to_csv(tmp_path / 'pbp.csv', index=False)
    (tmp_path / 'coaches_2010.json').write_text(json.dumps({'7': {'ka': 'WBC', 'kb': '', 'ca': 'X, Y', 'cb': ''}}))
    monkeypatch.setattr(bt, 'pbp_source', lambda s: str(tmp_path / 'pbp.csv'))
    monkeypatch.setattr(bt, '_garbage_rows', lambda g, wp: [False] * len(g))
    s = bt.build_season(2010, None, str(tmp_path), {'WBC': 'Zeljko Obradovic'})
    assert [(r['team'], r['coach'], r['name']) for r in s['rows']] == [
        ('AWY', None, None), ('HOM', 'WBC', 'Zeljko Obradovic')]
