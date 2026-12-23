"""The win-probability formula, the team strength behind it, and the game clock of Replay and WPA."""
import json
import os

import numpy as np
import pandas as pd
import pytest

import fit_wp_model
import team_strength as ts
import wp_model_utils as wp
from calculate_wpa import period_seconds, play_wpa
from preprocess_wp_data import process_game, scoring_runs, steady_clock
from season_config import COMPLETED_SEASONS, CURRENT_SEASON

ROOT = os.path.join(os.path.dirname(__file__), '..')


# ── formula ───────────────────────────────────────────────────

def test_a_point_always_helps_and_time_makes_a_lead_safer():
    margins = np.arange(-40, 41)
    for secs in (1, 30, 300, 1200, 2400):
        assert (np.diff(wp.predict_wp_batch(margins, secs)) >= 0).all()
    assert (np.diff(wp.predict_wp_batch(5, np.array([2400, 1800, 900, 300, 60, 5]), 0.0)) > 0).all()


def test_no_time_left_is_decided():
    assert wp.predict_wp(1, 0) == 1 and wp.predict_wp(-1, 0) == 0 and wp.predict_wp(0, 0) == 0.5


def test_neutral_court_is_symmetric_and_home_court_is_not():
    edge = wp.pregame_edge(30, neutral=True)
    assert wp.predict_wp(4, 500, edge) + wp.predict_wp(-4, 500, -edge) == pytest.approx(1)
    assert wp.predict_wp(0, 2400, wp.pregame_edge(0, neutral=True)) == 0.5
    assert 0.62 < wp.predict_wp(0, 2400) < 0.68            # two equal teams at home


def test_period_clock():
    assert [wp.seconds_elapsed(p, s) for p, s in [(1, 600), (1, 0), (4, 0), (5, 300), (5, 0), (6, 60)]] == \
        [0, 600, 2400, 2400, 2700, 2940]
    assert [wp.seconds_left(p, s) for p, s in [(1, 600), (4, 30), (5, 30), (6, 300)]] == [2400, 30, 30, 300]


def test_unknown_game_counts_as_equal_teams_with_a_warning(capsys, monkeypatch):
    monkeypatch.setattr(wp, '_warned', set())
    assert wp.game_edge(1990, 1) == wp.pregame_edge()
    assert 'team_strength.py' in capsys.readouterr().out


# ── team strength ─────────────────────────────────────────────

def results(rows):
    return pd.DataFrame(rows, columns=ts.COLUMNS)


def test_strength_is_what_was_known_before_the_game():
    r = results([(2015, 2, '2015-10-20', 'RS', 'BBB', 'AAA', 70, 90), (2015, 1, '2015-10-13', 'RS', 'AAA', 'BBB', 95, 70),
                 (2016, 1, '2016-10-13', 'FF', 'AAA', 'BBB', 80, 79)])
    s, snap = ts.rate(r)
    assert s['2015']['1'] == [0, 0]                         # nothing known before the first game (by date)
    assert s['2015']['2'][0] < 0                            # AAA won by 25, then visits
    assert s['2016']['1'][0] > 0 and s['2016']['1'][1] == 1  # carried over, neutral court
    assert snap['2015']['AAA'] > 1500 > snap['2015']['BBB']


def test_bigger_wins_move_the_rating_more():
    def after(points):
        s, _ = ts.rate(results([(2015, 1, '2015-10-13', 'RS', 'AAA', 'BBB', 70 + points, 70),
                                (2015, 2, '2015-10-20', 'RS', 'AAA', 'BBB', 80, 70)]))
        return s['2015']['2'][0]
    assert after(30) > after(10) > after(1) > 0


