import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import home_court as hc
from player_games import FORFEITS
from season_config import FIRST_BOX_SEASON, season_label

CLUBS = [f'C{i:02d}' for i in range(12)]


def league(seasons=1, clubs=CLUBS, edge=4.0, noise=0.0, seed=1, first=2000):
    """Games in the shape of `home_court`'s table: a double round robin a season, strengths drawn anew each season."""
    rng = np.random.default_rng(seed)
    rows = []
    for season in range(first, first + seasons):
        strength = dict(zip(clubs, rng.normal(0, 6, len(clubs))))
        pairs = [(h, a) for h in clubs for a in clubs if h != a]
        for code, (h, a) in enumerate(pairs, 1):
            margin = strength[h] - strength[a] + edge + noise * rng.normal()
            rows.append(game(season=season, gamecode=code, home=h, away=a, hs=80 + margin, **{'as': 80}))
    return pd.DataFrame(rows)


def game(**values):
    row = {'season': 2000, 'comp': None, 'gamecode': 1, 'date': '2000-10-01', 'phase': 'RS', 'home': 'AAA',
           'away': 'BBB', 'hs': 80, 'as': 70, 'crowd': np.nan, 'arena': 'Hall', 'arena_code': None, 'abroad': False}
    return {**row, **values}


def table(*rows):
    return pd.DataFrame([game(**{'gamecode': i, **r}) for i, r in enumerate(rows, 1)])


def add_margin(games, extra):
    return games.assign(hs=games['hs'] + extra)


# ── fit ──

def test_no_effect_gives_zero():
    games = league()
    mark = (np.arange(len(games)) % 3 == 0).astype(float)
    assert hc.fit(games, {'mark': mark})['mark'][0] == pytest.approx(0, abs=1e-6)


def test_a_club_abroad_all_season_is_not_pulled_to_the_average():
    games = league()
    games['abroad'] = games['home'] == CLUBS[0]
    games = add_margin(games, -4.0 * games['abroad'])       # club 0 has no edge at all
    effect = hc.fit(games, {'abroad': games['abroad'].astype(float)})['abroad'][0]
    assert effect == pytest.approx(-4, abs=1e-6)


def with_crowds(games, effect, seed=2):
    ratio = np.random.default_rng(seed).uniform(0.3, 1.7, len(games))
    usual = games['home'].map({c: 3000 + 500 * i for i, c in enumerate(CLUBS)})
    games = games.assign(crowd=usual * ratio)
    # the effect of the crowd as the fit sees it: against the club's average of that season
    mine = games.groupby(['home', 'season'])['crowd'].transform('mean')
    return add_margin(games, effect * (games['crowd'] / mine - 1))


def test_a_crowd_effect_put_in_is_found():
    double, _ = hc.crowd_groups(with_crowds(league(20, noise=11), 5))
    assert abs(double['v'] - 5) <= double['e'] < 2


def test_none_is_found_when_there_is_none():
    double, groups = hc.crowd_groups(with_crowds(league(20, noise=11), 0))
    assert abs(double['v']) <= double['e']
    assert all(abs(g['v']) <= g['e'] for g in groups if g['e'] is not None)


def test_the_range_covers():
    inside = 0
    for seed in range(200):
        games = league(3, CLUBS[:6], noise=11, seed=seed)
        mark = (np.random.default_rng(1000 + seed).random(len(games)) < 0.4).astype(float)
        value, width = hc.fit(add_margin(games, 2 * mark), {'mark': mark})['mark']
        inside += abs(value - 2) <= width
    assert 180 <= inside <= 198


def test_an_effect_without_a_game_is_unknown():
    games = league()
    assert hc.fit(games, {'none': np.zeros(len(games))})['none'] == (None, None)


# ── season rows ──

def test_season_rows_leave_out_playoffs_final_four_forfeits_and_games_abroad():
    season, code = sorted(FORFEITS)[0]
    games = table({'season': season, 'hs': 90}, {'season': season, 'phase': 'TS', 'hs': 60},
                  {'season': season, 'phase': 'PO'}, {'season': season, 'phase': 'PI'},
                  {'season': season, 'phase': 'FF', 'crowd': 9000}, {'season': season, 'gamecode': code, 'crowd': 9000},
                  {'season': season, 'abroad': True, 'crowd': 1000})
    row, = hc.season_rows(games)
    assert (row['s'], row['n'], row['win'], row['v']) == (season, 2, 50.0, 5.0)
    assert row['known'] == 20.0         # of the five games outside the Final Four that were played
    assert 'comp' not in row


def test_the_supro_league_has_its_own_row_and_is_in_no_span():
    games = table({'hs': 90}, {'comp': 'S', 'hs': 60})
    assert [(r.get('comp'), r['v']) for r in hc.season_rows(games)] == [(None, 20.0), ('S', -10.0)]
    assert hc.spans(games, None)['new']['n'] == 1


