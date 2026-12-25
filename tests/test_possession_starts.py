import pandas as pd
import pytest

import possession_starts as ps
import timeouts

A, B, C = 'AAA', 'BBB', 'CCC'


def frame(rows):
    """rows: (playtype, team, clock) or (playtype, team, clock, player); period 1 unless a row is ('PERIOD', n)."""
    out, period = [], 1
    for r in rows:
        if r[0] == 'PERIOD':
            period = r[1]
            continue
        out.append({'PERIOD': period, 'PLAYTYPE': r[0], 'CODETEAM': r[1], 'MARKERTIME': r[2],
                    'PLAYER_ID': r[3] if len(r) > 3 else None})
    df = pd.DataFrame(out)
    df['NUMBEROFPLAY'] = range(len(df))
    df['POINTS_A'] = None
    df['POINTS_B'] = None
    return timeouts.prepare_game(df)


def game(rows, score, gc=1, shots=None, gt=None, formula=None):
    return ps.game(frame(rows), gc, score, gt, shots, formula)


# A scores, B misses a three, A rebounds and scores after 5 s, B turns it over with a steal, A misses at the rim.
ROWS = [('2FGM', A, '09:30'), ('3FGA', B, '09:10', 'P1'), ('D', A, '09:08'), ('2FGM', A, '09:03', 'P2'),
        ('2FGA', B, '08:45'), ('O', B, '08:44'), ('TO', B, '08:30'), ('ST', A, '08:30'), ('2FGA', A, '08:20', 'P3'),
        ('D', B, '08:18'), ('TOUT', B, '08:18'), ('3FGM', B, '08:00')]
SCORE = {A: 4, B: 3}
SHOTS = {(1, '3FGA', '1'): (0.9, 'three'), (3, '2FGM', '2'): (1.3, 'rim'), (8, '2FGA', '3'): (1.1, 'mid')}


def test_a_timeout_overrides_how_the_possession_started():
    assert ps.start_of({'ato': True, 'start': 'steal'}) == 'timeout'
    assert ps.start_of({'ato': False, 'start': 'steal'}) == 'steal'
    assert ps.STARTS.index('timeout') == ps.STARTS.index('other') - 1
    rows = game(ROWS, SCORE, shots=SHOTS)['rows']
    assert [r['start'] for r in rows] == ['other', 'score', 'rebound', 'score', 'steal', 'timeout']


def test_game_rows_have_seconds_shot_value_and_missed_zone():
    rows = game(ROWS, SCORE, shots=SHOTS)['rows']
    assert [r['sec'] for r in rows] == [None, 20, 5, 18, 10, 18]
    assert [r['x'] for r in rows] == [None, 0.9, 1.3, None, 1.1, None]
    assert [r['miss'] for r in rows] == [None, None, 'three', None, None, None]
    assert [r['second'] for r in rows] == [None, None, None, 0, None, None]


def test_a_missed_free_throw_is_zone_ft_and_a_negative_time_is_left_out():
    rows = game([('FTA', A, '09:00'), ('D', B, '08:58'), ('2FGM', B, '08:59')], {A: 0, B: 2})['rows']
    assert rows[1]['miss'] == 'ft' and rows[1]['sec'] is None and rows[1]['start'] == 'rebound'


def test_minute_only_games_are_not_timed():
    g = game([('2FGM', A, '09:00'), ('2FGM', B, '08:00'), ('2FGM', A, '07:00')], {A: 4, B: 2})
    assert not g['timed'] and all(r['sec'] is None for r in g['rows'])
    s = ps.season_file(2008, [g], True)
    assert s['timed'] is False and s['league']['score']['sec'] is None
    assert all(z['quick'] is None and z['timed'] == 0 for z in s['misses'].values())
    row = ps.index_file([s], False, ps.fixed_numbers([]))['seasons'][0]
    assert all(v[2] is None for v in row['misses'].values())     # no clocks: the page leaves the season out


def test_league_worth_leaves_out_period_ends_margin_does_not():
    rows = ROWS + [('2FGM', A, '00:10')]
    s = ps.season_file(2013, [game(rows, {A: 6, B: 3}, shots=SHOTS)], True)
    assert s['games'] == 1 and s['timed'] is True
    assert s['league']['score'] == {'n': 2, 'pts': 0, 'sec': 19, 'x': 0.9}     # the 00:10 basket is not counted
    assert s['league']['rebound'] == {'n': 1, 'pts': 2, 'sec': 5, 'x': 1.3}
    assert s['league']['timeout'] == {'n': 1, 'pts': 3, 'sec': 18, 'x': None}
    assert list(s['league']) == ps.STARTS
    a, b = s['teams'][A], s['teams'][B]
    assert a['off']['score'] == [0, 0] and a['margin']['score'] == [2, 0]
    assert sum(v[0] - v[1] for v in a['margin'].values()) == 3
    assert a['def'] == b['off'] and b['def'] == a['off']
    assert a['margin'] == {k: v[::-1] for k, v in b['margin'].items()}
    assert a['g'] == 1
    assert s['second'] == {'n': 1, 'pts': 0}


def test_garbage_time_is_in_the_margin_only():
    gt = [False] * 4 + [True] * (len(ROWS) - 4)     # after three possessions began
    s = ps.season_file(2013, [game(ROWS, SCORE, gt=gt)], False)
    assert sum(v['n'] for v in s['league'].values()) == 3
    assert sum(v[0] for v in s['teams'][A]['margin'].values()) == 4


