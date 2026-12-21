"""Lineups rebuilt from PBP IN/OUT rows plus box-score starters."""
import ast
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from lineup_rebuild import canonical_names, player_key, rebuild_game
from lineup_utils import infer_team_a

T1 = ['A', 'B', 'C', 'D', 'E']
T2 = ['V', 'W', 'X', 'Y', 'Z']


def nm(k):
    return f'NAME {k}'


def make_game(rows, starters=None, minutes=None, extra_box=()):
    """rows: (team, playtype, key, period, clock). Returns (pbp, box, names)."""
    starters = starters or {'T1': T1, 'T2': T2}
    pbp = pd.DataFrame({
        'Season': 2000, 'Gamecode': 1,
        'NUMBEROFPLAY': range(1, len(rows) + 1),
        'CODETEAM': [r[0] for r in rows],
        'PLAYER_ID': [('P' + r[2]) if r[2] else None for r in rows],
        'PLAYER': [nm(r[2]) if r[2] else None for r in rows],
        'PLAYTYPE': [r[1] for r in rows],
        'PERIOD': [r[3] for r in rows],
        'MARKERTIME': [r[4] for r in rows],
        'POINTS_A': None, 'POINTS_B': None,
    })
    box = []
    for team, keys in starters.items():
        for k in keys:
            box.append({'gamecode': 1, 'team': team, 'player_id': k, 'player_name': nm(k),
                        'starter': True, 'minutes': (minutes or {}).get(k, 40.0)})
    for team, k, m in extra_box:
        box.append({'gamecode': 1, 'team': team, 'player_id': k, 'player_name': nm(k),
                    'starter': False, 'minutes': m})
    names = {k: nm(k) for k in T1 + T2 + ['Z1', 'Z2']}
    return pbp, pd.DataFrame(box), names


def lineup(cell):
    return ast.literal_eval(cell)


def test_player_key():
    assert player_key('P014102') == '014102'
    assert player_key(' 014102 ') == '014102'
    assert player_key(float('nan')) is None
    assert player_key('') is None and player_key(None) is None


def test_basic_sub():
    rows = [('T1', '2FGM', 'A', 1, '09:00'),
            ('T1', 'OUT', 'A', 1, '08:00'), ('T1', 'IN', 'Z1', 1, '08:00'),
            ('T2', '2FGM', 'V', 1, '07:00')]
    out, st = rebuild_game(*make_game(rows))
    assert lineup(out['Lineup_T1'].iloc[0]) == sorted(nm(k) for k in T1)
    last = lineup(out['Lineup_T1'].iloc[3])
    assert last == sorted(nm(k) for k in ['B', 'C', 'D', 'E', 'Z1'])
    assert nm('A') not in last and last == sorted(last)
    assert st['valid_all_game'] and not st['skipped']


def test_in_before_out_same_clock_not_a_break():
    rows = [('T1', '2FGM', 'A', 1, '09:00'),
            ('T1', 'IN', 'Z1', 1, '08:00'), ('T1', 'OUT', 'A', 1, '08:00'),
            ('T1', '2FGM', 'B', 1, '07:00')]
    g = make_game(rows)
    out, st = rebuild_game(*g)
    assert st['valid_all_game'] and st['broken_at'] is None
    assert out['Lineup_T1'].iloc[3] is not None and not pd.isna(out['Lineup_T1'].iloc[3])


def test_break_blanks_tail():
    rows = [('T1', '2FGM', 'A', 1, '09:00'),
            ('T1', 'OUT', 'A', 1, '08:00'),            # nobody comes in
            ('T2', '2FGM', 'V', 1, '07:00'),           # first non-sub row after: break
            ('T1', '2FGM', 'B', 1, '06:00')]
    out, st = rebuild_game(*make_game(rows))
    assert not st['valid_all_game'] and st['broken_at'] == 3
    assert not pd.isna(out['Lineup_T1'].iloc[0])
    assert out['Lineup_T1'].iloc[2:].isna().all() and out['Lineup_T2'].iloc[2:].isna().all()


