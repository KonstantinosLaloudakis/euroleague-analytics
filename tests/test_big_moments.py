import os

import numpy as np
import pandas as pd
import pytest

import big_moments as bm
from preprocess_wp_data import parse_marker_time
from wp_model_utils import predict_wp, predict_wp_batch, pregame_edge

E = 0.0


def make_game(plays, phase='RS', rnd=3, gc=7):
    """plays: (period, marker, team, pid, playtype, pts_a, pts_b). Rows get ascending NUMBEROFPLAY.
    Two filler rows seed both team codes."""
    rows = [(1, '10:00', 'AAA', 'P000001', 'IN', np.nan, np.nan),
            (1, '10:00', 'BBB', 'P000002', 'IN', np.nan, np.nan)] + list(plays)
    df = pd.DataFrame(rows, columns=['PERIOD', 'MARKERTIME', 'CODETEAM', 'PLAYER_ID', 'PLAYTYPE',
                                     'POINTS_A', 'POINTS_B'])
    df.insert(0, 'NUMBEROFPLAY', range(1, len(df) + 1))
    df.insert(0, 'Gamecode', gc)
    df['Phase'] = phase
    df['Round'] = rnd
    return df


def lead_in(a, b):
    """A seed scoring row so that the running score becomes a-b by the first test play (A scores first)."""
    return (1, '09:00', 'AAA', 'P000001', '2FGM', a, b)


def test_swing_matches_replay_wp():
    # the first feed score (70-70) is a baseline: the feed leaves the score blank on a game's first plays
    g = make_game([(3, '01:00', 'AAA', 'P000001', '2FGM', 70, 70), (4, '00:05', 'AAA', 'P000001', '2FGM', 72, 70)])
    moments, counts = bm.game_moments(g, 2015, E)
    m = moments[-1]
    secs = parse_marker_time('00:05', 4)
    expect = round((predict_wp(2, secs, E) - predict_wp(0, secs, E)) * 100, 1)
    assert m['swing'] == expect
    assert m['before'] == '70-70' and m['after'] == '72-70'
    assert m['clock'] == '00:05' and m['secs_left'] == 5 and m['period'] == 4
    assert m['shot'] == '2PT' and m['player'] == '000001' and m['team'] == 'AAA' and m['opp'] == 'BBB'
    assert counts['baseline_rows'] == 1 and counts['skipped_bad_delta'] == 0 and len(moments) == 1


def test_a_basket_never_hurts_the_scorer():
    g = make_game([(p, f'{m:02d}:30', t, 'P000001', '2FGM', a, b) for p, m, t, a, b in
                   [(1, 9, 'AAA', 2, 0), (2, 5, 'BBB', 2, 2), (3, 1, 'BBB', 2, 4), (4, 0, 'AAA', 4, 4)]])
    for edge in (-12.0, 0.0, 12.0):
        assert all(m['swing'] >= 0 for m in bm.game_moments(g, 2015, edge)[0])


def seed(a, b):
    """Plays that walk the score from 0-0 to a-b through valid deltas (one +3 per step, then the rest)."""
    plays, ra, rb = [], 0, 0
    t = 0
    while ra < a or rb < b:
        t += 1
        marker = f'{9 - t // 60:02d}:{59 - t % 60:02d}'
        if ra < a:
            step = min(3, a - ra)
            ra += step
            plays.append((1, marker, 'AAA', 'P000001', {1: 'FTM', 2: '2FGM', 3: '3FGM'}[step], ra, rb))
        else:
            step = min(3, b - rb)
            rb += step
            plays.append((1, marker, 'BBB', 'P000002', {1: 'FTM', 2: '2FGM', 3: '3FGM'}[step], ra, rb))
    return plays


def test_swing_from_scorer_view_for_team_b():
    g = make_game(seed(70, 70) + [(4, '00:05', 'BBB', 'P000002', '2FGM', 70, 72)])
    moments, _ = bm.game_moments(g, 2015, E)
    m = moments[-1]
    assert m['team'] == 'BBB' and m['before'] == '70-70' and m['after'] == '72-70'
    assert m['swing'] > 0