def test_unknown_crowds_are_not_zero():
    row, = hc.season_rows(table({'crowd': 4000}, {'crowd': 6000}, {'crowd': np.nan}))
    assert (row['crowd'], row['known']) == (5000, 66.7)


def test_figures_are_stored_nearly_exact():
    row, = hc.season_rows(table({'hs': 90}, {'hs': 71}, {'hs': 60}))
    assert (row['win'], row['v']) == (66.67, 3.667)


def test_the_range_is_that_of_95_percent():
    assert hc._mean_range([1, 2, 3, 4, 5]) == (3.0, 1.386)         # 1.96 * sqrt(2.5 / 5); 90% would be 1.163


def test_a_season_with_few_known_crowds_has_none():
    few = table({'crowd': 4000}, {}, {})
    assert hc.season_rows(few)[0]['crowd'] is None
    closed = few.assign(season=hc.NO_CROWDS)
    assert hc.season_rows(closed)[0]['crowd'] == 4000


def test_spans_are_cut_around_the_season_without_crowds():
    closed = hc.NO_CROWDS
    games = table(*[{'season': s} for s in range(1998, closed + 8)])
    spans = hc.spans(games, closed + 7)
    assert {k: (v['from'], v['to'], v['n']) for k, v in spans.items()} == {
        'old': (1998, 1999, 2), 'new': (2000, closed + 6, closed + 6 - 2000),
        'closed': (closed, closed, 1), 'around': (closed - 4, closed + 5, 8)}
    assert spans['around']['blocks'] == [[closed - 4, closed - 1], [closed + 2, closed + 5]]
    assert set(hc.spans(table({'season': 2001}), None)) == {'new'}


def test_the_season_being_played_is_in_no_span():
    closed = hc.NO_CROWDS
    games = table(*[{'season': s} for s in range(1998, closed + 8)])
    assert hc.spans(games, 1999)['old']['n'] == 1
    assert 'closed' not in hc.spans(games, closed)
    assert hc.spans(games, closed + 3)['around']['n'] == 7


def test_a_block_around_without_games_is_left_out():
    closed = hc.NO_CROWDS
    before = table(*[{'season': s} for s in range(closed - 2, closed + 1)])
    assert hc.spans(before, None)['around']['blocks'] == [[closed - 2, closed - 1]]
    after = table({'season': closed + 2})
    assert hc.spans(after, None)['around']['blocks'] == [[closed + 2, closed + 2]]


# ── crowds ──

def test_crowd_groups_use_the_clubs_own_average():
    # a small club in front of twice its usual crowd and a big one in front of its usual
    games = table(*[{'home': 'AAA', 'crowd': c} for c in (100, 100, 100, 100, 600)],
                  *[{'home': 'BBB', 'away': 'AAA', 'crowd': 10000}] * 5,
                  *[{'home': 'CCC', 'crowd': 500}] * 4)          # fewer than 5 home games: left out
    _, groups = hc.crowd_groups(games)
    assert [(g['lo'], g['hi'], g['n']) for g in groups] == [(0, 70, 4), (70, 90, 0), (90, 110, 5), (110, 130, 0),
                                                            (130, None, 1)]
    assert groups[2]['v'] == 0 and groups[2]['e'] is None


@pytest.mark.parametrize('season', [1999, hc.NO_CROWDS, hc.NO_CROWDS + 1])
def test_crowd_groups_leave_seasons_out(season):
    games = table(*[{'season': season, 'crowd': 1000}] * 5)
    assert sum(g['n'] for g in hc.crowd_groups(games)[1]) == 0


def test_a_club_needs_three_known_home_crowds_before_the_season_is_shown():
    games = table(*[{'season': 2001, 'crowd': 1000}] * 3, *[{'season': 2001, 'home': 'BBB', 'away': 'AAA',
                                                            'crowd': 3000, 'abroad': True}] * 3,
                  *[{'season': 2002, 'crowd': 5000}] * 3)
    assert hc.club_crowds(games, 2002) == {'s': 2001, 'rows': [{'c': 'BBB', 'n': 3, 'avg': 3000},
                                                               {'c': 'AAA', 'n': 3, 'avg': 1000}]}
    assert hc.club_crowds(games[games['season'] == 2002].assign(away='AAA'), 2002)['s'] == 2002


def test_an_unknown_crowd_is_no_crowd_of_a_club():
    games = table(*[{'season': 2001, 'crowd': c} for c in (1000, 2000, np.nan)], {'season': 2001, 'crowd': 3000},
                  *[{'season': 2002, 'crowd': c} for c in (5000, 5000, np.nan)])
    # two known home crowds are not three, and the unknown one is not in the average
    assert hc.club_crowds(games, 2002) == {'s': 2001, 'rows': [{'c': 'AAA', 'n': 3, 'avg': 2000}]}


