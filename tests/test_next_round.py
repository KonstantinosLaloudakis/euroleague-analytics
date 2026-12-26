"""The numbers of the Next Round page, on hand-made data."""
import numpy as np
import pandas as pd
import pytest

import next_round as nr


def _split(gaps, n=10000):
    """Places of one club in `n` seasons with the game won and `n` lost, in which the chance of each line is
    gaps[line] points higher after a win (0 for a line not named)."""
    levels = [gaps.get(k, 0.0) for k in nr.LINES]     # the win-loss gap of the lines 1, 4, 6, 8, 10
    won, lost = [], []
    for i, k in enumerate(nr.LINES):
        step = levels[i] - (levels[i - 1] if i else 0.0)
        side = won if step >= 0 else lost
        side += [k - 1] * round(abs(step) * n / 100)
    ranks = np.array(won + [29] * (n - len(won)) + lost + [29] * (n - len(lost)))
    return ranks, np.array([True] * n + [False] * n)


@pytest.mark.parametrize('gaps, line', [
    ({1: 22.9, 4: 20, 6: 20, 8: 20, 10: 20}, 4),        # first place 2.9 points more: not enough
    ({1: 23.0, 4: 20, 6: 20, 8: 20, 10: 20}, 1),        # 3.0 more
    ({4: 20, 6: 20, 8: 22.9, 10: 20}, 4),
    ({4: 20, 6: 20, 8: 23.0, 10: 20}, 8),
    ({4: 10, 6: 10, 8: 10, 10: 30}, 10),                # 8 against 10: the usual line stays
    ({4: 10, 6: 10, 8: 33, 10: 30}, 8),
    ({1: 40}, 1),                                       # only first place counts
    ({8: 40}, 8),                                       # only the top 8
    ({1: 20, 4: 2, 6: 2, 8: 20, 10: 2}, 1),             # first place and top 8 alone, a tie: first place
    ({1: 20, 4: 2, 6: 2, 8: 21, 10: 2}, 8),             # else the larger of the two
    ({1: 30, 4: 2, 6: 2, 8: 20, 10: 2}, 1),
    ({1: 5, 4: 5, 6: 5, 8: 5, 10: 5}, 4),
])
def test_first_place_and_top_eight_need_to_move_clearly_more(gaps, line):
    ranks, won = _split(gaps)
    for k in nr.LINES:                                  # the data is what the case says
        assert np.isclose(100 * ((ranks < k)[won].mean() - (ranks < k)[~won].mean()), gaps.get(k, 0.0))
    assert nr.club_stake(ranks, won)['k'] == line


def test_the_last_round_with_chances_of_none_and_all():
    n = 1000
    won = np.array([True] * n + [False] * n)
    ranks = np.concatenate([np.zeros(n, dtype=int), np.full(n, 1)])     # first if won, second if lost
    assert nr.club_stake(ranks, won) == {'k': 1, 'now': 50.0, 'win': 100.0, 'loss': 0.0}
    ranks = np.concatenate([np.zeros(n, dtype=int), np.full(n, 29)])    # every line 100 to 0: the usual ones keep it
    assert nr.club_stake(ranks, won)['k'] == 4


def _season(wins, inside_in_wins, losses, inside_in_losses, k=4):
    """Places of one club in `wins` seasons with the game won and `losses` with it lost; inside the top `k` in
    the given number of each, outside every line otherwise."""
    won = np.array([True] * wins + [False] * losses)
    ranks = np.full(wins + losses, 19)
    ranks[:inside_in_wins] = k - 1
    ranks[wins:wins + inside_in_losses] = k - 1
    return ranks, won


def test_stake_of_the_line_that_differs_most():
    # top 4 moves 20 points; top 10 moves 60
    won = np.array([True] * 1000 + [False] * 1000)
    ranks = np.concatenate([np.repeat([0, 8, 19], [200, 600, 200]), np.repeat([8, 19], [200, 800])])
    assert nr.club_stake(ranks, won) == {'k': 10, 'now': 50.0, 'win': 80.0, 'loss': 20.0}


