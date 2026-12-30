import json
import os
from collections import Counter

import numpy as np
import pandas as pd
import pytest

import club_history
import clubs
import coach_pages as cp
import coaches
import player_games
from season_config import BOX_SEASONS, COMPLETED_BOX_SEASONS, COMPLETED_SEASONS, CURRENT_SEASON, FIBA_SEASONS

ROOT = os.path.join(os.path.dirname(__file__), '..')
CACHE = os.path.join(ROOT, 'data_cache')


def games(rows, season=2012):
    """Team-games as `coach_pages.team_games` + `add_coaches` return them, from
    (home, away, home margin[, phase[, home coach, away coach]])."""
    out = []
    for i, r in enumerate(rows, 1):
        home, away, m = r[:3]
        phase, ch, ca = tuple(r[3:]) + ('RS', None, None)[len(r) - 3:]
        for t, o, mm, c, oc, h in ((home, away, m, ch, ca, True), (away, home, -m, ca, ch, False)):
            out.append({'season': season, 'gamecode': i, 'date': f'{season}-10-{i:02d}', 'phase': phase, 'team': t,
                        'opp': o, 'home': h, 'won': mm > 0, 'margin': float(mm), 'coach': c, 'opp_coach': oc})
    tg = pd.DataFrame(out)
    tg['stage'] = cp._stages(tg)
    return tg


def join(*parts):
    return pd.concat(parts, ignore_index=True)


def rows(tg, standings=None, current=None, playing=()):
    return clubs.season_rows(tg, standings or {}, current, playing)


def row(season, finish, rating=1.0, w=1, l=0, po=(0, 0), reached=None):
    reached = reached or {'stopped': 'rs', 'playing': 'rs', 'expelled': None}.get(finish, finish)
    return {'season': season, 'finish': finish, 'reached': reached, 'rating': rating, 'gp': w + l, 'w': w, 'l': l, 'po': list(po)}


# ── voided games ──

def test_is_void_needs_the_season_and_either_side():
    assert clubs.VOID == {2021: {'CSK', 'UNK', 'DYR'}} and clubs.PENALTIES == {(2022, 'PAN'): 2}
    assert clubs.is_void(2021, 'CSK', 'BAR') and clubs.is_void(2021, 'BAR', 'UNK')
    assert not clubs.is_void(2021, 'BAR', 'MAD') and not clubs.is_void(2020, 'CSK', 'BAR')


def test_counted_drops_voided_games_only():
    tg = join(games([('BAR', 'CSK', 5), ('BAR', 'MAD', 5)], 2021), games([('BAR', 'CSK', 5)], 2020))
    assert list(clubs.counted(tg)['season']) == [2021, 2021, 2020, 2020]
    assert set(clubs.counted(tg)[lambda d: d['season'] == 2021]['team']) == {'BAR', 'MAD'}


# ── ratings ──

def test_equal_teams_with_a_home_edge_all_rate_zero():
    teams = 'AAA', 'BBB', 'CCC', 'DDD'
    r = clubs.ratings(games([(a, b, 4) for a in teams for b in teams if a != b]))
    assert len(r) == 4
    for v in r.values():
        assert v['rating'] == pytest.approx(0, abs=1e-9) and v['rank'] == 1 and v['teams'] == 4
    # also when one team played more at home
    r = clubs.ratings(games([('AAA', 'BBB', 4), ('AAA', 'BBB', 4), ('BBB', 'AAA', 4)]))
    assert [v['rating'] for v in r.values()] == pytest.approx([0, 0], abs=1e-9)


def test_rating_formula():
    # H = (10 + 2) / 2 = 6: A is 4 better in both games. Four team-game rows: X'X = [[4, -4], [-4, 4]], X'y = [16, -16]
    r = clubs.ratings(games([('AAA', 'BBB', 10), ('BBB', 'AAA', 2)]))
    assert r[(2012, 'AAA')] == {'rating': pytest.approx(16 / 10), 'rank': 1, 'teams': 2}
    assert r[(2012, 'BBB')] == {'rating': pytest.approx(-16 / 10), 'rank': 2, 'teams': 2}


def test_final_four_is_neutral_and_not_in_the_home_edge():
    # H = 6, so only the Final Four game counts: X'X = 8 / -8, X'y = 2 * 9. AAA is at home more often, so a home edge
    # with the Final Four game in it (6.75) would change the rating
    r = clubs.ratings(games([('AAA', 'BBB', 6), ('AAA', 'BBB', 6), ('BBB', 'AAA', 6), ('AAA', 'BBB', 9, 'FF')]))
    assert r[(2012, 'AAA')]['rating'] == pytest.approx(18 / 18)


def test_ratings_leave_voided_games_out():
    r = clubs.ratings(games([('BAR', 'CSK', -40), ('BAR', 'MAD', 5), ('MAD', 'BAR', 5)], 2021))
    assert set(r) == {(2021, 'BAR'), (2021, 'MAD')}
    assert r[(2021, 'BAR')]['rating'] == pytest.approx(0, abs=1e-9) and r[(2021, 'BAR')]['teams'] == 2


# ── season rows ──

