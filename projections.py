"""Player projections: what to expect of a player in a season, from the three seasons before (pure functions).

Method: superpowers/specs/2026-12-23-projections-design.md. `table` = one row per player and season (`season_table`),
`avg` = `league_average(table)`, `born` = {player: 'YYYY-MM-DD'}. Seasons are start years. Values are per game, except
`impact`; a missing one is NaN. Nothing is rounded here.
"""
from datetime import date

import numpy as np
import pandas as pd

STATS = ['impact', 'min', 'pts', 'reb', 'ast', 'pir']
REST_STATS = STATS[1:]                  # impact has no rating by game, so no rest of the season
SIGNED = ('impact', 'pir')              # the others cannot be below 0
REGULAR_GAMES, REGULAR_MINUTES = 10, 10
WEIGHTS = (5, 4, 3)                     # of the seasons 1, 2 and 3 before, times the minutes played
SHRINK = 8                              # thousands of weighted minutes at which half of the form is believed
MIDDLE_AGE = 27.5                       # also the age of a player without a birth date
FEATURES = ['m', 'mr', 'dn', 'up']
FIRST_TEST = 2012                       # first season of the test and of the misses the ranges are built from
FIRST_RANGE_TEST = 2015                 # first season whose ranges are tested
RANGE_SHARE = 0.8
CUTS = (5, 10, 15, 20, 25)              # games after which the rest of a season is predicted, to choose k
REST_LEFT = 8                           # games that must be left at a cut
KS = range(1, 61)
# stat -> the change against last season that gets a reason, in proportion to the typical change of that stat (about
# two thirds of the median); a part of it is named from half that size
REASON_CHANGE = {'impact': 0.5, 'min': 1.2, 'pts': 0.8, 'reb': 0.2, 'ast': 0.15, 'pir': 1.0}


# ── Seasons ──────────────────────────────────────────────────────────────────

def season_table(pg, impact):
    """One row per season and player: games, total minutes, per-game stats and `impact` ({(season, player): value})."""
    t = pg.groupby(['season', 'player_id'], as_index=False).agg(
        gp=('gamecode', 'nunique'), tot=('minutes', 'sum'), min=('minutes', 'mean'), pts=('pts', 'mean'),
        reb=('reb', 'mean'), ast=('ast', 'mean'), pir=('pir', 'mean')).rename(columns={'player_id': 'player'})
    t['impact'] = [impact.get(k, np.nan) for k in zip(t['season'], t['player'])]
    return t


def regular(table):
    return (table['gp'] >= REGULAR_GAMES) & (table['min'] >= REGULAR_MINUTES)


def league_average(table):
    """{stat: {season: mean over the regulars}}; impact is weighted by minutes. No entry for a season without a value."""
    out = {stat: {} for stat in STATS}
    for season, g in table[regular(table)].groupby('season'):
        for stat in STATS:
            have = g[g[stat].notna()]
            if len(have):
                weights = have['tot'] if stat == 'impact' else None
                out[stat][int(season)] = float(np.average(have[stat], weights=weights))
    return out


def level(averages, year):
    """The league average of the latest season before `year` (`averages` = avg[stat]); None without one."""
    past = [s for s in averages if s < year]
    return averages[max(past)] if past else None


def age_on(born, year):
    """Age in years, with its fraction, on 1 October of `year`; None without a birth date."""
    return (date(year, 10, 1) - date.fromisoformat(born)).days / 365.25 if born else None


def whole_age(born, year):
    if not born:
        return None
    b = date.fromisoformat(born)
    return year - b.year - ((b.month, b.day) > (10, 1))


# ── What a projection is made of ─────────────────────────────────────────────

def form(table, avg, year, stat):
    """For the players with a regular season in the three before `year`, indexed by player: `m` = weighted mean of the
    stat above the league average, `den` = the sum of weights / 1000, `seasons` = how many it has, and of the latest
    regular season `ls`, `last` (as played; NaN without a value) and `last_rel` (above average)."""
    past = table[table['season'].between(year - 3, year - 1)]
    averages = past['season'].map(avg[stat])
    past = past.assign(rel=past[stat] - averages, reg=regular(past))
    last = past[past['reg']].sort_values('season').drop_duplicates('player', keep='last').set_index('player')
    have = past[past['rel'].notna() & past['player'].isin(last.index)]
    w = (year - have['season']).map(dict(zip((1, 2, 3), WEIGHTS))) * have['tot']
    by = have.assign(w=w, wx=w * have['rel']).groupby('player')
    out = pd.DataFrame({'m': by['wx'].sum() / by['w'].sum(), 'den': by['w'].sum() / 1000, 'seasons': by.size()})
    return out.assign(ls=last['season'], last=last[stat], last_rel=last['rel'])


