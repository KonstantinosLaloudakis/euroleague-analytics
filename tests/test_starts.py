import json

import numpy as np
import pandas as pd

import starts

COLS = ['season', 'gamecode', 'date', 'phase', 'team', 'opp', 'home', 'won', 'team_pts', 'opp_pts', 'margin', 'ortg',
        'drtg']


def row(team='AAA', gc=1, won=True, season=2020, date=None, phase='RS', opp='BBB', ortg=100.0, drtg=90.0):
    return [season, gc, date or f'{season}-10-{gc:02d}', phase, team, opp, True, won, 80, 70, 10, ortg, drtg]


def frame(rows):
    return pd.DataFrame(rows, columns=COLS)


def teams(results, season=2020):
    """One team per string of results, T000 onwards; a win rates +10 net and a loss -10."""
    return [row(f'T{i:03d}', gc, c == 'W', season, f'{season}-{gc:03d}', ortg=110.0 if c == 'W' else 90.0, drtg=100.0)
            for i, r in enumerate(results) for gc, c in enumerate(r, 1)]


def entry(length, season=2020):
    return {'s': season, 't': 'AAA', 'r': 'W' * length, 'f': 'rs'}


def test_games_leave_out_playoffs_and_annulled_games():
    g = starts.games(frame([row(gc=1), row(gc=2, phase='TS'), row(gc=3, phase='PI'), row(gc=4, phase='PO'),
                            row(gc=5, phase='FF'), row('CSK', 6, season=2021), row(gc=7, season=2021, opp='CSK'),
                            row(gc=8, season=2021)]))
    assert list(zip(g['season'], g['gamecode'])) == [(2020, 1), (2020, 2), (2021, 8)]


def test_games_go_by_date_not_code():
    g = starts.games(frame([row(gc=3, date='2020-11-01', won=False), row(gc=9, date='2020-10-01')]))
    assert list(g['gamecode']) == [9, 3]
    assert starts.season_file(g, 2020)['teams'][0]['w'] == 'WL'


def test_ratings_are_means_so_far():
    g = starts.games(frame([row(gc=1, ortg=100, drtg=80), row(gc=2, ortg=110, drtg=90, won=False),
                            row(gc=3, ortg=120, drtg=101), row('BBB', 1, False), row(gc=1, season=2021)]))
    f = starts.season_file(g, 2020)
    assert f['season'] == 2020 and [t['t'] for t in f['teams']] == ['AAA', 'BBB']
    assert f['teams'][0] == {'t': 'AAA', 'w': 'WLW', 'o': [100.0, 105.0, 110.0], 'd': [80.0, 85.0, 90.3]}


def test_a_game_without_a_rating_is_skipped_in_the_means():
    nan = float('nan')
    g = starts.games(frame([row(gc=1, ortg=100), row(gc=2, ortg=nan), row(gc=3, ortg=120),
                            row('BBB', 1, ortg=nan), row('BBB', 2, ortg=110)]))
    f = starts.season_file(g, 2020)
    assert f['teams'][0]['o'] == [100.0, 100.0, 110.0]
    assert f['teams'][1]['o'] == [None, 110.0]
    json.dumps(f, allow_nan=False)


def test_sample_starts_in_2016_and_leaves_out_expelled_clubs_and_the_open_season():
    g = frame(teams(['WL'], 2015) + teams(['WL', 'LW'], 2016) + teams(['LL'], 2021) + teams(['WW'], 2022))
    finishes = {(2015, 'T000'): 'title', (2016, 'T000'): 'ff', (2016, 'T001'): 'expelled', (2021, 'T000'): 'rs',
                (2022, 'T000'): 'playing'}
    assert starts.sample(g, finishes, [2015, 2016, 2021]) == [{'s': 2016, 't': 'T000', 'r': 'WL', 'f': 'ff'},
                                                              {'s': 2021, 't': 'T000', 'r': 'LL', 'f': 'rs'}]


def test_last_start_needs_80_teams_with_8_games_left():
    assert starts.last_start([entry(34)] * 80) == 26
    assert starts.last_start([entry(34)] * 79 + [entry(30)] * 80) == 22
    assert starts.last_start([entry(34)] * 79) == 0 and starts.last_start([]) == 0


def curve_of(results, rows=None):
    g = frame(rows or teams(results))
    return starts.curve(g, starts.sample(g, {(2020, f'T{i:03d}'): 'rs' for i in range(len(results))}, [2020]))


def test_curve_recovers_a_known_share():
    # w wins of the first 4, then w + 2 of the other 8: half of the edge over .500 stays
    results = ['W' * w + 'L' * (4 - w) + 'W' * (w + 2) + 'L' * (6 - w) for w in range(5)]
    c = curve_of(results)
    assert [p['n'] for p in c] == [1, 2, 3, 4]          # 12 games: 8 are left up to the 4th
    assert c[3]['rec'] == [0.5, 0.5, 0.5]


def test_curve_recovers_a_known_share_of_net_rating():
    # +4w a game in the first 4, then +w: a quarter of the edge stays
    results = ['W' * w + 'L' * (4 - w) + 'W' * (w + 2) + 'L' * (6 - w) for w in range(5)]
    rows = [row(f'T{w:03d}', gc, c == 'W', 2020, f'2020-{gc:03d}', ortg=100.0 + (4 * w if gc <= 4 else w), drtg=100.0)
            for w, r in enumerate(results) for gc, c in enumerate(r, 1)]
    assert curve_of(results, rows)[3]['net'] == [0.25, 0.25, 0.25]


def test_curve_has_a_fixed_range_and_stops_at_the_shortest_team_and_at_20():
    rng = np.random.default_rng(1)
    results = [''.join('W' if x else 'L' for x in rng.random(34) < p) for p in np.linspace(.2, .8, 30)]
    c = curve_of(results)
    assert [p['n'] for p in c] == list(range(1, 21))
    assert c == curve_of(results)
    share, lo, hi = c[9]['rec']
    assert lo < share < hi and c[9]['net'][1] < c[9]['net'][2]
    assert [p['n'] for p in curve_of(results + ['WL' * 6])] == [1, 2, 3, 4]
    json.dumps(c, allow_nan=False)


def test_curve_without_teams_or_without_spread_is_empty():
    assert starts.curve(frame([]), []) == []
    assert curve_of(['WL' * 10] * 3) == []


def test_now_is_the_results_of_the_open_season():
    g = frame(teams(['WL', 'LWW']) + teams(['W'], 2019))
    assert starts.now(g, 2020) == {'season': 2020, 'teams': [{'t': 'T000', 'r': 'WL'}, {'t': 'T001', 'r': 'LWW'}]}
    assert starts.now(g, None) is None and starts.now(g, 2021) is None
