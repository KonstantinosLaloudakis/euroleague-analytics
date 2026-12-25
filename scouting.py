"""Rules of the Scouting Report page (pure functions): which baskets came from a teammate's pass, the players' numbers,
which of them last after a change of club and what happened to minutes and points after earlier moves.

A basket is assisted when an AS of the same team follows it within ASSIST_ROWS rows of the same game, before another
basket. Where none does, an AS on the row just before it counts, when it is of the same team, by another player and not
already counted (the feed often wrote the assist first until 2015-16). Each assist counts once. Rows are taken in file
order (see pbp_order.py). An assist of free throws normally has no basket and counts for no one; an assist the feed puts
elsewhere is missed, so the share is slightly low.

Plays = field goals tried + FT_PLAY x free throws tried + turnovers. `used` and the rebound rates set his counts against
his team's totals of the same games times minutes / (team minutes / 5), so against the time he was on court.
"""
import numpy as np
import pandas as pd

import coach_pages

BASKETS = frozenset({'2FGM', '3FGM', 'LAYUPMD', 'DUNK'})
ASSIST_ROWS = 3
FT_PLAY = 0.44

MIN_MINUTES, MIN_BASKETS = 150, 20      # to be listed
# the bar of a lasting number, in both seasons of a pair; L_THREES more for the three-point percentage
L_GAMES, L_MINUTES, L_BASKETS, L_THREES = 12, 240, 40, 50
M_GAMES = 8             # games on each side of a move
STAY_GAMES = 18         # games of a player who stayed, to cut a season in two
REGULAR = 20            # minutes a game before a move: 'high' group, else 'low'
FIRST_CHECK = 2012      # ranges are checked from here on: the five seasons before it are the first to fit on
MIN_FIT = 10            # fewer movers than this make no fit
INSIDE = (0.70, 0.90)   # share of later movers inside a range that keeps its row
# the numbers of the lasting rows, in the order shown
LASTING = ('f3', 'reb36', 'ast36', 'asd', 'used', 'pts36', 'mpg', 'p3')
# the misses of these grow with the number, so their range widens with the root of the fitted value; the others' share
# inside by quarter is no better that way, so they keep one width
SCALED = ('ast36', 'reb36')
SCALE_FLOOR = 0.1       # the root is taken of this at least


def _text(column):
    return column.fillna('').astype(str).str.strip().to_numpy()


def links(pbp):
    """[(row of a basket, row of its assist or None)] for every basket with a player code, from one season's
    play-by-play (Gamecode, CODETEAM, PLAYER_ID, PLAYTYPE) in file order; rows are positions. The assist can be the
    scorer's own or carry no code (feed errors)."""
    game = pbp['Gamecode'].to_numpy()
    team, player, kind = (_text(pbp[c]) for c in ('CODETEAM', 'PLAYER_ID', 'PLAYTYPE'))

    def is_assist(j, i):
        return kind[j] == 'AS' and game[j] == game[i] and team[j] == team[i]

    out, used = [], set()
    for i, play in enumerate(kind):
        if play not in BASKETS or not player[i].removeprefix('P'):
            continue
        after = None
        for j in range(i + 1, min(i + 1 + ASSIST_ROWS, len(kind))):
            if game[j] != game[i] or kind[j] in BASKETS:
                break
            if is_assist(j, i):
                after = j
                used.add(j)
                break
        out.append((i, after))
    # only now is it known which assists the baskets before them have taken
    for n, (i, j) in enumerate(out):
        if j is None and i and is_assist(i - 1, i) and player[i - 1] != player[i] and i - 1 not in used:
            out[n] = (i, i - 1)
    return out


def assisted(pbp):
    """{player code: [assisted baskets, baskets]} by `links`; codes without the leading P."""
    player = _text(pbp['PLAYER_ID'])
    out = {}
    for i, j in links(pbp):
        row = out.setdefault(player[i].removeprefix('P'), [0, 0])
        row[0] += j is not None
        row[1] += 1
    return out


# ── Seasons ──────────────────────────────────────────────────────────────────

def _ratio(a, b):
    return a / b.where(b > 0)