def test_season_row():
    tg = games([('AAA', 'BBB', 10, 'RS', 'X', 'Y'), ('BBB', 'AAA', 4, 'RS', 'Y', 'X'), ('AAA', 'BBB', 1, 'PI', 'Z', 'Y'),
                ('AAA', 'BBB', 5, 'PO', 'Z', 'Y'), ('BBB', 'AAA', 1, 'FF', 'Y', None)])
    table = {'2012': {'RS': [{'group': 'Group A', 'pos': 3, 'code': 'AAA', 'w': 1, 'l': 1}],
                      'TS': [{'group': 'Group E', 'pos': 1, 'code': 'AAA', 'w': 0, 'l': 0}]}}
    out = rows(tg, table)
    a = out['AAA'][0]
    assert list(a) == ['season', 'gp', 'w', 'l', 'margin', 'home', 'away', 'po', 'finish', 'reached', 'rating', 'rank',
                       'teams', 'place', 'group', 'coaches', 'penalty']
    assert (a['season'], a['gp'], a['w'], a['l'], a['margin']) == (2012, 5, 3, 2, 2.2)
    assert (a['home'], a['away'], a['po']) == ([3, 0], [0, 1], [1, 1])      # the Final Four is neither home nor away
    assert (a['finish'], a['rank'], a['teams'], a['place'], a['group']) == ('ff', 1, 2, 3, 'Group A')
    assert a['rating'] == clubs.ratings(tg)[(2012, 'AAA')]['rating']
    assert a['coaches'] == [{'code': 'X', 'gp': 2, 'w': 1}, {'code': 'Z', 'gp': 2, 'w': 2}]     # in order of appearance
    assert a['penalty'] is None
    b = out['BBB'][0]
    assert b['place'] is None and b['group'] is None        # not in the table


def test_regular_records_leave_out_later_phases_other_seasons_and_annulled_games():
    tg = join(games([('BAR', 'MAD', 5), ('MAD', 'BAR', 5), ('BAR', 'MAD', 5), ('BAR', 'CSK', 5), ('BAR', 'MAD', 5, 'PI'),
                     ('BAR', 'MAD', 5, 'PO'), ('BAR', 'MAD', 5, 'FF')], 2021), games([('BAR', 'MAD', 5)], 2020))
    assert clubs.regular_records(tg, 2021) == {'BAR': [2, 1], 'MAD': [1, 2]} and clubs.regular_records(tg, 2022) == {}


def test_rows_newest_first_and_json_ready():
    tg = join(games([('AAA', 'BBB', 1)], 2012), games([('AAA', 'CCC', 1)], 2014))
    out = rows(tg)
    assert [r['season'] for r in out['AAA']] == [2014, 2012] and [r['season'] for r in out['BBB']] == [2012]
    json.dumps(out)


SEMIS = [('AAA', 'BBB', 5, 'FF'), ('CCC', 'DDD', 5, 'FF')]


def test_finish():
    tg = games([('EEE', 'FFF', 1), ('EEE', 'GGG', 1, 'TS'), ('EEE', 'HHH', 1, 'PI'), ('III', 'AAA', -1, 'PO')] + SEMIS
               + [('BBB', 'DDD', 3, 'FF'), ('AAA', 'CCC', 3, 'FF')])
    finish = {t: r[0]['finish'] for t, r in rows(tg).items()}
    assert finish == {'AAA': 'title', 'CCC': 'final', 'BBB': 'ff', 'DDD': 'ff', 'III': 'po', 'EEE': 'pi', 'HHH': 'pi',
                      'GGG': 'ts', 'FFF': 'rs'}


def test_playing_only_in_the_current_season():
    tg = join(games([('AAA', 'BBB', 1, 'PO')], 2012), games([('AAA', 'BBB', 1, 'PO')], 2013))
    out = rows(tg, current=2013, playing=['AAA'])
    assert [r['finish'] for r in out['AAA']] == ['playing', 'po'] and [r['finish'] for r in out['BBB']] == ['po', 'po']


def test_reached_is_the_furthest_stage_also_while_playing():
    tg = join(games([('AAA', 'BBB', 1), ('AAA', 'BBB', 1, 'PO'), ('AAA', 'CCC', 1, 'FF')], 2012),
              games([('AAA', 'BBB', 1), ('CSK', 'BBB', 1)], 2021), games([('AAA', 'BBB', 1)], clubs.STOPPED))
    out = rows(tg, current=2012, playing=['AAA'])
    assert [(r['season'], r['finish'], r['reached']) for r in out['AAA']] == [
        (2021, 'rs', 'rs'), (2019, 'stopped', 'rs'), (2012, 'playing', 'ff')]
    assert (out['CSK'][0]['finish'], out['CSK'][0]['reached']) == ('expelled', None)
    assert clubs.totals(out['AAA'])['ff'] == 1 and clubs.totals(out['CSK'])['ff'] == 0


def test_the_stopped_season():
    out = rows(games([('AAA', 'BBB', 5)], clubs.STOPPED))
    assert out['AAA'][0]['finish'] == out['BBB'][0]['finish'] == 'stopped' and out['AAA'][0]['rank'] == 1


def test_expelled_club_keeps_its_results_and_has_no_rank():
    table = {'2021': {'RS': [{'group': 'Regular Season', 'pos': 1, 'code': 'BAR', 'w': 1, 'l': 0},
                             {'group': 'Regular Season', 'pos': 16, 'code': 'CSK', 'w': 0, 'l': 0}]}}
    out = rows(games([('CSK', 'BAR', 9, 'RS', 'X', 'Y'), ('BAR', 'MAD', 5, 'RS', 'Y', None), ('UNK', 'CSK', 2)], 2021),
               table)
    c = out['CSK'][0]
    assert (c['gp'], c['w'], c['l'], c['finish'], c['coaches']) == (2, 1, 1, 'expelled', [{'code': 'X', 'gp': 1, 'w': 1}])
    assert [c[k] for k in ('rating', 'rank', 'teams', 'place', 'group')] == [None] * 5
    b = out['BAR'][0]
    assert (b['gp'], b['w'], b['l'], b['finish'], b['place'], b['teams']) == (1, 1, 0, 'rs', 1, 2)


