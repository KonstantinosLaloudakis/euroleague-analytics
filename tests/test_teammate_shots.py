"""Numbers of "Better shots for teammates" (On/Off page), on small hand-made shots."""
import math

import numpy as np
import pandas as pd
import pytest

import teammate_shots as ts

FIVE = ('P', 'X', 'Y', 'M', 'N')
BENCH = ('Q', 'X', 'Y', 'M', 'N')          # the same without P


def shots(rows, team='AAA'):
    """rows: (game, shooter, P on court, xpts[, zone[, points]])."""
    out = []
    for i, (gc, code, on, x, *rest) in enumerate(rows):
        zone = rest[0] if rest else 'mid'
        out.append({'gc': gc, 'num': i, 'action': '2FGA', 'code': code, 'team': team,
                    'five': FIVE if on else BENCH, 'xpts': x, 'pts': rest[1] if len(rest) > 1 else 0, 'zone': zone})
    return pd.DataFrame(out)


BY_HAND = [(1, 'X', True, 1.2, 'rim'), (1, 'X', False, 0.8, 'three'), (2, 'X', True, 1.0), (2, 'X', False, 1.0)]


@pytest.fixture
def small(monkeypatch):
    monkeypatch.setattr(ts, 'MIN_SHOTS', 1)


def of(totals, player='P', club='AAA'):
    return totals[player][club]


def test_one_teammate_by_hand(small):
    t = of(ts.club_seasons(shots(BY_HAND)))
    assert (t['on'], t['off'], t['g'], t['w']) == (2, 2, 2, 1.0)
    assert t['q'][0] == pytest.approx(0.2)                      # lift = a / w
    assert t['q'][1] == pytest.approx(0.04)                     # game scores +0.1 and -0.1, times 2 / 1
    assert t['rim'][0] == pytest.approx(0.5) and t['three'][0] == pytest.approx(-0.5)


def test_payload_of_the_hand_case(small, monkeypatch):
    monkeypatch.setattr(ts, 'LISTED', 2)
    out = ts.payload(season_totals(2012, ts.club_seasons(shots(BY_HAND))), None)
    p = out['players']['P']
    assert p == {'d': 10.0, 'r': 19.6, 'on': 2, 'off': 2, 'rim': 50.0, 'three': -50.0, 'mid': 0.0}
    assert str(p['mid']) == '0.0'                               # never -0.0


def test_zones_keep_two_decimals_so_that_the_card_rounds_once():
    out = ts.payload(season_totals(2012, {'A': {'AAA': line(w=900, rim=4.45, three=-1.1)}}), None)
    p = out['players']['A']
    assert (p['rim'], p['three'], p['mid']) == (0.49, -0.12, -0.37)


def test_the_lift_is_that_of_a_regression_with_a_dummy_per_shooter(small):
    rng = np.random.default_rng(3)
    rows = [(int(rng.integers(1, 9)), str(rng.choice(['X', 'Y', 'M'])), bool(rng.random() < .6),
             float(rng.random()), str(rng.choice(['rim', 'mid', 'three'])), int(rng.integers(0, 4)))
            for _ in range(400)]
    frame = shots(rows)
    t = of(ts.club_seasons(frame))
    on = np.array([r[2] for r in rows], dtype=float)
    dummies = np.stack([(frame['code'] == c).to_numpy(dtype=float) for c in ('X', 'Y', 'M')], axis=1)
    design = np.column_stack([dummies, on])

    def fit(values):
        return np.linalg.lstsq(design, values, rcond=None)[0]

    for key, values in (('q', frame['xpts']), ('rim', frame['zone'] == 'rim'), ('three', frame['zone'] == 'three'),
                        ('k', frame['pts'] - frame['xpts'])):
        values = values.to_numpy(dtype=float)
        assert t[key][0] / t['w'] == pytest.approx(fit(values)[-1], abs=1e-5), key
        # the error from the same residuals, one score per game
        residual = values - design @ fit(values)
        x = on - dummies @ np.linalg.lstsq(dummies, on, rcond=None)[0]
        scores = pd.Series(x * residual).groupby(frame['gc']).sum()
        g = len(scores)
        assert t[key][1] == pytest.approx((scores ** 2).sum() * g / (g - 1), rel=1e-5), key


