import json

import numpy as np
import pandas as pd
import pytest

import impact

SEASON = 2020
ZERO_MODEL = {'features': list(impact.FEATURES), 'sd': [1.0] * len(impact.FEATURES),
              'o': [0.0] * len(impact.FEATURES), 'd': [0.0] * len(impact.FEATURES)}


def _model(sd=None, **weights):
    """A box model with the given weights, e.g. pts=(1.5, 0.0) for O and D."""
    m = {k: list(v) for k, v in ZERO_MODEL.items()}
    if sd is not None:
        m['sd'] = [float(s) for s in np.where(np.asarray(sd) > 1e-9, sd, 1.0)]
    for name, (o, d) in weights.items():
        i = impact.FEATURES.index(name)
        m['o'][i], m['d'][i] = o, d
    return m


# 10-man rosters: with 5-man rosters every lineup is identical and players are unidentifiable.
def _league(seed=0, season=SEASON, n_teams=6, games=90, stints_per_game=40, spread=3.0, noise=8.0, team_effect=0.0,
            rating=None):
    """(codes, true rating, stints, box). Box counts are Poisson draws around each player's own rates.

    rating(feats) -> (O, D) replaces the random true ratings, with feats the season's standardised features.
    """
    rng = np.random.default_rng(seed)
    codes = [f'{season % 100}{"ABCDEFGH"[t]}{i:02d}' for t in range(n_teams) for i in range(10)]
    n = len(codes)
    skill = {c: rng.gamma(12, 1 / 12, n) for c in impact.COUNTS}
    level = dict(pts=14, fg2a=6, fg3a=4, fta=3, oreb=2, dreb=4, ast=3, stl=1, tov=2, blk=.5, blk_against=.5, pf=3, fd=3)
    schedule, rows = [], []
    for g in range(1, games + 1):
        ta, tb = (int(x) for x in rng.choice(n_teams, 2, replace=False))
        schedule.append((g, ta, tb))
        for t in (ta, tb):
            for i in range(10):
                p = 10 * t + i
                m = float(np.round(rng.uniform(0.6, 1.4) * (31 - 2.4 * i), 2))
                counts = {c: int(rng.poisson(level[c] * skill[c][p] * m / 28)) for c in impact.COUNTS}
                rows.append(dict(season=season, gamecode=g, team=f'T{t}', player_id=codes[p], minutes=m, **counts))
    box = pd.DataFrame(rows)
    if rating is None:
        o = d = rng.normal(0, spread, n) / 2
    else:
        o, d = rating(impact.box_features(box, codes, impact.feature_sd(box)))
    team = np.repeat(rng.normal(0, team_effect, n_teams) if team_effect else np.zeros(n_teams), 10) / 5
    o, d = o + team / 2, d + team / 2
    stints = []
    for g, ta, tb in schedule:
        for _ in range(stints_per_game):
            ia, ib = 10 * ta + rng.choice(10, 5, replace=False), 10 * tb + rng.choice(10, 5, replace=False)
            home, poss = int(rng.choice([1, -1])), float(rng.uniform(3, 15))      # team possessions
            ra = 100 + o[ia].sum() - d[ib].sum() + 1.25 * home + rng.normal(0, noise)
            rb = 100 + o[ib].sum() - d[ia].sum() - 1.25 * home + rng.normal(0, noise)
            stints.append(dict(g=g, a=[codes[i] for i in ia], b=[codes[i] for i in ib], pa=float(ra * poss / 100),
                               pb=float(rb * poss / 100), poss=2 * poss, home=home))
    return codes, o + d, stints, box


def _row(code, minutes, team='T0', season=SEASON, g=1, **counts):
    return dict(season=season, gamecode=g, team=team, player_id=code, minutes=minutes,
                **{**dict.fromkeys(impact.COUNTS, 0), **counts})


SHOOTER = dict(pts=20, fg2a=10, fg3a=5, fta=4, oreb=1, dreb=3, ast=4, stl=1, tov=2, pf=2, fd=3)
PASSER = dict(pts=8, fg2a=5, fg3a=2, fta=2, oreb=1, dreb=3, ast=9, stl=1, tov=2, pf=2, fd=3)


# ── Ratings ──────────────────────────────────────────────────────────────────