def test_swing_team_a_exact():
    g = make_game(seed(70, 70) + [(4, '00:05', 'AAA', 'P000001', '2FGM', 72, 70)])
    m = bm.game_moments(g, 2015, E)[0][-1]
    secs = parse_marker_time('00:05', 4)
    assert m['swing'] == round((predict_wp(2, secs, E) - predict_wp(0, secs, E)) * 100, 1)
    assert m['swing'] > 30


def test_ft_trip_merged():
    g = make_game(seed(60, 60) + [(4, '02:00', 'AAA', 'P000001', 'FTM', 61, 60),
                                  (4, '02:00', 'AAA', 'P000001', 'FTM', 62, 60)])
    moments, _ = bm.game_moments(g, 2015, E)
    m = moments[-1]
    assert m['shot'] == 'FT' and m['ft'] == 2
    assert m['before'] == '60-60' and m['after'] == '62-60'
    secs = parse_marker_time('02:00', 4)
    assert m['swing'] == round((predict_wp(2, secs, E) - predict_wp(0, secs, E)) * 100, 1)
    assert len([x for x in moments if x['clock'] == '02:00']) == 1


def test_and_one_two_moments():
    g = make_game(seed(60, 60) + [(4, '02:00', 'AAA', 'P000001', '2FGM', 62, 60),
                                  (4, '02:00', 'AAA', 'P000001', 'FTM', 63, 60)])
    moments, _ = bm.game_moments(g, 2015, E)
    last = [x for x in moments if x['clock'] == '02:00']
    assert [x['shot'] for x in last] == ['2PT', 'FT'] and last[1]['ft'] == 1


def test_bad_delta_skipped():
    base = seed(60, 60)
    g = make_game(base + [(4, '05:00', 'AAA', 'P000001', '2FGM', 64, 60)])      # +4 jump
    moments, counts = bm.game_moments(g, 2015, E)
    assert counts['skipped_bad_delta'] == 1
    assert len(moments) == len(seed(60, 60))
    g = make_game(base + [(4, '05:00', 'AAA', 'P000001', '2FGM', 58, 60)])       # decrease
    moments, counts = bm.game_moments(g, 2015, E)
    assert counts['skipped_bad_delta'] == 1 and len(moments) == len(base)


def test_decrease_then_restore_credits_nothing():
    g = make_game(seed(60, 60) + [(4, '05:00', 'AAA', 'P000001', '2FGM', 58, 60),
                                  (4, '04:59', 'AAA', 'P000001', '2FGM', 60, 60)])
    moments, counts = bm.game_moments(g, 2015, E)
    assert counts['skipped_bad_delta'] == 1 and len(moments) == len(seed(60, 60))


def test_late_row_skipped():
    g = make_game(seed(60, 60) + [(4, '05:00', 'AAA', 'P000001', '2FGM', 62, 60),
                                  (2, '05:00', 'AAA', 'P000001', '2FGM', 64, 60)])
    moments, counts = bm.game_moments(g, 2015, E)
    assert counts['skipped_late'] == 1
    assert moments[-1]['after'] == '62-60'


def test_no_player_skipped_and_counted():
    g = make_game(seed(60, 60) + [(4, '05:00', 'AAA', None, '2FGM', 62, 60)])
    moments, counts = bm.game_moments(g, 2015, E)
    assert counts['skipped_no_player'] == 1 and len(moments) == len(seed(60, 60))
    assert counts['scoring_rows'] == len(seed(60, 60)) + 1


@pytest.mark.parametrize('period,marker,margin,expected', [
    (4, '04:59', -5, True), (4, '05:01', -5, False), (5, '04:00', 6, False), (6, '00:30', 0, True),
    (4, '05:00', 5, True), (3, '00:30', 0, False), (4, '02:00', 6, False)])
def test_clutch_flag(period, marker, margin, expected):
    assert bm._is_clutch(period, bm._period_secs(marker), margin) is expected


