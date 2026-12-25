import pandas as pd

import possessions as P
import team_totals
import timeouts as T
from season_config import COMPLETED_SEASONS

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


# ---- how a possession starts -----------------------------------------------------------------

def starts(rows):
    return [(p['team'], p['start'], p['began']) for p in poss(rows)]


def test_start_after_the_other_teams_basket_or_last_free_throw():
    assert starts([('BP', None), ('2FGM', A), ('FTA', B), ('FTM', B), ('2FGA', A)]) == [
        (A, 'other', None), (B, 'score', 1), (A, 'score', 3)]


def test_start_after_a_turnover_without_and_with_a_steal():
    assert starts([('BP', None), ('TO', A), ('2FGA', B)])[1] == (B, 'turnover', 1)
    assert starts([('BP', None), ('TO', A), ('ST', B), ('2FGA', B)])[1] == (B, 'steal', 2)


def test_steal_written_before_its_turnover_or_two_rows_away():
    assert starts([('BP', None), ('ST', B), ('TO', A), ('2FGA', B)])[1] == (B, 'steal', 1)
    assert starts([('BP', None), ('TO', A), ('IN', B), ('ST', B), ('2FGA', B)])[1] == (B, 'steal', 3)


def test_a_steal_by_the_turnover_team_belongs_to_another_turnover():
    ps = poss([('BP', None), ('TO', A), ('ST', B), ('TO', B), ('2FGA', A)])
    assert [(p['team'], p['start'], p['began']) for p in ps][2] == (A, 'turnover', 3)


def test_start_after_a_defensive_rebound_gives_the_missed_shot():
    ps = poss([('BP', None), ('3FGA', A), ('D', B), ('2FGA', B)])
    assert (ps[1]['start'], ps[1]['began'], ps[1]['missed']) == ('rebound', 2, 1)
    assert ps[0]['missed'] is None


def test_rebound_of_a_missed_free_throw():
    ps = poss([('BP', None), ('FTM', A), ('FTA', A), ('D', B), ('2FGA', B)])
    assert (ps[1]['start'], ps[1]['began'], ps[1]['missed']) == ('rebound', 3, 2)


def test_rebound_without_a_missed_shot_in_the_play_by_play():
    ps = poss([('BP', None), ('2FGA', A), ('O', A), ('D', B), ('2FGA', B)])
    assert (ps[1]['start'], ps[1]['missed']) == ('rebound', None)


def test_and_one_then_the_other_team_starts_from_the_free_throw():
    assert starts([('BP', None), ('2FGM', A), ('CM', B), ('FTM', A), ('2FGA', B)])[1] == (B, 'score', 3)


def test_first_of_a_period_and_an_unrecorded_change_of_team_are_other():
    assert starts([('BP', None), ('3FGA', A), ('EP', None), ('PERIOD', 2), ('BP', None), ('2FGM', B)]) == [
        (A, 'other', None), (B, 'other', None)]
    assert starts([('BP', None), ('2FGA', A), ('2FGA', B)])[1] == (B, 'other', None)


def test_the_same_team_again_after_its_own_free_throw_is_other():
    """A technical free throw: the team shoots it and keeps the ball."""
    assert starts([('BP', None), ('FTM', A), ('2FGA', A)])[1] == (A, 'other', None)


def test_first_shot():
    ps = poss([('BP', None), ('TO', A), ('FTM', B), ('CM', A), ('TO', B), ('2FGA', A), ('O', A), ('3FGM', A)])
    assert [p['first_shot'] for p in ps] == [None, None, None, 5]


def test_second_chance_points():
    ps = poss([('BP', None), ('2FGM', A), ('2FGA', B), ('O', B), ('3FGM', B), ('2FGA', A), ('O', A), ('D', B)])
    assert [p['second'] for p in ps] == [None, 3, 0]