def test_canonical_names_merge_spellings():
    rows = [('T1', '2FGM', 'A', 1, '09:00'), ('T1', 'OUT', 'A', 1, '08:00'),
            ('T1', 'IN', 'Z1', 1, '08:00'), ('T1', '2FGM', 'Z1', 1, '07:00'), ('T1', '2FGM', 'Z1', 1, '06:00')]
    pbp, box, _ = make_game(rows, extra_box=[('T1', 'Z1', 10.0)])
    box.loc[box['player_id'] == 'Z1', 'player_name'] = 'ALSTON JR., DERRICK'
    pbp['PLAYER'] = pbp['PLAYER'].where(pbp['PLAYER_ID'] != 'PZ1', 'ALSTON JR. , DERRICK')
    pbp.loc[pbp.index[-1], 'PLAYER'] = 'ALSTON JR., DERRICK'
    names = canonical_names(pbp, box)
    assert names['Z1'] == 'ALSTON JR., DERRICK'
    out, _ = rebuild_game(pbp, box, names)
    assert set(out.loc[out['PLAYER_ID'] == 'PZ1', 'PLAYER']) == {'ALSTON JR., DERRICK'}
    assert 'ALSTON JR., DERRICK' in lineup(out['Lineup_T1'].iloc[4])
    assert not any('ALSTON JR. ,' in c for c in out['Lineup_T1'].dropna())


def test_canonical_names_fall_back_to_most_common_pbp_spelling():
    pbp = pd.DataFrame({'PLAYER_ID': ['P9', 'P9', 'P9'], 'PLAYER': ['X, Y', 'X , Y', 'X, Y']})
    box = pd.DataFrame({'player_id': [], 'player_name': []})
    assert canonical_names(pbp, box) == {'9': 'X, Y'}


def test_minutes_guard_blanks():
    rows = [('T1', '2FGM', 'A', 1, '09:00'), ('T2', '2FGM', 'V', 2, '05:00'),
            ('T1', '2FGM', 'A', 4, '00:30')]
    pbp, box, names = make_game(rows, minutes={'A': 1.0})   # official 1 min, on court ~30
    out, st = rebuild_game(pbp, box, names)
    assert st['guard_hits'] == 1 and st['guard_remaining'] == 0
    assert out['Lineup_T1'].isna().all()                     # starter: blank from his first appearance
    assert st['seconds'].get('A', 0) <= 60 + 120
    assert not st['valid_all_game'] and st['broken_at'] == 1


def test_minutes_guard_blank_starts_at_first_appearance():
    rows = [('T1', '2FGM', 'B', 1, '09:00'),
            ('T1', 'OUT', 'E', 1, '08:00'), ('T1', 'IN', 'Z1', 1, '08:00'),
            ('T1', '2FGM', 'B', 4, '01:00')]
    pbp, box, names = make_game(rows, extra_box=[('T1', 'Z1', 1.0)])
    out, st = rebuild_game(pbp, box, names)
    assert st['guard_hits'] == 1 and st['seconds'].get('Z1', 0) <= 180
    assert not pd.isna(out['Lineup_T1'].iloc[0])
    assert out['Lineup_T1'].iloc[2:].isna().all() and st['broken_at'] == 3


def test_missing_starters_skips_game():
    rows = [('T1', '2FGM', 'A', 1, '09:00')]
    out, st = rebuild_game(*make_game(rows, starters={'T1': T1[:4], 'T2': T2}))
    assert st['skipped'] and len(out) == 0


def test_overtime_seconds():
    rows = [('T1', '2FGM', 'A', p, '10:00' if p <= 4 else '05:00') for p in (1, 2, 3, 4, 5)]
    rows.append(('T1', '2FGM', 'A', 5, '00:00'))
    pbp, box, names = make_game(rows, minutes={k: 45.0 for k in T1 + T2})
    _, st = rebuild_game(pbp, box, names)
    assert st['seconds']['A'] == 2700 and st['valid_all_game']


