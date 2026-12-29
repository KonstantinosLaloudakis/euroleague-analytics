import json
import os

import pandas as pd
import pytest

import clubs
import coach_pages as cp
import seasons
import team_totals
from season_config import COMPLETED_BOX_SEASONS, COMPLETED_SEASONS
from tests.test_clubs import CACHE, ROOT, SEMIS, games, join, lines, real, rows  # noqa: F401  (`real` is a fixture)

DATA = os.path.join(ROOT, 'docs', 'data')


def read(*path):
    with open(os.path.join(DATA, *path), encoding='utf-8') as f:
        return json.load(f)


def place(code, pos, w, l, group='Regular Season'):
    return {'group': group, 'pos': pos, 'code': code, 'w': w, 'l': l}


# ── standings ──

def test_one_table_has_no_group_and_follows_the_official_places():
    tg = games([('AAA', 'BBB', 9), ('BBB', 'CCC', 5)])
    tables = {'2012': {'RS': [place('BBB', 2, 1, 1), place('AAA', 1, 1, 0), place('CCC', 3, 0, 1)]}}
    out = seasons.standings(2012, tables, rows(tg, tables))
    assert [t['group'] for t in out['RS']] == [None] and out['TS'] == [] and out['expelled'] == []
    assert [r['code'] for r in out['RS'][0]['rows']] == ['AAA', 'BBB', 'CCC']
    r = clubs.ratings(tg)[2012, 'AAA']
    assert out['RS'][0]['rows'][0] == {'code': 'AAA', 'pos': 1, 'w': 1, 'l': 0, 'finish': 'rs', 'penalty': None,
                                       'rating': round(r['rating'], 2), 'rank': r['rank']}
    json.dumps(out)


def test_groups_of_both_phases():
    tg = games([('AAA', 'BBB', 9), ('CCC', 'DDD', 5), ('AAA', 'CCC', 5, 'TS')])
    tables = {'2012': {'RS': [place('CCC', 1, 1, 0, 'B'), place('AAA', 1, 1, 0, 'A'), place('BBB', 2, 0, 1, 'A'),
                              place('DDD', 2, 0, 1, 'B')],
                       'TS': [place('CCC', 2, 0, 1, 'E'), place('AAA', 1, 1, 0, 'E')]}}
    out = seasons.standings(2012, tables, rows(tg, tables))
    assert [(t['group'], [r['code'] for r in t['rows']]) for t in out['RS']] == [('A', ['AAA', 'BBB']), ('B', ['CCC', 'DDD'])]
    assert [(t['group'], [r['code'] for r in t['rows']]) for t in out['TS']] == [('E', ['AAA', 'CCC'])]
    assert out['TS'][0]['rows'][0]['finish'] == 'ts'


def test_a_penalty_is_shown_in_the_regular_season_and_the_official_wins_stay():
    tables = {'2022': {'RS': [place('BAR', 1, 1, 0), place('PAN', 2, 0, 1)], 'TS': [place('PAN', 1, 0, 0)]}}
    out = seasons.standings(2022, tables, rows(games([('BAR', 'PAN', 5)], 2022), tables))
    assert [(r['code'], r['w'], r['penalty']) for r in out['RS'][0]['rows']] == [('BAR', 1, None), ('PAN', 0, 2)]
    assert out['TS'][0]['rows'][0]['penalty'] is None


def test_expelled_clubs_are_outside_the_table():
    tg = games([('BAR', 'MAD', 5), ('UNK', 'BAR', 5), ('UNK', 'MAD', 5), ('CSK', 'MAD', 5), ('CSK', 'UNK', -1), ('DYR', 'BAR', 5)], 2021)
    tables = {'2021': {'RS': [place('BAR', 1, 1, 0), place('MAD', 2, 0, 1), place('CSK', 3, 0, 0)]}}
    out = seasons.standings(2021, tables, rows(tg, tables))
    assert [r['code'] for r in out['RS'][0]['rows']] == ['BAR', 'MAD']
    assert out['expelled'] == [{'code': 'UNK', 'w': 3, 'l': 0}, {'code': 'DYR', 'w': 1, 'l': 0}, {'code': 'CSK', 'w': 1, 'l': 1}]


