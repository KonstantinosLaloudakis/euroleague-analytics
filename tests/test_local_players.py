import pandas as pd
import pytest

import local_players as lp

# code -> (birth country, nationality)
PEOPLE = {'LT1': ('LTU', 'LTU'), 'LT2': ('LTU', 'LTU'), 'US1': ('USA', 'USA'), 'US2': ('USA', 'LTU'),
          'CY': ('CYP', 'GRE'), 'NO': (None, 'LTU'), 'FR': ('FRA', 'FRA'), 'ES': ('ESP', 'ESP'), 'GR': ('GRE', 'GRE')}


def rows(*games):
    """(season, team, code, minutes, points) per player-game."""
    return pd.DataFrame([{'season': s, 'team': t, 'player_id': c, 'player_name': f'{c}, P', 'minutes': m, 'pts': p}
                         for s, t, c, m, p in games])


def tagged(*games):
    return lp.tag(rows(*games), PEOPLE)


def build(*games, finishes=None, waiting=None):
    t = tagged(*games)
    return lp.index(t, finishes or {(s, team): 'rs' for s, team in zip(t['season'], t['team'])}, waiting)


def clubs(index, season):
    return {c['t']: c for c in index['clubs'] if c['s'] == season}


def test_a_row_without_minutes_is_left_out():
    t = tagged((2020, 'ZAL', 'LT1', 10, 2), (2020, 'ZAL', 'US1', 0, 0), (2020, 'ZAL', 'US2', None, 0))
    assert list(t['player_id']) == ['LT1']
    assert list(t[['birth', 'nat', 'local', 'local_nat']].iloc[0]) == ['LTU', 'LTU', True, True]


def test_a_club_without_a_country_is_an_error_naming_the_seasons():
    with pytest.raises(ValueError, match='XXX') as e:
        tagged((2019, 'ZAL', 'LT1', 10, 2), (2020, 'XXX', 'LT1', 10, 2))
    assert e.value.seasons == [2020]


def test_shares_by_minutes_and_points():
    d = build((2020, 'ZAL', 'LT1', 20, 4), (2020, 'ZAL', 'LT1', 10, 2), (2020, 'ZAL', 'US1', 30, 30),
              (2020, 'ZAL', 'US2', 30, 4))
    assert clubs(d, 2020)['ZAL'] == {'s': 2020, 't': 'ZAL', 'b': .333, 'n': .667, 'p': .15, 'k': 1, 'of': 1, 'f': 'rs'}


def test_an_unknown_birth_country_is_not_counted_and_is_listed():
    games = ((2020, 'ZAL', 'LT1', 10, 5), (2020, 'ZAL', 'US1', 10, 5), (2020, 'ZAL', 'NO', 20.4, 9),
             (2020, 'ZAL', 'GONE', 30.2, 1))
    d = build(*games)
    row = clubs(d, 2020)['ZAL']
    assert row['b'] == .5 and row['p'] == .5
    assert row['n'] == .752                 # NO's nationality is known: (10 + 20.4) / 40.4
    assert d['unknown'] == [{'p': 'GONE', 'n': 'GONE, P', 't': 'ZAL', 's': 2020, 'm': 30},
                            {'p': 'NO', 'n': 'NO, P', 't': 'ZAL', 's': 2020, 'm': 20}]


def test_a_player_with_two_clubs_counts_for_each():
    d = build((2020, 'ZAL', 'LT1', 10, 2), (2020, 'ZAL', 'US1', 30, 2), (2020, 'OLY', 'LT1', 20, 2),
              (2020, 'OLY', 'GR', 20, 2))
    assert (clubs(d, 2020)['ZAL']['b'], clubs(d, 2020)['OLY']['b']) == (.25, .5)
    season = lp.season_file(tagged((2020, 'ZAL', 'LT1', 10, 2), (2020, 'OLY', 'LT1', 20, 2)), 2020)
    assert [p['m'] for p in season['clubs']['ZAL']] == [10] and season['clubs']['OLY'] == []


def test_monaco_counts_players_born_in_france():
    d = build((2020, 'MCO', 'FR', 10, 2), (2020, 'MCO', 'US1', 10, 2))
    assert clubs(d, 2020)['MCO']['b'] == .5


