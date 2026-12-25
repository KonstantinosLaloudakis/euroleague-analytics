"""Numbers of the scoring clock (Careers), on small hand-made games."""
import math

import pandas as pd
import pytest

import scoring_clock as sc
import shot_quality

PBP_COLS = ['Gamecode', 'PLAYER_ID', 'PLAYTYPE', 'MINUTE', 'MARKERTIME', 'PERIOD', 'POINTS_A']


def pbp(*rows):
    """Rows (gamecode, player, playtype, minute, period[, marker])."""
    return pd.DataFrame([(g, f'P{p}', t, m, r[0] if r else '05:00', per, 1) for g, p, t, m, per, *r in rows],
                        columns=PBP_COLS)


def nine(**at):
    """A list of the nine blocks: nine(b7=3) has 3 in the eighth."""
    out = [0] * 9
    for k, v in at.items():
        out[int(k[1:])] = v
    return out


def game(gc, players, season=2010, approx=False):
    """`players` = {code: (seconds by block, points by block, points without free throws)}."""
    return {'season': season, 'gc': gc, 'approx': approx,
            'players': [(c, f'NAME, {c}', v[0], v[1], v[2] if len(v) > 2 else v[1]) for c, v in players.items()]}


def box(*rows):
    """Rows (season, gamecode, code[, assists, rebounds, minutes])."""
    return pd.DataFrame([(r[0], r[1], r[2], *(list(r[3:]) + [0, 0, 20][len(r) - 3:])) for r in rows],
                        columns=['season', 'gamecode', 'player_id', 'ast', 'reb', 'minutes'])


# ── Court time ──

def test_runs_are_cut_at_the_block_borders():
    assert sc.blocks([[250, 610, 0]]) == [50, 300, 10, 0, 0, 0, 0, 0, 0]
    assert sc.blocks([[0, 300, 0], [300, 301, 0]]) == [300, 1, 0, 0, 0, 0, 0, 0, 0]


def test_everything_after_forty_minutes_is_the_ninth_block():
    assert sc.blocks([[2390, 2710, 0]]) == nine(b7=10, b8=310)
    assert sc.blocks([[2700, 3000, 0]]) == nine(b8=300)


# ── Points ──

def test_points_go_to_the_block_of_their_minute_inside_the_period():
    got = sc.points(pbp(
        (1, 'A', '2FGM', 5, 1), (1, 'A', '3FGM', 6, 1), (1, 'A', 'FTM', 10, 1, '00:00'),
        (1, 'A', '2FGM', 11, 1, '00:00'),          # the next period's minute on a late row: stays in period 1
        (1, 'A', 'DUNK', None, 2),                 # no minute: the end of its period
        (1, 'A', 'LAYUPMD', 40, 4, '00:00'), (1, 'A', '3FGA', 3, 1), (1, 'A', 'AS', 3, 1)))
    assert got[1, 'A'][0] == [2, 6, 0, 2, 0, 0, 0, 2, 0]
    assert got[1, 'A'][1] == [2, 5, 0, 2, 0, 0, 0, 2, 0]


def test_both_overtimes_are_the_ninth_block():
    got = sc.points(pbp((1, 'A', 'FTM', 41, 5, '04:30'), (1, 'A', '2FGM', 46, 5, '04:30'),
                        (1, 'A', '2FGM', 52, 5, '03:00')))
    assert got[1, 'A'][0] == nine(b8=5)
    assert got[1, 'A'][1] == nine(b8=4)


def test_codes_lose_padding_and_one_leading_p():
    df = pbp((1, 'A', '2FGM', 1, 1))
    df['PLAYER_ID'] = 'PPJT   '
    assert list(sc.points(df)) == [(1, 'PJT')]


# ── Listing and the league line ──

def filler(season, gc, per_min):
    """A player who scores `per_min` points a minute in every regulation block over 10 minutes each."""
    return game(gc, {'F': ([600] * 8 + [0], [10 * per_min] * 8 + [0])}, season=season)


