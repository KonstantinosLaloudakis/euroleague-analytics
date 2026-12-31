"""Who is fouled by the defence's foul count: matching, the usual share, the step at the limit (made-up fouls)."""
import json

import numpy as np
import pandas as pd
import pytest

import foul_targets as T
from season_config import COMPLETED_SEASONS

FIRST = COMPLETED_SEASONS[0]
FIVE = {'AAA': ('a1', 'a2', 'a3', 'a4', 'a5'), 'BBB': ('b1', 'b2', 'b3', 'b4', 'b5')}


def game(rows, five=None):
    """rows: (playtype, team, player, clock) in quarter 1, or with a quarter at the end."""
    out = []
    for r in rows:
        ptype, team, player, clock = r[:4]
        out.append({'PLAYTYPE': ptype + ' ', 'CODETEAM': team, 'PLAYER_ID': player and f'P{player}', 'PLAYER': player,
                    'MARKERTIME': clock, 'PERIOD': r[4] if len(r) > 4 else 1})
    fives = {**FIVE, **(five or {})}
    return pd.DataFrame(out), {t: [f] * len(out) for t, f in fives.items()}


def drawn(rows, five=None):
    return [(d['team'], d['player'], d['before'], d['offensive']) for d in T.drawn_fouls(*game(rows, five))]


def test_a_foul_drawn_carries_the_other_teams_fouls_before_it():
    assert drawn([('CM', 'BBB', 'b1', '09:00'), ('RV', 'AAA', 'a1', '09:00'),
                  ('OF', 'BBB', 'b2', '08:00'), ('RV', 'AAA', 'a2', '08:00'),
                  ('CM', 'AAA', 'a1', '07:30'), ('RV', 'BBB', 'b1', '07:30'),
                  ('CM', 'BBB', 'b1', '07:00'), ('RV', 'AAA', 'a3', '07:00')]) == [
        ('AAA', 'a1', 0, False), ('AAA', 'a2', 1, True), ('BBB', 'b1', 0, False), ('AAA', 'a3', 2, False)]


def test_a_foul_nobody_drew_counts_and_a_bench_foul_does_not():
    assert drawn([('CM', 'BBB', 'b1', '09:00'), ('C', 'BBB', None, '08:30'), ('CM', 'BBB', 'b1', '08:00'),
                  ('RV', 'AAA', 'a1', '08:00')]) == [('AAA', 'a1', 1, False)]


def test_two_fouls_at_one_clock_are_matched_once_each():
    assert drawn([('CM', 'BBB', 'b1', '09:00'), ('RV', 'AAA', 'a1', '09:00'), ('CM', 'BBB', 'b2', '09:00'),
                  ('RV', 'AAA', 'a2', '09:00')]) == [('AAA', 'a1', 0, False), ('AAA', 'a2', 1, False)]


def test_a_new_quarter_starts_at_zero_and_overtime_is_left_out():
    assert drawn([('CM', 'BBB', 'b1', '09:00'), ('RV', 'AAA', 'a1', '09:00'), ('CM', 'BBB', 'b1', '09:00', 2),
                  ('RV', 'AAA', 'a1', '09:00', 2), ('CM', 'BBB', 'b1', '04:00', 5),
                  ('RV', 'AAA', 'a1', '04:00', 5)]) == [('AAA', 'a1', 0, False)] * 2


@pytest.mark.parametrize('five', [None, ('a2', 'a3', 'a4', 'a5', 'a6')])
def test_without_a_full_five_that_holds_the_player_it_is_left_out(five):
    assert drawn([('CM', 'BBB', 'b1', '09:00'), ('RV', 'AAA', 'a1', '09:00')], {'AAA': five}) == []


def test_a_drawn_foul_without_a_foul_near_it_is_left_out():
    assert drawn([('CM', 'BBB', 'b1', '09:00'), ('RV', 'AAA', 'a1', '08:00')]) == []


