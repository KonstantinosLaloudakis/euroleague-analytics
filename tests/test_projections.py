import numpy as np
import pandas as pd
import pytest

import projections as pr


def games(season, player, n, minutes=20.0, pts=10, team='AAA', name='X, Y', start=1):
    return [{'season': season, 'gamecode': gc, 'date': f'{season}-11-{gc:02d}', 'team': team, 'player_id': player,
             'player_name': name, 'minutes': minutes, 'pts': pts, 'reb': 4, 'ast': 2, 'pir': 8}
            for gc in range(start, start + n)]


def rows(*entries, **kw):
    """Season table from (season, player, gp, min, pts[, impact])."""
    out = []
    for e in entries:
        season, player, gp, minutes, pts, impact = (*e, None)[:6]
        out.append({'season': season, 'player': player, 'gp': gp, 'tot': gp * minutes, 'min': minutes, 'pts': pts,
                    'reb': 4.0, 'ast': 2.0, 'pir': 8.0, 'impact': np.nan if impact is None else impact})
    return pd.DataFrame(out)


def test_season_table_has_one_row_a_player_and_season():
    pg = pd.DataFrame(games(2015, 'A', 2, 10.0, 6) + games(2015, 'A', 1, 40.0, 12, team='BBB', start=3)
                      + games(2016, 'B', 1))
    t = pr.season_table(pg, {(2015, 'A'): 2.5})
    a = t.set_index(['season', 'player']).loc[(2015, 'A')]
    assert (a.gp, a.tot, a['min'], a.pts, a.impact) == (3, 60.0, 20.0, 8.0, 2.5)
    assert len(t) == 2 and np.isnan(t.set_index('player').loc['B'].impact)


def test_a_regular_season_needs_10_games_and_10_minutes():
    t = rows((2015, 'A', 10, 10.0, 1), (2015, 'B', 9, 30.0, 1), (2015, 'C', 30, 9.9, 1))
    assert pr.regular(t).tolist() == [True, False, False]


def test_league_average_is_plain_and_weighted_by_minutes_for_impact():
    t = rows((2015, 'A', 10, 10.0, 4, 1.0), (2015, 'B', 10, 30.0, 8, 5.0), (2015, 'C', 2, 30.0, 40, 50.0),
             (2015, 'D', 10, 20.0, 6), (2016, 'A', 10, 10.0, 4))
    avg = pr.league_average(t)
    assert avg['pts'] == {2015: 6.0, 2016: 4.0}
    assert avg['impact'] == {2015: pytest.approx((1 * 100 + 5 * 300) / 400)}     # D has none, C is no regular


def test_form_weights_seasons_by_age_and_minutes():
    # 2014: 600 minutes, 2 above; 2013: not played; 2012: not a regular season, 3 below, still counted
    t = rows((2014, 'A', 30, 20.0, 12), (2012, 'A', 5, 20.0, 6), (2012, 'B', 30, 5.0, 6))
    f = pr.form(t, {'pts': {2014: 10.0, 2012: 9.0}}, 2015, 'pts')
    assert list(f.index) == ['A']                                               # B has no regular season
    a = f.loc['A']
    assert a.m == pytest.approx((5 * 600 * 2 + 3 * 100 * -3) / (5 * 600 + 3 * 100))
    assert (a.den, a.seasons, a.ls, a['last'], a.last_rel) == (pytest.approx(3.3), 2, 2014, 12, 2)


def test_last_is_the_latest_regular_season_and_seasons_older_than_three_are_left_out():
    t = rows((2014, 'A', 3, 20.0, 30), (2013, 'A', 30, 20.0, 12), (2011, 'A', 30, 20.0, 99))
    f = pr.form(t, {'pts': {2014: 10.0, 2013: 11.0, 2011: 10.0}}, 2015, 'pts')
    assert (f.loc['A'].ls, f.loc['A']['last'], f.loc['A'].last_rel, f.loc['A'].seasons) == (2013, 12, 1, 2)
    assert f.loc['A'].m == pytest.approx((5 * 60 * 20 + 4 * 600 * 1) / (5 * 60 + 4 * 600))


def test_age_on_1_october():
    assert pr.age_on('1990-10-01', 2015) == pytest.approx(25.0, abs=0.01)
    assert pr.whole_age('1990-10-01', 2015) == 25 and pr.whole_age('1990-10-02', 2015) == 24
    assert pr.age_on(None, 2015) is None and pr.whole_age(None, 2015) is None