def test_standings_without_a_table_and_with_a_club_that_has_not_played():
    tg = games([('AAA', 'BBB', 5)])
    assert seasons.standings(2012, {}, rows(tg)) == {'RS': [], 'TS': [], 'expelled': []}
    out = seasons.standings(2012, {'2012': {'RS': [place('CCC', 1, 0, 0)]}}, rows(tg))
    assert out['RS'][0]['rows'] == [{'code': 'CCC', 'pos': 1, 'w': 0, 'l': 0, 'finish': None, 'rating': None, 'rank': None,
                                     'penalty': None}]


# ── format ──

def series(*slots, form='best_of_5'):
    return {s: {'round': s.rstrip('1234'), 'format': form if s.startswith('qf') else 'single_game'} for s in slots}


def table(n, groups=1, first=0):
    return [place(f'T{first + i:02d}', i, 0, 0, 'ABCDEFGH'[i % groups] if groups > 1 else 'Regular Season') for i in range(n)]


def test_format_with_groups_and_a_top_16():
    tables = {'2007': {'RS': table(24, 3), 'TS': table(16, 4)}}
    assert seasons.format_facts(2007, tables, series('qf1', 'sf1', 'final', form='best_of_3')) == {
        'teams': 24, 'groups': 3, 'top16': True, 'playin': False, 'qf': 'best_of_3', 'final_four': True}


def test_format_with_one_table_and_a_playin():
    for season, playin in ((clubs.FIRST_PLAYIN - 1, False), (clubs.FIRST_PLAYIN, True)):
        assert seasons.format_facts(season, {str(season): {'RS': table(18)}}, series('qf1', 'sf1')) == {
            'teams': 18, 'groups': 1, 'top16': False, 'playin': playin, 'qf': 'best_of_5', 'final_four': True}


def test_format_says_nothing_about_playoffs_that_were_not_played():
    nothing = {'top16': False, 'playin': False, 'qf': None, 'final_four': False}
    for season in (clubs.STOPPED, clubs.FIRST_PLAYIN):
        assert seasons.format_facts(season, {str(season): {'RS': table(18)}}, {}) == {'teams': 18, 'groups': 1, **nothing}
    assert seasons.format_facts(2030, {}, {}) == {'teams': None, 'groups': 0, **nothing}
    assert seasons.format_facts(2030, {'2030': {'RS': table(18)}}, series('qf1'))['final_four'] is False


def test_played_playin_games_prove_a_playin_before_the_first_series():
    tables = {'2030': {'RS': table(20)}}
    facts = seasons.format_facts(2030, tables, {}, [{'gamecode': 1}])
    assert facts['playin'] is True and facts['qf'] is None and facts['final_four'] is False
    assert seasons.format_facts(2030, tables, {}, [])['playin'] is False


def test_format_counts_the_expelled_clubs():
    assert seasons.format_facts(2021, {'2021': {'RS': table(15)}}, {})['teams'] == 18
    assert seasons.format_facts(2021, {'2021': {'RS': table(15) + [place('CSK', 16, 0, 0)]}}, {})['teams'] == 18


def test_the_first_playin_is_in_the_data(real):  # noqa: F811
    with_playin = {s for s, phase in zip(real[1]['season'], real[1]['phase']) if phase == 'PI' and s in COMPLETED_SEASONS}
    assert min(with_playin) == clubs.FIRST_PLAYIN


# ── leaders ──

def season_lines(rows_):
    """(player-games, team-games) of `lines` rows without `stl` and `blk`."""
    pg = lines(rows_).assign(stl=0, blk=0)
    tg = pg.drop_duplicates(['season', 'gamecode', 'team'])[['season', 'gamecode', 'team', 'opp']]
    return pg, tg


def appearances(code, team, gcs, pts, season=2012, **more):
    return [(season, gc, team, 'ZZZ', 80, 70, code, code, pts, more) for gc in gcs]


def test_leaders_need_half_of_the_most_games_any_club_played():
    # BBB played 12 games and AAA 10: 6 are needed, also from a player of AAA
    pg, tg = season_lines(appearances('EVER', 'AAA', range(1, 11), 5) + appearances('HALF', 'AAA', range(1, 7), 9)
                          + appearances('LESS', 'AAA', range(1, 6), 30) + appearances('REST', 'BBB', range(11, 23), 1))
    assert seasons.min_gp(tg, 2012) == 6
    out = seasons.leaders(pg, tg, [], 2012)
    assert list(out) == ['pts', 'reb', 'ast', 'stl', 'blk', 'pir', 'impact'] and out['impact'] == []
    assert [(r['code'], r['gp'], r['v']) for r in out['pts']] == [('HALF', 6, 9.0), ('EVER', 10, 5.0), ('REST', 12, 1.0)]
    assert {r['code'] for r in out['reb']} == {'HALF', 'EVER', 'REST'} and out['ast'] == []     # nobody has an assist
    assert [r['code'] for r in seasons.leaders(pg, tg, [], 2012, n=1)['pts']] == ['HALF']


