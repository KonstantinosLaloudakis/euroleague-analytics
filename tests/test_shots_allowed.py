"""Numbers of "Opponents' shots with him on court" (On/Off page), on made-up shots."""
import numpy as np
import pandas as pd
import pytest

import shots_allowed as sa
import teammate_shots as ts
from tests.test_teammate_shots import AWAY, HOME, box_rows, level, lineup_rows, shot_rows

OURS = ('P', 'B', 'C', 'D', 'E')
BENCH = ('Q', 'B', 'C', 'D', 'E')         # the same without P
THEIRS = ('X', 'Y', 'Z', 'V', 'W')


def shots(rows, club='AAA'):
    """Shots against `club`. rows: (game, shooter, P on court, xpts, points[, zone])."""
    out = []
    for i, (gc, code, on, x, points, *zone) in enumerate(rows):
        out.append({'gc': gc, 'num': i, 'action': '2FGA', 'code': code, 'team': 'OPP', 'five': THEIRS,
                    'opp': club, 'against': OURS if on else BENCH, 'xpts': x, 'pts': points,
                    'zone': zone[0] if zone else 'mid'})
    return pd.DataFrame(out)


BY_HAND = [(1, 'X', True, 1.2, 3, 'rim'), (1, 'X', False, 0.8, 0), (2, 'X', True, 1.0, 0), (2, 'X', False, 1.0, 2)]


@pytest.fixture
def small(monkeypatch):
    monkeypatch.setattr(ts, 'MIN_SHOTS', 1)


def season_totals(season, players, names=None):
    return {season: {c: {'name': (names or {}).get(c, f'NAME, {c}'), 'clubs': t} for c, t in players.items()}}


def line(on=2000, off=2000, w=1000.0, p=(0.0, 100.0), q=(0.0, 25.0), rim=(0.0, 25.0), g=30):
    """A club-season's totals: lift = a / w, se = sqrt(v) / w."""
    return {'on': on, 'off': off, 'g': g, 'w': w, 'p': list(p), 'q': list(q), 'rim': list(rim)}


def test_one_opposing_shooter_by_hand(small):
    t = sa.club_seasons(shots(BY_HAND))['P']['AAA']
    assert list(t) == ['on', 'off', 'g', 'w', 'p', 'q', 'rim']
    assert (t['on'], t['off'], t['g'], t['w']) == (2, 2, 2, 1.0)
    assert t['q'][0] / t['w'] == pytest.approx(0.2)
    assert t['p'][0] / t['w'] == pytest.approx(0.5)
    assert t['rim'][0] / t['w'] == pytest.approx(0.5)


def test_the_defending_five_is_the_other_clubs():
    rows = lineup_rows([(1, 5, '2FGM', 'PH1', 'HOM', HOME, AWAY, 2, 0, 1, '09:00'),
                        (1, 6, '2FGM', 'PV1', 'AWY', HOME, AWAY, 2, 2, 1, '08:00')])
    out, _ = ts.match(shot_rows((1, 5, '2FGM', 'H1'), (1, 6, '2FGM', 'V1')), rows, box_rows(), {}, level, sides=True)
    assert list(out['opp']) == ['AWY', 'HOM']
    assert list(out['against']) == [('V1', 'V2', 'V3', 'V4', 'V5'), ('H1', 'H2', 'H3', 'H4', 'H5')]


def test_match_without_sides_is_as_before():
    rows = lineup_rows([(1, 5, '2FGM', 'PH1', 'HOM', HOME, AWAY, 2, 0, 1, '09:00')])
    shot = shot_rows((1, 5, '2FGM', 'H1'))
    plain, count = ts.match(shot, rows, box_rows(), {}, level)
    sided, same = ts.match(shot, rows, box_rows(), {}, level, sides=True)
    assert list(plain.columns) == ['gc', 'num', 'action', 'code', 'xpts', 'pts', 'zone', 'team', 'five', 'status',
                                   'garbage']
    pd.testing.assert_frame_equal(plain, sided.drop(columns=['opp', 'against']))
    assert count == same


def test_a_players_own_shots_and_his_teammates_never_count(small):
    before = sa.club_seasons(shots(BY_HAND))['P']
    more = shots(BY_HAND)
    ours = pd.DataFrame([{'gc': 1, 'num': 90 + i, 'action': '2FGM', 'code': code, 'team': 'AAA', 'five': OURS,
                          'opp': 'OPP', 'against': THEIRS, 'xpts': 3.0, 'pts': 3, 'zone': 'rim'}
                         for i, code in enumerate(('P', 'B'))])
    after = sa.club_seasons(pd.concat([more, ours], ignore_index=True))
    assert after['P'] == before and 'AAA' in after['Q'] and 'OPP' not in after['P']


def _random_club(rng, n, effect=0.0, games=30, club='AAA'):
    """n opponents' shots by six shooters of different quality, P on court for about half of them."""
    on = rng.random(n) < .5
    who = rng.integers(0, 6, n)
    points = 2 * (rng.random(n) < .35 + .04 * who) + effect * on
    return shots([(int(gc), THEIRS[w % 5] if w < 5 else 'U', bool(o), float(x), float(p))
                  for gc, w, o, x, p in zip(rng.integers(1, games + 1, n), who, on, rng.random(n), points)], club)


def test_a_planted_effect_comes_back():
    frame = _random_club(np.random.default_rng(1), 6000, effect=0.10)
    out = sa.payload(season_totals(2012, {'P': sa.club_seasons(frame)['P']}))
    d, r = out['players']['P']['pts'][:2]
    assert d - r <= 5.0 <= d + r and r < 5.0