def _with_team_totals(pg, totals):
    """`pg` with each game's totals of the player's team (`t_`) and of the opponent (`o_`), and `share` = his part of
    the game. The team totals are the official ones where `totals` (`team_totals.frame`) has them."""
    keys = ['season', 'gamecode', 'team']
    cols = coach_pages.BOX
    teams = pg.groupby(keys, as_index=False).agg(opp=('opp', 'first'), team_pts=('team_pts', 'first'),
                                                 team_min=('minutes', 'sum'), **{c: (c, 'sum') for c in cols})
    if totals is not None:
        teams = coach_pages.official(teams, totals)
    own = teams[keys + ['team_min'] + cols].rename(columns={c: 't_' + c for c in cols})
    other = teams[keys + cols].rename(columns={'team': 'opp', **{c: 'o_' + c for c in cols}})
    out = pg.merge(own, on=keys, how='left').merge(other, on=['season', 'gamecode', 'opp'], how='left')
    out['share'] = _ratio(out['minutes'], out['team_min'] / 5)
    return out


def _plays(t, prefix=''):
    return t[prefix + 'fg2a'] + t[prefix + 'fg3a'] + FT_PLAY * t[prefix + 'fta'] + t[prefix + 'tov']


def season_table(pg, roles, totals=None):
    """One row per season and player. `roles` = {season: {code: [assisted baskets, baskets]}}; `team` is the club of the
    latest game, `clubs` how many he played for, `min` the season's minutes, `made` the baskets of the box scores.
    Shares and rates are NaN where there is nothing to divide by."""
    g = _with_team_totals(pg.sort_values(['season', 'date', 'gamecode'], kind='stable'), totals)
    g['plays'] = _plays(g)
    g['t_plays'] = _plays(g, 't_') * g['share']
    g['oreb_of'] = (g['t_oreb'] + g['o_dreb']) * g['share']
    g['dreb_of'] = (g['t_dreb'] + g['o_oreb']) * g['share']
    sums = ['minutes', 'pts', 'reb', 'ast', 'tov', 'oreb', 'dreb', 'fg2m', 'fg2a', 'fg3m', 'fg3a', 'fta', 'plays',
            't_plays', 'oreb_of', 'dreb_of']
    keys = ['season', 'player_id']
    s = g.groupby(keys).agg(team=('team', 'last'), clubs=('team', 'nunique'), gp=('gamecode', 'nunique'),
                            **{c: (c, 'sum') for c in sums}).reset_index()
    fga, fgm = s['fg2a'] + s['fg3a'], s['fg2m'] + s['fg3m']
    found = [roles.get(y, {}).get(p) for y, p in zip(s['season'], s['player_id'])]
    return pd.DataFrame({
        'season': s['season'], 'player': s['player_id'], 'team': s['team'], 'clubs': s['clubs'], 'gp': s['gp'],
        'min': s['minutes'], 'made': fgm, 'fg3a': s['fg3a'], 'mpg': s['minutes'] / s['gp'], 'pts': s['pts'] / s['gp'],
        'f3': _ratio(s['fg3a'], fga), 'reb36': 36 * _ratio(s['reb'], s['minutes']),
        'ast36': 36 * _ratio(s['ast'], s['minutes']),
        'asd': [r[0] / r[1] if r and r[1] else np.nan for r in found],
        'used': _ratio(s['plays'], s['t_plays']), 'pts36': 36 * _ratio(s['pts'], s['minutes']),
        'p3': _ratio(s['fg3m'], s['fg3a']), 'efg': _ratio(s['fg2m'] + 1.5 * s['fg3m'], fga),
        'ftr': _ratio(s['fta'], fga), 'tov': _ratio(s['tov'], s['plays']),
        'oreb': _ratio(s['oreb'], s['oreb_of']), 'dreb': _ratio(s['dreb'], s['dreb_of'])})


