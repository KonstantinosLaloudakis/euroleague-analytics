"""Scouting Report: the rules in scouting.py and the committed role files."""
import json
import os

import numpy as np
import pandas as pd
import pytest

import build_scouting
import scouting
from season_config import COMPLETED_SEASONS, CURRENT_SEASON

ROOT = os.path.join(os.path.dirname(__file__), '..')
CACHE = os.path.join(ROOT, 'data_cache')


def _pbp(*rows, game=1):
    """Rows of (team, player, play type) as a play-by-play of one game."""
    return pd.DataFrame([(game, *r) for r in rows], columns=['Gamecode', 'CODETEAM', 'PLAYER_ID', 'PLAYTYPE'])


A = ('OLY', 'PA', '2FGM')
AS = ('OLY', 'PB', 'AS')
OTHER = ('PAN', 'PC', 'D')


def test_an_assist_after_the_basket_counts():
    assert scouting.assisted(_pbp(A, AS)) == {'A': [1, 1]}
    assert scouting.assisted(_pbp(A, OTHER, AS)) == {'A': [1, 1]}
    assert scouting.assisted(_pbp(A, OTHER, OTHER, AS)) == {'A': [1, 1]}
    assert scouting.assisted(_pbp(A, OTHER, OTHER, OTHER, AS)) == {'A': [0, 1]}


def test_not_assisted():
    assert scouting.assisted(_pbp(A, ('PAN', 'PC', 'AS'))) == {'A': [0, 1]}
    # the assist belongs to the second basket
    assert scouting.assisted(_pbp(A, ('OLY', 'PC', '3FGM'), AS)) == {'A': [0, 1], 'C': [1, 1]}
    # the assist is the first row of the next game
    two = pd.concat([_pbp(A), _pbp(AS, game=2)], ignore_index=True)
    assert scouting.assisted(two) == {'A': [0, 1]}
    # an assist of free throws belongs to no basket
    assert scouting.assisted(_pbp(('OLY', 'PA', 'FTM'), AS)) == {}


def test_an_assist_just_before_the_basket():
    assert scouting.assisted(_pbp(AS, A)) == {'A': [1, 1]}
    # it already belongs to the basket before it
    assert scouting.assisted(_pbp(('OLY', 'PC', '3FGM'), AS, A)) == {'A': [0, 1], 'C': [1, 1]}
    assert scouting.assisted(_pbp(('OLY', 'PA', 'AS'), A)) == {'A': [0, 1]}      # by the shooter
    assert scouting.assisted(_pbp(('PAN', 'PC', 'AS'), A)) == {'A': [0, 1]}      # by the other team
    assert scouting.assisted(_pbp(AS, OTHER, A)) == {'A': [0, 1]}                # two rows away
    two = pd.concat([_pbp(AS), _pbp(A, game=2)], ignore_index=True)              # the game before
    assert scouting.assisted(two) == {'A': [0, 1]}


def test_layups_and_dunks_are_baskets():
    kinds = ['LAYUPMD', 'DUNK', '2FGM', '3FGM']
    assert scouting.assisted(_pbp(*[('OLY', 'PA', k) for k in kinds])) == {'A': [0, 4]}
    padded = _pbp(('OLY       ', 'P009754   ', '2FGM      '), ('OLY', 'P000001   ', 'AS        '))
    assert scouting.assisted(padded) == {'009754': [1, 1]}


@pytest.mark.parametrize('folder', [os.path.join('.', build_scouting.CACHE_DIR), os.path.abspath(build_scouting.CACHE_DIR)])
def test_any_spelling_of_the_real_cache_reads_the_lineups_file(monkeypatch, folder):
    monkeypatch.setattr(build_scouting.build_lineups, 'pbp_source', lambda season: 'the lineups file')
    assert build_scouting._pbp_path(CURRENT_SEASON, folder) == 'the lineups file'


def _roles(season):
    with open(os.path.join(CACHE, f'roles_{season}.json'), encoding='utf-8') as f:
        return json.load(f)


def test_roles_of_loyd():
    for season, share, baskets in ((2021, 0.20, 105), (2025, 0.58, 118)):
        made, total = _roles(season)['009754']
        assert (round(made / total, 2), total) == (share, baskets)


def test_league_share_of_each_season():
    # a new season has no file until its first games
    current = [CURRENT_SEASON] if os.path.exists(os.path.join(CACHE, f'roles_{CURRENT_SEASON}.json')) else []
    for season in COMPLETED_SEASONS + current:
        rows = _roles(season).values()
        share = sum(a for a, _ in rows) / sum(b for _, b in rows)
        assert 0.44 <= share <= 0.60, (season, share)


