import json
import math
import os

import numpy as np
import pandas as pd
import pytest

import coach_pages as cp
import player_games

CACHE = os.path.join(os.path.dirname(__file__), '..', 'data_cache')
NAMES = {'AA': 'Ann A', 'BB': 'Bob B', 'CC': 'Cid C', 'DD': 'Dee D'}


def games(rows, season=2020):
    """Team-games as `team_games` returns them, from (home, away, home margin, home coach, away coach[, phase[, ot]]);
    style metrics are 0 unless set afterwards."""
    out = []
    for i, r in enumerate(rows, 1):
        home, away, m, ch, ca = r[:5]
        phase, ot = (list(r[5:]) + ['RS', 0][len(r) - 5:])[:2]
        for t, o, mm, c, oc, h in ((home, away, m, ch, ca, True), (away, home, -m, ca, ch, False)):
            out.append({'season': season, 'gamecode': i, 'date': f'{season}-10-{i // 9 + 1:02d}', 'phase': phase,
                        'team': t, 'opp': o, 'home': h, 'won': mm > 0, 'margin': float(mm), 'ot': ot,
                        'coach': c, 'opp_coach': oc, **{k: 0.0 for k in cp.METRICS}})
    tg = pd.DataFrame(out)
    tg['stage'] = cp._stages(tg)
    return tg


def join(*parts):
    return pd.concat(parts, ignore_index=True)


def rec(tg, current=2020, people=None):
    return cp.records(tg, NAMES, people or {}, current)


# ── team_games ──

def box(season=2020, gc=1, team='AAA', opp='BBB', home=True, pts=80, opp_pts=70, minutes=(40,) * 5, bench=(), **stats):
    rows = []
    for i, m in enumerate(list(minutes) + list(bench)):
        row = {'season': season, 'gamecode': gc, 'date': '2020-10-01', 'phase': 'RS', 'team': team, 'opp': opp,
               'home': home, 'won': pts > opp_pts, 'team_pts': pts, 'opp_pts': opp_pts, 'starter': i < len(minutes),
               'minutes': float(m)}
        row.update({c: (stats.get(c, 0) if i == 0 else 0) for c in cp.BOX})     # the first player has all the stats
        rows.append(row)
    return pd.DataFrame(rows)


def test_team_games_metrics():
    a = box(minutes=(30, 30, 30, 30, 30), bench=(20, 20, 9.9, 0.1), fg2m=20, fg2a=40, fg3m=10, fg3a=20, fta=25, oreb=10,
            dreb=20, ast=15, tov=10, pf=14)
    b = box(team='BBB', opp='AAA', home=False, pts=70, opp_pts=80, fg2m=25, fg2a=45, fg3m=5, fg3a=25, fta=0, oreb=5,
            dreb=30, ast=12, tov=13)
    tg = cp.team_games(join(a, b))
    assert list(tg['team']) == ['AAA', 'BBB']
    r = tg.iloc[0]
    poss = ((60 + 11 - 10 + 10) + (70 - 5 + 13)) / 2        # 74.5
    assert r['pace'] == pytest.approx(poss) and r['ortg'] == pytest.approx(8000 / poss)
    assert r['drtg'] == pytest.approx(7000 / poss) == pytest.approx(tg.iloc[1]['ortg'])
    assert r['fg3_rate'] == pytest.approx(1 / 3) and r['ast_rate'] == 0.5
    assert r['tov_rate'] == pytest.approx(10 / poss) and r['pf_rate'] == pytest.approx(14 / poss)
    assert r['oreb_rate'] == pytest.approx(10 / 40) and r['fta_rate'] == pytest.approx(25 / 60)
    assert r['rotation'] == 7 and r['bench'] == pytest.approx(50 / 200)
    assert r['margin'] == 10 and bool(r['won']) and r['ot'] == 0 and r['stage'] == cp.STAGES.index('rs')


@pytest.mark.parametrize('a, b, ot', [(200, 200, 0), (225, 225, 1), (250, 250, 2), (300, 299.9, 4), (205, 204, 0),
                                      (160, 200, 0), (200, 240, 0), (245, 225, 1)])
