"""Greatest Teams: the strength and score of every team-season (pure functions).

`rows` = {team: [season row]} from `clubs.season_rows`, ratings not rounded; `tg` as in clubs.py. A row without a rating
(an expelled club) is left out everywhere. Values are compared unrounded and rounded only in the rows returned.
"""
import numpy as np

import clubs

BONUS = {'title': 4, 'final': 2, 'ff': 1}      # by `finish`; judgement, not measured
OTHERS = 7              # a team is compared with this many of the best other teams of its season
MIN_GAMES = 5           # games a team of the open season needs to be placed


def _level(v):
    """Equal but for floating-point noise = equal."""
    return round(v, 9)


def _two(v):
    return round(v, 2) + 0.0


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
        for team, rating in ratings.items():
            others = sorted((v for t, v in ratings.items() if t != team), reverse=True)[:OTHERS]
            if others:
                out[season, team] = rating - sum(others) / len(others)
    return out


def margin_sd(tg, seasons):
    """How far real margins fall from the margins expected by ratings that did not see the game: the root mean square of
    the leave-one-out residuals over the games of `seasons`.

    The ridge is that of clubs.ratings with one row per game (so half of RIDGE), where the residual without a game is
    e / (1 - h) with its leverage h. The home edge stays that of all the season's games."""
    residuals = []
    for _, g in clubs.counted(tg[tg['season'].isin(seasons)]).groupby('season'):
        venue = g['phase'] != 'FF'
        edge = g.loc[venue & g['home'], 'margin'].mean() if venue.any() else 0.0
        games = g.drop_duplicates('gamecode')
        y = games['margin'] - np.where(games['phase'] != 'FF', np.where(games['home'], edge, -edge), 0.0)
        at = {t: i for i, t in enumerate(sorted(set(games['team']) | set(games['opp'])))}
        x = np.zeros((len(games), len(at)))
        x[np.arange(len(games)), games['team'].map(at)] = 1
        x[np.arange(len(games)), games['opp'].map(at)] = -1
        inverse = np.linalg.inv(x.T @ x + clubs.RIDGE / 2 * np.eye(len(at)))
        e = y.to_numpy() - x @ (inverse @ (x.T @ y.to_numpy()))
        residuals.append(e / (1 - np.einsum('ij,jk,ik->i', x, inverse, x)))
    return float(np.sqrt(np.mean(np.concatenate(residuals) ** 2)))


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
