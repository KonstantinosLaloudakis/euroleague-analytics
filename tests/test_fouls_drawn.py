"""The rules of Fouls Drawn (fouls_drawn.py): kinds of foul, season and career files, the role fit, the findings."""
import json

import numpy as np
import pandas as pd
import pytest

import fouls_drawn as fd
from season_config import FIRST_SEASON, season_label


def plays(*rows):
    """One game's play-by-play from (type, team, player, clock), in file order, with the feed's stray spaces."""
    return pd.DataFrame([{'PLAYTYPE': f'{t} ', 'CODETEAM': f'{team} ', 'PLAYER_ID': f'P{p}   ' if p else np.nan,
                          'MARKERTIME': clock} for t, team, p, clock in rows],
                        columns=['PLAYTYPE', 'CODETEAM', 'PLAYER_ID', 'MARKERTIME'])


def test_an_offensive_foul_takes_one_drawn_foul():
    of = ('OF', 'BBB', 'B1', '05:00')
    two = fd.game_kinds(plays(('RV', 'AAA', 'A1', '05:00'), of, ('RV', 'AAA', 'A2', '05:00')))
    assert sum(v[2] for v in two.values()) == 1
    assert two['A2'] == (1, 0, 1) and two['A1'] == (1, 0, 0)       # equally near: the later one
    assert fd.game_kinds(plays(of, ('RV', 'BBB', 'B2', '05:00')))['B2'] == (1, 0, 0)
    assert fd.game_kinds(plays(of, ('RV', 'AAA', 'A1', '04:59')))['A1'] == (1, 0, 0)
    filler = [('CM', 'BBB', 'B1', '05:00')] * 4
    assert fd.game_kinds(plays(of, *filler, ('RV', 'AAA', 'A1', '05:00')))['A1'] == (1, 0, 0)
    assert fd.game_kinds(plays(of, *filler[:3], ('RV', 'AAA', 'A1', '05:00')))['A1'] == (1, 0, 1)
    # rows that are dropped do not count as rows away
    subs = [('IN', 'BBB', 'B3', '05:00'), ('OUT', 'BBB', 'B4', '05:00')] * 3
    assert fd.game_kinds(plays(of, *subs, ('RV', 'AAA', 'A1', '05:00')))['A1'] == (1, 0, 1)


def test_each_offensive_foul_takes_its_own():
    kinds = fd.game_kinds(plays(('OF', 'BBB', 'B1', '05:00'), ('RV', 'AAA', 'A1', '05:00'),
                                ('OF', 'BBB', 'B2', '05:00'), ('RV', 'AAA', 'A2', '05:00')))
    assert kinds == {'A1': (1, 0, 1), 'A2': (1, 0, 1)}


def test_a_trip_belongs_to_one_foul():
    def ft(*rows):
        return fd.game_kinds(plays(*rows)).get('A1', (0, 0, 0))[1]

    rv = lambda clock, player='A1': ('RV', 'AAA', player, clock)
    shot = lambda clock, player='A1': ('FTM', 'AAA', player, clock)
    assert ft(rv('05:00'), rv('05:00'), shot('05:00'), ('FTA', 'AAA', 'A1', '05:00')) == 1
    assert ft(('LAYUPMD', 'AAA', 'A1', '05:00'), ('CM', 'BBB', 'B1', '05:00'), rv('05:00'), shot('05:00')) == 1
    assert ft(rv('10:00'), shot('09:00')) == 1
    assert ft(rv('02:08'), shot('02:09')) == 1
    assert ft(rv('05:00'), shot('05:00', 'A2')) == 0                    # a technical shot by a teammate
    assert ft(rv('00:09'), ('CM', 'BBB', 'B1', '00:04'), rv('00:04'), shot('00:04'), shot('00:04')) == 1


def test_what_ends_a_trip():
    rv, shot = ('RV', 'AAA', 'A1', '05:00'), ('FTM', 'AAA', 'A1', '05:00')
    live = ('O', 'AAA', 'A2', '05:00')
    assert fd.game_kinds(plays(rv, rv, shot, live, shot))['A1'][1] == 2
    assert fd.game_kinds(plays(rv, shot, rv, shot))['A1'][1] == 2