def test_fit_rapm_recovers_ratings_with_team_structure():
    codes, true, stints, box = _league(team_effect=8.0)
    df, info = impact.fit_rapm(stints, box)
    assert list(df['code']) == sorted(codes)
    fit = df.set_index('code').loc[codes, 'rapm'].to_numpy()
    assert np.corrcoef(fit, true)[0, 1] > 0.85
    assert list(df.columns) == ['code', 'rapm', 'orapm', 'drapm', 'rapm_basic', 'prior', 'poss']
    assert 0.8 < info['hca'] < 1.8          # 1.25 per side was planted
    assert info['n_stints'] == len(stints) and info['n_players'] == len(codes)


def test_rapm_is_orapm_plus_drapm_and_order_does_not_matter():
    codes, true, stints, box = _league(games=30)
    model = _model(impact.feature_sd(box), pts=(1.0, 0.2), mpg=(0.5, 0.5))
    df, _ = impact.fit_rapm(stints, box, model)
    assert np.abs(df['rapm'] - df['orapm'] - df['drapm']).max() < 1e-12
    rng = np.random.default_rng(5)
    shuffled = [stints[i] for i in rng.permutation(len(stints))]
    df2, _ = impact.fit_rapm(shuffled, box.sample(frac=1, random_state=1), model)
    cols = ['code', 'rapm', 'orapm', 'drapm', 'prior', 'poss']      # rapm_basic cross-validates in file order
    pd.testing.assert_frame_equal(df[cols], df2[cols], check_exact=True)


def test_team_effect_goes_to_all_teammates_equally():
    """T0 outscores everybody whoever plays: its players share the credit, including one hardly seen on court."""
    codes = [f'{t}{i}' for t in 'AB' for i in range(8)]
    rng = np.random.default_rng(0)
    stints = [dict(g=1, a=sorted(rng.choice(codes[:8], 5, replace=False)), b=sorted(rng.choice(codes[8:], 5, replace=False)),
                   pa=24.0, pb=16.0, poss=40.0, home=0) for _ in range(300)]
    stints.append(dict(g=1, a=['A0', 'A1', 'A2', 'A3', 'NEW'], b=codes[8:13], pa=1.2, pb=0.8, poss=2.0, home=0))
    box = pd.DataFrame([_row(c, 20.0, team='T0' if c[0] == 'A' else 'T1') for c in codes] + [_row('NEW', 1.0)])
    d = impact.fit_rapm(stints, box)[0].set_index('code')
    assert d.loc['NEW', 'rapm'] > 2                                  # one stint of his own says next to nothing
    assert abs(d.loc['NEW', 'rapm'] - d.loc[codes[:8], 'rapm'].mean()) < 0.35 * d.loc['NEW', 'rapm']
    assert d.loc[codes[8:], 'rapm'].max() < 0
    no_team = impact.fit_rapm(stints, box[box['player_id'] != 'NEW'])[0].set_index('code')
    assert abs(no_team.loc['NEW', 'rapm']) < 0.2                     # no box row, no team


def test_prior_is_the_weighted_box_part_and_moves_the_rating():
    codes, true, stints, box = _league(games=30)
    sd = impact.feature_sd(box)
    model = _model(sd, pts=(2.0, 0.0))
    df, _ = impact.fit_rapm(stints, box, model)
    feats = impact.box_features(box, list(df['code']), sd)
    pts = feats[:, impact.FEATURES.index('pts')]
    np.testing.assert_allclose(df['prior'], impact.PRIOR_WEIGHT * 2.0 * pts, atol=1e-12)
    plain, _ = impact.fit_rapm(stints, box)
    moved = df['orapm'] - plain['orapm']
    assert np.corrcoef(moved, pts)[0, 1] > 0.9
    # a D weight is "+ = good": it raises drapm
    df_d, _ = impact.fit_rapm(stints, box, _model(sd, drb=(0.0, 2.0)))
    drb = feats[:, impact.FEATURES.index('drb')]
    np.testing.assert_allclose(df_d['prior'], impact.PRIOR_WEIGHT * 2.0 * drb, atol=1e-12)
    assert np.corrcoef(df_d['drapm'] - plain['drapm'], drb)[0, 1] > 0.9


