import math
from datetime import datetime

import pandas as pd
import pytest

from mvp_availability import (active_players, availability_factor,
                              played_rows, schedule_game_dates)


def _logs(rows):
    return pd.DataFrame(rows, columns=['PlayerCode', 'TeamCode', 'GameCode', 'Seconds'])


def test_full_availability_keeps_score():
    assert availability_factor(16, 16) == 1.0
    # 13 of 16 is above the 80% share
    assert availability_factor(13, 16) == 1.0


def test_missed_games_shrink_score_by_square_root():
    assert availability_factor(6, 16) == pytest.approx(math.sqrt(6 / 12.8))
    assert availability_factor(10, 16) == pytest.approx(math.sqrt(10 / 12.8))


def test_unknown_team_games_means_no_penalty():
    assert availability_factor(6, 0) == 1.0
    assert availability_factor(6, None) == 1.0


def test_played_rows_drops_dnp():
    logs = _logs([('A', 'OLY', 1, 600), ('A', 'OLY', 2, 0)])
    assert list(played_rows(logs)['GameCode']) == [1]


def test_played_rows_without_seconds_keeps_all():
    logs = pd.DataFrame({'PlayerCode': ['A', 'A'], 'GameCode': [1, 2]})
    assert len(played_rows(logs)) == 2


def test_injured_player_is_not_active():
    logs = _logs([
        ('A', 'OLY', 1, 900), ('B', 'OLY', 1, 900),
        ('B', 'OLY', 2, 900), ('B', 'OLY', 3, 900),
    ])
    assert active_players(logs) == {'B'}


def test_one_of_last_two_is_enough():
    logs = _logs([
        ('A', 'OLY', 1, 900), ('A', 'OLY', 2, 900),
        ('B', 'OLY', 2, 900), ('B', 'OLY', 3, 900),
    ])
    assert active_players(logs) == {'A', 'B'}


def test_dnp_in_recent_games_is_not_active():
    logs = _logs([
        ('A', 'OLY', 1, 900), ('A', 'OLY', 2, 0), ('A', 'OLY', 3, 0),
        ('B', 'OLY', 2, 900), ('B', 'OLY', 3, 900),
    ])
    assert active_players(logs) == {'B'}


def test_transfer_counts_with_new_team():
    logs = _logs([
        ('A', 'OLY', 1, 900), ('B', 'OLY', 1, 900),
        ('B', 'OLY', 2, 900), ('B', 'OLY', 3, 900),
        ('A', 'PAN', 4, 900), ('C', 'PAN', 4, 900),
    ])
    assert 'A' in active_players(logs)


def test_postponed_game_ordered_by_date():
    # Game 1 was postponed and played last: by date it is the team's latest.
    logs = _logs([
        ('A', 'OLY', 1, 900),
        ('B', 'OLY', 2, 900), ('B', 'OLY', 3, 900), ('B', 'OLY', 1, 0),
    ])
    dates = {1: datetime(2026, 12, 1), 2: datetime(2026, 10, 1), 3: datetime(2026, 10, 8)}
    assert active_players(logs, game_dates=dates) == {'A', 'B'}
    # Without dates, game codes 2 and 3 look latest and A drops out.
    assert active_players(logs) == {'B'}


def test_schedule_game_dates(tmp_path):
    p = tmp_path / 's.json'
    p.write_text('[{"gamecode": "E2026_7", "date": "Sep 24, 2026"}, {"gamecode": "E2026_8"}]',
                 encoding='utf-8')
    assert schedule_game_dates(str(p)) == {7: datetime(2026, 9, 24)}
    assert schedule_game_dates(str(tmp_path / 'missing.json')) == {}
