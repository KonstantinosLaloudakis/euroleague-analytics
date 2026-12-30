import json
import os
import re

import pytest

import club_story
import clubs
import coaches
from season_config import COMPLETED_SEASONS, CURRENT_SEASON, FIRST_FIBA_SEASON, season_label
from tests.test_clubs import CACHE, ROOT, real  # noqa: F401  (`real` is a fixture)

NOW = 2026      # the season in progress in the made-up clubs


def row(season, finish='rs', w=5, l=5, rating=0.0, rank=9, reached=None, po=(0, 0), place=9, coaches=(('C1', None),)):
    reached = reached or {'stopped': 'rs', 'playing': 'rs', 'expelled': None}.get(finish, finish)
    if finish == 'expelled':
        rating = rank = place = None
    return {'season': season, 'finish': finish, 'reached': reached, 'w': w, 'l': l, 'gp': w + l, 'rating': rating,
            'rank': rank, 'teams': 20, 'place': place, 'po': list(po),
            'coaches': [{'code': c, 'gp': w + l if n is None else n, 'w': 0} for c, n in coaches]}


def club(*rows, finals=None, active=False, scorer=('P1', 1200, 90, 2010, 2014)):
    code, v, gp, f, l = scorer or (None,) * 5
    pts = [{'code': code, 'name': 'X, Y', 'v': v, 'gp': gp, 'f': f, 'l': l}] if scorer else []
    return {'code': 'AAA', 'rows': sorted(rows, key=lambda r: -r['season']), 'leaders': {'pts': pts},
            'finals': finals or {}, 'current': NOW, 'active': active, 'names': {'C1': 'Coach One', 'C2': 'Coach Two'}}


def final(winner, loser, a=80, b=70):
    return {'winner': winner, 'loser': loser, 'score': [a, b]}


def texts(c, kind=None):
    """The sentences, with the club's own name and "the club" both as @."""
    return [re.sub(r'\{t:AAA\}|\b[Tt]he club\b', '@', f['text']) for f in club_story.story(c) if kind in (None, f['kind'])]


def one(c, kind):
    found = texts(c, kind)
    assert len(found) == 1, texts(c)
    return found[0]


# ── 1. titles ──

def test_title():
    c = club(row(2012, 'title', rank=5), finals={2012: final('AAA', 'BBB', 100, 88)})
    assert one(c, 'title') == ('@ won the title in {s:2012} with only the 5th-best rating in the league, beating {t:BBB} '
                               '100-88 in the final under {c:C1}.')


@pytest.mark.parametrize('rank, said', [(1, False), (2, False), (3, True), (4, True)])
def test_a_champions_rank_is_told_from_third_on(rank, said):
    c = club(row(2012, 'title', rank=rank), finals={2012: final('AAA', 'BBB')})
    assert ('rating' in one(c, 'title')) == said


def test_a_close_final():
    c = club(row(2012, 'title', rank=1), finals={2012: final('AAA', 'BBB', 62, 61)})
    assert 'edging {t:BBB} 62-61 in the final' in one(c, 'title')


def test_no_title_without_winning_the_final():
    assert not texts(club(row(2012, 'final'), finals={2012: final('BBB', 'AAA')}), 'title')


def test_back_to_back_titles_are_one_sentence():
    fin = {2011: final('AAA', 'BBB', 62, 61), 2012: final('AAA', 'CCC', 100, 88)}
    c = club(row(2011, 'title', rank=6), row(2012, 'title', rank=5, coaches=[('C2', None)]), finals=fin)
    assert one(c, 'title') == (
        '@ won back-to-back titles, edging {t:BBB} 62-61 in the {s:2011} final under {c:C1} and beating {t:CCC} 100-88 in '
        'the {s:2012} final under {c:C2}, with only the 6th- and 5th-best ratings in the league.')
    c = club(row(2011, 'title', rank=1), row(2012, 'title', rank=4), finals=fin)
    assert one(c, 'title') == (
        '@ won back-to-back titles under {c:C1}, edging {t:BBB} 62-61 in the {s:2011} final and beating {t:CCC} 100-88 in '
        'the {s:2012} final, the second with only the 4th-best rating in the league.')


@pytest.mark.parametrize('margin, verb', [(3, 'edging'), (4, 'beating')])
def test_how_close_a_close_final_is(margin, verb):
    c = club(row(2012, 'title', rank=1), finals={2012: final('AAA', 'BBB', 70 + margin, 70)})
    assert f', {verb} {{t:BBB}}' in one(c, 'title')


def test_three_titles_in_a_row():
    fin = {s: final('AAA', 'BBB') for s in (2011, 2012, 2013)}
    c = club(*(row(s, 'title', rank=1) for s in fin), finals=fin)
    assert one(c, 'title').startswith('@ won three titles in a row under {c:C1}, beating {t:BBB} 80-70 in the {s:2011} final, ')


def test_later_titles():
    c = club(*(row(s, 'title', rank=1, coaches=[(k, None)]) for s, k in ((2008, 'C1'), (2010, 'C2'), (2014, 'C1'))),
             finals={s: final('AAA', 'BBB') for s in (2008, 2010, 2014)})
    assert texts(c, 'title') == [
        '@ won the title in {s:2008}, beating {t:BBB} 80-70 in the final under {c:C1}.',
        '@ was champion again in {s:2010}, beating {t:BBB} 80-70 in the final under {c:C2}.',
        '@ won another title in {s:2014}, beating {t:BBB} 80-70 in the final, again under {c:C1}.']


def test_a_coach_is_named_only_for_most_of_the_season():
    fin = {2012: final('AAA', 'BBB')}
    halves = club(row(2012, 'title', w=20, l=10, coaches=[('C1', 16), ('C2', 14)]), finals=fin)
    stand_in = club(row(2012, 'title', w=20, l=10, coaches=[('C1', 29), ('C2', 1)]), finals=fin)
    unnamed = club(row(2012, 'title', coaches=[('C9', None)]), finals=fin)
    assert '{c:' not in one(halves, 'title') and '{c:' not in one(unnamed, 'title')
    assert one(stand_in, 'title').endswith('under {c:C1}.')