def test_most_of_a_short_season_is_not_enough():
    pg, tg = season_lines(appearances('SHORT', 'AAA', range(1, 7), 20) + appearances('ALL', 'AAA', range(1, 11), 1)
                          + appearances('LONG', 'BBB', range(11, 40), 9))
    assert seasons.min_gp(tg, 2012) == 15           # half of 29, rounded up
    assert [r['code'] for r in seasons.leaders(pg, tg, [], 2012)['pts']] == ['LONG']


def test_early_in_a_season_there_are_leaders_too():
    pg, tg = season_lines(appearances('A', 'AAA', [1], 9) + appearances('B', 'BBB', [2], 7))
    assert seasons.min_gp(tg, 2012) == 1 and [r['code'] for r in seasons.leaders(pg, tg, [], 2012)['pts']] == ['A', 'B']
    assert seasons.min_gp(tg, 2013) is None


def test_games_for_two_clubs_count_together_and_the_main_one_comes_first():
    pg, tg = season_lines(appearances('MOVED', 'BBB', range(1, 3), 9) + appearances('MOVED', 'AAA', range(11, 14), 4)
                          + appearances('A', 'AAA', range(11, 21), 1) + appearances('B', 'BBB', range(1, 10), 1))
    top = seasons.leaders(pg, tg, [], 2012)['pts'][0]
    assert top == {'code': 'MOVED', 'name': 'MOVED', 'team': 'AAA', 'teams': ['AAA', 'BBB'], 'gp': 5, 'v': 6.0}
    # as many games for both: the later club is the main one
    pg, tg = season_lines(appearances('MOVED', 'BBB', (1, 2), 9) + appearances('MOVED', 'AAA', (11, 12), 9))
    assert seasons.leaders(pg, tg, [], 2012)['pts'][0]['teams'] == ['AAA', 'BBB']


def test_leaders_on_a_tie_and_by_the_unrounded_average():
    pg, tg = season_lines(appearances('C', 'AAA', (1, 2), 8) + appearances('B', 'AAA', (1, 2), 8)
                          + appearances('A', 'AAA', (1, 2, 3), 8))
    assert [r['code'] for r in seasons.leaders(pg, tg, [], 2012)['pts']] == ['A', 'B', 'C']
    near = appearances('LOW', 'AAA', range(1, 31), 8) + appearances('HIGH', 'AAA', range(1, 30), 8) + appearances('HIGH', 'AAA', [30], 9)
    out = seasons.leaders(*season_lines(near), [], 2012)['pts']
    assert [(r['code'], r['v']) for r in out] == [('HIGH', 8.0), ('LOW', 8.0)]


def test_scorers_are_several_only_when_exactly_level():
    level = appearances('A', 'AAA', range(1, 11), 8) + appearances('B', 'AAA', range(1, 6), 8) + appearances('LOW', 'AAA', range(1, 11), 7)
    pg, tg = season_lines(level)
    out = seasons.scorers(pg, tg, 2012)
    assert [(r['code'], r['gp'], r['v']) for r in out] == [('A', 10, 8.0), ('B', 5, 8.0)]
    assert out == seasons.leaders(pg, tg, [], 2012)['pts'][:2] and seasons.scorers(pg, tg, 2013) == []
    # 8.03 and 8.0 are both shown as 8.0
    near = appearances('LOW', 'AAA', range(1, 31), 8) + appearances('HIGH', 'AAA', range(1, 30), 8) + appearances('HIGH', 'AAA', [30], 9)
    assert [r['code'] for r in seasons.scorers(*season_lines(near), 2012)] == ['HIGH']


def test_leaders_are_of_one_season_with_the_latest_name():
    pg, tg = season_lines(appearances('A', 'AAA', (1, 2), 8) + appearances('A', 'AAA', (1, 2), 30, season=2013))
    pg.loc[pg['season'] == 2013, 'player_name'] = 'NEW, NAME'
    assert [(r['name'], r['gp'], r['v']) for r in seasons.leaders(pg, tg, [], 2012)['pts']] == [('NEW, NAME', 2, 8.0)]


