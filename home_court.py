"""What playing at home is worth since 1991-92, the crowds, and what the page Home Court says about them (pure
functions).

`games` = one row a game of all seasons and competitions: season, comp (None, or the SuproLeague's), gamecode, date
('YYYY-MM-DD'), phase, home, away, hs, as, crowd (NaN = not known), arena, arena_code and abroad (the home club played in
another country, see `abroad`). The Final Four and the forfeited games count nowhere.
"""
from datetime import date

import numpy as np
import pandas as pd

from player_games import FORFEITS
from season_config import FIRST_BOX_SEASON, season_label
from seasons import shown
from transfer_clubs import team_name

NO_CROWDS = 2020                # played mostly without spectators
ABROAD_SINCE = 2023             # from this season on the entries of ABROAD without seasons hold
GROUP_STAGES = ('RS', 'TS')     # everybody at home and away; in the playoffs the better club has more home games
MIN_CLUB_GAMES = 80             # home games of a club in the list of clubs
MIN_HOME_CROWDS = 5             # known crowds of a club in a season before its own average means something
MIN_SEASON_CROWDS = 3           # of every club before the season being played is in the list of crowds
MIN_KNOWN = 80                  # % of a season's crowds, for the comparison with the club's usual crowd
GROUPS = [(0, 70), (70, 90), (90, 110), (110, 130), (130, None)]        # % of the club's average that season
USUAL = (90, 110)               # the group the others are compared with
AROUND = 4                      # seasons before NO_CROWDS, and as many after the season that follows it
LARGEST = 10

# The home games in another country: (club, seasons (None = from ABROAD_SINCE on), arena name or code, city, country).
# FIBA names no arena for most of its games; there the city it gives stands in for the arena.
# The league's and FIBA's own data say where these games were. Second sources:
#   the clubs in Spain in 1991-92: https://en.wikipedia.org/wiki/Polideportivo_Fernando_Mart%C3%ADn (and others)
#   Maccabi in Thessaloniki in 2003: https://maccabi.co.il/a-home-blowout-in-thessalonkii/
#   Vienna in 1999, for one of Red Star's games: https://cskabasket.com/en/game/2828/ (CSKA's page of the game of
#       11 November 1999 says Vienna)
# No second source found (searched 2026-12-31) for Budapest and Sarajevo in 1999, Thessaloniki and Pesaro in 1996 or
# Maccabi's game in Treviso in 2003.
ABROAD = [
    ('PAR', (1991,), 'Fuen la Brada', 'Fuenlabrada', 'Spain'),
    ('PAR', (1991,), 'Fuen la Brada ESP', 'Fuenlabrada', 'Spain'),
    ('CIB', (1991,), 'Puerto Real', 'Puerto Real', 'Spain'),
    ('CIB', (1991,), 'Puerto Real ESP', 'Puerto Real', 'Spain'),
    ('SPL', (1991,), 'La Coruña', 'A Coruña', 'Spain'),
    ('SPL', (1991,), 'La Coruña ESP', 'A Coruña', 'Spain'),
    ('SPL', (1996,), 'Pesaro', 'Pesaro', 'Italy'),
    ('PAR', (1996,), 'Thessaloniki', 'Thessaloniki', 'Greece'),
    ('RED', (1999,), 'Vienna', 'Vienna', 'Austria'),
    ('BUD', (1999,), 'Budapest', 'Budapest', 'Hungary'),
    ('BUD', (1999,), 'Sarajevo', 'Sarajevo', 'Bosnia and Herzegovina'),
    ('TEL', (2002,), 'PAOK SPORTS ARENA', 'Thessaloniki', 'Greece'),
    ('TEL', (2002,), 'PALAVERDE', 'Treviso', 'Italy'),
    ('TEL', None, 'ALEKSANDAR NIKOLIC HALL', 'Belgrade', 'Serbia'),
    ('TEL', None, 'BELGRADE ARENA', 'Belgrade', 'Serbia'),
    ('TEL', None, 'SPYROS KYPRIANOU ATHLETIC CENTER', 'Limassol', 'Cyprus'),
    ('HTA', None, 'ARENA 8888 SOFIA', 'Sofia', 'Bulgaria'),
    ('HTA', None, 'ARENA BOTEVGRAD', 'Botevgrad', 'Bulgaria'),
    ('DUB', None, 'ZETRA ARENA', 'Sarajevo', 'Bosnia and Herzegovina'),
    ('DUB', None, 'ARENA HUSEJIN SMAJLOVIC ZENICA', 'Zenica', 'Bosnia and Herzegovina'),
    ('IST', None, 'ARENA RIGA', 'Riga', 'Latvia'),
    ('IST', None, 'XIAOMI ARENA', 'Riga', 'Latvia'),
    ('IST', None, 'MORACA', 'Podgorica', 'Montenegro'),
    ('ULK', None, 'KALNAPILIO ARENA', 'Panevezys', 'Lithuania'),
    ('ULK', None, 'ZALGIRIO ARENA', 'Kaunas', 'Lithuania'),
    ('ULK', None, 'SAP GARDEN', 'Munich', 'Germany'),
    ('ULK', None, 'BMW PARK', 'Munich', 'Germany'),
    ('PAR', None, 'BMW PARK', 'Munich', 'Germany'),
]