def frame(table, avg, year, stat, born):
    """`form` with the features of the fit: `mr` = the form pulled towards average, `dn` and `up` = years below and above
    MIDDLE_AGE; and `age` (NaN without a birth date) and `missed` = seasons away just before `year`."""
    f = form(table, avg, year, stat)
    age = pd.Series([age_on(born.get(p), year) for p in f.index], index=f.index, dtype=float)
    from_middle = age.fillna(MIDDLE_AGE) - MIDDLE_AGE
    seen = table[table['season'] < year].groupby('player')['season'].max()
    return f.assign(mr=f['m'] * f['den'] / (f['den'] + SHRINK), dn=from_middle.clip(upper=0),
                    up=from_middle.clip(lower=0), age=age, missed=year - 1 - seen.reindex(f.index))


def targets(table, avg, stat, born, last):
    """The frames of every season up to `last`, of those who then were regulars: `season`, `player`, the features,
    `y` = the stat above that season's average, `actual` = the stat, `last` = the last regular season."""
    out = []
    for season in sorted(s for s in table['season'].unique() if s <= last):
        now = table[(table['season'] == season) & regular(table)].set_index('player')[stat].dropna()
        f = frame(table, avg, season, stat, born)
        f = f[f.index.isin(now.index)]
        if len(f):
            actual = now.reindex(f.index)
            out.append(f.assign(season=season, player=f.index, actual=actual, y=actual - avg[stat][season]))
    columns = FEATURES + ['season', 'player', 'y', 'actual', 'last']
    return pd.concat(out, ignore_index=True)[columns] if out else pd.DataFrame(columns=columns)


# ── Fit ──────────────────────────────────────────────────────────────────────

def _design(f):
    return np.column_stack([np.ones(len(f)), f[FEATURES].to_numpy(float)])


def fit_season(rows, year):
    """Least squares (intercept first) of `y` on the FEATURES over the target rows before `year`; None with too few."""
    past = rows[rows['season'] < year]
    if len(past) <= len(FEATURES):
        return None
    return np.linalg.lstsq(_design(past), past['y'].to_numpy(float), rcond=None)[0]


def predict(coefs, f, base, stat):
    """Projections of the rows of a frame; `base` = the league average they are added to."""
    p = _design(f) @ coefs + base
    return p if stat in SIGNED else np.maximum(p, 0)


def history(table, avg, born, stat, last):
    """The test: every season from FIRST_TEST to `last` projected from earlier ones only. Columns season, player, p,
    actual, last, miss."""
    rows = targets(table, avg, stat, born, last)
    out = []
    for season, g in rows[rows['season'] >= FIRST_TEST].groupby('season'):
        coefs, base = fit_season(rows, season), level(avg[stat], season)
        if coefs is not None:
            out.append(g[['season', 'player', 'actual', 'last']].assign(p=predict(coefs, g, base, stat)))
    columns = ['season', 'player', 'p', 'actual', 'last']
    out = pd.concat(out, ignore_index=True)[columns] if out else pd.DataFrame(columns=columns, dtype=float)
    return out.assign(miss=out['actual'] - out['p'])


# ── Ranges ───────────────────────────────────────────────────────────────────

def fit_range(p, miss):
    """The size of the misses grows with the number itself: (a, b, floor, q) with scale = max(a + b p, floor) and q the
    RANGE_SHARE quantile of |miss| / scale. None with fewer than two misses."""
    p, size = np.asarray(p, dtype=float), np.abs(np.asarray(miss, dtype=float))
    if len(p) < 2:
        return None
    x = np.column_stack([np.ones(len(p)), p])
    a, b = np.linalg.lstsq(x, size, rcond=None)[0]
    floor = size.mean() / 10
    return a, b, floor, float(np.quantile(size / np.maximum(a + b * p, floor), RANGE_SHARE))


def half_width(model, p):
    a, b, floor, q = model
    return q * np.maximum(a + b * p, floor)


def interval(model, p, stat):
    """(lower end, upper end) around the projections `p`; NaN without a model."""
    p = np.asarray(p, dtype=float)
    h = np.full(p.shape, np.nan) if model is None else half_width(model, p)
    low = p - h
    return (low if stat in SIGNED else np.maximum(low, 0)), p + h


def inside_share(rows):
    """Share of the rows from FIRST_RANGE_TEST on whose miss is inside the range built from the seasons before."""
    hits = []
    for season, g in rows[rows['season'] >= FIRST_RANGE_TEST].groupby('season'):
        past = rows[rows['season'] < season]
        model = fit_range(past['p'], past['miss'])
        if model is not None:
            hits.extend(np.abs(g['miss']) <= half_width(model, g['p']))
    return float(np.mean(hits)) if hits else None