def test_the_crowds_of_a_season_with_few_known_ones_are_not_shown():
    games = table({'season': 2001, 'crowd': 1000}, {'season': 2001, 'crowd': 2000}, {'season': 2002, 'crowd': 9000},
                  {'season': 2002}, {'season': 2002})
    assert hc.club_crowds(games, None)['s'] == 2001
    assert hc.club_crowds(games[games['season'] == 2002], None) is None


def test_largest_once_a_club():
    games = table({'home': 'AAA', 'crowd': 100, 'date': '2000-01-01'}, {'home': 'AAA', 'crowd': 900},
                  {'home': 'CCC', 'crowd': 500, 'date': '2001-01-01'},
                  {'home': 'BBB', 'crowd': 500, 'date': '2000-05-05', 'comp': 'S'},
                  {'home': 'DDD', 'crowd': 999, 'phase': 'FF'}, {'home': 'EEE'})
    rows = hc.largest(games)
    assert [(r['c'], r['crowd']) for r in rows] == [('AAA', 900), ('BBB', 500), ('CCC', 500)]
    assert rows[1]['comp'] == 'S' and 'comp' not in rows[0]
    assert (rows[0]['o'], rows[0]['hs'], rows[0]['as'], rows[0]['g']) == ('BBB', 80, 70, 2)


# ── clubs ──

def test_clubs_are_alphabetical():
    games = league(1, ['ZAL', 'BAR', 'ULK', 'UKS'], noise=8)
    games = pd.concat([games] * 28, ignore_index=True)         # 84 home games each
    rows = hc.club_edges(games)
    assert [(r['c'], r['n']) for r in rows] == [('BAR', 84), ('ULK', 84), ('UKS', 84), ('ZAL', 84)]     # by name
    assert hc.club_edges(league(1, ['ZAL', 'BAR'])) == []       # too few games


def test_clubs_are_compared_with_the_whole_league_of_their_own_seasons():
    """Eight clubs are listed; 2 or 6 others a season play too few games for the list and have 8 points more at
    home. The league's mean counts them, weighted by the listed club's home games in each season."""
    big = [f'B{i}' for i in range(8)]
    seasons, means, weights = [], [], []
    for i in range(8):
        small = [f'S{i}{j}' for j in range(2 if i % 2 else 6)]
        games = league(1, big + small, first=2000 + i, seed=i)
        seasons.append(add_margin(games, 8.0 * games['home'].isin(small)))
        means.append(8 * len(small) / (8 + len(small)))
        weights.append(len(big + small) - 1)
    rows = hc.club_edges(pd.concat(seasons, ignore_index=True))
    assert [r['c'] for r in rows] == big
    assert [r['v'] for r in rows] == [pytest.approx(-np.average(means, weights=weights), abs=1e-3)] * 8


def test_ulker_and_fenerbahce_are_two_clubs():
    arena = hc.ABROAD[[a[0] for a in hc.ABROAD].index('ULK')][2]
    games = table({'home': 'ULK', 'season': hc.ABROAD_SINCE, 'arena': arena},
                  {'home': 'UKS', 'season': hc.ABROAD_SINCE, 'arena': arena})
    assert list(hc.abroad(games)) == [True, False]


def test_abroad_matches_the_club_the_season_and_the_arena_name_or_code():
    games = table({'home': 'TEL', 'season': 2002, 'arena': 'PAOK SPORTS ARENA'},
                  {'home': 'TEL', 'season': 2001, 'arena': 'PAOK SPORTS ARENA'},
                  {'home': 'PAO', 'season': 2002, 'arena': 'PAOK SPORTS ARENA'},
                  {'home': 'DUB', 'season': hc.ABROAD_SINCE + 3, 'arena': 'ZETRA ARENA'},
                  {'home': 'DUB', 'season': hc.ABROAD_SINCE - 1, 'arena': 'ZETRA ARENA'})
    assert list(hc.abroad(games)) == [True, False, False, True, False]


def test_games_abroad_are_counted_by_club_season_and_city():
    games = league(1, ['TEL', 'BBB', 'CCC', 'DDD']).assign(season=2002, arena='Home')
    mine = games.index[games['home'] == 'TEL']
    games.loc[mine[:2], 'arena'] = 'PAOK SPORTS ARENA'
    games.loc[mine[2], 'arena'] = 'PALAVERDE'
    games.loc[mine[0], 'phase'] = 'PO'
    games['abroad'] = hc.abroad(games)
    found = hc.abroad_summary(games)
    assert [(r['c'], r['s'], r['n'], r['city'], r['country']) for r in found['rows']] == [
        ('TEL', 2002, 2, 'Thessaloniki', 'Greece'), ('TEL', 2002, 1, 'Treviso', 'Italy')]
    assert (found['n'], found['rs']) == (3, 2)
    assert found['w'] == int((games.loc[mine, 'hs'] > 80).sum())


