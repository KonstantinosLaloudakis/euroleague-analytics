import pandas as pd
import pytest

import awards

COLUMNS = ['season', 'gamecode', 'date', 'phase', 'team', 'home', 'player_id', 'minutes', 'pts', 'pir']


def games(code, n, pir=10, pts=8, team='AAA', phase='RS', season=2020, first=1, minutes=20.0):
    """`n` games of one player; the gamecodes count from `first`, the dates follow them."""
    return [dict(zip(COLUMNS, (season, gc, f'{season}-10-{gc:02d}', phase, team, True, code, minutes, pts, pir)))
            for gc in range(first, first + n)]


def frame(*parts):
    return pd.DataFrame([r for p in parts for r in p], columns=COLUMNS)


def lists(*parts, season=2020, born=None, impact=None):
    return awards.season_lists(season, frame(*parts), born or {}, impact)


def test_averages_are_of_the_regular_season_and_the_top_16():
    t = lists(games('A', 2, pir=10), games('A', 2, pir=20, phase='TS', first=3), games('A', 2, pir=90, phase='PO', first=5),
              games('A', 1, pir=90, phase='FF', first=7))
    assert awards.value(t['pir'], 'A') == [15.0, 1]


def test_games_without_minutes_do_not_count():
    t = lists(games('A', 2, pir=10), games('A', 2, pir=0, minutes=0.0, first=3))
    assert t['pir'].loc['A', 'gp'] == 2 and awards.value(t['pir'], 'A') == [10.0, 1]


def test_a_player_just_under_the_minimum_keeps_the_value_without_a_place():
    # the club played 5 games: 3 are needed
    t = lists(games('A', 5, pir=10), games('B', 3, pir=20), games('C', 2, pir=30))
    assert awards.value(t['pir'], 'B') == [20.0, 1]
    assert awards.value(t['pir'], 'A') == [10.0, 2]
    assert awards.value(t['pir'], 'C') == [30.0, None]
    assert awards.value(t['pir'], 'NOBODY') is None


def test_a_tie_for_first_shares_the_place():
    t = lists(games('A', 4, pir=20), games('B', 4, pir=20), games('C', 4, pir=10))
    assert [awards.value(t['pir'], c)[1] for c in 'ABC'] == [1, 1, 3]


def test_places_compare_the_unrounded_values():
    a = games('A', 40, pir=10)
    a[0]['pir'] = 11                                        # 10.025 against 10.0: both shown as 10.0
    t = lists(a, games('B', 40, pir=10))
    assert awards.value(t['pir'], 'A') == [10.0, 1] and awards.value(t['pir'], 'B') == [10.0, 2]


def test_the_top_five_go_by_value_then_games_then_code():
    t = lists(games('F', 6, pir=30), games('E', 5, pir=20), games('D', 6, pir=20), games('C', 5, pir=20),
              games('B', 5, pir=10), games('A', 5, pir=5), games('Z', 2, pir=99))
    top = awards.top_list(t['pir'], {c: f'NAME, {c}' for c in 'ABCDEFZ'}, 1)
    assert top['n'] == 6 and [r['c'] for r in top['top']] == ['F', 'D', 'C', 'E', 'B']
    assert top['top'][0] == {'c': 'F', 'n': 'NAME, F', 't': 'AAA', 'gp': 6, 'v': 30.0}


def test_the_club_shown_is_the_one_of_his_last_game():
    t = lists(games('A', 2), games('A', 2, team='BBB', first=3))
    assert t['pir'].loc['A', 't'] == 'BBB'


def test_young_means_born_after_1_july_22_years_before_the_season():
    born = {'ON': '1998-07-01', 'AFTER': '1998-07-02', 'OLD': '1990-01-01'}
    t = lists(*(games(c, 4, pir=p) for c, p in (('ON', 30), ('AFTER', 10), ('OLD', 40), ('UNKNOWN', 50))), born=born)
    assert awards.value(t['young'], 'AFTER') == [10.0, 1]
    assert awards.value(t['young'], 'ON') == [30.0, None]           # 22 on that very day
    assert awards.value(t['young'], 'UNKNOWN') == [50.0, None]
    assert awards.top_list(t['young'], {'AFTER': 'X'}, 1)['n'] == 1


def test_the_young_need_the_games_too():
    t = lists(games('A', 6), games('B', 2), born={'B': '2000-01-01'})
    assert awards.value(t['young'], 'B') == [10.0, None]


def test_points_count_every_game_before_the_final_four_until_the_trophy_moved():
    def season(s):
        return lists(games('A', 2, pts=10, season=s), games('A', 2, pts=30, phase='PO', first=3, season=s),
                     games('A', 1, pts=99, phase='FF', first=5, season=s), season=s)['pts']
    assert awards.RS_TROPHY == 2024
    assert awards.value(season(2023), 'A') == [20.0, 1]
    assert awards.value(season(2024), 'A') == [10.0, 1]


def test_the_points_minimum_is_of_the_games_that_count():
    # 2 regular-season games and 4 in the play-offs: 3 of the 6 before the trophy moved, 1 of 2 after
    for season, place in ((2023, None), (2024, 1)):
        t = lists(games('A', 2, season=season), games('B', 2, season=season),
                  games('B', 4, phase='PO', first=3, season=season), season=season)
        assert awards.value(t['pts'], 'A')[1] == place, season


