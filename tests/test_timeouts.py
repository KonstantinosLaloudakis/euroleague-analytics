import pandas as pd

import timeouts as T

A, B = 'AAA', 'BBB'


def game(rows):
    """rows: (period, marker, playtype, team, points_a, points_b); None = blank."""
    df = pd.DataFrame(rows, columns=['PERIOD', 'MARKERTIME', 'PLAYTYPE', 'CODETEAM', 'POINTS_A', 'POINTS_B'])
    df['NUMBEROFPLAY'] = range(len(df))
    return df


def a_scores_first():
    return [(1, '09:59', '2FGM', A, 2, None)]


def base8(tail):
    return game([(1, '09:59', '2FGM', A, 2, None), (1, '09:00', '3FGM', B, 2, 3), (1, '08:30', '3FGM', B, 2, 6),
                 (1, '07:00', '2FGM', B, 2, 8)] + tail)


def test_single_decision_point_values():
    pts = T.decision_points(base8([(1, '06:55', 'TOUT', A, None, None), (1, '06:40', '2FGM', A, 4, 8)]))
    assert len(pts) == 1
    p = pts[0]
    assert p['run'] == 8 and p['bucket'] == '8-9'
    assert p['to'] is True and p['stop'] is True and p['net'] == 2


def test_timeout_by_runner_does_not_count():
    pts = T.decision_points(base8([(1, '06:55', 'TOUT', B, None, None), (1, '06:40', '2FGM', A, 4, 8)]))
    assert len(pts) == 1 and pts[0]['to'] is False and pts[0]['stop'] is True


def test_timeout_after_victim_scores_does_not_count():
    pts = T.decision_points(base8([(1, '06:40', '2FGM', A, 4, 8), (1, '06:30', 'TOUT', A, None, None)]))
    assert pts[0]['to'] is False


def test_tv_timeout_does_not_count():
    pts = T.decision_points(base8([(1, '06:55', 'TOUT_TV', A, None, None), (1, '06:40', '2FGM', A, 4, 8)]))
    assert pts[0]['to'] is False


def test_playtype_with_spaces_counts():
    pts = T.decision_points(base8([(1, '06:55', ' TOUT ', A, None, None), (1, '06:40', '2FGM', A, 4, 8)]))
    assert pts[0]['to'] is True


def test_same_run_two_decision_points():
    g = game([(1, '09:59', '2FGM', A, 2, None), (1, '09:00', '3FGM', B, 2, 3), (1, '08:30', '3FGM', B, 2, 6),
              (1, '07:30', '2FGM', B, 2, 8), (1, '07:00', '2FGM', B, 2, 10), (1, '06:00', '2FGM', A, 4, 10)])
    pts = T.decision_points(g)
    assert [p['bucket'] for p in pts] == ['8-9', '10-11']
    assert pts[0]['run_id'] == pts[1]['run_id']
    assert pts[0]['stop'] is False and pts[1]['stop'] is True


def test_exclusions():
    def late(period, last):
        return game([(period, '09:59', '2FGM', A, 2, None), (period, '09:00', '3FGM', B, 2, 3),
                     (period, '08:30', '3FGM', B, 2, 6), (period, last, '2FGM', B, 2, 8)])
    assert T.decision_points(late(1, '01:30')) == []
    assert len(T.decision_points(late(1, '02:00'))) == 1
    assert T.decision_points(late(4, '02:30')) == []
    assert len(T.decision_points(late(4, '04:00'))) == 1
    ot = game([(5, '04:59', '2FGM', A, 2, None), (5, '04:30', '3FGM', B, 2, 3), (5, '04:00', '3FGM', B, 2, 6),
               (5, '03:30', '2FGM', B, 2, 8)])
    assert T.decision_points(ot) == []


def test_net_window_is_120_seconds_same_period():
    inside = T.decision_points(base8([(1, '05:05', '3FGM', A, 5, 8)]))   # 115 s later
    outside = T.decision_points(base8([(1, '04:55', '2FGM', A, 4, 8)]))  # 125 s later
    assert inside[0]['net'] == 3 and outside[0]['net'] == 0
    nextp = T.decision_points(game([(1, '09:59', '2FGM', A, 2, None), (1, '09:00', '3FGM', B, 2, 3),
                                    (1, '08:30', '3FGM', B, 2, 6), (1, '02:10', '2FGM', B, 2, 8),
                                    (2, '09:55', '2FGM', A, 4, 8)]))
    assert nextp[0]['net'] == 0 and nextp[0]['stop'] is True