@pytest.mark.parametrize('games, named', [(30, True), (29, False)])
def test_three_quarters_of_the_games_make_the_main_coach(games, named):
    c = club(row(2012, 'title', w=30, l=10, coaches=[('C1', games), ('C2', 40 - games)]), finals={2012: final('AAA', 'BBB')})
    assert ('{c:C1}' in one(c, 'title')) == named and '{c:C2}' not in one(c, 'title')


# ── 2. finals lost ──

def test_one_final_lost():
    c = club(row(2012, 'final'), finals={2012: final('BBB', 'AAA', 91, 83)})
    assert one(c, 'final') == '@ reached the final in {s:2012} under {c:C1}, losing 91-83 to {t:BBB}.'


def test_a_final_lost_after_a_title():
    c = club(row(2009, 'title'), row(2012, 'final'),
             finals={2009: final('AAA', 'CCC'), 2012: final('BBB', 'AAA', 91, 83)})
    assert one(c, 'final') == '@ was back in the final in {s:2012} under {c:C1}, losing 91-83 to {t:BBB}.'


def test_finals_lost_are_one_sentence():
    fin = {2009: final('BBB', 'AAA'), 2012: final('CCC', 'AAA'), 2015: final('BBB', 'AAA')}
    rows = [row(s, 'final') for s in fin]
    assert one(club(*rows, finals=fin), 'final') == (
        '@ lost three finals: to {t:BBB} in {s:2009}, to {t:CCC} in {s:2012} and to {t:BBB} in {s:2015}.')
    fin[2010] = final('AAA', 'DDD')
    assert one(club(*rows, row(2010, 'title'), finals=fin), 'final').startswith('@ also lost three finals: ')


def test_no_final_lost():
    c = club(row(2009, 'title'), row(2012, 'ff'), finals={2009: final('AAA', 'CCC'), 2012: final('BBB', 'CCC')})
    assert not texts(c, 'final')


# ── 3. Final Fours without a final ──

def test_the_only_final_four():
    assert one(club(row(2012, 'ff'), row(2014)), 'ff') == (
        '@ reached its only Final Four since 2000-01 in {s:2012} under {c:C1}.')


def test_final_fours_are_one_sentence():
    assert one(club(row(2012, 'ff'), row(2015, 'ff')), 'ff') == '@ reached the Final Four in {s:2012} and {s:2015}.'
    c = club(row(2010, 'title'), row(2012, 'ff'), row(2015, 'ff'), finals={2010: final('AAA', 'BBB')})
    assert one(c, 'ff') == '@ also reached the Final Four in {s:2012} and {s:2015}.'


def test_no_also_before_the_sentence_it_adds_to():
    c = club(row(2010, 'final'), row(2012, 'ff'), row(2014, 'final'), finals={s: final('BBB', 'AAA') for s in (2010, 2014)})
    assert texts(c)[:2] == ['@ reached the Final Four in {s:2012} under {c:C1}.',
                            '@ lost two finals: to {t:BBB} in {s:2010} and to {t:BBB} in {s:2014}.']


def test_many_final_fours_are_counted():
    four = [row(s, 'ff') for s in (2008, 2010, 2012, 2014)]
    c = club(*four, row(2016, 'final'), row(2018, 'final'), finals={s: final('BBB', 'AAA') for s in (2016, 2018)})
    assert one(c, 'ff') == '@ reached six Final Fours since 2000-01, and the final in two of them.'
    assert one({**c, 'active': True}, 'ff').startswith('@ has reached six Final Fours since 2000-01, ')
    assert one(club(*four), 'ff') == '@ reached four Final Fours since 2000-01.'


def test_no_final_four_sentence_when_all_led_to_a_final():
    assert not texts(club(row(2012, 'final'), finals={2012: final('BBB', 'AAA')}), 'ff')


# ── 4. the furthest it went ──

def test_furthest_stage():
    c = club(row(2010, 'ts'), row(2012, 'po', po=(1, 3)), row(2014, 'po', po=(0, 3)))
    assert one(c, 'furthest') == 'The furthest @ went since 2000-01 was the playoffs, in {s:2012} and {s:2014}.'
    c = club(*(row(s, 'ts') for s in (2009, 2010, 2012, 2014)), row(2025), active=True)
    assert one(c, 'furthest') == (
        'The furthest @ has gone since 2000-01 is the Top 16, reached four times, most recently in {s:2014}.')


def test_one_win_from_the_final_four():
    c = club(row(2010, 'ts'), row(2012, 'po', po=(2, 3)), row(2014, 'po', po=(0, 3)))
    assert one(c, 'furthest') == (
        'The furthest @ went since 2000-01 was the playoffs, in {s:2012} and {s:2014}, and in {s:2012} it was one '
        'win short of the Final Four.')
    c = club(row(2010, 'ts'), row(2012, 'po', po=(2, 3)))
    assert one(c, 'furthest') == (
        'The furthest @ went since 2000-01 was the playoffs, in {s:2012}, one win short of the Final Four.')
    c = club(row(2010, 'ts'), row(2012, 'po', po=(2, 3)), row(2014, 'po', po=(2, 3)))
    assert one(c, 'furthest').endswith(', in {s:2012} and {s:2014}, one win short of the Final Four both times.')


def test_furthest_only_without_a_final_four():
    assert not texts(club(row(2010, 'po'), row(2012, 'ff')), 'furthest')


