import copy
import re

import numpy as np
import pandas as pd
import pytest

import play_codes
import team_fouls as F
import timeouts
from season_config import COMPLETED_SEASONS

A, B = 'AAA', 'BBB'
FIRST = COMPLETED_SEASONS[0]


def frame(rows, numbers=None):
    """rows: (playtype, team), in period 1 until a ('PERIOD', n); the clock runs down 10 s a row."""
    out, period, left = [], 1, 600
    for ptype, team in rows:
        if ptype == 'PERIOD':
            period, left = team, 600
            continue
        left -= 10
        out.append({'PERIOD': period, 'MARKERTIME': f'{left // 60:02d}:{left % 60:02d}', 'PLAYTYPE': ptype,
                    'CODETEAM': team, 'PLAYER_ID': None})
    df = pd.DataFrame(out)
    df['NUMBEROFPLAY'] = range(len(df)) if numbers is None else numbers
    df['POINTS_A'] = None
    df['POINTS_B'] = None
    return timeouts.prepare_game(df)


def count(rows, numbers=None):
    g = frame(rows, numbers)
    return F.count_game(g, {A: 0, B: 0}, np.zeros(len(g), dtype=bool))


def fouls_of(found, team):
    return [(f['per'], f['num'], f['code']) for f in found['fouls'] if f['team'] == team]


def attacks_of(found, team):
    return [a['fouls'] for a in found['attacks'] if a['team'] == team]


FOUR = [('CM', B)] * 4


def test_the_fifth_foul_of_a_quarter():
    found = count([('BP', '')] + FOUR + [('2FGM', A), ('2FGA', B), ('D', A),
                                         ('CM', B), ('RV', A), ('FTM', A), ('FTA', A), ('D', B)])
    fifth = found['fouls'][-1]
    assert (fifth['team'], fifth['per'], fifth['num'], fifth['fts'], fifth['made']) == (B, 1, 5, 2, 1)
    assert [f['fts'] for f in found['fouls'][:4]] == [0, 0, 0, 0]
    assert fifth['left'] == 600 - 10 * 9
    assert attacks_of(found, A) == [0, 4]        # the quarter's first attack has none, however early the fouls


def test_the_free_throws_of_a_foul_end_at_the_next_play():
    found = count([('CM', B), ('2FGA', A), ('D', B), ('CM', A), ('2FGM', B), ('FTM', A)])
    assert [f['fts'] for f in found['fouls']] == [0, 0]


@pytest.mark.parametrize('between', [('O', A), ('C', B), ('B', B), ('IN', B)])
def test_a_row_the_feed_puts_inside_a_trip_does_not_end_it(between):
    found = count([('CM', B), ('FTA', A), between, ('FTM', A), ('2FGA', B)])
    assert (found['fouls'][0]['fts'], found['fouls'][0]['made']) == (2, 1)


def test_a_turnover_listed_before_the_free_throws_at_the_same_clock_does_not_end_them():
    g = frame([('CM', B), ('TO', A), ('ST', B), ('RV', A), ('FTM', A), ('FTM', A)])
    g['MARKERTIME'] = '05:00'
    found = F.count_game(g, {A: 0, B: 0}, np.zeros(len(g), dtype=bool))
    assert (found['fouls'][0]['fts'], found['fouls'][0]['made']) == (2, 2)


@pytest.mark.parametrize('play', ['TO', 'ST'])
def test_a_turnover_later_on_the_clock_ends_them(play):
    found = count([('CM', B), (play, A), ('FTM', A), ('FTM', A)])
    assert found['fouls'][0]['fts'] == 0


def test_a_defensive_rebound_ends_them_at_the_same_clock():
    g = frame([('CM', B), ('D', A), ('FTM', A)])
    g['MARKERTIME'] = '05:00'
    assert F.count_game(g, {A: 0, B: 0}, np.zeros(len(g), dtype=bool))['fouls'][0]['fts'] == 0