def test_the_frame_of_a_season_splits_the_age_and_counts_the_seasons_away():
    t = rows((2013, 'A', 30, 20.0, 12), (2014, 'B', 30, 20.0, 12), (2014, 'C', 30, 20.0, 12))
    f = pr.frame(t, {'pts': {2013: 10.0, 2014: 10.0}}, 2015, 'pts', {'A': '1985-10-01', 'B': '1995-10-01'})
    assert f.loc['A'].up == pytest.approx(2.5, abs=0.01) and f.loc['A'].dn == 0 and f.loc['A'].missed == 1
    assert f.loc['B'].dn == pytest.approx(-7.5, abs=0.01) and f.loc['B'].up == 0 and f.loc['B'].missed == 0
    assert (f.loc['C'].dn, f.loc['C'].up) == (0, 0) and np.isnan(f.loc['C'].age)        # unknown age = 27.5
    assert f.loc['A'].mr == pytest.approx(f.loc['A'].m * 2.4 / 10.4)


def made(seasons, coefs, poison=None):
    """Target rows that follow `coefs` exactly; seasons from `poison` on follow nothing."""
    rng = np.random.default_rng(1)
    out = []
    for s in seasons:
        x = rng.normal(size=(20, 4))
        y = coefs[0] + x @ coefs[1:]
        if poison and s >= poison:
            y = rng.normal(size=20) * 100
        out.append(pd.DataFrame(x, columns=['m', 'mr', 'dn', 'up']).assign(season=s, y=y))
    return pd.concat(out, ignore_index=True)


def test_the_fit_of_a_season_uses_earlier_targets_only():
    coefs = np.array([1, 2, -1, 0.5, -0.3])
    t = made([2009, 2010, 2011, 2012, 2013], coefs, poison=2012)
    assert pr.fit_season(t, 2012) == pytest.approx(coefs)
    assert pr.fit_season(t, 2009) is None


def test_a_projection_is_not_below_0_except_impact_and_pir():
    f = pd.DataFrame({'m': [1.0], 'mr': [0.0], 'dn': [0.0], 'up': [0.0]})
    coefs = np.array([-9.0, 1, 0, 0, 0])
    assert pr.predict(coefs, f, 2.0, 'pts').tolist() == [0.0]
    for stat in ('impact', 'pir'):
        assert pr.predict(coefs, f, 2.0, stat).tolist() == [-6.0]


def test_the_level_is_that_of_the_latest_season_before():
    assert pr.level({2012: 1.0, 2014: 3.0, 2015: 9.0}, 2015) == 3.0 and pr.level({2015: 9.0}, 2015) is None


def test_the_range_grows_with_the_number_and_has_a_floor():
    p = np.array([1.0, 2, 3, 4, 5])
    model = pr.fit_range(p, np.array([0.5, -1.0, 1.5, -2.0, 2.5]))
    assert pr.half_width(model, 10.0) == pytest.approx(5.0)
    assert pr.half_width(model, -3.0) == pytest.approx(0.15)        # a tenth of the mean miss
    assert pr.fit_range(p[:1], p[:1]) is None


def test_the_rest_of_the_season_mixes_the_average_so_far_and_the_projection():
    assert pr.blend(5, 10.0, 20.0, 15) == pytest.approx((5 * 10 + 15 * 20) / 20)


def test_best_k_is_the_one_with_the_smallest_squared_error():
    n, now, pre = np.array([5, 10, 20]), np.array([10.0, 2.0, 7.0]), np.array([4.0, 8.0, 1.0])
    assert pr.best_k(n, now, pre, (n * now + 7 * pre) / (n + 7)) == 7


@pytest.mark.parametrize('args, expected', [
    # change, age effect, usual, age, seasons away, seasons of form
    ((-1.0, -0.8, 0.0, 34, 0, 3), [['age', 34]]),
    ((1.0, 0.8, 0.0, 21, 0, 3), [['young', 21]]),
    ((-1.5, 0.0, -1.2, 27, 0, 3), [['above']]),
    ((1.5, 0.0, 1.2, 27, 0, 3), [['below']]),
    ((-1.5, 0.0, 0.0, 27, 0, 1), [['short']]),
    ((-1.5, 0.0, -0.1, 27, 2, 2), [['back', 2]]),
    ((-3.0, -0.8, -1.6, 34, 1, 3), [['above'], ['age', 34]]),       # two at most, largest first
    ((-3.0, -0.8, 0.0, 34, 1, 1), [['back', 1], ['age', 34]]),      # the pull counts once: back, not also short
    ((-1.0, 0.8, -1.8, 21, 0, 3), [['above']]),                     # nothing against the change
    ((-0.4, -0.4, 0.0, 34, 0, 3), []),                              # close to the last season
    ((-2.0, -0.2, -0.1, 30, 0, 3), []),                             # no part worth naming
    ((-1.0, -0.8, 0.0, None, 0, 3), []),
])
def test_reasons(args, expected):
    assert pr.reasons('impact', *args) == expected


@pytest.mark.parametrize('stat, change', [('impact', 0.5), ('min', 1.2), ('pts', 0.8), ('reb', 0.2), ('ast', 0.15),
                                          ('pir', 1.0)])