def test_a_tie_of_lines_takes_the_higher_one():
    ranks, won = _season(1000, 500, 1000, 100)        # the same seasons are inside all three lines
    assert nr.club_stake(ranks, won)['k'] == 4


def test_three_points_count_and_less_does_not():
    assert nr.club_stake(*_season(100000, 3000, 100000, 0))['win'] == 3.0
    assert nr.club_stake(*_season(100000, 2900, 100000, 0)) is None


def test_a_difference_within_three_standard_errors_does_not_count():
    assert nr.club_stake(*_season(200, 110, 200, 90)) is None        # 10 points, two standard errors
    assert nr.club_stake(*_season(2000, 1100, 2000, 900)) is not None


def test_no_season_on_one_side_means_no_stake():
    ranks = np.zeros(10, dtype=int)
    assert nr.club_stake(ranks, np.ones(10, dtype=bool)) is None
    assert nr.club_stake(ranks, np.zeros(10, dtype=bool)) is None


def test_a_hundred_simulated_seasons_on_each_side():
    assert nr.club_stake(*_season(100, 100, 1000, 0)) is not None
    assert nr.club_stake(*_season(99, 99, 1000, 0)) is None
    assert nr.club_stake(*_season(1000, 1000, 100, 0)) is not None
    assert nr.club_stake(*_season(1000, 1000, 99, 0)) is None


def test_none_and_all_are_only_said_when_exact():
    ranks, won = _season(10000, 6000, 10000, 1)
    stake = nr.club_stake(ranks, won)
    assert stake['loss'] == 0.01 and stake['now'] == 30.0
    ranks, won = _season(30000, 2000, 30000, 0)
    assert nr.club_stake(ranks, won)['loss'] == 0.0
    assert nr._now(np.arange(10000) < 3) == 0.03          # one decimal would claim "none"
    assert nr._now(np.arange(10000) >= 3) == 99.97
    assert nr._now(np.arange(10000) < 1234) == 12.3       # otherwise as Title Race publishes it


def test_now_is_the_published_chance_and_the_simulated_one_without_it():
    ranks, won = _season(1000, 600, 1000, 200)
    stake = nr.club_stake(ranks, won, {4: 41.3, 6: 50.0, 10: 60.0})
    assert stake == {'k': 4, 'now': 41.3, 'win': 60.0, 'loss': 20.0}
    for published in (None, {}, {4: None}, {6: 50.0}):
        assert nr.club_stake(ranks, won, published)['now'] == 40.0
    assert nr.club_stake(ranks, won, {4: 0.0})['now'] == 0.0      # as Title Race shows it


def test_home_and_away_sides():
    margin = np.array([5.0] * 500 + [-5.0] * 500)         # home wins the first half
    ranks = np.full((1000, 3), 19)
    ranks[:500, 2] = 0                                    # the home club (index 2) is top after a win
    ranks[500:800, 1] = 0                                 # the away club (index 1) after its win
    stakes = nr.game_stakes(ranks, margin, 2, 1)
    assert (stakes['h']['win'], stakes['h']['loss']) == (100.0, 0.0)
    assert (stakes['a']['win'], stakes['a']['loss']) == (60.0, 0.0)


def test_order_is_by_what_is_at_stake_then_time_and_played_games_last():
    def stake(gap):
        return {'k': 4, 'now': 50, 'win': 50 + gap, 'loss': 50}

    def game(gc, date='2026-12-29', time='20:00', **more):
        return {'gc': gc, 'date': date, 'time': time, **more}
    games = [game(1, score=[80, 70], date='2026-12-01'),
             game(2, stakes={'h': stake(5), 'a': None}),
             game(3, stakes={'h': stake(4), 'a': stake(4)}),
             game(4, stakes={'h': None, 'a': None}, date='2026-12-30'),
             game(5, stakes={'h': None, 'a': None}, time='18:00'),
             game(6, stakes={'h': None, 'a': None}, time='18:00', date='2026-12-30'),
             game(7, stakes={'h': None, 'a': None}, time='18:00')]
    assert [g['gc'] for g in nr.ordered(games)] == [3, 2, 5, 7, 6, 4, 1]