# ── unlisted arenas and slips ──

def moved(season, arena, code=None):
    return table({'season': season - 1, 'home': 'AAA', 'arena': 'Old', 'arena_code': 'O1'},
                 {'season': season - 1, 'home': 'BBB', 'arena': 'Other', 'arena_code': 'X1'},
                 {'season': season, 'home': 'AAA', 'arena': arena, 'arena_code': code},
                 {'season': season, 'home': 'AAA', 'arena': arena, 'arena_code': code})


def test_an_unlisted_arena_is_named():
    assert hc.unlisted(moved(2003, 'Other')) == [('AAA', 'Other')]
    assert hc.unlisted(moved(2003, 'Brand new')) == [('AAA', 'Brand new')]      # whether or not others play there
    assert hc.unlisted(moved(2003, 'Old')) == []
    assert hc.unlisted(moved(2003, 'Old with a sponsor', 'O1')) == []           # the same code
    assert hc.unlisted(moved(2003, 'Old', 'O2')) == []                          # the same name


def test_a_final_four_arena_is_not_named():
    games = moved(2003, 'Brand new')
    games.loc[games['season'] == 2003, 'phase'] = 'FF'
    assert hc.unlisted(games) == []


def test_an_arena_somebody_has_checked_is_not_named(monkeypatch):
    for arena in ('Brand new', 'N1'):
        monkeypatch.setattr(hc, 'AT_HOME', {('AAA', arena)})
        assert hc.unlisted(moved(2003, 'Brand new', 'N1')) == []
    monkeypatch.setattr(hc, 'AT_HOME', {('BBB', 'Brand new')})
    assert hc.unlisted(moved(2003, 'Brand new', 'N1')) == [('AAA', 'Brand new')]


def test_a_listed_arena_is_not_named():
    games = moved(2003, 'x').replace({'AAA': 'ULK', 'Other': 'BMW PARK', 'x': 'BMW PARK'}).assign(
        season=lambda g: g['season'] + hc.ABROAD_SINCE - 2003)
    assert hc.unlisted(games) == []


def test_slips_are_not_abroad():
    season, code = 2008, 37
    assert (season, code) in hc.SLIPS and len(hc.SLIPS) == 6
    games = table({'season': season - 1, 'home': 'AVE', 'arena': 'PALA DEL MAURO'},
                  {'season': season, 'home': 'AVE', 'arena': 'PALA DEL MAURO'},
                  {'season': season, 'gamecode': code, 'home': 'AVE', 'arena': 'ANTARES'})
    assert hc.unlisted(games) == [] and not hc.abroad(games).any()


# ── sources and quarters ──

def test_sources_and_quarters_are_home_minus_road():
    box = pd.DataFrame([{'season': 2000, 'gamecode': g, 'home': home, 'fg2m': 10 + 2 * home + g, 'fg2a': 30,
                         'fg3m': 5 + home, 'ftm': 8 + 3 * home, 'tov': 12 - home, 'pf': 20}
                        for g in (1, 2) for home in (True, False)])
    s = hc.sources(box)
    assert (s['two']['v'], s['three']['v'], s['ft']['v'], s['tov']['v'], s['pf']['v']) == (4, 3, 3, -1, 0)
    assert s['fg2'] == [45.0, 38.3]
    info = pd.DataFrame([{'season': 2000, 'gamecode': g, **{f'h{i}': 20 + i for i in range(1, 5)},
                          **{f'a{i}': 20 for i in range(1, 5)}} for g in (1, 2)])
    info.loc[1, 'h1'] = np.nan                  # a game without quarters is left out
    games = table({}, {})
    assert [q['v'] for q in hc.quarters(info, games)] == [1, 2, 3, 4]
    assert hc.quarters(info.iloc[:0], games) == []


# ── findings ──

def est(v, e):
    return {'v': v, 'e': e}


def span(s, v, e, win=60.0):
    return {'from': s, 'to': s + 3, 'n': 100, 'win': win, 'win_e': 3.0, 'v': v, 'e': e}