def test_his_own_shots_and_games_he_missed_change_nothing(small):
    before = of(ts.club_seasons(shots(BY_HAND)))
    more = BY_HAND + [(1, 'P', True, 3.0, 'rim'), (2, 'P', True, 0.0), (3, 'X', False, 3.0, 'rim')]
    assert of(ts.club_seasons(shots(more))) == before


def test_a_game_in_which_he_only_shot_himself_is_still_one_of_his(small):
    t = of(ts.club_seasons(shots(BY_HAND + [(3, 'P', True, 1.0), (3, 'X', False, 0.5)])))
    assert (t['off'], t['g']) == (3, 3)


def test_a_teammate_seen_only_with_him_adds_shots_and_nothing_else(small):
    before = of(ts.club_seasons(shots(BY_HAND)))
    after = of(ts.club_seasons(shots(BY_HAND + [(1, 'Y', True, 2.0, 'rim'), (2, 'Y', True, 0.1)])))
    assert after['on'] == before['on'] + 2 and after['off'] == before['off']
    for key in ('w', 'q', 'rim', 'three', 'k'):
        assert after[key] == before[key], key


@pytest.mark.parametrize('on, off, entered', [(150, 150, True), (149, 150, False), (150, 149, False)])
def test_a_club_season_needs_150_shots_with_and_without_him(on, off, entered):
    rows = [(1 + i % 5, 'X', i < on, 1.0 + (i % 3) / 10) for i in range(on + off)]
    assert ('P' in ts.club_seasons(shots(rows))) is entered


def test_the_order_of_the_rows_does_not_matter(small):
    frame = shots(BY_HAND * 3)
    frame['num'] = range(len(frame))
    assert ts.club_seasons(frame.sample(frac=1, random_state=1)) == ts.club_seasons(frame)


def test_points_are_a_measure_that_can_be_asked_for(small):
    frame = shots([(1, 'X', True, 1.0, 'rim', 3), (1, 'X', False, 1.0, 'mid', 1)])
    t = of(ts.club_seasons(frame, measures=('p', 'rim')))
    assert list(t) == ['on', 'off', 'g', 'w', 'p', 'rim'] and t['p'][0] == pytest.approx(1.0)
    assert list(of(ts.club_seasons(frame))) == ['on', 'off', 'g', 'w', 'q', 'rim', 'three', 'k']


# ── Careers ──

def line(on=2000, off=2000, w=800.0, q=16.0, v=4.0, rim=8.0, three=-2.4, k=0.0, g=30):
    """A club-season's totals: lift = q / w, se = sqrt(v) / w."""
    return {'on': on, 'off': off, 'g': g, 'w': w, 'q': [q, v], 'rim': [rim, v], 'three': [three, v], 'k': [k, v]}


def season_totals(season, clubs_of, names=None):
    return {season: {c: {'name': (names or {}).get(c, f'NAME, {c}'), 'clubs': t} for c, t in clubs_of.items()}}


def career(*seasons):
    out = {}
    for s in seasons:
        out.update(s)
    return out


@pytest.mark.parametrize('on, off, listed', [(2000, 2000, True), (1999, 2000, False), (2000, 1999, False)])
def test_listed_needs_2000_shots_with_and_without_him(on, off, listed):
    out = ts.payload(season_totals(2012, {'A': {'AAA': line(on, off)}}), None)
    assert out['listed'] == (1 if listed else 0) and ('A' in out['players']) is listed
    assert out['min'] == 2000