def test_penalty_is_a_note():
    r = rows(games([('PAN', 'BAR', 5)], 2022))
    assert (r['PAN'][0]['penalty'], r['PAN'][0]['w'], r['BAR'][0]['penalty']) == (2, 1, None)


# ── best seasons, totals ──

def test_best_by_finish_then_rating():
    r = [row(2020, 'title', 1), row(2018, 'final', 9), row(2017, 'title', 2), row(2016, 'po', 5), row(2015, 'rs', 1.0),
         row(2014, 'pi', 3)]
    assert clubs.best(r) == [2017, 2020, 2018, 2016, 2014] and clubs.best(r, 2) == [2017, 2020]


def test_best_uses_the_unrounded_rating():
    assert clubs.best([row(2014, 'rs', 1.0001), row(2013, 'rs', 1.0002), row(2012, 'rs', 1.0)]) == [2013, 2014, 2012]


def test_best_ranks_stopped_as_regular_season_and_skips_the_rest():
    r = [row(2023, 'playing', 20), row(2021, 'expelled', None), row(2019, 'stopped', 9), row(2018, 'rs', 1),
         row(2017, 'ts', 2)]
    assert clubs.best(r) == [2017, 2019, 2018]
    assert clubs.best(r[:4]) == []          # two ranked seasons are not enough


def test_best_leaves_the_open_season_out():
    r = [row(2023, 'rs', 20), row(2020, 'rs', 3), row(2019, 'rs', 2), row(2018, 'rs', 1)]
    assert clubs.best(r) == [2023, 2020, 2019, 2018]
    assert clubs.best(r, without=2023) == [2020, 2019, 2018]
    assert clubs.best(r[:3], without=2023) == []       # only two left to rank


def test_a_season_is_open_until_the_league_has_a_champion():
    semis = games(SEMIS, 2013)
    assert clubs.open_season(semis, 2013) == 2013
    assert clubs.open_season(join(games(SEMIS + [('AAA', 'CCC', 3, 'FF')], 2012), semis), 2013) == 2013
    assert clubs.open_season(games(SEMIS + [('AAA', 'CCC', 3, 'FF')], 2013), 2013) is None
    assert clubs.open_season(semis, 2014) is None           # no games yet


def test_totals():
    r = [row(2023, 'playing', w=3, l=1, reached='ff'), row(2021, 'expelled', w=9, l=9), row(2020, 'title', w=5, l=2, po=(5, 1)),
         row(2019, 'stopped', w=1, l=1), row(2018, 'final', w=2, l=2, po=(1, 1)), row(2017, 'ff', w=2, l=2, po=(0, 2))]
    assert clubs.totals(r) == {'seasons': 6, 'gp': 21, 'w': 13, 'l': 8, 'po': [6, 4], 'ff': 4, 'finals': 2, 'titles': 1}


# ── leaders and records ──

def lines(rows_):
    """Player-games from (season, gamecode, team, opp, team pts, opp pts, player, name, pts[, more stats])."""
    out = []
    for season, gc, team, opp, tp, op, code, name, pts, *more in rows_:
        out.append({'season': season, 'gamecode': gc, 'date': f'{season}-10-{gc:02d}', 'phase': 'RS', 'team': team,
                    'opp': opp, 'home': team < opp, 'won': tp > op, 'team_pts': tp, 'opp_pts': op, 'player_id': code,
                    'player_name': name, 'minutes': 20.0, 'pts': pts,
                    **{'reb': 1, 'ast': 0, 'fg3m': 0, 'pir': pts, **(more[0] if more else {})}})
    return pd.DataFrame(out)


def test_leaders():
    pg = lines([(2020, 1, 'CSK', 'BAR', 80, 70, '001', 'ZAITCEV, A', 10), (2020, 2, 'CSK', 'MAD', 80, 70, '001', 'ZAYTSEV, A', 5),
                (2021, 1, 'CSK', 'BAR', 80, 70, '001', 'ZAYTSEV, A', 7), (2021, 1, 'CSK', 'BAR', 80, 70, '002', 'BEE, B', 30),
                (2022, 3, 'BAR', 'MAD', 80, 70, '002', 'BEE, BOB', 50)])
    out = clubs.leaders(pg, 'CSK')
    assert list(out) == ['gp', 'pts', 'reb', 'ast', 'pir']
    # voided games count for players; the latest name wins, also when it comes from a later club
    assert out['pts'] == [{'code': '002', 'name': 'BEE, BOB', 'gp': 1, 'v': 30, 'f': 2021, 'l': 2021},
                          {'code': '001', 'name': 'ZAYTSEV, A', 'gp': 3, 'v': 22, 'f': 2020, 'l': 2021}]
    assert [(r['code'], r['v']) for r in out['gp']] == [('001', 3), ('002', 1)]
    assert out['ast'] == []                 # nobody has any
    assert len(clubs.leaders(pg, 'CSK', n=1)['pts']) == 1
    json.dumps(out)


def test_leaders_span_the_games_that_have_the_figure():
    # 001 plays from 1997 to 2002; a PIR only from 2000, rebounds not in 2002
    pg = lines([(season, 1, 'CSK', 'BAR', 80, 70, '001', 'ZAY, A', 10) for season in (1997, 2000, 2001, 2002)])
    pg['pir'] = pd.array([None, 8, 9, 7], dtype='Int64')
    pg['reb'] = pd.array([3, 4, 5, None], dtype='Int64')
    out = clubs.leaders(pg, 'CSK')
    spans = {k: (rows[0]['f'], rows[0]['l']) for k, rows in out.items() if rows}
    assert spans == {'gp': (1997, 2002), 'pts': (1997, 2002), 'reb': (1997, 2001), 'pir': (2000, 2002)}
    assert out['pir'][0]['gp'] == 3