def test_clutch_flag_through_game_moments():
    # A scores from -5 (A trailing 55-60) at Q4 4:59
    g = make_game(seed(55, 60) + [(4, '04:59', 'AAA', 'P000001', '2FGM', 57, 60)])
    assert bm.game_moments(g, 2015, E)[0][-1]['clutch'] is True
    g = make_game(seed(55, 60) + [(4, '05:01', 'AAA', 'P000001', '2FGM', 57, 60)])
    assert bm.game_moments(g, 2015, E)[0][-1]['clutch'] is False


def test_overtime_go_ahead_large_swing():
    g = make_game(seed(80, 80) + [(5, '00:02', 'AAA', 'P000001', '2FGM', 82, 80)])
    m = bm.game_moments(g, 2015, E)[0][-1]
    assert m['period'] == 5 and m['clock'] == '00:02' and m['clutch'] is True
    assert m['swing'] > 30


def test_ot_wp_sanity():
    tie = predict_wp(0, parse_marker_time('00:05', 5), E)
    lead3 = predict_wp(3, parse_marker_time('00:02', 5), E)
    assert 0.4 < tie < 0.6
    assert lead3 > 0.9


@pytest.mark.parametrize('code,label', [('3FGM', '3PT'), ('2FGM', '2PT'), ('DUNK', 'Dunk'),
                                        ('LAYUPMD', 'Layup'), ('FTM', 'FT')])
def test_shot_labels(code, label):
    pts = {'3FGM': 3, '2FGM': 2, 'DUNK': 2, 'LAYUPMD': 2, 'FTM': 1}[code]
    g = make_game([(2, '05:00', 'AAA', 'P000001', code, pts, 0)])
    m = bm.game_moments(g, 2015, E)[0][0]
    assert m['shot'] == label


def test_unmapped_code_falls_back_to_points():
    g = make_game([(2, '05:00', 'AAA', 'P000001', 'WEIRD', 3, 0)])
    assert bm.game_moments(g, 2015, E)[0][0]['shot'] == '3PT'


def test_phase_mapping():
    assert bm.map_phase('TS') == 'RS' and bm.map_phase(np.nan) == 'RS' and bm.map_phase(None) == 'RS'
    for p in ('PI', 'PO', 'FF', 'RS'):
        assert bm.map_phase(p) == p
    g = make_game([(2, '05:00', 'AAA', 'P000001', '2FGM', 2, 0)], phase='TS', rnd=4)
    m = bm.game_moments(g, 2015, E)[0][0]
    assert m['phase'] == 'RS' and m['round'] == 4
    g = make_game([(2, '05:00', 'AAA', 'P000001', '2FGM', 2, 0)], phase='PO')
    assert bm.game_moments(g, 2015, E)[0][0]['phase'] == 'PO'


def test_batch_equals_scalar():
    rng = np.random.default_rng(1)
    n = 400
    margin = rng.integers(-30, 31, n)
    secs = np.concatenate([rng.integers(0, 2401, n - 100), rng.integers(0, 301, 100)])
    edge = rng.normal(5, 6, n)
    scalar = np.array([predict_wp(int(m), int(s), float(e)) for m, s, e in zip(margin, secs, edge)])
    assert np.max(np.abs(scalar - predict_wp_batch(margin, secs, edge))) < 1e-12


def test_season_matches_game():
    g = make_game(seed(70, 70) + [(4, '00:05', 'AAA', 'P000001', '2FGM', 72, 70)])
    df, counts = bm.season_moments(g, 2999)
    assert counts['games'] == 1 and len(df) == len(seed(70, 70)) + 1
    one = bm.game_moments(g, 2999, pregame_edge())[0][-1]     # an unknown game: equal teams, home court
    assert df.iloc[-1]['swing'] == one['swing']


def moments_frame(rows):
    base = dict(season=2015, gamecode=1, phase='RS', round=1, period=4, clock='00:10', secs_left=10, player='p1',
                team='AAA', opp='BBB', shot='2PT', ft=0, swing=1.0, before='0-0', after='2-0', clutch=False,
                name='NAME')
    return pd.DataFrame([{**base, **r} for r in rows])