def project(table, avg, born, stat, year, past):
    """The projections of `year`, indexed by player, from the seasons before it (`past` = `history` up to year - 1 or
    later): the frame's columns with exp, lo, hi, `level`, `age_effect` (what age adds), `change` against the last regular
    season and `usual` (the part of the change that the other seasons of the form bring). Empty without a fit."""
    coefs, base = fit_season(targets(table, avg, stat, born, year - 1), year), level(avg[stat], year)
    f = frame(table, avg, year, stat, born)
    if coefs is None or base is None:
        f = f.iloc[0:0]
        coefs, base = np.zeros(len(FEATURES) + 1), 0.0
    exp = predict(coefs, f, base, stat)
    earlier = past[past['season'] < year]
    lo, hi = interval(fit_range(earlier['p'], earlier['miss']), exp, stat)
    weight = coefs[1] + coefs[2] * f['den'] / (f['den'] + SHRINK)
    return f.assign(exp=exp, lo=lo, hi=hi, level=base, age_effect=coefs[3] * f['dn'] + coefs[4] * f['up'],
                    change=exp - base - f['last_rel'], usual=weight * (f['m'] - f['last_rel']))


# ── Rest of the season ───────────────────────────────────────────────────────

def blend(n, now, pre, k):
    """The rest of the season: the average after `n` games and the preseason projection, which counts like k games."""
    return (n * now + k * pre) / (n + k)


def best_k(n, now, pre, rest):
    """The k of KS with the smallest squared error."""
    n, now, pre, rest = (np.asarray(v, dtype=float) for v in (n, now, pre, rest))
    return min(KS, key=lambda k: float(np.sum((rest - blend(n, now, pre, k)) ** 2)))


def rest_history(pg, past, stat):
    """Cuts of the seasons in `past` (`history`): after `n` of CUTS games, with REST_LEFT or more to come, the average so
    far (`now`), the preseason projection (`pre`) and the average of the remaining games (`rest`). `pg` in playing order."""
    g = pg[['season', 'player_id', stat]].rename(columns={'player_id': 'player', stat: 'x'})
    g = g.merge(past[['season', 'player', 'p']].rename(columns={'p': 'pre'}), on=['season', 'player'])
    i = g.groupby(['season', 'player']).cumcount()
    out = []
    for n in CUTS:
        first = g[i < n].groupby(['season', 'player']).agg(now=('x', 'mean'), seen=('x', 'size'), pre=('pre', 'first'))
        after = g[i >= n].groupby(['season', 'player']).agg(rest=('x', 'mean'), left=('x', 'size'))
        both = first[first['seen'] == n].join(after[after['left'] >= REST_LEFT], how='inner')
        out.append(both.reset_index().assign(n=n))
    return pd.concat(out, ignore_index=True)[['season', 'player', 'n', 'now', 'pre', 'rest']]


def rest_test(cuts):
    """Each season's cuts predicted with a k learned from the earlier seasons: season, now, rest, p (the mix) and miss."""
    out = []
    for season, g in cuts.groupby('season'):
        past = cuts[cuts['season'] < season]
        if len(past):
            k = best_k(past['n'], past['now'], past['pre'], past['rest'])
            p = blend(g['n'], g['now'], g['pre'], k)
            out.append(g[['season', 'now', 'rest']].assign(p=p, miss=g['rest'] - p))
    columns = ['season', 'now', 'rest', 'p', 'miss']
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=columns, dtype=float)


# ── Reasons ──────────────────────────────────────────────────────────────────

def reasons(stat, change, age_effect, usual, age, missed, seasons):
    """At most two reasons for a projection of `stat` that differs from the last regular season, the largest first. The
    change has three parts: age, the other seasons of the form (`usual`), and the pull towards average, which is named
    once, after time away or else after one season. A part is named only when it points the way of the change."""
    if abs(change) < REASON_CHANGE[stat]:
        return []
    pull = change - age_effect - usual
    found = []
    if missed > 0:
        found.append((pull, ['back', int(missed)]))
    elif seasons == 1:
        found.append((pull, ['short']))
    if seasons > 1:
        found.append((usual, ['above' if usual < 0 else 'below']))
    if age is not None and age != MIDDLE_AGE and (age_effect < 0) == (age > MIDDLE_AGE):
        found.append((age_effect, ['age' if age > MIDDLE_AGE else 'young', int(age)]))
    found = [f for f in found if f[0] * change > 0 and abs(f[0]) >= REASON_CHANGE[stat] / 2]
    return [why for _, why in sorted(found, key=lambda f: -abs(f[0]))[:2]]