def frames(results, team='AAA', opp='BBB'):
    """(pg, tg) of `team`'s games from (season, own points, other points), alternating home and away."""
    out = []
    for i, (season, a, b) in enumerate(results, 1):
        home = i % 2 == 1
        for t, o, x, y, h in ((team, opp, a, b, home), (opp, team, b, a, not home)):
            out.append({'season': season, 'gamecode': i, 'date': f'{season}-10-{i:02d}', 'phase': 'RS', 'team': t, 'opp': o,
                        'home': h, 'won': x > y, 'team_pts': x, 'opp_pts': y, 'player_id': 'P' + t, 'player_name': t,
                        'minutes': 20.0, 'starter': True, 'pts': x, 'reb': i, 'pir': -1, **{c: 0 for c in cp.BOX}})
    pg = pd.DataFrame(out)
    return pg, cp.add_coaches(cp.team_games(pg), {})


def test_records():
    pg, tg = frames([(2012, 90, 70), (2012, 60, 75), (2012, 95, 75), (2013, 81, 80), (2013, 70, 71), (2013, 50, 71)])
    r = clubs.records(pg, tg, 'AAA')
    assert r['biggest_win'] == {'season': 2012, 'gamecode': 1, 'date': '2012-10-01', 'opp': 'BBB', 'home': True,
                                'score': [90, 70]}      # the first of two 20-point wins
    assert r['biggest_loss']['score'] == [50, 71] and r['biggest_loss']['home'] is False
    assert r['most_points']['score'] == [95, 75] and r['fewest_allowed']['score'] == [90, 70]
    w, l = r['win_run'], r['loss_run']
    assert (w['n'], w['from']['gamecode'], w['to']['gamecode']) == (2, 3, 4)        # across two seasons
    assert (l['n'], l['from']['gamecode'], l['to']['gamecode']) == (2, 5, 6)
    assert list(r['players']) == ['pts', 'reb', 'ast', 'fg3m', 'pir']
    assert r['players']['pts'] == {'code': 'PAAA', 'name': 'AAA', 'v': 95, 'season': 2012, 'gamecode': 3,
                                   'date': '2012-10-03', 'opp': 'BBB', 'home': True, 'score': [95, 75]}
    assert r['players']['ast'] is None and r['players']['pir'] is None
    json.dumps(r)


def test_voided_games_are_out_of_team_records_and_in_player_bests():
    pg, tg = frames([(2020, 80, 70), (2021, 120, 50), (2021, 40, 90), (2022, 81, 80)], opp='CSK')
    r = clubs.records(pg, tg, 'AAA')
    assert r['biggest_win']['score'] == [80, 70] and r['most_points']['score'] == [81, 80]
    assert r['biggest_loss'] is None and r['loss_run'] is None
    assert (r['win_run']['n'], r['win_run']['to']['season']) == (2, 2022)       # the annulled loss does not end it
    assert r['players']['pts']['v'] == 120


def test_records_of_a_club_with_only_voided_games():
    pg, tg = frames([(2021, 80, 70)], team='UNK')
    r = clubs.records(pg, tg, 'UNK')
    assert [r[k] for k in list(r)[:-1]] == [None] * 6 and r['players']['pts']['v'] == 80


# ── coaches ──

def test_coaches_at():
    tg = join(games([('AAA', 'BBB', 1, 'RS', 'X'), ('AAA', 'BBB', 1, 'PO', 'Y'), ('AAA', 'BBB', -1, 'RS', 'X')], 2012),
              games([('AAA', 'BBB', 1, 'TS', 'X'), ('AAA', 'BBB', 1, 'RS', None)], 2013),
              games([('AAA', 'BBB', 1, 'RS', 'X'), ('AAA', 'BBB', 1, 'RS', 'Z')], 2014))
    out = clubs.coaches_at(tg, 'AAA', current=2014, playing=['AAA'])
    assert out == [{'code': 'X', 'seasons': 3, 'gp': 4, 'w': 3, 'l': 1, 'finish': 'ts', 'reached': 'ts'},
                   {'code': 'Y', 'seasons': 1, 'gp': 1, 'w': 1, 'l': 0, 'finish': 'po', 'reached': 'po'},
                   {'code': 'Z', 'seasons': 1, 'gp': 1, 'w': 1, 'l': 0, 'finish': 'playing', 'reached': 'rs'}]
    assert clubs.coaches_at(tg, 'AAA')[2]['finish'] == 'rs'


def test_coaches_most_games_first():
    tg = games([('AAA', 'BBB', m, 'RS', c) for c, m in (('W', 1), ('W', 1), ('G', 1), ('G', -1), ('G', -1))])
    assert [(c['code'], c['gp'], c['w']) for c in clubs.coaches_at(tg, 'AAA')] == [('G', 3, 1), ('W', 2, 2)]


def test_only_the_coach_of_the_latest_game_is_still_playing():
    old, new, unknown = (('AAA', 'BBB', 1, 'RS', c) for c in ('X', 'Y', None))
    finish = lambda *g: {c['code']: c['finish'] for c in clubs.coaches_at(games(g), 'AAA', 2012, ['AAA'])}
    assert finish(old, new) == {'X': 'rs', 'Y': 'playing'}
    assert finish(old, new, old) == {'X': 'playing', 'Y': 'rs'}
    assert finish(old, new, unknown) == {'X': 'rs', 'Y': 'playing'}       # the latest known one