def games_frame(player, n, phase='RS', season=2015):
    return pd.DataFrame({'player': player, 'season': season, 'phase': phase, 'gamecode': range(n)})


def test_leaders_minimum_games():
    df = moments_frame([dict(player='a', swing=5.0), dict(player='b', swing=4.0)])
    games = pd.concat([games_frame('a', 49), games_frame('b', 50)])
    out = bm.leaders(df, games, 'ALL', 'career')
    assert [x['player'] for x in out] == ['b']
    out = bm.leaders(df, games, 'ALL', 'season')   # season minimum is 10: both qualify
    assert [x['player'] for x in out] == ['a', 'b']
    df = moments_frame([dict(player='a', swing=5.0, phase='PO'), dict(player='b', swing=4.0, phase='PO')])
    games = pd.concat([games_frame('a', 9, 'PO'), games_frame('b', 10, 'PO')])
    assert [x['player'] for x in bm.leaders(df, games, 'PO', 'career')] == ['b']
    assert [x['player'] for x in bm.leaders(df, games, 'PO', 'season')] == ['a', 'b']
    assert bm.leaders(df, games, 'RS', 'career') == []


def test_leaders_sums_and_fields():
    df = moments_frame([dict(player='a', swing=25.0, clutch=True, secs_left=3), dict(player='a', swing=5.5),
                        dict(player='a', swing=1.0, team='CCC', season=2014, gamecode=3)])
    out = bm.leaders(df, games_frame('a', 60), 'ALL', 'career')[0]
    assert out['wpa'] == 0.32 and out['clutch'] == 0.25 and out['big'] == 1 and out['games'] == 60
    assert out['teams'] == ['AAA', 'CCC'] and out['name'] == 'NAME'
    assert out['best']['swing'] == 25.0
    assert bm.leaders(df, games_frame('a', 60), 'ALL', 'career', by='clutch')[0]['player'] == 'a'


def test_top_moments_order_and_cap():
    rows = [dict(swing=float(i % 10), gamecode=i, secs_left=i % 7, season=2000 + i % 5) for i in range(30)]
    out = bm.top_moments(moments_frame(rows), 'ALL')
    assert len(out) == 25
    keys = [(-r['swing'], r['secs_left'], -r['season']) for r in out]
    assert keys == sorted(keys)
    assert bm.top_moments(moments_frame(rows), 'PO') == []


def test_top_moments_tiebreak():
    rows = [dict(swing=9.0, secs_left=5, season=2010, gamecode=1), dict(swing=9.0, secs_left=2, season=2010, gamecode=2),
            dict(swing=9.0, secs_left=2, season=2012, gamecode=3)]
    assert [r['gamecode'] for r in bm.top_moments(moments_frame(rows), 'ALL')] == [3, 2, 1]


def test_top_moments_hundred_tie_by_phase_then_deficit():
    rows = [dict(swing=100.0, gamecode=1, phase='RS', before='73-74', secs_left=0),
            dict(swing=100.0, gamecode=2, phase='FF', before='80-81', secs_left=0),
            dict(swing=100.0, gamecode=3, phase='PO', before='70-71', secs_left=0),
            dict(swing=100.0, gamecode=4, phase='PO', before='70-73', secs_left=0),   # bigger deficit first
            dict(swing=100.0, gamecode=5, phase='PI', before='60-61', secs_left=0)]
    assert [r['gamecode'] for r in bm.top_moments(moments_frame(rows), 'ALL')] == [2, 4, 3, 5, 1]


def test_real_season_sanity():
    path = 'data_cache/pbp_2015.csv'
    if not os.path.exists(path):
        pytest.skip('no cache')
    pbp = pd.read_csv(path, low_memory=False)
    df, counts = bm.season_moments(pbp, 2015)
    assert df['swing'].between(0, 100).all()
    assert counts['baseline_rows'] / counts['games'] < 0.02
    skipped = counts['skipped_late'] + counts['skipped_bad_delta'] + counts['skipped_no_player']
    assert skipped / counts['scoring_rows'] <= 0.005
    assert df['swing'].max() >= 40