def test_each_stat_has_its_own_size_of_a_real_change(stat, change):
    assert pr.reasons(stat, -change, -change, 0.0, 34, 0, 3) == [['age', 34]]
    assert pr.reasons(stat, -0.9 * change, -0.9 * change, 0.0, 34, 0, 3) == []


def test_reasons_of_pir_need_bigger_parts():
    assert pr.reasons('pir', -0.8, -0.8, 0.0, 34, 0, 3) == []
    assert pr.reasons('pir', -1.2, -0.8, 0.0, 34, 0, 3) == [['age', 34]]


def league(seasons, n=40):
    """A season table and birth dates of `n` players who play every season, scoring around their own level."""
    rng = np.random.default_rng(2)
    base = rng.uniform(4, 16, n)
    out = [(s, f'P{i:02d}', 30, 20.0, float(base[i] + rng.normal()), float(base[i] / 4 + rng.normal()))
           for s in seasons for i in range(n)]
    born = {f'P{i:02d}': f'{1975 + i % 20}-03-01' for i in range(n)}
    return rows(*out), born


def test_the_past_is_projected_from_earlier_seasons_only():
    t, born = league(range(2007, 2018))
    avg = pr.league_average(t)
    past = pr.history(t, avg, born, 'pts', 2017)
    assert sorted(past.season.unique()) == list(range(2012, 2018))
    later = t.copy()
    later.loc[later.season > 2014, 'pts'] *= 3
    same = pr.history(later, pr.league_average(later), born, 'pts', 2017)
    pd.testing.assert_frame_equal(past[past.season <= 2014], same[same.season <= 2014])
    assert (past.miss == past.actual - past.p).all()


def test_a_projection_has_a_range_from_earlier_misses():
    t, born = league(range(2007, 2018))
    avg = pr.league_average(t)
    past = pr.history(t, avg, born, 'pts', 2017)
    p = pr.project(t, avg, born, 'pts', 2018, past)
    assert len(p) == 40 and (p.lo < p.exp).all() and (p.exp < p.hi).all() and (p.lo >= 0).all()
    assert p.age_effect.abs().max() > 0
    assert (p.exp - p.level - p.last_rel).to_numpy() == pytest.approx((p.change).to_numpy())


def test_the_k_of_a_season_is_learned_from_earlier_seasons_only():
    rng = np.random.default_rng(3)
    cuts = pd.DataFrame({'season': np.repeat([2012, 2013, 2014, 2015], 20), 'n': 10,
                         'now': rng.uniform(0, 20, 80), 'pre': rng.uniform(0, 20, 80)})
    cuts['rest'] = pr.blend(cuts.n, cuts.now, cuts.pre, 7)
    later = cuts.copy()
    later.loc[later.season >= 2014, 'rest'] = later.loc[later.season >= 2014, 'now']     # would ask for k = 1
    mine, poisoned = pr.rest_test(cuts), pr.rest_test(later)
    assert poisoned[poisoned.season <= 2014].p.to_numpy() == pytest.approx(mine[mine.season <= 2014].p.to_numpy())


def test_the_range_a_season_is_tested_with_comes_from_earlier_seasons_only():
    p = np.arange(1.0, 6.0)
    sizes = {2012: 0.5, 2013: 0.5, 2014: 0.5, 2015: 0.6, 2016: 100.0}       # |miss| / p
    past = pd.DataFrame([(s, x, size * x) for s, size in sizes.items() for x in p], columns=['season', 'p', 'miss'])
    assert pr.inside_share(past) == 0       # 2015 is judged by 0.5 p, not by what came with it or later


def test_the_range_of_a_projected_season_comes_from_earlier_misses_only():
    t, born = league(range(2007, 2018))
    avg = pr.league_average(t)
    past = pr.history(t, avg, born, 'pts', 2017)
    later = past.copy()
    later.loc[later.season >= 2015, 'miss'] *= 100
    mine, poisoned = (pr.project(t, avg, born, 'pts', 2015, x) for x in (past, later))
    assert mine.hi.notna().all()
    pd.testing.assert_frame_equal(mine[['lo', 'hi']], poisoned[['lo', 'hi']])


def test_rest_rows_are_cut_after_5_to_25_games_with_8_left():
    pg = pd.DataFrame(games(2012, 'A', 5, pts=4) + games(2012, 'A', 13, pts=16, start=6) + games(2012, 'B', 12))
    past = pd.DataFrame({'season': [2012, 2012], 'player': ['A', 'B'], 'p': [11.0, 9.0]})
    r = pr.rest_history(pg, past, 'pts')
    assert r[['season', 'n', 'now', 'pre', 'rest']].values.tolist() == [
        [2012, 5, 4.0, 11.0, 16.0], [2012, 10, 10.0, 11.0, 16.0]]
