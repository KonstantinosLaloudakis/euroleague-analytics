import json
from datetime import datetime

from oracle_forecasts import (display_forecast, forecast_files, official_forecasts,
                              played_pairs, round_to_forecast)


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
    backtest = [{'GameCode': 7, 'Home': 'OLY', 'Away': 'PAN', 'Src': 'bt'},
                {'GameCode': 9, 'Home': 'MAD', 'Away': 'BAR', 'Src': 'bt'}]
    live = [{'GameCode': 7, 'Home': 'OLY', 'Away': 'PAN', 'Src': 'live'}]
    merged = merge_records(backtest, live)
    assert sorted((r['Home'], r['Src']) for r in merged) == [('MAD', 'bt'), ('OLY', 'live')]


def _schedule(last=4):
    """Rounds of four games: two on day 7r and two the day after (November 2026)."""
    rounds = {(r - 1) * 4 + i: r for r in range(1, last + 1) for i in range(1, 5)}
    return rounds, {c: datetime(2026, 11, 7 * r - 6 + (c - 1) % 4 // 2) for c, r in rounds.items()}


def test_round_to_forecast_stays_until_the_round_is_over():
    rounds, dates = _schedule()
    day2 = datetime(2026, 11, 9)
    # half of round 2 played: four teams on 2, four on 1, in either order
    for gp in ([2] * 4 + [1] * 4, [1] * 4 + [2] * 4):
        assert round_to_forecast(gp, rounds, dates, set(range(1, 7)), day2) == 2
    # more than half played
    assert round_to_forecast([2] * 6 + [1] * 2, rounds, dates, set(range(1, 8)), day2) == 2
    assert round_to_forecast([2] * 8, rounds, dates, set(range(1, 9)), day2) == 3
    assert round_to_forecast([0] * 8, rounds, dates, set(), day2) == round_to_forecast([], {}, {}, set(), day2) == 1


def test_round_to_forecast_ignores_postponed_games():
    rounds, dates = _schedule()
    played = set(range(1, 8))                  # game 8 of round 2 is missing
    gp = [2] * 6 + [1] * 2
    dates[8] = datetime(2026, 11, 25)          # moved past the start of round 3
    assert round_to_forecast(gp, rounds, dates, played, datetime(2026, 11, 10)) == 3
    dates[8] = datetime(2026, 11, 9)           # not moved yet, but its day has passed
    assert round_to_forecast(gp, rounds, dates, played, datetime(2026, 11, 10)) == 3


def test_round_to_forecast_after_the_last_round():
    rounds, dates = _schedule(2)
    assert round_to_forecast([2] * 8, rounds, dates, set(range(1, 9)), datetime(2026, 11, 20)) == 3


def test_a_playoff_rematch_leaves_the_regular_season_forecast_alone(tmp_path, monkeypatch):
    """Game 7 (round 1) and game 385 (playoffs): the same teams on the same court, different winners."""
    import pandas as pd
    import oracle_accuracy_tracker as tracker
    monkeypatch.chdir(tmp_path)
    game = {'LocalTeam': 'OLY', 'RoadTeam': 'PAN', 'RoadScore': 80}
    pd.DataFrame([{**game, 'GameCode': 7, 'LocalScore': 90, 'Winner': 'OLY'},
                  {**game, 'GameCode': 385, 'LocalScore': 70, 'Winner': 'PAN'}]).to_json('mvp_game_results.json',
                                                                                        orient='records')
    (tmp_path / f'schedule_{tracker.CURRENT_SEASON}.json').write_text(json.dumps(
        [{'gamecode': 'E_7', 'round': 'RS', 'gameday': '1'}, {'gamecode': 'E_385', 'round': 'PO', 'gameday': '41'}]))
    rounds = tmp_path / 'outputs' / 'rounds'
    rounds.mkdir(parents=True)
    _write(rounds, 'oracle_forecast_round_1.json', [('OLY', 'PAN', 60)])
    live = tracker.load_oracle_forecasts()
    assert [(r['GameCode'], r['ActualWinner'], r['Correct']) for r in live] == [(7, 'OLY', True)]
    backtest = [{'GameCode': 7, 'Src': 'bt'}, {'GameCode': 385, 'Src': 'bt'}]
    assert [r['GameCode'] for r in tracker.merge_records(backtest, live)] == [385, 7]


def test_schedule_dates_keep_both_meetings(tmp_path, monkeypatch):
    import export_dashboard_data as export
    monkeypatch.chdir(tmp_path)
    item = ('<item><gameday>{}</gameday><homecode>OLY</homecode><awaycode>PAN</awaycode>'
            '<date>{}</date><startime>20:00</startime></item>')
    (tmp_path / f'official_schedule_{export.S}.xml').write_text(
        '<schedule>' + item.format(1, 'Oct 01, 2026') + item.format(41, 'Apr 28, 2027') + '</schedule>')
    dates = export.parse_schedule_dates()
    assert dates[('1', 'OLY', 'PAN')]['date'] == 'Oct 01, 2026'
    assert dates[('41', 'OLY', 'PAN')]['date'] == 'Apr 28, 2027'
