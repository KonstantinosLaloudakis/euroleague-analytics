"""Garbage time: the trailing side under GT_WP with a GT_MARGIN deficit, sticky to the end of the game."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import garbage_time
import wp_model_utils
from garbage_time import flags
from lineup_utils import extract_stints, extract_stints_detailed

F, T = False, True


def fixed(trailing):
    """wp_fn returning the given team-A win probabilities, whatever it is asked."""
    return lambda m, s: np.asarray(trailing, dtype=float)


def logistic(m, s):
    """Fake model: team-A win probability from margin / sqrt(minutes left)."""
    m = np.asarray(m, dtype=float)
    s = np.asarray(s, dtype=float)
    return 1.0 / (1.0 + np.exp(-0.6 * m / np.sqrt(np.maximum(s, 1.0) / 60.0)))


def test_constants():
    assert garbage_time.GT_WP == 0.005
    assert garbage_time.GT_MARGIN == 15


def test_flags_from_first_qualifying_row():
    out = flags([0, 10, 16, 18, 20], [2000, 1500, 300, 200, 100], fixed([.5, .1, .004, .003, .001]))
    assert out.dtype == bool
    assert out.tolist() == [F, F, T, T, T]


def test_close_finish_not_flagged():
    assert flags([3], [5], fixed([0.001])).tolist() == [F]


def test_flag_is_sticky():
    out = flags([16, 8, 8], [300, 200, 100], fixed([0.004, 0.2, 0.3]))
    assert out.tolist() == [T, T, T]


def test_secs_left_zero_never_starts_flag():
    assert flags([20, 20], [0, 0], fixed([0.0, 0.0])).tolist() == [F, F]


def test_trailing_side_is_either_team():
    assert flags([-20], [100], fixed([0.999])).tolist() == [T]


def test_empty_game():
    assert flags([], [], fixed([])).tolist() == []


def _no_coefficients(monkeypatch, tmp_path):
    monkeypatch.setattr(wp_model_utils, '_coefs', None)
    monkeypatch.setattr(wp_model_utils, 'COEFS_PATH', str(tmp_path / 'missing.json'))


def test_model_wp_raises_without_coefficients(tmp_path, monkeypatch):
    _no_coefficients(monkeypatch, tmp_path)
    with pytest.raises(FileNotFoundError):
        garbage_time.model_wp()


# ── Stint split ──────────────────────────────────────────────────────────────

HOME = str(['H1', 'H2', 'H3', 'H4', 'H5'])
AWAY = str(['A1', 'A2', 'A3', 'A4', 'A5'])
HOME2_PLAYERS = ['H1', 'H2', 'H3', 'H4', 'H6']
HOME2 = str(HOME2_PLAYERS)


def _game(rows):
    """rows: (playtype, POINTS_A, POINTS_B, PERIOD, MARKERTIME[, home lineup])."""
    return pd.DataFrame({
        'Gamecode': 1,
        'NUMBEROFPLAY': range(len(rows)),
        'CODETEAM': 'HOM',
        'PLAYER_ID': '',
        'PLAYTYPE': [r[0] for r in rows],
        'POINTS_A': [r[1] for r in rows],
        'POINTS_B': [r[2] for r in rows],
        'PERIOD': [r[3] for r in rows],
        'MARKERTIME': [r[4] for r in rows],
        'Lineup_HOM': [r[5] if len(r) > 5 else HOME for r in rows],
        'Lineup_AWY': AWAY,
    })


# One unchanged lineup; the home side goes 20 up with 3 minutes left in the fourth.
BLOWOUT = [
    ('BP', None, None, 1, '10:00'),
    ('2FGM', 10, 2, 1, '05:00'),
    ('2FGA', None, None, 2, '05:00'),
    ('FTM', 14, 2, 4, '05:00'),
    ('3FGM', 22, 2, 4, '03:00'),     # margin 20 with 180 s left: garbage starts here
    ('2FGM', 22, 4, 4, '02:00'),
    ('TO', None, None, 4, '01:00'),
    ('2FGA', None, None, 4, '00:30'),
    ('EP', None, None, 4, '00:00'),
]


def test_stint_split_at_garbage_start():
    df = _game(BLOWOUT)
    (whole,) = extract_stints_detailed(df, 'Lineup_HOM', 'Lineup_AWY')
    live, garbage = extract_stints_detailed(df, 'Lineup_HOM', 'Lineup_AWY', wp=logistic)
    assert (live['lineup_a'], live['lineup_b']) == (garbage['lineup_a'], garbage['lineup_b'])
    assert (live['gt'], garbage['gt']) == (0, 1)
    # The qualifying row's points belong to the flagged stint
    assert (live['pts_a'], live['pts_b']) == (14, 2)
    assert (garbage['pts_a'], garbage['pts_b']) == (8, 2)
    assert live['poss'] + garbage['poss'] == pytest.approx(whole['poss'])
    assert garbage['poss'] == pytest.approx(4)          # 3FGM, 2FGM, TO, 2FGA
    assert live['sec'] == 2220 and garbage['sec'] == 180
    assert live['sec'] + garbage['sec'] == whole['sec']
    assert live['events'] + garbage['events'] == whole['events']


def test_wrapper_carries_gt():
    df = _game(BLOWOUT)
    assert [s['gt'] for s in extract_stints(df, 'Lineup_HOM', 'Lineup_AWY', wp=logistic)] == [0, 1]


def test_lineup_change_at_garbage_start_is_one_boundary():
    rows = list(BLOWOUT)
    rows[4] = rows[4] + (HOME2,)
    rows[5:] = [r + (HOME2,) for r in rows[5:]]
    st = extract_stints_detailed(_game(rows), 'Lineup_HOM', 'Lineup_AWY', wp=logistic)
    assert [s['gt'] for s in st] == [0, 1]
    assert st[1]['lineup_a'] == tuple(HOME2_PLAYERS)


def test_flag_starts_on_row_without_lineup():
    """The check runs before the lineup skip: an unparsed qualifying row flags the next stint row."""
    rows = list(BLOWOUT)
    rows[4] = rows[4] + (None,)
    live, garbage = extract_stints_detailed(_game(rows), 'Lineup_HOM', 'Lineup_AWY', wp=logistic)
    assert (live['gt'], garbage['gt']) == (0, 1)
    assert live['pts_a'] + garbage['pts_a'] == 22


def test_close_game_never_flagged():
    rows = [('BP', None, None, 1, '10:00'), ('2FGM', 60, 58, 4, '00:10'),
            ('2FGM', 62, 58, 4, '00:02'), ('EP', None, None, 4, '00:00')]
    st = extract_stints_detailed(_game(rows), 'Lineup_HOM', 'Lineup_AWY', wp=logistic)
    assert [s['gt'] for s in st] == [0]


def test_no_wp_means_no_flags():
    df = _game(BLOWOUT)
    st = extract_stints_detailed(df, 'Lineup_HOM', 'Lineup_AWY')
    assert [s['gt'] for s in st] == [0]
    assert set(st[0]) == {'lineup_a', 'lineup_b', 'team_a', 'team_b', 'pts_a', 'pts_b', 'poss', 'sec', 'start',
                          'events', 'gt'}
    assert (st[0]['pts_a'], st[0]['pts_b'], st[0]['sec']) == (22, 4, 2400)
    assert st[0]['poss'] == pytest.approx(6.44)
    # A model that never qualifies gives the same stints as no model
    assert extract_stints_detailed(df, 'Lineup_HOM', 'Lineup_AWY', wp=fixed([0.5] * len(df))) == st
    assert extract_stints(df, 'Lineup_HOM', 'Lineup_AWY') == [
        {k: v for k, v in s.items() if k not in ('sec', 'events', 'start')} for s in st]


# ── Consumers: On/Off payload, Lineups, impact ───────────────────────────────

def test_season_payload_writes_gt():
    from onoff import season_payload
    base = dict(lineup_a=tuple(['H1', 'H2', 'H3', 'H4', 'H5']), lineup_b=tuple(['A1', 'A2', 'A3', 'A4', 'A5']),
                team_a='HOM', team_b='AWY', pts_a=2, pts_b=0, poss=1.0, sec=60, events=[])
    stints = [dict(base, gt=0), dict(base, gt=1), dict(base)]       # last one has no gt
    p = season_payload(2099, [(1, stints, {})], {})
    assert p['stints']['gt'] == [0, 1, 0]
    assert len(p['stints']['gt']) == len(p['stints']['poss'])


def _impact_season(tmp_path, gt_col):
    import json
    import tests.test_build_impact as tbi
    tbi._write_season(str(tmp_path), tbi.S2, 'AAA', 1, games=4)
    path = tmp_path / 'onoff' / f'{tbi.S2}.json'
    payload = json.loads(path.read_text(encoding='utf-8'))
    n = len(payload['stints']['g'])
    if gt_col == 'half':
        payload['stints']['gt'] = [i % 2 for i in range(n)]
    path.write_text(json.dumps(payload), encoding='utf-8')
    return tbi, n


def test_load_season_drops_garbage(tmp_path):
    tbi, n = _impact_season(tmp_path, 'half')
    stints, _ = tbi.bi.load_season(tbi.S2, **{k: v for k, v in tbi._dirs(tmp_path).items() if k != 'out_dir'})
    assert len(stints) == n // 2


def test_load_season_without_gt_keeps_all(tmp_path):
    tbi, n = _impact_season(tmp_path, None)
    stints, _ = tbi.bi.load_season(tbi.S2, **{k: v for k, v in tbi._dirs(tmp_path).items() if k != 'out_dir'})
    assert len(stints) == n


# A second game whose HOME2 lineup is only on the floor in garbage time
def _lineups_season(tmp_path, monkeypatch, rows_by_game):
    import calculate_lineups
    monkeypatch.setattr(calculate_lineups, 'CACHE_DIR', str(tmp_path))
    monkeypatch.setattr(calculate_lineups, 'MIN_POSS_5', 0)
    monkeypatch.setattr(calculate_lineups, 'MIN_POSS_2', 0)
    games = []
    for gc, rows in rows_by_game:
        df = _game(rows)
        df['Gamecode'] = gc
        games.append(df)
    pd.concat(games).to_csv(tmp_path / 'pbp_lineups_2026.csv', index=False)
    return calculate_lineups


def _with_garbage_lineup(rows):
    rows = list(rows)
    rows[4] = rows[4] + (HOME2,)
    rows[5:] = [r + (HOME2,) for r in rows[5:]]
    return rows


def test_lineups_skip_garbage(tmp_path, monkeypatch):
    cl = _lineups_season(tmp_path, monkeypatch, [(1, _with_garbage_lineup(BLOWOUT)), (2, BLOWOUT)])
    fiveman, pairs = cl.process_season(2026, wp=logistic)
    lineups = {tuple(r['players']): r for r in fiveman}
    assert tuple(HOME2_PLAYERS) not in lineups                       # only ever on the floor in garbage time
    assert not any('H6' in r['players'] for r in pairs)
    assert lineups[('H1', 'H2', 'H3', 'H4', 'H5')]['gp'] == 2
    # Without the model, nothing is flagged and the garbage-time lineup is back
    fiveman_all, _ = cl.process_season(2026)
    assert tuple(HOME2_PLAYERS) in {tuple(r['players']) for r in fiveman_all}


def test_all_garbage_unit_absent(tmp_path, monkeypatch):
    import json
    rows = [('2FGM', 20, 0, 4, '05:00'), ('2FGM', 22, 0, 4, '04:00'), ('2FGM', 24, 0, 4, '03:00'),
            ('EP', None, None, 4, '00:00')]     # 20 up on the first row: every stint is garbage time
    cl = _lineups_season(tmp_path, monkeypatch, [(1, rows)])
    fiveman, pairs = cl.process_season(2026, wp=lambda m, s: np.full(len(m), 0.0))
    assert fiveman == [] and pairs == []
    fiveman, pairs = cl.process_season(2026)
    assert fiveman and pairs
    fiveman, pairs = cl.process_season(2026, wp=logistic)
    json.dumps(fiveman + pairs, allow_nan=False)


def test_lineups_main_raises_without_model(tmp_path, monkeypatch):
    cl = _lineups_season(tmp_path, monkeypatch, [(1, BLOWOUT)])
    _no_coefficients(monkeypatch, tmp_path)
    out = tmp_path / 'out'
    with pytest.raises(FileNotFoundError):
        cl.main(cache_dir=str(tmp_path), out_dir=str(out))
    assert not out.exists()
