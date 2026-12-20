import pandas as pd

import possessions as P
import timeouts as T

A, B = 'AAA', 'BBB'


def game(rows):
    """rows: (playtype, team) or (playtype, team, player); period 1 unless a row is ('PERIOD', n)."""
    out, period = [], 1
    for r in rows:
        if r[0] == 'PERIOD':
            period = r[1]
            continue
        out.append({'PERIOD': period, 'MARKERTIME': '05:00', 'PLAYTYPE': r[0], 'CODETEAM': r[1],
                    'PLAYER_ID': r[2] if len(r) > 2 else None})
    df = pd.DataFrame(out)
    df['NUMBEROFPLAY'] = range(len(df))
    df['POINTS_A'] = None
    df['POINTS_B'] = None
    return T.prepare_game(df)


def poss(rows):
    return P.game_possessions(game(rows))


def test_made_two_then_opponent_possession():
    ps = poss([('BP', None), ('2FGM', A), ('3FGM', B)])
    assert [(p['team'], p['pts'], p['kind']) for p in ps] == [(A, 2, 'start'), (B, 3, 'dead')]
    assert [p['row'] for p in ps] == [1, 2]


def test_and_one_is_one_possession():
    ps = poss([('BP', None), ('2FGM', A), ('CM', B), ('FTM', A), ('2FGA', B)])
    assert [(p['team'], p['pts']) for p in ps] == [(A, 3), (B, 0)]
    assert ps[1]['kind'] == 'dead'


def test_missed_ft_offensive_rebound_continues():
    ps = poss([('BP', None), ('FTM', A), ('FTA', A), ('O', A), ('2FGM', A), ('2FGA', B)])
    assert [(p['team'], p['pts']) for p in ps] == [(A, 3), (B, 0)]


def test_missed_last_ft_then_offensive_rebound_one_possession():
    ps = poss([('BP', None), ('2FGA', A), ('O', A), ('2FGM', A), ('2FGA', B)])
    assert [(p['team'], p['pts']) for p in ps] == [(A, 2), (B, 0)]


def test_defensive_rebound_ends_it_and_next_is_live():
    ps = poss([('BP', None), ('3FGA', A), ('D', B), ('2FGM', B), ('2FGA', A)])
    assert [(p['team'], p['pts'], p['kind']) for p in ps] == [(A, 0, 'start'), (B, 2, 'live'), (A, 0, 'dead')]


def test_turnover_with_steal_is_live_without_is_dead():
    live = poss([('BP', None), ('TO', A), ('ST', B), ('2FGM', B)])
    assert live[1]['kind'] == 'live'
    dead = poss([('BP', None), ('TO', A), ('2FGM', B)])
    assert dead[1]['kind'] == 'dead'
    before = poss([('BP', None), ('ST', B), ('TO', A), ('2FGM', B)])
    assert before[1]['kind'] == 'live'


def test_ato_after_made_basket():
    ps = poss([('BP', None), ('2FGM', B), ('TOUT', A), ('2FGM', A)])
    assert ps[1]['team'] == A and ps[1]['ato'] is True and ps[1]['pts'] == 2 and ps[1]['kind'] == 'dead'
    assert ps[0]['ato'] is False


def test_timeout_after_own_turnover_is_not_ato_for_opponent():
    ps = poss([('BP', None), ('TO', A), ('TOUT', A), ('2FGM', B)])
    assert ps[1]['team'] == B and ps[1]['ato'] is False


def test_ato_flag_does_not_carry_to_later_possessions():
    ps = poss([('BP', None), ('2FGM', B), ('TOUT', A), ('2FGM', A), ('2FGM', B), ('2FGM', A)])
    assert [p['ato'] for p in ps] == [False, True, False, False]


def test_end_of_period_ends_possession_and_next_is_start():
    ps = poss([('BP', None), ('3FGA', A), ('EP', None), ('PERIOD', 2), ('BP', None), ('2FGM', B)])
    assert [(p['team'], p['kind']) for p in ps] == [(A, 'start'), (B, 'start')]


def test_period_change_without_ep_closes_possession():
    ps = poss([('2FGA', A), ('PERIOD', 2), ('2FGM', B)])
    assert [(p['team'], p['kind']) for p in ps] == [(A, 'start'), (B, 'start')]


def test_ft_trip_iced_by_opponent_timeout():
    t = P.ft_trips(game([('BP', None), ('2FGM', B), ('2FGA', A), ('D', B), ('CM', A), ('TOUT', A),
                         ('FTM', B, 'p1'), ('FTM', B, 'p1')]))
    assert len(t) == 1 and t[0]['iced'] is True and t[0]['player'] == 'p1' and t[0]['team'] == B
    assert t[0]['first_made'] is True and t[0]['row'] == 6


def test_ft_trip_own_timeout_not_iced():
    t = P.ft_trips(game([('BP', None), ('2FGA', A), ('D', B), ('CM', A), ('TOUT', B), ('FTM', B, 'p1'),
                         ('FTM', B, 'p1')]))
    assert len(t) == 1 and t[0]['iced'] is False


def test_ft_trip_timeout_before_previous_event_not_iced():
    t = P.ft_trips(game([('BP', None), ('TOUT', A), ('2FGA', B), ('O', B), ('CM', A), ('FTM', B, 'p1')]))
    assert t[0]['iced'] is False


def test_ft_trip_first_missed():
    t = P.ft_trips(game([('BP', None), ('CM', A), ('FTA', B, 'p1'), ('FTM', B, 'p1')]))
    assert len(t) == 1 and t[0]['first_made'] is False and t[0]['row'] == 2


def test_two_trips_are_separate():
    t = P.ft_trips(game([('BP', None), ('FTM', B, 'p1'), ('FTM', B, 'p1'), ('2FGM', A), ('FTM', B, 'p2')]))
    assert [(x['player'], x['row']) for x in t] == [('p1', 1), ('p2', 4)]


def test_and_one_trip_shooter_and_not_iced():
    t = P.ft_trips(game([('BP', None), ('TOUT', A), ('3FGM', B, 'p9'), ('CM', A), ('FTM', B, 'p9')]))
    assert len(t) == 1 and t[0]['player'] == 'p9' and t[0]['iced'] is False and t[0]['first_made'] is True


def test_missing_player_id_column():
    df = game([('BP', None), ('FTM', B)]).drop(columns='PLAYER_ID')
    assert P.ft_trips(df)[0]['player'] == ''


def test_counted_possessions_minute_only_drops_last_minute():
    rows = [{'PERIOD': 1, 'MARKERTIME': m, 'PLAYTYPE': t, 'CODETEAM': c, 'PLAYER_ID': None}
            for m, t, c in [('10:00', 'BP', None), ('09:00', '2FGM', A), ('08:00', '2FGM', B),
                            ('02:00', '2FGM', A), ('01:00', '2FGM', B), ('00:00', '2FGM', A)]]
    df = pd.DataFrame(rows)
    df['NUMBEROFPLAY'] = range(len(df))
    df['POINTS_A'] = None
    df['POINTS_B'] = None
    g = T.prepare_game(df)
    marks = [g['MARKERTIME'].iloc[q['row']] for q in P.counted_possessions(g)]
    assert '01:00' not in marks and '00:00' not in marks and '02:00' in marks