def test_a_new_quarter_starts_at_zero():
    found = count([('BP', '')] + FOUR + [('2FGM', A), ('2FGA', B), ('D', A), ('2FGM', A), ('PERIOD', 2), ('BP', ''),
                                         ('2FGM', A), ('CM', B), ('2FGA', B), ('D', A), ('2FGM', A)])
    assert fouls_of(found, B)[-1] == (2, 1, 'CM')
    assert attacks_of(found, A) == [0, 4, 0, 1]


def test_an_offensive_foul_counts_and_brings_no_free_throws():
    found = count(FOUR + [('OF', B), ('TO', B), ('2FGM', A)])
    assert fouls_of(found, B)[-1] == (1, 5, 'OF')
    assert found['fouls'][-1]['fts'] == 0


@pytest.mark.parametrize('code', sorted(F.BENCH))
def test_a_bench_technical_does_not_count(code):
    found = count([('CM', B), (code, B), ('FTM', A), ('CM', B)])
    assert [f['num'] for f in found['fouls']] == [1, 2]


def offensive(rows):
    """B's fouls when A's attack starts after B's offensive foul."""
    return attacks_of(count([('2FGM', A), ('2FGA', B), ('D', A), ('2FGM', A)] + rows + [('2FGM', A)]), A)[-1]


def test_an_offensive_foul_listed_after_its_turnover_counts_for_the_next_attack():
    assert offensive([('TO', B), ('RV', A), ('OF', B)]) == 1
    assert offensive([('TO', B), ('ST', A), ('OF', B)]) == 1


def test_an_offensive_foul_listed_before_its_turnover_counts_for_the_next_attack():
    assert offensive([('OF', B), ('RV', A), ('TO', B)]) == 1


def test_a_foul_after_the_attack_began_is_not_counted_at_its_start():
    assert offensive([('TO', B), ('CM', B)]) == 0


def test_a_foul_entered_late_keeps_its_place():
    rows = FOUR + [('2FGM', A), ('CM', B), ('2FGA', B), ('D', A), ('2FGM', A)]
    numbers = [1, 2, 3, 900, 5, 6, 7, 8, 9]                 # the fourth foul corrected after the game
    found = count(rows, numbers)
    assert [f['num'] for f in found['fouls']] == [1, 2, 3, 4, 5]
    assert found == count(rows)


def test_a_quarter_without_fouls_is_zero():
    found = count([('2FGM', A), ('2FGM', B), ('PERIOD', 2), ('2FGM', A), ('2FGM', B)])
    assert found['fouls'] == []
    assert [a['fouls'] for a in found['attacks']] == [0, 0, 0, 0]


def test_overtime_is_left_out():
    found = count([('2FGM', A), ('PERIOD', 5), ('CM', B), ('2FGM', A), ('2FGM', B)])
    assert found['fouls'] == [] and len(found['attacks']) == 1


def made_up(gc, rows, coaches=None):
    return {'gc': gc, 'teams': (A, B), 'coaches': coaches or {}, **count(rows)}


def test_attacks_at_the_limit_agree_between_the_two_teams():
    games = [made_up(1, FOUR + [('2FGM', A), ('2FGM', B), ('2FGM', A), ('2FGM', B)])]
    teams = F.season_file(FIRST, games)['teams']
    assert teams[B]['d'] == teams[A]['e'] > 0
    assert teams[A]['d'] == teams[B]['e'] == 0
    assert teams[A]['fouls'] == 0 and teams[B]['fouls'] == 4
    assert teams[A]['net'] == teams[A]['e'] - teams[A]['d'] and teams[B]['net'] == -teams[A]['net']
    assert teams[A]['ci'] is None