# Slips in the league's arena data, by game: not abroad, and no proof that a club has played in that arena.
SLIPS = {
    (2003, 8): 'CSKA at home, listed in Istanbul',
    (2003, 31): 'CSKA at home, listed in Istanbul',
    (2003, 49): 'Roma at home, listed in Ljubljana',
    (2005, 60): 'Malaga at home, listed in the arena of Panathinaikos',
    (2005, 144): 'Panathinaikos at home, listed in the arena of Malaga',
    (2008, 37): 'Avellino at home, listed in Le Mans',
}

# Arenas somebody has checked: (club, arena name or code) where the club had not played before, in its own country.
AT_HOME = {
    ('BES', 'TURKCELL BASKETBALL DEVELOPMENT CENTER'),      # Zeytinburnu, Istanbul
    ('OLY', 'SUNEL ARENA'),                                 # Ano Liosia, Athens
    ('VIR', 'UNIPOL HALL'),                                 # Bologna
}


def _keys(games):
    return pd.Series(list(zip(games['season'], games['gamecode'])), index=games.index, dtype=object)


def _played(games):
    """Without the Final Four and the forfeits."""
    return games[(games['phase'] != 'FF') & ~_keys(games).isin(FORFEITS)]


def _edge_games(games):
    """The games of the home edge: group stages, without the games abroad."""
    games = _played(games)
    return games[games['phase'].isin(GROUP_STAGES) & ~games['abroad'].astype(bool)]


def _league(games):
    return games[games['comp'].isna()]


def _margin(games):
    return (games['hs'] - games['as']).to_numpy(dtype=float)


def _r(x, nd=3):
    """Rounded float, None for a missing value, never -0.0. 3 decimals: a sentence or the page rounds a nearly exact
    figure."""
    return None if x is None or not np.isfinite(x) else round(float(x), nd) + 0.0


def _mean_range(x, nd=3):
    """(mean, 1.96 standard errors)."""
    x = np.asarray(x, dtype=float)
    mean = x.mean() if len(x) else None
    width = 1.96 * x.std(ddof=1) / np.sqrt(len(x)) if len(x) > 1 else None
    return _r(mean, nd), _r(width, nd)


def _estimate(x):
    v, e = _mean_range(x)
    return {'v': v, 'e': e}


# ── Games abroad ─────────────────────────────────────────────────────────────

def _abroad_places(games):
    """(city, country) of each game in ABROAD, else None."""
    found = []
    for r in games[['season', 'gamecode', 'home', 'arena', 'arena_code']].itertuples(index=False):
        place = None
        if (r.season, r.gamecode) not in SLIPS:
            for club, years, arena, city, country in ABROAD:
                if (r.home == club and (r.season in years if years else r.season >= ABROAD_SINCE)
                        and arena in (r.arena, r.arena_code)):
                    place = city, country
                    break
        found.append(place)
    return found


def abroad(games):
    """Which games the home club played in another country."""
    return pd.Series([p is not None for p in _abroad_places(games)], index=games.index, dtype=bool)


def unlisted(games):
    """[(club, arena)] of the latest season in `games`: home games in an arena where the club had never played before and
    which is in neither ABROAD, SLIPS nor AT_HOME: somebody may have moved abroad. An arena is the same by its name or
    by its code, as both change over the years. The Final Four is nobody's home game."""
    games = games[games['comp'].isna() & games['arena'].notna() & ~_keys(games).isin(SLIPS)]
    season = games['season'].max()

    before, found = {}, set()
    new = games[(games['season'] == season) & (games['phase'] != 'FF') & ~abroad(games)]
    for r in new.itertuples(index=False):
        if r.home not in before:
            mine = games[(games['home'] == r.home) & (games['season'] < season)]
            before[r.home] = set(mine['arena']) | set(mine['arena_code'].dropna())
        here = {r.arena, r.arena_code}
        if not here & before[r.home] and not any((r.home, a) in AT_HOME for a in here):
            found.add((r.home, r.arena))
    return sorted(found)