def payload(**changes):
    groups = [{'lo': a, 'hi': b, 'n': 100, 'win': w, 'v': 0.1, 'e': 1.0}
              for a, b, w in [(0, 70, 69.4), (70, 90, 69.5), (90, 110, 64.7), (110, 130, 53.9), (130, None, 47.4)]]
    base = {
        'current': None, 'first': 1991, 'no_crowds': hc.NO_CROWDS,
        'rows': [{'s': 1991, 'n': 90, 'e': 3.0, 'crowd': 4746}, {'s': 1992, 'n': 90, 'e': 1.8, 'crowd': None},
                 {'s': 1993, 'n': 90, 'e': 1.6, 'crowd': 9536}]
        + [{'s': s, 'n': 90, 'e': 1.8, 'v': 4.0, 'crowd': None} for s in (2000, 2001)],
        'spans': {'old': span(1991, 5.11, 0.70), 'new': span(2000, 3.92, 0.34, 63.0),
                  'closed': span(2020, 2.93, 1.50, 55.2), 'around': span(2016, 3.77, 0.52, 63.3)},
        'sources': {'two': est(1.85, .31), 'three': est(.95, .32), 'ft': est(1.11, .18), 'tov': est(-.87, .12),
                    'pf': est(-.59, .12), 'fg2': [53.5, 51.8], 'quarters': [est(1.0, .2)] * 4},
        'double': est(-.55, 1.37), 'groups': groups,
        'abroad': {**est(-.21, 2.44), 'n': 137, 'w': 82, 'rs': 132,
                   'rows': [{'c': 'TEL', 's': 2002}, {'c': 'DUB', 's': hc.ABROAD_SINCE}]},
        'clubs': [{'c': 'BAS', 'n': 90, **est(2.4, 2.0)}] + [{'c': 'BBB', 'n': 90, **est(1.0, 2.0)}] * 28,
        'largest': [{'c': 'PAR', 'o': 'PAN', 'dt': '2009-03-05', 'crowd': 22567}]}
    return {**base, **changes}


def parts(**changes):
    return hc.findings(payload(**changes))['parts']


def test_the_findings_that_hold():
    found = hc.findings(payload())
    assert found['lede'] == ('Playing at home is worth about 4 points a game in the EuroLeague. We found no sign that '
                             'a bigger crowd makes it worth more.')
    p = found['parts']
    assert list(p) == ['worth', 'sources', 'closed', 'crowds', 'abroad', 'clubs', 'attendance']
    assert p['worth']['title'] == 'Home is worth about 4 points'
    assert p['worth']['text'] == (
        'Since 2000-01 home teams have won 63% of their games, by 3.9 points a game on average. In the 1990s it was '
        '5.1 points. That is a real fall, but since 2000-01 it has stayed about the same.')
    assert 'about 1.8 points' in p['worth']['note']
    assert p['sources']['text'] == ('Of the 3.9 points, about 1.9 come from two-pointers, 0.9 from threes and 1.1 from '
                                    'free throws. Home teams also lose the ball 0.9 times less a game.')
    assert p['sources']['note'] == 'Home teams outscore the visitors in every quarter.'
    assert p['closed']['title'] == 'A year without crowds: home still counted'
    assert p['closed']['text'] == (
        'In 2020-21 most games had no spectators. Home teams won only 55%, against 63% in the seasons around it, but '
        'they were still 2.9 points better than away. The fall in wins is more than luck explains, the fall in points '
        'is not, so that season does not settle whether crowds matter.')
    assert p['crowds']['title'] == 'Bigger crowds, no bigger edge'
    assert p['crowds']['text'].startswith('Home teams win 69% in front of their smallest crowds and only 47% in front')
    assert p['crowds']['text'].endswith(
        ' After allowing for the opponent nothing is left of that: with twice its usual crowd a club does 0.6 points '
        'worse, and luck could have moved that figure by 1.4 points either way.')
    assert p['crowds']['note'].startswith(
        f'Counted are group-stage games since {season_label(FIRST_BOX_SEASON)} from seasons with at least 80% of the '
        f'crowds known, without {season_label(hc.NO_CROWDS)} and {season_label(hc.NO_CROWDS + 1)}. This is no proof')
    assert 'about a point could hide' in p['crowds']['note']
    assert p['abroad']['text'] == (
        '2 clubs played 137 home games in another country, mostly because they could not play at home. They won 82. Their '
        'edge was 0.2 points smaller than at home. Luck could have moved that by 2.4 points, so it may well have been '
        'the same.')
    assert p['abroad']['note'] == (
        "The edge comes from the group-stage games (132 of the 137). Where they were played is from the league's and "
        "FIBA's records; for some of the older games we found no second source.")
    assert p['clubs']['title'] == 'No fortress we can prove'
    assert p['clubs']['text'] == ('Of 29 clubs with at least 80 home games, only one is further from the average than '
                                  'luck explains: Baskonia with a bigger home edge. With so many clubs, luck alone would '
                                  'give about one.')
    assert p['attendance']['title'] == 'Crowds have grown'
    assert p['attendance']['text'] == (
        'The average crowd went from 4,746 in 1991-92 to 9,536 in 1993-94. The largest was 22,567: Partizan against '
        'Panathinaikos on 5 March 2009.')


