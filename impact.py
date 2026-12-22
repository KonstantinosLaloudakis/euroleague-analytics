"""
Impact core: RAPM informed by box scores and by the team, per player code, and wins added.

Pure functions only (no file I/O); build_impact.py and calculate_rapm.py feed them stints and box-score rows.

Method. Every stint gives two rows, one per attacking side, in points per 100 team possessions:
    points = intercept + home court + sum(O of the 5 attackers) - sum(D of the 5 defenders)
    a player's O (and D) = PRIOR_WEIGHT * box features . box weights + team effect / 5 + own deviation
  - The box features are rates per 100 possessions pulled towards the league average for players with few minutes,
    plus minutes per game (box_features). Their weights are learned once from the completed seasons (fit_box_model)
    and stored, so a rating never depends on weights learned from the current season.
  - The team effect is one O and one D per season-team, shared equally by the five on court. Without it the credit
    for a good team lands on whichever teammates the box score likes.
  - The own deviation is what the player's stints say beyond the two above, held back by a ridge penalty.

Stint shape: dict(g, a, b, pa, pb, poss, home) where `poss` is COMBINED possessions (both teams, as written by
lineup_utils.extract_stints). The fits halve it to team possessions, so ratings are points per 100 team possessions
and the reported `poss` is team possessions on court. `g` (gamecode) is only needed by fit_box_model.
Box shape: a player_games DataFrame with a `season` column; a pool of seasons is one concatenated frame.

Inside the fits D is in points allowed (negative = good); everything returned or stored has "+ = good".

Wins added (units: rapm in points per 100 possessions, poss in possessions):
    wins_added = (rapm - replacement) * poss / 100 / points_per_win
"""
from collections import namedtuple

import numpy as np
import pandas as pd
from scipy.linalg import cho_factor, cho_solve
from scipy.sparse import csr_matrix, hstack
from sklearn.linear_model import RidgeCV

FEATURES = ['pts', 'ast', 'orb', 'drb', 'stl', 'blk', 'tov', 'fga', 'ts', 'fg3a', 'fta', 'pf', 'fd', 'blka',
            'useeff', 'astxdrb', 'usexast', 'mpg']
COUNTS = ['pts', 'fg2a', 'fg3a', 'fta', 'oreb', 'dreb', 'ast', 'stl', 'tov', 'blk', 'blk_against', 'pf', 'fd']

RATE_PRIOR_MIN = 1200    # league-average minutes added to every player's rates
GAMES_PRIOR = 3          # games at zero minutes added to minutes per game
PRIOR_WEIGHT = 0.7       # share of the box-score estimate used as the centre of a rating
ALPHA_PLAYER = 8000      # ridge penalties of the ratings
ALPHA_TEAM = 700
FIT_ALPHA_PLAYER = 6000  # the same two while the box weights are learned
FIT_ALPHA_TEAM = 1000
ALPHA_FREE = 1e-6        # intercept and home court: only there to keep the system solvable
# Ridge on the box weights, relative to the mean diagonal. Firm on purpose: points, shots and efficiency say nearly the
# same thing, and without it they get large weights that cancel out, so single ratings depend on how games were split.
WEIGHT_RIDGE = 0.1
FOLDS = 5
REPEATS = 8              # independent splits of each season's games while the box weights are learned
FOLD_SEED = 99

# Every rating on the site must come from the same settings: they are stored with the ratings, and a change means a
# full rebuild (build_impact.stored_constants).
SETTINGS = {'alpha_player': ALPHA_PLAYER, 'alpha_team': ALPHA_TEAM, 'prior_weight': PRIOR_WEIGHT,
            'rate_prior_min': RATE_PRIOR_MIN, 'games_prior': GAMES_PRIOR}

BASIC_FOLDS = 5
BASIC_ALPHAS = [0.01, 0.1, 1, 10, 50, 100, 500, 1000, 1500, 2000, 3000, 5000, 7500, 10000]
FALLBACK_REPLACEMENT = -2.0

# Two rows per stint. X has the columns intercept, home court, O of each code, D of each code; game is each row's
# gamecode (0 when the stints have none).
Design = namedtuple('Design', 'codes X y w game')


# ── Box features ─────────────────────────────────────────────────────────────

def _played(box):
    """Box rows with minutes, in a fixed order so that float sums don't depend on the order of the file."""
    return box[box['minutes'].fillna(0) > 0].sort_values(['season', 'gamecode', 'team', 'player_id'])


