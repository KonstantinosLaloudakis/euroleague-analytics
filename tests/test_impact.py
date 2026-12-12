import numpy as np
import pandas as pd

import impact


# 4 rosters of 10: with 5-man rosters every lineup is identical and players are unidentifiable.
def _synthetic(seed=0, n_players=40, n_teams=4, n_stints=6000):
    rng = np.random.default_rng(seed)
    codes = [f"P{i:02d}" for i in range(n_players)]
    true = rng.normal(0, 3, n_players)
    per_team = n_players // n_teams
    teams = [list(range(t * per_team, (t + 1) * per_team)) for t in range(n_teams)]
    stints = []
    for _ in range(n_stints):
        ta, tb = rng.choice(n_teams, 2, replace=False)
        ia = rng.choice(teams[ta], 5, replace=False)
        ib = rng.choice(teams[tb], 5, replace=False)
        home = int(rng.choice([1, -1]))
        poss = float(rng.uniform(3, 15))  # team possessions
        margin = true[ia].sum() - true[ib].sum() + 2.5 * home + rng.normal(0, 8)
        pts_margin = margin * poss / 100
        pa = poss + pts_margin / 2
        pb = poss - pts_margin / 2
        stints.append(dict(a=[codes[i] for i in ia], b=[codes[i] for i in ib],
                           pa=float(pa), pb=float(pb), poss=2 * poss, home=home))
    return codes, true, stints


def _feats(codes, true, skip=()):
    rng = np.random.default_rng(1)
    out = {}
    for c, t in zip(codes, true):
        if c in skip:
            continue
        out[c] = {f: float(0.3 + 0.05 * t + rng.normal(0, 0.05)) for f in impact.BOX_FEATURES}
    return out


def test_fit_rapm_recovers_synthetic_ratings():
    codes, true, stints = _synthetic()
    df, info = impact.fit_rapm(stints, feats={})
    assert np.corrcoef(df.set_index('code').loc[codes, 'rapm'], true)[0, 1] > 0.9
    assert set(df.columns) >= {'code', 'rapm', 'orapm', 'drapm', 'rapm_basic', 'prior', 'poss'}
    assert 1.0 < info['hca'] < 4.0
    assert set(info) >= {'hca', 'alpha', 'alpha_od', 'prior_r2', 'n_stints', 'n_players'}
    assert info['n_stints'] == 6000 and info['n_players'] == 40


def test_rapm_is_orapm_plus_drapm_and_fixed_alpha_is_honoured():
    codes, true, stints = _synthetic()
    df, info = impact.fit_rapm(stints, feats={}, alpha=500)
    assert info['alpha'] == 500 and info['alpha_od'] == 500
    assert np.abs(df['rapm'] - df['orapm'] - df['drapm']).max() < 1e-9
    assert np.corrcoef(df.set_index('code').loc[codes, 'rapm'], true)[0, 1] > 0.9
    df2, info2 = impact.fit_rapm(stints, feats={})
    assert info2['alpha'] in impact.ALPHAS
    assert np.abs(df2['rapm'] - df2['orapm'] - df2['drapm']).max() < 1e-9


def test_fit_rapm_player_without_box_row_gets_zero_prior():
    codes, true, stints = _synthetic()
    missing = codes[:5]
    df, info = impact.fit_rapm(stints, _feats(codes, true, skip=missing))
    d = df.set_index('code')
    assert (d.loc[missing, 'prior'] == 0).all()
    assert (d.loc[codes[5:], 'prior'] != 0).any()
    assert info['prior_r2'] is not None


def test_box_features_skips_low_minutes_and_sums_rows():
    row = dict(minutes=30, pts=20, fg2m=5, fg2a=10, fg3m=2, fg3a=5, ftm=3, fta=4,
               oreb=1, dreb=3, ast=4, stl=1, tov=2, blk=0)
    box = pd.DataFrame([
        dict(player_id='X', **row), dict(player_id='X', **row),
        dict(player_id='Y', **{**row, 'minutes': 40}),
    ])
    f = impact.box_features(box)
    assert 'Y' not in f and abs(f['X']['pts_per_min'] - 40 / 60) < 1e-9
    assert abs(f['X']['ts_pct'] - 40 / (2 * (30 + 0.44 * 8))) < 1e-9
    assert abs(f['X']['fga_per_min'] - 30 / 60) < 1e-9


def test_points_per_win_exact():
    ts = pd.DataFrame({'wins': [20, 10, 17], 'games': [30, 30, 34], 'diff': [150, -150, 0]})
    r = impact.points_per_win(ts)
    assert abs(r['points_per_win'] - 30.0) < 1e-9 and r['n'] == 3
    assert abs(r['wins_per_point'] - 1 / 30) < 1e-12


def test_replacement_level_uses_players_below_rank_10():
    rows = pd.DataFrame({
        'season': 2020, 'team': 'AAA',
        'code': [f"P{i}" for i in range(12)],
        'min': np.arange(30, 18, -1, dtype=float),
        'poss': [500.0] * 10 + [100.0, 300.0],
        'rapm': [2.0] * 10 + [-3.0, -1.0],
    })
    assert abs(impact.replacement_level(rows) - (-1.5)) < 1e-9


def test_resolve_replacement_bounds():
    assert impact.resolve_replacement(-2.4) == (-2.4, 'measured')
    assert impact.resolve_replacement(-0.3) == (-2.0, 'fallback')
    assert impact.resolve_replacement(-5.5) == (-2.0, 'fallback')


def test_wins_added_formula():
    assert abs(impact.wins_added(2.0, 1000, -2.0, 30.0) - 40 / 30) < 1e-12
    assert impact.wins_added(-3.0, 500, -2.0, 30.0) < 0


def test_fit_rapm_reports_team_possessions():
    codes, true, stints = _synthetic()
    df, _ = impact.fit_rapm(stints, feats={})
    d = df.set_index('code')
    # stint poss is combined; reported poss is team possessions on court
    expected = {c: 0.0 for c in codes}
    for s in stints:
        for p in s['a'] + s['b']:
            expected[p] += s['poss'] / 2
    assert all(abs(d.loc[c, 'poss'] - expected[c]) < 1e-6 for c in codes)
    # one player in every stint, total combined poss 400 -> poss 200
    fixed = [dict(a=['Z', 'A1', 'A2', 'A3', 'A4'], b=['B0', 'B1', 'B2', 'B3', 'B4'],
                  pa=10.0, pb=9.0, poss=40.0, home=1) for _ in range(10)]
    assert impact.fit_rapm(fixed, {})[0].set_index('code').loc['Z', 'poss'] == 200
    # scale: fitted ratings track truth at slope ~1 (per 100 team possessions)
    fit = d.loc[codes, 'rapm'].to_numpy()
    slope = np.polyfit(true, fit, 1)[0]
    assert 0.7 < slope < 1.3
