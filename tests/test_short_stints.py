"""Short stints are kept with their raw possessions (no floor, no minimum)."""
import json
import math
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import calculate_lineups
import impact
from lineup_utils import extract_stints, extract_stints_detailed

AWAY = ['A1', 'A2', 'A3', 'A4', 'A5']
H = [['H1', 'H2', 'H3', 'H4', 'H5'], ['H1', 'H2', 'H3', 'H4', 'H6'],
     ['H1', 'H2', 'H3', 'H4', 'H7'], ['H1', 'H2', 'H3', 'H4', 'H8']]


def _game(rows, gc=5):
    """rows: (lineup index, team, playtype, POINTS_A, POINTS_B)."""
    return pd.DataFrame({
        'Gamecode': gc,
        'NUMBEROFPLAY': range(len(rows)),
        'CODETEAM': [r[1] for r in rows],
        'PLAYER': None,
        'PLAYTYPE': [r[2] for r in rows],
        'POINTS_A': [r[3] for r in rows],
        'POINTS_B': [r[4] for r in rows],
        'Lineup_AWY': [str(AWAY)] * len(rows),
        'Lineup_HOM': [str(H[r[0]]) for r in rows],
    })


def _stints(df):
    return extract_stints_detailed(df, 'Lineup_HOM', 'Lineup_AWY')


# Substitution between two made free throws: the middle stint is one FT long.
ONE_FT = [
    (0, 'HOM', 'BP', None, None),
    (0, 'HOM', '2FGM', 2, 0),
    (1, 'HOM', 'IN', None, None),
    (1, 'HOM', 'FTM', 3, 0),
    (2, 'HOM', 'IN', None, None),
    (2, 'HOM', '2FGM', 5, 0),
]


def test_short_stint_kept_with_fractional_poss():
    st = _stints(_game(ONE_FT))
    short = [s for s in st if s['lineup_a'] == tuple(H[1])]
    assert len(short) == 1
    assert short[0]['poss'] == pytest.approx(0.44)
    assert short[0]['pts_a'] == 1


def test_stint_points_add_up_to_final_score():
    st = _stints(_game(ONE_FT))
    assert sum(s['pts_a'] for s in st) == 5
    assert sum(s['pts_b'] for s in st) == 0
    assert [s['poss'] for s in extract_stints(_game(ONE_FT), 'Lineup_HOM', 'Lineup_AWY')] \
        == [s['poss'] for s in st]


def test_nonpositive_poss_stint_kept():
    rows = ONE_FT + [(3, 'HOM', 'IN', None, None), (3, 'AWY', 'O', None, None)]
    st = _stints(_game(rows))
    last = st[-1]
    assert last['lineup_a'] == tuple(H[3])
    assert last['poss'] == -1.0
    assert last['events'] == [('', 'IN'), ('', 'O')]
    assert last['sec'] >= 0


def _fit_stints(extra=()):
    base = []
    for i in range(40):
        a = ['A%d' % ((i + k) % 8) for k in range(5)]
        b = ['B%d' % ((i * 3 + k) % 8) for k in range(5)]
        base.append(dict(a=a, b=b, pa=10.0 + i % 5, pb=9.0 + i % 3, poss=20.0 + i % 4, home=1 if i % 2 else -1))
    return base + list(extra)


def test_fit_rapm_skips_nonpositive_poss():
    bad = [dict(a=['A0', 'A1', 'A2', 'A3', 'ZZ'], b=['B0', 'B1', 'B2', 'B3', 'B4'],
                pa=3.0, pb=0.0, poss=0.0, home=1),
           dict(a=['A0', 'A1', 'A2', 'A3', 'A4'], b=['B0', 'B1', 'B2', 'B3', 'B4'],
                pa=2.0, pb=0.0, poss=-1.0, home=1)]
    box = pd.DataFrame([dict(season=2020, gamecode=1, team=c[0], player_id=c, minutes=20.0,
                             **dict.fromkeys(impact.COUNTS, 1)) for c in ['%s%d' % (t, i) for t in 'AB' for i in range(8)]])
    ref, _ = impact.fit_rapm(_fit_stints(), box)
    got, _ = impact.fit_rapm(_fit_stints(bad), box)
    assert got[['rapm', 'orapm', 'drapm']].apply(lambda c: c.map(math.isfinite)).all().all()
    pd.testing.assert_frame_equal(ref.reset_index(drop=True), got.reset_index(drop=True))