def season(seed, year, moved=0.0, games=120):
    """Fouls on two fives of two guards, two forwards and a center; a guard's weight falls by `moved` at the limit."""
    rng = np.random.default_rng(seed)
    kinds = {'a1': 'Guard', 'a2': 'Guard', 'a3': 'Forward', 'a4': 'Forward', 'a5': 'Center'}
    usual = np.array([.3, .2, .15, .15, .2])
    rows = []
    for gc in range(1, games + 1):
        for per in (1, 2, 3):
            for before in range(7):
                w = usual.copy()
                if before >= 4:
                    w = w + moved * np.array([-.5, -.5, 0, 0, 1])
                rows.append({'gc': gc, 'team': 'AAA', 'player': f'a{rng.choice(5, p=w) + 1}', 'five': FIVE['AAA'],
                             'per': per, 'left': int(rng.integers(0, 120)), 'before': before, 'offensive': False})
    return {'season': year, 'drawn': rows, 'positions': kinds}


MODEL = {'season': FIRST, 'agree': 79.0}


def test_a_shift_put_in_is_found_at_the_limit_only():
    found = T.shift([season(1, FIRST, .1), season(2, FIRST + 1, .1)], MODEL)
    step = {s['a']: s for s in found['steps']}
    assert list(step) == list(range(6))
    for name, sign in (('Guard', -1), ('Center', 1)):
        at = step[3][name]
        assert abs(at['v'] - sign * 10) < at['e'] + 1 and sign * at['v'] > at['e'] > 0
        assert all(abs(step[a][name]['v']) < 2 * step[a][name]['e'] for a in (0, 1, 2, 4, 5))
    assert found['n'] == 2 * 120 * 3 * 7 and found['agree'] == 79.0
    three, four = found['share'][3], found['share'][4]
    assert (three['k'], four['k']) == (3, 4) and three['Guard'] - four['Guard'] > 6 < four['Center'] - three['Center']
    assert all(sum(s[p] for p in T.POSITIONS) == pytest.approx(100, abs=.2) for s in found['share'])


def test_no_shift_is_not_found():
    at = T.shift([season(3, FIRST), season(4, FIRST + 1)], MODEL)['steps'][3]
    assert all(abs(at[p]['v']) < 1.6 * at[p]['e'] for p in T.POSITIONS)


def test_what_is_left_out_of_the_shift():
    one = season(5, FIRST)
    more = [dict(one['drawn'][0], offensive=True), dict(one['drawn'][0], per=4, left=120),
            dict(one['drawn'][0], five=('a1', 'a2', 'a3', 'a4', 'zz'))]
    n = T.shift([one], MODEL)['n']
    assert T.shift([{**one, 'drawn': one['drawn'] + more}], MODEL)['n'] == n
    assert T.shift([{**one, 'drawn': one['drawn'] + [dict(one['drawn'][0], per=4, left=121)]}], MODEL)['n'] == n + 1


def test_nothing_to_measure():
    assert T.shift([], MODEL) is None
    assert T.shift([{'season': FIRST}], MODEL) is None
    assert T.shift([{**season(1, FIRST), 'drawn': []}], MODEL) is None


def test_positions_follow_the_play():
    model = json.loads(open(T.MODEL_PATH, encoding='utf-8').read())
    base = {c: 0 for c in ('fg2a', 'fg3a', 'ast', 'oreb', 'dreb', 'blk', 'stl', 'tov', 'pf')}
    lines = []
    for i in range(40):
        lines.append({**base, 'player_id': f'g{i} ', 'minutes': 800, 'fg3a': 130, 'ast': 110, 'oreb': 6, 'dreb': 45,
                      'blk': 1, 'stl': 25, 'tov': 45, 'fg2a': 100, 'pf': 45})
        lines.append({**base, 'player_id': f'c{i}', 'minutes': 800, 'fg3a': 2, 'ast': 18, 'oreb': 65, 'dreb': 100,
                      'blk': 30, 'stl': 12, 'tov': 35, 'fg2a': 160, 'pf': 75})
    box = pd.DataFrame(lines)
    box['reb'] = box['oreb'] + box['dreb']
    found = T.positions(box, model)
    assert found['g0'] == 'Guard' and found['c0'] == 'Center' and len(found) == 80


def test_the_model_file():
    model = json.loads(open(T.MODEL_PATH, encoding='utf-8').read())
    assert sorted(model['classes']) == sorted(T.POSITIONS)
    assert model['agree'] > 70 and model['swapped'] < 2 and model['n'] > 150
    assert len(model['coef']) == 3 and all(len(c) == len(T.STYLE) == len(model['mean']) for c in model['coef'])