def test_garbage_time_excluded():
    g = base8([(1, '06:40', '2FGM', A, 4, 8)])
    assert T.decision_points(g, gt=[True] * len(g)) == []
    assert len(T.decision_points(g, gt=[False] * len(g))) == 1


def test_one_team_never_scores():
    g = game([(1, '09:00', '2FGM', B, None, 2), (1, '08:00', '2FGM', B, None, 4)])
    assert T.decision_points(g) == []
    assert T.detect_teams(g) is None


def test_no_next_score_is_not_a_stop():
    pts = T.decision_points(base8([]))
    assert pts[0]['stop'] is False and pts[0]['net'] == 0


def run6(tail):
    """A leads 2-0, then B runs 6-0 by 07:30; `tail` continues the game."""
    return game([(1, '09:59', '2FGM', A, 2, None), (1, '09:00', '3FGM', B, 2, 3), (1, '08:30', '3FGM', B, 2, 6)]
                + tail)


def test_and_one_is_one_decision_point_after_the_free_throw():
    pts = T.decision_points(run6([(1, '07:30', '2FGM', B, 2, 8), (1, '07:30', 'AS', B, None, None),
                                  (1, '07:30', 'CM', A, None, None), (1, '07:30', 'RV', B, None, None),
                                  (1, '07:30', 'FTM', B, 2, 9), (1, '07:10', '2FGM', A, 4, 9)]))
    assert len(pts) == 1
    p = pts[0]
    assert p['run'] == 9 and p['bucket'] == '8-9' and p['stop'] is True and p['net'] == 2 and p['to'] is False


def test_two_free_throws_first_reaches_8():
    pts = T.decision_points(run6([(1, '07:30', 'CM', A, None, None), (1, '07:30', 'RV', B, None, None),
                                  (1, '07:30', 'FTM', B, 2, 7), (1, '07:30', 'FTM', B, 2, 8),
                                  (1, '07:30', 'FTM', B, 2, 9), (1, '07:00', '2FGM', A, 4, 9)]))
    assert [(p['run'], p['stop']) for p in pts] == [(9, True)]


def test_missed_last_free_throw_still_one_point():
    pts = T.decision_points(run6([(1, '07:30', 'FTM', B, 2, 7), (1, '07:30', 'FTM', B, 2, 8),
                                  (1, '07:30', 'FTA', B, None, None), (1, '07:28', 'D', A, None, None),
                                  (1, '07:10', '2FGM', A, 4, 8)]))
    assert [(p['run'], p['stop']) for p in pts] == [(8, True)]


def test_team_rebound_between_free_throws_keeps_the_trip():
    pts = T.decision_points(run6([(1, '07:30', 'FTM', B, 2, 7), (1, '07:30', 'FTM', B, 2, 8),
                                  (1, '07:30', 'FTA', B, None, None), (1, '07:30', 'O', B, None, None),
                                  (1, '07:30', 'FTM', B, 2, 9), (1, '07:00', '2FGM', A, 4, 9)]))
    assert [(p['run'], p['stop']) for p in pts] == [(9, True)]


def test_victim_timeout_between_free_throws_counts():
    pts = T.decision_points(run6([(1, '07:30', 'FTM', B, 2, 7), (1, '07:30', 'FTM', B, 2, 8),
                                  (1, '07:30', 'TOUT', A, None, None), (1, '07:30', 'FTM', B, 2, 9),
                                  (1, '07:10', '2FGM', A, 4, 9)]))
    assert len(pts) == 1 and pts[0]['to'] is True and pts[0]['run'] == 9


def test_free_throw_after_live_play_is_a_new_trip():
    # basket to 8, then a victim miss and a foul on the rebound: the free throws are a second trip
    pts = T.decision_points(run6([(1, '07:30', '2FGM', B, 2, 8), (1, '07:10', '2FGA', A, None, None),
                                  (1, '07:08', 'D', B, None, None), (1, '07:05', 'CM', A, None, None),
                                  (1, '07:05', 'FTM', B, 2, 9), (1, '07:05', 'FTM', B, 2, 10)]))
    assert [p['run'] for p in pts] == [8, 10]
    assert pts[0]['stop'] is False


def test_free_throw_at_a_later_clock_is_a_new_trip():
    pts = T.decision_points(run6([(1, '07:30', '2FGM', B, 2, 8), (1, '07:20', 'CM', A, None, None),
                                  (1, '07:20', 'FTM', B, 2, 9)]))
    assert [p['run'] for p in pts] == [8, 9]


