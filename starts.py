"""Is it real yet? and Season replay: what teams did after a similar start (pure functions).

A start is a team's first n games of the regular season and the second group stage, in order of date, without annulled
games. The sample begins in 2016-17: before that, the teams were split into several first groups, so the teams of a season
did not have the same opponents.

`g` = `games(tg)`: one row per team per game, with `won` and the ratings of `coach_pages.team_games`.
"""
import numpy as np
import pandas as pd

import clubs

FIRST_SEASON = 2016     # the first season with one group of all teams from the first round
FIRST = 3               # the shortest start the picker offers
MIN_LEFT = 8            # games a team needs after its start to count for later wins
MIN_TEAMS = 80          # team-seasons the longest start of the picker needs
MIN_SIMILAR = 5         # similar teams needed for a percentage and a range
CURVE_LAST = 20         # the longest start of the "how much lasts" curve
DRAWS = 1000            # bootstrap draws of its range


def games(tg):
    """The counted regular season and second group stage games of `tg`, in playing order."""
    g = clubs.counted(tg)
    return g[g['phase'].isin(['RS', 'TS'])].sort_values(['season', 'date', 'gamecode'], kind='stable')


def _results(rows):
    return ''.join('W' if won else 'L' for won in rows['won'])


def _so_far(values):
    """The mean after each game, 1 decimal. A game without a value is left out; None before the first value."""
    return [None if pd.isna(v) else round(float(v), 1) for v in values.expanding().mean()]


def season_file(g, season):
    """{season, teams: [{t, w, o, d}]}: results, and offensive and defensive rating after each game."""
    rows = g[g['season'] == season]
    return {'season': season, 'teams': [{'t': t, 'w': _results(r), 'o': _so_far(r['ortg']), 'd': _so_far(r['drtg'])}
                                        for t, r in rows.groupby('team')]}


def sample(g, finishes, done):
    """The team-seasons a start is compared with: [{s, t, r, f}], from the finished seasons `done` since FIRST_SEASON,
    without expelled clubs. finishes = {(season, team): finish of `clubs.season_rows`}."""
    old = g[(g['season'] >= FIRST_SEASON) & g['season'].isin(done)]
    return [{'s': int(s), 't': t, 'r': _results(r), 'f': finishes[s, t]}
            for (s, t), r in old.groupby(['season', 'team']) if finishes[s, t] != 'expelled']


def last_start(sample):
    """The largest n at which MIN_TEAMS team-seasons have MIN_LEFT games left; 0 with fewer team-seasons."""
    lengths = sorted((len(r['r']) for r in sample), reverse=True)
    return max(lengths[MIN_TEAMS - 1] - MIN_LEFT, 0) if len(lengths) >= MIN_TEAMS else 0


def _mean(values):
    values = values[~np.isnan(values)]
    return values.mean() if len(values) else np.nan


def _lasts(x, y, rng):
    """[share, low, high]: the slope of y on x and the middle 8 in 10 of its bootstrap draws; None without a spread in x."""
    keep = np.isfinite(x) & np.isfinite(y)
    x, y = x[keep], y[keep]
    if not len(x) or not np.ptp(x):
        return None

    def slopes(x, y):
        xc = x - x.mean(axis=-1, keepdims=True)
        return (xc * y).sum(axis=-1) / (xc ** 2).sum(axis=-1)
    draws = rng.integers(0, len(x), (DRAWS, len(x)))
    draws = draws[np.ptp(x[draws], axis=1) > 0]
    if not len(draws):
        return None
    lo, hi = np.percentile(slopes(x[draws], y[draws]), [10, 90])
    return [round(float(v), 3) + 0.0 for v in (slopes(x, y), lo, hi)]


def curve(g, sample):
    """How much of a start lasts: [{n, rec, net}] up to CURVE_LAST games, while every team-season of the sample has
    MIN_LEFT games left. rec and net = `_lasts` of win percentage over .500 and of net rating: the value over the rest of
    the season against the value after n games."""
    if not sample:
        return []
    by = dict(tuple(g.groupby(['season', 'team'])))
    teams = [by[r['s'], r['t']] for r in sample]
    values = {'rec': [t['won'].to_numpy(dtype=float) - .5 for t in teams],
              'net': [(t['ortg'] - t['drtg']).to_numpy(dtype=float) for t in teams]}
    rng = np.random.default_rng(0)
    out = []
    for n in range(1, min(CURVE_LAST, min(len(t) for t in teams) - MIN_LEFT) + 1):
        point = {k: _lasts(np.array([_mean(a[:n]) for a in v]), np.array([_mean(a[n:]) for a in v]), rng)
                 for k, v in values.items()}
        if all(point.values()):
            out.append({'n': n, **point})
    return out


def now(g, season):
    """{season, teams: [{t, r}]}: the results so far in the open season (`clubs.open_season`); None without one."""
    rows = g[g['season'] == season]
    if rows.empty:
        return None
    return {'season': season, 'teams': [{'t': t, 'r': _results(r)} for t, r in rows.groupby('team')]}