def listed(table, season):
    """The players of `season` with MIN_MINUTES and MIN_BASKETS in it, or else in the season before: the row of the
    season used, with `s` = that season and `team` = the club of this season."""
    now = table[table['season'] == season]
    club = now.set_index('player')['team']
    rows = table[table['season'].isin([season - 1, season]) & table['player'].isin(club.index)
                 & (table['min'] >= MIN_MINUTES) & (table['made'] >= MIN_BASKETS)]
    rows = rows.sort_values(['player', 'season'], kind='stable').drop_duplicates('player', keep='last')
    return rows.assign(s=rows['season'], team=rows['player'].map(club)).reset_index(drop=True)


# ── What lasts ───────────────────────────────────────────────────────────────

def reaches_bar(table):
    """Rows of a season table with enough of a season to fit on."""
    return (table['gp'] >= L_GAMES) & (table['min'] >= L_MINUTES) & (table['made'] >= L_BASKETS)


def _pairs(table, last):
    """Each player's consecutive seasons up to `last` with one club in each: the columns of the first season end in _0,
    those of the second in _1; `season` = the second, `moved` = another club."""
    one = table[(table['clubs'] == 1) & (table['season'] <= last)]
    first = one.assign(season=one['season'] + 1)
    out = first.merge(one, on=['season', 'player'], suffixes=('_0', '_1'))
    return out.assign(moved=out['team_0'] != out['team_1'])


def movers(table, last):
    """The pairs of `_pairs` with the lasting bar reached in both seasons, players who stayed too (`moved` False)."""
    return _pairs(table[reaches_bar(table)], last)


def _width(fitted, scaled):
    """What a miss is measured in: 1, or for a scaled number the root of the fitted value."""
    return np.sqrt(np.maximum(fitted, SCALE_FLOOR)) if scaled else 1.0


def drawn(x, a, b, low, high, scaled):
    """(from, to): the range a season later for this season's `x` (numbers or arrays), before the page cuts it to the
    values that exist. scouting-core.js draws it the same way."""
    fitted = a + b * x
    width = _width(fitted, scaled)
    return fitted + low * width, fitted + high * width


def _fit(x, y, scaled):
    """(a, b, low, high): y = a + b x, and the 10th and 90th percentile of its misses, in `_width`."""
    b, a = np.polyfit(x, y, 1)
    fitted = a + b * x
    low, high = np.percentile((y - fitted) / _width(fitted, scaled), [10, 90])
    return a, b, low, high


def _both(pairs, k):
    """The pairs that have the number `k` in both seasons."""
    if k == 'p3':
        pairs = pairs[(pairs['fg3a_0'] >= L_THREES) & (pairs['fg3a_1'] >= L_THREES)]
    return pairs.dropna(subset=[f'{k}_0', f'{k}_1'])


def _match(pairs, k):
    """The correlation of the number `k` with itself a season later, None where there is none."""
    x, y = (pairs[c].to_numpy(float) for c in (f'{k}_0', f'{k}_1'))
    if len(x) < 2 or np.ptp(x) == 0 or np.ptp(y) == 0:
        return None
    return round(float(np.corrcoef(x, y)[0, 1]), 2) + 0.0


def _quarters(x, inside):
    """The share inside in each quarter of the movers by `x`, the number before the move, low to high."""
    part = np.searchsorted(np.quantile(x, [0.25, 0.5, 0.75]), x, side='right')        # on a cut: the higher one
    return [round(float(inside[part == q].mean()), 2) if (part == q).any() else None for q in range(4)]