# ── The home edge ────────────────────────────────────────────────────────────

def _home_edge(games):
    """{n, win, win_e, v, e}: home wins in %, and the average margin of the home club."""
    margin = _margin(games)
    win, win_e = _mean_range(100 * (margin > 0), 2)
    v, e = _mean_range(margin)
    return {'n': len(games), 'win': win, 'win_e': win_e, 'v': v, 'e': e}


def season_rows(games):
    """One row per season and competition, oldest first: {s, comp?, n, win, v, e, crowd, known}. crowd = the average of
    the known crowds (games abroad and playoffs included), None when fewer than half are known, except without
    spectators; known = % of the games with a crowd."""
    out = []
    for (season, comp), g in _played(games).groupby(['season', games['comp'].fillna('')]):
        edge = _home_edge(_edge_games(g))
        del edge['win_e']
        known = g['crowd'].notna().mean()
        enough = g['crowd'].notna().any() and (known >= 0.5 or season == NO_CROWDS)
        out.append({'s': int(season), **({'comp': comp} if comp else {}), **edge,
                    'crowd': int(round(g['crowd'].mean())) if enough else None, 'known': _r(100 * known, 1)})
    return out


def new_games(games, current):
    """The league's finished seasons with box scores, without the one without spectators: the games of the home edge."""
    games = _edge_games(_league(games))
    season = games['season']
    return games[(season >= FIRST_BOX_SEASON) & (season != current) & (season != NO_CROWDS)]


def spans(games, current):
    """{old, new, closed, around}: {from, to, n, win, win_e, v, e} of the league's finished seasons; a span without games
    is left out. `around` also has `blocks`: [[from, to]] of its seasons before NO_CROWDS and of those after, each only
    with games."""
    done = _edge_games(_league(games))
    done = done[done['season'] != current]
    blocks = [range(NO_CROWDS - AROUND, NO_CROWDS), range(NO_CROWDS + 2, NO_CROWDS + 2 + AROUND)]
    around = [s for block in blocks for s in block]
    found = {'old': done[done['season'] < FIRST_BOX_SEASON], 'new': new_games(games, current),
             'closed': done[done['season'] == NO_CROWDS], 'around': done[done['season'].isin(around)]}
    out = {k: {'from': int(g['season'].min()), 'to': int(g['season'].max()), **_home_edge(g)}
           for k, g in found.items() if len(g)}
    if 'around' in out:
        mine = [found['around']['season'][found['around']['season'].isin(block)] for block in blocks]
        out['around']['blocks'] = [[int(m.min()), int(m.max())] for m in mine if len(m)]
    return out


# ── The model ────────────────────────────────────────────────────────────────

def _solve(games, effects):
    """(values, covariance) of the columns of `effects`, fitted together with everything else by least squares:
    margin = strength of the home club that season - strength of the visitor + the season's home edge + the effects.

    All in one solution: strengths rated first, from the same games, would take over half of the effect of a club whose
    home games all have it. A season and competition is a season here. The covariance is NaN when no game is left to
    measure luck with."""
    names = list(effects)
    columns = [np.asarray(effects[k], dtype=float) for k in names]
    n = len(games)
    season = list(zip(games['season'], games['comp'].fillna('')))
    home = [(*s, c) for s, c in zip(season, games['home'])]
    away = [(*s, c) for s, c in zip(season, games['away'])]
    strength = {key: i for i, key in enumerate(sorted(set(home) | set(away)))}
    edge = {key: i for i, key in enumerate(sorted(set(season)))}
    first = len(strength) + len(edge)
    x = np.zeros((n, first + len(names)))
    row = np.arange(n)
    x[row, [strength[k] for k in home]] += 1
    x[row, [strength[k] for k in away]] -= 1
    x[row, [len(strength) + edge[k] for k in season]] = 1
    for i, column in enumerate(columns):
        x[:, first + i] = column
    y = _margin(games)
    # only differences of strengths count, so the matrix has no inverse: the pseudo-inverse leaves the effects as they are
    inverse = np.linalg.pinv(x.T @ x, rcond=1e-10, hermitian=True)
    b = inverse @ (x.T @ y)
    rest = y - x @ b
    free = n - len(strength) - len(names)       # a season's home edge costs what its strengths give back
    variance = rest @ rest / free if free > 0 else np.nan
    return b[first:], inverse[first:, first:] * variance


