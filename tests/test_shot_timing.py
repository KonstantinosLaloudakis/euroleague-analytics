import json

import pandas as pd
import pytest

import build_shot_quality as bsq
import shot_timing as st


def _pbp(rows, period=1, gamecode=1):
    """rows: (clock, playtype, team, player); ids in file order."""
    return pd.DataFrame([{'Gamecode': gamecode, 'NUMBEROFPLAY': i + 1, 'CODETEAM': t, 'PLAYER_ID': f'P{p}' if p else None,
                          'PLAYTYPE': k, 'MARKERTIME': m, 'PERIOD': period, 'POINTS_A': None, 'POINTS_B': None}
                         for i, (m, k, t, p) in enumerate(rows)])


def _last(rows):
    return st.game_situations(_pbp(rows))[-1][3]


@pytest.mark.parametrize('rows,want', [
    ([('09:30', 'TO', 'AAA', 'a1'), ('09:30', 'ST', 'BBB', 'b1'), ('09:26', 'LAYUPMD', 'BBB', 'b2')], 'steal'),
    ([('09:30', 'ST', 'BBB', 'b1'), ('09:30', 'TO', 'AAA', 'a1'), ('09:26', '2FGA', 'BBB', 'b2')], 'steal'),
    ([('09:30', 'ST', 'BBB', 'b1'), ('09:25', '3FGA', 'BBB', 'b2')], 'break'),
    ([('09:30', 'D', 'BBB', 'b1'), ('09:27', '3FGA', 'BBB', 'b2')], 'break'),
    ([('09:30', 'D', 'BBB', 'b1'), ('09:21', '3FGA', 'BBB', 'b2')], 'other'),
    ([('09:30', 'D', 'BBB', 'b1'), ('09:09', '3FGA', 'BBB', 'b2')], 'late'),
    ([('09:30', '2FGM', 'AAA', 'a1'), ('09:08', '2FGA', 'BBB', 'b1')], 'other'),   # 22 s after a basket
    ([('09:30', '2FGM', 'AAA', 'a1'), ('09:07', '2FGA', 'BBB', 'b1')], 'late'),    # 23 s
    ([('09:30', '2FGA', 'AAA', 'a1'), ('09:29', 'O', 'AAA', 'a2'), ('09:27', '2FGM', 'AAA', 'a2')], 'putback'),
    ([('09:30', '2FGA', 'AAA', 'a1'), ('09:29', 'O', 'AAA', 'a2'), ('09:26', '3FGM', 'AAA', 'a3')], 'kickout'),
    ([('09:30', '2FGA', 'AAA', 'a1'), ('09:29', 'O', 'AAA', None), ('09:27', '3FGM', 'AAA', 'a3')], 'other'),
    ([('09:30', '2FGA', 'AAA', 'a1'), ('09:29', 'O', 'AAA', 'a2'), ('09:17', '3FGM', 'AAA', 'a3')], 'late'),
    ([('00:04', 'ST', 'BBB', 'b1'), ('00:02', 'LAYUPMD', 'BBB', 'b1')], 'buzzer'),  # the buzzer comes first
    ([('09:20', 'D', 'BBB', 'b1'), ('09:24', '2FGA', 'BBB', 'b2')], 'other'),       # clock ran backwards
])
def test_situation_of_the_last_shot(rows, want):
    assert _last([('10:00', 'BP', None, None), ('09:41', '2FGA', 'CCC', 'c1')] + rows) == want


@pytest.mark.parametrize('rows,want', [
    # the steal belongs to AAA's turnover, not to BBB's own two rows later
    ([('09:30', 'TO', 'AAA', 'a1'), ('09:29', 'ST', 'BBB', 'b1'), ('09:28', 'TO', 'BBB', 'b2'),
      ('09:26', '2FGA', 'AAA', 'a2')], 'other'),
    # the possession starts at the steal, also when its row comes first: 9 s is past a fast break
    ([('09:30', 'ST', 'BBB', 'b1'), ('09:25', 'TO', 'AAA', 'a1'), ('09:21', '2FGA', 'BBB', 'b2')], 'other'),
])
def test_start_and_clock_of_the_possession(rows, want):
    assert _last([('10:00', 'BP', None, None)] + rows) == want


@pytest.mark.parametrize('first', ['D', '2FGM'])
def test_after_its_own_free_throws_the_team_starts_again(first):
    """An unsportsmanlike foul: the same possession goes on, the shot clock does not."""
    team = 'BBB' if first == 'D' else 'AAA'
    rows = [('09:30', first, team, 'x1'), ('09:29', 'FTM', 'BBB', 'b1'), ('09:29', 'FTA', 'BBB', 'b1')]
    assert _last(rows + [('09:27', '2FGA', 'BBB', 'b2')]) == 'other'       # no fast break
    assert _last(rows + [('09:09', '2FGA', 'BBB', 'b2')]) == 'other'       # 20 s after the free throws, not late


def test_a_new_period_starts_afresh():
    g = pd.concat([_pbp([('00:05', 'ST', 'AAA', 'a1')], period=1),
                   _pbp([('09:58', '2FGA', 'AAA', 'a1')], period=2)], ignore_index=True)
    assert [r[3] for r in st.game_situations(g)] == ['other']


def test_minute_only_games_give_no_situations():
    assert st.game_situations(_pbp([('10:00', 'D', 'AAA', 'a1'), ('09:00', '2FGA', 'AAA', 'a1')] * 5)) == []


def test_season_table_sums_and_drops_unmatched_shots():
    pbp = _pbp([('09:41', 'ST', 'AAA', 'a1'), ('09:39', 'LAYUPMD', 'AAA', 'a1'), ('09:11', '3FGA', 'BBB', 'b1')])
    shots = pd.DataFrame({'Gamecode': 1, 'NUM_ANOT': [2, 3, 99], 'ID_ACTION': ['LAYUPMD', '3FGA', '3FGA'],
                          'code': ['a1', 'b1', 'b1'], 'made': [True, False, False], 'value': [2, 3, 3],
                          'zone': ['rim', 'three', 'three'], 'xpts': [1.2, 1.05, 1.05]})
    t = st.season_table(shots, pbp)
    assert (t['shots'], t['timed']) == (3, 2)
    assert t['rows']['steal']['rim'] == [1, 1, 0.6]
    assert t['rows']['late']['three'] == [1, 0, 0.35]
    assert t['rows']['buzzer']['mid'] == [0, 0, 0.0]
    assert st.season_table(pd.concat([shots, shots.assign(NUM_ANOT=[91, 92, 93])]), pbp) is None  # under half timed


def test_write_clock_keeps_other_seasons_and_survives_nothing_new(tmp_path):
    a, b = {'shots': 1, 'timed': 1, 'rows': {}}, {'shots': 2, 'timed': 2, 'rows': {}}
    bsq.write_clock(str(tmp_path), {11: None})
    assert not (tmp_path / 'clock.json').exists()
    bsq.write_clock(str(tmp_path), {11: a, 12: a})
    bsq.write_clock(str(tmp_path), {12: b})
    bsq.write_clock(str(tmp_path), {12: None})
    assert json.loads((tmp_path / 'clock.json').read_text())['seasons'] == {'11': a, '12': b}


def test_missing_play_by_play_is_not_an_error(tmp_path, capsys):
    assert bsq.clock_table(12, pd.DataFrame(), str(tmp_path), 'cache') is None
    assert 'missing' in capsys.readouterr().out