def test_prior_is_zero_without_a_model_or_a_box_row():
    codes, true, stints, box = _league(games=30)
    assert (impact.fit_rapm(stints, box)[0]['prior'] == 0).all()
    missing = codes[:5]
    d = impact.fit_rapm(stints, box[~box['player_id'].isin(missing)],
                        _model(impact.feature_sd(box), pts=(1.0, 1.0)))[0].set_index('code')
    assert (d.loc[missing, 'prior'] == 0).all() and (d.loc[codes[5:], 'prior'] != 0).all()


def test_fit_rapm_reports_team_possessions():
    codes, true, stints, box = _league()
    d = impact.fit_rapm(stints, box)[0].set_index('code')
    # stint poss is combined; reported poss is team possessions on court
    expected = {c: 0.0 for c in codes}
    for s in stints:
        for p in s['a'] + s['b']:
            expected[p] += s['poss'] / 2
    assert all(abs(d.loc[c, 'poss'] - expected[c]) < 1e-6 for c in codes)
    # one player in every stint, total combined poss 400 -> poss 200
    fixed = [dict(a=['Z', 'A1', 'A2', 'A3', 'A4'], b=['B0', 'B1', 'B2', 'B3', 'B4'],
                  pa=10.0, pb=9.0, poss=40.0, home=1) for _ in range(10)]
    assert impact.fit_rapm(fixed, box)[0].set_index('code').loc['Z', 'poss'] == 200


def test_ratings_are_per_100_team_possessions():
    """With plenty of data the fit tracks the truth at slope ~1 (halving or doubling possessions would show)."""
    codes, true, stints, box = _league(n_teams=4, games=600, noise=4.0)
    fit = impact.fit_rapm(stints, box)[0].set_index('code').loc[codes, 'rapm'].to_numpy()
    assert 0.8 < np.polyfit(true, fit, 1)[0] < 1.2


def test_rapm_basic_is_the_plain_ridge_whatever_the_model():
    codes, true, stints, box = _league(games=30)
    plain = impact.fit_rapm(stints, box)[0]
    other = impact.fit_rapm(stints, box, _model(impact.feature_sd(box), pts=(3.0, 3.0)))[0]
    assert (plain['rapm_basic'] == other['rapm_basic']).all()
    assert np.corrcoef(plain.set_index('code').loc[codes, 'rapm_basic'], true)[0, 1] > 0.8


# ── Teams ────────────────────────────────────────────────────────────────────

def test_traded_player_mixes_teams_by_minutes():
    box = pd.DataFrame([_row('X', 30.0, 'AAA'), _row('X', 10.0, 'BBB', g=2), _row('Y', 20.0, 'BBB', g=2),
                        _row('Z', 0.0, 'AAA')])
    np.testing.assert_allclose(impact.team_shares(box, ['X', 'Y', 'Z', 'NOBOX']),
                               [[0.15, 0.05], [0, 0.2], [0, 0], [0, 0]])


def test_same_team_in_two_seasons_is_two_effects():
    box = pd.DataFrame([_row('X', 30.0, 'AAA'), _row('X', 10.0, 'AAA', season=SEASON + 1),
                        _row('Y', 10.0, 'AAA', season=SEASON + 1)])
    np.testing.assert_allclose(impact.team_shares(box, ['X', 'Y']), [[0.15, 0.05], [0, 0.2]])


# ── Box features ─────────────────────────────────────────────────────────────

def _pool(*extra):
    """A pool of ordinary players around the ones under test."""
    rows = [_row(f'P{i}', 25.0, g=g, **(SHOOTER if i % 2 else PASSER)) for g in range(1, 31) for i in range(8)]
    return pd.DataFrame(rows + list(extra))


def test_features_shrink_towards_average_with_few_minutes():
    hot = dict(SHOOTER, pts=40)
    few = [_row('FEW', 25.0, **hot)]
    many = [_row('MANY', 25.0, g=g, **hot) for g in range(1, 31)]
    box = _pool(*few, *many)
    f = pd.DataFrame(impact.box_features(box, ['FEW', 'MANY'], np.ones(18)), ['FEW', 'MANY'], impact.FEATURES)
    assert 0 < f.loc['FEW', 'pts'] < 0.15 * f.loc['MANY', 'pts']
    assert 0 < f.loc['FEW', 'ts'] < 0.25 * f.loc['MANY', 'ts']
    # minutes per game too: one 25-minute game is not yet a 25-minute player
    assert f.loc['FEW', 'mpg'] < f.loc['MANY', 'mpg'] - 10