def _ranges(covariance):
    """The 95% range of each figure with this covariance."""
    return 1.96 * np.sqrt(np.maximum(np.diag(covariance), 0))


def fit(games, effects):
    """{name: (value, range)} of each column of `effects` (see `_solve`). Range = 95%, None when no game is left to
    measure luck with; (None, None) for an effect no game has."""
    values, covariance = _solve(games, effects)
    out = {}
    for (name, column), value, width in zip(effects.items(), values, _ranges(covariance)):
        if not np.asarray(column, dtype=float).any():
            out[name] = None, None
        else:
            out[name] = float(value), float(width) if np.isfinite(width) else None
    return out


# ── Crowds and clubs ─────────────────────────────────────────────────────────

def crowd_groups(games):
    """(double, groups) from finished seasons: the same club in front of more or fewer people than it usually has.

    double = {v, e}: the points that twice the usual crowd adds. groups = [{lo, hi, n, win, v, e}], lo and hi in % of the
    usual crowd (above lo, up to hi): home wins in %, and the edge against the usual group, which is 0 without a range.
    FIBA's seasons (before the box scores) and the SuproLeague are left out, although most of their crowds are known.
    So are seasons with fewer than MIN_KNOWN % of the crowds, the one without spectators and the one after it (limits on
    spectators)."""
    games = _played(_league(games))
    games = games[(games['season'] >= FIRST_BOX_SEASON) & ~games['season'].isin([NO_CROWDS, NO_CROWDS + 1])]
    known = games['crowd'].notna().groupby(games['season']).mean()
    games = _edge_games(games[games['season'].isin(known[known >= MIN_KNOWN / 100].index)])
    games = games[games['crowd'].notna()]
    club = games.groupby(['home', 'season'])['crowd']
    games = games.assign(usual=club.transform('mean'), times=club.transform('size'))
    games = games[games['times'] >= MIN_HOME_CROWDS].reset_index(drop=True)
    ratio = games['crowd'] / games['usual']
    inside = {(lo, hi): (ratio > lo / 100) & (ratio <= (np.inf if hi is None else hi / 100)) for lo, hi in GROUPS}
    found = fit(games, {'double': ratio - 1}) if len(games) else {'double': (None, None)}
    others = fit(games, {g: inside[g] for g in GROUPS if g != USUAL}) if len(games) else {}
    groups = []
    for g in GROUPS:
        v, e = (0.0, None) if g == USUAL else others.get(g, (None, None))
        win = 100 * (_margin(games[inside[g]]) > 0).mean() if inside[g].any() else None
        groups.append({'lo': g[0], 'hi': g[1], 'n': int(inside[g].sum()), 'win': _r(win, 2), 'v': _r(v), 'e': _r(e)})
    double = found['double']
    return {'v': _r(double[0]), 'e': _r(double[1])}, groups


def club_edges(games):
    """[{c, n, v, e}] of the clubs with MIN_CLUB_GAMES home games in the finished seasons of `games`: how many more
    points home is worth to each than to the league in its own seasons, all clubs in one fit. The league of a season is
    the mean of all its home games, a club that is not listed counting as 0; the seasons count as often as the club
    played at home in them. In alphabetical order, as an order by v would mostly rank luck."""
    games = _edge_games(_league(games))
    number = games['home'].value_counts()
    clubs = sorted(number[number >= MIN_CLUB_GAMES].index, key=lambda c: (team_name(c).casefold(), c))
    if not clubs:
        return []
    values, covariance = _solve(games, {c: games['home'] == c for c in clubs})
    season = games['season']
    league = pd.crosstab(season, games['home'], normalize='index').reindex(columns=clubs, fill_value=0)
    own = pd.crosstab(games['home'], season, normalize='index').reindex(index=clubs, columns=league.index)
    contrast = np.eye(len(clubs)) - own.to_numpy() @ league.to_numpy()      # each club minus the league of its seasons
    widths = _ranges(contrast @ covariance @ contrast.T)
    return [{'c': c, 'n': int(number[c]), 'v': _r(v), 'e': _r(e)}
            for c, v, e in zip(clubs, contrast @ values, widths)]


