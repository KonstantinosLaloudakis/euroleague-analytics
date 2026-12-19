import numpy as np
import pandas as pd
import pytest

import player_games
import twins

DEFAULTS = dict(season=2020, gamecode=1, date='2020-10-01', phase='RS', round=1, team='AAA', opp='ZZZ', home=1,
                won=1, team_pts=80, opp_pts=70, player_id='P1', player_name='Player One', starter=1,
                minutes=30.0, pts=10, fg2m=3, fg2a=6, fg3m=1, fg3a=3, ftm=1, fta=2, oreb=1, dreb=3, reb=4,
                ast=2, stl=1, tov=2, blk=0, blk_against=0, pf=2, fd=3, pir=10, plus_minus=0)


def _games(rows):
    frame = pd.DataFrame([{**DEFAULTS, **row} for row in rows])
    return frame[player_games.COLUMNS]


def _player(pid, n, **kw):
    """n games for one player, increasing gamecode and date."""
    return [dict(player_id=pid, player_name=kw.pop('name', pid), gamecode=i + 1,
                 date=f"2020-10-{i + 1:02d}", **kw) for i in range(n)]


def test_profile_eligibility():
    games = _games(_player('A', 14) + _player('B', 15, minutes=9.9) + _player('C', 15, minutes=10.0))
    profiles = twins.season_profiles(games)
    assert list(profiles.player_id) == ['C']


def test_profile_sums_teams_and_joins_names():
    rows = _player('A', 10, team='AAA') + [dict(r, team='BBB', gamecode=r['gamecode'] + 10,
                                                 date=f"2020-11-{r['gamecode']:02d}")
                                            for r in _player('A', 10)]
    profiles = twins.season_profiles(_games(rows))
    assert len(profiles) == 1
    row = profiles.iloc[0]
    assert row.gp == 20
    assert row.team == 'AAA/BBB'


def test_per40_and_shrinkage():
    rows = _player('A', 20, pts=10, fg2m=5, fg2a=10, fg3m=1, fg3a=1)
    profiles = twins.season_profiles(_games(rows))
    row = profiles.iloc[0]
    assert row.pts == pytest.approx(40 / 30 * 10)
    # lone player: league rate = own rate, so the shrunk 2P% equals the raw 0.5
    assert row.fg2_pct == pytest.approx(0.5)
    rows = _player('A', 20, fg3m=0, fg3a=0) + _player('B', 20, fg3m=0, fg3a=0)
    rows[0].update(fg3m=1, fg3a=1)  # player A: 1/1 on 3P
    games = _games(rows)
    # league: 1 made on 1 attempt -> rate 1.0; make a 0.35 league by adding misses for B
    games.loc[(games.player_id == 'B') & (games.gamecode == 1), ['fg3a']] = 1
    games.loc[(games.player_id == 'B') & (games.gamecode == 2), ['fg3a']] = 1
    # league makes = 1; attempts = 1 (A) + 2 (B) = 3
    profiles = twins.season_profiles(games).set_index('player_id')
    rate = 1 / 3
    assert profiles.loc['A', 'fg3_pct'] == pytest.approx((1 + 50 * rate) / (1 + 50))


def test_zscores_within_season_and_constant_feature():
    rows = []
    for season, base in ((2019, 5), (2020, 20)):
        for i, pid in enumerate(['A', 'B', 'C']):
            rows += [dict(r, season=season) for r in _player(pid + str(season), 20, pts=base + i * 3)]
    profiles = twins.season_profiles(_games(rows))
    Z = twins.zscores(profiles)
    assert Z.shape == (6, len(twins.FEATURES))
    assert not np.isnan(Z).any()
    pts_col = twins.FEATURES.index('pts')
    for season in (2019, 2020):
        sel = (profiles.season == season).to_numpy()
        assert Z[sel, pts_col].mean() == pytest.approx(0)
        assert Z[sel, pts_col].std() > 0
    ast_col = twins.FEATURES.index('ast')  # identical for everyone
    assert (Z[:, ast_col] == 0).all()


def test_single_row_season_no_nan():
    profiles = twins.season_profiles(_games(_player('A', 20)))
    Z = twins.zscores(profiles)
    assert Z.shape == (1, len(twins.FEATURES))
    assert (Z == 0).all()


def _toy(rows):
    """rows: (player_id, season, z0) -> profiles + Z with one informative feature."""
    profiles = pd.DataFrame([dict(player_id=p, season=s, team='T') for p, s, _ in rows])
    Z = np.zeros((len(rows), len(twins.FEATURES)))
    Z[:, 0] = [z for _, _, z in rows]
    return profiles, Z


def test_find_twins_excludes_self_and_current_and_dedupes():
    rows = [('P', 2018, 0.0), ('P', 2019, 3.0), ('Q', 2018, 0.1), ('Q', 2019, 2.0),
            ('R', 2020, 0.05)]
    profiles, Z = _toy(rows)
    mask = np.array([True, True, True, True, False])
    out = twins.find_twins(profiles, Z, mask, 4.0)
    p_list = out[('P', 2018)]
    assert [t['code'] for t in p_list] == ['Q']
    assert p_list[0]['season'] == 2018
    assert all(t['code'] not in ('P', 'R') for t in out[('P', 2019)])
    assert out[('P', 2019)][0]['season'] == 2019  # Q's closer season (|3-2| < |3-0.1|)
    r_list = out[('R', 2020)]
    assert [t['code'] for t in r_list] == ['P', 'Q']  # P 2018 at 0.05, Q 2018 at 0.05 tie -> by code
    assert set(out) == {(p, s) for p, s, _ in rows}


def test_find_twins_caps_at_five_and_orders():
    rows = [('X', 2018, 0.0)] + [(f'T{i}', 2018, float(i + 1)) for i in range(7)]
    profiles, Z = _toy(rows)
    out = twins.find_twins(profiles, Z, np.ones(len(rows), bool), 10.0)
    codes = [t['code'] for t in out[('X', 2018)]]
    assert codes == ['T0', 'T1', 'T2', 'T3', 'T4']


def test_score_formula():
    profiles, Z = _toy([('X', 2018, 0.0), ('A', 2018, 1.0), ('B', 2018, 5.0)])
    out = twins.find_twins(profiles, Z, np.ones(3, bool), 4.0)
    by = {t['code']: t for t in out[('X', 2018)]}
    assert by['A']['score'] == 75
    assert by['A']['distance'] == pytest.approx(1.0)
    assert by['B']['score'] == 0


def test_pair_scale_uses_candidates_only():
    Z = np.zeros((6, len(twins.FEATURES)))
    Z[:3, 0] = [0, 1, 2]       # candidates: pair distances 1, 2, 1
    Z[3:, 0] = [100, 200, 300]  # excluded rows
    mask = np.array([True] * 3 + [False] * 3)
    D = twins.pair_scale(Z, mask)
    assert 1 <= D <= 2