def test_two_clubs_and_two_seasons_are_one_row_with_the_latest_name():
    totals = career(
        season_totals(2012, {'A': {'AAA': line(600, 700, w=300, q=3, v=1)}}, {'A': 'OLD, NAME'}),
        season_totals(2013, {'A': {'AAA': line(600, 600, w=200, q=8, v=1), 'BBB': line(900, 800, w=500, q=9, v=7)}},
                      {'A': 'NEW, NAME'}))
    out = ts.payload(totals, None)
    p = out['players']['A']
    assert (p['on'], p['off']) == (2100, 2100)
    assert p['d'] == pytest.approx(50 * 20 / 1000) and p['r'] == round(50 * 1.96 * 3 / 1000, 1)
    totals[2013]['A']['clubs']['BBB']['q'] = [200.0, 7]
    assert ts.payload(totals, None)['marked'] == [['A', 'NEW, NAME', 1]]
    assert out['season'] == 2013


def test_marks_go_through_the_shared_rule():
    clubs_of = {'UP': {'AAA': line(q=16, v=4)}, 'DOWN': {'AAA': line(q=-16, v=4)}, 'FLAT': {'AAA': line(q=1, v=4)},
                'NONE': {'AAA': line(w=0.0, q=0.0, v=0.0)}}       # nobody seen both with and without him
    out = ts.payload(season_totals(2012, clubs_of, {'UP': 'ZED, A', 'DOWN': 'ABLE, B'}), None)
    assert out['marked'] == [['DOWN', 'ABLE, B', -1], ['UP', 'ZED, A', 1]]
    assert out['players']['UP']['beyond'] and 'beyond' not in out['players']['FLAT']
    assert out['listed'] == 3 and 'NONE' not in out['players']
    # 1 in 20 by chance: z = 1.99 alone among the listed is marked, among many flat ones it is not
    edge = {'EDGE': {'AAA': line(q=3.98, v=4)}}
    assert ts.payload(season_totals(2012, edge), None)['marked']
    edge.update({f'F{i}': {'AAA': line(q=0.1, v=4)} for i in range(30)})
    assert not ts.payload(season_totals(2012, edge), None)['marked']


def checked():
    """Three finished seasons and an open one. A: well above the luck range; B: flat."""
    a = lambda q, **k: line(2000, 2000, w=1000, q=q, v=25, k=q / 2, **k)     # per 50: q / 20
    return career(
        season_totals(2012, {'A': {'AAA': a(40)}, 'B': {'BBB': a(2)}, 'C': {'CCC': line(299, 300, w=100, q=9)}}),
        season_totals(2013, {'A': {'AAA': a(20)}, 'B': {'BBB': a(-2)}, 'C': {'CCC': line(300, 300, w=100, q=9)}}),
        season_totals(2014, {'A': {'ZZZ': a(-10)}, 'B': {'BBB': a(1)}, 'C': {'CCC': line(300, 300, w=100, q=1)}}),
        season_totals(2015, {'A': {'ZZZ': a(500)}, 'B': {'BBB': a(500)}}))


def test_check_uses_completed_seasons_only():
    out = ts.payload(checked(), 2015)
    check = out['check']
    assert (check['from'], check['to']) == (2012, 2014)
    assert (check['listed'], check['marked'], check['up']) == (2, 1, 1)
    assert check['bar'] == {'min': 3000, 'listed': 2, 'marked': 1}
    # lifts per 50 of A and B are 50 / 60 and 1 / 3000; se per 50 is 50 * sqrt(75) / 3000
    lifts = [50 * 50 / 3000, 50 * 1 / 3000]
    assert check['spread'] == round(math.sqrt(np.var(lifts, ddof=1) - (50 * math.sqrt(75) / 3000) ** 2), 1)
    assert ts.payload(checked(), None)['check']['to'] == 2015
    assert out['players']['A']['d'] > 5                          # the card itself counts the open season


def test_check_season_pairs_and_what_followed():
    check = ts.payload(checked(), 2015)['check']
    # 300 and 300 a club-season: C's first one is a shot short, so his only pair is the last two
    assert check['season_r']['quality'][1] == 5
    assert check['season_r']['new_club'][1] == 1                 # A moved from AAA to ZZZ
    assert check['season_r']['making'][1] == 5
    r = np.corrcoef([.04, .02, .002, -.002, .09], [.02, -.01, -.002, .001, .01])[0, 1]
    assert check['season_r']['quality'][0] == round(float(r), 2)
    # A was listed and above his range before 2013 and 2014: 1.0 then 0.5, and 1.5 then -0.5; B never above
    fade = check['fade']
    assert (fade['n'], fade['players']) == (2, 1)
    assert fade['then'] == 1.75 and fade['now'] == 0.25 and fade['again'] == 0.5
    assert fade['all_above'] == 0.5                              # A 2013 up, B down then up, A 2014 down