def club_crowds(games, current):
    """{s, rows: [{c, n, avg}]}, the largest average first: of the season being played once every club in it has
    MIN_SEASON_CROWDS known home crowds, else of the last finished season with at least half of its crowds known. None
    without such a season."""
    games = _played(_league(games))
    known = games[games['crowd'].notna()]
    now = games[games['season'] == current]
    clubs = set(now['home']) | set(now['away'])
    number = known[known['season'] == current]['home'].value_counts()
    if clubs and all(number.get(c, 0) >= MIN_SEASON_CROWDS for c in clubs):
        season = current
    else:
        share = games['crowd'].notna().groupby(games['season']).mean()
        finished = [s for s in share[share >= 0.5].index if s != current]
        if not finished:
            return None
        season = max(finished)
    found = known[known['season'] == season].groupby('home')['crowd'].agg(['size', 'mean'])
    rows = [{'c': c, 'n': int(r['size']), 'avg': int(round(r['mean']))} for c, r in found.iterrows()]
    return {'s': int(season), 'rows': sorted(rows, key=lambda r: (-r['avg'], r['c']))}


def largest(games):
    """The LARGEST clubs by their largest crowd, one game a club: [{c, o, s, g, dt, crowd, hs, as, comp?}]."""
    games = _played(games)
    games = games[games['crowd'].notna()].sort_values(['crowd', 'date', 'gamecode'], ascending=[False, True, True])
    out = []
    for r in games.drop_duplicates('home').head(LARGEST).to_dict('records'):
        out.append({'c': r['home'], 'o': r['away'], 's': int(r['season']), 'g': int(r['gamecode']), 'dt': r['date'],
                    'crowd': int(r['crowd']), 'hs': int(r['hs']), 'as': int(r['as']),
                    **({'comp': r['comp']} if isinstance(r['comp'], str) else {})})
    return out


# ── Games abroad, points and quarters ────────────────────────────────────────

def abroad_summary(games):
    """{v, e, n, w, rs, rows}: the games abroad of all seasons. v, e: what they change in the home edge, from the rs of
    them in group stages. rows: [{c, s, n, w, city, country}] by season, club and first game."""
    games = _played(games).sort_values(['season', 'date', 'gamecode'], kind='stable')
    group = games[games['phase'].isin(GROUP_STAGES)]
    v, e = fit(group, {'abroad': group['abroad']})['abroad']
    mine = games[games['abroad'].astype(bool)]
    places = _abroad_places(mine)
    mine = mine.assign(city=[p[0] for p in places], country=[p[1] for p in places], won=_margin(mine) > 0)
    found = mine.groupby(['season', 'home', 'city', 'country'], sort=False)['won'].agg(['size', 'sum'])
    rows = [{'c': club, 's': int(s), 'n': int(r['size']), 'w': int(r['sum']), 'city': city, 'country': country}
            for (s, club, city, country), r in found.iterrows()]
    return {'v': _r(v), 'e': _r(e), 'n': len(mine), 'w': int(mine['won'].sum()), 'rs': int(group['abroad'].sum()),
            'rows': sorted(rows, key=lambda r: (r['s'], team_name(r['c'])))}


def sources(box):
    """{two, three, ft, tov, pf: {v, e}, fg2: [home, road]}: home minus road in points from two-pointers, threes and free
    throws, in turnovers and in fouls a game, and both sides' two-point percentage. `box` = one row a team and game."""
    box = box.astype({c: float for c in ('fg2m', 'fg2a', 'fg3m', 'ftm', 'tov', 'pf')})
    sides = [box[box['home'].astype(bool) == home].set_index(['season', 'gamecode']) for home in (True, False)]
    both = sides[0].index.intersection(sides[1].index)
    home, road = (s.loc[both] for s in sides)
    out = {name: _estimate(points * (home[c] - road[c]))
           for name, c, points in [('two', 'fg2m', 2), ('three', 'fg3m', 3), ('ft', 'ftm', 1), ('tov', 'tov', 1),
                                   ('pf', 'pf', 1)]}
    out['fg2'] = [_r(100 * s['fg2m'].sum() / s['fg2a'].sum(), 1) if len(s) else None for s in (home, road)]
    return out


def quarters(info, games):
    """[{v, e}] for each of the four quarters: home minus road points in `games`, from the games of `info` (season,
    gamecode, h1-h4, a1-a4) that have them; [] when none has."""
    cells = [f'{side}{q}' for side in 'ha' for q in range(1, 5)]
    rows = games[['season', 'gamecode']].merge(info, on=['season', 'gamecode']).dropna(subset=cells)
    if rows.empty:
        return []
    return [_estimate(rows[f'h{q}'].astype(float) - rows[f'a{q}'].astype(float)) for q in range(1, 5)]


