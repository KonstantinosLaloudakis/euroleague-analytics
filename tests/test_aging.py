import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import aging

STATS = ('pts', 'reb', 'ast', 'stl', 'blk', 'fg3a', 'fta')


def row(code, season, age=None, minutes=30.0, born=None, gc=1, team='AAA', day=None, **over):
    """One player-game. `age` = whole age on 1 October, for a birth date in June."""
    if born is None and age is not None:
        born = f'{season - age}-06-15'
    r = {'season': season, 'gamecode': gc, 'date': day or f'{season}-11-{gc % 28 + 1:02d}', 'team': team, 'opp': 'ZZZ',
         'player_id': code, 'player_name': f'NAME {code}', 'born': born, 'minutes': minutes, 'comp': None, 'pir': 1,
         **dict.fromkeys(STATS, 1)}
    r.update(over)
    return r


def table(rows):
    return pd.DataFrame(rows)


def test_years_and_days():
    d = date
    assert aging.years_days(d(2003, 9, 18), d(2019, 2, 22)) == (15, 157)
    assert aging.years_days(d(1987, 11, 26), d(2003, 11, 26)) == (16, 0)
    assert aging.years_days(d(2000, 2, 29), d(2019, 2, 28)) == (18, 364)          # the birthday is 1 March
    assert aging.years_days(d(2000, 2, 29), d(2019, 3, 1)) == (19, 0)


# ── Curves ───────────────────────────────────────────────────────────────────

def mpg(age):
    return 30 - 0.05 * (age - 27) ** 2


def per_minute(age):
    return 0.5 - 0.002 * (age - 26) ** 2


def league(seasons=(2010, 2011, 2012, 2013), per_age=4):
    """Every season has `per_age` players of each age from 20 to 36, born in one year each."""
    rows = []
    for s in seasons:
        for age in range(20, 37):
            for i in range(per_age):
                for gc in range(10):
                    rows.append(row(f'P{s - age}-{i}', s, age, mpg(age), gc=gc, pts=per_minute(age) * mpg(age),
                                    blk=(i + 1) * age / 50))
    return table(rows)


def seasons_of(pg):
    return aging.player_seasons(pg, aging.no_impact())


def test_a_known_curve_comes_back():
    # with the same minutes for everybody the league's rate is the plain mean of the ages' rates
    pg = league()
    pg['minutes'], pg['pts'] = 25.0, pg['pts'] / pg['minutes'] * 25.0
    ages = np.arange(20, 37)
    c = aging.curve(seasons_of(pg), 'pts')
    want = 100 * (per_minute(ages) - per_minute(27)) / per_minute(ages).mean()
    assert c['v'] == pytest.approx(list(want), abs=.01) and c['v'][7] == 0 and c['n'] == 3 * 16 * 4
    m = aging.curve(seasons_of(league()), 'min')
    assert m['v'] == pytest.approx(list(mpg(ages) - mpg(27)), abs=.01) and m['e'] == pytest.approx([0] * 17, abs=.01)


def test_missing_figures_do_not_count_as_zero():
    pg = league()
    young = pg[pg['season'] - pg['born'].str[:4].astype(int) <= 24]      # for everybody, 0 would cancel out in the rates
    extra = young.assign(gamecode=young['gamecode'] + 100, blk=np.nan, pir=np.nan)
    before, after = (aging.curve(seasons_of(t), 'blk') for t in (pg, pd.concat([pg, extra], ignore_index=True)))
    assert after == before


def test_a_curve_needs_every_step():
    pg = league()
    with pytest.raises(ValueError, match='pts'):
        aging.curve(seasons_of(pg[pg['born'].str[:4].astype(int) > pg['season'] - 34]), 'pts')


def test_under_200_minutes_is_no_season():
    pg = league()
    few = table([row('few', s, s - 1985, 150, pts=100) for s in (2010, 2011)])       # 150 minutes a season
    assert aging.curve(seasons_of(pd.concat([pg, few], ignore_index=True)), 'min') == aging.curve(seasons_of(pg), 'min')


def flat(v):
    return {'n': 1, 'v': list(v), 'e': [0] * 17}


