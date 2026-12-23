"""A league correction (a play renumbered with a new, high NUMBEROFPLAY) is used where it sits in the
file, by every family of play-by-play consumers (pbp_order.py)."""
import numpy as np
import pandas as pd

LATE = 900   # the NUMBEROFPLAY a correction gets


def renumbered(df, pos):
    """`df` with the row at position `pos` given a correction's high NUMBEROFPLAY, left in place."""
    out = df.copy()
    out.loc[out.index[pos], 'NUMBEROFPLAY'] = LATE
    return out


# ---- timeouts / possessions -------------------------------------------------------------------

def test_timeouts_prepare_game_keeps_a_correction_in_place():
    import timeouts as T
    df = pd.DataFrame([(1, '09:59', '2FGM', 'AAA', 2, None), (1, '09:00', '3FGM', 'BBB', 2, 3),
                       (1, '08:30', '3FGM', 'BBB', 2, 6), (1, '07:00', '2FGM', 'BBB', 2, 8),
                       (1, '06:55', 'TOUT', 'AAA', None, None), (1, '06:40', '2FGM', 'AAA', 4, 8)],
                      columns=['PERIOD', 'MARKERTIME', 'PLAYTYPE', 'CODETEAM', 'POINTS_A', 'POINTS_B'])
    df['NUMBEROFPLAY'] = range(len(df))
    late = renumbered(df, 1)                                    # BBB's first three, renumbered
    g = T.prepare_game(late)
    assert list(g['POINTS_B']) == [0, 3, 6, 8, 8, 8]
    assert T.decision_points(late) == T.decision_points(df)


# ---- lineups ----------------------------------------------------------------------------------

def test_rebuild_game_walks_a_correction_where_it_sits():
    from tests.test_lineup_rebuild import make_game
    from lineup_rebuild import rebuild_game
    rows = [('T1', '2FGM', 'A', 1, '09:00'), ('T2', '2FGM', 'V', 1, '07:00'),   # V's basket: a correction
            ('T1', '2FGM', 'B', 2, '09:00'), ('T1', '2FGM', 'B', 2, '05:00')]
    pbp, box, names = make_game(rows)
    out, st = rebuild_game(renumbered(pbp, 1), box, names)
    assert st['late_events_blanked'] == 0 and st['valid_all_game']          # not moved past period 2
    assert out['Lineup_T2'].notna().all()
    assert list(out['NUMBEROFPLAY']) == [1, LATE, 3, 4]                      # output keeps file order


def test_extract_stints_counts_a_correction_in_its_own_stint():
    from tests.test_onoff_build import make_game
    from lineup_utils import extract_stints_detailed, infer_team_a
    df = make_game()
    late = renumbered(df, 1)                                    # A1's opening basket, in the first stint
    assert extract_stints_detailed(late, 'Lineup_AAA', 'Lineup_BBB') == \
        extract_stints_detailed(df, 'Lineup_AAA', 'Lineup_BBB')
    assert infer_team_a(late, ['AAA', 'BBB']) == 'AAA'


# ---- win probability: WPA, replay preprocessing, Big Moments ---------------------------------

def _scoring_game():
    rows = [('BP', None, 1, None, None, None, None),
            ('2FGM', 'AAA', 1, '09:00', 2, 0, 'A ONE'),
            ('3FGM', 'BBB', 1, '08:30', 2, 3, 'B ONE'),       # the correction
            ('2FGM', 'AAA', 1, '08:00', 4, 3, 'A ONE')]
    df = pd.DataFrame(rows, columns=['PLAYTYPE', 'CODETEAM', 'PERIOD', 'MARKERTIME', 'POINTS_A', 'POINTS_B',
                                     'PLAYER'])
    df.insert(0, 'NUMBEROFPLAY', range(len(df)))
    df.insert(0, 'Gamecode', 1)
    df.insert(0, 'Season', 2015)
    return renumbered(df, 2)


def test_play_wpa_walks_a_correction_where_it_sits():
    from calculate_wpa import play_wpa
    out = play_wpa(_scoring_game())
    assert list(out['CODETEAM']) == ['AAA', 'BBB', 'AAA']
    assert out['WPA'].iloc[1] > 0                     # BBB's three took the lead from 2-0 to 2-3


def test_replay_runs_walk_a_correction_where_it_sits():
    from preprocess_wp_data import process_game, scoring_runs
    rows = [(1, '09:00', '2FGM', 'AAA', 2, 0), (1, '08:00', '2FGM', 'AAA', 4, 0),
            (1, '07:00', '2FGM', 'AAA', 6, 0), (1, '06:00', '2FGM', 'AAA', 8, 0),   # the correction
            (1, '05:00', '2FGM', 'BBB', 8, 2)]
    df = pd.DataFrame(rows, columns=['PERIOD', 'MARKERTIME', 'PLAYTYPE', 'CODETEAM', 'POINTS_A', 'POINTS_B'])
    df['NUMBEROFPLAY'] = range(len(df))
    timeline, a, b, *_ = process_game(renumbered(df, 3), ['AAA', 'BBB'])
    runs = scoring_runs(timeline, a, b)
    assert runs == [{'t': 'AAA', 'p': 8, 'st': 60, 'en': 300}]