# ── Findings ─────────────────────────────────────────────────────────────────

def _part(title, text, note=None, card=None):
    """`card` = the note of the finding's picture, where `note` is too long for two lines there or the picture needs
    words that the page says beside its chart."""
    return {'title': title, 'text': text, 'note': note, **({'card': card} if card else {})}


LUCK = '± = how far luck could have moved the figure.'


def _whole(v):
    return int(abs(v) + 0.5)


def _one(v):
    """The size of a number with one decimal, as the page shows it."""
    return str(shown(abs(v)))


def _signed(v):
    return f"{'−' if v < 0 and _one(v) != '0.0' else ''}{_one(v)}"


def _above(x):
    return x['v'] is not None and x['e'] is not None and x['v'] - x['e'] > 0


def _within(x):
    return x['v'] is not None and x['e'] is not None and abs(x['v']) <= x['e']


def _day(text):
    d = date.fromisoformat(text)
    return f'{d.day} {d:%B %Y}'


def _steady_since(payload, new):
    """Whether the seasons of the span `new` show no change of their own: their trend (weighted least squares, the weights
    from the ranges) is within its 95% range, upwards or downwards."""
    rows = [r for r in payload['rows'] if 'comp' not in r and new['from'] <= r['s'] <= new['to']
            and r['s'] not in (payload['no_crowds'], payload['current']) and r['e']]
    if len(rows) < 2:
        return False
    x, v, e = (np.array([r[k] for r in rows], dtype=float) for k in ('s', 'v', 'e'))
    w = e ** -2
    x -= w @ x / w.sum()
    information = w @ x ** 2
    return bool(abs(w @ (x * v) / information) <= information ** -0.5)


def _worth(payload):
    new, old = payload['spans'].get('new'), payload['spans'].get('old')
    if not new:
        return None
    since = season_label(new['from'])
    typical = float(np.median([r['e'] for r in payload['rows']
                               if 'comp' not in r and r['s'] != payload['current'] and r['e'] is not None]
                              or [new['e']]))
    note = ('Counted are group stages and regular seasons, where clubs meet at home and away. Playoffs, the Final Four, '
            f"forfeited games and games abroad are left out, and so is {season_label(payload['no_crowds'])} from the "
            f"averages since {since}. Single seasons jump around by luck: a season's figure can be off by about "
            f'{_one(typical)} points.')
    card = ('The line through a dot shows how far luck could have moved the figure. Group stages and regular seasons '
            f"only; the average since {since} leaves out {season_label(payload['no_crowds'])}.")
    if not _above(new):
        return _part('Home and away', f"Since {since} home teams have won {_whole(new['win'])}% of their games. The "
                     f"difference in points, {_signed(new['v'])} a game, is within the range of luck.", note, card)
    text = (f"Since {since} home teams have won {_whole(new['win'])}% of their games, by {_one(new['v'])} points a game "
            'on average.')
    if old:
        text += f" In the 1990s it was {_one(old['v'])} points."
        if old['v'] - new['v'] > np.hypot(old['e'], new['e']):
            after = f', but since {since} it has stayed about the same' if _steady_since(payload, new) else ''
            text += f' That is a real fall{after}.'
    return _part(f"Home is worth about {_whole(new['v'])} points", text, note, card)


def _sources(payload):
    new, s = payload['spans'].get('new'), payload['sources']
    three = [s['two'], s['three'], s['ft']]
    if not new or any(x['v'] is None for x in three):
        return None
    two, threes, free = (x['v'] for x in three)
    period = f"Since {season_label(new['from'])}, without {season_label(payload['no_crowds'])}"
    note = 'Home teams outscore the visitors in every quarter.' if s['quarters'] and all(q['v'] > 0 for q in s['quarters']) else None
    if not all(_above(x) for x in three):
        return _part('Where the points come from', 'Points a game more than the visitors: two-pointers '
                     f'{_signed(two)}, threes {_signed(threes)}, free throws {_signed(free)}.', note, f'{period}. {LUCK}')
    text = (f"Of the {_one(new['v'])} points, about {_one(two)} come from two-pointers, {_one(threes)} from threes and "
            f'{_one(free)} from free throws.')
    if s['tov']['v'] < 0:
        text += f" Home teams also lose the ball {_one(s['tov']['v'])} times less a game."
    card = f"{period}, home teams score {_one(new['v'])} points a game more than the visitors. {LUCK}"
    return _part('Where the points come from', text, note, card)