def test_overtime_from_the_shorter_minutes(a, b, ot):
    tg = cp.team_games(join(box(minutes=(a / 5,) * 5, fg2a=60), box(team='BBB', opp='AAA', home=False, pts=70,
                                                                     opp_pts=80, minutes=(b / 5,) * 5, fg2a=60)))
    assert set(tg['ot']) == {ot}
    assert tg.iloc[0]['pace'] == pytest.approx(60 * 40 / (40 + 5 * ot))


def test_unknown_phase_is_an_error():
    with pytest.raises(ValueError, match='phase'):
        games([('AAA', 'BBB', 5, 'AA', 'BB', 'XX')])


# ── coaches on games ──

def test_add_coaches_by_side_and_unknown():
    tg = games([('AAA', 'BBB', 5, None, None), ('BBB', 'AAA', 5, None, None)]).drop(columns=['coach', 'opp_coach'])
    out = cp.add_coaches(tg, {(2020, 1): ('AA', None)})
    assert list(out['coach']) == ['AA', None, None, None] and list(out['opp_coach']) == [None, 'AA', None, None]


def test_misplaced():
    usual, swapped = ('AAA', 'BBB', 5, 'AA', 'BB'), ('AAA', 'BBB', 5, 'BB', 'AA')
    assert cp.misplaced(games([usual, swapped, usual])) == [(2020, 2, 'AAA', 'BB'), (2020, 2, 'BBB', 'AA')]
    assert cp.misplaced(games([usual, usual, swapped])) == []       # moved to the other team, for all we know


# ── finish, finals ──

SEMIS = [('AAA', 'BBB', 5, 'AA', 'BB', 'FF'), ('CCC', 'DDD', -5, 'CC', 'DD', 'FF')]


def test_final_and_third_place_in_either_order():
    third, final = ('BBB', 'CCC', 3, 'BB', 'CC', 'FF'), ('DDD', 'AAA', 2, 'DD', 'AA', 'FF')
    for tail in ([third, final], [final, third], [final]):
        out = rec(games(SEMIS + tail))
        finish = {c: p['seasons'][0]['finish'] for c, p in out.items()}
        assert finish == {'AA': 'final', 'DD': 'title', 'BB': 'ff', 'CC': 'ff'}
    c = out['DD']['career']
    assert (c['ff'], c['finals'], c['titles']) == (1, 1, 1)
    c = out['AA']['career']
    assert (c['ff'], c['finals'], c['titles']) == (1, 1, 0)


def test_final_not_played_yet():
    out = rec(games(SEMIS + [('BBB', 'CCC', 3, 'BB', 'CC', 'FF')]))
    assert {p['seasons'][0]['finish'] for p in out.values()} == {'ff'}
    assert {p['seasons'][0]['finish'] for p in rec(games(SEMIS)).values()} == {'ff'}


def test_finish_counts_only_his_own_games():
    out = rec(games([('AAA', 'BBB', 5, 'AA', 'BB'), ('AAA', 'BBB', 5, 'CC', 'BB', 'TS'), ('AAA', 'BBB', 5, 'CC', 'BB', 'PI'),
                     ('AAA', 'BBB', 5, 'DD', 'BB', 'PO')]))
    assert {c: p['seasons'][0]['finish'] for c, p in out.items()} == {'AA': 'rs', 'CC': 'pi', 'DD': 'po', 'BB': 'po'}


# ── records ──

def test_career_and_season_rows():
    s1 = games([('AAA', 'BBB', 10, 'AA', 'BB'), ('BBB', 'AAA', 4, 'BB', 'AA'), ('AAA', 'BBB', 1, 'AA', 'BB', 'PO'),
                ('AAA', 'BBB', -2, 'AA', 'BB', 'PI')], 2019)
    s2 = games([('CCC', 'BBB', -6, 'AA', 'BB')], 2020)
    out = rec(join(s1, s2), people={'AA': {'name': 'A, ANN', 'country': 'Greece', 'born': '1970-01-02'},
                                    'BB': {'name': 'B, BOB', 'country': '', 'born': ''}})
    a = out['AA']
    assert (a['name'], a['country'], a['born']) == ('Ann A', 'Greece', '1970-01-02')
    assert out['BB']['country'] is None and out['BB']['born'] is None
    assert (a['first'], a['last'], a['active'], a['teams']) == (2019, 2020, True, ['AAA', 'CCC'])
    assert a['career'] == {'gp': 5, 'w': 2, 'l': 3, 'margin': -0.2, 'rank_w': 2, 'rank_pct': None, 'po_w': 1, 'po_l': 0,
                           'ff': 0, 'finals': 0, 'titles': 0}
    assert [(s['season'], s['team'], s['gp'], s['w'], s['l']) for s in a['seasons']] == [
        (2020, 'CCC', 1, 0, 1), (2019, 'AAA', 4, 2, 2)]
    assert a['seasons'][1]['margin'] == 1.25 and a['seasons'][1]['finish'] == 'po'
    assert rec(join(s1, s2), current=2021)['AA']['active'] is False
    json.dumps(out)     # plain Python values only