def test_annulled_games_count_for_players():
    gone = [(2021, gc, 'CSK', 'BAR', 80, 70, 'RUS', 'RUS', 20) for gc in (1, 2)]
    kept = [(2021, 1, 'BAR', 'CSK', 70, 80, 'CAT', 'CAT', 30), (2021, 3, 'BAR', 'MAD', 70, 60, 'CAT', 'CAT', 10),
            (2021, 2, 'BAR', 'CSK', 70, 80, 'X', 'X', 0)]
    pg, tg = season_lines(gone + kept)
    assert seasons.min_gp(tg, 2021) == 2            # half of the three of BAR, two of them annulled
    out = seasons.leaders(pg, tg, [], 2021)['pts']
    assert [(r['code'], r['gp'], r['v']) for r in out] == [('CAT', 2, 20.0), ('RUS', 2, 20.0)]


def test_impact_leaders_are_the_qualified_rows():
    pg, tg = season_lines([line for c in 'ABCD' for line in appearances(c, 'AAA', (1, 2, 3), 8)] + appearances('FEW', 'AAA', [1], 8))
    impact = [{'code': c, 'team': 'AAA', 'teams': ['AAA'], 'rapm': v, 'wins': 1, 'q': q}
              for c, v, q in (('A', 1.25, True), ('B', 9.0, False), ('C', 3.5, True), ('D', 3.5, True), ('GONE', 9, True), ('FEW', 9, True))]
    out = seasons.leaders(pg, tg, impact, 2012)['impact']
    assert [(r['code'], r['v']) for r in out] == [('C', 3.5), ('D', 3.5), ('A', 1.25)]
    assert set(out[0]) == {'code', 'name', 'team', 'teams', 'gp', 'v'}


def test_leaders_of_a_season_without_games():
    pg, tg = season_lines(appearances('A', 'AAA', (1, 2), 8))
    assert seasons.leaders(pg, tg, [], 2013) == {k: [] for k in ('pts', 'reb', 'ast', 'stl', 'blk', 'pir', 'impact')}


# ── best games ──

def test_best_games():
    pg = lines([(2012, 3, 'AAA', 'BBB', 80, 70, 'P1', 'P1', 30), (2012, 1, 'CCC', 'BBB', 70, 80, 'P3', 'P3', 30),
                (2012, 1, 'CCC', 'BBB', 70, 80, 'P2', 'P2', 30), (2012, 2, 'BBB', 'AAA', 81, 70, 'P4', 'P4', 31, {'fg3m': 7}),
                (2013, 1, 'AAA', 'BBB', 80, 70, 'P1', 'P1', 50)])
    out = seasons.best_games(pg, 2012)
    assert list(out) == ['pts', 'reb', 'ast', 'fg3m', 'pir']
    assert out['pts'][0] == {'code': 'P4', 'name': 'P4', 'team': 'BBB', 'opp': 'AAA', 'home': False, 'v': 31, 'gamecode': 2,
                             'date': '2012-10-02', 'score': [81, 70]}
    assert [r['code'] for r in out['pts']] == ['P4', 'P2', 'P3', 'P1']      # the earlier game first on a tie
    assert [r['code'] for r in out['fg3m']] == ['P4'] and out['ast'] == []
    assert len(seasons.best_games(pg, 2012, n=2)['pts']) == 2 and seasons.best_games(pg, 2014)['pts'] == []
    json.dumps(out)


# ── trend ──

def shot_totals(*games):
    """`team_totals.frame` of (season, gamecode, team, two-pointers tried, threes tried)."""
    return pd.DataFrame(list(games), columns=['season', 'gamecode', 'team', 'fg2a', 'fg3a'])


NO_TOTALS = team_totals.frame([])
NONE = {'v': None, 'prev': None, 'diff': None}


