"""The league renames foul codes between seasons (CMT and CMU became CMT1, CMT2, CMU_FL and CMU_DI in 2026-27). Every
module that needs them takes them from play_codes, and a code nobody has seen yet fails here."""
import os

import pandas as pd
import pytest

import game_highs
import play_codes
import possessions as P
import timeouts as T
from build_lineups import pbp_source
from season_config import CURRENT_SEASON
from tests.test_possessions import A, B, poss

RENAMED = ['CMT1', 'CMT2', 'CMU_FL', 'CMU_DI']
OTHER = (T.LIVE_BALL | T.FT_TYPES | T.TRIP_GAP | {'AG', 'FV', 'OF', 'BP', 'EP', 'EG', 'JB', 'TPOFF'})


@pytest.mark.parametrize('code', RENAMED)
def test_a_foul_between_a_basket_and_its_free_throw_keeps_one_possession(code):
    ps = poss([('BP', None), ('2FGM', A), (code, B), ('FTM', A), ('2FGA', B)])
    assert [(p['team'], p['pts']) for p in ps] == [(A, 3), (B, 0)]


@pytest.mark.parametrize('code', RENAMED)
def test_a_foul_after_a_rebounded_free_throw_starts_a_new_trip(code):
    ps = poss([('BP', None), ('FTA', A), ('O', A, 'p1'), (code, B), ('FTM', A), ('FTM', A), ('2FGA', B)])
    assert ps[0]['second'] == 2


@pytest.mark.parametrize('code', RENAMED)
def test_a_foul_costs_a_point_of_pir(code):
    assert game_highs.stat_line(['2FGM', code])['pir'] == 1


def test_a_row_that_repeats_a_foul_costs_no_pir():
    # Real Madrid against Partizan, 2022-23 playoffs: every ejection is a CMD row and an F row, the box score counts one
    assert game_highs.stat_line(['2FGM', 'CMD', 'F'])['pir'] == 1


def test_one_list_of_foul_codes():
    assert play_codes.FOULS >= {'CM', 'CMU', 'CMT', 'CMTI', 'CMD', 'C', 'B', 'BF', 'F', *RENAMED}
    assert play_codes.FOULS <= P.FOULS and play_codes.FOULS <= T.TRIP_GAP
    assert game_highs.FOULS == play_codes.FOULS - {'F', 'BF'} | {'OF'}
    assert 'OF' not in play_codes.FOULS       # an offensive foul ends a possession: it is no dead-ball row of a trip


def test_no_unknown_code_in_the_current_season():
    path = pbp_source(CURRENT_SEASON)
    if not os.path.exists(path):
        pytest.skip('no play-by-play yet')
    seen = set(pd.read_csv(path, usecols=['PLAYTYPE'], dtype=str)['PLAYTYPE'].fillna('').str.strip())
    unknown = sorted(seen - OTHER)
    assert not unknown, f'new play codes {unknown}: a foul goes into play_codes.FOULS, anything else into OTHER here'