@pytest.mark.parametrize('small, big, start', [
    (69.4, 47.4, ' After allowing for the opponent nothing is left of that: with twice'),
    (47.4, 69.4, ' After allowing for the opponent: with twice'),
    (60.0, 60.0, ' After allowing for the opponent: with twice'),
    (60.4, 59.8, ' After allowing for the opponent: with twice'),       # both are shown as 60%
])
def test_nothing_is_left_only_of_a_gap_that_was_there(small, big, start):
    groups = payload()['groups']
    groups[0]['win'], groups[-1]['win'] = small, big
    text = parts(groups=groups)['crowds']['text']
    more = round(small) > round(big)
    assert start in text and ('nothing is left' in text) == ('only ' in text) == ('fill the arena' in text) == more


def test_the_neutral_findings():
    spans = {**payload()['spans'], 'new': span(2000, 0.2, 0.34), 'closed': span(2020, 1.0, 1.5, 55.0)}
    found = hc.findings(payload(
        spans=spans, sources={**payload()['sources'], 'three': est(-.1, .32), 'quarters': [est(-.1, .2)] * 4},
        double=est(2.0, 1.0), abroad={**payload()['abroad'], **est(3.0, 2.4)},
        clubs=[{'c': 'AAA', 'n': 90, **est(3, 2)}] * 4 + [{'c': 'BBB', 'n': 90, **est(1, 2)}] * 25,
        rows=[{'s': 1991, 'n': 90, 'e': 3.0, 'crowd': 9536}, {'s': 1992, 'n': 90, 'e': 1.8, 'crowd': 4746}]))
    p = found['parts']
    assert found['lede'] == 'Since 2000-01 home teams have won 60% of their games in the EuroLeague.'
    assert (p['worth']['title'], p['sources']['title'], p['abroad']['title']) == (
        'Home and away', 'Where the points come from', 'Home games far from home')
    assert 'within the range of luck' in p['worth']['text']
    assert p['sources']['text'] == ('Points a game more than the visitors: two-pointers 1.9, threes −0.1, free throws '
                                    '1.1.')
    assert p['sources']['note'] is None
    assert p['closed']['title'] == 'A year without crowds' and 'still' not in p['closed']['text']
    assert p['crowds']['title'] == 'Crowds and the home edge'
    assert p['crowds']['text'].endswith(' After allowing for the opponent, with twice its usual crowd a club does 2.0 '
                                        'points better, more than luck explains.')
    assert p['abroad']['text'].endswith('Their edge was 3.0 points larger than at home, more than luck explains.')
    assert p['clubs']['title'] == 'Home edge by club'
    assert p['clubs']['text'] == ('Of 29 clubs with at least 80 home games, 4 are further from the average than luck '
                                  'explains; luck alone would give about one.')
    assert p['clubs']['note'] == 'In alphabetical order.'
    assert p['crowds']['note'].startswith('Counted are group-stage games since')
    assert p['crowds']['note'].endswith('A head count does not measure noise.')
    assert p['attendance']['title'] == 'Attendance'


SETTLES_NOT = ', so that season does not settle whether crowds matter.'


@pytest.mark.parametrize('win, v, said', [
    (63.3, 3.77, 'The fall in wins is more than luck explains, the fall in points is not' + SETTLES_NOT),
    (63.3, 6.0, 'The falls in wins and in points are both more than luck explains.'),
    (57.0, 6.0, 'The fall in points is more than luck explains, the fall in wins is not' + SETTLES_NOT),
    (57.0, 3.77, 'Neither the fall in wins nor the fall in points is more than luck explains' + SETTLES_NOT),
    (63.3, 2.93, 'The fall in wins is more than luck explains, but points did not fall' + SETTLES_NOT),
    (57.0, 2.0, 'The fall in wins is not more than luck explains, and points did not fall' + SETTLES_NOT),
    (55.2, 6.0, 'Home teams did not win less often. The fall in points is more than luck explains' + SETTLES_NOT),
    (50.0, 3.77, 'Home teams did not win less often. The fall in points is not more than luck explains' + SETTLES_NOT),
    (55.4, 2.9, 'Neither home wins nor points fell' + SETTLES_NOT)])      # both shown as in the season without crowds
def test_what_the_season_without_crowds_settles(win, v, said):
    spans = {**payload()['spans'], 'around': span(2016, v, 0.5, win)}
    spans['closed'] = span(2020, 2.93, 1.5, 55.2)
    assert parts(spans=spans)['closed']['text'].endswith(' ' + said)