def test_one_season_club():
    assert texts(club(row(2009, w=2, l=8), scorer=('P1', 119, 10, 2009, 2009))) == [
        '@ played in the EuroLeague in {s:2009}, going 2-8 and out in the regular season.',
        '{p:P1} led the team with 119 points in 10 games.']
    assert '9-11 and reaching the Top 16.' in one(club(row(2007, 'ts', w=9, l=11)), 'furthest')


def test_a_former_club_that_never_got_past_the_regular_season():
    c = club(row(2008, w=2, l=8), row(2011, w=3, l=7))
    assert one(c, 'furthest') == ('@ played in the EuroLeague in {s:2008} and {s:2011} without getting past the regular '
                                  'season, winning 5 of 20 games.')
    # the stopped season is a season like the others: it counts
    c = club(row(2009, w=3, l=7), row(2019, 'stopped', w=10, l=18), *(row(s, w=10, l=20) for s in (2020, 2021)))
    assert one(c, 'furthest') == ('@ played four EuroLeague seasons since 2000-01 without getting past the regular season, '
                                  'winning 33 of 98 games.')


def test_the_best_record_of_an_active_club_that_never_got_past_the_regular_season():
    full = [row(s, w=s - 2010, l=20) for s in (2018, 2020, 2021)]
    now = row(NOW, 'playing', w=30, l=1)
    start = 'Since 2000-01 @ has not gone past the regular season; its best record '
    # what is compared: every earlier season, the stopped one included, not the one in progress
    c = club(*full, row(2019, 'stopped', w=1, l=20), now, active=True)
    assert one(c, 'furthest') == start + 'before this season is 11-20, in {s:2021}.'
    c = club(*full, row(2019, 'stopped', w=15, l=13), now, active=True)
    assert one(c, 'furthest') == start + 'before this season is 15-13, in {s:2019} (stopped early).'
    c = club(*full, row(NOW, w=20, l=18), active=True, finals={NOW: final('BBB', 'CCC')})
    assert one(c, 'furthest') == start + 'in that time is 20-18, in {s:2026}.'


def test_a_club_whose_one_earlier_season_was_stopped():
    c = club(row(2019, 'stopped', w=8, l=20), row(NOW, 'playing'), active=True)
    assert one(c, 'furthest') == '@ went 8-20 in {s:2019} before the season was stopped.'
    assert one(club(row(2019, 'stopped', w=8, l=20)), 'furthest') == (
        '@ played in the EuroLeague in {s:2019}, going 8-20 before the season was stopped.')


def test_play_in_is_further_than_the_top_16():
    assert 'the play-in, in {s:2023}' in one(club(row(2012, 'ts'), row(2014, 'ts'), row(2023, 'pi')), 'furthest')


def test_missing_the_playoffs_since_the_top_16_is_gone():
    said = {s: one(club(row(s), row(NOW, 'playing'), active=True), 'furthest') for s in (2015, 2016)}
    assert said[2015].endswith('and went out in the regular season.') and said[2016].endswith('and missed the playoffs.')


def test_a_season_in_progress_is_not_how_far_a_club_got():
    c = club(row(NOW, 'playing', w=3, l=9), active=True)
    assert [f['kind'] for f in club_story.story(c)] == ['scorer', 'now']
    c = club(row(2025, w=19, l=19), row(NOW, 'playing', w=3, l=9), active=True)
    assert one(c, 'furthest') == '@ went 19-19 in {s:2025} and missed the playoffs.'
    c = club(row(2025), row(NOW, 'playing', reached='po'), active=True)
    assert one(c, 'furthest') == 'The furthest @ has gone since 2000-01 is the playoffs, in {s:2026}.'


# ── 5. playoff runs ──

def test_playoff_run():
    c = club(row(2009), *(row(s, 'po') for s in range(2010, 2014)), row(2014))
    assert one(c, 'run') == '@ reached the playoffs four seasons in a row, from {s:2010} to {s:2013}.'
    assert not texts(club(*(row(s, 'po') for s in range(2010, 2013)), row(2014, 'po')), 'run')


def test_the_stopped_season_neither_breaks_nor_adds():
    c = club(*(row(s, 'po') for s in (2016, 2017, 2018, 2020)), row(2019, 'stopped'), row(2021))
    assert one(c, 'run') == ('@ reached the playoffs four seasons in a row, from {s:2016} to {s:2020}, not counting '
                             '{s:2019}, which was stopped before the playoffs.')
    c = club(*(row(s, 'po') for s in (2015, 2016, 2017, 2018)), row(2019, 'stopped'), row(2020))
    assert one(c, 'run').endswith('from {s:2015} to {s:2018}.')
    assert not texts(club(*(row(s, 'po') for s in (2017, 2018, 2020)), row(2019, 'stopped')), 'run')


def test_an_expelled_or_missed_season_breaks_a_run():
    assert not texts(club(*(row(s, 'po') for s in (2018, 2020, 2022, 2023)), row(2021, 'expelled')), 'run')
    assert not texts(club(*(row(s, 'po') for s in (2010, 2011, 2013, 2014))), 'run')


def test_two_equal_runs():
    c = club(*(row(s, 'po') for s in (2008, 2009, 2010, 2011, 2013, 2014, 2015, 2016)))
    assert one(c, 'run') == ('@ reached the playoffs four seasons in a row twice, from {s:2008} to {s:2011} and from {s:2013} '
                             'to {s:2016}.')


def test_the_season_in_progress_in_a_run():
    before = [row(s, 'po') for s in range(2022, 2026)]
    assert one(club(*before, row(NOW, 'playing'), active=True), 'run').endswith('four seasons in a row, from {s:2022} to {s:2025}.')
    assert 'five seasons in a row' in one(
        club(row(2010, 'ff'), *before, row(NOW, 'playing', reached='po'), active=True), 'run')


