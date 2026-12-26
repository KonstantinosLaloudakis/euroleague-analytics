"""coach_decisions.py on small hand-made games: home team HOM (points A), away team AWY (points B)."""
import json

import numpy as np
import pandas as pd
import pytest

import coach_decisions as cd
import shot_quality

POINTS = {'2FGM': 2, '3FGM': 3, 'FTM': 1}


def clock(seconds):
    return f'{seconds // 60:02d}:{seconds % 60:02d}'


def game(rows):
    """rows = (period, seconds left, playtype, team, player, playinfo); the score is filled in as the feed does."""
    a = b = 0
    out = []
    for n, row in enumerate(rows):
        period, left, kind, team, player, info = (list(row) + ['', ''])[:6]
        points = POINTS.get(kind, 0)
        a += points if team == 'HOM' else 0
        b += points if team == 'AWY' else 0
        out.append({'NUMBEROFPLAY': n, 'PERIOD': period, 'MINUTE': (period - 1) * 10 + (600 - left) // 60 + 1,
                    'MARKERTIME': clock(left), 'PLAYTYPE': kind, 'CODETEAM': team,
                    'PLAYER_ID': f'P{player}' if player else None, 'PLAYINFO': info,
                    'POINTS_A': a if points else np.nan, 'POINTS_B': b if points else np.nan})
    return pd.DataFrame(out)


# one basket each, so both teams are known; a second-level clock
OPENING = [(1, 590, '2FGM', 'HOM', 'h9'), (1, 577, '2FGM', 'AWY', 'v9')]


def rotation(**players):
    """code = (side 'a'/'b', starter, intervals)."""
    return {'ta': 'HOM', 'tb': 'AWY',
            'players': [{'code': c, 't': t, 'st': st, 'iv': [[s, e, 0] for s, e in iv]}
                        for c, (t, st, iv) in players.items()]}


def fouls(code, team, at, info=2):
    return [(1, 600 - at, 'CM', team, code, f'Foul ({info})')]


def early(rows, rot):
    return cd.game_totals(game(rows), rot)['early']


# ── Early fouls ──────────────────────────────────────────────

@pytest.mark.parametrize('off, rested', [(100, 1), (160, 1), (161, 0), (2000, 0)])
def test_taken_off_within_60_seconds(off, rested):
    rows = OPENING + fouls('h1', 'HOM', 50, 1) + fouls('h1', 'HOM', 100)
    cases = early(rows, rotation(h1=('a', 1, [[0, off]])))
    assert cases == [[1, 100, rested, 2, cases[0][4]]]


def test_one_foul_count_is_kept_for_starters_in_the_first_quarter():
    rows = OPENING + fouls('h1', 'HOM', 50, 1) + fouls('h2', 'HOM', 70, 1) + fouls('h3', 'HOM', 80, 1)
    out = cd.game_totals(game(rows), rotation(h1=('a', 1, [[0, 110]]), h2=('a', 1, [[0, 131]]),
                                              h3=('a', 0, [[0, 90]])))
    assert out['one'] == [2, 1] and out['early'] == []


@pytest.mark.parametrize('rot', [
    {'h1': ('a', 0, [[0, 100]])},            # not a starter
    {'h1': ('a', 1, [[0, 90], [200, 300]])},  # not on court at the foul
    {'zz': ('a', 1, [[0, 100]])},            # not in the rotation
])
def test_not_a_case(rot):
    assert early(OPENING + fouls('h1', 'HOM', 100), rotation(**rot)) == []


def test_second_quarter_bench_fouls_and_fouls_without_a_count_are_not_cases():
    rows = OPENING + [(2, 500, 'CM', 'HOM', 'h1', 'Foul (2)'), (1, 300, 'CM', 'HOM', 'h2', 'Foul'),
                      (1, 290, 'RV', 'HOM', 'h2', 'Foul Drawn (2)')]
    out = cd.game_totals(game(rows), rotation(h1=('a', 1, [[0, 2400]]), h2=('a', 1, [[0, 2400]])))
    assert out['early'] == [] and out['one'] == [0, 0]


def test_leaves_in_the_same_second_last_minute_of_the_quarter_and_back_within_the_minute():
    rot = rotation(h1=('a', 1, [[0, 100]]), h2=('a', 1, [[0, 600], [900, 1200]]),
                   h3=('a', 1, [[0, 200], [230, 2400]]))
    rows = OPENING + fouls('h1', 'HOM', 100) + fouls('h3', 'HOM', 190) + fouls('h2', 'HOM', 570)
    assert [(c[1], c[2]) for c in early(rows, rot)] == [(100, 1), (190, 1), (570, 1)]