def _raw_features(box):
    """(features, minutes) per player_id, before centring. League rates come from every row given."""
    played = _played(box)
    by_player = played.groupby('player_id')
    minutes, games = by_player['minutes'].sum(), by_player.size()
    counts = by_player[COUNTS].sum().astype(float)
    league = counts.sum()

    league_shots = league['fg2a'] + league['fg3a'] + 0.44 * league['fta']
    league_poss = league_shots - league['oreb'] + league['tov']
    if not (league_shots > 0 and league_poss > 0):
        return pd.DataFrame(0.0, index=minutes.index, columns=FEATURES), minutes
    per_minute = league_poss / (minutes.sum() / 5) / 100     # hundreds of team possessions per minute
    poss = minutes * per_minute
    prior_poss = RATE_PRIOR_MIN * per_minute
    rate = (counts + prior_poss * league / poss.sum()).div(poss + prior_poss, axis=0)

    shots = rate['fg2a'] + rate['fg3a'] + 0.44 * rate['fta']
    ts = rate['pts'] / (2 * shots)
    use = shots + rate['tov']
    return pd.DataFrame({
        'pts': rate['pts'], 'ast': rate['ast'], 'orb': rate['oreb'], 'drb': rate['dreb'], 'stl': rate['stl'],
        'blk': rate['blk'], 'tov': rate['tov'], 'fga': rate['fg2a'] + rate['fg3a'], 'ts': ts,
        'fg3a': rate['fg3a'], 'fta': rate['fta'], 'pf': rate['pf'], 'fd': rate['fd'], 'blka': rate['blk_against'],
        'useeff': use * (ts - league['pts'] / (2 * league_shots)),
        'astxdrb': rate['ast'] * rate['dreb'], 'usexast': use * rate['ast'],
        'mpg': minutes / (games + GAMES_PRIOR),
    })[FEATURES], minutes


def _centred_features(box):
    """(features minus the pool's minute-weighted mean, share of the pool's minutes per player)."""
    raw, minutes = _raw_features(box)
    share = minutes / minutes.sum()
    return raw - raw.mul(share, axis=0).sum(), share


def feature_sd(box):
    """Minute-weighted standard deviation of each feature over the players of a pool."""
    centred, share = _centred_features(box)
    return np.sqrt((centred ** 2).mul(share, axis=0).sum()).to_numpy()


def box_features(box, codes, sd):
    """Standardised feature matrix, one row per code; zeros (an average player) for a code without minutes.

    `sd` is the fixed one stored with the model. Dividing by the pool's own sd instead makes the first rounds of a
    season overreact: every rate still sits near the league average, so the spread is tiny.
    """
    centred, _ = _centred_features(box)
    return centred.reindex(codes).fillna(0.0).to_numpy() / np.asarray(sd, dtype=float)


def team_shares(box, codes):
    """codes x season-teams: a fifth of each player's minutes share with the team, so a line-up sums to one team.

    Teams are keyed by season: in a pool of seasons the same club counts as a new team every year.
    """
    played = _played(box)
    minutes = played.groupby(['player_id', 'season', 'team'])['minutes'].sum().unstack(['season', 'team'])
    minutes = minutes.sort_index(axis=1).reindex(codes).fillna(0.0).to_numpy()
    total = minutes.sum(axis=1, keepdims=True)
    return np.divide(minutes, 5 * total, out=np.zeros_like(minutes), where=total > 0)


# ── Stints and the linear model ──────────────────────────────────────────────

def _rated(stints):
    """Stints keep raw possessions (zero or negative for rebound-only stretches): no weight, no rate."""
    return [s for s in stints if s['poss'] > 0]


def _in_fixed_order(stints):
    return sorted(stints, key=lambda s: (s.get('g', 0), s['a'], s['b'], s['poss'], s['pa'], s['pb'], s['home']))


def _design(stints):
    """Two rows per stint: side A attacking, then side B attacking."""
    stints = _in_fixed_order(stints)
    codes = sorted({p for s in stints for p in s['a'] + s['b']})
    index = {c: i for i, c in enumerate(codes)}
    n, rows = len(codes), 2 * len(stints)
    row, col = [], []
    for i, s in enumerate(stints):
        for attack, side, other in ((2 * i, s['a'], s['b']), (2 * i + 1, s['b'], s['a'])):
            row += [attack] * (len(side) + len(other))
            col += [index[p] for p in side] + [n + index[p] for p in other]
    players = csr_matrix((np.ones(len(row)), (row, col)), shape=(rows, 2 * n))
    home = np.array([h for s in stints for h in (s['home'], -s['home'])], dtype=float)
    w = np.repeat([s['poss'] / 2 for s in stints], 2)        # combined -> team possessions
    y = np.array([p for s in stints for p in (s['pa'], s['pb'])], dtype=float) / w * 100
    X = hstack([csr_matrix(np.column_stack([np.ones(rows), home])), players], format='csr')
    return Design(codes, X, y, w, np.repeat([s.get('g', 0) for s in stints], 2))