def test_a_run_that_goes_on_is_told_without_its_end_when_that_season_is_used_up():
    fin = {2024: final('AAA', 'BBB'), NOW: final('BBB', 'AAA')}
    run = [row(s, 'po') for s in (2017, 2018, 2020, 2021, 2022, 2023, 2025)] + [row(2024, 'title', rank=1), row(NOW, 'final')]
    c = club(*run, row(2019, 'stopped'), active=True, finals=fin)
    assert one(c, 'run') == ('@ has reached the playoffs nine seasons in a row, not counting {s:2019}, which was stopped '
                             'before the playoffs.')
    # a run that is over cannot be told without its seasons
    over = club(*(row(s, 'po') for s in (2011, 2012, 2013, 2014)), row(2015), active=True)
    going_on = club(*(row(s, 'po') for s in (2011, 2012, 2013, 2014)), active=True)
    assert [next(club_story._playoff_run(x))['instead'] is None for x in (over, going_on)] == [True, False]


# ── 6. absence and return ──

def test_return():
    c = club(row(2008), row(2014), row(2016))
    assert one(c, 'return') == '@ returned to the EuroLeague in {s:2014} after five seasons away.'
    c = club(row(2012), row(2013), row(2022, 'po'))
    assert one(c, 'return') == '@ returned to the EuroLeague in {s:2022} after eight seasons away and went straight to the playoffs.'
    assert not texts(club(row(2008), row(2010), row(2011)), 'return')


def test_one_season_away_is_no_absence():
    assert not texts(club(row(2008), row(2009), row(2011)), 'return')
    assert one(club(row(2008), row(2009), row(2012)), 'return').endswith('in {s:2012} after two seasons away.')


def test_no_return_when_both_seasons_are_already_listed():
    assert not texts(club(row(2008), row(2014)), 'return')
    c = club(row(2012), row(NOW, 'playing'), active=True)
    assert one(c, 'return') == '@ returned to the EuroLeague in {s:2026} after 13 seasons away.'


# ── 7. rise and fall ──

def test_rise():
    c = club(row(2010, 'ff'), row(2017, w=7, l=23, rating=-6), row(2018, 'po', w=20, l=14, rating=3), row(2019, 'stopped', rating=20))
    assert one(c, 'swing') == '@ went from 7-23 in {s:2017} to 20-14 and the playoffs a year later.'


def test_fall():
    c = club(row(2010, 'ff'), row(2016, 'po', w=20, l=14, rating=5), row(2017, w=7, l=23, rating=-6))
    assert one(c, 'swing') == '@ went from the playoffs in {s:2016} to 7-23 and no playoffs a year later.'


GOOD, BAD = {'w': 20, 'l': 10, 'rating': 6}, {'w': 8, 'l': 22, 'rating': -6}


@pytest.mark.parametrize('a, b', [
    (row(2017, **BAD), row(2018, **GOOD)),                                      # same finish
    (row(2017, w=8, l=22, rating=0), row(2018, 'po', w=20, l=10, rating=3)),    # small
    (row(2016, **BAD), row(2018, 'po', **GOOD)),                                # not in a row
    (row(2017, 'po', **BAD), row(2018, **GOOD)),                                # better team, worse finish
    (row(2008, w=4, l=10, rating=-9), row(2009, 'ts', w=3, l=13, rating=-3)),   # better rating, worse record
    (row(2016, 'po', w=20, l=10, rating=3), row(2017, w=8, l=22, rating=-4)),   # a fall has to be a big one
    (row(2010, 'final', **GOOD), row(2011, 'po', **BAD)),                       # still in the playoffs
    (row(2010, 'ts', **GOOD), row(2011, **BAD)),                                # had not been in the playoffs
    (row(2018, 'po', **GOOD), row(2019, 'stopped', **BAD)),
    (row(2020, 'po', **GOOD), row(2021, 'expelled')),
    (row(2025, 'po', **GOOD), row(NOW, 'playing', **BAD)),
])
def test_no_swing(a, b):
    assert not texts(club(a, b, active=True), 'swing')


def test_a_rise_to_the_season_of_another_sentence_joins_it():
    before = row(2022, w=11, l=23, rating=-3)
    up = {'w': 28, 'l': 13, 'rating': 5}
    c = club(before, row(2023, 'title', rank=2, **up), finals={2023: final('AAA', 'BBB', 95, 80)})
    assert texts(c, 'title') == ['@ won the title in {s:2023}, a year after going 11-23, beating {t:BBB} 95-80 in the final '
                                 'under {c:C1}.'] and not texts(c, 'swing')
    c = club(before, row(2023, 'final', **up), finals={2023: final('BBB', 'AAA')})
    assert one(c, 'final').endswith('to {t:BBB}, a year after going 11-23.') and not texts(c, 'swing')
    c = club(before, row(2023, 'ff', **up))
    assert one(c, 'ff').endswith('in {s:2023} under {c:C1}, a year after going 11-23.') and not texts(c, 'swing')


def test_no_rise_to_a_season_another_sentence_already_names():
    low, up = {'w': 3, 'l': 7, 'rating': -5}, {'w': 8, 'l': 2, 'rating': 5}
    for finish in ('final', 'ff', 'po'):
        c = club(row(2008, finish), row(2011, **low), row(2012, finish, **up),
                 finals={s: final('BBB', 'AAA') for s in (2008, 2012)} if finish == 'final' else {})
        assert not texts(c, 'swing'), finish


def test_a_risen_champion_with_a_low_rank():
    c = club(row(2022, w=11, l=23, rating=-3), row(2023, 'title', w=28, l=13, rating=5, rank=4))
    assert one(c, 'title') == ('@ won the title in {s:2023} with only the 4th-best rating in the league, a year after going '
                               '11-23, under {c:C1}.')