def test_every_foul_code_is_a_team_foul_or_a_bench_foul():
    # written out: a new code in play_codes.FOULS has to be sorted into one of the two here
    assert F.TEAM_FOULS == {'CM', 'CMT', 'CMT1', 'CMT2', 'CMU', 'CMU_FL', 'CMU_DI', 'CMD', 'CMTI', 'OF'}
    assert F.BENCH == {'C', 'B', 'F', 'BF'} and F.BENCH <= play_codes.FOULS


def attack(team, opp, fouls, pts, per=1, left=300, garbage=False):
    return {'team': team, 'opp': opp, 'per': per, 'left': left, 'fouls': fouls, 'pts': pts, 'garbage': garbage}


def nights(n, extra=None):
    """Games in which A defends `extra(gc)` attacks at the limit and B none."""
    extra = extra or (lambda gc: 6)
    return [{'gc': gc, 'teams': (A, B), 'coaches': {}, 'fouls': [],
             'attacks': [attack(B, A, 4, 0)] * extra(gc) + [attack(A, B, 0, 0)]} for gc in range(n)]


def test_no_mark_before_ten_games():
    assert 'beyond' not in F.season_file(FIRST, nights(9))['teams'][A]
    ten = F.season_file(FIRST, nights(10, lambda gc: 6 + gc % 2))['teams']
    assert ten[A]['beyond'] and ten[B]['beyond']
    assert ten[A]['ci'] > 0


def step_season(seed, season):
    """Attacks worth 1.0 points on average, 0.3 more from the fourth foul on."""
    rng = np.random.default_rng(seed)
    games = []
    for gc in range(150):
        attacks = []
        for k in range(160):
            fouls = int(rng.integers(0, 6))
            pts = rng.poisson(1.0 + (0.3 if fouls >= 4 else 0))
            attacks.append(attack((A, B)[k % 2], (B, A)[k % 2], fouls, int(pts), per=1 + k % 4,
                                  left=int(rng.integers(16, 600))))
        games.append({'gc': gc, 'teams': (A, B), 'coaches': {}, 'fouls': [], 'attacks': attacks})
    return F.season_record(season, games)


def test_a_step_put_in_is_found_and_none_where_there_is_none():
    found = F.fixed([step_season(1, FIRST), step_season(2, FIRST + 1)])
    steps = {(s['a'], s['b']): s for s in found['steps']}
    assert list(steps) == [(k, k + 1) for k in range(6)]
    assert steps[3, 4]['v'] == pytest.approx(0.3, abs=2 * steps[3, 4]['e'])
    assert steps[3, 4]['v'] > steps[3, 4]['e'] > 0
    assert abs(steps[2, 3]['v']) <= steps[2, 3]['e']
    assert found['limit']['v'] == pytest.approx(0.3, abs=2 * found['limit']['e'])
    assert found['value'][4]['pts'] == pytest.approx(1.3, abs=.05)


def test_worth_leaves_out_endings_and_short_attacks():
    games = [{'gc': 1, 'teams': (A, B), 'coaches': {}, 'fouls': [], 'attacks': [
        attack(A, B, 0, 2), attack(A, B, 0, 3, garbage=True), attack(A, B, 0, 3, per=4, left=120),
        attack(A, B, 0, 3, left=15), attack(A, B, 0, 0, per=4, left=121)]}]
    value = F.fixed([F.season_record(FIRST, games)])['value']
    assert (value[0]['n'], value[0]['pts']) == (2, 1.0)


def coached(season, plan):
    """plan: {club: (coach, games, attacks at the limit a game)}, each club against its own filler."""
    games, gc = [], 0
    for club, (code, n, d) in plan.items():
        for i in range(n):
            gc += 1
            games.append({'gc': gc, 'teams': (club, 'Z' + club), 'coaches': {club: code}, 'fouls': [],
                          'attacks': [attack('Z' + club, club, 4, 0)] * (d + i % 2)})
    return F.season_record(season, games)