def _verdict(closed, around):
    """What the fall in home wins and in points a game, from `around` to `closed`, carries: each is more than luck
    explains or not, or there is no fall in the figures as shown."""
    def beyond(key, range_key, show):
        a, b = closed[key], around[key]
        if show(b) <= show(a):
            return None
        return (closed[range_key] is not None and around[range_key] is not None
                and b - a > np.hypot(closed[range_key], around[range_key]))

    wins, points = beyond('win', 'win_e', _whole), beyond('v', 'e', shown)
    open_ = ', so that season does not settle whether crowds matter.'
    more = lambda x: 'more' if x else 'not more'
    if wins is None and points is None:
        return 'Neither home wins nor points fell' + open_
    if wins is None:
        return f'Home teams did not win less often. The fall in points is {more(points)} than luck explains' + open_
    if points is None:
        return (f"The fall in wins is {more(wins)} than luck explains, {'but' if wins else 'and'} points did not fall"
                + open_)
    if wins and points:
        return 'The falls in wins and in points are both more than luck explains.'
    if wins:
        return 'The fall in wins is more than luck explains, the fall in points is not' + open_
    if points:
        return 'The fall in points is more than luck explains, the fall in wins is not' + open_
    return 'Neither the fall in wins nor the fall in points is more than luck explains' + open_


def _closed(payload):
    closed, around = payload['spans'].get('closed'), payload['spans'].get('around')
    if not closed or not around:
        return None
    a, b = _whole(closed['win']), _whole(around['win'])
    start = f"In {season_label(closed['from'])} most games had no spectators. "
    if not _above(closed):
        return _part('A year without crowds', start + f'Home teams won {a}%, against {b}% in the seasons around it. The '
                     f"difference in points between home and away, {_signed(closed['v'])}, is within the range of luck. "
                     + _verdict(closed, around), card=LUCK)
    text = start + (f"Home teams won {'only ' if a < b else ''}{a}%, against {b}% in the seasons around it, but they "
                    f"were still {_one(closed['v'])} points better than away.")
    return _part('A year without crowds: home still counted', f'{text} {_verdict(closed, around)}', card=LUCK)


def _crowds(payload):
    double, groups = payload['double'], payload['groups']
    if double['v'] is None or double['e'] is None or any(groups[i]['win'] is None for i in (0, -1)):
        return None
    counted = (f'Counted are group-stage games since {season_label(FIRST_BOX_SEASON)} from seasons with at least '
               f"{MIN_KNOWN}% of the crowds known, without {season_label(payload['no_crowds'])} and "
               f"{season_label(payload['no_crowds'] + 1)}. ")
    small, big = groups[0]['win'], groups[-1]['win']
    fills = _whole(small) > _whole(big)     # as shown: 60.4 and 59.8 are both 60%
    text = (f"Home teams win {_whole(small)}% in front of their smallest crowds and {'only ' if fills else ''}"
            f"{_whole(big)}% in front of their largest{', because the best visitors fill the arena' if fills else ''}.")
    side = 'worse' if double['v'] < 0 else 'better'
    does = f"with twice its usual crowd a club does {_one(double['v'])} points {side}"
    period = (f"Since {season_label(FIRST_BOX_SEASON)}, without {season_label(payload['no_crowds'])} and "
              f"{season_label(payload['no_crowds'] + 1)}.")
    against = f'{period} Points a game against the usual crowd, allowing for the opponent. '
    if not _within(double):
        return _part('Crowds and the home edge', f'{text} After allowing for the opponent, {does}, more than luck '
                     'explains.', counted + 'A head count does not measure noise.', against + LUCK)
    nothing = ' nothing is left of that' if fills else ''       # only a gap in that direction can vanish
    text += (f' After allowing for the opponent{nothing}: {does}, and luck could have moved that figure by '
             f"{_one(double['e'])} points either way.")
    points = max(_whole(double['e']), 1)
    size = 'a point' if points == 1 else f'{points} points'
    return _part('Bigger crowds, no bigger edge', text, f'{counted}This is no proof that crowds change nothing: an effect '
                 f'of about {size} could hide in the range, and a head count does not measure noise.',
                 f'{against}± = luck. An effect of about {size} could still hide in the range.')


