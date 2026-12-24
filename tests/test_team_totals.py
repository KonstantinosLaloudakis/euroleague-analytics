import os
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.dirname(__file__))
import clubs
import player_games
import team_totals
from season_config import COMPLETED_SEASONS
from test_player_games import _box

ROOT = Path(__file__).resolve().parent.parent
PLAYER_SUMS = ['ast', 'stl', 'blk', 'fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta']


def _games(gc=1, oly=88, pan=81):
    return pd.DataFrame([dict(gamecode=gc, team='OLY', team_pts=oly), dict(gamecode=gc, team='PAN', team_pts=pan)] * 2)


def test_from_box_reads_the_total_rows():
    t = team_totals.from_box(_box())
    assert set(t) == {'OLY', 'PAN'} and dict(zip(team_totals.COLS, t['PAN']))['pts'] == 81
    assert all(type(v) is int for v in t['OLY'])


def test_from_box_refuses_incomplete_totals():
    box = _box()
    total = box['Player_ID'] == 'Total'
    assert team_totals.from_box(box[~total]) is None
    assert team_totals.from_box(box.drop(columns='Turnovers')) is None
    assert team_totals.from_box(box.assign(Turnovers=box['Turnovers'].mask(total))) is None
    assert team_totals.from_box(box.assign(Points=box['Points'].mask(total, 0))) is None


def test_update_keeps_only_totals_that_match_the_score(tmp_path):
    fetched = {1: team_totals.from_box(_box())}
    assert set(team_totals.update(2010, fetched, _games(), tmp_path)) == {1}
    assert team_totals.load(2010, tmp_path)[1]['OLY']['pts'] == 88
    # a half-filled refetch does not replace good totals, and a game not in the player rows stays
    half = {1: {'OLY': [40] * 18, 'PAN': [38] * 18}}
    assert team_totals.update(2010, half, _games(), tmp_path)[1]['OLY']['pts'] == 88
    assert 1 in team_totals.update(2010, {}, _games(gc=2), tmp_path)
    assert 1 in team_totals.update(2010, {}, pd.DataFrame(), tmp_path)
    # the score was corrected and the old totals no longer fit: fetched again next run
    assert team_totals.update(2010, {}, _games(oly=90), tmp_path) == {}


def test_save_writes_only_changes(tmp_path):
    games = {2: {'A': dict.fromkeys(team_totals.COLS, 1), 'B': dict.fromkeys(team_totals.COLS, 2)}}
    assert team_totals.save(2010, games, tmp_path) and not team_totals.save(2010, games, tmp_path)
    assert team_totals.load(2010, tmp_path) == games
    assert team_totals.load(2011, tmp_path) == {}


@pytest.mark.parametrize('season', COMPLETED_SEASONS)
def test_every_past_game_has_its_official_totals(season):
    """The Finder shows these as the league's own numbers, without a note: no game may be missing."""
    pg = pd.read_csv(ROOT / 'data_cache' / f'player_games_{season}.csv', dtype=player_games.DTYPES)
    totals = team_totals.load(season, ROOT / 'data_cache')
    scores = team_totals.scores(clubs.counted(pg))
    assert [gc for gc, s in scores.items() if not team_totals.matches(totals.get(gc), s)] == []
    for teams in totals.values():
        for t in teams.values():
            assert t['pts'] == 2 * t['fg2m'] + 3 * t['fg3m'] + t['ftm'] and t['reb'] == t['oreb'] + t['dreb']