def test_an_empty_or_one_season_history_has_no_figures_to_quote():
    out = ts.payload({2012: {}}, 2012)
    assert out['season'] == 2012 and out['listed'] == 0 and out['players'] == {} and out['marked'] == []
    assert out['check']['from'] is None and out['check']['season_r']['quality'] == [None, 0]
    assert out['check']['spread'] is None and out['check']['fade']['n'] == 0


# ── Matching the shots to the lineups ──

HOME = ['H1, A', 'H2, A', 'H3, A', 'H4, A', 'H5, A']
AWAY = ['V1, A', 'V2, A', 'V3, A', 'V4, A', 'V5, A']


def lineup_rows(rows):
    """rows: (game, number, playtype, code, team, home five, away five, score a, score b, period, clock)."""
    cols = ['Gamecode', 'NUMBEROFPLAY', 'PLAYTYPE', 'PLAYER_ID', 'CODETEAM', 'Lineup_HOM', 'Lineup_AWY',
            'POINTS_A', 'POINTS_B', 'PERIOD', 'MARKERTIME']
    df = pd.DataFrame(rows, columns=cols)
    df['PLAYER'] = [None if p is None else f'{p[1:]}, A' for p in df['PLAYER_ID']]
    for c in ('Lineup_HOM', 'Lineup_AWY'):
        df[c] = df[c].map(lambda v: None if v is None else str(v))
    return df


def shot_rows(*keys):
    return pd.DataFrame([{'Gamecode': g, 'NUM_ANOT': n, 'ID_ACTION': a, 'code': c, 'xpts': 1.0, 'pts': 2,
                          'zone': 'rim'} for g, n, a, c in keys])


def box_rows(games=(1,)):
    return pd.DataFrame([{'gamecode': g, 'team': team, 'player_name': name, 'player_id': name.split(',')[0]}
                         for g in games for team, five in (('HOM', HOME), ('AWY', AWAY)) for name in five])


def level(margins, secs):
    return np.full(len(margins), 0.5)


def test_a_shot_gets_the_codes_of_his_five():
    rows = lineup_rows([(1, 5, '2FGM', 'PH1', 'HOM', HOME, AWAY, 2, 0, 1, '09:00')])
    out, count = ts.match(shot_rows((1, 5, '2FGM', 'H1')), rows, box_rows(), {}, level)
    assert count == {'shots': 1, 'no_row': 0, 'no_lineup': 0, 'no_code': 0, 'matched': 1, 'garbage': 0}
    assert out.iloc[0]['team'] == 'HOM' and out.iloc[0]['five'] == ('H1', 'H2', 'H3', 'H4', 'H5')


def test_a_missing_row_lineup_or_name_leaves_the_shot_out_for_everybody():
    rows = lineup_rows([
        (1, 5, '2FGM', 'PH1', 'HOM', HOME, AWAY, 2, 0, 1, '09:00'),
        (1, 6, '2FGA', 'PH1', 'HOM', HOME[:4], AWAY, 2, 0, 1, '08:00'),
        (1, 7, '2FGA', 'PH1', 'HOM', HOME, None, 2, 0, 1, '07:00'),
        (1, 8, '2FGA', 'PH1', 'HOM', HOME[:4] + ['WHO, A'], AWAY, 2, 0, 1, '06:00'),
    ])
    keys = [(1, 5, '2FGM', 'H1'), (1, 6, '2FGA', 'H1'), (1, 7, '2FGA', 'H1'), (1, 8, '2FGA', 'H1'),
            (1, 9, '2FGA', 'H1'), (2, 5, '2FGM', 'H1')]
    out, count = ts.match(shot_rows(*keys), rows, box_rows(), {}, level)
    assert list(out['num']) == [5]
    assert count == {'shots': 6, 'no_row': 2, 'no_lineup': 2, 'no_code': 1, 'matched': 1, 'garbage': 0}


