import numpy as np
import pandas as pd
import pytest

import clubs
import greatest_teams as gt


def row(season, rating, finish='rs', gp=30, w=20, rank=1, teams=10):
    return {'season': season, 'rating': rating, 'finish': finish, 'gp': gp, 'w': w, 'l': gp - w, 'rank': rank, 'teams': teams}


def season(year, *ratings, **kw):
    """{team: [row]} of one season: teams T0, T1, ... with these ratings."""
    return {f'T{i}': [row(year, r, **kw)] for i, r in enumerate(ratings)}


def merge(*parts):
    out = {}
    for part in parts:
        for t, rows in part.items():
            out.setdefault(t, []).extend(rows)
    return out


# ── strength ──

def test_strength_is_the_rating_over_the_seven_best_others():
    st = gt.strengths(season(2010, 10, 9, 8, 7, 6, 5, 4, 3, 2, -20))
    assert st[2010, 'T0'] == pytest.approx(10 - (9 + 8 + 7 + 6 + 5 + 4 + 3) / 7)
    assert st[2010, 'T8'] == pytest.approx(2 - (10 + 9 + 8 + 7 + 6 + 5 + 4) / 7)


def test_an_unrated_row_changes_nobodys_strength():
    rows = season(2021, 5, 1, -2)
    plus = merge(rows, {'EXP': [row(2021, None, 'expelled', rank=None, teams=None)]})
    assert gt.strengths(plus) == gt.strengths(rows)


def test_a_small_season_uses_all_other_teams_and_one_team_has_no_strength():
    assert gt.strengths(season(2010, 6, 2, -5)) == {(2010, 'T0'): 7.5, (2010, 'T1'): 1.5, (2010, 'T2'): -9}
    assert gt.strengths(season(2010, 6)) == {}


def test_seasons_do_not_mix():
    st = gt.strengths(merge(season(2010, 4, 0), season(2011, 9, 1)))
    assert st[2010, 'T0'] == 4 and st[2011, 'T0'] == 8


# ── ranked ──

def test_the_bonus_is_for_the_title_the_lost_final_and_the_final_four():
    rows = {f: [row(2010, 1.0, f)] for f in ('title', 'final', 'ff', 'po', 'ts', 'rs', 'pi', 'stopped')}
    strength = gt.strengths(rows)
    found = {r['t']: r['sc'] - r['st'] for r in gt.ranked(rows, strength, None)}
    assert found == {'title': 4, 'final': 2, 'ff': 1, 'po': 0, 'ts': 0, 'rs': 0, 'pi': 0, 'stopped': 0}


def test_rows_have_the_shape_of_the_file():
    rows = {'AAA': [row(2010, 3.456, 'final', gp=22, w=18, rank=2, teams=24)]}
    assert gt.ranked(rows, {(2010, 'AAA'): 3.456}, None) == [
        {'t': 'AAA', 's': 2010, 'w': 18, 'l': 4, 'f': 'final', 'r': 2, 'n': 24, 'st': 3.46, 'sc': 5.46, 'a': 1, 'b': 1}]


def order(*teams):
    """The ranked (team, season) of [(team, season, strength, finish)]."""
    rows = merge(*[{t: [row(s, 0.0, f)]} for t, s, _, f in teams])
    return [(r['t'], r['s']) for r in gt.ranked(rows, {(s, t): st for t, s, st, _ in teams}, None)]


def test_order_is_score_then_strength_then_the_newer_season():
    assert order(('CHA', 2012, 1.0, 'title'), ('STR', 2010, 5.0, 'rs')) == [('STR', 2010), ('CHA', 2012)]
    assert order(('OLD', 2010, 3.0, 'rs'), ('NEW', 2012, 3.0, 'rs')) == [('NEW', 2012), ('OLD', 2010)]


def test_unrounded_values_decide():
    assert order(('LOW', 2012, 3.001, 'rs'), ('TOP', 2010, 3.004, 'rs')) == [('TOP', 2010), ('LOW', 2012)]


def test_places_have_no_gaps_and_b_follows_strength_alone():
    rows = merge({'AAA': [row(2010, 9.0, 'rs')]}, {'BBB': [row(2010, 5.0, 'title')]}, {'CCC': [row(2010, 6.0, 'ff')]})
    found = gt.ranked(rows, {(2010, 'AAA'): 9.0, (2010, 'BBB'): 5.5, (2010, 'CCC'): 6.0}, None)
    assert [(r['t'], r['a'], r['b']) for r in found] == [('BBB', 1, 3), ('AAA', 2, 1), ('CCC', 3, 2)]


def test_a_season_without_a_champion_waits_and_joins_whole():
    rows = merge(season(2010, 5, 1), season(2020, 8, -1))
    rows['T1'][-1]['finish'] = 'po'                     # out already, but the season is open
    rows['T0'][-1]['finish'] = 'playing'
    strength = gt.strengths(rows)
    assert {r['s'] for r in gt.ranked(rows, strength, 2020)} == {2010}
    rows['T0'][-1]['finish'] = 'title'
    found = gt.ranked(rows, strength, None)
    assert [r['s'] for r in found].count(2020) == 2 and gt.now(rows, strength, found, None) is None


# ── now ──

