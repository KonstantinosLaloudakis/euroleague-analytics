"""Ages of the players since 1991-92 and what the page How Players Age says about them (pure functions).

`pg` = player-games of all seasons and competitions: season, gamecode, date, team, opp, player_id, player_name, born
('YYYY-MM-DD' or None), comp (None, or the SuproLeague's), minutes, pts and the other figures. Age in averages, shares,
curves and best scorers is on 1 October of the season; in the lists it is exact, on the day of the game.
"""
from datetime import date

import numpy as np
import pandas as pd

from projections import age_on, whole_age
from season_config import FIRST_SEASON, season_label
from seasons import shown

AGES = range(20, 37)
PEAK = 27                       # the age the curves are measured against
SKILLS = ['pts', 'reb', 'ast', 'stl', 'blk', 'fg3a', 'fta']
SKILL_NAMES = {'pts': 'points', 'reb': 'rebounds', 'ast': 'assists', 'stl': 'steals', 'blk': 'blocks',
               'fg3a': 'threes tried', 'fta': 'free throws tried'}
MIN_MINUTES = 200               # in each of two seasons in a row, of the rows that have the statistic
MIN_GAMES = 10                  # for the best scorer at an age
TOLERANCE = {'min': 1, 'pts': 5, 'impact': 0.5}     # less than this against PEAK is still one of the best years
DRAWS = 1000
ERA_ENDS = (2003, 2014)         # last seasons of the first and the second of the three periods
TOP = 10
CONFIRMED = {'F105639', 'CBY'}  # born on 1 January by a second source too (Mitchell, Splitter); else it is a stand-in
MARKS = {'play': None, 'pts10': ('pts', 10), 'pts20': ('pts', 20), 'pts30': ('pts', 30), 'reb10': ('reb', 10),
         'ast10': ('ast', 10)}


def years_days(born, day):
    """(full years, days since the last birthday). Born on 29 February, the birthday in other years is 1 March."""
    years = day.year - born.year - ((day.month, day.day) < (born.month, born.day))
    try:
        birthday = born.replace(year=born.year + years)
    except ValueError:
        birthday = date(born.year + years, 3, 1)
    return years, (day - birthday).days


def _with_ages(rows):
    """`rows` (all with a birth date) with `o` = age with its fraction and `age` = whole age, on 1 October."""
    pairs = list(zip(rows['born'], rows['season'].astype(int)))
    found = {p: (age_on(*p), whole_age(*p)) for p in set(pairs)}
    return rows.assign(o=[found[p][0] for p in pairs], age=[found[p][1] for p in pairs])


def _on_court(pg):
    """The rows of averages and curves: minutes above 0."""
    return pg[pg['minutes'] > 0]


def _played(pg):
    """The rows of lists and best scorers: also those without minutes that have points."""
    return pg[(pg['minutes'] > 0) | (pg['minutes'].isna() & pg['pts'].notna())]


def unknown(pg):
    """The players without a birth date, who are left out: {'players', 'games'}."""
    rows = _played(pg)
    rows = rows[rows['born'].isna()]
    return {'players': int(rows['player_id'].nunique()), 'games': len(rows)}


# ── Seasons ──────────────────────────────────────────────────────────────────

def _average(rows):
    return round(float(np.average(rows['o'], weights=rows['minutes'])), 2)


def season_rows(pg, champions):
    """One row per season, oldest first: {s, avg, u24, mid, o30, n35, ch}. Average and shares (of the minutes, %) are
    weighted by minutes. champions = {season: [(club, comp or None), ...]}; ch = their average ages."""
    rows = _with_ages(_on_court(pg).dropna(subset=['born']))
    out = []
    for s, g in rows.groupby('season'):
        total = g['minutes'].sum()

        def share(who):
            return round(float(100 * g.loc[who, 'minutes'].sum() / total), 1)

        ch = []
        for club, comp in champions.get(int(s), []):
            mine = g[(g['team'] == club) & ((g['comp'] == comp) if comp else g['comp'].isna())]
            if len(mine):
                ch.append({'c': club, 'a': _average(mine), **({'comp': comp} if comp else {})})
        out.append({'s': int(s), 'avg': _average(g), 'u24': share(g['age'] <= 24),
                    'mid': share(g['age'].between(25, 29)), 'o30': share(g['age'] >= 30),
                    'n35': int(g.loc[g['age'] >= 35, 'player_id'].nunique()), 'ch': ch})
    return out


