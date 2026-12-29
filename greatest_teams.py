"""Greatest Teams: the strength and score of every team-season (pure functions).

`rows` = {team: [season row]} from `clubs.season_rows`, ratings not rounded; `tg` as in clubs.py. A row without a rating
(an expelled club) is left out everywhere. Values are compared unrounded and rounded only in the rows returned.
"""
from math import erf

import numpy as np

import clubs
import season_formats

LEFT_OUT = {season_formats.SPLIT_EUROPE}    # not Europe's full field: in no row and not in `gap_sd`
BONUS = {'title': 4, 'final': 2, 'ff': 1}      # by `finish`; judgement, not measured
OTHERS = 7              # a team is compared with this many of the best other teams of its season
MIN_GAMES = 5           # games a team of the open season needs to be placed


def _level(v):
    """Equal but for floating-point noise = equal."""
    return round(v, 9)


def _two(v):
    return round(v, 2) + 0.0


def _above_the_best(ratings, team):
    """In each row i of `ratings` (one column per team): the value of column team[i] minus the mean of the OTHERS highest
    of the other columns, all of them when there are fewer."""
    row = np.arange(len(ratings))
    others = np.array(ratings, dtype=float)
    others[row, team] = -np.inf
    best = np.sort(others, axis=1)[:, -min(OTHERS, others.shape[1] - 1):]
    return ratings[row, team] - best.mean(axis=1)


def strengths(rows):
    """{(season, team): rating minus the mean of the OTHERS highest ratings of the season's other teams}. With fewer other
    teams all of them count; a season with one rated team gives none."""
    by_season = {}
    for team, mine in rows.items():
        for r in mine:
            if r['rating'] is not None:
                by_season.setdefault(r['season'], {})[team] = r['rating']
    out = {}
    for season, ratings in by_season.items():
        if len(ratings) > 1:
            values = np.array(list(ratings.values()), dtype=float)
            found = _above_the_best(np.tile(values, (len(values), 1)), np.arange(len(values)))
            out.update({(season, team): float(v) for team, v in zip(ratings, found)})
    return out


def _unseen(tg, seasons):
    """(x, y, edge) over the games of `seasons`, one row each: x = the strength gap from ratings that did not see the game,
    y = the margin without the home edge, edge = that home edge.

    The ridge is that of clubs.ratings with one row per game (so half of RIDGE). The ratings without game i are then
    r - A x_i e_i / (1 - h_i): A the inverse, e_i the residual, h_i the leverage. The home edge stays that of all the
    season's games."""
    gaps, margins, homes = [], [], []
    for _, g in clubs.counted(tg[tg['season'].isin(seasons)]).groupby('season'):
        venue = g['phase'] != 'FF'
        edge = g.loc[venue & g['home'], 'margin'].mean() if venue.any() else 0.0
        games = g.drop_duplicates('gamecode')
        home_edge = np.where(games['phase'] != 'FF', np.where(games['home'], edge, -edge), 0.0)
        y = (games['margin'] - home_edge).to_numpy()
        at = {t: i for i, t in enumerate(sorted(set(games['team']) | set(games['opp'])))}
        home, away = games['team'].map(at).to_numpy(), games['opp'].map(at).to_numpy()
        x = np.zeros((len(games), len(at)))
        x[np.arange(len(games)), home] = 1
        x[np.arange(len(games)), away] = -1
        inverse = np.linalg.inv(x.T @ x + clubs.RIDGE / 2 * np.eye(len(at)))
        r = inverse @ (x.T @ y)
        xa = x @ inverse                                            # row i = A x_i (A is symmetric)
        without = r - xa * ((y - x @ r) / (1 - (xa * x).sum(axis=1)))[:, None]
        gaps.append(_above_the_best(without, home) - _above_the_best(without, away))
        margins.append(y)
        homes.append(home_edge)
    return np.concatenate(gaps), np.concatenate(margins), np.concatenate(homes)


def _fit(x, y):
    """(k, s): real margins are smaller than strength gaps, y = k x + error, s the root mean square of the error."""
    k = (x @ y) / (x @ x)
    return k, np.sqrt(np.mean((y - k * x) ** 2))


def gap_sd(tg, seasons):
    """The `sd` of the odds: Phi(strength gap / sd) is the chance on a neutral court, s / k of `_fit`."""
    k, s = _fit(*_unseen(tg, seasons)[:2])
    return float(s / k)


def odds_check(tg, seasons, bands=(50, 60, 70, 80, 90)):
    """About's check of the odds: (games, [(percent won, games)] of the teams given at least each of `bands` percent and
    under the next one), each game judged by strengths worked out without it and with home advantage added."""
    x, y, edge = _unseen(tg, seasons)
    k, s = _fit(x, y)
    home = np.array([50 * (1 + erf(v / np.sqrt(2))) for v in (k * x + edge) / s])
    given = np.maximum(home, 100 - home)
    won = np.where(home >= 50, y + edge > 0, y + edge < 0)
    out = []
    for low, high in zip(bands, (*bands[1:], np.inf)):
        band = (given >= low) & (given < high)
        out.append((round(float(100 * won[band].mean())), int(band.sum())))
    return len(x), out


def ranked(rows, strength, without):
    """The team-seasons in score order (score, strength, newer season): [{t, s, w, l, f, r, n, st, sc, a, b}], `a` = the
    place by score, `b` = by strength alone. The season `without` is left out: give it `clubs.open_season`."""
    found = []
    for team, mine in rows.items():
        for r in mine:
            key = r['season'], team
            if key in strength and r['season'] != without:
                found.append((strength[key], strength[key] + BONUS.get(r['finish'], 0), team, r))

    def by_strength(f):
        return -_level(f[0]), -f[3]['season'], f[2]
    b = {(f[3]['season'], f[2]): i for i, f in enumerate(sorted(found, key=by_strength), 1)}
    found.sort(key=lambda f: (-_level(f[1]), *by_strength(f)))
    out = []
    for a, (st, score, team, r) in enumerate(found, 1):
        out.append({'t': team, 's': r['season'], 'w': r['w'], 'l': r['l'], 'f': r['finish'], 'r': r['rank'],
                    'n': r['teams'], 'st': _two(st), 'sc': _two(score), 'a': a, 'b': b[r['season'], team]})
    return out


def now(rows, strength, ranked_rows, season):
    """Where the teams of the open `season` with MIN_GAMES games stand, strongest first: {season, teams: [{t, s, w, l, r,
    n, st, b}]}, `b` = the place by strength each would take among `ranked_rows`; None without such a team."""
    past = [_level(strength[r['s'], r['t']]) for r in ranked_rows]
    teams = [(strength[season, t], t, r) for t, mine in rows.items() for r in mine
             if r['season'] == season and (season, t) in strength and r['gp'] >= MIN_GAMES]
    teams.sort(key=lambda f: (-_level(f[0]), f[1]))
    if not teams:
        return None
    return {'season': season, 'teams': [{'t': t, 's': season, 'w': r['w'], 'l': r['l'], 'r': r['rank'], 'n': r['teams'],
                                         'st': _two(st), 'b': 1 + sum(p > _level(st) for p in past)}
                                        for st, t, r in teams]}