def test_a_name_without_a_box_score_takes_the_seasons_play_by_play_or_the_index():
    five = HOME[:3] + ['H9, A', 'OLD, A']
    rows = lineup_rows([(1, 5, '2FGM', 'PH1', 'HOM', five, AWAY, 2, 0, 1, '09:00'),
                        (2, 5, 'D', 'PH9', 'HOM', five, AWAY, 0, 0, 1, '09:00')])
    out, count = ts.match(shot_rows((1, 5, '2FGM', 'H1')), rows, box_rows(), {'OLD,A': '000123'}, level)
    assert out.iloc[0]['five'] == ('000123', 'H1', 'H2', 'H3', 'H9')


def test_garbage_time_is_matched_and_left_out():
    def decided(margins, secs):
        return np.where(np.abs(margins) >= 15, 0.999, 0.5)
    rows = lineup_rows([(1, 5, '2FGM', 'PH1', 'HOM', HOME, AWAY, 2, 0, 1, '09:00'),
                        (1, 6, '2FGM', 'PH1', 'HOM', HOME, AWAY, 40, 0, 4, '05:00'),
                        (1, 7, '2FGM', 'PH1', 'HOM', HOME, AWAY, 42, 0, 4, '04:00')])
    out, count = ts.match(shot_rows((1, 5, '2FGM', 'H1'), (1, 6, '2FGM', 'H1'), (1, 7, '2FGM', 'H1')), rows,
                          box_rows(), {}, decided)
    assert list(out['num']) == [5] and count['matched'] == 3 and count['garbage'] == 2


def test_a_five_with_an_unknown_opponent_or_one_code_twice_is_left_out():
    rows = lineup_rows([
        (1, 5, '2FGM', 'PH1', 'HOM', HOME, AWAY[:4] + ['WHO, A'], 2, 0, 1, '09:00'),
        (1, 6, '2FGA', 'PH1', 'HOM', HOME[:4] + ['TWIN, A'], AWAY, 2, 0, 1, '08:00'),
        (1, 7, '2FGA', 'PH1', 'HOM', HOME, AWAY[:4] + ['TWIN, A'], 2, 0, 1, '07:00'),
    ])
    keys = [(1, 5, '2FGM', 'H1'), (1, 6, '2FGA', 'H1'), (1, 7, '2FGA', 'H1')]
    # H1 is in the home five already (row 6), free in the away one (row 7); V1 the other way round
    for code, matched in (('H1', 7), ('V1', 6)):
        out, count = ts.match(shot_rows(*keys), rows, box_rows(), {'TWIN,A': code}, level)
        assert list(out['num']) == [matched] and count['no_code'] == 2, code


def test_a_row_that_is_twice_in_the_play_by_play_counts_once():
    row = (1, 5, '2FGM', 'PH1', 'HOM', HOME, AWAY, 2, 0, 1, '09:00')
    out, count = ts.match(shot_rows((1, 5, '2FGM', 'H1')), lineup_rows([row, row]), box_rows(), {}, level)
    assert len(out) == 1 and count['shots'] == 1


def test_a_name_with_two_codes_in_the_season_is_not_taken_from_the_play_by_play():
    five = HOME[:4] + ['DUP, A']
    rows = lineup_rows([(1, 5, '2FGM', 'PH1', 'HOM', five, AWAY, 2, 0, 1, '09:00'),
                        (2, 5, 'D', 'PX1', 'HOM', five, AWAY, 0, 0, 1, '09:00'),
                        (3, 5, 'D', 'PX2', 'HOM', five, AWAY, 0, 0, 1, '09:00')])
    rows.loc[1:, 'PLAYER'] = 'DUP, A'
    shot = shot_rows((1, 5, '2FGM', 'H1'))
    assert ts.match(shot, rows, box_rows(), {}, level)[1]['no_code'] == 1
    assert ts.match(shot, rows, box_rows(), {'DUP, A': 'F1'}, level)[0].iloc[0]['five'][0] == 'F1'