def test_league_line_weighs_each_season_by_the_players_own_minutes(monkeypatch):
    monkeypatch.setattr(sc, 'MIN_MINUTES', 0)
    monkeypatch.setattr(sc, 'MIN_POINTS', 0)
    # league block 1: 2010 = 1 a minute, 2011 = 2 a minute; A plays 10 minutes of it in 2010 and 30 in 2011
    games = [filler(2010, 1, 1), filler(2011, 2, 2),
             game(1, {'A': ([600] + [0] * 8, nine(b0=10))}),
             game(3, {'A': ([1800] + [0] * 8, nine(b0=60))}, season=2011)]
    games[0]['players'] += games.pop(2)['players']
    out = sc.payload(games, box((2010, 1, 'A'), (2011, 3, 'A')))
    a = out['players']['A']
    assert a['l'][0] == 70.0                  # (10*1 + 30*2) / 40 minutes, per 40
    assert a['m'][0] == 40.0 and a['p'][0] == 70 and a['g'] == 2
    assert a['l'][1] is None and a['last'] is None


def test_list_needs_both_minutes_and_points():
    def one(minutes, pts):
        return game(1, {'A': ([minutes * 60] + [0] * 8, nine(b0=pts))})
    assert list(sc.payload([one(2500, 1000)], box())['players']) == ['A']
    assert sc.payload([one(2499, 1000)], box())['players'] == {}
    assert sc.payload([one(2500, 999)], box())['players'] == {}


def test_games_out_are_his_box_games_without_court_times(monkeypatch):
    monkeypatch.setattr(sc, 'MIN_MINUTES', 0)
    monkeypatch.setattr(sc, 'MIN_POINTS', 0)
    games = [game(1, {'A': ([600] * 9, nine(b0=2))}), game(2, {'A': ([600] * 9, nine(b0=2))}, approx=True)]
    a = sc.payload(games, box((2010, 1, 'A'), (2010, 2, 'A'), (2010, 3, 'A'), (2010, 4, 'A', 0, 0, 0),
                              (2011, 1, 'A')))['players']['A']
    assert a['out'] == 2 and a['early'] is True
    # a game without a box score counts and `out` cannot go below zero
    a = sc.payload(games, box())['players']['A']
    assert a['out'] == 0 and a['g'] == 2


def test_no_free_throws_and_no_overtime_give_zeros_not_errors(monkeypatch):
    monkeypatch.setattr(sc, 'MIN_MINUTES', 0)
    monkeypatch.setattr(sc, 'MIN_POINTS', 0)
    a = sc.payload([game(1, {'A': ([600] * 8 + [0], [2] * 8 + [0])})], box())['players']['A']
    assert a['f'] == a['p'] and a['m'][8] == 0 and a['p'][8] == 0 and len(a['l']) == 8 and len(a['lf']) == 8


# ── The test ──

def test_last_five_against_the_rest_with_its_standard_error(monkeypatch):
    monkeypatch.setattr(sc, 'MIN_MINUTES', 0)
    monkeypatch.setattr(sc, 'MIN_POINTS', 0)
    # One season, A and B only, each 5 minutes a game in block 1 and in block 8: 20 minutes of each block.
    sec = [300] + [0] * 6 + [300, 0]
    games = [game(1, {'A': (sec, nine(b0=2, b7=4)), 'B': (sec, nine(b0=4, b7=1))}),
             game(2, {'A': (sec, nine(b0=2, b7=2)), 'B': (sec, nine(b0=2, b7=1))})]
    a = sc.payload(games, box())['players']['A']
    # league: block 8 = 8 points / 20 minutes, block 1 = 10 / 20; A: x8 = 6, e8 = 10 * 0.4, xr = 4, er = 10 * 0.5
    last, rest = 6 / 4, 4 / 5
    err = [(4 - last * 2) / 4 - (2 - rest * 2.5) / 5, (2 - last * 2) / 4 - (2 - rest * 2.5) / 5]
    se = math.sqrt(sum(v * v for v in err))
    assert a['l'][7] == 16.0 and a['l'][0] == 20.0
    assert a['last'] == [24.0, round(rest * 16, 1), round(1.96 * se * 16, 1)]


def test_marks_come_from_mark_beyond(monkeypatch):
    monkeypatch.setattr(sc, 'MIN_MINUTES', 0)
    monkeypatch.setattr(sc, 'MIN_POINTS', 0)
    seen = []

    def fake(rows):
        seen.extend(rows)
        for r in rows:
            r['beyond'] = True
    monkeypatch.setattr(shot_quality, 'mark_beyond', fake)
    sec = [300] + [0] * 6 + [300, 0]
    out = sc.payload([game(1, {'Z': (sec, nine(b0=1, b7=9)), 'A': (sec, nine(b0=9, b7=1))})], box())
    assert {r['xpts'] for r in seen} == {0} and all(r['var'] >= 0 for r in seen)
    assert out['marked'] == [['A', 'NAME, A', -1], ['Z', 'NAME, Z', 1]] and out['listed'] == 2
    assert out['players']['A']['beyond'] is True