def test_coaches_need_games_at_two_clubs():
    records = [coached(FIRST, {'C1': ('up', 60, 8), 'C2': ('one', 120, 2), 'C3': ('short', 9, 2)}),
               coached(FIRST + 1, {'C4': ('up', 40, 9), 'C5': ('short', 100, 4), 'C1': ('one', 20, 2)})]
    found = F.fixed(records, {'up': 'Anna Zed', 'one': 'Bo Abe'})
    assert [(c['k'], c['name'], c['n']) for c in found['coaches']] == [('one', 'Bo Abe', 140), ('up', 'Anna Zed', 100)]
    up = found['coaches'][1]
    assert [(c['c'], c['n']) for c in up['clubs']] == [('C1', 60), ('C4', 40)]
    assert up['v'] > 0 and up['e'] > 0
    assert (found['carry']['club']['coaches'], found['carry']['club']['pairs']) == (2, 2)
    assert (found['carry']['same']['n'], found['carry']['new']['n']) == (0, 1)


def test_no_finished_season():
    found = F.fixed([])
    assert found['span'] is None and found['coaches'] == [] and found['high'] == []
    said = F.findings(found)
    assert said == {'lede': None, 'parts': dict.fromkeys(['price', 'value', 'target', 'size', 'habit'])}


# ── findings ──

def coach(name, *clubs):
    return {'k': name, 'name': name, 'n': sum(n for _, n, _ in clubs), 'v': 0, 'e': 1,
            'clubs': [{'c': c, 'n': n, 'v': v} for c, n, v in clubs]}


FIXED = {
    'span': {'from': FIRST, 'to': FIRST + 1, 'games': 100},
    'fts': [{'k': k, 'n': 10, 'share': s} for k, s in enumerate([23.4, 24.1, 24.5, 24.5, 86.0, 88.3, 89.0], 1)],
    'reach': {'all': 61.7, 'q': [45.9, 63.3, 63.9, 73.8], 'left': 164},
    'value': [{'k': k, 'n': 10, 'pts': p, 'e': .007}
              for k, p in enumerate([1.077, 1.108, 1.105, 1.108, 1.167, 1.139, 1.121, 1.118])],
    'limit': {'v': .052, 'e': .008},
    'steps': [{'a': a, 'b': a + 1, 'v': v, 'e': .011} for a, v in enumerate([.012, -.001, .007, .062, -.025, -.015])],
    'line': 6.95, 'spread': {'lo': -7.71, 'hi': 6.4}, 'repeat': None, 'high': [], 'low': [],
    'coaches': [coach('Far Up', ('a', 60, 4.0), ('b', 60, 3.9), ('c', 60, 3.0), ('d', 20, -1.0)),
                coach('Near Up', ('a', 90, 9.0), ('b', 90, 9.0), ('c', 90, 0.5)),
                coach('Both Sides', ('a', 90, 9.0), ('b', 90, 9.0), ('c', 90, -9.0)),
                coach('Two Clubs', ('a', 90, 9.0), ('b', 90, 9.0)),
                coach('Low Down', ('a', 50, -5.0), ('b', 50, -4.1), ('c', 50, -3.8), ('d', 50, -6.0))],
    'carry': {'club': {'r': .37, 'lo': .1, 'hi': .53, 'pairs': 156, 'coaches': 47},
              'same': {'r': .62, 'n': 169}, 'new': {'r': .21, 'n': 158}},
    'target': {'n': 900, 'agree': 79.1, 'season': FIRST + 2,
               'share': [{'k': 3, 'n': 9, 'Guard': 45.3, 'Forward': 29.2, 'Center': 25.5},
                         {'k': 4, 'n': 9, 'Guard': 41.4, 'Forward': 30.0, 'Center': 28.6}],
               'steps': [{'a': a, 'b': a + 1, 'Guard': {'v': g, 'e': .9}, 'Forward': {'v': .5, 'e': .8},
                          'Center': {'v': c, 'e': .8}} for a, g, c in ((2, -1.4, .8), (3, -4.6, 3.5), (4, -.4, -.1))]},
}