def test_bad_sub_rows_ignored():
    rows = [('T1', '2FGM', 'A', 1, '09:00'),
            ('T1', 'IN', None, 1, '08:00'),            # no player id
            ('T3', 'IN', 'Z2', 1, '08:00'),            # a third team
            ('T1', '2FGM', 'B', 1, '07:00')]
    out, st = rebuild_game(*make_game(rows))
    assert st['valid_all_game'] and len(out) == 4


def test_in_player_without_box_row():
    rows = [('T1', '2FGM', 'A', 1, '09:00'),
            ('T1', 'OUT', 'A', 1, '08:00'), ('T1', 'IN', 'Z2', 1, '08:00'),
            ('T1', '2FGM', 'Z2', 1, '07:00')]
    pbp, box, _ = make_game(rows)
    out, st = rebuild_game(pbp, box, {})              # caller knows no names at all
    assert nm('Z2') in lineup(out['Lineup_T1'].iloc[3])
    assert st['valid_all_game'] and 'Z2' in st['seconds']


def test_late_inserted_sub_pair_is_applied_at_its_own_time():
    # the feed appends a correction (A out, Z1 in at 08:00 of period 1) at the end with a high NUMBEROFPLAY
    rows = [('T1', '2FGM', 'B', 1, '09:00'), ('T2', '2FGM', 'V', 1, '07:00'),
            ('T1', '2FGM', 'B', 2, '09:00'), ('T1', '2FGM', 'B', 2, '05:00'),
            ('T1', 'OUT', 'A', 1, '08:00'), ('T1', 'IN', 'Z1', 1, '08:00')]
    pbp, box, names = make_game(rows, minutes={'A': 1.0 / 3 + 0.1})   # A: 120 s on court, official ~26 s
    out, st = rebuild_game(pbp, box, names)
    assert st['valid_all_game'] and st['guard_hits'] == 0
    assert st['seconds']['A'] == 120                                  # off at 08:00, not at game end
    assert nm('Z1') in lineup(out['Lineup_T1'].iloc[3])                # after the correction's time
    assert out['Lineup_T1'].iloc[4:].isna().all()                      # moved rows themselves stay blank


def test_event_filed_inside_a_sub_batch_waits_for_the_batch():
    # a correction (the foul) sits at its stamp in the file, between T1's OUT and IN at 08:00
    rows = [('T1', '2FGM', 'B', 1, '09:00'),
            ('T1', 'OUT', 'A', 1, '08:00'), ('T2', 'CM', 'V', 1, '08:00'), ('T1', 'IN', 'Z1', 1, '08:00'),
            ('T1', '2FGM', 'Z1', 1, '07:00')]
    out, st = rebuild_game(*make_game(rows))
    assert st['valid_all_game'] and st['events_held'] == 1
    assert nm('Z1') in lineup(out['Lineup_T1'].iloc[2])                # the foul gets the lineup after the batch
    assert list(out['PLAYTYPE']) == ['2FGM', 'OUT', 'CM', 'IN', '2FGM']   # output rows stay in file order


def test_correction_with_its_own_clock_inside_a_sub_batch_waits_for_the_batch():
    # 2014 game 93: a rebound stamped 01:00 is filed between the 00:50 IN and OUT rows
    rows = [('T1', '2FGM', 'B', 1, '02:00'),
            ('T1', 'IN', 'Z1', 1, '00:50'), ('T2', 'D', 'V', 1, '01:00'), ('T1', 'OUT', 'A', 1, '00:50'),
            ('T1', '2FGM', 'Z1', 1, '00:30')]
    out, st = rebuild_game(*make_game(rows))
    assert st['valid_all_game'] and st['events_held'] == 1
    assert nm('Z1') in lineup(out['Lineup_T1'].iloc[2])