def test_trend():
    pace = [{'season': 2008, 'pace': 70.65, 'pts_per_game': 76.37}, {'season': 2007, 'pace': 71.46, 'pts_per_game': 77.11}]
    pg = pd.DataFrame({'season': [2007, 2007, 2008], 'phase': 'RS', 'gamecode': [1, 2, 1], 'team': 'AAA', 'team_pts': [70, 80, 90]})
    totals = shot_totals((2007, 1, 'AAA', 6, 4), (2007, 2, 'AAA', 7, 3), (2008, 1, 'AAA', 5, 5))
    out = seasons.trend(2008, pace, pg, totals)
    assert out == {'pace': {'v': 70.65, 'prev': 71.46, 'diff': -0.8}, 'pts': {'v': 76.37, 'prev': 77.11, 'diff': -0.7},
                   'fg3_rate': {'v': 50.0, 'prev': 35.0, 'diff': 15.0}}
    assert seasons.trend(2007, pace, pg, totals)['pace'] == {'v': 71.46, 'prev': None, 'diff': None}
    assert seasons.trend(2007, pace, pg, totals)['fg3_rate'] == {'v': 35.0, 'prev': None, 'diff': None}


def test_the_three_point_share_is_that_of_the_official_totals_without_the_playoffs():
    # the players' own shots do not count, the playoff game (2) does not either
    pg = pd.DataFrame({'season': 2008, 'phase': ['RS', 'PO', 'TS'], 'gamecode': [1, 2, 3], 'team': 'AAA', 'team_pts': 80,
                       'fg2a': 1, 'fg3a': 9})
    totals = shot_totals((2008, 1, 'AAA', 6, 3), (2008, 2, 'AAA', 0, 50), (2008, 3, 'AAA', 6, 3))
    assert seasons.trend(2008, [], pg, totals)['fg3_rate']['v'] == 33.33333


def test_a_game_without_totals_is_left_out_of_the_share_as_a_whole():
    pg = pd.DataFrame({'season': 2008, 'phase': 'RS', 'gamecode': [1, 1, 2, 2], 'team': ['AAA', 'BBB'] * 2, 'team_pts': 80})
    totals = shot_totals((2008, 1, 'AAA', 6, 4), (2008, 1, 'BBB', 6, 4), (2008, 2, 'AAA', 0, 10))
    assert seasons.trend(2008, [], pg, totals)['fg3_rate']['v'] == 40.0
    assert seasons.trend(2008, [], pg, NO_TOTALS)['fg3_rate'] == NONE


def test_points_a_game_come_from_the_box_scores_where_pace_has_no_season():
    # regular season and Top 16, each team-game once, however many players it has
    pg = pd.DataFrame({'season': [2006] * 4 + [2007], 'phase': ['RS', 'TS', 'RS', 'PO', 'RS'], 'gamecode': [1, 2, 1, 3, 1],
                       'team': ['AAA', 'AAA', 'AAA', 'AAA', 'AAA'], 'team_pts': [70, 81, 70, 200, 90]})
    pace = [{'season': 2007, 'pace': 70.0, 'pts_per_game': 77.11}]
    assert seasons.trend(2006, pace, pg, NO_TOTALS)['pts'] == {'v': 75.5, 'prev': None, 'diff': None}
    assert seasons.trend(2007, pace, pg, NO_TOTALS)['pts'] == {'v': 77.11, 'prev': 75.5, 'diff': 1.6}
    assert seasons.trend(2007, pace, pg, NO_TOTALS)['pace'] == {'v': 70.0, 'prev': None, 'diff': None}


def test_points_a_game_are_not_rounded_twice():
    points = [79] * 81 + [78] * 44      # 78.648 a team a game: 78.65 and then 78.7 if rounded to 2 first
    pg = pd.DataFrame({'season': 2002, 'phase': 'RS', 'gamecode': range(125), 'team': 'AAA', 'team_pts': points})
    assert seasons.trend(2002, [], pg, NO_TOTALS)['pts']['v'] == 78.648


def test_the_difference_is_that_of_the_shown_numbers():
    pace = [{'season': 2007, 'pace': 70.04, 'pts_per_game': 71.25}, {'season': 2008, 'pace': 70.06, 'pts_per_game': 71.5}]
    pg = pd.DataFrame(columns=['season', 'phase', 'gamecode', 'team', 'team_pts'])
    out = seasons.trend(2008, pace, pg, NO_TOTALS)
    assert out['pace']['diff'] == 0.1 and out['pts']['diff'] == 0.2         # 70.1 - 70.0, 71.5 - 71.3
    assert out['fg3_rate'] == NONE