def test_two_teams_in_one_season_are_two_rows_newest_first():
    out = rec(games([('AAA', 'BBB', 1, 'AA', 'BB'), ('CCC', 'BBB', 1, 'AA', 'BB')]))
    assert [s['team'] for s in out['AA']['seasons']] == ['CCC', 'AAA']


def test_took_over_and_left():
    out = rec(games([('AAA', 'BBB', 1, 'AA', None), ('AAA', 'BBB', 1, 'CC', 'BB'), ('AAA', 'BBB', 1, 'DD', 'BB')]))
    flags = {c: (p['seasons'][0]['took_over'], p['seasons'][0]['left']) for c, p in out.items()}
    assert flags == {'AA': (False, True), 'CC': (True, True), 'DD': (True, False),
                     'BB': (False, False)}      # an unknown coach in the first game is not "another coach"


def test_splits():
    s = rec(games([('AAA', 'BBB', 5, 'AA', 'BB'), ('BBB', 'AAA', 6, 'BB', 'AA'), ('AAA', 'BBB', 12, 'AA', 'BB', 'TS', 1),
                   ('AAA', 'BBB', -1, 'AA', 'BB', 'FF')]))['AA']['splits']
    assert s == {'home': [2, 2], 'away': [1, 0], 'close': [3, 2], 'RS': [2, 1], 'TS': [1, 1], 'PI': [0, 0],
                 'PO': [0, 0], 'FF': [1, 0]}


def test_rivals_need_four_meetings_most_first():
    rows = [('AAA', 'BBB', 1, 'AA', 'BB')] * 4 + [('AAA', 'CCC', -1, 'AA', 'CC')] * 5 + [('AAA', 'DDD', 1, 'AA', 'DD')] * 3 \
        + [('AAA', 'EEE', 1, 'AA', None)] * 6
    assert rec(games(rows))['AA']['rivals'] == [{'code': 'CC', 'name': 'Cid C', 'gp': 5, 'w': 0},
                                                {'code': 'BB', 'name': 'Bob B', 'gp': 4, 'w': 4}]
    many = [('AAA', 'BBB', 1, 'AA', f'X{i:02d}') for i in range(20) for _ in range(4)]
    assert len(rec(games(many))['AA']['rivals']) == cp.MAX_RIVALS


def test_ranks(monkeypatch):
    monkeypatch.setattr(cp, 'MIN_RANK', 4)
    out = rec(games([('AAA', 'BBB', 1, 'AA', 'BB')] * 2 + [('AAA', 'BBB', -1, 'AA', 'BB')] * 2
                    + [('CCC', 'DDD', 1, 'CC', 'DD')] * 2))
    assert {c: p['career']['rank_w'] for c, p in out.items()} == {'AA': 1, 'BB': 1, 'CC': 1, 'DD': 4}
    assert {c: p['career']['rank_pct'] for c, p in out.items()} == {'AA': 1, 'BB': 1, 'CC': None, 'DD': None}


# ── style ──

def test_style_values(monkeypatch):
    monkeypatch.setattr(cp, 'MIN_STYLE', 3)
    s1 = games([('AAA', 'BBB', 1, 'AA', 'BB')] * 3, 2019)
    s2 = games([('AAA', 'BBB', 1, 'AA', 'CC')], 2020)
    s1['pace'] = [72.0, 68.0] * 3           # league 70, team averages 72 and 68: sd 2
    s2['pace'] = [90.0, 70.0]               # league 80, sd 10
    out = cp.styles(join(s1, s2))
    assert set(out) == {'AA', 'BB'} and out['AA']['gp'] == 4
    assert out['AA']['metrics']['pace'] == {'v': 76.5, 'lg': 72.5, 'z': 1.0, 'pct': 100}
    assert out['BB']['metrics']['pace'] == {'v': 68.0, 'lg': 70.0, 'z': -1.0, 'pct': 0}
    assert out['AA']['metrics']['bench'] == {'v': 0.0, 'lg': 0.0, 'z': None, 'pct': None}    # no spread, no comparison
    assert set(out['AA']['metrics']) == set(cp.METRICS)


