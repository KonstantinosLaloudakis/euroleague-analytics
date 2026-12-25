"""Scouting Report: the rules in scouting.py and the committed role files."""
import json
import os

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