def test_sd_is_the_stored_one_not_the_pools():
    box = _pool()
    early = box[box['gamecode'] <= 2]
    sd = impact.feature_sd(box)
    pts = impact.FEATURES.index('pts')
    full, first = (impact.box_features(b, ['P1'], np.where(sd > 1e-9, sd, 1))[0, pts] for b in (box, early))
    assert impact.feature_sd(early)[pts] < 0.5 * sd[pts]      # own sd would blow the early gaps up to full size
    assert abs(first) < 0.5 * abs(full)
    np.testing.assert_allclose(impact.box_features(box, ['P1'], 2 * np.ones(18)),
                               impact.box_features(box, ['P1'], np.ones(18)) / 2)


def test_feature_values_by_hand(monkeypatch):
    monkeypatch.setattr(impact, 'RATE_PRIOR_MIN', 0)
    box = pd.DataFrame([_row('X', 30.0, **SHOOTER), _row('X', 10.0, g=2), _row('Y', 40.0, **PASSER),
                        _row('Y', 0.0, g=2, **SHOOTER)])        # a game without minutes contributes nothing
    raw, minutes = impact._raw_features(box)
    # team possessions: (22 shots + .44 * 6) - 2 oreb + 4 tov over 80 player-minutes = 16 team minutes
    poss = 40 * (22 + 0.44 * 6 - 2 + 4) / 16 / 100
    assert minutes.to_dict() == {'X': 40.0, 'Y': 40.0}
    shots, ts = 15 + 0.44 * 4, 20 / (2 * (15 + 0.44 * 4))
    league_ts = 28 / (2 * (22 + 0.44 * 6))
    want = {'pts': 20 / poss, 'fga': 15 / poss, 'fg3a': 5 / poss, 'ts': ts, 'orb': 1 / poss, 'mpg': 40 / 5,
            'useeff': (shots + 2) / poss * (ts - league_ts), 'astxdrb': 12 / poss ** 2,
            'usexast': (shots + 2) * 4 / poss ** 2}
    for name, value in want.items():
        assert raw.loc['X', name] == pytest.approx(value), name


def test_players_without_minutes_get_zeros_not_nan():
    box = _pool(_row('BENCH', 0.0), _row('NAN', np.nan, **SHOOTER))
    assert (impact.box_features(box, ['BENCH', 'NAN', 'NOBOX'], np.ones(18)) == 0).all()
    stints = [dict(a=['P0', 'P1', 'P2', 'P3', 'BENCH'], b=['P4', 'P5', 'P6', 'P7', 'NAN'], pa=10.0 + i % 3, pb=9.0,
                   poss=20.0, home=1) for i in range(10)]
    for b in (box, box.assign(minutes=np.nan), box.assign(minutes=0.0), box.iloc[:0]):
        df, _ = impact.fit_rapm(stints, b, _model(pts=(1.0, 1.0), mpg=(0.5, 0.5)))
        assert np.isfinite(df.drop(columns='code').to_numpy(float)).all()
        assert (df.set_index('code').loc[['BENCH', 'NAN'], 'prior'] == 0).all()


# ── Learning the box weights ─────────────────────────────────────────────────

def _planted(feats):
    f = pd.DataFrame(feats, columns=impact.FEATURES)
    return (2.0 * f['ast'] - 1.0 * f['tov']).to_numpy(), (1.5 * f['stl']).to_numpy()


@pytest.fixture(scope='module')
def planted_seasons():
    return [_league(seed=s, season=SEASON + s, games=120, noise=6.0, rating=_planted)[2:] for s in range(4)]


@pytest.fixture(scope='module')
def planted_model(planted_seasons):
    return impact.fit_box_model(planted_seasons)