def test_now_takes_teams_with_five_games_and_places_them_among_the_ranked():
    rows = merge(season(2010, 8, 4, 0), {'AAA': [row(2020, 7.0, 'playing', gp=5, w=4, rank=2, teams=3)],
                                         'BBB': [row(2020, 9.0, 'playing', gp=4)],
                                         'CCC': [row(2020, -6.0, 'po', gp=6, w=1, rank=3, teams=3)]})
    strength = gt.strengths(rows)          # 2010: 6, 0, -6; 2020: AAA 5.5, BBB 8.5, CCC -14
    past = gt.ranked(rows, strength, 2020)
    assert gt.now(rows, strength, past, 2020) == {'season': 2020, 'teams': [
        {'t': 'AAA', 's': 2020, 'w': 4, 'l': 1, 'r': 2, 'n': 3, 'st': 5.5, 'b': 2},
        {'t': 'CCC', 's': 2020, 'w': 1, 'l': 5, 'r': 3, 'n': 3, 'st': -14.0, 'b': 4}]}


def test_now_places_an_equal_strength_beside_the_ranked_one():
    rows = merge(season(2010, 4, 0), season(2020, 4, 0))
    strength = gt.strengths(rows)
    past = gt.ranked(rows, strength, 2020)
    assert [r['b'] for r in gt.now(rows, strength, past, 2020)['teams']] == [1, 2]


def test_now_is_none_without_games_or_with_too_few():
    rows = season(2010, 4, 0)
    strength = gt.strengths(rows)
    past = gt.ranked(rows, strength, None)
    assert gt.now(rows, strength, past, 2020) is None
    rows = merge(rows, season(2020, 4, 0, gp=gt.MIN_GAMES - 1, w=2, finish='playing'))
    assert gt.now(rows, gt.strengths(rows), past, 2020) is None


# ── gap_sd ──

def games(year, results, first=1):
    """Team-game rows of [(home, away, margin of the home team, phase)]."""
    out = []
    for gc, (home, away, margin, phase) in enumerate(results, first):
        for team, opp, at_home, m in ((home, away, True, margin), (away, home, False, -margin)):
            out.append({'season': year, 'gamecode': gc, 'team': team, 'opp': opp, 'home': at_home, 'phase': phase,
                        'margin': float(m)})
    return pd.DataFrame(out)


# EEE has one game: without it nothing is known about it
RESULTS = [('AAA', 'BBB', 12, 'RS'), ('BBB', 'CCC', 3, 'RS'), ('CCC', 'AAA', -7, 'RS'), ('DDD', 'AAA', 1, 'RS'),
           ('BBB', 'DDD', 15, 'RS'), ('CCC', 'DDD', -4, 'RS'), ('AAA', 'CCC', 20, 'PO'), ('DDD', 'BBB', -9, 'RS'),
           ('AAA', 'EEE', 30, 'RS'), ('BBB', 'AAA', 5, 'FF'), ('CCC', 'BBB', 6, 'RS')]

# ten teams, so that only the best seven of the nine others count; every pair twice, better teams tend to win
TEN = [(f'T{h}', f'T{a}', 3 * (a - h) + (7 * h + 11 * a) % 13 - 4 or 1, 'RS') for h in range(10) for a in range(10) if h != a]


def refits(tg):
    """(strength gap, margin without the home edge) of every game: the gap from clubs.ratings without that game, the home
    edge of all games held fixed. A team left without games is average."""
    venue = tg['phase'] != 'FF'
    edge = tg.loc[venue & tg['home'], 'margin'].mean()
    flat = tg.assign(margin=tg['margin'] - np.where(venue, np.where(tg['home'], edge, -edge), 0.0), phase='FF')
    teams = sorted(set(tg['team']))
    out = []
    for gc, g in flat.groupby('gamecode'):
        rated = clubs.ratings(flat[flat['gamecode'] != gc])
        game = g.iloc[0]
        fit = {t: rated.get((game['season'], t), {}).get('rating', 0.0) for t in teams}

        def strength(team):
            others = sorted((v for t, v in fit.items() if t != team), reverse=True)[:gt.OTHERS]
            return fit[team] - sum(others) / len(others)
        out.append((strength(game['team']) - strength(game['opp']), game['margin']))
    return out


def brute(pairs):
    x, y = np.array(pairs).T
    k = (x * y).sum() / (x * x).sum()
    return np.sqrt(((y - k * x) ** 2).mean()) / k


@pytest.mark.parametrize('results', [RESULTS, TEN])
def test_gap_sd_is_that_of_refits_without_each_game(results):
    tg = games(2010, results)
    assert gt.gap_sd(tg, [2010]) == pytest.approx(brute(refits(tg)), abs=1e-6)


def test_gap_sd_pools_the_games_of_the_asked_seasons():
    a, b = games(2010, RESULTS), games(2011, TEN)
    both = pd.concat([a, b, games(2020, [('AAA', 'BBB', 80, 'RS')])], ignore_index=True)
    assert gt.gap_sd(both, [2010, 2011]) == pytest.approx(brute(refits(a) + refits(b)), abs=1e-6)


def test_gap_sd_leaves_annulled_games_out(monkeypatch):
    monkeypatch.setattr(clubs, 'VOID', {2010: {'EEE'}})
    tg = games(2010, RESULTS)
    kept = tg[(tg['team'] != 'EEE') & (tg['opp'] != 'EEE')]
    assert gt.gap_sd(tg, [2010]) == pytest.approx(brute(refits(kept)), abs=1e-6)