def test_minute_only_clock_uses_the_play_sequence():
    g = game([(1, '10:00', '2FGM', A, 2, None), (1, '09:00', '3FGM', B, 2, 3), (1, '09:00', '3FGM', B, 2, 6),
              (1, '08:00', '2FGM', B, 2, 8), (1, '08:00', 'CM', A, None, None), (1, '07:00', 'FTM', B, 2, 9),
              (1, '07:00', '2FGM', A, 4, 9), (1, '06:00', '2FGA', A, None, None)])
    pts = T.decision_points(g)
    assert [(p['run'], p['stop']) for p in pts] == [(9, True)]


def test_victim_timeout_right_after_the_trip_counts():
    pts = T.decision_points(run6([(1, '07:30', '2FGM', B, 2, 8), (1, '07:30', 'TOUT', A, None, None),
                                  (1, '07:10', '2FGM', A, 4, 8)]))
    assert pts[0]['to'] is True


def test_victim_timeout_after_a_used_possession_is_no_timeout():
    pts = T.decision_points(run6([(1, '07:30', '2FGM', B, 2, 8), (1, '07:15', '2FGA', A, None, None),
                                  (1, '07:13', 'D', B, None, None), (1, '07:10', 'TOUT', A, None, None),
                                  (1, '06:50', '2FGM', A, 4, 8)]))
    assert len(pts) == 1 and pts[0]['to'] is False and pts[0]['stop'] is True


def test_victim_timeout_after_a_turnover_or_its_free_throws_is_no_timeout():
    to = T.decision_points(run6([(1, '07:30', '2FGM', B, 2, 8), (1, '07:20', 'TO', A, None, None),
                                 (1, '07:20', 'TOUT', A, None, None), (1, '07:00', '2FGM', A, 4, 8)]))
    ft = T.decision_points(run6([(1, '07:30', '2FGM', B, 2, 8), (1, '07:20', 'CM', B, None, None),
                                 (1, '07:20', 'FTA', A, None, None), (1, '07:20', 'TOUT', A, None, None),
                                 (1, '07:20', 'FTM', A, 3, 8)]))
    assert to[0]['to'] is False and ft[0]['to'] is False


def test_substitution_and_foul_before_the_timeout_keep_it():
    pts = T.decision_points(run6([(1, '07:30', '2FGM', B, 2, 8), (1, '07:30', 'IN', A, None, None),
                                  (1, '07:30', 'OUT', A, None, None), (1, '07:25', 'CM', B, None, None),
                                  (1, '07:25', 'RV', A, None, None), (1, '07:25', 'TOUT_TV', None, None, None),
                                  (1, '07:25', 'TOUT', A, None, None), (1, '07:10', '2FGM', A, 4, 8)]))
    assert pts[0]['to'] is True


def pt(victim, runner, bucket='8-9', to=False, stop=True, net=2, run=8, run_id=1):
    return {'victim': victim, 'runner': runner, 'run': run, 'bucket': bucket, 'to': to, 'stop': stop,
            'net': net, 'run_id': run_id}


def test_season_summary_coach_split_and_league_sums():
    games = [(1, [pt(A, B, to=True, stop=True, net=2), pt(A, B, bucket='10-11', to=True, stop=True, net=1, run=10),
                  pt(B, A, run_id=2, to=False, stop=False, net=-3)]),
             (2, [pt(A, B, to=False, stop=False, net=-1)]),
             (3, [])]
    cg = {1: {'a': A, 'b': B, 'ca': 'OBRADOVIC, ZELJKO', 'cb': 'XXX, YYY'},
          2: {'a': A, 'b': B, 'ca': '', 'cb': 'XXX, YYY'},
          3: {'a': A, 'b': B, 'ca': 'OBRADOVIC, ZELJKO', 'cb': 'XXX, YYY'}}
    s = T.season_summary(2020, games, cg, False)
    rows = {(r['team'], r['coach']): r for r in s['rows']}
    assert set(rows) == {(A, 'OBRADOVIC|Z'), (A, None), (B, 'XXX|Y')}
    ob = rows[(A, 'OBRADOVIC|Z')]
    assert ob['name'] == 'Zeljko Obradovic' and ob['games'] == 2 and ob['runs'] == 1 and ob['runs_to'] == 1
    assert ob['trig_sum'] == 8 and ob['to_n'] == [1, 1, 0, 0] and ob['to_stop'] == 2 and ob['to_net'] == 3
    assert ob['no_n'] == 0
    blank = rows[(A, None)]
    assert blank['name'] is None and blank['games'] == 1 and blank['no_n'] == 1 and blank['no_stop'] == 0
    assert blank['no_b'] == [[1, 0, -1], [0, 0, 0], [0, 0, 0], [0, 0, 0]]
    assert ob['no_b'] == [[0, 0, 0]] * 4
    assert rows[(B, 'XXX|Y')]['no_b'] == [[1, 0, -3], [0, 0, 0], [0, 0, 0], [0, 0, 0]]
    assert rows[(B, 'XXX|Y')]['games'] == 3
    lg = s['league']
    assert lg['8-9']['to'] == [1, 1, 2] and lg['10-11']['to'] == [1, 1, 1]
    assert lg['8-9']['no'] == [2, 0, -4]
    total = sum(v[side][0] for v in lg.values() for side in ('to', 'no'))
    assert total == sum(len(p) for _, p in games)