def test_the_final_four_has_no_minimum():
    t = lists(games('A', 2, pir=10, pts=6, phase='FF'), games('B', 1, pir=30, phase='FF'))
    assert awards.value(t['f4'], 'B') == [30.0, 1] and awards.value(t['f4'], 'A') == [10.0, 2]
    assert t['f4'].loc['A', 'pts'] == 6.0


def test_impact_places_only_the_qualified():
    impact = [{'code': c, 'rapm': r, 'drapm': d, 'q': q, 'gp': 4}
              for c, r, d, q in (('A', 2.0, 1.0, True), ('B', 5.0, -1.0, True), ('C', 9.0, 9.0, False))]
    t = lists(games('A', 4), games('B', 4), games('C', 4), impact=impact)
    assert awards.value(t['impact'], 'A', 2) == [2.0, 2] and awards.value(t['def'], 'A', 2) == [1.0, 1]
    assert awards.value(t['impact'], 'C', 2) == [9.0, None]
    assert [r['c'] for r in awards.top_list(t['impact'], dict.fromkeys('ABC', ''), 2)['top']] == ['B', 'A']


def test_without_an_impact_file_there_are_no_impact_lists():
    assert not {'impact', 'def'} & set(lists(games('A', 2)))


def test_the_club_list_is_by_rating():
    row = {'w': 1, 'l': 0, 'gp': 1}
    rows = {'CCC': {**row, 'rating': 1.0}, 'AAA': {**row, 'rating': 4.256}, 'BBB': {**row, 'rating': 1.0, 'gp': 2},
            'XXX': {**row, 'rating': None}}
    got = awards.club_list(rows)
    assert got['n'] == 3 and [r['t'] for r in got['top']] == ['AAA', 'BBB', 'CCC']
    assert got['top'][0] == {'t': 'AAA', 'w': 1, 'l': 0, 'v': 4.26}


# ── Titles ──

def test_a_title_goes_to_those_who_ended_the_season_with_the_champion():
    pg = frame(games('STAYED', 3), games('IN', 2, team='BBB'), games('IN', 1, first=3),
               games('OUT', 2), games('OUT', 1, team='BBB', first=3),
               games('BENCH', 3, minutes=0.0), games('LATE', 2, team='BBB'), games('LATE', 1, minutes=0.0, first=3))
    assert awards.titles(pg, {2020: 'AAA'}) == {'IN': [[2020, 'AAA']], 'STAYED': [[2020, 'AAA']]}


def test_the_last_game_is_the_latest_date_not_the_highest_gamecode():
    pg = frame(games('A', 1, first=9), games('A', 1, team='BBB', first=2))
    pg.loc[1, 'date'] = '2021-05-01'
    assert awards.titles(pg, {2020: 'AAA'}) == {}


def test_titles_are_in_season_order_and_none_without_a_final():
    pg = frame(games('A', 1, season=2018), games('A', 1, season=2019), games('A', 1, season=2020))
    assert awards.titles(pg, {2020: 'AAA', 2018: 'AAA'}) == {'A': [[2018, 'AAA'], [2020, 'AAA']]}


# ── Winners ──

WINNERS = {2004: {'mvp': [('Old One', 'OLD', 'AAA', 'u', True)]},
           2020: {'scorer': [('Third Man', 'C', 'BBB', 'u', True)],
                  'mvp': [('First Man', 'A', 'AAA', 'u', True)],
                  'first': [('First Man', 'A', 'AAA', 'u', True), ('No Code', None, 'Some Club', 'u', False)]}}


def test_winners_are_newest_first_then_in_the_order_of_the_awards():
    assert [(w[0], w[1], w[2]) for w in awards.winner_rows(WINNERS)] == [
        (2020, 'mvp', 'First Man'), (2020, 'first', 'First Man'), (2020, 'first', 'No Code'), (2020, 'scorer', 'Third Man'),
        (2004, 'mvp', 'Old One')]


def one(award, code, club, season=2020):
    return [(season, award, 'Some Name', code, club, 'u', True)]


def test_a_code_must_have_played_for_the_club_that_season():
    pg = frame(games('A', 1), games('B', 1, minutes=0.0), games('C', 1, team='BBB'))
    awards.check(one('mvp', 'A', 'AAA') + one('mvp', None, 'AAA') + one('mvp', 'X', 'AAA', season=2004), pg, {})
    for code in ('B', 'C', 'X'):
        with pytest.raises(ValueError, match=r'2020 .*Some Name') as e:
            awards.check(one('mvp', code, 'AAA'), pg, {})
        assert e.value.seasons == [2020]


def test_a_coach_code_must_have_coached_the_club_that_season():
    pg = frame(games('A', 2), games('A', 1, team='BBB', first=3))
    pg.loc[1, 'home'] = False
    codes = {(2020, 1): ('HOME', 'AWAY'), (2020, 2): ('OTHER', 'ROAD'), (2020, 3): ('THIRD', None)}
    awards.check(one('coach', 'HOME', 'AAA') + one('coach', 'ROAD', 'AAA') + one('coach', 'THIRD', 'BBB'), pg, codes)
    for code, club in (('AWAY', 'AAA'), ('THIRD', 'AAA'), ('A', 'AAA')):
        with pytest.raises(ValueError, match='Some Name'):
            awards.check(one('coach', code, club), pg, codes)


def test_without_any_birth_date_there_is_no_young_list():
    assert 'young' not in lists(games('A', 4), born={})