def test_style_needs_the_minimum_games():
    assert set(cp.styles(games([('AAA', 'BBB', 1, 'AA', 'BB')] * 29))) == set()
    assert set(cp.styles(games([('AAA', 'BBB', 1, 'AA', 'BB')] * 30))) == {'AA', 'BB'}


# ── bounce ──

def test_adjusted_margin():
    tg = games([('AAA', 'BBB', 10, 'AA', 'BB'), ('BBB', 'CCC', 2, 'BB', 'CC'), ('CCC', 'AAA', 0, 'CC', 'AA')])
    adj = cp.adjusted_margins(tg)       # averages: AAA 5, BBB -4, CCC -1; home edge 4
    assert list(adj) == pytest.approx([10 - 4 - 2, -10 + 5 + 2, 2 - 1 - 2, -2 - 4 + 2, 0 + 5 - 2, 0 - 1 + 2])


def test_spells_drop_stand_ins():
    def sizes(s):
        return [(c, len(p)) for c, p in cp.spells(s)]
    assert sizes('AAAAAAAAXAAA') == [('A', 11)]
    assert sizes('AAAAXXXXAAAA') == [('A', 4), ('X', 4), ('A', 4)]
    assert sizes('XAAAAA') == [('A', 5)] and sizes('AAAAABB') == [('A', 5)]
    assert sizes('AAAAABBBXBB') == [('A', 5), ('B', 5)]        # the new coach's own short spells join first
    assert sizes('AAABB') == []
    assert cp.spells('XAAAAA')[0][1] == [1, 2, 3, 4, 5]


def one_team(margins, coaches, team='AAA', season=2020, opp='ZZZ'):
    """`team` alternates home and away against an opponent with an unknown coach."""
    rows = [(team, opp, m, c, None) if i % 2 == 0 else (opp, team, -m, None, c)
            for i, (m, c) in enumerate(zip(margins, coaches))]
    return games(rows, season)


def test_change_needs_eight_games_each_side():
    def n(a, b):
        return cp.bounce(one_team([1] * (a + b), ['AA'] * a + ['BB'] * b), NAMES)['n']
    assert [n(8, 8), n(7, 8), n(8, 7)] == [1, 0, 0]
    old_last_spell_short = ['AA'] * 8 + ['BB'] * 4 + ['AA'] * 7 + ['CC'] * 8
    assert cp.bounce(one_team([1] * 27, old_last_spell_short), NAMES)['n'] == 0
    unknown_between = ['AA'] * 8 + [None] * 4 + ['BB'] * 8
    assert cp.bounce(one_team([1] * 20, unknown_between), NAMES)['n'] == 0


def test_change_pre_and_post_skip_stand_ins(monkeypatch):
    monkeypatch.setattr(cp, 'adjusted_margins', lambda tg: tg['margin'])
    margins = [50] * 2 + [-6] * 8 + [99] + [2] * 7 + [10] + [77] * 3
    tg = one_team(margins, ['AA'] * 10 + ['XX'] + ['BB'] * 11)
    b = cp.bounce(tg, NAMES)
    assert b['changes'] == [{'season': 2020, 'team': 'AAA', 'old': 'AA', 'new': 'BB', 'old_name': 'Ann A',
                             'new_name': 'Bob B', 'pre': -6.0, 'post': 3.0, 'w_pre': 0.0, 'w_post': 1.0,
                             'expected': None}]
    assert (b['n'], b['window'], b['pre'], b['post']) == (1, 8, -6.0, 3.0)
    assert b['expected'] is None and b['diff'] is None and b['se'] is None      # no team kept its coach