def test_a_coach_with_only_annulled_games_at_another_club_is_dropped():
    tg = join(games([('IST', 'BAR', 1, 'TS', 'X')], 2020),
              games([('IST', 'CSK', 1, 'RS', 'X'), ('IST', 'CSK', 1, 'RS', 'Y'), ('IST', 'BAR', 1, 'RS', 'Z')], 2021))
    assert clubs.coaches_at(tg, 'IST') == [
        {'code': c, 'seasons': 1, 'gp': 1, 'w': 1, 'l': 0, 'finish': f, 'reached': f} for c, f in (('X', 'ts'), ('Z', 'rs'))]


def test_coaches_in_stopped_and_expelled_seasons():
    tg = join(games([('CSK', 'BBB', 1, 'RS', 'X')], 2019), games([('CSK', 'BAR', 1, 'RS', 'X'), ('CSK', 'BAR', 1, 'RS', 'Y')], 2021))
    assert clubs.coaches_at(tg, 'CSK') == [{'code': 'X', 'seasons': 2, 'gp': 1, 'w': 1, 'l': 0, 'finish': 'stopped', 'reached': 'rs'},
                                           {'code': 'Y', 'seasons': 1, 'gp': 0, 'w': 0, 'l': 0, 'finish': 'expelled', 'reached': None}]
    for other in (2018, 2020):      # a full season says more than a stopped one
        both = join(tg, games([('CSK', 'BBB', 1, 'RS', 'X')], other))
        assert clubs.coaches_at(both, 'CSK')[0]['finish'] == 'rs'


def test_a_finish_reached_only_in_the_season_with_a_final_series_says_so():
    early = games([('AAA', 'BBB', 1, 'TS', 'X'), ('AAA', 'BBB', 1, 'TS', 'Y')], 2000)
    tg = join(early, games([('AAA', 'BBB', 1, 'TS', 'Y'), ('AAA', 'BBB', 1, 'RS', 'X')], 2003))
    x, y = sorted(clubs.coaches_at(tg, 'AAA'), key=lambda c: c['code'])
    assert x['finish_season'] == 2000 and 'finish_season' not in y


def test_a_playoff_finish_reached_only_in_the_season_with_a_final_series_says_so():
    early = games([('AAA', 'BBB', 1, 'RS', 'X'), ('AAA', 'BBB', 1, 'RS', 'Y')], 2000).assign(stage=cp.STAGES.index('po'))
    later = games([('AAA', 'BBB', 1, 'RS', 'Y')], 2003).assign(stage=cp.STAGES.index('po'))
    x, y = sorted(clubs.coaches_at(join(early, later), 'AAA'), key=lambda c: c['code'])
    assert x['finish_season'] == 2000 and 'finish_season' not in y


# ── before 2007-08 ──

def test_earlier_titles():
    assert club_history.earlier('OLY') == [{'year': 1997, 'note': None}]
    assert club_history.earlier('PAN') == [{'year': y, 'note': None} for y in (1996, 2000)]
    assert [(t['year'], t['note']) for t in club_history.earlier('TEL')] == [(1977, None), (1981, None), (2001, 'SuproLeague')]
    assert club_history.earlier('VIR') == [{'year': 1998, 'note': None}] and club_history.earlier('ORL') == []
    assert club_history.earlier('CSK')[-1]['year'] == 1971 and club_history.earlier('BAR') == []


def test_one_earlier_champion_a_year():
    years = sorted(y for ys in club_history.EARLIER_TITLES.values() for y in ys)
    assert len(years) == len(set(years))
    assert max(years) == 2000 and club_history.NOTES == {('TEL', 2000): 'SuproLeague'}       # only the other competition's


# titles of each club before the early seasons were counted: `ti` + `et` of clubs/index.json then, the last from 2025-26
TITLES_EVER = {'MAD': 11, 'OLY': 4, 'CSK': 8, 'PAN': 7, 'ULK': 2, 'IST': 2, 'TEL': 6, 'BAR': 2, 'ZAL': 1, 'MIL': 3, 'PAR': 1,
               'VIR': 2, 'ROM': 1, 'CIB': 2, 'CTU': 2, 'LMG': 1, 'JOV': 1}


TITLES_EVER_UNTIL = 2025


def titles_until_then(clubs_index, series_index):
    """`ti` + `et` of each club without the titles won after TITLES_EVER was written down."""
    later = Counter(r['champion'] for r in series_index['seasons']
                    if r.get('champion') and r['season'] > TITLES_EVER_UNTIL)
    return {r['c']: n for r in clubs_index['clubs'] if (n := r['ti'] + r['et'] - later[r['c']])}


def test_counted_and_earlier_titles_add_up_to_the_same_as_before():
    read = []
    for name in ('clubs', 'series'):
        with open(os.path.join(ROOT, 'docs', 'data', name, 'index.json'), encoding='utf-8') as f:
            read.append(json.load(f))
    assert titles_until_then(*read) == TITLES_EVER


