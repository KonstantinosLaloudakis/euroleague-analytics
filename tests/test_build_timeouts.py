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