def test_expected_is_the_kernel_mean_of_teams_that_kept_their_coach(monkeypatch):
    monkeypatch.setattr(cp, 'adjusted_margins', lambda tg: tg['margin'])
    changed = one_team([-4] * 8 + [6] * 8, ['AA'] * 8 + ['BB'] * 8)
    changed2 = one_team([-4] * 8 + [2] * 8, ['BB'] * 8 + ['AA'] * 8, team='BBB', season=2018)
    near = one_team([-4] * 8 + [1] * 8, ['CC'] * 16, team='CCC', season=2017)
    far = one_team([0] * 8 + [-3] * 8, ['DD'] * 16, team='DDD', season=2016)
    b = cp.bounce(join(changed, changed2, near, far), NAMES)
    w = math.exp(-((4 / 2) ** 2 + (4 / 2) ** 2) / 2)
    expected = (1 - 3 * w) / (1 + w)
    assert b['expected'] == round(expected, 2) and b['w_expected'] == round(1 / (1 + w), 4)
    assert b['diff'] == round(4 - expected, 2)
    assert b['se'] == round(np.std([6 - expected, 2 - expected], ddof=1) / math.sqrt(2), 2) == 2.0
    assert [c['season'] for c in b['changes']] == [2020, 2018]
    # a team far from every comparison still gets a finite expectation (its nearest one)
    lost = one_team([-400] * 8 + [6] * 8, ['AA'] * 8 + ['BB'] * 8)
    assert cp.bounce(join(lost, near, far), NAMES)['expected'] == 1.0


def test_no_changes():
    b = cp.bounce(games([('AAA', 'BBB', 1, 'AA', 'BB')]), NAMES)
    assert b['n'] == 0 and b['changes'] == [] and b['diff'] is None


# ── payloads ──

def test_build():
    old = games([('AAA', 'BBB', 3, 'AA', 'BB')] * 17, 2019)
    ch = one_team([2] * 17, ['AA'] * 8 + ['CC'] * 9)
    index, pages = cp.build(join(old, ch), {'AA': 'Ann A', 'BB': 'Bob B'}, {}, 2020)
    assert set(pages) == {'AA', 'BB', 'CC'}
    assert index['season'] == 2020 and index['seasons'] == [2019, 2020]
    assert (index['min_rank'], index['min_style']) == (100, 30)
    assert [r['c'] for r in index['coaches']] == ['AA', 'CC', 'BB']
    assert index['coaches'][0] == {'c': 'AA', 'n': 'Ann A', 't': ['AAA'], 'f': 2019, 'l': 2020, 'gp': 25, 'w': 25,
                                   'l_': 0, 'm': 2.68, 'pw': 0, 'pl': 0, 'ff': 0, 'fi': 0, 'ti': 0, 'a': True}
    assert index['current'] == {'AAA': 'CC'}
    assert pages['AA']['changes'] == pages['CC']['changes'] == index['bounce']['changes'] and pages['BB']['changes'] == []
    assert pages['AA']['style'] is None and pages['CC']['name'] == 'CC'     # no name known: the code
    assert list(pages['AA']) == ['code', 'name', 'country', 'born', 'first', 'last', 'active', 'teams', 'career',
                                 'seasons', 'splits', 'rivals', 'style', 'changes']
    json.dumps([index, pages], allow_nan=False)


def test_current_coach_is_the_latest_known():
    tg = games([('AAA', 'BBB', 1, 'AA', 'BB'), ('AAA', 'BBB', 1, 'CC', None)])
    assert cp.current_coaches(tg, 2020) == {'AAA': 'CC', 'BBB': 'BB'} and cp.current_coaches(tg, 2021) == {}


# ── real data ──

CHAMPIONS = {2007: 'CSK', 2011: 'OLY', 2013: 'TEL', 2015: 'CSK', 2019: None, 2020: 'IST', 2023: 'PAN', 2024: 'ULK'}


@pytest.mark.parametrize('season, champion', CHAMPIONS.items())
def test_known_champions(season, champion):
    pg = pd.read_csv(os.path.join(CACHE, f'player_games_{season}.csv'), dtype=player_games.DTYPES, usecols=cp.USECOLS)
    tg = cp.team_games(pg)
    won = tg[tg['stage'] == cp.STAGES.index('title')]
    assert list(won['team']) == ([champion] if champion else [])
    assert (tg['stage'] == cp.STAGES.index('final')).sum() == len(won)