def test_a_game_that_does_not_add_up_is_left_out_of_the_margin_only():
    g = game(ROWS, {A: 5, B: 3})
    assert not ps.adds_up(g) and ps.adds_up(game(ROWS, SCORE))
    s = ps.season_file(2013, [g], False)
    assert s['teams'][A]['off']['rebound'] == [1, 2]
    assert all(v == [0, 0] for v in s['teams'][A]['margin'].values())
    assert s['teams'][A]['g'] == 0 and s['games'] == 1    # g = the games in the margin


def test_without_shots_there_is_no_value_and_no_shot_zone():
    s = ps.season_file(2013, [game(ROWS, SCORE)], False)
    assert all(v['x'] is None for v in s['league'].values())
    assert list(s['misses']) == ['ft']


def test_misses_by_zone_with_the_share_of_quick_shots():
    s = ps.season_file(2013, [game(ROWS, SCORE, shots=SHOTS)], True)
    none = {'n': 0, 'pts': 0, 'quick': None, 'timed': 0}
    assert s['misses'] == {'rim': none, 'mid': none, 'three': {'n': 1, 'pts': 2, 'quick': 1.0, 'timed': 1}, 'ft': none}


def test_annulled_games_are_left_out():
    void = game([('2FGM', 'CSK', '09:00'), ('2FGA', A, '08:50')], {'CSK': 2, A: 0}, gc=2)
    s = ps.season_file(2021, [game(ROWS, SCORE), void], False)
    assert s['games'] == 1 and sorted(s['teams']) == [A, B]
    assert ps.season_file(2020, [void], False)['games'] == 1


def test_medians_only_from_timed_possessions():
    minute_only = game([('2FGM', A, '09:00'), ('2FGM', B, '08:00')], {A: 2, B: 2}, gc=2)
    part = ps.season_numbers(2013, [game(ROWS, SCORE, shots=SHOTS), minute_only], True)
    assert dict(part['sec']['score']) == {20: 1, 18: 1}
    assert ps.season_numbers(2013, [game(ROWS, SCORE)], False)['sec'] == {}    # an open season gives none


def test_index_sums_the_season_files_and_keeps_the_fixed_numbers():
    one = ps.season_file(2013, [game(ROWS, SCORE, shots=SHOTS)], True)
    two = ps.season_file(2014, [game(ROWS, SCORE)], False)
    fixed = {'through': 2014, 'sec': {'score': 19},
             'stability': {'often': {}, 'worth': {}}, 'gap': 1.01}
    index = ps.index_file([two, one], True, fixed)
    assert index['starts'] == ps.STARTS and index['season'] == 2014 and index['open'] is True
    assert [r['s'] for r in index['seasons']] == [2013, 2014]
    assert index['seasons'][0]['league']['rebound'] == [1, 2]
    assert index['seasons'][0]['misses']['three'] == [1, 2, 1, 1]        # quick and timed are counts
    assert index['seasons'][1]['misses']['ft'] == [0, 0, 0, 0]           # clocks, but no free throw was missed
    a = index['all']
    assert a['league']['score'] == {'n': 4, 'pts': 0, 'sec': 19, 'x': 0.9}      # x only from the season with shots
    assert a['league']['rebound'] == {'n': 2, 'pts': 4, 'sec': None, 'x': 1.3}
    assert a['second'] == {'n': 2, 'pts': 0} and a['games'] == 2 and a['through'] == 2014
    assert a['misses']['three'] == {'n': 1, 'pts': 2, 'quick': 1.0}      # summed from the seasons
    assert index['gap'] == 1.01 and index['stability'] == fixed['stability']
    assert ps.fixed_from(index) == dict(fixed, sec={s: fixed['sec'].get(s) for s in ps.STARTS})


def test_the_medians_pool_the_seasons():
    parts = [{'season': 2013, 'finished': True, 'sec': {'steal': {4: 2}}, 'halves': [], 'gap': [2.02, 2]},
             {'season': 2014, 'finished': True, 'sec': {'steal': {10: 3}}, 'halves': [], 'gap': [1.04, 1]},
             {'season': 2015, 'finished': False, 'sec': {}, 'halves': [], 'gap': [0, 0]}]
    fixed = ps.fixed_numbers(parts)
    assert fixed['sec']['steal'] == 10 and fixed['gap'] == 1.02
    assert fixed['through'] == 2014      # the last finished season


def test_stability_on_a_known_case():
    # how often repeats exactly (r = 1), what comes of it is reversed between the halves (r = -1)
    def half(n, pts):
        return {'all': [100, 100], 'steal': [n, pts], 'score': [19, 19]}
    team_seasons = [(half(20, 20), half(20, 40)), (half(30, 45), half(30, 45)), (half(40, 80), half(40, 40))]
    st = ps.stability(team_seasons)
    assert st['often']['steal'] == 1.0 and st['worth']['steal'] == -1.0
    assert st['often']['score'] is None and st['worth']['score'] is None     # under 20 in a half


def test_halves_split_a_teams_games_in_order():
    games = [game(ROWS, SCORE, gc=i) for i in (1, 2, 3)]
    first, second = dict(zip(sorted([A, B]), ps.halves(2013, games)))[A]
    assert first['all'] == [3, 4] and second['all'] == [6, 8]
    assert first['rebound'] == [1, 2] and second['steal'] == [2, 0]


def test_gap_is_the_counted_over_the_estimated_possessions():
    part = ps.season_numbers(2013, [game(ROWS, SCORE, formula=2.5), game(ROWS, SCORE, gc=2)], True)
    assert part['gap'] == [pytest.approx(6 / 5), 1]


def test_an_open_season_gives_no_halves_and_no_gap():
    part = ps.season_numbers(2013, [game(ROWS, SCORE, formula=2.5)], False)
    assert part['halves'] == [] and part['gap'] == [0, 0]