def _rows(design, mask):
    return Design(design.codes, design.X[mask], design.y[mask], design.w[mask], design.game[mask])


def _by_side(block):
    """The same block for O and for D: [[block, 0], [0, block]]."""
    zero = np.zeros_like(block)
    return np.block([[block, zero], [zero, block]])


def _with_teams(design, shares):
    """The design with one O and one D column per season-team appended."""
    return hstack([design.X, design.X[:, 2:] @ csr_matrix(_by_side(shares))], format='csr')


def _penalties(n, teams, alpha_player, alpha_team):
    return np.concatenate([np.full(2, ALPHA_FREE), np.full(2 * n, float(alpha_player)),
                           np.full(2 * teams, float(alpha_team))])


def _weighted(X, w):
    return csr_matrix(X.multiply(w[:, None]))


def _solve_ratings(design, shares, box_part):
    """(home court, O + D vector) given each player's box part; exact, by Cholesky on the normal equations."""
    n = len(design.codes)
    X = _with_teams(design, shares)
    residual = design.y - design.X[:, 2:] @ box_part
    XtW = _weighted(X, design.w).T
    gram = (XtW @ X).toarray() + np.diag(_penalties(n, shares.shape[1], ALPHA_PLAYER, ALPHA_TEAM))
    coef = cho_solve(cho_factor(gram), XtW @ residual)
    return float(coef[1]), box_part + coef[2:2 + 2 * n] + _by_side(shares) @ coef[2 + 2 * n:]


def basic_rapm(stints):
    """Plain RAPM for comparison: code -> cross-validated ridge on the margin, no box score, no team."""
    codes = sorted({p for s in stints for p in s['a'] + s['b']})
    index = {c: i for i, c in enumerate(codes)}
    n = len(codes)
    row, col, val = [], [], []
    for i, s in enumerate(stints):
        entries = [(index[p], 1.0) for p in s['a']] + [(index[p], -1.0) for p in s['b']]
        if s['home']:
            entries.append((n, float(s['home'])))
        for j, v in entries:
            row.append(i)
            col.append(j)
            val.append(v)
    if len(stints) < BASIC_FOLDS:       # too few to cross-validate: no evidence, average players
        return dict.fromkeys(codes, 0.0)
    X = csr_matrix((val, (row, col)), shape=(len(stints), n + 1))
    w = np.array([s['poss'] / 2 for s in stints])
    y = np.array([s['pa'] - s['pb'] for s in stints]) / w * 100
    return dict(zip(codes, RidgeCV(alphas=BASIC_ALPHAS, cv=BASIC_FOLDS).fit(X, y, sample_weight=w).coef_))


def fit_rapm(stints, box, model=None):
    """Ratings of every player in the stints. Returns (per-player DataFrame, info dict).

    model: the dict of fit_box_model; None leaves the box part out (prior 0), so players are rated from their team
    and their own stints only. `prior` is the box part of the rating, O + D; rapm = orapm + drapm exactly.
    """
    stints = _rated(stints)
    design = _design(stints)
    codes, n = design.codes, len(design.codes)
    box_part = np.zeros(2 * n)
    if model is not None:
        feats = PRIOR_WEIGHT * box_features(box, codes, model['sd'])
        box_part = np.concatenate([feats @ np.array(model['o']), -(feats @ np.array(model['d']))])
    home, rating = _solve_ratings(design, team_shares(box, codes), box_part)
    basic = basic_rapm(stints)
    orapm, drapm = rating[:n], -rating[n:]
    df = pd.DataFrame({
        'code': codes, 'rapm': orapm + drapm, 'orapm': orapm, 'drapm': drapm,
        'rapm_basic': [basic[c] for c in codes], 'prior': box_part[:n] - box_part[n:],
        'poss': design.X[:, 2:2 + n].T @ design.w,
    })
    return df, {'hca': home, 'n_stints': len(stints), 'n_players': n}


# ── Learning the box weights ─────────────────────────────────────────────────

def _game_folds(games, season, draw):
    """gamecode -> fold for one random split of a season's games; the same on every run, different for every draw."""
    order = np.random.default_rng([FOLD_SEED, season, draw]).permutation(sorted(games))
    return {int(g): i % FOLDS for i, g in enumerate(order)}