def test_the_clubs_of_the_champions_agree_on_every_page():
    def read(*p):
        with open(os.path.join(ROOT, 'docs', 'data', *p), encoding='utf-8') as f:
            return json.load(f)
    by_series = {r['season']: r['champion'] for r in read('series', 'index.json')['seasons'] if r.get('champion')}
    by_pages = {r['season']: r['champion'] for r in read('season_pages', 'index.json')['seasons'] if r['champion']}
    assert by_series == by_pages and len([s for s in by_series if s <= 2025]) == 25 + len(FIBA_SEASONS)
    counted = Counter(by_series.values())
    second = read('series', 'index.json')['suproleague']                # the season of two competitions has two champions
    assert read('season_pages', 'index.json')['suproleague']['champion'] == second['champion']
    assert {r['c']: r['ti'] for r in read('clubs', 'index.json')['clubs'] if r['ti']} == counted + Counter([second['champion']])
    coached = Counter(r['team'] for c in read('coaches', 'index.json')['coaches']
                      for r in read('coaches', f"{c['c']}.json")['seasons'] if r['finish'] == 'title')
    assert coached == Counter(c for s, c in by_series.items() if s >= BOX_SEASONS[0])      # FIBA's seasons name no coaches


def test_forfeits_are_in_the_official_standings_and_in_no_record():
    def read(*p):
        with open(os.path.join(ROOT, 'docs', 'data', *p), encoding='utf-8') as f:
            return json.load(f)
    for (season, gamecode), score in player_games.FORFEIT_SCORES.items():
        page = read('season_pages', f'{season}.json')
        note = next(n for n in page['notes'] if n['key'] == 'forfeit')
        game = next(g for g in note['games'] if g['gamecode'] == gamecode)
        assert game['score'] == list(score) and game['home'] == 'TEL'
        for code, won in ((game['home'], 1), (game['away'], 0)):
            mine = read('clubs', code, f'{season}.json')
            assert gamecode not in [g['gc'] for g in mine['games']]
            official = next(r for g in page['standings']['TS'] for r in g['rows'] if r['code'] == code)
            ours = [g['won'] for g in mine['games'] if g['phase'] == 'TS']
            assert (official['w'], official['l']) == (sum(ours) + won, len(ours) - sum(ours) + 1 - won), (season, code)


def test_starts_nobody_knows_are_no_number(real):
    pg = real[0]
    unknown = player_games.unknown_starters(pg)
    teams = pg[unknown][['season', 'team', 'player_id']].drop_duplicates()
    finished = set(teams['season']) & set(COMPLETED_BOX_SEASONS)      # a running season's box score may still be fixed
    assert len(teams) and finished <= {2000, 2001, 2002, 2010}       # 2010: one team-game with four starters
    s, t, code = teams.iloc[0]
    assert next(p for p in clubs.rosters(pg[(pg['season'] == s) & (pg['team'] == t)])[s, t] if p['code'] == code)['gs'] is None


def test_the_early_finals_are_told_as_they_were_played():
    with open(os.path.join(ROOT, 'docs', 'data', 'season_pages', '2000.json'), encoding='utf-8') as f:
        page = json.load(f)
    said = [f['text'] for f in page['summary']]
    assert said[0].endswith('beating {t:BAS} 3-2 in the final series.')
    assert not any('Final Four' in t or 'edging' in t or 'closest' in t or 'one-sided' in t for t in said)
    assert {'key': 'split_europe'} in page['notes']


# ── team-season pages ──

def boxes(rows, season=2012):
    """(player-games, team-games) with the columns of the team stats, from (team, opp, home, points, {stat: value})."""
    out = []
    for i, r in enumerate(rows):
        team, opp, home, pts, stats = r
        other = rows[i ^ 1][3]
        out.append({**{c: 0 for c in clubs.USECOLS}, 'season': season, 'gamecode': i // 2 + 1, 'date': f'{season}-10-{i // 2 + 1:02d}',
                    'phase': 'RS', 'team': team, 'opp': opp, 'home': home, 'won': pts > other, 'team_pts': pts,
                    'opp_pts': other, 'starter': True, 'minutes': 200.0, 'player_id': team, 'player_name': team, **stats})
    pg = pd.DataFrame(out)
    return pg, cp.team_games(pg)


def test_team_stats():
    a = dict(fg2m=20, fg2a=40, fg3m=10, fg3a=20, fta=15, oreb=10, dreb=20, tov=10)
    b = dict(fg2m=25, fg2a=50, fg3m=5, fg3a=10, fta=30, oreb=5, dreb=30, tov=20)
    st = clubs.team_stats(boxes([('AAA', 'BBB', True, 80, a), ('BBB', 'AAA', False, 70, b)])[1])
    s, o = st[2012, 'AAA'], st[2012, 'BBB']
    assert list(s) == ['ortg', 'drtg', 'pace', 'fg3_rate', 'efg', 'opp_efg', 'tov_rate', 'opp_tov_rate', 'oreb_rate',
                       'dreb_rate', 'fta_rate', 'opp_fta_rate']
    # possessions: (60 + 0.44 x 15 - 10 + 10 + 60 + 0.44 x 30 - 5 + 20) / 2 = 77.4
    assert s['pace']['v'] == 77.4 and s['ortg']['v'] == 103.4 and s['drtg']['v'] == 90.4
    assert s['fg3_rate']['v'] == 33.3 and s['efg']['v'] == 58.3 and s['opp_efg']['v'] == 54.2
    assert s['tov_rate']['v'] == 12.9 and s['opp_tov_rate']['v'] == 25.8
    assert s['oreb_rate']['v'] == 25.0 and s['dreb_rate']['v'] == 80.0        # 10 of 40, 20 of 25
    assert s['fta_rate']['v'] == 25.0 and s['opp_fta_rate']['v'] == 50.0
    assert all(v['teams'] == 2 for v in s.values())
    assert {k for k, v in s.items() if v['rank'] == 2} == {'fta_rate', 'opp_fta_rate'}      # better at everything else
    assert o['fta_rate']['rank'] == 1 and o['pace']['rank'] == 1 and o['drtg']['rank'] == 2