def test_sub_batch_is_not_completed_by_a_sub_at_another_clock():
    rows = [('T1', 'IN', 'Z1', 1, '00:50'), ('T2', 'D', 'V', 1, '01:00'),
            ('T1', 'OUT', 'A', 1, '00:40')]                               # the OUT comes at another stamp
    out, st = rebuild_game(*make_game(rows))
    assert not st['valid_all_game'] and st['events_held'] == 0


def test_event_inside_a_sub_batch_that_never_completes_still_breaks():
    rows = [('T1', 'OUT', 'A', 1, '08:00'), ('T2', 'CM', 'V', 1, '08:00'),
            ('T1', 'IN', 'Z1', 1, '07:00')]                               # the IN comes at another stamp
    out, st = rebuild_game(*make_game(rows))
    assert not st['valid_all_game'] and st['events_held'] == 0


def test_bogus_high_period_does_not_make_the_rest_late():
    rows = [('T1', '2FGM', 'A', 1, '09:00'), ('T1', '2FGM', 'A', 9, '09:00'),   # stray period 9
            ('T2', '2FGM', 'V', 1, '08:00'), ('T2', '2FGM', 'V', 1, '07:00'),
            ('T1', '2FGM', 'A', 2, '09:00')]
    out, st = rebuild_game(*make_game(rows))
    assert st['late_events_blanked'] == 1 and not st['valid_all_game']     # the stray row itself is blanked
    assert out['Lineup_T1'].drop(index=1).notna().all()                    # everything after it is intact


def test_blanked_late_event_means_not_valid_all_game():
    rows = [('T1', '2FGM', 'A', 1, '09:00'), ('T1', '2FGM', 'A', 2, '09:00'),
            ('T2', '2FGM', 'V', 1, '05:00')]                                      # appended late
    out, st = rebuild_game(*make_game(rows))
    assert st['late_events_blanked'] == 1 and not st['valid_all_game']   # 1 of 3 rows, over the 2% share
    assert pd.isna(out['Lineup_T1'].iloc[2])


def test_games_without_pbp_count_as_not_valid():
    from lineup_rebuild import rebuild_season
    pbp, box, _ = make_game([('T1', '2FGM', 'A', 1, '09:00')])
    extra = box.copy()
    extra['gamecode'] = 2
    _, summary = rebuild_season(pbp, pd.concat([box, extra]))
    assert summary['games'] == 2 and summary['no_pbp'] == 1 and summary['valid_all_game'] == 1


def test_blank_cells_are_dropped_by_consumers():
    from lineup_utils import parse_lineup
    assert parse_lineup(float('nan')) is None


# ---- real data -----------------------------------------------------------------------------------

def _real(season):
    root = os.path.join(os.path.dirname(__file__), '..', 'data_cache')
    pbp_p, box_p = (os.path.join(root, f'pbp_{season}.csv'), os.path.join(root, f'player_games_{season}.csv'))
    if not (os.path.exists(pbp_p) and os.path.exists(box_p)):
        pytest.skip(f'{season} caches missing')
    from player_games import DTYPES
    return pd.read_csv(pbp_p, low_memory=False), pd.read_csv(box_p, dtype=DTYPES)


@pytest.mark.parametrize('season', [2007, 2025])
def test_real_games_match_official(season):
    pbp, box = _real(season)
    names = canonical_names(pbp, box)
    for gc, g in pbp.groupby('Gamecode'):
        b = box[box['gamecode'] == gc]
        if b.empty:
            continue
        out, st = rebuild_game(g, b, names)
        if not st['valid_all_game']:
            continue
        official = {player_key(p): m for p, m in zip(b['player_id'], b['minutes']) if pd.notna(m)}
        for key, secs in st['seconds'].items():
            if key in official:
                assert abs(secs - official[key] * 60) <= 120, (gc, key)
        # orientation: the scoring-inferred side matches the box-score home team
        cols = [c for c in out.columns if c.startswith('Lineup_')]
        home = b[b['home'].astype(str) == 'True']['team'].iloc[0]
        inferred = infer_team_a(out, [c[len('Lineup_'):] for c in cols])
        assert inferred in (None, home)
        return
    pytest.fail('no valid game found')