def test_where_the_search_for_a_trips_foul_stops():
    def kinds(*rows):
        return fd.game_kinds(plays(*rows))['A1'][1]

    rv, shot = ('RV', 'AAA', 'A1', '05:00'), ('FTM', 'AAA', 'A1', '05:00')
    miss = lambda clock: ('2FGA', 'BBB', 'B1', clock)
    assert kinds(rv, miss('05:00'), shot) == 1              # the older feed lists plays of the same stoppage between
    assert kinds(rv, miss('04:50'), shot) == 0
    assert kinds(rv, ('RV', 'BBB', 'B1', '04:50'), shot) == 0
    assert kinds(rv, ('FTM', 'BBB', 'B1', '05:00'), shot) == 0
    assert kinds(rv, *[('CM', 'BBB', 'B1', '05:00')] * 7, shot) == 1            # eight rows back
    assert kinds(rv, *[('CM', 'BBB', 'B1', '05:00')] * 8, shot) == 0
    # a foul drawn on offence brings no free throws
    assert kinds(('OF', 'BBB', 'B1', '05:00'), rv, shot) == 0


def test_a_trip_runs_on_over_dead_ball_rows():
    two = [('RV', 'AAA', 'A1', '05:00')] * 2
    shot = ('FTM', 'AAA', 'A1', '05:00')
    assert fd.game_kinds(plays(*two, shot, ('CM', 'BBB', 'B1', '05:00'), shot))['A1'] == (2, 1, 0)


def lines(season=2015, **over):
    """A player-games frame of one line; `over` = columns that differ."""
    row = {'season': season, 'gamecode': 1, 'date': '2015-10-01', 'team': 'AAA', 'player_id': 'A1',
           'player_name': 'ONE, AL', 'minutes': 20.0, 'pts': 10, 'fg2a': 5, 'fg3m': 1, 'fg3a': 3, 'ast': 2, 'tov': 1,
           'oreb': 1, 'fd': 4}
    return {**row, **over}


def frame(rows):
    return pd.DataFrame(rows)


def by_code(season):
    return {p['c']: p for p in season['players']}


def test_the_shape_of_a_season():
    pg = frame([lines(), lines(gamecode=2, minutes=30.5, fd=2), lines(player_id='B1', team='BBB', fd=1)])
    s = fd.season_rows(pg, None)
    assert (s['season'], s['games'], s['min']) == (2015, 2, 20)
    assert s['league'] == {'fd': pytest.approx(7 / 70.5 * 40, abs=1e-4), 'ft': None, 'off': None, 'other': None}
    assert s['inputs']['fg2a'] == pytest.approx(15 / 70.5 * 40, abs=1e-4) and set(s['inputs']) == set(fd.ROLE)
    p = by_code(s)['A1']
    assert [q['c'] for q in s['players']] == ['A1', 'B1']
    assert p == {'c': 'A1', 'n': 'ONE, AL', 't': ['AAA'], 'g': 2, 'm': 50.5, 'fd': 6,
                 's': [20, 4 * 20 + 2 * 30.5, 400 + 30.5 ** 2], 'r': [10, 6, 4, 2, 2], 'x': [20, 2], 'k': None,
                 'l': False}
    json.dumps(s, allow_nan=False)


def test_a_traded_player_has_one_row():
    pg = frame([lines(gamecode=9, date='2016-02-01', team='CCC', player_name='ONE, ALFIE', minutes=10.0, fd=3),
                lines(gamecode=1)])
    (p,) = fd.season_rows(pg, None)['players']
    assert p['t'] == ['CCC', 'AAA'] and p['n'] == 'ONE, ALFIE'
    assert (p['g'], p['m'], p['fd']) == (2, 30.0, 7)


def test_a_line_without_minutes_counts_nowhere():
    pg = frame([lines(), lines(gamecode=2, minutes=np.nan, fd=3), lines(player_id='B1', minutes=np.nan, fd=3)])
    s = fd.season_rows(pg, None)
    (p,) = s['players']
    assert (p['g'], p['fd'], s['games']) == (1, 4, 1)
    assert s['league']['fd'] == 8.0
    json.dumps(s, allow_nan=False)


def test_the_minimum():
    def season(minutes_each, games=10):
        # a club of 38 games, so the minimum is 380; the player under test plays `games` of them
        rows = [lines(gamecode=g, player_id='Z9', minutes=20.0) for g in range(1, 39)]
        rows += [lines(gamecode=g, minutes=minutes_each) for g in range(1, games + 1)]
        return fd.season_rows(frame(rows), None)

    assert season(38.0)['min'] == 380
    assert by_code(season(38.0))['A1']['l'] is True
    assert by_code(season(37.99))['A1']['l'] is False          # 379.9
    assert by_code(season(100.0, games=4))['A1']['l'] is False
    assert by_code(season(100.0, games=5))['A1']['l'] is True