def test_team_stats_are_means_over_counted_games_and_expelled_clubs_have_no_rank():
    shot = dict(fg2m=20, fg2a=50)
    pg, tg = boxes([('BAR', 'MAD', True, 80, shot), ('MAD', 'BAR', False, 70, shot),
                    ('BAR', 'MAD', True, 60, {**shot, 'fg2m': 25}), ('MAD', 'BAR', False, 70, shot),
                    ('BAR', 'CSK', True, 60, {**shot, 'fg2m': 50}), ('CSK', 'BAR', False, 70, shot)], 2021)
    st = clubs.team_stats(tg)
    assert st[2021, 'BAR']['efg'] == {'v': 45.0, 'rank': 1, 'teams': 2}
    assert st[2021, 'CSK']['opp_efg'] == {'v': 100.0, 'rank': None, 'teams': None}
    assert st[2021, 'BAR']['fta_rate'] == {'v': 0.0, 'rank': 1, 'teams': 2} == st[2021, 'MAD']['fta_rate']      # level


def test_team_stats_without_shots():
    pg, tg = boxes([('AAA', 'BBB', True, 80, {}), ('BBB', 'AAA', False, 70, {})])
    assert set(map(str, clubs.team_stats(tg)[2012, 'AAA'].values())) == {str({'v': None, 'rank': None, 'teams': None})}


def test_rosters():
    base = {**{c: 0 for c in clubs.USECOLS + ['stl', 'blk']}, 'season': 2021, 'minutes': 10.0, 'starter': False}

    def p(gc, team, opp, code, name, **kw):
        return {**base, 'gamecode': gc, 'date': f'2021-10-{gc:02d}', 'team': team, 'opp': opp, 'player_id': code, 'player_name': name, **kw}
    pg = pd.DataFrame([
        p(1, 'BAR', 'CSK', '01', 'ZAITCEV, A', pts=7, minutes=20.25, starter=True, fg2m=1, fg2a=3),     # an annulled game
        p(2, 'BAR', 'MAD', '01', 'ZAYTSEV, A', pts=5, minutes=20.0, stl=2, blk=1),
        p(1, 'BAR', 'CSK', '02', 'B, B', minutes=30.0, pir=-3), p(3, 'MAD', 'BAR', '02', 'B, B', minutes=5.0)])
    r = clubs.rosters(pg)
    a, b = r[2021, 'BAR']
    # nobody is marked as a starter in game 2: whether 01 started it is not known
    assert a == {'code': '01', 'name': 'ZAYTSEV, A', 'gp': 2, 'gs': None, 'min': 40.2, 'pts': 12, 'reb': 0, 'ast': 0, 'stl': 2,
                 'tov': 0, 'blk': 1, 'pir': 0, 'fg2': 33.3, 'fg3': None, 'ft': None, 'shared': False}
    assert b['shared'] and b['gp'] == 1 and b['pir'] == -3 and r[2021, 'MAD'][0]['shared']


def test_starts_are_counted_where_the_starters_are_known():
    base = {**{c: 0 for c in clubs.USECOLS + ['stl', 'blk']}, 'season': 2021, 'team': 'BAR', 'opp': 'MAD', 'minutes': 10.0}
    pg = pd.DataFrame([{**base, 'gamecode': gc, 'date': f'2021-10-{gc:02d}', 'player_id': f'P{i}', 'player_name': f'P{i}',
                        'starter': i < 5 and (gc < 3 or i < 4)} for gc in (1, 2, 3) for i in range(7)])
    two = clubs.rosters(pg[pg['gamecode'] < 3])[2021, 'BAR']
    assert {p['code']: p['gs'] for p in two} == {**{f'P{i}': 2 for i in range(5)}, 'P5': 0, 'P6': 0}
    # game 3 has four marked starters: the four stay counted, the three unmarked are not known
    three = clubs.rosters(pg)[2021, 'BAR']
    assert {p['code']: p['gs'] for p in three} == {**{f'P{i}': 3 for i in range(4)}, 'P4': None, 'P5': None, 'P6': None}


def test_game_lists():
    pg, tg = boxes([('BAR', 'MAD', True, 80, {}), ('MAD', 'BAR', False, 70, {}), ('CSK', 'BAR', True, 80, {}),
                    ('BAR', 'CSK', False, 70, {'minutes': 225.0})], 2021)
    g = clubs.game_lists(pg.assign(round=pd.array([1, 1, None, None], dtype='Int64')), tg)
    assert g[2021, 'BAR'] == [
        {'gc': 1, 'date': '2021-10-01', 'phase': 'RS', 'round': 1, 'opp': 'MAD', 'home': True, 'pf': 80, 'pa': 70, 'won': True,
         'ot': 0, 'void': False},
        {'gc': 2, 'date': '2021-10-02', 'phase': 'RS', 'round': None, 'opp': 'CSK', 'home': False, 'pf': 70, 'pa': 80,
         'won': False, 'ot': 0, 'void': True}]


# ── real data ──