def test_best_years():
    def curves(ages):
        v = [0 if a in ages else -10 for a in range(20, 37)]
        return {k: flat(v) for k in ('min', 'pts', 'impact')}
    assert aging.best_years(curves({21, 25, 26, 27, 28})) == (25, 28)
    assert aging.best_years(curves({27, 30})) is None
    one_fails = curves({26, 27, 28})
    one_fails['impact'] = flat([-0.5 if a == 28 else 0 if a in (26, 27) else -10 for a in range(20, 37)])
    assert aging.best_years(one_fails) == (26, 27)


def test_eras_are_cut_at_the_seasons_there_are():
    assert aging.eras(1991, 2025) == [(1991, 2003), (2004, 2014), (2015, 2025)]
    assert aging.eras(2000, 2012) == [(2000, 2003), (2004, 2012)]


def without(pg, season, age):
    """`pg` without the players of `age` in `season`."""
    return pg[~((pg['season'] == season) & (pg['season'] - pg['born'].str[:4].astype(int) == age))]


def test_a_period_has_the_change_in_minutes_too():
    table = seasons_of(three_periods())
    first = aging.era_changes(table, 2002, 2016)[0]
    c = aging.curve(table, 'min', (2002, 2003), range(27, 33))
    assert first['min'] == {'n': c['n'], 'v': c['v'][13], 'e': c['e'][13]} and first['min']['v'] == -1.8


def test_one_name_for_one_person():
    pg = table([row('a', 2010, 20, gc=1, player_name='LARRY'), row('a', 2011, 21, gc=2, player_name='LAWRENCE'),
                row('b', 2010, 20, gc=1, player_name='OLD'), row('b', 2011, 21, gc=2, player_name='NEW')])
    named = aging.one_name(pg, {'a': 'LARRY'})
    assert list(named['player_name']) == ['LARRY', 'LARRY', 'NEW', 'NEW']      # b has no name in Careers: the last


def three_periods():
    return league(seasons=(2002, 2003, 2004, 2005, 2015, 2016))


def periods(pg):
    return [(e['from'], e['to']) for e in aging.era_changes(seasons_of(pg), 2002, 2016)]


ALL_THREE = [(2002, 2003), (2004, 2014), (2015, 2016)]


def test_a_period_needs_pairs_only_from_27_to_33():
    pg = three_periods()
    whole = aging.era_changes(seasons_of(pg), 2002, 2016)
    for age in (26, 33, 34):
        gap = aging.era_changes(seasons_of(without(pg, 2002, age)), 2002, 2016)
        assert [(e['from'], e['to']) for e in gap] == ALL_THREE, age
        assert gap[0]['v'] < 0 and gap[1:] == whole[1:], age


@pytest.mark.parametrize('age', [27, 30, 32])
def test_a_period_with_a_gap_between_27_and_33_is_left_out(age):
    assert periods(without(three_periods(), 2002, age)) == ALL_THREE[1:]


def test_one_period_or_none_left():
    one = without(without(three_periods(), 2002, 30), 2004, 30)
    assert periods(one) == ALL_THREE[2:]
    assert periods(without(one, 2015, 30)) == []


def test_back_the_next_season_or_not():
    # P1 has his 200 minutes again, P2 does not play and P3 plays too little; the last season cannot say
    pg = table([row('P1', 2010, 25, 250, pts=100), row('P2', 2010, 25, 250, pts=50), row('P3', 2010, 25, 250, pts=50),
                row('P1', 2011, 26, 250, pts=0), row('P3', 2011, 26, 5, pts=0), row('P4', 2011, 25, 250, pts=10)])
    got = aging.back(seasons_of(pg), 2011)
    assert got == {'stay': pytest.approx(150, abs=.1), 'gone': pytest.approx(75, abs=.1)}


# ── Season rows ──────────────────────────────────────────────────────────────

def test_shares_add_up():
    pg = table([row('a', 2010, 20, 10), row('b', 2010, 27, 30), row('c', 2010, 35, 20),
                row('d', 2010, 33, np.nan), row('e', 2010, None, 40)])
    r, = aging.season_rows(pg, {})
    assert (r['u24'], r['mid'], r['o30'], r['n35'], r['ch']) == (16.7, 50.0, 33.3, 1, [])
    assert r['u24'] + r['mid'] + r['o30'] == pytest.approx(100, abs=.2)
    assert r['avg'] == pytest.approx((20.3 * 10 + 27.3 * 30 + 35.3 * 20) / 60, abs=.01)