def test_no_effect_is_marked_rarely(monkeypatch):
    monkeypatch.setattr(ts, 'LISTED', 1500)       # 4,000 shots over 300 games each, a long career's size
    rng = np.random.default_rng(7)
    players = {f'P{i:03}': sa.club_seasons(_random_club(rng, 4000, games=300))['P'] for i in range(200)}
    out = sa.payload(season_totals(2012, players))
    assert out['listed'] == 200
    outside = sum(abs(p['pts'][0]) > p['pts'][1] for p in out['players'].values())
    assert outside <= 0.08 * 200     # about 5% is expected: a bound right there would fail for most seeds
    assert len(out['marked']['pts']) <= 1


def test_payload_shape_and_rounding():
    players = {'UP': {'AAA': line(p=(200, 100), q=(-20.2, 25), rim=(-0.004, 25))},
               'DOWN': {'BBB': line(p=(-0.9, 100), q=(0.9, 25), rim=(-60, 25))},
               'FEW': {'CCC': line(on=1999)}}
    out = sa.payload(season_totals(2012, players, {'UP': 'ZED, A', 'DOWN': 'ABLE, B'}))
    assert list(out) == ['season', 'listed', 'min', 'players', 'marked', 'check']
    assert (out['season'], out['listed'], out['min']) == (2012, 2, 2000)
    # pts and q per 50, rim per 100; per 50: 50 * 1.96 * sqrt(100) / 1000 = 0.98
    assert out['players']['UP'] == {'on': 2000, 'off': 2000, 'pts': [10.0, 1.0, 1], 'q': [-1.0, 0.5, 1],
                                    'rim': [0.0, 1.0]}
    assert out['players']['DOWN'] == {'on': 2000, 'off': 2000, 'pts': [0.0, 1.0], 'q': [0.0, 0.5],
                                      'rim': [-6.0, 1.0, 1]}
    assert '-0.0,' not in str(out['players']) and '-0.0]' not in str(out['players'])
    assert out['marked'] == {'pts': [['UP', 'ZED, A', 1]], 'q': [['UP', 'ZED, A', -1]],
                             'rim': [['DOWN', 'ABLE, B', -1]]}


def test_check_leaves_the_open_season_out():
    def a(x, **k):
        return line(p=(x, 100), q=(x / 2, 25), rim=(x / 4, 25), **k)
    totals = {}
    for season, players in ((2012, {'A': {'AAA': a(100)}, 'B': {'BBB': a(2)}}),
                            (2013, {'A': {'AAA': a(60)}, 'B': {'BBB': a(-2)}}),
                            (2014, {'A': {'ZZZ': a(20)}, 'B': {'BBB': a(1)}, 'C': {'CCC': a(9, on=299, off=300)}}),
                            (2015, {'A': {'ZZZ': a(9000)}, 'B': {'BBB': a(9000)}})):
        totals.update(season_totals(season, players))
    out = sa.payload(totals, 2015)
    check = out['check']
    assert list(check) == ['from', 'to', 'listed', 'pts', 'q', 'rim']
    assert (check['from'], check['to'], check['listed']) == (2012, 2014, 2)
    assert list(check['pts']) == ['marked', 'up', 'spread', 'season_r', 'halves']
    assert (check['pts']['marked'], check['pts']['up']) == (1, 1)
    # lifts per 50 of A and B are 3 and 1 / 60, the luck of each 0.5 / sqrt(3)
    spread = np.sqrt(np.var([3.0, 1 / 60], ddof=1) - 0.25 / 3)
    assert check['pts']['spread'] == round(float(spread), 1)
    assert check['pts']['season_r'][1] == 4
    r = np.corrcoef([100, 60, 2, -2], [60, 20, -2, 1])[0, 1]
    assert check['pts']['season_r'][0] == round(float(r), 2)
    # halves: 2013 against 2012 and 2014; only A and B have 2000 on each side in both
    assert check['pts']['halves'] == [None, 2]
    assert sa.payload(totals)['check']['to'] == 2015
    assert out['players']['A']['pts'][0] > 100                  # the card itself counts the open season


def test_halves_compare_odd_with_even_seasons():
    lifts = {'A': (10, 30), 'B': (20, 20), 'C': (30, 40)}
    totals = {}
    for i, season in enumerate((2012, 2013)):
        totals.update(season_totals(season, {c: {'AAA': line(p=(x[i], 100))} for c, x in lifts.items()}))
    check = sa.payload(totals)['check']
    r = float(np.corrcoef([30, 20, 40], [10, 20, 30])[0, 1])
    assert check['pts']['halves'] == [round(r, 2), 3]


def test_the_measures_are_marked_each_on_its_own():
    out = sa.payload(season_totals(2012, {'A': {'AAA': line(q=(30, 25))}}))
    assert out['marked'] == {'pts': [], 'q': [['A', 'NAME, A', 1]], 'rim': []}
    p = out['players']['A']
    assert len(p['q']) == 3 and len(p['pts']) == len(p['rim']) == 2


def test_an_empty_history_has_no_figures_to_quote():
    out = sa.payload({2012: {}}, 2012)
    assert (out['season'], out['listed'], out['players']) == (2012, 0, {})
    assert out['check']['from'] is None
    assert out['check']['q'] == {'marked': 0, 'up': 0, 'spread': None, 'season_r': [None, 0], 'halves': [None, 0]}