def test_trend_with_only_playoff_games_has_no_share():
    pg = pd.DataFrame({'season': [2010], 'phase': 'PO', 'gamecode': 1, 'team': 'AAA', 'team_pts': 80})
    out = seasons.trend(2010, [{'season': 2008, 'pace': 70.0, 'pts_per_game': 76.0}], pg, shot_totals((2010, 1, 'AAA', 6, 4)))
    assert out['pace'] == NONE and out['fg3_rate'] == NONE


# ── status, final, teams, index row ──

def points(tg):
    """Player-games with the scores of `tg`, one line per team."""
    return tg.assign(team_pts=80 + tg['margin'].clip(lower=0), opp_pts=80 - tg['margin'].clip(upper=0))


FINAL = SEMIS + [('BBB', 'DDD', 9, 'FF'), ('AAA', 'CCC', -3, 'FF')]


def test_final():
    tg = games(FINAL).assign(ot=[0] * 6 + [1] * 2)
    assert seasons.final(2012, points(tg), tg) == {'winner': 'CCC', 'loser': 'AAA', 'score': [83, 80], 'date': '2012-10-04',
                                                  'gamecode': 4, 'ot': 1}
    assert seasons.final(2011, points(tg), tg) is None
    semis = games(SEMIS).assign(ot=0)
    assert seasons.final(2012, points(semis), semis) is None


def test_status():
    semis, over = games(SEMIS, 2013), games(FINAL, 2013)
    assert seasons.status(2013, semis, 2013) == 'playing' and seasons.status(2013, over, 2013) == 'done'
    assert seasons.status(2013, semis, 2014) == 'done'
    # between the rollover and the first game, also when the season before had a champion
    assert seasons.status(2014, semis, 2014) == 'playing' and seasons.status(2014, over, 2014) == 'playing'
    assert seasons.status(clubs.STOPPED, games([('AAA', 'BBB', 1)], clubs.STOPPED), 2026) == 'stopped'


def test_teams_by_rating_with_the_expelled_last():
    out = seasons.teams(2021, rows(join(games([('CSK', 'BAR', 9), ('BAR', 'MAD', -5), ('MAD', 'BAR', 5)], 2021),
                                        games([('PAN', 'BAR', 9)], 2020))))
    assert [(r['code'], r['rank']) for r in out] == [('MAD', 1), ('BAR', 2), ('CSK', None)]


LEAD = {'pts': [{'code': 'P1', 'name': 'ONE, P', 'team': 'AAA', 'teams': ['AAA', 'BBB'], 'gp': 9, 'v': 20.4}]}


def test_index_row():
    tg = games(FINAL).assign(ot=0)
    out = seasons.index_row(2012, tg, rows(tg), seasons.final(2012, points(tg), tg), LEAD, 2013)
    best = clubs.season_rows(tg, {}, None, ())
    top = next(t for t, r in best.items() if r[0]['rank'] == 1)
    assert out == {'season': 2012, 'status': 'done', 'champion': 'CCC', 'runner_up': 'AAA', 'score': [83, 80], 'teams': 4,
                   'games': 4, 'scorer': {'code': 'P1', 'name': 'ONE, P', 'team': 'AAA', 'v': 20.4},
                   'top': {'code': top, 'rating': round(best[top][0]['rating'], 2)}}
    json.dumps(out)


def test_index_row_of_unfinished_seasons():
    tg = games([('AAA', 'BBB', 5)], clubs.STOPPED)
    out = seasons.index_row(clubs.STOPPED, tg, rows(tg), None, {'pts': []}, 2026)
    assert (out['status'], out['champion'], out['runner_up'], out['score'], out['scorer']) == ('stopped', None, None, None, None)
    tg = games(SEMIS)
    assert seasons.index_row(2012, tg, rows(tg), None, LEAD, 2012)['status'] == 'playing'


def test_index_row_before_the_first_game():
    tg = games(FINAL)
    assert seasons.index_row(2013, tg, rows(tg), None, {'pts': []}, 2013) == {
        'season': 2013, 'status': 'playing', 'champion': None, 'runner_up': None, 'score': None, 'teams': 0, 'games': 0,
        'scorer': None, 'top': None}


def test_annulled_games_are_not_counted_but_the_expelled_clubs_are():
    tg = games([('BAR', 'MAD', 5), ('BAR', 'CSK', 5), ('CSK', 'MAD', 50)], 2021)
    out = seasons.index_row(2021, tg, rows(tg), None, LEAD, 2026)
    assert (out['teams'], out['games'], out['top']['code']) == (3, 1, 'BAR')