def test_second_counts_only_points_after_the_first_offensive_rebound():
    ps = poss([('BP', None), ('FTM', A), ('FTA', A), ('O', A), ('2FGA', A), ('O', A), ('2FGM', A)])
    assert (ps[0]['pts'], ps[0]['second']) == (3, 2)


def test_team_rebound_row_between_two_free_throws_is_no_offensive_rebound():
    ps = poss([('BP', None), ('FTA', A), ('O', A), ('IN', B), ('FTM', A), ('2FGA', B)])
    assert ps[0]['second'] is None


def test_rebound_of_a_last_free_throw_then_a_new_foul_is_an_offensive_rebound():
    ps = poss([('BP', None), ('FTA', A), ('O', A, 'p1'), ('CM', B), ('FTM', A), ('FTM', A), ('2FGA', B)])
    assert ps[0]['second'] == 2


def test_a_d_row_after_the_teams_own_miss_is_its_offensive_rebound():
    ps = poss([('BP', None), ('2FGA', A), ('D', A), ('2FGM', A), ('2FGA', B)])
    assert [(p['team'], p['pts'], p['second']) for p in ps] == [(A, 2, 2), (B, 0, None)]


def test_a_d_row_after_the_own_miss_with_the_other_team_playing_next_is_no_offensive_rebound():
    ps = poss([('BP', None), ('2FGA', A), ('D', A), ('2FGM', B), ('2FGM', A)])
    assert [p['second'] for p in ps] == [None, None, None]


def test_a_d_row_between_two_free_throws_is_no_offensive_rebound():
    ps = poss([('BP', None), ('CM', B), ('FTA', A), ('D', A), ('FTM', A), ('2FGA', B)])
    assert ps[0]['second'] is None


def test_counted_possessions_carry_the_start():
    assert [p['start'] for p in P.counted_possessions(game([('BP', None), ('TO', A), ('2FGA', B)]))] == [
        'other', 'turnover']
    assert P.STARTS == ['steal', 'turnover', 'rebound', 'score', 'other']


def test_a_steal_counts_for_one_turnover_only():
    ps = poss([('BP', None), ('TO', A), ('ST', B), ('2FGM', B), ('TO', A), ('2FGA', B)])
    assert [p['start'] for p in ps if p['team'] == B] == ['steal', 'turnover']


def test_a_rebound_that_gives_the_ball_back_starts_the_possession():
    """The other side's shot is missing: A shoots, B rebounds, and the next rebound is A's."""
    ps = poss([('BP', None), ('3FGA', A), ('D', B), ('D', A), ('2FGM', A)])
    assert (ps[1]['team'], ps[1]['start'], ps[1]['began'], ps[1]['missed']) == (A, 'rebound', 3, None)


def test_a_stray_rebound_after_a_basket_changes_nothing():
    assert starts([('BP', None), ('2FGM', A), ('D', A), ('2FGA', B)])[1] == (B, 'score', 1)


def test_a_steal_without_its_turnover_row_is_still_a_steal():
    assert starts([('BP', None), ('2FGA', A), ('ST', B), ('2FGA', B)])[1] == (B, 'steal', 2)
    assert starts([('BP', None), ('ST', B), ('2FGA', B)])[0] == (B, 'steal', 1)
    assert starts([('BP', None), ('ST', A), ('2FGA', B)])[0] == (B, 'other', None)    # the other side's


def test_possession_points_are_the_final_score_of_every_game():
    season = COMPLETED_SEASONS[-1]
    pbp = pd.read_csv(f'data_cache/pbp_{season}.csv', low_memory=False)
    official = team_totals.load(season)
    wrong = []
    for gc, g in pbp.groupby('Gamecode', sort=False):
        pts = {}
        for q in P.game_possessions(T.prepare_game(g)):
            pts[q['team']] = pts.get(q['team'], 0) + q['pts']
        if pts != {team: row['pts'] for team, row in official[int(gc)].items()}:
            wrong.append((int(gc), pts))
    assert not wrong