def test_most_assists_find_their_basket():
    # a few seasons only: an early one, where the assist is often written first, one between and a late one
    for season in (2007, 2012, 2025):
        kinds = pd.read_csv(os.path.join(CACHE, f'pbp_{season}.csv'), usecols=['PLAYTYPE'])['PLAYTYPE']
        matched = sum(a for a, _ in _roles(season).values()) / (kinds.str.strip() == 'AS').sum()
        assert 0.88 <= matched <= 1, (season, matched)


# ── The page's numbers ───────────────────────────────────────────────────────

def _row(season, gc, team, player, opp='ZZZ', **kw):
    """One player's box score of one game; all counts 0 unless given."""
    row = {c: 0 for c in build_scouting.clubs.USECOLS}
    row.update(season=season, gamecode=gc, date=f'{season}-{gc:04d}', phase='RS', team=team, opp=opp, home=True,
               won=True, team_pts=80, opp_pts=70, starter=True, player_id=player, player_name=f'{player}, P',
               minutes=20.0)
    row.update(kw)
    return row


def test_used_and_rebound_rates_follow_minutes():
    for minutes, used in ((40.0, 0.2), (20.0, 0.4)):
        rows = [_row(2010, 1, 'AAA', 'A', 'BBB', minutes=minutes, fg2a=10, oreb=2, dreb=4),
                _row(2010, 1, 'AAA', 'B', 'BBB', minutes=200 - minutes, fg2a=40, oreb=8, dreb=16),
                _row(2010, 1, 'BBB', 'C', 'AAA', minutes=200.0, fg2a=50, oreb=10, dreb=30)]
        a = scouting.season_table(pd.DataFrame(rows), {}).set_index('player').loc['A']
        share = minutes / 40
        assert a['used'] == pytest.approx(used)
        assert a['oreb'] == pytest.approx(2 / ((10 + 30) * share))
        assert a['dreb'] == pytest.approx(4 / ((20 + 10) * share))


def test_the_season_table_adds_up():
    rows = [_row(2010, 2, 'BBB', 'A', minutes=30.0, pts=20, fg2m=4, fg2a=6, fg3m=2, fg3a=6, ftm=6, fta=6, reb=5, ast=3,
                 tov=2),
            _row(2010, 1, 'AAA', 'A', minutes=10.0, pts=0, fg2a=8)]
    a = scouting.season_table(pd.DataFrame(rows), {2010: {'A': [3, 4]}}).iloc[0]
    assert (a['team'], a['clubs'], a['gp'], a['min'], a['made'], a['fg3a']) == ('BBB', 2, 2, 40, 6, 6)
    assert (a['mpg'], a['pts'], a['pts36'], a['reb36'], a['ast36']) == pytest.approx((20, 10, 18, 4.5, 2.7))
    assert a['asd'] == 0.75 and a['f3'] == 0.3 and a['p3'] == pytest.approx(1 / 3)
    assert a['efg'] == pytest.approx(7 / 20) and a['ftr'] == 0.3
    assert a['tov'] == pytest.approx(2 / (20 + 0.44 * 6 + 2))


def _table(*rows):
    """A season table of (season, player, team) with values that reach every bar unless given."""
    base = {'clubs': 1, 'gp': 20, 'min': 400.0, 'made': 60, 'fg3a': 80, 'mpg': 20.0, 'pts': 8.0,
            **{k: 0.3 for k in scouting.LASTING if k not in ('mpg',)}}
    return pd.DataFrame([{**base, 'season': s, 'player': p, 'team': t, **kw} for s, p, t, kw in rows])


def test_listed_uses_last_season_until_the_bar():
    table = _table((2010, 'A', 'OLD', {}), (2011, 'A', 'NEW', {'min': 149.0}),
                   (2010, 'B', 'OLD', {}), (2011, 'B', 'NEW', {'min': 150.0, 'made': 20}),
                   (2010, 'C', 'OLD', {}),
                   (2010, 'D', 'OLD', {'min': 100.0}), (2011, 'D', 'NEW', {'made': 19}),
                   (2009, 'E', 'OLD', {}), (2011, 'E', 'NEW', {'min': 10.0}))
    got = scouting.listed(table, 2011).set_index('player')
    assert list(got.index) == ['A', 'B']
    assert (got.at['A', 's'], got.at['A', 'team'], got.at['A', 'min']) == (2010, 'NEW', 400)
    assert (got.at['B', 's'], got.at['B', 'team'], got.at['B', 'min']) == (2011, 'NEW', 150)