def test_two_clubs_and_a_changed_name_are_one_row_with_the_latest_name(monkeypatch):
    monkeypatch.setattr(sc, 'MIN_MINUTES', 0)
    monkeypatch.setattr(sc, 'MIN_POINTS', 0)
    g1 = game(1, {'A': ([600] * 9, nine(b0=2))})
    g2 = game(2, {'A': ([600] * 9, nine(b0=2))}, season=2012)
    g2['players'] = [('A', 'NEW, NAME', *g2['players'][0][2:])]
    out = sc.payload([g2, g1], box())
    assert out['players']['A']['g'] == 2 and out['season'] == 2012
    assert sc.names([g2, g1]) == {'A': 'NEW, NAME'}


def test_file_order_does_not_matter():
    games = [game(g, {c: ([600] * 9, [g] * 9) for c in 'ABC'}, season=s) for s in (2010, 2011) for g in (1, 2, 3)]
    b = box(*[(2010, 1, c, 2, 3, 10) for c in 'ABC'])
    flipped = [dict(g, players=g['players'][::-1]) for g in games[::-1]]
    assert sc.payload(games, b) == sc.payload(flipped, b.iloc[::-1])


# ── check ──

def career(season, gc, last, early):
    """One game in which every regulation block of A and of the league's other player B is 100 minutes."""
    return game(gc, {'A': ([6000] * 8 + [0], [early] * 7 + [last] + [0]),
                     'B': ([6000] * 8 + [0], [100] * 8 + [0])}, season=season)


def test_check_on_constructed_seasons_leaves_the_open_one_out():
    games = []
    for s in (2010, 2011, 2012, 2013):
        for gc in range(1, 6):
            games.append(career(s, gc, 200, 100))       # A scores late
    b = box(*[(s, 1, c, ast, 5, 100) for s in (2010, 2011, 2012, 2013) for c, ast in (('A', 9), ('B', 1))])
    out = sc.payload(games, b, open_season=2013)
    check = out['check']
    assert check['listed'] == 2 and (check['from'], check['to']) == (2010, 2012)
    fade = check['fade']
    # A's seasons 2011 and 2012 follow a listed career above its range (B's career is below)
    assert fade['n'] == 2 and fade['players'] == 1 and fade['again'] == 1.0 and fade['all_above'] == 0.5
    assert fade['then'] > 0 and fade['now'] > 0
    assert check['season_r'][1] == 4                    # two players, two pairs of completed seasons each
    assert len(check['league']['all']) == 8 and len(check['league']['field']) == 8
    assert out['season'] == 2013 and out['players']['A']['g'] == 20
    assert sc.payload(games, b)['check']['season_r'][1] == 6


def test_check_role_is_the_correlation_with_assists_and_rebounds(monkeypatch):
    monkeypatch.setattr(sc, 'MIN_MINUTES', 0)
    monkeypatch.setattr(sc, 'MIN_POINTS', 0)
    sec = [600] * 8 + [0]
    games = [game(1, {c: (sec, [10] * 7 + [late, 0]) for c, late in (('A', 2), ('B', 10), ('C', 30))})]
    b = box((2010, 1, 'A', 1, 9, 10), (2010, 1, 'B', 5, 5, 10), (2010, 1, 'C', 9, 1, 10))
    role = sc.payload(games, b)['check']['role']
    assert role['ast'] > 0.9 and role['reb'] < -0.9


def test_check_of_nothing_is_empty_not_an_error():
    out = sc.payload([game(1, {'A': ([600] * 9, nine(b0=2))})], box(), open_season=2010)
    check = out['check']
    assert check['listed'] == 0 and check['season_r'] == [None, 0] and check['fade']['n'] == 0
    assert check['role'] == {'ast': None, 'reb': None} and check['fade']['then'] is None


def test_points_of_a_player_timed_at_zero_seconds_still_count(monkeypatch):
    # minute-only play-by-play can put a basket in a game where the rotation gives him no time
    monkeypatch.setattr(sc, 'MIN_MINUTES', 0)
    monkeypatch.setattr(sc, 'MIN_POINTS', 0)
    games = [game(1, {'A': ([600] * 8 + [0], nine(b0=2))}), game(2, {'A': ([0] * 9, nine(b3=3)), 'B': ([0] * 9, nine())})]
    a = sc.payload(games, box((2010, 1, 'A'), (2010, 2, 'A')))['players']['A']
    assert sum(a['p']) == 5 and a['g'] == 2 and a['out'] == 0