def constant_clubs(pg, first, last):
    """The clubs with games in every season from `first` to `last` that has any."""
    found = [set(g) for _, g in pg[pg['season'].between(first, last)].groupby('season')['team']]
    return sorted(set.intersection(*found)) if found else []


def club_average(pg, clubs):
    """{season: average age of these clubs' players together}."""
    rows = _on_court(pg[pg['team'].isin(clubs)]).dropna(subset=['born'])
    return {int(s): _average(g) for s, g in _with_ages(rows).groupby('season')}


def club_ages(pg, season):
    """{s, rows: [{t, a}]} of the season's clubs, youngest first."""
    rows = _with_ages(_on_court(pg[pg['season'] == season]).dropna(subset=['born']))
    ages = [{'t': t, 'a': _average(g)} for t, g in rows.groupby('team')]
    return {'s': int(season), 'rows': sorted(ages, key=lambda r: (r['a'], r['t']))}


# ── Curves ───────────────────────────────────────────────────────────────────

def no_impact():
    return pd.DataFrame({'season': pd.Series(dtype=int), 'code': pd.Series(dtype=str), 'impact': pd.Series(dtype=float)})


def player_seasons(pg, impact):
    """One row per player with a birth date and season: age, and per statistic its value and, as `{stat}_m`, the minutes
    of the rows that have it. min = minutes a game, a skill = the rate per minute in % of the league's rate that season,
    impact = from `impact` (season, code, impact)."""
    rows = _on_court(pg).rename(columns={'player_id': 'code'})
    key = ['season', 'code']
    mine = _with_ages(rows.dropna(subset=['born']))
    out = mine.groupby(key).agg(age=('age', 'first'), games=('minutes', 'size'), min_m=('minutes', 'sum'))
    out['min'] = out['min_m'] / out['games']
    for stat in SKILLS:
        has = rows[rows[stat].notna()].astype({stat: float})
        league = has.groupby('season')[[stat, 'minutes']].sum()
        rate = league[stat] / league['minutes']
        sums = has.groupby(key)[[stat, 'minutes']].sum().reindex(out.index)
        out[stat] = 100 * (sums[stat] / sums['minutes']) / rate.reindex(out.index.get_level_values('season')).values
        out[f'{stat}_m'] = sums['minutes']
    out = out.reset_index().merge(impact, how='left', on=key)
    return out.assign(impact_m=out['min_m'])


class NoPairs(ValueError):
    """No player has two seasons in a row at an age the curve needs."""