# ── What to expect ───────────────────────────────────────────────────

COLS = ['gc', 'date', 'ph', 'team', 'home', 'ot', 'fg2a', 'fg3a', 'fta', 'oreb', 'tov']


def test_style_of_a_game_from_the_finder_rows():
    rows = [[1, '2026-10-01', 'RS', 'AAA', 1, 1, 40, 20, 25, 10, 14], [1, '2026-10-01', 'RS', 'BBB', 0, 1, 30, 30, 0, 5, 9],
            [2, '2026-10-02', 'PO', 'AAA', 1, 0, 40, 20, 25, 10, 14], [2, '2026-10-02', 'PO', 'BBB', 0, 0, 30, 30, 0, 5, 9]]
    games = nr.style_games(COLS, [list(c) for c in zip(*rows)])
    assert len(games) == 1                                 # playoff games are left out
    g = games[0]
    assert (g['h'], g['a']) == ('AAA', 'BBB')
    assert g['threes'] == 100 * 50 / 120
    assert np.isclose(g['pace'], ((60 + 11 - 10 + 14) + (60 - 5 + 9)) / 2 * 40 / 45)


def _game(gc, date, home='AAA', away='BBB', threes=40.0, pace=72.0):
    return {'gc': gc, 'date': date, 'h': home, 'a': away, 'threes': threes, 'pace': pace}


def test_only_games_on_earlier_dates_count():
    games = [_game(1, '2026-10-01', threes=30.0), _game(2, '2026-10-02', threes=50.0),
             _game(3, '2026-10-02', 'CCC', 'DDD', threes=70.0)]
    before = nr.averages(games, ['2026-10-01', '2026-10-02', '2026-10-03'])
    assert before['2026-10-01'] == (None, {})
    league, clubs = before['2026-10-02']
    assert league['threes'] == 30.0 and clubs['AAA'] == {'n': 1, 'threes': 30.0, 'pace': 72.0}
    league, clubs = before['2026-10-03']
    assert league['threes'] == 50.0 and clubs['AAA']['threes'] == 40.0 and clubs['CCC']['n'] == 1


MODEL = {'threes': {'b': 1.0, 'high': 2.0, 'low': -2.0}, 'pace': {'b': 0.5, 'high': 1.0, 'low': -1.0}}
LEAGUE = {'threes': 40.0, 'pace': 74.0}


def _clubs(n, threes, pace):
    return {c: {'n': n, 'threes': threes, 'pace': pace} for c in ('AAA', 'BBB')}


def test_expectation_needs_eight_games_of_both_clubs():
    assert nr.expect(MODEL, LEAGUE, _clubs(7, 45.0, 80.0), 'AAA', 'BBB') == {}
    assert nr.expect(MODEL, LEAGUE, _clubs(8, 45.0, 80.0), 'AAA', 'BBB') == {'threes': [50.0, 1], 'pace': [80.0, 1]}
    assert nr.expect(MODEL, LEAGUE, _clubs(8, 45.0, 80.0), 'AAA', 'NEW') == {}
    assert nr.expect(MODEL, None, {}, 'AAA', 'BBB') == {}


def test_only_clear_cases_are_said_in_both_directions():
    assert nr.expect(MODEL, LEAGUE, _clubs(9, 41.0, 74.9), 'AAA', 'BBB') == {}      # at the limits, not beyond
    assert nr.expect(MODEL, LEAGUE, _clubs(9, 38.0, 70.0), 'AAA', 'BBB') == {'threes': [36.0, -1], 'pace': [70.0, -1]}