def test_the_kinds_of_a_season():
    pg = frame([lines(fd=4), lines(gamecode=2, fd=3), lines(player_id='B1', fd=2)])
    s = fd.season_rows(pg, {1: {'A1': (4, 2, 1)}, 2: {'A1': (3, 1, 0)}})
    a, b = by_code(s)['A1'], by_code(s)['B1']
    assert a['k'] == [3, 1, 3] and b['k'] == [0, 0, 2]
    assert s['league']['ft'] == 2.0 and s['league']['off'] == pytest.approx(1 / 60 * 40, abs=1e-4)
    assert s['league']['ft'] + s['league']['off'] + s['league']['other'] == pytest.approx(s['league']['fd'], abs=1e-3)


def test_a_game_without_plays_hides_the_kinds():
    pg = frame([lines(), lines(gamecode=2), lines(gamecode=1, player_id='B1')])
    s = fd.season_rows(pg, {1: {'A1': (4, 2, 0)}})
    assert by_code(s)['A1']['k'] is None and by_code(s)['A1']['fd'] == 8
    assert by_code(s)['B1']['k'] == [0, 0, 4]


def test_more_kinds_than_the_box_score_hides_them():
    pg = frame([lines(fd=1), lines(player_id='B1')])
    s = fd.season_rows(pg, {1: {'A1': (3, 1, 1)}})
    assert by_code(s)['A1']['k'] is None and by_code(s)['B1']['k'] == [0, 0, 4]