def curve(table, stat, years=None, need=AGES[:-1]):
    """{'n': pairs, 'v': [...], 'e': [...]} for the ages AGES: the changes of the same players from one season to the
    next, their weighted mean per age added up, 0 at PEAK. e = 1.96 standard deviations over draws of the players with
    replacement. years = (first, last): only pairs with both seasons inside. NoPairs when an age of `need` (the age in the
    first of the two seasons) has no pair; a step without pairs outside `need` counts as no change."""
    weight = f'{stat}_m'
    t = table[(table[weight] >= MIN_MINUTES) & table[stat].notna()]
    if years:
        t = t[t['season'].between(*years)]
    t = t[['season', 'code', 'age', stat, weight]].set_axis(['season', 'code', 'age', 'r', 'm'], axis=1)
    d = t.merge(t.assign(season=t['season'] - 1), on=['season', 'code'], suffixes=('', '_n'))
    d = d[d['age'].between(AGES[0], AGES[-1] - 1)]
    players, who = np.unique(d['code'].to_numpy(dtype=str), return_inverse=True)        # sorted
    step = (d['age'] - AGES[0]).to_numpy(dtype=int)
    w = (2 / (1 / d['m'] + 1 / d['m_n'])).to_numpy(dtype=float)
    weights, changes = np.zeros((2, len(players), len(AGES) - 1))
    np.add.at(weights, (who, step), w)
    np.add.at(changes, (who, step), w * (d['r_n'] - d['r']).to_numpy(dtype=float))
    gaps = [str(AGES[i]) for i in np.flatnonzero(weights.sum(0) == 0) if AGES[i] in need]
    if gaps:
        raise NoPairs(f"{stat}{f' {years[0]} to {years[1]}' if years else ''}: no player with two seasons in a row "
                         f"at age {', '.join(gaps)}")

    def added_up(counts):
        total = counts @ weights
        mean = np.divide(counts @ changes, total, out=np.zeros_like(total), where=total > 0)
        v = np.concatenate([np.zeros(mean.shape[:-1] + (1,)), mean.cumsum(-1)], axis=-1)
        return v - v[..., [PEAK - AGES[0]]]

    n = len(players)
    draws = np.random.default_rng(1).integers(0, n, (DRAWS, n))
    counts = np.array([np.bincount(x, minlength=n) for x in draws], dtype=float)
    return {'n': len(d), 'v': [round(float(x), 2) + 0.0 for x in added_up(np.ones(n))],
            'e': [round(float(x), 2) for x in 1.96 * added_up(counts).std(0)]}


def best_years(curves):
    """(first, last) age of the longest run around PEAK with every curve within TOLERANCE; None for PEAK alone."""
    ok = [all(curves[k]['v'][i] > -tol for k, tol in TOLERANCE.items()) for i in range(len(AGES))]
    lo = hi = PEAK - AGES[0]
    while lo > 0 and ok[lo - 1]:
        lo -= 1
    while hi < len(AGES) - 1 and ok[hi + 1]:
        hi += 1
    return (AGES[lo], AGES[hi]) if hi > lo else None


def _change(table, stat, years=None, need=AGES[:-1]):
    """The curve's {n, v, e} at 33, against 27."""
    c = curve(table, stat, years, need)
    at = 33 - AGES[0]
    return {'n': c['n'], 'v': c['v'][at], 'e': c['e'][at]}


def skill_changes(table):
    """[{k, v, e}] of the change from 27 to 33, the largest fall first."""
    out = []
    for k in SKILLS:
        c = _change(table, k)
        out.append({'k': k, 'v': c['v'], 'e': c['e']})
    return sorted(out, key=lambda r: r['v'])


def eras(first, last):
    """The three periods as (first, last) season, cut at the finished seasons there are."""
    starts = [first] + [end + 1 for end in ERA_ENDS]
    cut = [(max(a, first), min(b, last)) for a, b in zip(starts, list(ERA_ENDS) + [last])]
    return [(a, b) for a, b in cut if a <= b]


def era_changes(table, first, last):
    """[{from, to, n, v, e, min: {n, v, e}}]: the change from 27 to 33 in points per minute, and in minutes a game, in
    each period that has pairs of both at every age between."""
    out = []
    for a, b in eras(first, last):
        try:
            points, minutes = (_change(table, k, (a, b), range(PEAK, 33)) for k in ('pts', 'min'))
        except NoPairs:
            continue
        out.append({'from': a, 'to': b, **points, 'min': minutes})
    return out


def back(table, last):
    """{stay, gone}: mean points per minute, % of the league's, of the seasons with MIN_MINUTES up to before `last`, by
    whether the player had MIN_MINUTES again the season after, as the curves compare only those."""
    t = table[table['pts_m'] >= MIN_MINUTES]
    after = set(zip(t['season'] - 1, t['code']))
    t = t[t['season'] < last]
    stayed = np.array([key in after for key in zip(t['season'], t['code'])], dtype=bool)
    return {'stay': round(float(t.loc[stayed, 'pts'].mean()), 1), 'gone': round(float(t.loc[~stayed, 'pts'].mean()), 1)}