def _consumer_seconds(out, st):
    """Seconds each player is on court as extract_stints_detailed sees the written rows."""
    from collections import Counter
    from lineup_utils import extract_stints_detailed, order_lineup_cols
    cols = [c for c in out.columns if c.startswith('Lineup_')]
    ca, cb = order_lineup_cols(out, cols)
    total = Counter()
    for s in extract_stints_detailed(out, ca, cb):
        for p in s['lineup_a'] + s['lineup_b']:
            total[p] += s['sec']
    return total


def test_consumer_seconds_match_summary_normal_game():
    rows = [('T1', '2FGM', 'A', 1, '10:00'), ('T2', '2FGM', 'V', 1, '08:00'),
            ('T1', 'OUT', 'A', 1, '07:00'), ('T1', 'IN', 'Z1', 1, '07:00'),
            ('T1', '2FGM', 'B', 1, '05:00'), ('T2', '2FGM', 'V', 2, '05:00'),
            ('T1', '2FGM', 'B', 2, '01:00')]
    out, st = rebuild_game(*make_game(rows))
    got = _consumer_seconds(out, st)
    for key, secs in st['seconds'].items():
        assert got[nm(key)] == secs, key


def test_consumer_seconds_match_summary_bogus_period():
    rows = [('T1', '2FGM', 'A', 1, '10:00'), ('T1', '2FGM', 'A', 9, '09:00'),
            ('T2', '2FGM', 'V', 1, '08:00'), ('T2', '2FGM', 'V', 1, '07:00'),
            ('T1', '2FGM', 'A', 2, '09:00'), ('T1', '2FGM', 'A', 2, '05:00')]
    out, st = rebuild_game(*make_game(rows))
    assert out['Lineup_T1'].iloc[1] is None or pd.isna(out['Lineup_T1'].iloc[1])
    got = _consumer_seconds(out, st)
    for key, secs in st['seconds'].items():
        assert got[nm(key)] == secs, key


# ---- late substitution runs placed at their own stamp ----

def _cells(out, col='Lineup_T1'):
    return [None if pd.isna(c) else lineup(c) for c in out[col]]


def test_late_out_run_placed_at_its_stamp():
    rows = [('T1', '2FGM', 'B', 1, '09:00'),
            ('T1', 'IN', 'Z1', 1, '08:00'),
            ('T2', '2FGM', 'V', 1, '07:00'),
            ('T1', 'OUT', 'A', 1, '08:00'),                 # A's OUT is written after the 07:00 play
            ('T1', '2FGM', 'Z1', 1, '06:00')]
    out, st = rebuild_game(*make_game(rows, minutes={'A': 2.0, 'Z1': 2.0}, extra_box=[('T1', 'Z1', 2.0)]))
    assert st['valid_all_game'] and st['late_subs_placed'] == 1
    assert st['seconds']['A'] == 120 and st['seconds']['Z1'] == 120
    assert _cells(out)[2] == sorted(nm(k) for k in ['B', 'C', 'D', 'E', 'Z1'])


def test_late_run_with_neighbour_on_its_stamp_not_moved():
    rows = [('T1', '2FGM', 'B', 1, '09:00'),
            ('T2', '2FGM', 'V', 1, '07:00'),
            ('T1', 'CM', 'E', 1, '08:00'),                  # misclocked stretch: same stamp right before the run
            ('T1', 'OUT', 'A', 1, '08:00'), ('T1', 'IN', 'Z1', 1, '08:00'),
            ('T2', '2FGM', 'V', 1, '06:00')]
    out, st = rebuild_game(*make_game(rows, extra_box=[('T1', 'Z1', 40.0)]))
    assert st['late_subs_placed'] == 0 and st['valid_all_game']