def test_pairs_need_consecutive_seasons_and_one_club():
    table = _table((2009, 'GAP', 'X', {}), (2011, 'GAP', 'X', {}),
                   (2010, 'TWO', 'X', {'clubs': 2}), (2011, 'TWO', 'X', {}),
                   (2010, 'FEW', 'X', {'gp': 11}), (2011, 'FEW', 'X', {}),
                   (2010, 'SAME', 'X', {}), (2011, 'SAME', 'X', {}),
                   (2010, 'MOVE', 'X', {}), (2011, 'MOVE', 'Y', {}),
                   (2011, 'LATE', 'X', {}), (2012, 'LATE', 'Y', {}))
    got = scouting.movers(table, 2011).set_index('player')
    assert sorted(got.index) == ['MOVE', 'SAME']
    assert bool(got.at['MOVE', 'moved']) and not got.at['SAME', 'moved'] and got.at['MOVE', 'season'] == 2011


def _pairs(noise, seasons=range(2008, 2020), n=200, seed=1):
    """Movers built as next = 0.1 + 0.8 * now + noise(season)."""
    rng = np.random.default_rng(seed)
    out = []
    for s in seasons:
        now = rng.uniform(0, 1, n)
        nxt = 0.1 + 0.8 * now + rng.normal(0, noise(s), n)
        frame = {'season': s, 'moved': True, 'fg3a_0': 80, 'fg3a_1': 80}
        for k in scouting.LASTING:
            frame.update({f'{k}_0': now, f'{k}_1': nxt})
        out.append(pd.DataFrame(frame))
    return pd.concat(out, ignore_index=True)


def test_lasting_recovers_a_line():
    pairs = _pairs(lambda s: 0.05)
    # stayers and pairs under 50 tries on either side are not used
    stayers = pairs.assign(moved=False, **{f'{k}_1': 9.0 for k in scouting.LASTING})
    few = pairs.head(30).assign(fg3a_1=49, p3_1=9.0)
    rows = scouting.lasting(pd.concat([pairs, stayers, few.assign(**{f'{k}_1': few[f'{k}_0'] for k in scouting.LASTING
                                                                     if k != 'p3'})], ignore_index=True))
    assert [r['k'] for r in rows] == list(scouting.LASTING)
    got = {r['k']: r for r in rows}
    p3 = got['p3']
    assert p3['n'] == len(pairs) and got['f3']['n'] == len(pairs) + 30
    assert abs(p3['b'] - 0.8) < 0.05 and abs(p3['a'] - 0.1) < 0.05 and p3['lo'] < 0 < p3['hi']
    assert 0.70 <= p3['inside'] <= 0.90


def test_a_row_that_misses_too_often_is_left_out():
    pairs = _pairs(lambda s: 0.3 if s >= scouting.FIRST_CHECK else 0.02,
                   seasons=range(2000, scouting.FIRST_CHECK + 1))
    assert scouting.lasting(pairs) == []


def _growing(n=200, seed=3):
    """Movers whose misses grow with the number: next = 0.5 + 0.8 * now + noise of the root of now."""
    rng = np.random.default_rng(seed)
    out = []
    for s in range(2008, 2020):
        now = rng.uniform(0.2, 10, n)
        nxt = 0.5 + 0.8 * now + rng.normal(0, 0.4, n) * np.sqrt(0.5 + 0.8 * now)
        frame = {'season': s, 'moved': True, 'fg3a_0': 80, 'fg3a_1': 80}
        for k in scouting.LASTING:
            frame.update({f'{k}_0': now, f'{k}_1': nxt})
        out.append(pd.DataFrame(frame))
    return pd.concat(out, ignore_index=True)


def test_the_range_of_assists_and_rebounds_widens_with_the_number():
    got = {r['k']: r for r in scouting.lasting(_growing())}
    assert scouting.SCALED == ('ast36', 'reb36')
    # the same misses: a range that widens covers the highest quarter, one width does not
    for k in scouting.SCALED:
        assert got[k]['scaled'] is True and min(got[k]['quarters']) >= 0.75, k
    assert 'scaled' not in got['used'] and got['used']['quarters'][3] < 0.70


def test_the_range_of_a_row():
    # the same numbers as in tests/js/scouting-core.test.js
    assert scouting.drawn(2.7, 0.483, 0.827, -0.623, 0.647, True) == pytest.approx((1.6892, 3.7822), abs=5e-5)
    assert scouting.drawn(2.7, 0.483, 0.827, -0.623, 0.647, False) == pytest.approx((2.0929, 3.3629), abs=5e-5)
    # an expected value under the floor still has a root
    assert scouting.drawn(0.0, -0.2, 1.0, -1.0, 1.0, True) == pytest.approx((-0.5162, 0.1162), abs=5e-5)