# ── the real seasons ──

@pytest.fixture(scope='module')
def tables():
    with open(os.path.join(CACHE, 'final_standings.json'), encoding='utf-8') as f:
        return json.load(f)


def index_rows(real):  # noqa: F811
    pg, tg, by_team = real
    return {s: seasons.index_row(s, tg, by_team, seasons.final(s, pg, tg), {'pts': []}, 0) for s in COMPLETED_SEASONS}


def test_champions_and_finals_are_those_of_the_series_page(real):  # noqa: F811
    known = {r['season']: r for r in read('series', 'index.json')['seasons']}
    for s, r in index_rows(real).items():
        assert [r[k] for k in ('champion', 'runner_up', 'score')] == [known[s].get(k) for k in ('champion', 'runner_up', 'score')], s
        assert (r['status'] == 'stopped') == (r['champion'] is None) == (s == 2019)
        f = seasons.final(s, real[0], real[1])
        if f:
            g = read('series', f'{s}.json')['series']['final']['games'][0]
            assert (f['gamecode'], f['date']) == (g['gamecode'], g['date'])


def test_official_tables_equal_the_games(real, tables):  # noqa: F811
    tg = clubs.counted(real[1])
    won = tg.groupby(['season', 'phase', 'team'])['won'].agg(['sum', 'size'])
    for s in COMPLETED_SEASONS:
        out = seasons.standings(s, tables, real[2])
        for phase in ('RS', 'TS'):
            shown = [r for t in out[phase] for r in t['rows']]
            played = {t for y, p, t in won.index if (y, p) == (s, phase)}
            assert {r['code'] for r in shown} == played and len(shown) == len(played), (s, phase)
            for r in shown:
                w, n = won.loc[(s, phase, r['code'])]
                assert (r['w'] + (r['penalty'] or 0), r['l']) == (w, n - w), (s, phase, r['code'])
        assert {r['code'] for r in out['expelled']} == ({'CSK', 'UNK', 'DYR'} if s == 2021 else set())


def test_ratings_and_finishes_are_those_of_the_club_pages(real, tables):  # noqa: F811
    for s in COMPLETED_SEASONS:
        for t in seasons.standings(s, tables, real[2])['RS']:
            for r in t['rows']:
                club = read('clubs', r['code'], f'{s}.json')['row']
                assert [r[k] for k in ('rating', 'rank', 'finish', 'pos')] == [club[k] for k in ('rating', 'rank', 'finish', 'place')]


def test_formats(tables):
    def fmt(s):
        path = os.path.join(DATA, 'series', f'{s}.json')
        return seasons.format_facts(s, tables, read('series', f'{s}.json')['series'] if os.path.exists(path) else {})
    keys = ('teams', 'groups', 'top16', 'playin', 'qf', 'final_four')
    known = {2007: (24, 3, True, False, 'best_of_3', True), 2012: (24, 4, True, False, 'best_of_5', True),
             2016: (16, 1, False, False, 'best_of_5', True), 2019: (18, 1, False, False, None, False),
             2021: (18, 1, False, False, 'best_of_5', True), 2023: (18, 1, False, True, 'best_of_5', True)}
    for s, values in known.items():
        assert fmt(s) == dict(zip(keys, values)), s


def test_leaders_average_what_their_game_logs_and_career_rows_say(real):  # noqa: F811
    pg, tg, _ = real
    keys = {'pts': 'ppg', 'reb': 'rpg', 'ast': 'apg', 'stl': 'spg', 'blk': 'bpg', 'pir': 'pir'}
    for s in COMPLETED_SEASONS:
        out = seasons.leaders(pg, tg, read('impact', f'{s}.json')['rows'], s)
        assert all(len(out[k]) == 10 for k in out), s
        for k, field in keys.items():
            for r in out[k][:3]:
                log = read('players', f"{r['code']}.json")
                mine = [g[log['cols'].index(k)] for g in log['seasons'][str(s)]]
                assert (len(mine), r['v']) == (r['gp'], pytest.approx(sum(mine) / len(mine), abs=0.0501)), (s, k, r)
                # before 2019-20 some of the league's own averages differ a little from its box scores
                career = [x for x in read('careers', f"{r['code']}.json")['seasons'] if x['season_code'] == f'E{s}']
                if 2019 <= s <= 2025 and len(career) == 1:
                    assert (career[0]['gp'], career[0][field]) == (r['gp'], r['v']), (s, k, r)