def test_two_champions_in_one_season():
    pg = table([row('a', 2000, 22, team='AAA'), row('b', 2000, 30, team='BBB', comp='S', gc=1001),
                row('c', 2000, 40, team='CCC')])
    r, = aging.season_rows(pg, {2000: [('AAA', None), ('BBB', 'S')]})
    assert [(c['c'], c.get('comp'), round(c['a'])) for c in r['ch']] == [('AAA', None, 22), ('BBB', 'S', 30)]


def test_constant_clubs():
    pg = table([row('a', s, 25, team=t) for s, t in [(2007, 'AAA'), (2007, 'BBB'), (2008, 'AAA'), (2009, 'BBB')]])
    assert aging.constant_clubs(pg, 2007, 2008) == ['AAA']
    assert aging.constant_clubs(pg, 2007, 2009) == []


def test_club_ages_youngest_first():
    pg = table([row('a', 2010, 30, team='OLD'), row('b', 2010, 20, team='NEW'), row('c', 2009, 20, team='OLD')])
    got = aging.club_ages(pg, 2010)
    assert got['s'] == 2010 and [r['t'] for r in got['rows']] == ['NEW', 'OLD']


# ── Lists ────────────────────────────────────────────────────────────────────

def test_rows_without_minutes_count_in_lists_only():
    pg = table([row('a', 2010, born='1990-05-05', minutes=np.nan, pts=12),
                row('b', 2010, born='1991-05-05', minutes=np.nan, pts=np.nan),
                row('c', 2010, born='1980-05-05', minutes=0, pts=0)])
    lists = aging.mark_lists(pg)
    assert [r['c'] for r in lists['play']['young']] == ['a'] == [r['c'] for r in lists['pts10']['young']]
    assert aging.season_rows(pg, {}) == []
    games = table([row('a', 2010, born='1990-05-05', minutes=np.nan if i else 20, gc=i, pts=10 + i)
                   for i in range(10)])
    best, = aging.best_by_age(games)
    assert (best['age'], best['gp'], best['ppg']) == (20, 10, 14.5)


def test_one_player_once_in_a_list():
    pg = table([row('a', 2010, born='1990-05-05', day='2010-11-01', pts=11, gc=1),
                row('a', 2010, born='1990-05-05', day='2010-12-01', pts=13, gc=2)])
    lists = aging.mark_lists(pg)['pts10']
    assert [(r['dt'], r['v']) for r in lists['young']] == [('2010-11-01', 11)]
    assert [(r['dt'], r['v']) for r in lists['old']] == [('2010-12-01', 13)]
    first = lists['young'][0]
    assert first == {'c': 'a', 'n': 'NAME a', 't': 'AAA', 'o': 'ZZZ', 's': 2010, 'g': 1, 'dt': '2010-11-01',
                     'y': 20, 'd': 180, 'v': 11}


def test_ties_go_to_the_earlier_game():
    born = date(1990, 5, 5)
    pg = table([row(c, 2010, born=str(born + timedelta(days=n)), day=str(date(2010, 11, 1) + timedelta(days=n)), gc=g)
                for c, n, g in [('late', 1, 3), ('early', 0, 2)]] +
               [row('same', 2010, born=str(born), day='2010-11-01', gc=1)])
    lists = aging.mark_lists(pg)['play']
    for end in ('young', 'old'):
        assert [r['c'] for r in lists[end]] == ['same', 'early', 'late']


def test_ten_in_a_list_and_a_comp():
    pg = table([row(f'p{i}', 2000, born=f'{1970 + i}-05-05', gc=1001 + i, comp='S') for i in range(12)])
    young = aging.mark_lists(pg)['play']['young']
    assert [r['c'] for r in young] == [f'p{i}' for i in range(11, 1, -1)] and young[0]['comp'] == 'S'
    assert 'v' not in young[0]


def test_a_first_of_january_needs_confirmation():
    pg = table([row(c, 2010, born='1990-01-01') for c in ('a', 'CBY', 'F105639')])
    assert sorted(r['c'] for r in aging.mark_lists(pg)['play']['young']) == ['CBY', 'F105639']


def test_best_by_age_needs_ten_games():
    rows = [row('few', 2010, 25, gc=i, pts=50) for i in range(9)]
    rows += [row('many', 2010, 25, gc=i, pts=5) for i in range(10)]
    best, = aging.best_by_age(table(rows))
    assert (best['c'], best['ppg'], best['t'], best['s']) == ('many', 5.0, 'AAA', 2010)


