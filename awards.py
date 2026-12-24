"""The numbers beside each award winner: the season's lists a winner is placed in, the titles and the check of the codes.

A list is a frame by player code: `v` the value (not rounded), `gp` games, `t` the club of the last of them, `ok` = counts
for a place. A place is 1 + the players with `ok` and a strictly higher value; a player without `ok` has a value only.
"""
from datetime import date

import pandas as pd

import awards_history

TOP = 5
RS_TROPHY = 2024        # since then the Top Scorer trophy is given after the regular season
ADULT = 18
REGULAR = ('RS', 'TS')
BEFORE_FF = ('RS', 'TS', 'PI', 'PO')

# award -> the lists its winner is placed in; `x` keys of details.json and names of its `lists`
LISTS = {'mvp': ('pir', 'impact'), 'first': ('pir', 'impact'), 'second': ('pir', 'impact'), 'defender': ('def',),
         'rising': ('young',), 'scorer': ('pts',), 'f4mvp': ('f4',)}
# list -> decimals shown
DECIMALS = {'pir': 1, 'young': 1, 'pts': 1, 'f4': 1, 'impact': 2, 'def': 2}


def _r(x, nd):
    return round(float(x), nd) + 0.0


# ── Lists ────────────────────────────────────────────────────────────────────

def half_most(games):
    """Half (rounded up) of the most games any club played in `games`."""
    most = games.groupby('team')['gamecode'].nunique().max()
    return 0 if most != most else int(most + 1) // 2


def averages(games, stat):
    """The players of `games` (rows of one season) with minutes: average `stat`, games, the club of the last one."""
    g = games[games['minutes'] > 0].sort_values(['date', 'gamecode'], kind='stable')
    by = g.groupby('player_id')
    return pd.DataFrame({'v': by[stat].mean(), 'gp': by.size(), 't': by['team'].last()})


def _with_minimum(games, stat):
    table = averages(games, stat)
    return table.assign(ok=table['gp'] >= half_most(games))


def season_lists(season, pg, born, impact):
    """{name: list} of the season. pg = its player-games; born = {code: 'YYYY-MM-DD'}, without any there is no `young`;
    impact = the rows of its impact file, or None without one (then there is no `impact` and no `def`)."""
    regular = pg[pg['phase'].isin(REGULAR)]
    pir = _with_minimum(regular, 'pir')
    scoring = ('RS',) if season >= RS_TROPHY else BEFORE_FF
    f4 = pg[pg['phase'] == 'FF']
    out = {'pir': pir}
    if born:
        # under 22 on 1 July before the season
        after = f'{date(season - 22, 7, 1):%Y-%m-%d}'
        young = pd.Series([born.get(c, '') > after for c in pir.index], index=pir.index, dtype=bool)
        out['young'] = pir.assign(ok=pir['ok'] & young)
    out['pts'] = _with_minimum(pg[pg['phase'].isin(scoring)], 'pts')
    out['f4'] = averages(f4, 'pir').assign(ok=True, pts=averages(f4, 'pts')['v'])
    if impact is not None:
        club = averages(pg, 'pir')['t']
        for name, stat in (('impact', 'rapm'), ('def', 'drapm')):
            out[name] = pd.DataFrame(
                {'v': [float(r[stat]) for r in impact], 'gp': [r['gp'] for r in impact],
                 't': [club.get(r['code']) for r in impact], 'ok': [bool(r['q']) for r in impact]},
                index=[r['code'] for r in impact])
    return out


def value(table, code, decimals=1):
    """[rounded value, place or None] of the player; None when the list does not have him."""
    if code not in table.index:
        return None
    v, ok = table.at[code, 'v'], table.at[code, 'ok']
    return [_r(v, decimals), int((table.loc[table['ok'], 'v'] > v).sum()) + 1 if ok else None]


def top_list(table, names, decimals):
    """{n: players with a place, top: the best five [{c, n, t, gp, v}]}; on a tie more games first, then the code."""
    ranked = sorted(table[table['ok']].itertuples(), key=lambda r: (-r.v, -r.gp, r.Index))
    return {'n': len(ranked), 'top': [{'c': r.Index, 'n': names.get(r.Index, r.Index), 't': r.t, 'gp': int(r.gp),
                                       'v': _r(r.v, decimals)} for r in ranked[:TOP]]}


def club_list(rows):
    """The same for the clubs by rating. rows = {club: its season row (clubs.season_rows)}."""
    ranked = sorted((t for t, r in rows.items() if r['rating'] is not None),
                    key=lambda t: (-rows[t]['rating'], -rows[t]['gp'], t))
    return {'n': len(ranked), 'top': [{'t': t, 'w': rows[t]['w'], 'l': rows[t]['l'], 'v': _r(rows[t]['rating'], 2)}
                                      for t in ranked[:TOP]]}


# ── Titles ───────────────────────────────────────────────────────────────────

def titles(pg, champions):
    """{player: [[season, club]]}: whose last game of the season was for its champion, and who played for it.
    champions = {season: club}, only of the seasons with a final."""
    out = {}
    for season in sorted(champions):
        club = champions[season]
        g = pg[pg['season'] == season].sort_values(['date', 'gamecode'], kind='stable')
        ended = g.groupby('player_id')['team'].last()
        played = set(g[(g['team'] == club) & (g['minutes'] > 0)]['player_id'])
        for code in sorted(played & set(ended[ended == club].index)):
            out.setdefault(code, []).append([season, club])
    return out


def early(players, born, first_season):
    """The players old enough to have played before `first_season`, 18 by the summer it began, sorted. One without a known
    birth date counts too."""
    before = f'{first_season - ADULT}-07-01'
    return sorted(c for c in players if born.get(c, '') < before)


# ── Winners ──────────────────────────────────────────────────────────────────

def winner_rows(winners):
    """[(season, award, name, code, club, source, confirmed)]: newest season first, then in the order of the awards."""
    return [(s, a, *w) for s in sorted(winners, reverse=True) for a in awards_history.AWARDS for w in winners[s].get(a, [])]


def check(rows, pg, codes):
    """Raises ValueError (`seasons` = where) for the winners whose code has no game for the listed club: players with
    minutes in `pg`, coaches in codes = {(season, gamecode): (home coach, away coach)}. Seasons without games in `pg` are
    not checked."""
    have = set(pg['season'])
    played = pg[pg['minutes'] > 0]
    players = set(zip(played['season'], played['player_id'], played['team']))
    games = pg[['season', 'gamecode', 'team', 'home']].drop_duplicates()
    coached = {(s, codes.get((s, gc), (None, None))[0 if home else 1], team)
               for s, gc, team, home in games.itertuples(index=False)}
    bad = [(s, a, name, code, club) for s, a, name, code, club, *_ in rows
           if code is not None and s in have and (s, code, club) not in (coached if a == 'coach' else players)]
    if bad:
        e = ValueError('no game for the club: ' + '; '.join(f'{s} {a} {name} ({code}, {club})' for s, a, name, code, club in bad))
        e.seasons = sorted({b[0] for b in bad})
        raise e