def test_late_run_after_end_of_period_at_full_length_not_moved():
    rows = [('T1', '2FGM', 'B', 1, '05:00'),
            ('T1', 'EP', None, 1, None),
            ('T1', 'OUT', 'A', 1, '10:00'), ('T1', 'IN', 'Z1', 1, '10:00'),   # next period's first subs
            ('T2', '2FGM', 'V', 2, '09:00')]
    out, st = rebuild_game(*make_game(rows, extra_box=[('T1', 'Z1', 40.0)]))
    assert st['late_subs_placed'] == 0 and st['valid_all_game']


def test_late_run_failing_court_check_not_moved():
    rows = [('T1', 'OUT', 'A', 1, '09:00'), ('T1', 'IN', 'Z1', 1, '09:00'),
            ('T2', '2FGM', 'V', 1, '07:00'),
            ('T1', 'OUT', 'A', 1, '08:00'),                 # A is already off at 08:00
            ('T1', '2FGM', 'Z1', 1, '06:00')]
    out, st = rebuild_game(*make_game(rows, extra_box=[('T1', 'Z1', 40.0)]))
    assert st['late_subs_placed'] == 0


def test_minute_only_clock_has_no_spurious_moves():
    rows = [('T1', '2FGM', 'B', 1, '09:00'),
            ('T1', 'OUT', 'A', 1, '09:00'), ('T1', 'IN', 'Z1', 1, '09:00'),
            ('T2', '2FGM', 'V', 1, '08:00'),
            ('T1', 'OUT', 'E', 1, '08:00'), ('T1', 'IN', 'Z2', 1, '08:00'),
            ('T1', '2FGM', 'Z2', 1, '08:00')]
    out, st = rebuild_game(*make_game(rows, extra_box=[('T1', 'Z1', 40.0), ('T1', 'Z2', 40.0)]))
    assert st['late_subs_placed'] == 0 and st['valid_all_game']
    assert _cells(out)[6] == sorted(nm(k) for k in ['B', 'C', 'D', 'Z1', 'Z2'])


def test_late_run_that_moves_a_side_away_from_five_not_moved():
    rows = [('T1', '2FGM', 'B', 1, '09:30'),
            ('T1', 'OUT', 'A', 1, '08:00'),
            ('T1', 'IN', 'Z1', 1, '09:00'),                 # misstamped IN: at 09:00 A is still on court
            ('T2', '2FGM', 'V', 1, '06:00')]
    out, st = rebuild_game(*make_game(rows, extra_box=[('T1', 'Z1', 40.0)]))
    assert st['late_subs_placed'] == 0 and st['valid_all_game']


def test_placed_run_that_breaks_the_minutes_guard_is_blanked():
    rows = [('T1', '2FGM', 'B', 1, '09:00'),
            ('T1', 'IN', 'Z1', 1, '07:00'),
            ('T2', '2FGM', 'V', 1, '06:00'),
            ('T1', 'OUT', 'A', 1, '07:00'),                 # placed at 07:00: A plays 180 s
            ('T1', '2FGM', 'Z1', 1, '05:00')]
    out, st = rebuild_game(*make_game(rows, minutes={'A': 0.0, 'Z1': 2.0}, extra_box=[('T1', 'Z1', 2.0)]))
    assert st['late_subs_placed'] == 1
    assert st['guard_hits'] == 1 and st['guard_remaining'] == 0
    assert not st['valid_all_game']
    assert out['Lineup_T1'].isna().any()


@pytest.mark.parametrize('season, gc', [(2014, 93), (2013, 170), (2012, 253)])
def test_real_games_with_corrections_inside_sub_batches_walk_all_game(season, gc):
    # in file order each has a correction (own clock) filed between a batch's IN and OUT rows
    pbp, box = _real(season)
    out, st = rebuild_game(pbp[pbp['Gamecode'] == gc], box[box['gamecode'] == gc], canonical_names(pbp, box))
    assert st['valid_all_game'] and st['events_held'] >= 1