def test_results_from_play_by_play_match_the_box_scores():
    pbp = pd.DataFrame({'Gamecode': [1, 1, 2, 3], 'POINTS_A': [50, 81, 70, 10], 'POINTS_B': [49, 80, 75, 12]})
    schedule = [{'gamecode': f'E2026_{g}', 'round': 'RS', 'date': 'Oct 02, 2026', 'homecode': 'AAA', 'awaycode': 'BBB',
                 'played': p} for g, p in ((1, 'true'), (2, 'true'), (3, 'false'), (4, 'true'))]
    out = ts.pbp_results(pbp, schedule, 2026)
    assert out[['gamecode', 'home_pts', 'away_pts']].values.tolist() == [[1, 81, 80], [2, 70, 75]]   # 3 is still on
    assert set(out['date']) == {'2026-10-02'}


def test_every_game_with_play_by_play_has_a_strength():
    # the committed file must not fall behind the games it is used for
    strengths = json.load(open(os.path.join(ROOT, 'data_cache', 'team_strength.json'), encoding='utf-8'))
    for season in (COMPLETED_SEASONS[-1], CURRENT_SEASON):
        path = os.path.join(ROOT, 'data_cache', f'pbp_{season}.csv')
        if os.path.exists(path):
            games = set(pd.read_csv(path, usecols=['Gamecode'])['Gamecode'].astype(int).astype(str))
            assert not games - set(strengths.get(str(season), {})), season
    snapshots = json.load(open(os.path.join(ROOT, 'data_cache', 'elo_season_snapshots.json'), encoding='utf-8'))
    assert str(COMPLETED_SEASONS[-1]) in snapshots


# ── clocks ────────────────────────────────────────────────────

def test_a_wrong_clock_takes_the_time_of_the_play_before():
    assert steady_clock([10, 20, 590, 30, 40]) == [0, 1, 1, 3, 4]      # one clock too late
    assert steady_clock([500, 510, 20, 530]) == [0, 1, 1, 3]           # one too early
    assert steady_clock([900, 10, 20]) == [1, 1, 2]
    assert steady_clock([]) == []


def game(plays):
    """plays: (period, clock, team, points A, points B)"""
    df = pd.DataFrame(plays, columns=['PERIOD', 'MARKERTIME', 'CODETEAM', 'POINTS_A', 'POINTS_B'])
    return df.assign(Gamecode=1, PLAYER='X, Y', PLAYINFO='Two Pointer', PLAYTYPE='2FGM')


OT = [(1, '09:00', 'AAA', 2, 0), (4, '00:10', 'BBB', 2, 2), (5, '04:00', 'AAA', 4, 2), (5, '00:05', 'BBB', 4, 4),
      (6, '03:00', 'BBB', 4, 6)]


def test_overtime_follows_regulation_in_replay():
    timeline, a, b, sa, sb = process_game(game(OT), ['AAA', 'BBB'], 5.0)
    assert (a, b, sa, sb) == ('AAA', 'BBB', 4, 6)
    assert [(t['e'], t['s'], t['p']) for t in timeline] == \
        [(60, 2340, 1), (2390, 10, 4), (2460, 240, 5), (2695, 5, 5), (2820, 180, 6), (3000, 0, 6)]
    assert timeline[-1]['w'] == 0 and timeline[1]['w'] == pytest.approx(wp.predict_wp(0, 10, 5.0), abs=1e-4)


def test_minute_only_quarter_start_stays_in_its_quarter():
    timeline, *_ = process_game(game([(1, '01:00', 'AAA', 2, 0), (2, '10:00', 'BBB', 2, 2)]), ['AAA', 'BBB'])
    assert [(t['e'], t['p']) for t in timeline[:2]] == [(540, 1), (600, 2)]


def test_scoring_runs_reach_into_overtime():
    plays = [(1, '09:00', 'BBB', 0, 2)] + [(5, f'0{4 - k}:00', 'AAA', 2 * (k + 1), 2) for k in range(4)]
    timeline, a, b, *_ = process_game(game(plays), ['AAA', 'BBB'])
    assert scoring_runs(timeline, a, b) == [{'t': 'AAA', 'p': 8, 'st': 2460, 'en': 2700}]