def test_fit_box_model_recovers_planted_weights(planted_seasons, planted_model):
    m = planted_model
    assert set(m) == {'features', 'sd', 'o', 'd'} and m['features'] == impact.FEATURES
    assert json.loads(json.dumps(m)) == m
    got_o, got_d, want_o, want_d = [], [], [], []
    for stints, box in planted_seasons:
        codes = sorted(set(box['player_id']))
        f = impact.box_features(box, codes, m['sd'])
        o, d = _planted(impact.box_features(box, codes, impact.feature_sd(box)))
        got_o, got_d = got_o + list(f @ m['o']), got_d + list(f @ m['d'])
        want_o, want_d = want_o + list(o), want_d + list(d)
    for got, want in ((got_o, want_o), (got_d, want_d)):
        assert np.corrcoef(got, want)[0, 1] > 0.9
        assert 0.7 < np.polyfit(want, got, 1)[0] < 1.3      # right size, and "+ = good" on both sides


def test_fit_box_model_is_deterministic_and_ignores_row_order(planted_seasons, planted_model):
    rng = np.random.default_rng(3)
    shuffled = [([stints[i] for i in rng.permutation(len(stints))], box.sample(frac=1, random_state=2))
                for stints, box in reversed(planted_seasons)]
    assert impact.fit_box_model(shuffled) == planted_model
    assert all(v == float(f'{v:.6g}') for k in ('sd', 'o', 'd') for v in planted_model[k])


def test_fold_outcomes_never_meet_features_from_the_same_games(planted_seasons, monkeypatch):
    seen = []
    real = impact._weight_equations

    def spy(design, box, sd):
        seen.append((frozenset(design.game.tolist()), set(box['gamecode'])))
        return real(design, box, sd)
    monkeypatch.setattr(impact, '_weight_equations', spy)
    stints, box = planted_seasons[0]
    impact.fit_box_model([(stints, box)])
    games = {s['g'] for s in stints}
    assert len(seen) == impact.FOLDS * impact.REPEATS
    assert all(not (held & used) for held, used in seen)
    for i in range(0, len(seen), impact.FOLDS):
        draw = [held for held, _ in seen[i:i + impact.FOLDS]]
        assert set().union(*draw) == games and sum(map(len, draw)) == len(games)
    assert len({held for held, _ in seen}) == len(seen)       # every draw splits the games its own way


def test_no_two_seasons_or_draws_share_a_split():
    games = range(1, 101)
    splits = [tuple(sorted(impact._game_folds(games, season, draw).items()))
              for season in range(SEASON, SEASON + 5) for draw in range(impact.REPEATS)]
    assert len(set(splits)) == len(splits)
    assert impact._game_folds(games, SEASON, 3) == impact._game_folds(reversed(games), SEASON, 3)


def test_box_weights_hardly_depend_on_the_fold_seed(monkeypatch):
    """Points, shots and true shooting overlap: a single split with hardly any ridge moves their weights around."""
    seasons = [_league(seed=s, season=SEASON + s, games=60, stints_per_game=20)[2:] for s in range(2)]

    def moved(repeats, ridge):
        monkeypatch.setattr(impact, 'REPEATS', repeats)
        monkeypatch.setattr(impact, 'WEIGHT_RIDGE', ridge)
        weights = []
        for seed in (99, 7):
            monkeypatch.setattr(impact, 'FOLD_SEED', seed)
            m = impact.fit_box_model(seasons)
            weights.append(np.array(m['o'] + m['d']))
        return np.abs(weights[0] - weights[1]).max()
    now = moved(impact.REPEATS, impact.WEIGHT_RIDGE)
    assert now > 0                                            # the seeds do draw different splits
    assert now < 0.15 and now < 0.2 * moved(1, 1e-4)


def test_fit_box_model_without_information_is_none():
    codes, true, stints, box = _league(games=1)
    assert impact.fit_box_model([]) is None
    assert impact.fit_box_model([([], box)]) is None
    assert impact.fit_box_model([(stints, box)]) is None      # one game: nothing left to take features from
    df, _ = impact.fit_rapm(stints, box, _model(pts=(0.5, 0.5)))
    assert np.isfinite(df.drop(columns='code').to_numpy(float)).all()


# ── Wins ─────────────────────────────────────────────────────────────────────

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


def test_basic_rapm_with_too_few_stints_to_cross_validate_is_zero():
    stints = [dict(g=1, a=list('ABCDE'), b=list('FGHIJ'), pa=10.0, pb=5.0, poss=10.0, home=1)] * 3
    assert impact.basic_rapm(stints) == dict.fromkeys('ABCDEFGHIJ', 0.0)