def test_known_scoring_leaders(real):  # noqa: F811
    pg, tg, _ = real
    known = {2007: 'TEU', 2009: '001925', 2010: 'ANB', 2011: '002014', 2015: '002100', 2019: '007200', 2021: '002580', 2024: '011987'}
    assert {s: seasons.leaders(pg, tg, [], s, n=1)['pts'][0]['code'] for s in known} == known
    assert (seasons.min_gp(tg, 2015), seasons.min_gp(tg, 2021)) == (16, 20)


def test_an_exact_half_is_rounded_as_on_the_careers_pages():
    rows_ = [a for total, code in ((107, 'A'), (401, 'B')) for gc in range(1, 21)
             for a in appearances(code, 'AAA', [gc], total // 20 + (gc <= total % 20))]
    assert {r['code']: r['v'] for r in seasons.leaders(*season_lines(rows_), [], 2012)['pts']} == {'A': 5.4, 'B': 20.0}


def test_best_games_are_the_season_highs(real):  # noqa: F811
    pg = real[0]
    for s in COMPLETED_SEASONS:
        out, mine = seasons.best_games(pg, s), pg[pg['season'] == s]
        for k, found in out.items():
            assert [r['v'] for r in found] == sorted(mine[k], reverse=True)[:5], (s, k)


def test_trends_are_those_of_the_pace_and_shot_quality_pages(real):  # noqa: F811
    league = read('current', 'pace.json')['league']
    shots = {r['season']: r['three_share'] for r in read('shots', 'index.json')['league']}
    for r in league:
        if r['season'] in COMPLETED_SEASONS:
            out = seasons.trend(r['season'], league, real[0], NO_TOTALS)
            assert (out['pace']['v'], out['pts']['v']) == (r['pace'], r['pts_per_game'])
    # Shot Quality counts every game, playoffs too
    made = real[0].groupby('season')[['fg2a', 'fg3a']].sum()
    for s, share in shots.items():
        if s in COMPLETED_SEASONS:
            two, three = made.loc[s]
            assert 100 * share == pytest.approx(100 * three / (two + three), abs=0.11), s


def test_the_three_point_share_is_that_of_the_league_history():
    history = {r['s']: r['sh3'] for r in read('league_history.json')['rows']}
    for s in COMPLETED_BOX_SEASONS:
        v = read('season_pages', f'{s}.json')['trend']['fg3_rate']['v']
        assert seasons.shown(v) == seasons.shown(history[s]), s


def test_points_a_game_are_those_of_the_league_history():
    history = {r['s']: r['pts'] for r in read('league_history.json')['rows']}
    for s in COMPLETED_BOX_SEASONS:
        v = read('season_pages', f'{s}.json')['trend']['pts']['v']
        assert seasons.shown(v) == seasons.shown(history[s]), s


def test_entrants_and_games(real, tables):  # noqa: F811
    for s, r in index_rows(real).items():
        assert r['teams'] == seasons.format_facts(s, tables, {})['teams'], s
        raw = clubs.counted(real[1][real[1]['season'] == s])
        assert r['games'] * 2 == len(raw) and r['top']['code'] == max(
            (t for t in clubs.ratings(raw).items()), key=lambda t: t[1]['rating'])[0][1]
    assert cp.STAGES[-1] == 'title'


def test_forfeits_without_a_schedule_are_left_out_with_a_warning(tmp_path, capsys):
    import build_seasons
    assert build_seasons.forfeits(2001, str(tmp_path)) == []
    assert 'forfeited games missing in schedule_2001.json' in capsys.readouterr().out


def test_forfeits_take_the_clubs_from_the_schedule(tmp_path):
    import build_seasons
    (tmp_path / 'schedule_2001.json').write_text(json.dumps([
        {'gamecode': 'E2001_263', 'homecode': 'PAN', 'awaycode': 'OLY'},
        {'gamecode': 'E2001_264', 'homecode': 'TEL', 'awaycode': 'UKS'}]), encoding='utf-8')
    assert build_seasons.forfeits(2001, str(tmp_path)) == [{'gamecode': 264, 'home': 'TEL', 'away': 'UKS',
                                                            'score': [2, 0]}]
    assert build_seasons.forfeits(2002, str(tmp_path)) == []