def test_unknown_birth_dates_are_counted():
    pg = table([row('a', 2010, None, gc=1), row('a', 2010, None, gc=2), row('b', 2010, None, minutes=0),
                row('c', 2010, 20)])
    assert aging.unknown(pg) == {'players': 1, 'games': 2}


# ── Findings ─────────────────────────────────────────────────────────────────

STEEPER = ('Players who have just had a good year are more likely to get another season, so the falls on this page '
           'look steeper than they are, above all in points: another way of counting gives smaller ones (see How it '
           'works).')


LUCK_AND_FALLS = ('± = the range that luck alone gives. The falls look steeper than they are: players who have just had '
                  'a good year are more likely to get another season.')
BAND_AND_FALLS = ('The falls look steeper than they are: players who have just had a good year are more likely to get '
                  'another season. The band is the range that luck alone gives.')


def payload():
    first = {'s': 1991, 'avg': 26.70, 'u24': 40.9, 'mid': 35.0, 'o30': 24.1, 'n35': 5, 'ch': []}
    mid = {**first, 's': 2007, 'ten': 27.43}
    last = {'s': 2025, 'avg': 29.17, 'u24': 12.3, 'mid': 44.7, 'o30': 43.0, 'n35': 22, 'ch': [], 'ten': 29.46}
    playing = {**last, 's': 2026, 'avg': 20.0, 'u24': 99.0, 'o30': 0.0, 'ten': 20.0}
    v = [0.0] * 17
    v[11], v[15] = -2.48, -7.79
    skills = [('blk', -31.1, 13.0), ('fta', -23.7, 8.0), ('pts', -19.1, 4.4), ('stl', -16.4, 7.5),
              ('reb', -11.9, 4.1), ('ast', -9.3, 7.2), ('fg3a', -4.1, 6.2)]
    eras = [(1991, 2003, -21.8, 11.1, -7.59, 2.75), (2004, 2014, -23.2, 9.0, -3.53, 2.19),
            (2015, 2025, -18.9, 6.2, -3.43, 1.42)]
    return {'current': 2026, 'first': 1991, 'rows': [first, mid, last, playing], 'ten': ['BAR', 'MAD'],
            'curves': {'min': {'n': 1, 'v': v, 'e': [0] * 17}}, 'best': [24, 29],
            'skills': [{'k': k, 'v': x, 'e': e} for k, x, e in skills],
            'eras': [{'from': a, 'to': b, 'n': 1, 'v': x, 'e': e, 'min': {'n': 1, 'v': y, 'e': f}}
                     for a, b, x, e, y, f in eras],
            'back': {'stay': 100.0, 'gone': 94.0}}


def parts(d):
    return aging.findings(d)['parts']


def test_the_findings():
    d = aging.findings(payload())
    p = d['parts']
    assert list(d) == ['lede', 'parts'] and list(p) == ['older', 'shares', 'peak', 'skills', 'eras']
    assert d['lede'] == ('In 1991-92 players of 30 and over had 24.1% of the minutes. '
                         'In 2025-26 they had 43.0%.')
    assert p['older'] == {'title': 'An older league', 'note': None, 'text': (
        'The average age went from 26.7 in 1991-92 to 29.2 in 2025-26, weighted by minutes. It is not a change of '
        'clubs: the 2 clubs that played every season since 2007-08 went from 27.4 to 29.5.')}
    assert p['shares']['title'] == 'Fewer young players, more over 30'
    assert p['shares']['text'] == ('Players up to 24 had 40.9% of the minutes in 1991-92 and 12.3% in 2025-26. '
                                   'Players of 30 and over went from 24.1% to 43.0%.')
    assert p['peak']['title'] == 'The best years are about 24 to 29'
    assert p['peak']['text'].endswith('At 31 he plays 2.5 minutes less than at 27; at 35, 7.8 less.')
    assert p['peak']['text'].startswith(
        'At these ages a player loses less than a minute a game, 5% of his points per minute and half a point of impact '
        'against age 27.')
    assert p['peak']['note'] == (
        'These changes compare only players with at least 200 minutes in two seasons in a row. Players who did not reach '
        '200 minutes again the next season scored 6% less per minute than those who did. ' + STEEPER)
    assert p['skills'] == {'title': 'What fades most', 'note': None, 'card': LUCK_AND_FALLS, 'text': (
        'From 27 to 33 a player loses 31% of his blocks and 24% of his free throws tried per minute, but there is no '
        'clear change in his threes tried.')}
    assert p['eras'] == {'title': 'Older players keep more of their minutes', 'note': None, 'card': LUCK_AND_FALLS, 'text': (
        'From 27 to 33 a player lost 7.6 minutes a game in the seasons 1991-92 to 2003-04, and 3.4 in 2015-16 to '
        '2025-26. Points per minute fell by 22% and by 19%: the ranges are too wide to say whether that changed.')}