def test_season_summary_no_coach_file():
    s = T.season_summary(2010, [(1, [pt(A, B)])], {}, True)
    assert s['approx'] is True
    assert {(r['team'], r['coach']) for r in s['rows']} == {(A, None), (B, None)}


def _file(season, rows, league=None):
    empty = {b: {'to': [0, 0, 0], 'no': [0, 0, 0]} for b in T.BUCKETS}
    return {'season': season, 'approx': False, 'league': league or empty, 'rows': rows}


def _row(team, coach, name, runs, to_n=(1, 0, 0, 0)):
    return {'team': team, 'coach': coach, 'name': name, 'games': 10, 'runs': runs, 'runs_to': 1, 'trig_sum': 8,
            'to_n': list(to_n), 'to_stop': 1, 'to_net': 2, 'no_n': 3, 'no_stop': 1, 'no_net': -1,
            'no_b': [[2, 1, -2], [1, 0, 1], [0, 0, 0], [0, 0, 0]]}


def test_index_payload():
    lg = {b: {'to': [0, 0, 0], 'no': [0, 0, 0]} for b in T.BUCKETS}
    lg['8-9'] = {'to': [2, 1, 3], 'no': [4, 3, 2]}
    old = _file(2010, [_row(A, None, None, 5)], lg)
    s1 = _file(2020, [_row(A, 'OB|Z', 'Zeljko Obradovic', 5), _row(A, None, None, 2)], lg)
    s2 = _file(2021, [_row(B, 'OB|Z', 'Zeljko Obradovic', 7)], lg)
    idx = T.index_payload([old, s1, s2])
    assert idx['seasons'] == [2021, 2020, 2010]
    assert idx['constants'] == {'run_min': 8, 'window': 120, 'buckets': T.BUCKETS, 'prior_k': 30,
                                'no_prior_k': 20, 'coach_first_season': 2015, 'ft_prior': 20,
                                'ato_prior_k': 100, 'dead_prior': 50}
    assert idx['league_all']['8-9'] == {'to': [6, 3, 9], 'no': [12, 9, 6]}
    assert [t['season'] for t in idx['trend']] == [2021, 2020, 2010]
    t = idx['trend'][0]
    assert t['n'] == 6 and t['to_share'] == round(2 / 6, 4) and t['to_stop'] == 0.5 and t['no_stop'] == 0.75
    assert len(idx['coaches']) == 1
    c = idx['coaches'][0]
    assert c['coach'] == 'OB|Z' and c['teams'] == [A, B] and c['seasons'] == [2020, 2021]
    assert c['runs'] == 12 and c['games'] == 20 and c['to_n'] == [2, 0, 0, 0] and c['no_n'] == 6
    assert c['no_b'] == [[4, 2, -4], [2, 0, 2], [0, 0, 0], [0, 0, 0]]
    assert not any(k.startswith('exp') for k in c)


def test_season_summary_uses_shared_key_map():
    import coaches
    cg = {1: {'a': A, 'b': B, 'ca': 'VELJKO MRSIC', 'cb': ''}}
    keys = coaches.key_map(['MRSIC, VELJKO', 'VELJKO MRSIC'])
    s = T.season_summary(2016, [(1, [pt(A, B)])], cg, False, keys, {'MRSIC|V': 'Veljko Mrsic'})
    assert {(r['team'], r['coach'], r['name']) for r in s['rows']} == {(A, 'MRSIC|V', 'Veljko Mrsic'), (B, None, None)}