def said(change=None):
    fixed = copy.deepcopy(FIXED)
    if change:
        change(fixed)
    return F.findings(fixed)


def part(key, change=None):
    return said(change)['parts'][key]


def test_price():
    assert part('price')['title'] == 'The fifth foul changes the price'
    assert part('price')['text'] == (
        'Of the personal fouls among a team’s first four fouls in a quarter, about one in four brings two free throws. Of '
        'those that are its fifth, 86% do. A team gets that far in 62% of quarters, typically with about 3 minutes left.')


def test_price_without_a_jump():
    found = part('price', lambda f: f['fts'][4].update(share=48.9))
    assert found['title'] == 'Free throws by team foul'
    assert '24.5%' in found['text'] and '48.9%' in found['text'] and 'one in' not in found['text']


def test_value():
    found = part('value')
    assert found['title'] == 'An attack becomes worth more'
    assert found['text'] == (
        'An attack against a team with four fouls brings 1.17 points, against 1.11 with three. Between two and three '
        'fouls, where the rule changes nothing, we find no difference.')
    assert found['note'] == 'Compared in the same season, quarter and minute, the step is 0.06 ±0.01 points.'


@pytest.mark.parametrize('step, v', [(3, .01), (2, .02), (2, -.02)])
def test_value_without_a_clean_step(step, v):
    found = part('value', lambda f: f['steps'][step].update(v=v))
    assert found['title'] == 'Points an attack by team fouls'
    assert 'no difference' not in found['text'] and '1.17' in found['text']


def test_target():
    p = part('target')
    assert p['title'] == 'Fouls move from guards to centers'
    assert p['text'] == ('Of a team’s fouls on attacking players, 45.3% are on guards when it has three fouls in the quarter and '
                         '41.4% when it has four. For centers it is 25.5% and 28.6%. No other foul of the quarter changes it as much.')
    assert 'guards −4.6 ±0.9 points, centers +3.5 ±0.8.' in p['note']
    assert 'estimated' in p['note'] and 'estimated' in p['card']


def _step(f, a, **change):
    next(s for s in f['target']['steps'] if s['a'] == a).update(change)


@pytest.mark.parametrize('change', [
    lambda f: _step(f, 3, Guard={'v': -.8, 'e': .9}), lambda f: _step(f, 3, Center={'v': .7, 'e': .8}),
    lambda f: _step(f, 3, Guard={'v': 4.6, 'e': .9}), lambda f: _step(f, 2, Guard={'v': -3.6, 'e': .9})])
def test_target_without_a_clear_move(change):
    p = part('target', change)
    assert p['title'] == 'Who is fouled at the limit' and 'No other foul' not in p['text'] and '45.3%' in p['text']


@pytest.mark.parametrize('change', [
    lambda f: f.update(target=None), lambda f: f.pop('target'), lambda f: f['target'].update(share=[]),
    lambda f: f['target'].update(steps=[]), lambda f: _step(f, 3, Guard={'v': None, 'e': None})])
def test_no_target_without_its_figures(change):
    assert part('target', change) is None


def test_size():
    found = part('size')
    assert found['title'] == 'It decides little'
    assert found['text'] == (
        'Teams make about 7 free throws a game after the other team’s fifth and later fouls of a quarter, but many of '
        'those attacks would have scored anyway. For nine in ten teams, playing more or fewer attacks against a team at '
        'the limit than their opponents do is worth between 0.4 points a game lost and 0.3 gained.')
    assert found['note'].startswith('A balance is a habit, not a mistake')


@pytest.mark.parametrize('spread', [{'lo': -30, 'hi': 6.4}, {'lo': -7.71, 'hi': 20}])
def test_size_when_it_is_large(spread):
    found = part('size', lambda f: f.update(spread=spread))
    assert found['title'] == 'What the balance is worth'
    assert 'is worth between 0' not in found['text'] and 'scored anyway' not in found['text']
    assert 'after the other team’s fifth and later fouls of a quarter' in found['text']