def test_older_without_a_year_more():
    d = payload()
    d['rows'][2]['avg'] = 27.6      # 0.9 more
    older = parts(d)['older']
    assert older['title'] == 'Average age' and 'from 26.7 in 1991-92 to 27.6' in older['text']
    assert 'It is not a change of clubs' in older['text']


def test_older_when_only_the_constant_clubs_rose():
    d = payload()
    d['rows'][2]['avg'] = 26.0
    older = parts(d)['older']
    assert older['title'] == 'Average age' and older['text'] == (
        'The average age went from 26.7 in 1991-92 to 26.0 in 2025-26, weighted by minutes.')


def test_older_when_the_constant_clubs_did_not():
    d = payload()
    d['rows'][2]['ten'] = 27.4
    older = parts(d)['older']
    assert older['title'] == 'Average age' and 'clubs' not in older['text']


def test_shares_that_did_not_move_that_way():
    d = payload()
    d['rows'][2]['o30'] = 20.0
    out = aging.findings(d)
    assert out['parts']['shares']['title'] == 'Minutes by age'
    assert out['lede'] == 'How old EuroLeague players are, when they peak, and who was the youngest and the oldest since 1991-92.'


def test_peak_without_best_years():
    d = payload()
    d['best'] = None
    peak = parts(d)['peak']
    assert peak['title'] == 'How players change with age'
    assert peak['text'] == 'Against age 27, a player plays 2.5 minutes less at 31 and 7.8 minutes less at 35.'


@pytest.mark.parametrize('stay, gone', [(94.0, 100.0), (100.0, 99.8)])
def test_peak_when_those_who_leave_did_not_score_less(stay, gone):
    d = payload()
    d['back'] = {'stay': stay, 'gone': gone}
    assert parts(d)['peak']['note'] == (
        'These changes compare only players with at least 200 minutes in two seasons in a row. ' + STEEPER)


def test_skills_when_the_largest_fall_is_within_its_range():
    d = payload()
    d['skills'][0]['e'] = 40.0
    s = parts(d)['skills']
    assert s['title'] == 'From 27 to 33'
    assert s['text'].startswith('From 27 to 33 the change per minute is: blocks −31%, free throws tried −24%')
    assert s['text'].endswith('threes tried −4%. The largest of these changes is within the range that luck alone gives.')


def test_skills_that_all_rose_clearly_are_not_called_luck():
    d = payload()
    for skill in d['skills']:
        skill.update(v=-skill['v'], e=1.0)
    d['skills'].sort(key=lambda s: s['v'])
    assert 'luck' not in parts(d)['skills']['text']


def test_skills_whose_range_includes_nought():
    d = payload()
    d['skills'][1]['e'] = 30.0
    assert parts(d)['skills']['text'] == (
        'From 27 to 33 a player loses 31% of his blocks per minute. There is no clear change in his free throws tried '
        'or his threes tried.')
    d['skills'][1]['e'], d['skills'][-1]['e'] = 8.0, 1.0
    assert parts(d)['skills']['text'].endswith('per minute, but only 4% of his threes tried.')


def periods_said(minutes, points):
    """The part of a first and a last period with these (value, range) each."""
    d = payload()
    d['eras'] = [d['eras'][0], d['eras'][-1]]
    for era, (v, e), (x, f) in zip(d['eras'], points, minutes):
        era.update(v=v, e=e)
        era['min'].update(v=x, e=f)
    return parts(d)['eras']


THEN_NOW = 'From 27 to 33, then and now'
POINTS_SAME = [(-21.8, 11.1), (-18.9, 6.2)]
POINTS_APART = [(-22.0, 2.0), (-10.0, 2.0)]
MINUTES_SAME = [(-4.0, 2.0), (-3.0, 2.0)]


def test_a_difference_is_clear_beyond_both_ranges_together():
    # 4.16 is more than the root of 2.75² + 1.42², and less than 2.75 + 1.42: the two ranges still overlap
    assert periods_said([(-7.59, 2.75), (-3.43, 1.42)], POINTS_SAME)['title'] == 'Older players keep more of their minutes'
    assert periods_said([(-7.59, 2.75), (-4.59, 1.42)], POINTS_SAME)['title'] == THEN_NOW      # 3.00 is less


