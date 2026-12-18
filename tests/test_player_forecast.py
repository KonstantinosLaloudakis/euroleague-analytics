import pandas as pd
import pytest

from predict_player_performance import _build_player_profiles, shrink_split


def test_shrink_split_blends_by_games():
    out = shrink_split(pd.Series([17.6]), pd.Series([8]), pd.Series([12.0]), k=20)
    assert out.iloc[0] == pytest.approx((8 * 17.6 + 20 * 12.0) / 28)


def test_shrink_split_without_games_is_prior():
    out = shrink_split(pd.Series([float('nan')]), pd.Series([0]), pd.Series([12.0]))
    assert out.iloc[0] == 12.0


def _logs():
    """Player A: 20 at home, 4 away (avg 12). 20 others: 12 everywhere."""
    rows = []
    for g in range(1, 9):
        home = g % 2 == 0
        rows.append(dict(PlayerCode='A', PlayerName='A', TeamCode='IST', GameCode=g,
                         PIR=20 if home else 4, PTS=10, GmSc=10, Seconds=900, IsHome=home))
        for i in range(20):
            rows.append(dict(PlayerCode=f'B{i}', PlayerName=f'B{i}', TeamCode='IST', GameCode=g,
                             PIR=12, PTS=10, GmSc=10, Seconds=900, IsHome=home))
    return pd.DataFrame(rows)


def test_home_split_is_shrunk_towards_season_average():
    prof = _build_player_profiles(_logs()).set_index('PlayerCode')
    a = prof.loc['A']
    assert a['AvgPIR'] == 12
    # Raw split is 20 / 4; with 4 games each it stays close to the average.
    assert 12 < a['HomePIR'] < 14
    assert 10 < a['AwayPIR'] < 12
