import json

import build_timeouts as bt


def test_game_coaches_entry_present():
    e = {'a': 'AAA', 'b': 'BBB', 'ca': 'X, A', 'cb': 'Y, B'}
    assert bt._game_coaches(e, 'AAA', 'BBB') == {'a': 'AAA', 'b': 'BBB', 'ca': 'X, A', 'cb': 'Y, B'}


def test_game_coaches_entry_swapped():
    e = {'a': 'BBB', 'b': 'AAA', 'ca': 'Y, B', 'cb': 'X, A'}
    assert bt._game_coaches(e, 'AAA', 'BBB') == {'a': 'AAA', 'b': 'BBB', 'ca': 'X, A', 'cb': 'Y, B'}


def test_game_coaches_code_mismatch_is_positional():
    e = {'a': 'HHH', 'b': 'GGG', 'ca': 'X, A', 'cb': 'Y, B'}
    assert bt._game_coaches(e, 'AAA', 'BBB') == {'a': 'AAA', 'b': 'BBB', 'ca': 'X, A', 'cb': 'Y, B'}


def test_game_coaches_missing_entry():
    assert bt._game_coaches(None, 'AAA', 'BBB') == {'a': 'AAA', 'b': 'BBB', 'ca': None, 'cb': None}


def test_all_coach_names_spans_seasons(tmp_path):
    (tmp_path / 'coaches_2015.json').write_text(json.dumps({'1': {'a': 'A', 'b': 'B', 'ca': 'MRSIC, VELJKO', 'cb': ''}}))
    (tmp_path / 'coaches_2016.json').write_text(json.dumps({'1': {'a': 'A', 'b': 'B', 'ca': 'VELJKO MRSIC', 'cb': ''}}))
    keys, names = bt.all_coach_names(str(tmp_path))
    assert keys['VELJKO MRSIC'] == 'MRSIC|V' and names == {'MRSIC|V': 'Veljko Mrsic'}


def test_coach_report_cli(tmp_path, capsys):
    (tmp_path / 'coaches_2016.json').write_text(json.dumps({
        '1': {'a': 'GAL', 'b': 'B', 'ca': 'ATAMAN, ERGIN', 'cb': ''},
        '2': {'a': 'GAL', 'b': 'B', 'ca': 'ATAMAN, HALIL ERGIN', 'cb': ''}}))
    assert bt.main(['--coach-report', '--cache-dir', str(tmp_path), '--out', str(tmp_path / 'out')]) == 0
    out = capsys.readouterr().out
    assert 'ATAMAN|H' in out and 'ATAMAN|E' in out and not (tmp_path / 'out').exists()


def test_default_run_rebuilds_every_coach_season(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(bt.garbage_time, 'model_wp', lambda: None)
    monkeypatch.setattr(bt, 'ALL_SEASONS', [2013, 2014, 2015, 2016, 2017])

    def fake(season, wp, cache_dir, keys, names):
        seen.append(season)
        return {'season': season, 'approx': False, 'rows': [],
                'league': {b: {'to': [0, 0, 0], 'no': [0, 0, 0]} for b in bt.timeouts.BUCKETS}}
    monkeypatch.setattr(bt, 'build_season', fake)
    assert bt.main(['--out', str(tmp_path), '--cache-dir', str(tmp_path)]) == 0
    assert seen == [2015, 2016, 2017]
    seen.clear()
    assert bt.main(['--all', '--out', str(tmp_path), '--cache-dir', str(tmp_path)]) == 0
    assert seen == [2013, 2014, 2015, 2016, 2017]