def test_how_big_a_swing_has_to_be():
    low, up = {'w': 3, 'l': 7}, {'w': 8, 'l': 2}
    for change, told in ((4.9, False), (5.0, True)):
        c = club(row(2010, 'ff'), row(2016, rating=0, **low), row(2017, 'po', rating=change, **up))
        assert bool(texts(c, 'swing')) == told, change
    for change, told in ((-7.9, False), (-8.0, True)):
        c = club(row(2010, 'ff'), row(2016, 'po', rating=0, **up), row(2017, rating=change, **low))
        assert bool(texts(c, 'swing')) == told, change


def test_the_biggest_swing_is_told():
    low, up = {'w': 3, 'l': 7}, {'w': 8, 'l': 2}
    c = club(row(2010, 'ff'), row(2012, rating=0, **low), row(2013, 'po', rating=9, **up),
             row(2016, rating=0, **low), row(2017, 'po', rating=6, **up))
    assert one(c, 'swing').startswith('@ went from 3-7 in {s:2012} ')


def test_order_within_a_season():
    c = club(row(2010, 'po'), row(2012), row(2021, 'expelled'))
    assert [f['kind'] for f in club_story.story(c)] == ['furthest', 'return', 'expelled', 'scorer']


# ── 8. and 9. the stopped season, the expulsion ──

def test_top_of_the_table_when_the_season_stopped():
    c = club(row(2019, 'stopped', w=24, l=4, place=1))
    assert one(c, 'stopped') == '@ was top of the table at 24-4 when the {s:2019} season was stopped, with no playoffs and no champion.'
    assert '@ was 3rd in the table at 5-5 when' in one(club(row(2019, 'stopped', place=3)), 'stopped')
    assert not texts(club(row(2019, 'stopped', place=4)), 'stopped')
    assert not texts(club(row(2019, 'stopped', place=None)), 'stopped') and not texts(club(row(2018, place=1)), 'stopped')


def test_expulsion():
    c = club(row(2020, 'po'), row(2021, 'expelled', w=14, l=10))
    assert one(c, 'expelled') == 'The league expelled @ during {s:2021} and annulled its results, which stood at 14-10.'
    assert not texts(club(row(2021)), 'expelled')


# ── 10. leading scorer ──

def test_leading_scorer():
    c = club(row(2010), row(2012), scorer=('P1', 3538, 281, 2010, 2020))
    assert one(c, 'scorer') == '{p:P1} scored more points for @ than anyone else since 2000-01: 3,538 in 281 games.'
    c = club(row(2010), row(NOW, 'playing'), active=True, scorer=('P1', 3538, 281, 2010, NOW))
    assert one(c, 'scorer').startswith('{p:P1} has scored more points')
    assert not texts(club(row(2010), row(2012, 'po'), row(2015), scorer=None), 'scorer')


def tied(c, *players):
    """The club with these (code, games, last season) level on 745 points at the top."""
    c['leaders']['pts'] = [{'code': p, 'name': 'X, Y', 'v': 745, 'gp': gp, 'f': 2010, 'l': l} for p, gp, l in players] + [
        {'code': 'P9', 'name': 'X, Y', 'v': 9, 'gp': 9, 'f': 2010, 'l': 2010}]
    return c


def test_two_players_level_at_the_top():
    two = ('P1', 50, NOW), ('P2', 54, NOW)
    c = tied(club(row(2010), row(NOW, 'playing'), active=True), *two)
    assert one(c, 'scorer') == '{p:P1} and {p:P2} have each scored 745 points for @, more than anyone else since 2000-01.'
    c = tied(club(row(2010), row(NOW, 'playing'), active=True), two[0], ('P2', 54, 2012))
    assert one(c, 'scorer').startswith('{p:P1} and {p:P2} each scored 745 points')
    assert one(tied(club(row(2009)), *two), 'scorer') == '{p:P1} and {p:P2} led the team with 745 points each.'
    c = tied(club(row(NOW, 'playing'), active=True), *two)
    assert one(c, 'scorer') == '{p:P1} and {p:P2} lead the team with 745 points each.'


def test_no_sentence_with_three_players_level_at_the_top():
    c = tied(club(row(2010, 'po'), row(2012)), ('P1', 50, 2012), ('P2', 54, 2012), ('P3', 60, 2012))
    c['rows'].append(row(2007, 'expelled'))
    assert club_story.story(c) and not texts(c, 'scorer')


def test_singular():
    c = club(row(NOW, 'playing', w=1, l=0), active=True, scorer=('P1', 1, 1, NOW, NOW))
    assert one(c, 'scorer') == '{p:P1} leads the team with 1 point in 1 game.'
    assert 'winning 1 of 20 games' in one(club(row(2014, w=1, l=9), row(2015, w=0, l=10)), 'furthest')


# ── 11. this season ──

def test_this_season_so_far():
    c = club(row(2010, 'po'), row(NOW, 'playing', w=14, l=4, rank=1), active=True)
    assert texts(c)[-1] == '@ is 14-4 so far in {s:2026}, 1st in the league by rating.'
    c = club(row(2010, 'po'), row(NOW, 'playing', w=25, l=14, rank=2, reached='po'), active=True)
    assert texts(c)[-1] == '@ is 25-14 so far in {s:2026} and in the playoffs, 2nd in the league by rating.'
    assert not texts(club(row(2010, 'po'), row(2012)), 'now')


@pytest.mark.parametrize('finish, said', [
    ('rs', 'and missed the playoffs'), ('pi', 'and lost in the play-in'), ('po', 'and lost in the playoffs'),
    ('ff', 'and lost its Final Four semifinal')])
def test_a_team_eliminated_from_the_open_season(finish, said):
    c = club(row(2010, 'po'), row(NOW, finish, w=15, l=23, rank=13), active=True)
    assert texts(c)[-1] == f'@ went 15-23 in {{s:2026}} {said}, 13th in the league by rating.'


def test_no_rank_after_a_few_games():
    for w, told in ((4, False), (5, True)):
        c = club(row(2010, 'po'), row(NOW, 'playing', w=w, l=0, rank=1), active=True)
        assert texts(c)[-1] == f'@ is {w}-0 so far in {{s:2026}}' + (', 1st in the league by rating.' if told else '.')