def test_what_a_lasting_row_says_about_its_check():
    pairs = _pairs(lambda s: 0.05)
    stayers = pairs.head(300).assign(moved=False)
    stayers = stayers.assign(**{f'{k}_1': stayers[f'{k}_0'] for k in scouting.LASTING})
    got = {r['k']: r for r in scouting.lasting(pd.concat([pairs, stayers], ignore_index=True))}
    f3 = got['f3']
    assert (f3['n'], f3['checked'], f3['stayed']) == (len(pairs), (pairs['season'] >= scouting.FIRST_CHECK).sum(), 300)
    assert len(f3['quarters']) == 4 and all(0 <= q <= 1 for q in f3['quarters'])
    assert f3['inside'] == pytest.approx(np.mean(f3['quarters']), abs=0.01)
    assert f3['r'][1] == 1.0 and 0.9 < f3['r'][0] < 1.0
    # nobody stayed: no correlation
    assert scouting.lasting(pairs)[0]['r'][1] is None and scouting.lasting(pairs)[0]['stayed'] == 0


def _games(player, *stints, season=2010, start=1):
    """`stints` of (team, games, minutes, points) in playing order."""
    rows, gc = [], start
    for team, n, minutes, pts in stints:
        for _ in range(n):
            rows.append(_row(season, gc, team, player, minutes=float(minutes), pts=pts))
            gc += 1
    return rows


def _after(rows):
    pg = pd.DataFrame(rows)
    got = scouting.after(pg, scouting.season_table(pg, {}), int(pg['season'].max()))
    assert [(r['when'], r['group'], r['kind']) for r in got] == [
        (w, g, k) for w in ('during', 'between') for g in ('low', 'high') for k in ('moved', 'stayed')]
    return {(r['when'], r['group'], r['kind']): r for r in got}


def test_moves_during_a_season():
    got = _after(_games('A', ('X', 8, 25, 10), ('Y', 8, 15, 4)))
    assert got['during', 'high', 'moved'] == {'when': 'during', 'group': 'high', 'kind': 'moved', 'n': 1, 'less': 1,
                                              'min': [-10.0, -10.0, -10.0], 'pts': [-6.0, -6.0, -6.0]}
    assert got['during', 'low', 'moved']['n'] == 0 and got['during', 'low', 'moved']['pts'] == [None] * 3
    # seven games are too few, on either side
    assert _after(_games('A', ('X', 7, 25, 10), ('Y', 8, 15, 4)))['during', 'high', 'moved']['n'] == 0
    assert _after(_games('A', ('X', 8, 25, 10), ('Y', 7, 15, 4)))['during', 'high', 'moved']['n'] == 0
    # back to the first club: the stints overlap
    back = _after(_games('A', ('X', 8, 25, 10), ('Y', 8, 15, 4), ('X', 1, 15, 4)))
    assert back['during', 'high', 'moved']['n'] == 0 and back['during', 'high', 'stayed']['n'] == 0


def test_stayers_are_cut_into_halves():
    # 19 games: the middle one belongs to the second half
    got = _after(_games('A', ('X', 9, 10, 2), ('X', 1, 10, 12), ('X', 9, 10, 2)))
    assert got['during', 'low', 'stayed']['n'] == 1 and got['during', 'low', 'stayed']['less'] == 0
    assert got['during', 'low', 'stayed']['pts'] == [1.0, 1.0, 1.0]
    assert _after(_games('A', ('X', 17, 10, 2)))['during', 'low', 'stayed']['n'] == 0


def test_moves_between_seasons():
    rows = (_games('M', ('X', 8, 20, 10)) + _games('M', ('Y', 8, 18, 7), season=2011)
            + _games('S', ('X', 8, 19, 5), start=20) + _games('S', ('X', 8, 19, 5), season=2011, start=20)
            + _games('F', ('X', 7, 19, 5), start=40) + _games('F', ('X', 8, 19, 5), season=2011, start=40))
    got = _after(rows)
    assert got['between', 'high', 'moved'] == {'when': 'between', 'group': 'high', 'kind': 'moved', 'n': 1, 'less': 1,
                                               'min': [-2.0] * 3, 'pts': [-3.0] * 3}
    assert got['between', 'low', 'stayed']['n'] == 1 and got['between', 'low', 'stayed']['less'] == 0


def test_no_nan():
    # no three, no free throw, no rebound, no turnover, no birth date
    rows = [r for gc in range(1, 11) for r in (
        _row(2010, gc, 'AAA', 'A', 'BBB', minutes=20.0, fg2m=2, fg2a=4, pts=4),
        _row(2010, gc, 'BBB', 'B', 'AAA', minutes=20.0, fg2m=2, fg2a=4, pts=4))]
    index, players = build_scouting.build(pd.DataFrame(rows), {2010: {}}, {}, None, 2010, {})
    json.dumps([index, players], allow_nan=False)
    a = index['players'][0]
    assert a['c'] == 'A' and a['age'] is None and a['v']['asd'] is None and a['v']['f3'] == 0
    assert a['l'] is None and a['p'] == {'tov': 0, 'oreb': None, 'dreb': None}
    assert list(a['b']) == list(scouting.LASTING) and a['b']['mpg'] == 20 and a['b']['f3'] == 0
    assert a['b']['p3'] is None and a['b']['asd'] is None
