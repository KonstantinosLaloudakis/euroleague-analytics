"""The by-hand check of the early box scores, on made-up data."""
import pandas as pd

import check_early_seasons as ce


def _rows(gamecode, sides):
    return pd.DataFrame([{'gamecode': gamecode, 'home': home, 'team_pts': pts, 'player_id': f'Q{i}',
                          'player_name': 'X', 'pts': pts, 'reb': 0, 'ast': 0} for i, (home, pts) in enumerate(sides)])


def test_a_game_with_one_side_only_is_a_difference():
    found = ce.score_differences(2001, {1: [70, 60]}, _rows(1, [(True, 70)]))
    assert found == ['2001 game 1: final score [70, 60], ours [70, None]']


def test_two_league_codes_that_become_one_are_a_difference():
    def league(code):
        return {'player': {'code': code, 'name': 'X'}, 'gamesPlayed': 1, 'pointsScored': 7, 'totalRebounds': 0,
                'assists': 0}
    pg = _rows(1, [(True, 7)])
    lines = ce.player_differences(2001, {'players': [league('Q0'), league('Q0 ')]}, pg)
    assert lines == ['2001 Q0: the league lists it more than once']