def test_habit():
    found = part('habit')
    assert found['title'] == 'The habit partly moves with the coach'
    assert found['text'] == (
        'Teams coached by Far Up defended more attacks at the limit than average at all three clubs we can compare, '
        'and teams coached by Low Down fewer at all four. Over 47 coaches the link between one club and the next is '
        'moderate, but beyond luck.')


@pytest.mark.parametrize('r, word', [(.29, 'weak'), (.3, 'moderate'), (.49, 'moderate'), (.5, 'strong')])
def test_how_strong_the_link_is(r, word):
    assert f'is {word}, but beyond luck.' in part('habit', lambda f: f['carry']['club'].update(r=r))['text']


@pytest.mark.parametrize('gone, kept, missing', [
    ('Low Down', 'Teams coached by Far Up defended more', 'fewer'),
    ('Up', 'Teams coached by Low Down defended fewer attacks at the limit than average at all four clubs', 'more')])
def test_habit_with_one_side_only(gone, kept, missing):
    text = part('habit', lambda f: f.update(coaches=[c for c in f['coaches'] if gone not in c['name']]))['text']
    assert text.startswith(kept) and missing not in text.split('Over')[0]


def test_habit_without_a_link():
    found = part('habit', lambda f: f['carry']['club'].update(lo=-.05))
    assert found['title'] == 'Coaches and team fouls'
    assert found['text'] == 'Over 47 coaches we find no clear link between one club and the next.'


def test_the_pictures_say_what_their_figures_are():
    habit, value = part('habit')['card'], part('value')['card']
    assert habit == ('Attacks a game defended with four or more fouls in the quarter (at the limit), against average, '
                     '2007-08 to 2008-09. By family name; lines show the luck range.')
    assert 'Lines show the luck range.' in value


def test_the_coaches_picture_says_what_is_counted_without_the_named_sentence():
    found = part('habit', lambda f: f.update(coaches=[]))
    assert 'Teams coached by' not in found['text']
    assert found['card'].startswith('Attacks a game defended with four or more fouls in the quarter (at the limit)')
    assert len('10 or more clubs only. ' + found['card']) <= 185


def test_the_lede():
    assert said()['lede'] == (
        'From a team’s fifth foul in a quarter, most personal fouls bring two free throws. Once a team has four, an '
        'attack against it is worth about 0.05 points more, which adds up to little over a game.')


@pytest.mark.parametrize('change', [lambda f: f['steps'][3].update(v=0), lambda f: f['spread'].update(hi=30)])
def test_the_lede_drops_what_no_longer_holds(change):
    assert said(change)['lede'] == 'From a team’s fifth foul in a quarter, most personal fouls bring two free throws.'


def test_the_lede_without_a_jump():
    assert 'most personal fouls' not in said(lambda f: f['fts'][4].update(share=48.9))['lede']


def failing(f):
    f['fts'][4].update(share=30)
    f['steps'][3].update(v=0)
    f['spread'].update(lo=-30)
    _step(f, 3, Guard={'v': 0, 'e': .9})
    f['carry']['club'].update(lo=-.1)


def sentences(found):
    return [found['lede']] + [p[k] for p in found['parts'].values() for k in ('title', 'text', 'note', 'card') if p.get(k)]


@pytest.mark.parametrize('change', [None, failing])
def test_words_the_page_never_uses(change):
    for text in sentences(said(change)):
        assert not re.search(r'costs games|\bwins?\b|undisciplined|\bsmart\b|\bhis\b|possession', text, re.I), text


@pytest.mark.parametrize('change', [None, failing])
def test_notes_fit_a_picture(change):
    for key, p in said(change)['parts'].items():
        note = p.get('card') or p['note']
        assert note and len(note) <= 185, (key, note)