def test_the_current_season_after_its_final():
    c = club(row(2010, 'po'), row(NOW, 'title', w=30, l=12, rank=1), active=True, finals={NOW: final('AAA', 'BBB')})
    assert [f['kind'] for f in club_story.story(c)] == ['title', 'scorer', 'now']
    assert texts(c)[-1] == '@ went 30-12 in {s:2026}, 1st in the league by rating.'


@pytest.mark.parametrize('finish', ['rs', 'pi', 'po', 'ff'])
@pytest.mark.parametrize('champion', [False, True])
def test_the_first_season_of_a_club_once_it_is_over(finish, champion):
    c = club(row(NOW, finish), active=True, finals={NOW: final('BBB', 'CCC')} if champion else {})
    assert [f['kind'] for f in club_story.story(c)] == ['scorer', 'now']
    assert one(c, 'scorer') == '{p:P1} led the team with 1,200 points in 90 games.'


def test_before_the_first_game_of_a_season():
    assert not texts(club(row(2024, 'po'), row(2025), active=True), 'now')


# ── selection ──

def rich():
    """A club with more to tell than fits."""
    titles = (2008, 2010, 2016)
    fin = {**{s: final('AAA', 'BBB') for s in titles}, 2012: final('BBB', 'AAA')}
    return club(*(row(s, 'title', rank=4) for s in titles), row(2012, 'final'), *(row(s, 'po') for s in (2009, 2011, 2013, 2014)),
                row(2015, 'ff'), row(2017, rating=-9), row(2018, 'po', rating=9), row(2019, 'stopped', place=1),
                row(NOW, 'playing'), finals=fin, active=True)


def test_at_most_seven_in_time_order_with_this_season_last():
    facts = club_story.story(rich())
    kinds = [f['kind'] for f in facts]
    assert len(facts) == 7 and kinds[-2:] == ['scorer', 'now'] and kinds.count('title') == 3
    seasons = [f['season'] for f in facts if f['season'] is not None]
    assert seasons == sorted(seasons) and set(facts[0]) == {'kind', 'season', 'text'}


def test_a_season_is_in_at_most_two_sentences():
    said = [s for f in club_story.story(rich()) for s in set(re.findall(r'\{s:(\d+)\}', f['text']))]
    assert max(said.count(s) for s in said) <= 2
    # the Final Fours, the playoff run and the return would all be about 2012: the weakest is left out
    c = club(row(2008), row(2012, 'ff'), *(row(s, 'po') for s in (2013, 2014, 2015)), row(2016, 'ff'))
    assert [f['kind'] for f in club_story.story(c)] == ['ff', 'run', 'scorer']


def test_the_name_and_the_club_take_turns():
    said = [m[0] for f in club_story.story(rich()) for m in [re.findall(r'\{t:AAA\}|[Tt]he club', f['text'])] if m]
    assert len(said) == 7 and said[::2] == ['{t:AAA}'] * 4 and '{t:AAA}' not in said[1::2]


def test_nothing_under_two_facts():
    assert club_story.story(club(row(2009), scorer=None)) == []
    assert club_story.story(club(row(NOW, 'playing'), scorer=None, active=True)) == []
    assert club_story.story(club(scorer=None)) == []


def test_the_scorer_comes_before_any_playoff_run():
    titles = (2008, 2010, 2012, 2014)
    c = club(*(row(s, 'title' if s in titles else 'po', rank=1) for s in range(2008, NOW) if s != 2019), row(2019, 'stopped'),
             row(NOW, 'playing'), active=True, finals={s: final('AAA', 'BBB') for s in titles})
    assert [f['kind'] for f in club_story.story(c)] == ['title'] * 4 + ['run', 'scorer', 'now']
    c = club(*c['rows'], row(2007, 'title', rank=1), active=True, finals={s: final('AAA', 'BBB') for s in (2007, *titles)})
    c['rows'] = [{**r, 'finish': 'title', 'reached': 'title'} if r['season'] == 2016 else r for r in c['rows']]
    kinds = [f['kind'] for f in club_story.story(c)]
    assert kinds.count('title') == 5 and kinds[-2:] == ['scorer', 'now'] and 'run' not in kinds


def test_what_is_kept_of_a_long_history():
    # expulsion, Final Fours in total, scorer; a run of nine is left out
    titles = (2008, 2010, 2012)
    c = club(*(row(s, 'title', rank=1) for s in titles), row(2009), row(2011), *(row(s, 'ff') for s in range(2013, 2019)),
             row(2019, 'stopped', place=1), row(2020, 'final'), row(2021, 'expelled'),
             finals={**{s: final('AAA', 'BBB') for s in titles}, 2020: final('BBB', 'AAA')})
    assert [f['kind'] for f in club_story.story(c)] == ['title'] * 3 + ['final', 'ff', 'expelled', 'scorer']
    assert '@ reached ten Final Fours since 2000-01' in one(c, 'ff')


def test_going_from_a_bad_season_counts_as_a_mention_of_it():
    low, up = {'w': 3, 'l': 7, 'rating': -5}, {'w': 8, 'l': 2, 'rating': 5}
    c = club(row(2008), row(2011, **low), row(2012, 'title', rank=1, **up), finals={2012: final('AAA', 'BBB')})
    title = next(club_story._titles(c))
    assert title['about'] == {2011, 2012} and 'a year after going 3-7' in title['text']


# ── 2000-01 had no Final Four ──

def series_final(winner, loser):
    return {'winner': winner, 'loser': loser, 'score': [3, 2], 'best_of': 5}