def test_the_league_share_weighs_by_minutes():
    d = build((2020, 'ZAL', 'LT1', 90, 9), (2020, 'ZAL', 'US1', 10, 1), (2020, 'OLY', 'US1', 300, 30))
    assert d['trend'] == [{'s': 2020, 'b': .225, 'n': .225, 'p': .225, 'st': .225}]
    assert d['seasons'] == [2020] and d['open'] is None and build((2020, 'ZAL', 'LT1', 1, 1), waiting=2020)['open'] == 2020


def test_steady_clubs_miss_at_most_one_season():
    games = [(s, 'ZAL', 'LT1', 10, 1) for s in (2017, 2018, 2019, 2020)]
    games += [(s, 'OLY', 'US1', 10, 1) for s in (2017, 2018, 2020)]       # one season missing
    games += [(s, 'TEL', 'US1', 70, 1) for s in (2019, 2020)]             # two
    d = build(*games)
    assert d['steady'] == ['OLY', 'ZAL']
    last = d['trend'][-1]
    assert (last['st'], last['b']) == (.5, .111)
    assert d['trend'][2]['st'] == 1                                       # 2019: ZAL only of the steady ones


def test_places_by_minutes_share_with_ties():
    games = []
    for team, local in (('ZAL', 30), ('OLY', 20), ('TEL', 20), ('MAD', 10)):
        code = {'ZAL': 'LT1', 'OLY': 'GR', 'TEL': 'US1', 'MAD': 'ES'}[team]
        games.append((2020, team, code, local, 1))
        games.append((2020, team, 'CY', 40 - local, 1))
    games[4] = (2020, 'TEL', 'US1', 20, 1)          # TEL's local is nobody born in Israel
    games[5] = (2020, 'TEL', 'CY', 20, 1)
    d = build(*games[:4], (2020, 'PAN', 'GR', 20, 1), (2020, 'PAN', 'CY', 20, 1), *games[6:])
    assert [(c['t'], c['k'], c['of']) for c in d['clubs']] == [('ZAL', 1, 4), ('OLY', 2, 4), ('PAN', 2, 4), ('MAD', 4, 4)]


def test_equal_shares_from_unequal_sums_have_the_same_place():
    d = build((2020, 'ZAL', 'LT1', .1, 1), (2020, 'ZAL', 'LT1', .2, 1), (2020, 'ZAL', 'US1', .3, 1),
              (2020, 'OLY', 'GR', .3, 1), (2020, 'OLY', 'US1', .3, 1))
    assert [c['k'] for c in d['clubs']] == [1, 1]


def test_origins_are_all_birth_countries_by_share():
    d = build((2020, 'ZAL', 'LT1', 20, 1), (2020, 'ZAL', 'US1', 30, 1), (2020, 'OLY', 'US2', 30, 1),
              (2020, 'OLY', 'CY', 10, 1), (2020, 'OLY', 'FR', 10, 1), (2020, 'OLY', 'NO', 500, 1))
    assert d['origins'] == {'2020': [['USA', .6], ['LTU', .2], ['CYP', .1], ['FRA', .1]]}
    assert sum(share for _, share in d['origins']['2020']) == pytest.approx(1)
    assert d['countries'] == {'CYP': 'Cyprus', 'FRA': 'France', 'GRE': 'Greece', 'LTU': 'Lithuania', 'USA': 'USA'}


def test_the_season_file():
    t = tagged((2020, 'OLY', 'GR', 10, 3), (2020, 'OLY', 'CY', 12.4, 7), (2020, 'OLY', 'CY', 8, 2),
               (2020, 'OLY', 'US1', 19.6, 8), (2019, 'OLY', 'GR', 40, 1), (2020, 'ZAL', 'US1', 5, 0),
               (2020, 'ZAL', 'NO', 5, 2))
    assert lp.season_file(t, 2020) == {'season': 2020, 'clubs': {
        'OLY': [{'p': 'CY', 'n': 'CY, P', 'm': 20, 'pts': 9, 's': .408, 'b': 'CYP', 'c': 'GRE'},     # by nationality only
                {'p': 'GR', 'n': 'GR, P', 'm': 10, 'pts': 3, 's': .2, 'b': 'GRE', 'c': 'GRE'}],
        'ZAL': [{'p': 'NO', 'n': 'NO, P', 'm': 5, 'pts': 2, 's': .5, 'b': None, 'c': 'LTU'}]}}


def test_equal_minutes_are_in_order_of_code():
    t = tagged((2020, 'ZAL', 'LT2', 10, 1), (2020, 'ZAL', 'LT1', 10, 1))
    assert [p['p'] for p in lp.season_file(t, 2020)['clubs']['ZAL']] == ['LT1', 'LT2']