def _abroad(payload):
    a = payload['abroad']
    if not a['n'] or a['v'] is None or a['e'] is None:
        return None
    clubs = len({r['c'] for r in a['rows']})
    text = (f"{clubs} clubs played {a['n']} home games in another country, mostly because they could not play at home. They won "
            f"{a['w']}. Their edge was {_one(a['v'])} points {'smaller' if a['v'] < 0 else 'larger'} than at home")
    text += (f". Luck could have moved that by {_one(a['e'])} points, so it may well have been the same." if _within(a)
             else ', more than luck explains.')
    records = "the league's and FIBA's" if payload['first'] < FIRST_BOX_SEASON else "the league's"
    older = any(r['s'] < ABROAD_SINCE for r in a['rows'])
    unsure = 'for some of the older games we found no second source'
    edge = f"The edge comes from the group-stage games ({a['rs']} of the {a['n']})."
    order = f"Since {season_label(payload['first'])}, by the season of each club's first game abroad."
    return _part('Home games far from home', text,
                 f"{edge} Where they were played is from {records} records{'; ' + unsure if older else ''}.",
                 f'{order} {edge}' + (f' {unsure[0].upper()}{unsure[1:]}.' if older else ''))


def _sides(rows, out):
    """The clubs `out` by name, with whether home is worth more or less to them than to the league."""
    said = []
    for size, up in (('bigger', True), ('smaller', False)):
        names = [team_name(r['c']) for r in rows if r['c'] in out and (r['v'] > 0) == up]
        if names:
            listed = ' and '.join(filter(None, [', '.join(names[:-1]), names[-1]]))
            said.append(f"{listed} with a {size} {'one' if said else 'home edge'}")
    return ', '.join(said)


def _clubs(payload):
    rows = payload['clubs']
    if not rows:
        return None
    n = len(rows)
    out = {r['c'] for r in rows if r['e'] is not None and abs(r['v']) > r['e']}
    beyond = sum(r['c'] in out for r in rows)
    chance = _whole(0.05 * n)
    chance = 'one' if chance == 1 else chance
    start = f'Of {n} clubs with at least {MIN_CLUB_GAMES} home games, '
    further = 'further from the average than luck explains'
    if not out:
        text = f'{start}none is {further}.'
    elif beyond <= 3:
        count = 'only one is' if beyond == 1 else f'{beyond} are'
        text = f'{start}{count} {further}: {_sides(rows, out)}. With so many clubs, luck alone would give about {chance}.'
    else:
        text = f'{start}{beyond} are {further}; luck alone would give about {chance}.'
    card = f'In alphabetical order. Points a game that home is worth more or less to a club than to the league. {LUCK}'
    if beyond > 0.05 * n + 1:
        return _part('Home edge by club', text, 'In alphabetical order.', card)
    return _part('No fortress we can prove', text, 'In alphabetical order, because a ranking would mostly rank luck.',
                 card)


def _attendance(payload):
    rows = [r for r in payload['rows'] if 'comp' not in r and r['s'] != payload['current'] and r['crowd'] is not None]
    if not rows or not payload['largest']:
        return None
    first, last, top = rows[0], rows[-1], payload['largest'][0]
    text = (f"The average crowd went from {first['crowd']:,} in {season_label(first['s'])} to {last['crowd']:,} in "
            f"{season_label(last['s'])}. The largest was {top['crowd']:,}: {team_name(top['c'])} against "
            f"{team_name(top['o'])} on {_day(top['dt'])}.")
    reported = 'Crowds as reported by the clubs and the league; many before 2009 are estimates'
    unknown = 'Games with an unknown crowd are left out.'
    return _part('Crowds have grown' if last['crowd'] > first['crowd'] else 'Attendance', text,
                 f'{reported}, and some are above the arena’s listed capacity. {unknown}', f'{reported}. {unknown}')


def findings(payload):
    """{'lede', 'parts'}: the sentences of the page from the figures of its file. A part without its figures is None."""
    parts = {'worth': _worth(payload), 'sources': _sources(payload), 'closed': _closed(payload),
             'crowds': _crowds(payload), 'abroad': _abroad(payload), 'clubs': _clubs(payload),
             'attendance': _attendance(payload)}
    new = payload['spans'].get('new')
    lede = None
    if new and _above(new):
        lede = f"Playing at home is worth about {_whole(new['v'])} points a game in the EuroLeague."
        if parts['crowds'] and _within(payload['double']):
            lede += ' We found no sign that a bigger crowd makes it worth more.'
    elif new:
        lede = f"Since {season_label(new['from'])} home teams have won {_whole(new['win'])}% of their games in the EuroLeague."
    return {'lede': lede, 'parts': parts}