def test_model_is_fitted_through_the_origin_and_checked():
    clubs = [('AAA', 'BBB', 2), ('CCC', 'DDD', 1), ('EEE', 'FFF', 0), ('GGG', 'HHH', -1), ('III', 'JJJ', -2)]
    games = [_game(10 * day + i, f'2026-10-{day:02d}', h, a, 40.0 + sign, 72.0 + sign)
             for day in range(1, 13) for i, (h, a, sign) in enumerate(clubs)]
    model, check = nr.style_model({2025: games})
    assert check['games'] == 4 * 5 and check['seasons'] == 1 and (check['from'], check['to']) == (2025, 2025)
    # each club of a pair stands `sign` from the league, so the two together twice as far as their game
    assert np.isclose(model['threes']['b'], 0.5) and np.isclose(model['pace']['b'], 0.5)
    assert check['threes'] == {'r': 1.0, 'right': 100.0}


# ── Missed the last game ─────────────────────────────────────────────

def _box(rows):
    """rows: (game number, team, player, minutes)."""
    return pd.DataFrame([{'gamecode': g, 'date': f'2026-10-{g:02d}', 'team': t, 'player_id': p,
                          'player_name': p, 'minutes': float(m)} for g, t, p, m in rows])


def _club(games, players):
    """players: {code: {game number: minutes}}; 'mate' plays every game."""
    rows = [(g, 'AAA', 'mate', 10) for g in range(1, games + 1)]
    return rows + [(g, 'AAA', p, m) for p, played in players.items() for g, m in played.items()]


def test_missed_one_to_five_games_in_a_row():
    box = _box(_club(11, {'one': dict.fromkeys(range(1, 11), 25), 'five': dict.fromkeys(range(1, 7), 25),
                          'six': dict.fromkeys(range(1, 6), 25), 'here': dict.fromkeys(range(1, 12), 25)}))
    absent = nr.walk_games(box)[0]['AAA']
    assert {(a['c'], a['k']) for a in absent} == {('one', 1), ('five', 5)}


def test_five_games_and_twenty_minutes():
    box = _box(_club(8, {'four': dict.fromkeys(range(1, 5), 30), 'short': dict.fromkeys(range(1, 8), 19.9),
                         'enough': dict.fromkeys(range(1, 8), 20), 'zero': {**dict.fromkeys(range(1, 8), 30), 8: 0}}))
    assert [a['c'] for a in nr.walk_games(box)[0]['AAA']] == ['zero', 'enough']      # most minutes first


def test_a_player_now_at_another_club_is_not_missed():
    moved = dict.fromkeys(range(1, 7), 30)
    box = _box(_club(8, {'moved': moved}) + [(8, 'BBB', 'moved', 12)])
    assert nr.walk_games(box)[0]['AAA'] == []


def test_the_return_check_counts_up_to_five_games_missed():
    early = dict.fromkeys(range(1, 6), 30)
    for missed in (5, 6):
        back = 6 + missed
        seen = nr.walk_games(_box(_club(back, {'p': {**early, back: 30}})))[1]
        # before games 6 to `back` he had missed 0, 1, 2 ... `missed`
        assert seen[3] == ([1, 3] if missed == 5 else [0, 3])
        assert (seen[0], seen[1], seen[2]) == ([0, 1], [0, 1], [0, 1])


def test_how_often_a_regular_plays_the_next_game():
    played = dict.fromkeys([1, 2, 3, 4, 5, 6, 8, 12], 30)        # misses 7, then 9 to 11
    absent, seen = nr.walk_games(_box(_club(12, {'p': played})))
    # games 6 to 12: after none (6, 7, 9), after one (8, 10), after two (11), after three (12)
    assert seen == {0: [1, 3], 1: [1, 2], 2: [0, 1], 3: [1, 1]}
    check = nr.return_check({2024: _box(_club(12, {'p': played})), 2025: _box(_club(3, {}))})
    assert (check['from'], check['to']) == (2024, 2025)
    assert check['none'] == {'n': 3, 'share': 33.3} and check['more'] == {'n': 1, 'share': 100.0}
