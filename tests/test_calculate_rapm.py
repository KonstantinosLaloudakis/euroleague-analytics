import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import calculate_rapm

KEYS = {'code', 'player', 'team', 'RAPM', 'ORAPM', 'DRAPM', 'RAPM_basic', 'prior',
        'est_minutes', 'possessions', 'RAPM_Rank'}


def _fit_frame(codes, rapms):
    return pd.DataFrame({'code': codes, 'rapm': rapms, 'orapm': 1.0, 'drapm': 0.5,
                         'rapm_basic': 0.2, 'prior': 0.1, 'poss': [800.4] * len(codes)})


def _box(rows):
    return pd.DataFrame([dict(gamecode=g, date=d, **r) for g, d, r in rows])


def test_rapm_rows_fields_and_filter():
    box = _box([
        (1, '2026-01-01', dict(player_id='A', player_name='ALPHA, A', team='OLY', minutes=300.4)),
        (1, '2026-01-01', dict(player_id='B', player_name='BETA, B', team='PAN', minutes=400.0)),
        (1, '2026-01-01', dict(player_id='C', player_name='GAMMA, C', team='BAR', minutes=90.0)),
        (1, '2026-01-01', dict(player_id='D', player_name='DELTA, D', team='BAR', minutes=110.0)),
    ])
    rows = calculate_rapm.rapm_rows(_fit_frame(['A', 'B', 'C', 'D'], [1.0, 3.0, 9.0, 0.5]), box)
    assert [r['code'] for r in rows] == ['B', 'A', 'D']
    assert all(set(r) == KEYS for r in rows)
    assert [r['RAPM_Rank'] for r in rows] == [1, 2, 3]
    assert rows[1]['est_minutes'] == 300.0 and rows[1]['possessions'] == 800.0
    assert rows[0]['RAPM_basic'] == 0.2


def test_rapm_rows_uses_box_name_and_most_minutes_team():
    box = _box([
        (1, '2026-01-01', dict(player_id='A', player_name='OLD NAME', team='OLY', minutes=100.0)),
        (2, '2026-01-08', dict(player_id='A', player_name='ALPHA, A', team='PAN', minutes=150.0)),
        (3, '2026-01-15', dict(player_id='A', player_name='ALPHA, A', team='OLY', minutes=120.0)),
    ])
    box.attrs['onoff_names'] = {'A': 'ON OFF NAME'}
    rows = calculate_rapm.rapm_rows(_fit_frame(['A'], [1.0]), box)
    assert rows[0]['player'] == 'ALPHA, A'
    assert rows[0]['team'] == 'OLY'
    assert rows[0]['est_minutes'] == 370.0


def test_missing_onoff_file_exits_zero_and_writes_nothing(tmp_path, capsys):
    out = tmp_path / 'out'
    out.mkdir()
    assert calculate_rapm.main(onoff_dir=str(tmp_path / 'none'), cache_dir=str(tmp_path / 'none'),
                               out_dir=str(out)) == 0
    assert os.listdir(out) == []
    assert 'skipping' in capsys.readouterr().out


def test_chart_filter_keeps_160_drops_140_official_minutes():
    import visualize_rapm
    df = pd.DataFrame({'player': ['A', 'B'], 'est_minutes': [160.0, 140.0]})
    assert list(visualize_rapm.chart_players(df)['player']) == ['A']