def test_two_fouls_in_the_same_second_an_offensive_foul_and_the_fouls_at_the_end():
    rows = OPENING + fouls('h1', 'HOM', 100, 1) + [(1, 500, 'OF', 'HOM', 'h1', 'Offensive Foul (2)')]
    rows += [(3, 200, 'CM', 'HOM', 'h1', 'Foul (3)'), (4, 100, 'CMU_FL', 'HOM', 'h1', 'Foul (5)')]
    out = cd.game_totals(game(rows), rotation(h1=('a', 1, [[0, 2400]])))
    assert [c[:4] for c in out['early']] == [[1, 100, 0, 5]] and out['one'] == [1, 0]


@pytest.mark.parametrize('team, code, home, net', [('HOM', 'h1', 1, 3), ('AWY', 'v1', 0, -3)])
def test_net_is_the_teams_margin_at_half_time_less_60_seconds_after_the_foul(team, code, home, net):
    # HOM +3 - 0 = +3 at t + 60; then HOM scores 3 and AWY 2 (ignored: before t + 60), after it HOM 5 and AWY 2
    rows = OPENING + fouls(code, team, 100) + [
        (1, 460, '3FGM', 'HOM', 'h9'),                                   # 140 s: inside the minute
        (1, 430, '3FGM', 'HOM', 'h9'), (2, 300, '2FGM', 'HOM', 'h9'), (2, 200, '2FGM', 'AWY', 'v9'),
        (3, 500, '3FGM', 'AWY', 'v9')]                                   # after half-time
    rot = rotation(**{code: ('a' if home else 'b', 1, [[0, 2400]])})
    assert early(rows, rot) == [[home, 100, 0, 2, net]]


def test_minute_only_clocks_leave_the_game_out_and_no_rotation_leaves_out_only_the_fouls():
    minute = game([(1, 540, '2FGM', 'HOM', 'h9'), (1, 480, '2FGM', 'AWY', 'v9')])
    assert cd.game_totals(minute, rotation()) is None
    out = cd.game_totals(game(OPENING + fouls('h1', 'HOM', 100)), None)
    assert out['early'] is None and out['one'] == [0, 0]


# ── Two-for-one ──────────────────────────────────────────────

def window(start, shot, period=1, more=()):
    """AWY scores with `start` s left, HOM then shoots (a two) with `shot` s left."""
    return OPENING + [(period, start, '2FGM', 'AWY', 'v9'), (period, shot, '2FGM', 'HOM', 'h9'), *more]


@pytest.mark.parametrize('start, inside', [(31, False), (32, True), (43, True), (44, False)])
def test_the_window_is_32_to_43_seconds(start, inside):
    two = cd.game_totals(game(window(start, 20)), None)['two']
    assert (str(start) in two['win']) is inside


@pytest.mark.parametrize('shot, early_', [(28, True), (27, False)])
def test_early_is_a_first_shot_with_28_seconds_left(shot, early_):
    two = cd.game_totals(game(window(40, shot)), None)['two']
    # HOM +2 from the basket row to the end of the quarter, for either kind
    assert two['win']['40'] == ([1, 2, 4, 0, 0, 0] if early_ else [0, 0, 0, 1, 2, 4])


def test_the_value_runs_to_the_end_of_the_quarter_from_the_side_of_the_team():
    more = [(1, 10, '3FGM', 'AWY', 'v9'), (2, 590, '3FGM', 'HOM', 'h9')]
    two = cd.game_totals(game(window(40, 30, more=more)), None)['two']
    assert two['win']['40'] == [1, -1, 1, 0, 0, 0]


def test_quarter_four_and_an_unknown_start_are_left_out():
    assert cd.game_totals(game(window(40, 30, period=4)), None)['two']['win'] == {}
    rows = OPENING + [(2, 40, '2FGM', 'HOM', 'h9')]                   # first of the period
    assert cd.game_totals(game(rows), None)['two']['win'] == {}