@pytest.fixture(scope='module')
def real():
    """(player-games, team-games, season rows) of every season; the current one only when its cache is here."""
    frames_, codes = [], {}
    for s in BOX_SEASONS:
        path = os.path.join(CACHE, f'player_games_{s}.csv')
        if s == CURRENT_SEASON and not (os.path.exists(path) and os.path.getsize(path)):
            continue
        season = pd.read_csv(path, dtype=player_games.DTYPES, usecols=clubs.USECOLS + ['stl', 'blk'])
        if s == CURRENT_SEASON and (season.empty or not season['phase'].isin(cp.PHASES).all()):
            continue        # nothing to test yet, or a phase the builders wait for
        frames_.append(season)
        codes.update({(s, gc): coaches.game_codes(e) for gc, e in coaches.load_season(s, CACHE).items()})
    pg = pd.concat(frames_, ignore_index=True)
    tg = cp.add_coaches(cp.team_games(pg), codes)
    with open(os.path.join(CACHE, 'final_standings.json'), encoding='utf-8') as f:
        standings = json.load(f)
    return pg, tg, clubs.season_rows(tg, standings, CURRENT_SEASON, cp.still_playing(tg, CURRENT_SEASON))


def at(real, team, season):
    return next(r for r in real[2][team] if r['season'] == season)


def test_clubs_and_team_seasons(real):
    done = {t: [r for r in rs if r['season'] <= 2025] for t, rs in real[2].items()}
    assert sum(map(len, done.values())) == 568 and sum(map(bool, done.values())) == 90      # with 2026-27: 588 and 90
    played = real[1][['season', 'team']].drop_duplicates()
    assert sum(map(len, real[2].values())) == len(played) and len(real[2]) == played['team'].nunique()


def test_titles_are_the_champions_of_the_series_files(real):
    with open(os.path.join(ROOT, 'docs', 'data', 'series', 'index.json'), encoding='utf-8') as f:
        index = [s for s in json.load(f)['seasons'] if s['season'] in COMPLETED_BOX_SEASONS]
    for finish, key in (('title', 'champion'), ('final', 'runner_up')):
        ours = {r['season']: t for t, rs in real[2].items() for r in rs if r['finish'] == finish}
        assert {s: t for s, t in ours.items() if s in COMPLETED_BOX_SEASONS} == {s['season']: s[key] for s in index if key in s}


def test_known_seasons(real):
    r = at(real, 'CSK', 2021)
    assert r['finish'] == 'expelled' and r['rank'] is None and r['place'] is None and r['gp'] > 0
    r = at(real, 'BAR', 2021)
    assert (r['w'] - r['po'][0], r['l'] - r['po'][1], r['place'], r['teams']) == (21, 7, 1, 15)
    r = at(real, 'IST', 2019)
    assert (r['finish'], r['w'], r['l'], r['rank'], r['place']) == ('stopped', 24, 4, 1, 1)
    r = at(real, 'PAN', 2022)
    assert (r['w'], r['l'], r['penalty'], r['place']) == (11, 23, 2, 17)


def test_every_completed_season_has_a_place_or_was_expelled(real):
    for t, rs in real[2].items():
        for r in rs:
            if r['season'] in COMPLETED_SEASONS:
                assert (r['place'] is None) == (r['finish'] == 'expelled') == (r['rating'] is None), (t, r['season'])


def test_best_seasons_of_olympiacos(real):
    done = [r for r in real[2]['OLY'] if r['season'] <= 2025]
    best = clubs.best(done)
    assert best[0] == 2025 and set(best[1:3]) == {2011, 2012} and len(best) == 5


def test_totals_are_the_games_played(real):
    pg, tg, by_team = real
    raw = pg.drop_duplicates(['season', 'gamecode', 'team'])
    # an intended copy of clubs.VOID: the expected totals must not depend on the constant under test
    expelled_clubs = {2021: {'CSK', 'UNK', 'DYR'}}
    raw = raw[[not ({t, o} & expelled_clubs.get(s, set())) for s, t, o in zip(raw['season'], raw['team'], raw['opp'])]]
    gp, w = raw.groupby('team').size(), raw.groupby('team')['won'].sum()
    for t, rs in by_team.items():
        total = clubs.totals(rs)
        assert (total['gp'], total['w'], total['l']) == (gp.get(t, 0), w.get(t, 0), gp.get(t, 0) - w.get(t, 0)), t


def test_ratings_average_zero(real):
    by = {}
    for (season, _), r in clubs.ratings(real[1]).items():
        by.setdefault(season, []).append(r)
    for season, rs in by.items():
        assert abs(np.mean([r['rating'] for r in rs])) < 1e-9
        # teams level on rating share a rank, which does happen after the first rounds of a season
        assert all(r['rank'] == 1 + sum(o['rating'] > r['rating'] + 1e-9 for o in rs) for r in rs)
        assert {r['teams'] for r in rs} == {len(rs)}
        if season in COMPLETED_SEASONS:
            assert sorted(r['rank'] for r in rs) == list(range(1, len(rs) + 1))


def test_leaders_and_records_agree_with_the_rows(real):
    pg, tg, by_team = real
    for t in ('OLY', 'CSK', 'BAR', 'ORL'):
        lead, rec = clubs.leaders(pg, t), clubs.records(pg, tg, t)
        mine = pg[pg['team'] == t]
        assert lead['pts'][0]['v'] == mine.groupby('player_id')['pts'].sum().max()
        assert rec['players']['pts']['v'] == mine['pts'].max()
        for k in ('biggest_win', 'biggest_loss', 'most_points', 'fewest_allowed'):
            assert not clubs.is_void(rec[k]['season'], t, rec[k]['opp'])
        assert sum(c['gp'] for c in clubs.coaches_at(tg, t)) <= clubs.totals(by_team[t])['gp']


def test_every_coach_has_games_or_was_at_an_expelled_club(real):
    for t in real[2]:
        for c in clubs.coaches_at(real[1], t):
            assert c['gp'] > 0 or c['finish'] == 'expelled', (t, c)