def minute_only_game(plays):
    """A game whose clocks only ever read MM:00 (the 2007-2010 feed)."""
    return make_game(plays)


def test_minute_only_game_interpolates_seconds():
    plays = [(4, '10:00', 'AAA', 'P000001', '2FGM', 2, 0)]
    # three events share the final minute; the basket is the middle one
    plays += [(4, '01:00', 'BBB', 'P000002', '2FGA', np.nan, np.nan),
              (4, '01:00', 'AAA', 'P000001', '2FGM', 4, 0),
              (4, '01:00', 'BBB', 'P000002', 'TO', np.nan, np.nan)]
    g = make_game(plays)
    moments, _ = bm.game_moments(g, 2999, 0.0)
    m = moments[-1]
    assert m['approx'] is True
    assert m['secs_left'] == 30 and m['clock'] == '00:30'      # 2nd of 3 rows: 60 - 2 * 60 / 4
    expect = round((predict_wp(4, 30, 0.0) - predict_wp(2, 30, 0.0)) * 100, 1)
    assert m['swing'] == expect
    assert moments[0]['approx'] is True


def test_second_resolution_game_is_not_approx():
    g = make_game(seed(60, 60) + [(4, '00:05', 'AAA', 'P000001', '2FGM', 62, 60)])
    assert all(m['approx'] is False for m in bm.game_moments(g, 2015, E)[0])


def test_two_ft_trips_in_one_minute_stay_two_moments():
    plays = [(4, '02:00', 'AAA', 'P000001', '2FGM', 2, 0),
             (4, '01:00', 'AAA', 'P000001', 'FTM', 3, 0),
             (4, '01:00', 'AAA', 'P000001', 'FTM', 4, 0),
             (4, '01:00', 'BBB', 'P000002', '2FGM', 4, 2),
             (4, '01:00', 'AAA', 'P000001', 'FTM', 5, 2),
             (4, '01:00', 'AAA', 'P000001', 'FTA', np.nan, np.nan),
             (4, '01:00', 'AAA', 'P000001', 'FTM', 6, 2)]
    moments, _ = bm.game_moments(make_game(plays), 2999, 0.0)
    fts = [m for m in moments if m['shot'] == 'FT']
    assert [m['ft'] for m in fts] == [2, 2]


def test_ft_trip_needs_consecutive_rows_even_at_same_clock():
    g = make_game(seed(60, 60) + [(4, '02:10', 'AAA', 'P000001', 'FTM', 61, 60),
                                  (4, '02:10', 'BBB', 'P000002', 'RV', np.nan, np.nan),
                                  (4, '02:10', 'AAA', 'P000001', 'FTM', 62, 60)])
    fts = [m for m in bm.game_moments(g, 2999, 0.0)[0] if m['shot'] == 'FT' and m['clock'] == '02:10']
    assert [m['ft'] for m in fts] == [1, 1]


def test_opening_baskets_count():
    g = make_game([(1, '09:30', 'AAA', 'P000001', '2FGM', 2, np.nan), (1, '09:00', 'AAA', 'P000001', '3FGM', 5, np.nan),
                   (1, '08:30', 'BBB', 'P000002', '2FGM', 5, 2)])
    moments, counts = bm.game_moments(g, 2999, 0.0)
    assert len(moments) == 3 and counts['baseline_rows'] == 0 and moments[0]['before'] == '0-0'
    assert moments[2]['team'] == 'BBB'


def test_zero_and_one_second_valued_alike():
    a = make_game(seed(80, 80) + [(4, '00:00', 'AAA', 'P000001', '2FGM', 82, 80)])
    b = make_game(seed(80, 80) + [(4, '00:01', 'AAA', 'P000001', '2FGM', 82, 80)])
    ma, mb = bm.game_moments(a, 2999, 0.0)[0][-1], bm.game_moments(b, 2999, 0.0)[0][-1]
    assert ma['swing'] == mb['swing'] < 100 and ma['clock'] == '00:00'