def test_ordinary_minutes_take_four_possessions():
    rows = OPENING + [(1, 300, '2FGM', 'AWY', 'v9'), (1, 290, '2FGM', 'HOM', 'h9'), (1, 280, '3FGM', 'AWY', 'v9'),
                      (1, 270, '2FGM', 'HOM', 'h9'), (1, 260, '2FGM', 'AWY', 'v9'), (1, 250, '3FGM', 'HOM', 'h9')]
    ctl = cd.game_totals(game(rows), None)['two']['ctl']
    # five possessions start with 90-420 s left, each shooting after 10 s; over itself and the next three: -1, 0 and,
    # to the end of the quarter, +3, -1, +3
    assert ctl == {'10': [5, 4, 20]}


def test_gain_and_error_match_a_direct_calculation():
    rng = np.random.default_rng(1)
    win = [(int(rng.integers(32, 44)), bool(rng.integers(2)), int(rng.integers(-4, 6))) for _ in range(60)]
    ctl = [(int(rng.integers(0, 25)), int(rng.integers(-5, 6))) for _ in range(300)]
    sums = {'win': {}, 'ctl': {}}
    for t0, is_early, v in win:
        row = sums['win'].setdefault(str(t0), [0] * 6)
        at = 0 if is_early else 3
        row[at] += 1
        row[at + 1] += v
        row[at + 2] += v * v
    for s, v in ctl:
        row = sums['ctl'].setdefault(str(s), [0] * 3)
        row[0] += 1
        row[1] += v
        row[2] += v * v
    out = cd.two_for_one(sums, team_games=100)
    e = np.array([v for _, x, v in win if x], dtype=float)
    late = np.array([v for _, x, v in win if not x], dtype=float)
    spare = np.array([t0 - 28 for t0, _, _ in win])
    w = np.array([(spare >= s).mean() for s, _ in ctl])
    v = np.array([v for _, v in ctl], dtype=float)
    ce, cl = (w * v).sum() / w.sum(), ((1 - w) * v).sum() / (1 - w).sum()
    psi = w * (v - ce) / w.sum() - (1 - w) * (v - cl) / (1 - w).sum()
    se = np.sqrt(e.var(ddof=1) / len(e) + late.var(ddof=1) / len(late) + (psi ** 2).sum())
    assert out['n'] == 60 and out['early'] == round(len(e) / 60, 4) and out['per'] == 0.6
    assert out['quick'] == round(e.mean(), 3) and out['later'] == round(late.mean(), 3)
    assert out['gain'] == pytest.approx((e.mean() - late.mean()) - (ce - cl), abs=5e-4)
    assert out['pm'] == pytest.approx(1.96 * se, abs=5e-4)


def test_two_for_one_without_enough_cases_has_no_numbers():
    out = cd.two_for_one({'win': {}, 'ctl': {}}, team_games=0)
    assert out == {'n': 0, 'early': None, 'per': None, 'quick': None, 'later': None, 'gain': None, 'pm': None}


# ── Up three ─────────────────────────────────────────────────

def up_three(start, after, period=4, final=()):
    """AWY 4, HOM 7; AWY rebounds with `start` s left in `period`, then `after`."""
    rows = [(1, 590, '2FGM', 'AWY', 'v9'), (1, 577, '2FGM', 'HOM', 'h9'), (1, 560, '3FGM', 'HOM', 'h9'),
            (2, 500, '2FGM', 'AWY', 'v9'), (2, 400, '2FGM', 'HOM', 'h9'),
            (period, start + 8, '2FGA', 'HOM', 'h9'), (period, start, 'D', 'AWY', 'v9'), *after, *final]
    return cd.game_totals(game(rows), None)['up3']


SHOT = [(4, 3, '3FGA', 'AWY', 'v9')]


@pytest.mark.parametrize('start, counted', [(3, False), (4, True), (24, True), (25, False)])
def test_up_three_with_4_to_24_seconds(start, counted):
    assert up_three(start, [(4, 2, '3FGA', 'AWY', 'v9')]) == ([[0, 1]] if counted else [])


@pytest.mark.parametrize('code, fouled', [('CM', 1), ('CMU', 1), ('CMU_FL', 1), ('CMU_DI', 1), ('CMD', 1),
                                          ('CMT', 0), ('OF', 0)])
def test_a_foul_by_the_leader_before_the_shot(code, fouled):
    after = [(4, 9, code, 'HOM', 'h1', 'Foul (2)'), (4, 9, 'FTM', 'AWY', 'v9'), (4, 9, 'FTM', 'AWY', 'v9')]
    assert up_three(10, after) == [[fouled, 1]]