# ── Youngest and oldest ──────────────────────────────────────────────────────

def one_name(pg, careers):
    """`pg` with one name per player: the one Careers uses (`careers` = {code: name}); for a code Careers does not have,
    the one of his last game."""
    last = pg.sort_values(['date', 'gamecode'], kind='stable').drop_duplicates('player_id', keep='last')
    names = {**dict(zip(last['player_id'], last['player_name'])), **careers}
    return pg.assign(player_name=pg['player_id'].map(names))


def _list_row(r, stat):
    out = {'c': r.player_id, 'n': r.player_name, 't': r.team, 'o': r.opp, 's': int(r.season), 'g': int(r.gamecode),
           'dt': r.date, 'y': r.y, 'd': r.d}
    if stat:
        out['v'] = int(getattr(r, stat))
    if isinstance(r.comp, str):
        out['comp'] = r.comp
    return out


def mark_lists(pg):
    """{mark: {'young': rows, 'old': rows}}: the TOP players by their age at the first (young) or last (old) game with
    the mark. Ties: the earlier date, then the game code."""
    rows = _played(pg).dropna(subset=['born'])
    rows = rows[~rows['born'].str.endswith('-01-01') | rows['player_id'].isin(CONFIRMED)]
    rows = rows.sort_values(['date', 'gamecode'], kind='stable')
    out = {}
    for mark, need in MARKS.items():
        stat, least = need or (None, None)
        with_mark = rows[rows[stat] >= least] if stat else rows
        out[mark] = {}
        for end, keep, sign in (('young', 'first', 1), ('old', 'last', -1)):
            one = with_mark.drop_duplicates('player_id', keep=keep)
            ages = [years_days(date.fromisoformat(b), date.fromisoformat(d)) for b, d in zip(one['born'], one['date'])]
            one = one.assign(y=[a[0] for a in ages], d=[a[1] for a in ages])
            one = one.assign(_y=sign * one['y'], _d=sign * one['d']).sort_values(['_y', '_d', 'date', 'gamecode'])
            out[mark][end] = [_list_row(r, stat) for r in one.head(TOP).itertuples()]
    return out


def best_by_age(pg):
    """[{age, c, n, t, s, ppg, gp, comp?}]: at each age the season with the most points a game, at least MIN_GAMES. The
    club is the one of the player's last game that season."""
    rows = _with_ages(_played(pg).dropna(subset=['born'])).sort_values(['season', 'date', 'gamecode'], kind='stable')
    out = rows.groupby(['season', 'player_id']).agg(age=('age', 'first'), gp=('gamecode', 'size'), ppg=('pts', 'mean'))
    last = rows.drop_duplicates(['season', 'player_id'], keep='last').set_index(['season', 'player_id'])
    out = out.join(last[['player_name', 'team', 'comp']])
    out = out[(out['gp'] >= MIN_GAMES) & out['ppg'].notna()].reset_index()
    out = out.sort_values(['ppg', 'gp', 'season', 'player_id'], ascending=[False, False, True, True])
    out = out.drop_duplicates('age').sort_values('age')
    return [{'age': int(r.age), 'c': r.player_id, 'n': r.player_name, 't': r.team, 's': int(r.season),
             'ppg': float(shown(r.ppg)), 'gp': int(r.gp), **({'comp': r.comp} if isinstance(r.comp, str) else {})}
            for r in out.itertuples()]


# ── Findings ─────────────────────────────────────────────────────────────────

# the notes of the findings' pictures
BETTER_YEARS = ('The falls look steeper than they are: players who have just had a good year are more likely to get '
                'another season.')
BAND_CARD = f'{BETTER_YEARS} The band is the range that luck alone gives.'
CHANGE_CARD = f'± = the range that luck alone gives. {BETTER_YEARS}'


def _whole(v):
    return int(abs(v) + 0.5)