def test_the_verdict_is_there_also_when_the_edge_without_crowds_is_within_luck():
    spans = {**payload()['spans'], 'closed': span(2020, 1.0, 1.5, 55.2)}
    text = parts(spans=spans)['closed']['text']
    assert 'is within the range of luck.' in text
    assert text.endswith(' The falls in wins and in points are both more than luck explains.')


FURTHER = 'further from the average than luck explains'
MANY = ' With so many clubs, luck alone would give about '


@pytest.mark.parametrize('n, beyond, text', [
    (29, [], f'none is {FURTHER}.'),
    (40, [('BAS', 3)], f'only one is {FURTHER}: Baskonia with a bigger home edge.{MANY}2.'),
    (29, [('CSK', -3)], f'only one is {FURTHER}: CSKA Moscow with a smaller home edge.{MANY}one.'),
    (29, [('BAS', 3), ('CSK', -3)], f'2 are {FURTHER}: Baskonia with a bigger home edge, CSKA Moscow with a smaller '
                                    f'one.{MANY}one.'),
    (29, [('BAS', 3), ('CIB', 3), ('CSK', -3)], f'3 are {FURTHER}: Baskonia and Cibona Zagreb with a bigger home edge, '
                                                f'CSKA Moscow with a smaller one.{MANY}one.'),
    (29, [('BAS', 3), ('CIB', 3), ('OLY', 3)], f'3 are {FURTHER}: Baskonia, Cibona Zagreb and Olympiacos with a bigger '
                                               f'home edge.{MANY}one.'),
    (29, [('BAS', 3)] * 4, f'4 are {FURTHER}; luck alone would give about one.')])
def test_the_clubs_beyond_luck(n, beyond, text):
    clubs = ([{'c': c, 'n': 90, **est(v, 2)} for c, v in beyond]
             + [{'c': 'BBB', 'n': 90, **est(1, 2)}] * (n - len(beyond)))
    assert parts(clubs=clubs)['clubs']['text'] == f'Of {n} clubs with at least 80 home games, {text}'


def test_the_attendance_note():
    assert parts()['attendance']['note'] == (
        'Crowds as reported by the clubs and the league; many before 2009 are estimates, and some are above the arena’s '
        'listed capacity. Games with an unknown crowd are left out.')


def test_figures_are_rounded_once():
    sources = {**payload()['sources'], 'three': est(.954, .32)}
    spans = {**payload()['spans'], 'new': span(2000, 3.916, .34, 64.46)}
    p = parts(sources=sources, spans=spans)
    assert '1.0 from threes' in p['sources']['text'] and 'won 64% of' in p['worth']['text']


def seasons_of(values):
    """Season rows of the span `new`, one a season, all with the range 1."""
    return [{'s': 2000 + i, 'n': 100, 'e': 1.0, 'v': v, 'crowd': None} for i, v in enumerate(values)]


@pytest.mark.parametrize('values, steady', [([4, 4, 4, 4], True), ([4, 4.2, 3.8, 3.9], True),
                                            ([3.8, 3.9, 4, 4.3], True), ([2, 3, 4, 5], False), ([6, 5, 4, 3], False)])
def test_about_the_same_only_without_a_trend_either_way(values, steady):
    spans = {**payload()['spans'], 'new': span(2000, 3.92, 0.34)}           # 2000 to 2003
    text = parts(spans=spans, rows=seasons_of(values))['worth']['text']
    assert text.endswith('That is a real fall, but since 2000-01 it has stayed about the same.') == steady
    assert text.endswith('That is a real fall.') != steady


def test_the_trend_leaves_out_the_seasons_outside_the_span():
    spans = {**payload()['spans'], 'new': span(2000, 3.92, 0.34)}
    rows = seasons_of([4, 4, 4, 4]) + [{'s': 2004, 'n': 9, 'e': .1, 'v': -20.0, 'crowd': None},
                                       {'s': 2000, 'comp': 'S', 'n': 9, 'e': .1, 'v': 40.0, 'crowd': None}]
    assert 'stayed about the same' in parts(spans=spans, rows=rows, current=2004)['worth']['text']


def test_where_the_games_abroad_come_from():
    def note(**changes):
        return parts(**changes)['abroad']['note']

    new = {**payload()['abroad'], 'rows': [{'c': 'DUB', 's': hc.ABROAD_SINCE}]}
    assert note(abroad=new).endswith("from the league's and FIBA's records.")
    assert note(first=2000).endswith("from the league's records; for some of the older games we found no second source.")
    assert note(first=2000, abroad=new).endswith("from the league's records.")


def test_a_sentence_without_its_span_is_left_out():
    spans = payload()['spans']
    without = parts(spans={'new': spans['new']})
    assert '1990s' not in without['worth']['text'] and without['closed'] is None