def test_three_free_throws_are_a_foul_on_a_three():
    after = [(4, 5, 'CM', 'HOM', 'h1', 'Foul (2)')] + [(4, 5, 'FTM', 'AWY', 'v9')] * 3
    assert up_three(10, after) == [[0, 0]]


def test_a_foul_after_the_shot_or_by_the_trailing_team_is_not_one():
    after = [(4, 5, '3FGA', 'AWY', 'v9'), (4, 4, 'CM', 'HOM', 'h1', 'Foul (2)')]
    assert up_three(10, after) == [[0, 1]]
    assert up_three(10, [(4, 5, 'CM', 'AWY', 'v1', 'Foul (2)'), (4, 4, '3FGA', 'AWY', 'v9')]) == [[0, 1]]


def test_the_leader_who_loses_and_overtime_and_the_third_quarter():
    after = [(5, 5, '3FGM', 'AWY', 'v9'), (5, 1, '3FGM', 'AWY', 'v9')]
    assert up_three(10, after, period=5) == [[0, 0]]
    assert up_three(10, [(3, 2, '3FGA', 'AWY', 'v9')], period=3) == []


def test_two_behind_is_not_a_case():
    rows = [(1, 590, '2FGM', 'AWY', 'v9'), (1, 577, '2FGM', 'HOM', 'h9'), (1, 560, '2FGM', 'HOM', 'h9'),
            (4, 20, '2FGA', 'HOM', 'h9'), (4, 10, 'D', 'AWY', 'v9'), (4, 5, '3FGA', 'AWY', 'v9')]
    assert cd.game_totals(game(rows), None)['up3'] == []


# ── Season totals and the file ───────────────────────────────

def totals(season, early, one=(0, 0), three_=(), games=1):
    """`early` = [(gc, home, t, rested, fouls, net)]."""
    return {'season': season, 'games': games, 'early_games': games, 'early': [list(c) for c in early],
            'one': list(one), 'two': {'win': {}, 'ctl': {}}, 'three': [list(c) for c in three_]}


def coach_of(season, gc, home):
    return {1: 'AAA', 2: 'BBB', 3: None}[gc % 4 or 3] if home else 'BBB'


NO_EDGE = lambda season, gc: 0.0


def test_season_totals_adds_up_games():
    rows = OPENING + fouls('h1', 'HOM', 100)
    out = cd.season_totals(2013, [(5, game(rows), rotation(h1=('a', 1, [[0, 110]]))), (6, game(rows), None),
                                  (7, game([(1, 540, '2FGM', 'HOM'), (1, 480, '2FGM', 'AWY')]), rotation())])
    assert out['season'] == 2013 and out['games'] == 2 and out['early_games'] == 1
    assert out['early'] == [[5, 1, 100, 1, 2, 0]] and out['one'] == [0, 0]
    json.dumps(out, allow_nan=False)


def test_payload_counts_per_coach_with_the_league_share_of_each_season():
    # 2013: 3 of 4 rested; 2014: 1 of 4
    a = totals(2013, [(1, 1, 100, 1, 2, 0)] * 3 + [(2, 1, 100, 0, 5, 0)], one=(10, 2))
    b = totals(2014, [(1, 1, 100, 1, 2, 0)] + [(2, 1, 100, 0, 5, 0)] * 3, one=(10, 4))
    out = cd.payload({2013: a, 2014: b}, coach_of, NO_EDGE)
    assert out['season'] == 2014 and out['from'] == cd.FIRST and out['min'] == 25
    early = out['early']
    assert (early['n'], early['share'], early['one'], early['games']) == (8, 0.5, 0.3, 2)
    assert early['rested'] == {'n': 4, 'out': 0.0} and early['stayed'] == {'n': 4, 'out': 1.0}
    assert out['coaches']['AAA'] == {'n': 4, 'k': 4, 'lg': 0.625}
    assert out['coaches']['BBB'] == {'n': 4, 'k': 0, 'lg': 0.375}


def test_unknown_coach_only_in_the_league():
    out = cd.payload({2013: totals(2013, [(3, 1, 100, 1, 2, 0)])}, coach_of, NO_EDGE)
    assert out['early']['n'] == 1 and out['coaches'] == {}