def _weight_equations(design, box, sd):
    """(A, r) such that A @ weights = r is what these rows say about the box weights, given features from `box`.

    Each player's own deviation and the team effects are random effects: they are integrated out, so the weights
    are not credited with what is really one player's or one team's surplus. Intercept and home court are solved out.
    """
    shares = team_shares(box, design.codes)
    feats = box_features(box, design.codes, sd)
    fixed = np.column_stack([design.X[:, :2].toarray(), design.X[:, 2:] @ _by_side(feats)])
    effects = _with_teams(design, shares)[:, 2:]
    penalty = _penalties(len(design.codes), shares.shape[1], FIT_ALPHA_PLAYER, FIT_ALPHA_TEAM)[2:]

    target = np.column_stack([fixed, design.y])
    weighted_effects = _weighted(effects, design.w).T
    cross = weighted_effects @ target
    system = fixed.T @ (design.w[:, None] * target) - cross[:, :-1].T @ cho_solve(
        cho_factor((weighted_effects @ effects).toarray() + np.diag(penalty)), cross)
    A, r = system[:, :-1], system[:, -1]
    free = np.linalg.solve(A[:2, :2] + ALPHA_FREE * np.eye(2), np.column_stack([A[:2, 2:], r[:2]]))
    return A[2:, 2:] - A[2:, :2] @ free[:, :-1], r[2:] - A[2:, :2] @ free[:, -1]


def _held_out_equations(stints, box, sd):
    """One season's equations: features from four fifths of its games, outcomes from the other fifth, five times.

    Learning from the games the features describe would reward a stat for being part of the score it explains.
    One split is one accident of which games go together, so the equations are summed over REPEATS splits.
    """
    design = _design(_rated(stints))
    games, season = set(design.game.tolist()), int(box['season'].iloc[0])
    parts = []
    for draw in range(REPEATS):
        folds = _game_folds(games, season, draw)
        row_fold = np.array([folds[g] for g in design.game.tolist()])
        box_fold = box['gamecode'].map(folds)        # NaN for a game without stints: in the features of every fold
        for fold in range(min(FOLDS, len(games))):
            parts.append(_weight_equations(_rows(design, row_fold == fold), box[box_fold != fold], sd))
    return sum(A for A, _ in parts), sum(r for _, r in parts)


def _rounded(values):
    return [float(f'{v:.6g}') for v in values]


def fit_box_model(seasons):
    """Box weights learned from seasons = [(stints, box), ...], one season each; None when they hold no information.

    Returns a JSON-ready dict: features (names), sd (fixed scale per feature), o and d (weights, both "+ = good").
    Values are rounded here, so the ratings use exactly the numbers that are stored.
    """
    seasons = [(stints, box) for stints, box in seasons if _rated(stints) and len(_played(box))]
    if not seasons:
        return None
    seasons = sorted(seasons, key=lambda x: int(x[1]['season'].iloc[0]))
    sd = np.mean([feature_sd(box) for _, box in seasons], axis=0)
    sd = _rounded(np.where(sd > 1e-9, sd, 1.0))      # a feature that never varies stays 0
    parts = [_held_out_equations(stints, box, sd) for stints, box in seasons]
    A, r = sum(a for a, _ in parts), sum(b for _, b in parts)
    ridge = WEIGHT_RIDGE * np.trace(A) / len(A)
    if not ridge > 0:
        return None
    weights = np.linalg.solve(A + ridge * np.eye(len(A)), r)
    k = len(FEATURES)
    return {'features': list(FEATURES), 'sd': sd, 'o': _rounded(weights[:k]), 'd': _rounded(-weights[k:])}


# ── Wins ─────────────────────────────────────────────────────────────────────

def points_per_win(team_seasons):
    """No-intercept fit of (wins - games/2) on total point differential."""
    x = team_seasons['diff'].to_numpy(float)
    y = (team_seasons['wins'] - team_seasons['games'] / 2).to_numpy(float)
    wpp = float((x @ y) / (x @ x))
    ss_tot = float((y ** 2).sum())
    r2 = 1 - float(((y - wpp * x) ** 2).sum()) / ss_tot if ss_tot > 0 else 0.0
    return {'wins_per_point': wpp, 'points_per_win': 1 / wpp, 'r2': r2, 'n': int(len(x))}


def replacement_level(rows, bench_rank=10):
    """Possession-weighted mean rapm of players ranked below bench_rank by minutes in their team-season."""
    rank = rows.groupby(['season', 'team'])['min'].rank(method='first', ascending=False)
    bench = rows[rank > bench_rank]
    return float(np.average(bench['rapm'], weights=bench['poss']))


def resolve_replacement(measured):
    if -5 <= measured <= -0.5:
        return measured, 'measured'
    return FALLBACK_REPLACEMENT, 'fallback'


def wins_added(rapm, poss, replacement, points_per_win):
    return (rapm - replacement) * poss / 100 / points_per_win