def lasting(pairs):
    """[{k, a, b, lo, hi, n, inside, checked, quarters, r, stayed, scaled}] in the order of LASTING.

    Next season = a + b x this one, fitted on the `n` movers; `drawn` gives the range, and `scaled` (only on the rows
    that have it) says that it widens with the number. `inside` = the share of the `checked` movers of FIRST_CHECK and
    later inside the range fitted on earlier movers only, `quarters` the same by `_quarters`; a row outside INSIDE, or
    that cannot be checked, is left out. `r` = [movers, stayers] `_match`, `stayed` = the pairs of stayers."""
    mine = pairs['moved'].astype(bool)
    out = []
    for k in LASTING:
        m, stayers = _both(pairs[mine], k), _both(pairs[~mine], k)
        x, y, season = (m[c].to_numpy(float) for c in (f'{k}_0', f'{k}_1', 'season'))
        scaled = k in SCALED
        before, inside = [], []
        for year in np.unique(season[season >= FIRST_CHECK]):
            past, new = season < year, season == year
            if past.sum() < MIN_FIT or np.ptp(x[past]) == 0:
                continue
            low, high = drawn(x[new], *_fit(x[past], y[past], scaled), scaled)
            before += list(x[new])
            inside += list((y[new] >= low) & (y[new] <= high))
        if len(m) < MIN_FIT or not inside or np.ptp(x) == 0 or not INSIDE[0] <= np.mean(inside) <= INSIDE[1]:
            continue
        a, b, low, high = _fit(x, y, scaled)
        row = {'k': k, **{key: round(float(v), 3) + 0.0 for key, v in
                          (('a', a), ('b', b), ('lo', low), ('hi', high))},
               'n': len(m), 'inside': round(float(np.mean(inside)), 3), 'checked': len(inside),
               'quarters': _quarters(np.array(before), np.array(inside)),
               'r': [_match(m, k), _match(stayers, k)], 'stayed': len(stayers)}
        if scaled:
            row['scaled'] = True
        out.append(row)
    return out


# ── After a move ─────────────────────────────────────────────────────────────

def _during(pg, last):
    """(kind, minutes a game before, change of minutes, change of points) of every move and every cut in half within a
    season up to `last`."""
    pg = pg[pg['season'] <= last].sort_values(['season', 'player_id', 'date', 'gamecode'], kind='stable')
    for _, g in pg.groupby(['season', 'player_id'], sort=False):
        teams = g['team'].to_numpy()
        changes = np.flatnonzero(teams[1:] != teams[:-1]) + 1
        if len(changes) == 1:       # two clubs, every game for the first before every game for the second
            cut, kind = int(changes[0]), 'moved'
            if min(cut, len(teams) - cut) < M_GAMES:
                continue
        elif not len(changes) and len(teams) >= STAY_GAMES:
            cut, kind = len(teams) // 2, 'stayed'
        else:
            continue
        minutes, pts = g['minutes'].to_numpy(float), g['pts'].to_numpy(float)
        before = minutes[:cut].mean()
        yield kind, before, minutes[cut:].mean() - before, pts[cut:].mean() - pts[:cut].mean()


def _between(table, last):
    """The same from one season to the next, M_GAMES or more in both."""
    p = _pairs(table[table['gp'] >= M_GAMES], last)
    kinds = np.where(p['moved'], 'moved', 'stayed')
    return zip(kinds, p['mpg_0'], p['mpg_1'] - p['mpg_0'], p['pts_1'] - p['pts_0'])


def _spread(values):
    """[median, 10th percentile, 90th percentile]."""
    if not len(values):
        return [None] * 3
    return [round(float(v), 1) + 0.0 for v in np.percentile(values, [50, 10, 90])]


def after(pg, table, last):
    """[{when, group, kind, n, less, min, pts}]: the changes of minutes and points a game after earlier moves, beside
    those of players who stayed. `group` = minutes a game before (REGULAR or more: 'high'), `less` = how many scored
    less."""
    columns = ['kind', 'before', 'min', 'pts']
    found = {'during': pd.DataFrame(_during(pg, last), columns=columns),
             'between': pd.DataFrame(_between(table, last), columns=columns)}
    out = []
    for when, changes in found.items():
        group = np.where(changes['before'].to_numpy(float) >= REGULAR, 'high', 'low')
        for g in ('low', 'high'):
            for kind in ('moved', 'stayed'):
                rows = changes[(group == g) & (changes['kind'] == kind).to_numpy()]
                pts = rows['pts'].to_numpy(float)
                out.append({'when': when, 'group': g, 'kind': kind, 'n': len(rows),
                            # equal averages can differ by a floating-point crumb
                            'less': int((pts.round(9) < 0).sum()),
                            'min': _spread(rows['min'].to_numpy(float)), 'pts': _spread(pts)})
    return out