def test_big_moments_walk_a_correction_where_it_sits():
    import big_moments as bm
    from tests.test_big_moments import make_game
    g = make_game([(1, '09:00', 'AAA', 'P000001', '2FGM', 2, 0), (1, '08:30', 'BBB', 'P000002', '3FGM', 2, 3),
                   (1, '08:00', 'AAA', 'P000001', '2FGM', 4, 3)])
    moments, _ = bm.game_moments(renumbered(g, 3), 2015, 0.0)       # BBB's three, the correction
    expect, _ = bm.game_moments(g, 2015, 0.0)
    assert moments == expect
    assert [m['team'] for m in moments] == ['AAA', 'BBB', 'AAA']


# ---- game records -----------------------------------------------------------------------------

def test_clean_game_keeps_a_correction_in_place():
    import pbp_games as pg
    from tests.pbp_fixtures import BASIC, game
    df = game(BASIC, true_numbers=False)
    mid_q2 = int(np.flatnonzero(df['PERIOD'].to_numpy() == 2)[5])
    cg = pg.clean_game(renumbered(df, mid_q2))
    ref = pg.clean_game(df)
    assert (cg.a, cg.b, cg.clocks) == (ref.a, ref.b, ref.clocks)
    assert cg.rows['NUMBEROFPLAY'].iloc[mid_q2] == LATE


def test_clean_game_end_game_cut_is_by_position():
    import pbp_games as pg
    from tests.pbp_fixtures import build, ev, filler
    df = build(filler(25, 26, period=4) + ev('A', 'EG', 4, '00:00'))
    last = int(np.flatnonzero(df['POINTS_A'].notna().to_numpy())[-1])   # the final basket, renumbered:
    df.loc[last, ['NUMBEROFPLAY', 'TRUE_NUMBEROFPLAY']] = LATE           # a higher number than End Game's
    cg = pg.clean_game(df)
    ref = pg.clean_game(build(filler(25, 26, period=4) + ev('A', 'EG', 4, '00:00')))
    assert (cg.final_a, cg.final_b) == (ref.final_a, ref.final_b)


# ---- dashboard export: assist network ---------------------------------------------------------

def test_link_assists_pairs_adjacent_rows_of_one_team():
    from export_dashboard_data import link_assists

    def r(nop, pt, team, pid, gc='1'):
        return {'Gamecode': gc, 'NUMBEROFPLAY': str(nop), 'PLAYTYPE': pt, 'CODETEAM': team,
                'PLAYER_ID': pid, 'PLAYER': pid}
    rows = [r(10, '2FGM', 'AAA', 'P1'), r(LATE, 'AS', 'AAA', 'P2'),     # renumbered assist, in place
            r(12, '3FGM', 'BBB', 'P3'), r(13, 'AS', 'AAA', 'P2'),       # assister of the other team
            r(14, 'FTM', 'AAA', 'P1'), r(15, 'AS', 'AAA', 'P2'),        # assist on free throws
            r(1, '2FGM', 'AAA', 'P1', gc='2'), r(2, 'AS', 'AAA', 'P4', gc='2')]
    edges = link_assists(rows)
    assert [(e[0], e[2], e[5], e[6]) for e in edges] == [('P2', 'P1', '2FGM', '1'), ('P4', 'P1', '2FGM', '2')]


# ---- clutch -----------------------------------------------------------------------------------

def test_clutch_stats_walk_a_correction_where_it_sits(tmp_path):
    import json
    from clutchStats import analyze_clutch_stats
    rows = [(4, '05:30', '2FGM', 'BBB', 'P2', 'B ONE', 64, 70),
            (4, '04:00', '3FGM', 'AAA', 'P1', 'A ONE', 67, 70),     # the correction: taken 6 down, not clutch
            (4, '03:00', '2FGM', 'BBB', 'P2', 'B ONE', 67, 72)]     # taken 3 up: clutch
    df = pd.DataFrame(rows, columns=['PERIOD', 'MARKERTIME', 'PLAYTYPE', 'CODETEAM', 'PLAYER_ID', 'PLAYER',
                                     'POINTS_A', 'POINTS_B'])
    df.insert(0, 'NUMBEROFPLAY', range(len(df)))
    df.insert(0, 'Gamecode', 1)
    df.insert(0, 'Season', 2015)
    path = tmp_path / 'clutch.json'
    analyze_clutch_stats(2015, 2015, full_df=renumbered(df, 1), output_path=str(path))
    got = {p['Player']: p['ClutchPoints'] for p in json.loads(path.read_text(encoding='utf-8'))['2015']}
    assert got == {'B ONE': 2}