# ── What the marks rest on: free throws ──

def test_kept_counts_the_marks_that_stand_without_free_throws(monkeypatch):
    monkeypatch.setattr(sc, 'MIN_MINUTES', 0)
    monkeypatch.setattr(sc, 'MIN_POINTS', 0)

    def line(late):
        return [6000] * 8 + [0], [100] * 7 + [late, 0]
    games = []
    for gc, wobble in enumerate((-10, 10, -5, 5), start=1):
        # A: late only from the line; B: late from the line, fewer field points late; C: late from the field too
        players = {c: (line(200 + wobble)[0], line(200 + wobble)[1], line(late_field + wobble)[1])
                   for c, late_field in (('A', 100), ('B', 40), ('C', 200))}
        flat = [10000] * 7 + [10000 + 500 * wobble, 0]   # the league's bulk, far too uneven to be marked
        players['F'] = ([600000] * 8 + [0], flat, flat)
        games.append(game(gc, players))
    out = sc.payload(games, box())
    assert [(m[0], m[2]) for m in out['marked']] == [('A', 1), ('B', 1), ('C', 1)]
    assert out['kept'] == 1
    assert out['check']['kept'] == 1 and out['check']['kept_more'] == 1
    assert sc.payload(games, box(), open_season=2010)['check']['kept'] == 0


# ── check must not see more than it says ──

EARLY, FLAT = 100, [6000] * 8 + [0]


def mirrored(season, gc, lates):
    """`lates` = {code: points in the last block}. Every block is 100 minutes and 100 points, except the last of `code`;
    its mirror scores 200 less that there, so the league is one point a minute in every block of every season and a
    player's difference is (late - 100) / 100."""
    players = {}
    for code, late in lates.items():
        players[code] = (FLAT, [EARLY] * 7 + [late, 0])
        players[code + "'"] = (FLAT, [EARLY] * 7 + [200 - late, 0])
    return game(gc, players, season=season)


def fade_world():
    """Eight games a season. T turns late only in 2012; U is late all along (0.4, 0.6, 1.0); V is late by less than
    luck gives (games of 200 and 20 points); W has two games, too few to be listed, before its first full season."""
    games = []
    for season, t, u in ((2010, 100, 140), (2011, 100, 160), (2012, 200, 200)):
        for gc in range(1, 9):
            lates = {'T': t, 'U': u, 'V': 200 if gc % 2 else 20}
            if season == 2011 or (season == 2010 and gc <= 2):
                lates['W'] = 150
            games.append(mirrored(season, gc, lates))
    return games


def test_the_fade_looks_only_at_what_came_before_each_season(monkeypatch):
    monkeypatch.setattr(sc, 'MIN_MINUTES', 2000)
    monkeypatch.setattr(sc, 'MIN_POINTS', 1000)
    fade = sc.payload(fade_world(), box())['check']['fade']
    # only U: in 2011 after a career of +0.4 (now +0.6), in 2012 after one of +0.5 (now +1.0)
    assert fade == {'n': 2, 'players': 1, 'then': 0.45, 'now': 0.8, 'again': 1.0,
                    # 2011: U and V above zero of T, U, V and their mirrors; 2012: T, U and V
                    'all_above': 0.42}


def test_the_open_season_changes_nothing_in_check(monkeypatch):
    monkeypatch.setattr(sc, 'MIN_MINUTES', 100)   # X, who plays only in the open season, is under it before
    monkeypatch.setattr(sc, 'MIN_POINTS', 0)
    games = fade_world()
    rows = [(s, 1, c, ast, reb, 100) for s in (2010, 2011, 2012)
            for c, ast, reb in (('T', 2, 8), ('U', 9, 1), ('V', 5, 5), ('W', 4, 4))]
    # an open season that turns everything round, with a player of its own
    wild = [game(gc, {c: (FLAT, [1] * 7 + [late, 0]) for c, late in (('T', 900), ('U', 0), ('V', 700), ('X', 500))},
                 season=2013) for gc in range(1, 9)]
    later = [(2013, 1, c, ast, reb, 100) for c, ast, reb in (('T', 90, 0), ('U', 0, 90), ('V', 0, 50), ('X', 40, 40))]
    want = sc.payload(games, box(*rows))['check']
    assert sc.payload(games + wild, box(*rows, *later), open_season=2013)['check'] == want
    assert want['role']['ast'] is not None and want['season_r'][1] > 3 and want['to'] == 2012