def season_of(year, players, minutes=400.0, kinds=True):
    """A season file with `players` = {code: (fouls, two-point shots)}, each in ten games of one club."""
    rows, known = [], {}
    for code, (fouls, shots) in players.items():
        team = code[0] * 3
        for g in range(10):
            gc = g + 1
            rows.append(lines(season=year, gamecode=gc, date=f'{year}-10-{gc:02d}', team=team, player_id=code,
                              player_name=code, minutes=minutes / 10, fd=fouls, fg2a=shots))
            known.setdefault(gc, {})[code] = (fouls, fouls // 2, 0)
    return fd.season_rows(frame(rows), known if kinds else None)


PLAYERS = {'A1': (8, 9), 'B1': (5, 6), 'C1': (3, 5), 'D1': (2, 3), 'E1': (1, 2), 'F1': (1, 1), 'G1': (2, 4)}


def test_the_role_fit_and_the_expected_figure():
    season = season_of(2015, PLAYERS)
    codes, x, y = fd.role_inputs(season)
    assert codes == sorted(PLAYERS) and x.shape == (7, len(fd.ROLE))
    a = codes.index('A1')
    assert y[a] == pytest.approx(8 / 40 * 40 - season['league']['fd'])
    assert x[a, 0] == pytest.approx(9 / 40 * 40 - season['inputs']['fg2a'])
    fit = fd.fit_role([season])
    assert len(fit['b']) == 1 + len(fd.ROLE) and fit['n'] == 7 and 0.8 < fit['r2'] <= 1
    out = fd.add_expected(season, fit)
    got = by_code(out)['A1']['exp']
    assert got == pytest.approx(season['league']['fd'] + fit['b'][0] + np.dot(fit['b'][1:], x[a]), abs=0.006)
    assert 'exp' not in season['players'][0]                        # the argument is left as it was
    short = season_of(2015, {**PLAYERS, 'H1': (4, 4)})
    short['players'][-1]['l'] = False
    assert by_code(fd.add_expected(short, fit))['H1']['exp'] is None
    assert fd.role_inputs(short)[0] == sorted(PLAYERS)
    assert all(p['exp'] is None for p in fd.add_expected(season, None)['players'])
    assert fd.fit_role([]) is None


def test_the_expected_figure_keeps_its_tenth():
    """The page rounds the stored figure to one decimal. 7.3533 stored with two is 7.35, which reads 7.3."""
    season = {'season': 2025, 'league': {'fd': 4.0}, 'inputs': {role: 0.0 for role in fd.ROLE}, 'players': [
        {'c': 'A1', 'n': 'DOE, JOHN', 't': ['OLY'], 'g': 60, 'm': 2400.0, 'fd': 540, 's': [1.0, 1.0, 1.0],
         'r': [0, 0, 0, 0, 0], 'k': None, 'l': True}]}
    out = fd.add_expected(season, {'b': [3.3533, 0, 0, 0, 0, 0]})
    assert out['players'][0]['exp'] == 7.3533
    assert f"{out['players'][0]['exp']:.1f}" == '7.4'
    career = fd.careers([out])['players'][0]
    assert career['exp'] == 7.3533


def test_careers_add_up():
    first = season_of(2015, {'A1': (8, 9), 'B1': (5, 6), 'C1': (3, 5)}, minutes=1200.0)
    second = season_of(2016, {'A1': (6, 2), 'B1': (5, 7)}, minutes=1600.0)
    third = season_of(2017, {'A1': (9, 3)}, minutes=30.0)            # below the minimum
    third['min'], third['players'][0]['l'], third['players'][0]['t'] = 200, False, ['ZZZ']
    fit = {'b': [0.5, 0.4, 0.1, 0.1, 0.3, 0.1], 'r2': 0.4, 'n': 10}
    seasons = [fd.add_expected(s, fit) for s in (first, second, third)]
    out = fd.careers(seasons[::-1])                                 # the order given does not matter
    assert out['min'] == fd.CAREER_MINUTES
    assert [p['c'] for p in out['players']] == ['A1', 'B1']          # C1 has 1,200 minutes
    a = out['players'][0]
    mine = [by_code(s)['A1'] for s in seasons]
    assert (a['from'], a['to'], a['t']) == (2015, 2017, ['ZZZ', 'AAA'])
    assert (a['g'], a['m'], a['fd']) == (30, 2830.0, sum(p['fd'] for p in mine))
    assert a['s'] == pytest.approx([sum(p['s'][i] for p in mine) for i in range(3)])
    listed = [p for p in mine if p['l']]
    diff = sum((p['fd'] / p['m'] * 40 - p['exp']) * p['m'] for p in listed) / sum(p['m'] for p in listed)
    assert a['fd'] / a['m'] * 40 - a['exp'] == pytest.approx(diff, abs=0.006)
    assert a['k'] == [sum(p['k'][i] for p in mine) for i in range(3)] and a['km'] == 2830.0
    json.dumps(out, allow_nan=False)


def test_a_careers_kinds_need_the_minutes():
    seasons = [season_of(2015, {'A1': (8, 9)}, minutes=1900.0), season_of(2016, {'A1': (8, 9)}, minutes=1900.0, kinds=False)]
    (a,) = fd.careers(seasons)['players']
    assert a['k'] is None and a['km'] == 1900.0 and a['m'] == 3800.0
    assert a['exp'] is None


def fitted(seasons):
    return fd.fixed(seasons, fd.fit_role(seasons))


def test_the_fixed_figures():
    seasons = [season_of(2015, PLAYERS), season_of(2016, PLAYERS), season_of(2018, PLAYERS)]
    f = fitted(seasons)
    assert f['span'] == {'from': 2015, 'to': 2018}
    assert sum(f['kinds'].values()) == pytest.approx(1) and f['kinds']['off'] == 0
    assert f['fit']['n'] == 21
    # only 2015 and 2016 follow each other
    for key in ('fd', 'diff', 'ast', 'pts'):
        assert f['repeat'][key]['n'] == 7
    assert f['repeat']['fd']['r'] == 1.0 and f['repeat']['off'] == {'r': None, 'n': 7}
    assert f['repeat']['fg3'] == {'r': None, 'n': 0}                 # 30 attempts, under the 60
    assert f['repeat']['moved'] == {'r': None, 'n': 0}
    league = seasons[0]['league']['fd']
    top = np.mean([8, 5, 3, 2, 2]) - league
    assert f['top'] == {'n': 5, 'of': 5, 'now': pytest.approx(top, abs=0.006), 'next': pytest.approx(top, abs=0.006),
                        'above': sum(v > league for v in (8, 5, 3, 2, 2))}
    json.dumps(f, allow_nan=False)


def test_the_top_five_and_those_listed_again():
    later = {'A1': (12, 9), 'B1': (7, 6), 'C1': (6, 5), 'D1': (4, 3), 'F1': (3, 1), 'G1': (5, 4), 'H1': (2, 2)}
    seasons = [season_of(2015, PLAYERS), season_of(2016, later)]
    then, after = (s['league']['fd'] for s in seasons)
    assert then != after
    top = fitted(seasons)['top']
    # the five highest of 2015 are A1, B1, C1, D1 and G1 (E1 and F1 draw one); D1, C1, B1, A1, G1 are all listed again
    assert (top['n'], top['of']) == (5, 5)
    del later['C1']
    seasons[1] = season_of(2016, later)
    after = seasons[1]['league']['fd']
    top = fitted(seasons)['top']
    assert (top['n'], top['of']) == (4, 5)
    assert top['now'] == pytest.approx(np.mean([8, 5, 2, 2]) - then, abs=0.006)
    assert top['next'] == pytest.approx(np.mean([12, 7, 4, 5]) - after, abs=0.006)
    assert top['above'] == sum(v > after for v in (12, 7, 4, 5))


def test_a_new_club_and_enough_threes():
    first = season_of(2015, PLAYERS)
    second = season_of(2016, PLAYERS)
    for s in (first, second):
        for i, p in enumerate(s['players']):
            p['r'][1], p['x'][1] = 100, 20 + i
    for p in second['players'][:3]:
        p['t'] = ['NEW']
    second['players'][3]['t'] = ['NEW', 'DDD']                       # two clubs: not counted as a new club
    f = fitted([first, second])
    assert f['repeat']['moved']['n'] == 3
    assert f['repeat']['fg3'] == {'r': 1.0, 'n': 7}


def test_no_finished_season_gives_nothing():
    assert fd.fixed([], None) == {}
    assert fd.findings({}) == {}


FIXED = {'kinds': {'ft': 0.452, 'off': 0.071, 'other': 0.477}, 'fit': {'r2': 0.384},
         'top': {'n': 80, 'of': 125, 'now': 4.36, 'next': 3.2, 'above': 80}}


def test_findings_say_only_what_holds():
    assert fd.findings(FIXED) == {
        'lasts': 'Drawing fouls lasts. Of the five players fouled most per 40 minutes each season, those listed again the next season had been '
                 '4.4 fouls per 40 minutes above the league and were still 3.2 above.',
        'role': 'Role explains only part of it. How much a player shoots, passes, loses the ball and rebounds in attack '
                'accounts for about 38% of the differences between players.',
        'kinds': 'About 45% of drawn fouls bring the player free throws and 7% are offensive fouls by an opponent. The rest '
                 f'bring neither (since {season_label(FIRST_SEASON)}).'}
    top = FIXED['top']
    for change in ({'next': 2.1}, {'above': 71}, {'n': 0, 'above': 0}):
        assert set(fd.findings({**FIXED, 'top': {**top, **change}})) == {'role', 'kinds'}
    assert 'lasts' in fd.findings({**FIXED, 'top': {**top, 'next': 2.2, 'above': 72}})
    for r2 in (0.19, 0.61):
        assert set(fd.findings({**FIXED, 'fit': {'r2': r2}})) == {'lasts', 'kinds'}
    assert set(fd.findings({**FIXED, 'kinds': None})) == {'lasts', 'role'}


def career_season(year, *rows):
    """A season file of (code, name, minutes, fouls drawn), as far as `careers` reads it."""
    return {'season': year, 'players': [{'c': c, 'n': n, 't': ['AAA'], 'g': 1, 'm': m, 'fd': drawn, 's': [0, 0, 0],
                                         'k': None, 'exp': None} for c, n, m, drawn in rows]}


def test_the_most_fouled_careers(monkeypatch):
    monkeypatch.setattr(fd, 'CAREER_MINUTES', 100)
    first = career_season(2015, ('A', 'AL, A', 60.0, 15), ('B', 'BO, B', 200.0, 30), ('C', 'CY, C', 200.0, 20),
                          ('D', 'DEE, D', 200.0, 40), ('E', 'EE, E', 200.0, 10), ('F', 'FO, F', 200.0, 25),
                          ('G', 'GEE, G', 99.0, 90))
    second = career_season(2016, ('A', 'ALL, A', 60.0, 15))             # spelled another way: still one player
    out = fd.most([second, first])
    # G, below the minimum, is in the average and not in the list; A counts with both seasons
    assert out == {'min': 100, 'avg': round(245 / 1219 * 40, 2),
                   'players': [{'c': 'A', 'n': 'ALL, A', 'v': 10.0}, {'c': 'D', 'n': 'DEE, D', 'v': 8.0},
                               {'c': 'B', 'n': 'BO, B', 'v': 6.0}, {'c': 'F', 'n': 'FO, F', 'v': 5.0},
                               {'c': 'C', 'n': 'CY, C', 'v': 4.0}]}
    json.dumps(out, allow_nan=False)


def test_no_most_without_a_listed_career():
    assert fd.most([career_season(2015, ('A', 'AL, A', 500.0, 90))]) is None
    assert fd.most([]) is None