def diff_of(cases, edges):
    """payload's diff and pm for cases (rested, net) at t = 100, one game per edge."""
    rows = [(gc, 1, 100, r, 2, net) for gc, (r, net) in enumerate(cases, 1)]
    early = cd.payload({2013: totals(2013, rows)}, coach_of, lambda s, g: edges[g - 1])['early']
    return early['diff'], early['pm']


SHARE = (1200 - 160) / 2400          # of the game, from 60 s after a foul at 100 s to half-time


def test_diff_lets_the_cases_set_the_size_of_the_edge():
    # net = 2 + 3 * rested + 0.5 * (edge x share of the game), exactly
    rested, x = [1, 1, 1, 0, 0, 0], [4, -2, 6, 0, 2, -4]
    cases = [(r, 2 + 3 * r + 0.5 * v) for r, v in zip(rested, x)]
    assert diff_of(cases, [v / SHARE for v in x]) == (3.0, 0.0)


def test_diff_and_its_error_are_those_of_least_squares():
    rng = np.random.default_rng(2)
    rested = rng.integers(0, 2, 80)
    edges = rng.normal(0, 8, 80)
    net = rng.integers(-9, 10, 80)
    cases = [(1, 1, 100, int(r), 2, int(n)) for r, n in zip(rested, net)]
    cases = [(gc, *c[1:]) for gc, c in enumerate(cases, 1)]
    early = cd.payload({2013: totals(2013, cases)}, coach_of, lambda s, g: float(edges[g - 1]))['early']
    X = np.column_stack([np.ones(80), rested, edges * SHARE])
    beta = np.linalg.lstsq(X, net, rcond=None)[0]
    rss = ((net - X @ beta) ** 2).sum()
    se = np.sqrt(rss / 77 * np.linalg.inv(X.T @ X)[1, 1])
    assert early['diff'] == pytest.approx(beta[1], abs=5e-3)
    assert early['pm'] == pytest.approx(1.96 * se, abs=5e-3)


def test_diff_without_any_edge_is_the_plain_difference():
    cases = [(1, 5), (1, 7), (0, 1), (0, 3)]
    assert diff_of(cases, [0.0] * 4) == (4.0, round(1.96 * np.sqrt(2 * (1 / 2 + 1 / 2)), 2))


@pytest.mark.parametrize('cases, edges', [
    ([(1, 5), (1, 7), (1, 1)], [1.0, 2.0, 3.0]),            # everybody rested
    ([(0, 5), (0, 7), (0, 1)], [1.0, 2.0, 3.0]),            # nobody
    ([(1, 5), (1, 7), (0, 1), (0, 3)], [9.0, 9.0, 2.0, 2.0]),   # the edge says the same as who rested
])
def test_no_diff_when_it_cannot_be_worked_out(cases, edges):
    assert diff_of(cases, edges) == (None, None)


def test_too_few_cases_for_an_error():
    assert diff_of([(1, 5), (0, 1)], [0.0, 0.0])[1] is None


@pytest.mark.parametrize('n', [24, 25])
def test_listed_from_25_cases(n):
    a = totals(2013, [(1, 1, 100, 1, 2, 0)] * n + [(2, 1, 100, 0, 2, 0)] * 100)
    out = cd.payload({2013: a}, coach_of, NO_EDGE)
    assert out['check']['listed'] == (1 if n == 24 else 2)
    assert ('beyond' in out['coaches']['AAA']) is (n == 25)


def test_marks_come_from_mark_beyond_over_the_listed():
    games = [(1, 1, 100, i < 29, 2, 0) for i in range(30)] + [(2, 1, 100, i < 120, 2, 0) for i in range(200)]
    out = cd.payload({2013: totals(2013, [(g, h, t, int(r), f, x) for g, h, t, r, f, x in games])}, coach_of, NO_EDGE)
    p = 149 / 230
    rows = [{'code': 'AAA', 'pts': 29, 'xpts': 30 * p, 'var': 30 * p * (1 - p)},
            {'code': 'BBB', 'pts': 120, 'xpts': 200 * p, 'var': 200 * p * (1 - p)}]
    shot_quality.mark_beyond(rows)
    want = {r['code']: (1 if r['pts'] > r['xpts'] else -1) for r in rows if r.get('beyond')}
    assert {c: v['beyond'] for c, v in out['coaches'].items() if 'beyond' in v} == want
    assert out['check']['marked'] == len(want) == out['check']['more'] + out['check']['fewer']


