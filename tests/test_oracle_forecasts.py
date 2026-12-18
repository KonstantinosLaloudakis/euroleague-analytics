import json

from oracle_forecasts import (display_forecast, forecast_files, official_forecasts,
                              played_pairs)


def _write(tmp_path, name, preds, candidates=()):
    (tmp_path / name).write_text(json.dumps({
        'round': 0,
        'predictions': [{'Local': h, 'Road': a, 'HomeWinProb': p} for h, a, p in preds],
        'mvp_candidates': list(candidates),
    }), encoding='utf-8')


def test_forecast_files_orders_by_issue_round(tmp_path):
    _write(tmp_path, 'oracle_forecast_round_18_R18.json', [])
    _write(tmp_path, 'oracle_forecast_round_18_R17.json', [])
    _write(tmp_path, 'oracle_forecast_round_17_R16.json', [])
    (tmp_path / 'oracle_forecast_round_17_R16.png').write_bytes(b'')
    files = forecast_files(str(tmp_path))
    assert [p.split('_')[-1] for p in files[18]] == ['R17.json', 'R18.json']
    assert official_forecasts(str(tmp_path))[18].endswith('oracle_forecast_round_18_R17.json')


def test_unsuffixed_files_count_as_earliest(tmp_path):
    _write(tmp_path, 'oracle_forecast_round_5_R5.json', [])
    _write(tmp_path, 'oracle_forecast_round_5.json', [])
    assert official_forecasts(str(tmp_path))[5].endswith('oracle_forecast_round_5.json')


def test_played_pairs():
    results = [{'LocalTeam': 'OLY', 'RoadTeam': 'PAN', 'LocalScore': 80, 'RoadScore': 70},
               {'LocalTeam': 'MAD', 'RoadTeam': 'BAR', 'LocalScore': 0, 'RoadScore': 0}]
    assert played_pairs(results) == {('OLY', 'PAN')}


def test_display_keeps_pre_round_for_played_and_refreshes_the_rest(tmp_path):
    _write(tmp_path, 'oracle_forecast_round_18_R17.json',
           [('OLY', 'PAN', 60), ('MAD', 'BAR', 55)], candidates=[{'Player': 'PRE'}])
    _write(tmp_path, 'oracle_forecast_round_18_R18.json', [('MAD', 'BAR', 70)],
           candidates=[{'Player': 'MID'}])
    data, target = display_forecast(str(tmp_path), played={('OLY', 'PAN')})
    assert target == 18
    probs = {(p['Local'], p['Road']): p['HomeWinProb'] for p in data['predictions']}
    assert probs == {('OLY', 'PAN'): 60, ('MAD', 'BAR'): 70}
    # Round-level picks stay with the pre-round forecast.
    assert data['mvp_candidates'] == [{'Player': 'PRE'}]


def test_display_uses_latest_round(tmp_path):
    _write(tmp_path, 'oracle_forecast_round_18_R17.json', [('OLY', 'PAN', 60)])
    _write(tmp_path, 'oracle_forecast_round_19_R18.json', [('MAD', 'BAR', 55)])
    data, target = display_forecast(str(tmp_path))
    assert target == 19 and data['predictions'][0]['Local'] == 'MAD'


def test_display_without_files(tmp_path):
    assert display_forecast(str(tmp_path)) == (None, None)


def test_tracker_counts_each_game_once():
    from oracle_accuracy_tracker import merge_records
    backtest = [{'Home': 'OLY', 'Away': 'PAN', 'Src': 'bt'}, {'Home': 'MAD', 'Away': 'BAR', 'Src': 'bt'}]
    live = [{'Home': 'OLY', 'Away': 'PAN', 'Src': 'live'}]
    merged = merge_records(backtest, live)
    assert sorted((r['Home'], r['Src']) for r in merged) == [('MAD', 'bt'), ('OLY', 'live')]