def test_lineup_zero_poss_no_rating(tmp_path, monkeypatch):
    monkeypatch.setattr(calculate_lineups, 'CACHE_DIR', str(tmp_path))
    monkeypatch.setattr(calculate_lineups, 'MIN_POSS_5', 0)
    monkeypatch.setattr(calculate_lineups, 'MIN_POSS_2', 0)
    # one unit: a made free throw (0.44) and an offensive rebound (-1) -> summed poss < 0
    rows = [(0, 'HOM', 'BP', None, None), (0, 'HOM', 'FTM', 1, 0), (0, 'AWY', 'O', None, None)]
    _game(rows).to_csv(tmp_path / 'pbp_lineups_2026.csv', index=False)
    fiveman, pairs = calculate_lineups.process_season(2026)
    for rec in fiveman + pairs:
        assert rec['poss'] > 0
        assert all(math.isfinite(v) for v in (rec['ortg'], rec['drtg'], rec['netrtg']))
    json.dumps(fiveman + pairs, allow_nan=False)


def test_first_row_basket_counts():
    # The feed opens with a made basket (no BP row): its points still belong to the first stint.
    rows = [
        (0, 'HOM', '2FGM', 2, 0),
        (0, 'AWY', '3FGM', 2, 3),
        (1, 'HOM', 'IN', None, None),
        (1, 'HOM', 'FTM', 3, 3),
    ]
    st = _stints(_game(rows))
    assert sum(s['pts_a'] for s in st) == 3
    assert sum(s['pts_b'] for s in st) == 3
    assert st[0]['pts_a'] == 2 and st[0]['pts_b'] == 3


def test_scoring_row_points_go_to_its_own_lineup():
    # The lineup changes on a scoring row: that row's points go to the stint whose lineup is on it.
    rows = [
        (0, 'HOM', 'BP', None, None),
        (0, 'HOM', '2FGM', 2, 0),
        (1, 'HOM', '2FGM', 4, 0),
        (1, 'HOM', 'FTM', 5, 0),
    ]
    st = _stints(_game(rows))
    by = {s['lineup_a']: s['pts_a'] for s in st}
    assert by[tuple(H[0])] == 2
    assert by[tuple(H[1])] == 3


def test_stale_score_row_takes_no_points_back():
    # A row written late carries an old, lower score; the running score must not go backwards.
    rows = [
        (0, 'HOM', 'BP', None, None),
        (0, 'HOM', '2FGM', 2, 0),
        (0, 'HOM', '2FGM', 4, 0),
        (0, 'HOM', '2FGA', 2, 0),     # stale score
        (1, 'HOM', 'IN', None, None),
        (1, 'HOM', '2FGM', 6, 0),
        (1, 'HOM', 'EG', 2, 0),       # stale score on the last row
    ]
    st = _stints(_game(rows))
    by = {s['lineup_a']: s['pts_a'] for s in st}
    assert by[tuple(H[0])] == 4
    assert by[tuple(H[1])] == 2
    assert sum(s['pts_a'] for s in st) == 6


def test_double_substitution_leaves_no_empty_stint():
    """IN, OUT, IN, OUT: the lineup between the two pairs never played and is not emitted."""
    rows = [
        (0, 'HOM', 'BP', None, None),
        (0, 'HOM', '2FGM', 2, 0),
        (1, 'HOM', 'IN', None, None),      # H6 in (six on court for the walk's purposes)
        (2, 'HOM', 'OUT', None, None),     # in-between lineup: nothing happens in it
        (3, 'HOM', 'IN', None, None),
        (3, 'HOM', '2FGM', 4, 0),
    ]
    st = _stints(_game(rows))
    lineups = [s['lineup_a'] for s in st]
    assert tuple(H[2]) not in lineups
    assert tuple(H[0]) in lineups and tuple(H[3]) in lineups
    assert sum(s['pts_a'] for s in st) == 4


def test_zero_length_stint_with_a_real_event_is_kept():
    rows = [
        (0, 'HOM', '2FGM', 2, 0),
        (1, 'HOM', 'IN', None, None),
        (1, 'HOM', 'TO', 2, 0),
        (2, 'HOM', 'IN', None, None),
        (2, 'HOM', '2FGM', 4, 0),
    ]
    st = _stints(_game(rows))
    assert any(s['lineup_a'] == tuple(H[1]) for s in st)