def _signed(v):
    return f"{'−' if v < 0 and _whole(v) else '+' if v > 0 and _whole(v) else ''}{_whole(v)}%"


def _joined(items, word='and'):
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} {word} {items[-1]}"


def _part(title, text, note=None, card=None):
    """`card` = the note of the finding's picture, where `note` is too long for two lines there or the picture needs
    words that the page says beside its chart."""
    return {'title': title, 'text': text, 'note': note, **({'card': card} if card else {})}


def _older(first, last, rows, clubs):
    a, b = shown(first['avg']), shown(last['avg'])
    text = (f"The average age went from {a} in {season_label(first['s'])} to {b} in {season_label(last['s'])}, "
            'weighted by minutes.')
    constant = [r for r in rows if 'ten' in r]
    rose = bool(constant) and shown(constant[-1]['ten']) > shown(constant[0]['ten'])
    if rose and b > a:
        text += (f' It is not a change of clubs: the {len(clubs)} clubs that played every season since '
                 f"{season_label(FIRST_SEASON)} went from {shown(constant[0]['ten'])} to {shown(constant[-1]['ten'])}.")
    return _part('An older league' if rose and b - a >= 1 else 'Average age', text)


def _shares(first, last):
    a, b, c, d = (shown(r[k]) for k in ('u24', 'o30') for r in (first, last))
    text = (f"Players up to 24 had {a}% of the minutes in {season_label(first['s'])} and {b}% in "
            f"{season_label(last['s'])}. Players of 30 and over went from {c}% to {d}%.")
    return _part('Fewer young players, more over 30' if b < a and d > c else 'Minutes by age', text)


def _peak(payload):
    v = payload['curves']['min']['v']

    def less(age, unit):
        x = shown(v[age - AGES[0]])
        return f"{abs(x)}{unit} {'more' if x > 0 else 'less'}"

    z = _whole(100 * (1 - payload['back']['gone'] / payload['back']['stay']))
    note = f'These changes compare only players with at least {MIN_MINUTES} minutes in two seasons in a row.'
    if payload['back']['gone'] < payload['back']['stay'] and z:
        note += (f' Players who did not reach {MIN_MINUTES} minutes again the next season scored {z}% less per minute '
                 'than those who did.')
    note += (' Players who have just had a good year are more likely to get another season, so the falls on this page '
             'look steeper than they are, above all in points: another way of counting gives smaller ones (see How it '
             'works).')
    best = payload['best']
    if best:
        text = ('At these ages a player loses less than a minute a game, 5% of his points per minute and half a point of impact '
                f"against age {PEAK}. At 31 he plays {less(31, ' minutes')} than at {PEAK}; at 35, {less(35, '')}.")
        return _part(f'The best years are about {best[0]} to {best[1]}', text, note, BAND_CARD)
    text = f"Against age {PEAK}, a player plays {less(31, ' minutes')} at 31 and {less(35, ' minutes')} at 35."
    return _part('How players change with age', text, note, BAND_CARD)


def _skills(skills):
    def clear(s):
        return abs(s['v']) > s['e']

    def name(s):
        return SKILL_NAMES[s['k']]

    first, second, last = skills[0], skills[1], skills[-1]
    if not (first['v'] < 0 and clear(first)):
        listed = ', '.join(f"{name(s)} {_signed(s['v'])}" for s in skills)
        text = f'From 27 to 33 the change per minute is: {listed}.'
        if not clear(max(skills, key=lambda s: abs(s['v']))):
            text += ' The largest of these changes is within the range that luck alone gives.'
        return _part('From 27 to 33', text, card=CHANGE_CARD)
    text = f"From 27 to 33 a player loses {_whole(first['v'])}% of his {name(first)}"
    unclear = [f'his {name(s)}' for s in (second, last) if not clear(s)]
    if clear(second):
        verb = '' if second['v'] < 0 else 'gains '
        text += f" and {verb}{_whole(second['v'])}% of his {name(second)}"
    text += ' per minute'
    if unclear:
        rest = f"no clear change in {_joined(unclear, 'or')}"
        text += f', but there is {rest}.' if clear(second) else f'. There is {rest}.'
    elif last['v'] < 0:
        text += f", but only {_whole(last['v'])}% of his {name(last)}."
    else:
        text += f", but gains {_whole(last['v'])}% in {name(last)}."
    return _part('What fades most', text, card=CHANGE_CARD)