def test_nothing_abroad_and_no_crowds():
    p = parts(abroad={'v': None, 'e': None, 'n': 0, 'w': 0, 'rs': 0, 'rows': []}, double=est(None, None),
              clubs=[], largest=[], rows=[])
    assert [k for k, v in p.items() if v is None] == ['crowds', 'abroad', 'clubs', 'attendance']
    assert hc.findings(payload(double=est(None, None)))['lede'].endswith('in the EuroLeague.')


# ── the notes of the pictures ──

STEEP_LUCK = '± = how far luck could have moved the figure.'


def cards(**changes):
    return {k: p.get('card') for k, p in parts(**changes).items() if p}


def test_the_short_notes_of_the_pictures():
    assert cards() == {
        'worth': ('The line through a dot shows how far luck could have moved the figure. Group stages and regular '
                  'seasons only; the average since 2000-01 leaves out 2020-21.'),
        'sources': ('Since 2000-01, without 2020-21, home teams score 3.9 points a game more than the visitors. '
                    + STEEP_LUCK),
        'closed': STEEP_LUCK,
        'crowds': ('Since 2000-01, without 2020-21 and 2021-22. Points a game against the usual crowd, allowing for '
                   'the opponent. ± = luck. An effect of about a point could still hide in the range.'),
        'abroad': ("Since 1991-92, by the season of each club's first game abroad. The edge comes from "
                   'the group-stage games (132 of the 137). For some of the older games we found no second source.'),
        'clubs': ('In alphabetical order. Points a game that home is worth more or less to a club than to the league. '
                  '± = how far luck could have moved the figure.'),
        'attendance': ('Crowds as reported by the clubs and the league; many before 2009 are estimates. Games with an '
                       'unknown crowd are left out.')}


def test_the_figures_of_the_short_notes_are_those_of_the_payload():
    spans = {**payload()['spans'], 'new': span(2001, 3.92, 0.34)}
    assert cards(spans=spans, no_crowds=2019)['worth'].endswith('the average since 2001-02 leaves out 2019-20.')
    abroad = {**payload()['abroad'], 'n': 90, 'rs': 80}
    assert 'The edge comes from the group-stage games (80 of the 90).' in cards(abroad=abroad)['abroad']
    assert cards(first=2000)['abroad'].startswith("Since 2000-01, by the season of each club's first game abroad. ")
    wide = cards(double=est(-.55, 2.4))['crowds']
    assert wide.endswith('An effect of about 2 points could still hide in the range.')
    assert cards(no_crowds=2018)['crowds'].startswith('Since 2000-01, without 2018-19 and 2019-20. ')


def test_the_second_sentence_abroad_only_with_an_older_game():
    new = {**payload()['abroad'], 'rows': [{'c': 'DUB', 's': hc.ABROAD_SINCE}]}
    assert cards(abroad=new)['abroad'] == ("Since 1991-92, by the season of each club's first game abroad. The edge comes "
                                           'from the group-stage games (132 of the 137).')


def test_the_note_of_a_picture_when_the_crowds_matter():
    assert cards(double=est(2.0, 1.0))['crowds'] == (
        'Since 2000-01, without 2020-21 and 2021-22. Points a game against the usual crowd, allowing for the opponent. '
        '± = how far luck could have moved the figure.')


def test_the_neutral_findings_have_their_notes_too():
    spans = {**payload()['spans'], 'new': span(2000, 0.2, 0.34), 'closed': span(2020, 1.0, 1.5, 55.0)}
    found = cards(spans=spans, sources={**payload()['sources'], 'three': est(-.1, .32)},
                  clubs=[{'c': 'AAA', 'n': 90, **est(3, 2)}] * 4 + [{'c': 'BBB', 'n': 90, **est(1, 2)}] * 25)
    usual = cards()
    for key in ('worth', 'closed', 'clubs', 'attendance'):
        assert found[key] == usual[key], key
    assert found['sources'] == 'Since 2000-01, without 2020-21. ' + STEEP_LUCK
    assert all(len(c) <= 185 for c in found.values())


def test_every_note_of_the_published_file_fits_two_lines_of_a_picture():
    found = json.loads((Path(__file__).resolve().parents[1] / 'docs' / 'data' / 'home_court.json').read_text(encoding='utf-8'))
    for key, p in found['parts'].items():
        if p:
            assert len(p.get('card') or p['note'] or '') <= 185, key


def test_the_note_of_the_picture_of_the_points_takes_its_seasons_and_figure_from_the_payload():
    spans = {**payload()['spans'], 'new': span(2001, 4.25, 0.34)}
    found = parts(spans=spans, no_crowds=2019)['sources']
    assert found['card'].startswith(
        'Since 2001-02, without 2019-20, home teams score 4.3 points a game more than the visitors. ')
    assert found['text'].startswith('Of the 4.3 points')