def test_years_are_the_first_four_and_the_last_four_seasons_with_cases():
    seasons = {s: totals(s, [], three_=[(1, int(s < 2015), 1)]) for s in range(2011, 2021)}
    seasons[2021] = totals(2021, [])
    out = cd.payload(seasons, coach_of, NO_EDGE)
    assert out['three']['years'] == [[2011, 2014, 4, 1.0], [2017, 2020, 4, 0.0]]
    assert out['three']['foul'] == [4, 4] and out['three']['none'] == [6, 6]


def test_check_leaves_out_the_open_season_and_repeat_needs_15_in_both_halves():
    def half(s, k):
        return totals(s, [(1, 1, 100, int(i < k), 2, 0) for i in range(15)]
                      + [(2, 1, 100, int(i < 15 - k), 2, 0) for i in range(15)])
    seasons = {2012: half(2012, 14), 2013: half(2013, 13), 2014: half(2014, 1)}
    out = cd.payload(seasons, coach_of, NO_EDGE, open_season=2014)
    assert out['check']['from'] == 2012 and out['check']['to'] == 2013 and out['check']['early']['n'] == 60
    assert out['early']['n'] == 90
    assert out['check']['repeat'] == [None, 2]                      # two coaches: too few for r
    assert set(out['check']) >= {'from', 'to', 'early', 'two', 'three', 'listed', 'marked', 'more', 'fewer', 'repeat'}


def test_no_cases_gives_no_nan():
    out = cd.payload({2013: totals(2013, [])}, coach_of, NO_EDGE, open_season=2013)
    text = json.dumps(out, allow_nan=False)
    assert out['early']['n'] == 0 and out['early']['share'] is None and out['early']['diff'] is None
    assert out['check']['from'] is None and 'NaN' not in text


def test_no_seasons_at_all():
    out = cd.payload({}, coach_of, NO_EDGE)
    assert out['season'] is None and out['coaches'] == {}
    json.dumps(out, allow_nan=False)


def test_the_foul_happens_at_its_own_clock_even_after_a_later_stamp():
    # a row written after a later one: the foul counts at 360 s, so leaving at 424 is 64 s later
    rows = OPENING + [(1, 186, 'CM', 'AWY', 'v1', 'Foul (1)')] + fouls('h1', 'HOM', 360)
    assert [c[1:3] for c in early(rows, rotation(h1=('a', 1, [[0, 424]])))] == [[360, 0]]


def test_free_throws_of_a_second_foul_are_not_added_to_the_first():
    after = [(4, 9, 'CMU', 'HOM', 'h1'), (4, 9, 'FTM', 'AWY', 'v9'), (4, 9, 'FTM', 'AWY', 'v9'),
             (4, 7, 'CM', 'HOM', 'h1'), (4, 7, 'FTM', 'AWY', 'v9'), (4, 7, 'FTA', 'AWY', 'v9')]
    assert up_three(10, after)[0][0] == 1


def test_a_foul_written_before_the_row_that_gave_the_ball():
    # a foul in the leader's own free-throw sequence: it is written before the last of them
    rows = [(1, 590, '2FGM', 'AWY', 'v9'), (1, 577, '2FGM', 'HOM', 'h9'), (1, 550, 'FTM', 'HOM', 'h9'),
            (4, 24, 'CMU_FL', 'HOM', 'h1'), (4, 24, 'FTM', 'HOM', 'h9'), (4, 24, 'FTM', 'HOM', 'h9'),
            (4, 24, 'FTM', 'AWY', 'v9'), (4, 24, 'FTA', 'AWY', 'v9')]
    assert cd.game_totals(game(rows), None)['up3'] == [[1, 1]]


def test_a_foul_without_free_throws_before_a_foul_on_a_three_counts():
    # the leader did foul first
    after = [(4, 9, 'CM', 'HOM', 'h1'), (4, 5, 'CM', 'HOM', 'h1')] + [(4, 5, 'FTM', 'AWY', 'v9')] * 3
    assert up_three(10, after)[0][0] == 1


def test_a_foul_on_a_three_stamped_a_second_before_its_free_throws_is_still_one():
    after = [(4, 8, 'CM', 'HOM', 'h1')] + [(4, 7, 'FTM', 'AWY', 'v9')] * 3
    assert up_three(10, after)[0][0] == 0