def _moved(v):
    return f"{'rose' if v > 0 else 'fell'} by {_whole(v)}%" if _whole(v) else 'did not change'


def _seasons(period):
    return f"{season_label(period['from'])} to {season_label(period['to'])}"


def _moved_minutes(v):
    size = shown(abs(v))
    return f"{'rose' if v > 0 else 'fell'} by {size}" if size else 'did not change'


def _both(first, second):
    """'fell by 22% and by 19%': what two periods did, the verb once when they share it."""
    if first == second == 'did not change':
        return 'did not change in either'
    verb = first.split(' by ')[0]
    if second.startswith(verb + ' by '):
        second = second[len(verb) + 1:]
    return f'{first} and {second}'


def _clear_change(a, c):
    """Whether two periods differ by more than their two ranges together."""
    return abs(a['v'] - c['v']) > (a['e'] ** 2 + c['e'] ** 2) ** 0.5


def _eras(periods):
    """The first period against the last; None with fewer than two: there is nothing to compare."""
    if len(periods) < 2:
        return None
    a, c = periods[0], periods[-1]
    minutes, points = _clear_change(a['min'], c['min']), _clear_change(a, c)
    x, y = a['min']['v'], c['min']['v']
    said = _both(_moved(a['v']), _moved(c['v']))
    if minutes and not points and x < y < 0 and shown(-y):
        text = (f'From 27 to 33 a player lost {shown(-x)} minutes a game in the seasons {_seasons(a)}, and {shown(-y)} '
                f'in {_seasons(c)}. Points per minute {said}: the ranges are too wide to say whether that changed.')
        return _part('Older players keep more of their minutes', text, card=CHANGE_CARD)
    first, second = _moved_minutes(x), _moved_minutes(y)
    if first == second == 'did not change':
        lost = f'did not change in the seasons {_seasons(a)} or in {_seasons(c)}'
    else:
        verb = first.split(' by ')[0]
        if second.startswith(verb + ' by '):
            second = second[len(verb) + 1:]
        lost = f'{first} in the seasons {_seasons(a)}, and {second} in {_seasons(c)}'
    text = f'From 27 to 33, minutes a game {lost}. In the same two periods points per minute {said}.'
    if not (minutes or points):
        text += ' For both, the ranges are too wide to say whether either changed from one period to the other.'
    elif not (minutes and points):
        unclear = 'points per minute' if minutes else 'minutes a game'
        text += f' For {unclear}, the ranges are too wide to say whether it changed from one period to the other.'
    return _part('From 27 to 33, then and now', text, card=CHANGE_CARD)


def findings(payload):
    """{'lede', 'parts': {key: {'title', 'text', 'note'} and, where the picture needs its own note, 'card'}} from the
    finished seasons of the payload.

    When what a part's title says does not hold, a neutral title (and text, where the text says it too) takes its
    place."""
    rows = [r for r in payload['rows'] if r['s'] != payload['current']]
    first, last = rows[0], rows[-1]
    older_used_more = shown(last['o30']) > shown(first['o30'])
    if older_used_more:
        lede = (f"In {season_label(first['s'])} players of 30 and over had {shown(first['o30'])}% of the minutes. In "
                f"{season_label(last['s'])} they had {shown(last['o30'])}%.")
    else:
        lede = ('How old EuroLeague players are, when they peak, and who was the youngest and the oldest since '
                f"{season_label(payload['first'])}.")
    return {'lede': lede, 'parts': {
        'older': _older(first, last, rows, payload['ten']), 'shares': _shares(first, last), 'peak': _peak(payload),
        'skills': _skills(payload['skills']), 'eras': _eras(payload['eras'])}}