def test_a_final_series_is_told_as_one():
    c = club(row(2000, 'title', rank=1), finals={2000: series_final('AAA', 'BBB')})
    assert one(c, 'title') == '@ won the title in {s:2000}, beating {t:BBB} 3-2 in the final series under {c:C1}.'
    c = club(row(2000, 'final', rank=1), row(2012), finals={2000: series_final('BBB', 'AAA')})
    assert one(c, 'final') == '@ reached the final in {s:2000} under {c:C1}, losing the final series 3-2 to {t:BBB}.'
    c = club(row(2000, 'title', rank=1), row(2001, 'title', rank=1),
             finals={2000: series_final('AAA', 'BBB'), 2001: final('AAA', 'CCC', 80, 70)})
    assert one(c, 'title') == ('@ won back-to-back titles under {c:C1}, beating {t:BBB} 3-2 in the {s:2000} final series and '
                               '{t:CCC} 80-70 in the {s:2001} final.')


def test_the_only_time_among_the_last_four_was_2000():
    c = club(row(2000, 'ff'), row(2012))
    assert one(c, 'ff') == '@ reached the semifinals in {s:2000} under {c:C1}.'


def test_the_last_four_with_2000_among_them():
    c = club(row(2000, 'ff'), *(row(s, 'ff') for s in (2012, 2014, 2016, 2018, 2021)), active=True)
    assert one(c, 'ff') == '@ has been among the last four six times since 2000-01.'
    finals = {2009: final('BBB', 'AAA'), 2010: final('BBB', 'AAA')}
    c = club(row(2000, 'ff'), row(2009, 'final'), row(2010, 'final'), *(row(s, 'ff') for s in (2012, 2014, 2016, 2018)),
             finals=finals)
    assert one(c, 'ff') == '@ was among the last four seven times since 2000-01, reaching the final in two of them.'
    c = club(row(2000, 'ff'), row(2003, 'ff'))
    assert one(c, 'ff') == '@ was among the last four in {s:2000} and {s:2003}.'


def test_a_quarterfinal_exit_of_2000_is_not_one_win_short():
    # the playoff record of that season also holds the round of 16
    c = club(row(2000, 'po', po=(3, 4)), row(2004, 'po', po=(1, 2)), row(2012), active=False)
    assert one(c, 'furthest') == ('The furthest @ went since 2000-01 was the playoffs, in {s:2000} and {s:2004}, and in '
                                  '{s:2004} it was one win short of the Final Four.')
    c = club(row(2000, 'po', po=(2, 3)), row(2012))
    assert 'Final Four' not in one(c, 'furthest')


def test_the_second_stage_of_2000_was_the_round_of_16():
    c = club(row(2000, 'ts'), row(2012), active=False)
    assert one(c, 'furthest') == 'The furthest @ went since 2000-01 was the round of 16, in {s:2000}.'
    c = club(row(2000, 'ts'), row(2002, 'ts'), row(2012))
    assert one(c, 'furthest') == 'The furthest @ went since 2000-01 was the last 16, in {s:2000} and {s:2002}.'
    c = club(row(2000, 'ts'), active=False)
    assert one(c, 'furthest').endswith('going 5-5 and reaching the round of 16.')


def test_the_playoffs_of_2000_alone_were_the_quarterfinals():
    c = club(row(2000, 'po'), row(2012), active=False)
    assert one(c, 'furthest') == 'The furthest @ went since 2000-01 was the quarterfinals, in {s:2000}.'
    c = club(row(2000, 'po'), active=False)
    assert one(c, 'furthest').endswith('going 5-5 and reaching the quarterfinals.')
    c = club(row(2000, 'po'), row(2004, 'po'), row(2012))       # several seasons keep the later name
    assert one(c, 'furthest') == 'The furthest @ went since 2000-01 was the playoffs, in {s:2000} and {s:2004}.'


# ── the real clubs ──

@pytest.fixture(scope='module')
def stories(real):  # noqa: F811
    pg, tg, by_team = real
    with open(os.path.join(ROOT, 'docs', 'data', 'series', 'index.json'), encoding='utf-8') as f:
        finals = {s['season']: {'winner': s['champion'], 'loser': s['runner_up'], 'score': s['score'], 'best_of': s.get('best_of')}
                  for s in json.load(f)['seasons'] if s.get('champion')}
    names = coaches.coach_names(CACHE)
    return {t: club_story.story({
        'code': t, 'rows': rows, 'leaders': clubs.leaders(pg, t), 'finals': finals, 'current': CURRENT_SEASON,
        'active': rows[0]['season'] == CURRENT_SEASON, 'names': names}) for t, rows in by_team.items()}


def test_every_real_story_is_clean(real, stories):  # noqa: F811
    for t, facts in stories.items():
        # titles and this season's sentence alone can go past seven
        assert len(facts) >= 2 and (len(facts) <= 7 or {f['kind'] for f in facts} <= {'title', 'now'}), t
        said = []
        for f in facts:
            text = f['text']
            assert not re.search(r'None|nan|  |@| ,|\.\.|,\.', text), (t, text)
            assert text[0] in '{TS' and text.endswith('.') and text.count('.') == 1, (t, text)
            assert not re.search(r'\b(he|she|his|her)\b', text), (t, text)
            assert not re.sub(r'\{t:[A-Z]{3}\}|\{[pc]:\w+\}|\{s:\d{4}\}', '', text).count('{'), (t, text)
            said += set(re.findall(r'\{s:(\d+)\}', text))
            if re.search(r'\b(only Final Four|anyone else|furthest|Final Fours|gone past|among the last four \w+ times)\b', text):
                assert f'since {season_label(FIRST_FIBA_SEASON)}' in text.lower(), (t, text)
        played = {str(r['season']) for r in real[2][t]}
        assert set(said) <= played and all(said.count(s) <= 2 for s in said), t