def test_periods_where_the_fall_in_minutes_grew():
    e = periods_said([(-3.4, 1.0), (-7.6, 1.0)], POINTS_SAME)
    assert e == {'title': THEN_NOW, 'note': None, 'card': LUCK_AND_FALLS, 'text': (
        'From 27 to 33, minutes a game fell by 3.4 in the seasons 1991-92 to 2003-04, and by 7.6 in 2015-16 to '
        '2025-26. In the same two periods points per minute fell by 22% and by 19%. For points per minute, the ranges '
        'are too wide to say whether it changed from one period to the other.')}


def test_periods_where_only_points_clearly_changed():
    e = periods_said(MINUTES_SAME, POINTS_APART)
    assert e['title'] == THEN_NOW and e['text'].endswith(
        'points per minute fell by 22% and by 10%. For minutes a game, the ranges are too wide to say whether it '
        'changed from one period to the other.')


def test_periods_where_neither_measure_clearly_changed():
    e = periods_said(MINUTES_SAME, POINTS_SAME)
    assert e['title'] == THEN_NOW and e['text'].endswith(
        'fell by 22% and by 19%. For both, the ranges are too wide to say whether either changed from one period to '
        'the other.')


def test_periods_where_both_measures_clearly_changed():
    e = periods_said([(-7.6, 1.0), (-3.4, 1.0)], POINTS_APART)
    assert e['title'] == THEN_NOW and e['text'].endswith('points per minute fell by 22% and by 10%.')
    assert 'too wide' not in e['text']


def test_periods_with_a_rise_and_no_change():
    e = periods_said([(-2.0, 0.5), (1.0, 0.5)], [(0.2, 2.0), (5.0, 2.0)])
    assert e['title'] == THEN_NOW and e['text'].startswith(
        'From 27 to 33, minutes a game fell by 2.0 in the seasons 1991-92 to 2003-04, and rose by 1.0 in 2015-16 to '
        '2025-26. In the same two periods points per minute did not change and rose by 5%.')
    e = periods_said([(0.01, 0.5), (-0.04, 0.5)], [(0.2, 2.0), (-0.3, 2.0)])
    assert e['text'].startswith(
        'From 27 to 33, minutes a game did not change in the seasons 1991-92 to 2003-04 or in 2015-16 to 2025-26. In '
        'the same two periods points per minute did not change in either.')


@pytest.mark.parametrize('last', [(0.0, 0.5), (1.0, 0.5)])
def test_no_minutes_are_kept_when_nothing_is_lost(last):
    assert periods_said([(-7.6, 1.0), last], POINTS_SAME)['title'] == THEN_NOW


@pytest.mark.parametrize('left', [1, 0])
def test_no_finding_about_the_periods_when_there_are_not_two(left):
    d = payload()
    d['eras'] = d['eras'][:left]
    p = parts(d)
    assert p['eras'] is None and p['skills']['text']


def test_the_season_being_played_is_in_no_sentence():
    d = payload()
    before = aging.findings(d)
    d['rows'] = d['rows'][:-1]
    d['current'] = None
    assert aging.findings(d) == before


def test_the_short_notes_of_the_pictures():
    p = parts(payload())
    assert {k: x.get('card') for k, x in p.items()} == {
        'older': None, 'shares': None, 'peak': BAND_AND_FALLS, 'skills': LUCK_AND_FALLS, 'eras': LUCK_AND_FALLS}
    assert ['card' in x for x in p.values()] == [False, False, True, True, True]
    assert all(len(x.get('card') or x['note'] or '') <= 185 for x in p.values())


def test_the_neutral_findings_have_their_notes_too():
    d = payload()
    d['best'] = None
    d['skills'][0]['e'] = 40.0
    p = parts(d)
    assert (p['peak']['card'], p['skills']['card']) == (BAND_AND_FALLS, LUCK_AND_FALLS)


def test_every_note_of_the_published_file_fits_two_lines_of_a_picture():
    found = json.loads((Path(__file__).resolve().parents[1] / 'docs' / 'data' / 'aging.json').read_text(encoding='utf-8'))
    for key, p in found['parts'].items():
        if p:
            assert len(p.get('card') or p['note'] or '') <= 185, key