def test_wpa_reads_the_blank_clock_that_opens_a_period_as_a_full_period():
    rows = [('BP', 4, None), ('2FGM', 4, '09:30'), ('AS', 4, None), ('EP', 4, None), ('BP', 5, None), ('2FGM', 5, '04:00')]
    df = pd.DataFrame(rows, columns=['PLAYTYPE', 'PERIOD', 'MARKERTIME']).assign(Gamecode=1)
    assert period_seconds(df).tolist() == [600, 570, 570, 0, 300, 240]


def test_a_quarter_break_moves_no_win_probability():
    # the first play of the 4th quarter used to be charged for a jump from 100% back to the real probability
    rows = [('2FGM', 1, '05:00', 'AAA', 'P1', 2, 0), ('BP', 4, None, None, None, None, None),
            ('AS', 4, '09:59', 'AAA', 'P2', None, None), ('2FGM', 4, '09:00', 'AAA', 'P1', 4, 0)]
    df = pd.DataFrame(rows, columns=['PLAYTYPE', 'PERIOD', 'MARKERTIME', 'CODETEAM', 'PLAYER', 'POINTS_A', 'POINTS_B'])
    out = play_wpa(df.assign(Gamecode=1, Season=1990))
    assert abs(out.loc[out['PLAYER'] == 'P2', 'WPA'].sum()) < 0.1


# ── fit ───────────────────────────────────────────────────────

def test_game_states_carry_the_score_between_plays():
    g = pd.DataFrame({'PERIOD': [1, 1, 4, 5], 'MARKERTIME': ['09:45', '05:13', '00:31', '04:11'],
                      'POINTS_A': [2, 2, 5, 7], 'POINTS_B': [0, 3, 5, 5]})
    s = fit_wp_model.game_states(g)
    at = dict(zip(s[:, 0].tolist()[:-9], s[:, 1].tolist()))
    assert at[2370] == 2 and at[2130] == 2 and at[2100] == -1 and at[1500] == -1 and at[30] == 0
    assert s[-9:, 1].tolist() == [0] + [2] * 8 and s[-1, 0] == 30
    assert fit_wp_model.game_states(g.assign(MARKERTIME='05:00')) is None        # a minute-only clock


def test_game_control_starts_level():
    """An underdog that leads all the way made no comeback, whatever its chance before tip-off."""
    from calculate_gci import compute_game_metrics, level_start
    plays = [{'e': 0, 's': 2400, 'a': 0, 'b': 0, 'p': 1, 'w': 0.1}, {'e': 1200, 's': 1200, 'a': 40, 'b': 30, 'p': 2, 'w': 0.4},
             {'e': 2400, 's': 0, 'a': 80, 'b': 70, 'p': 4, 'w': 1.0}]
    level = level_start(plays)
    assert level[0]['w'] == 0.5 and level[-1]['w'] == 1.0 and level[1]['w'] == pytest.approx(0.79, abs=0.01)
    assert compute_game_metrics(plays, True)['comeback'] == 0.9
    assert compute_game_metrics(level, True)['comeback'] == 0.5
    assert plays[0]['w'] == 0.1         # the replay file's own curve is left alone


def test_stray_rows_after_the_end_make_no_overtime():
    timeline, *_ = process_game(game([(1, '01:00', 'AAA', 2, 0), (4, '01:00', 'BBB', 2, 3), (5, '05:00', 'BBB', 2, 3)]), ['AAA', 'BBB'])
    assert (timeline[-1]['e'], timeline[-1]['p']) == (2400, 4)


def test_a_box_score_without_points_is_left_to_the_play_by_play(tmp_path):
    from team_strength import box_results
    rows = ['gamecode,date,phase,team,opp,home,team_pts,opp_pts', '1,2026-10-01,RS,AAA,BBB,True,80,70',
            '1,2026-10-01,RS,BBB,AAA,False,70,80', '2,2026-10-02,RS,CCC,DDD,True,,', '2,2026-10-02,RS,DDD,CCC,False,,']
    (tmp_path / 'player_games_2026.csv').write_text('\n'.join(rows))
    assert box_results(2026, str(tmp_path)).gamecode.tolist() == [1]