def test_every_published_title_is_told():
    # the published files, not `real`: they also count the titles of FIBA's seasons
    folder = os.path.join(ROOT, 'docs', 'data', 'clubs')
    codes = [name[:-5] for name in os.listdir(folder) if name.endswith('.json') and name != 'index.json']
    assert codes
    for t in codes:
        with open(os.path.join(folder, f'{t}.json'), encoding='utf-8') as f:
            club_file = json.load(f)
        told = {int(s) for x in club_file['story'] if x['kind'] == 'title' for s in re.findall(r'\{s:(\d+)\}', x['text'])}
        assert told == {r['season'] for r in club_file['seasons'] if r['finish'] == 'title'}, t


def test_titles_are_told_past_the_most_sentences():
    seasons = [2001, 2003, 2005, 2007, 2009, 2011, 2013]
    facts = club_story.story(club(*[row(s, 'title') for s in seasons], row(NOW, 'playing'), active=True))
    assert [f['season'] for f in facts if f['kind'] == 'title'] == seasons
    assert [f['kind'] for f in facts] == ['title'] * 7 + ['now']


def test_real_expulsions_and_this_season(real, stories):  # noqa: F811
    assert {t for t, fs in stories.items() if any(f['kind'] == 'expelled' for f in fs)} == {'CSK', 'UNK', 'DYR'}
    for t, rows in real[2].items():
        assert (stories[t][-1]['kind'] == 'now') == (rows[0]['season'] == CURRENT_SEASON), t
        assert not any(f['kind'] == 'now' for f in stories[t][:-1]), t


def test_a_known_story(stories):
    title = next(f for f in stories['OLY'] if f['season'] == 2012 and f['kind'] == 'title')
    assert '62-61 in the {s:2011} final' in title['text'] and '100-88 in the {s:2012} final' in title['text']
    assert '6th- and 5th-best ratings' in title['text'] and COMPLETED_SEASONS[0] == 2007


# ── A season in the SuproLeague ──

def supro(season, finish='rs', **more):
    return {**row(season, finish, **more), 'comp': 'S'}


def test_a_supro_title_is_named():
    c = club(supro(2000, 'title', rank=1), finals={2000: final('AAA', 'BBB')})
    assert 'title in the {s:2000} SuproLeague, beating {t:BBB} 80-70 in the final' in club_story.story(
        {**c, 'leaders': {'pts': [{'code': 'P1', 'v': 10, 'gp': 2, 'l': 2000}]}})[0]['text']


def test_titles_in_a_row_name_the_supro_one():
    c = club(supro(2000, 'title'), row(2001, 'title'), finals={2000: final('AAA', 'BBB'), 2001: final('AAA', 'CCC')})
    text = one(c, 'title')
    assert 'in the {s:2000} SuproLeague final' in text and 'in the {s:2001} final' in text


def test_a_supro_round_of_16_is_not_a_top_16():
    c = club(supro(2000, 'ts'), row(2008))
    assert one(c, 'furthest') == 'The furthest @ went since 2000-01 was the round of 16, in the {s:2000} SuproLeague.'
    c = club(supro(2000, 'ts'), row(2008, 'ts'))
    assert 'was the last 16, in the {s:2000} SuproLeague and {s:2008}.' in one(c, 'furthest')


def test_a_supro_final_four_is_a_final_four():
    c = club(supro(2000, 'ff'), row(2008, 'ff'), row(2009))
    assert one(c, 'ff') == '@ reached the Final Four in the {s:2000} SuproLeague and {s:2008}.'


def test_a_club_that_only_played_the_supro_league_was_not_in_the_euroleague():
    c = club(supro(2000, w=3, l=15))
    text = one(c, 'furthest')
    assert text == '@ played in the {s:2000} SuproLeague, going 3-15 and out in the regular season.'


def test_regular_seasons_in_both_competitions():
    c = club(supro(2000, w=3, l=15), row(2001))
    assert one(c, 'furthest') == ('@ played in the {s:2000} SuproLeague and the {s:2001} EuroLeague without getting '
                                  'past the regular season, winning 8 of 28 games.')


def test_no_return_to_the_euroleague_after_the_supro_league_alone():
    c = club(supro(2000), row(2005), row(2006))
    assert texts(c, 'return') == []


def test_a_low_rank_of_a_supro_champion_is_in_the_supro_league():
    c = club(supro(2000, 'title', rank=5), row(2009), finals={2000: final('AAA', 'BBB')})
    assert 'with only the 5th-best rating in the SuproLeague,' in one(c, 'title')
    c = club(supro(2000, 'title', rank=5), row(2001, 'title', rank=7))
    assert ('the first with only the 5th-best rating in the SuproLeague and the second with only the 7th-best rating '
            'in the league.') in one(c, 'title')
    c = club(supro(2000, 'title', rank=1), row(2001, 'title', rank=7))
    assert 'the second with only the 7th-best rating in the league.' in one(c, 'title')


@pytest.mark.parametrize('first, second', [
    ({'finish': 'rs', 'w': 3, 'l': 15, 'rating': -8.0}, {'finish': 'po', 'w': 15, 'l': 8, 'rating': 4.0}),
    ({'finish': 'po', 'w': 15, 'l': 8, 'rating': 6.0}, {'finish': 'rs', 'w': 3, 'l': 15, 'rating': -8.0})])
def test_no_swing_between_the_ratings_of_two_competitions(first, second):
    after = row(2001, **second)
    other = row(2008, 'ff')       # keeps the sentence about the furthest stage, which names the season, away
    assert texts(club(row(2000, **first), after, other), 'swing')      # one competition: told
    c = club(supro(2000, **first), after, other)
    assert texts(c, 'swing') == [] and 'a year after' not in ' '.join(texts(c))


def test_the_next_longest_absence_when_the_longest_follows_the_supro_league_alone():
    c = club(supro(2000), row(2010), row(2015))
    assert one(c, 'return') == '@ returned to the EuroLeague in {s:2015} after four seasons away.'
