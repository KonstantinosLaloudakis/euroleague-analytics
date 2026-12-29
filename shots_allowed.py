"""Opponents' shots with him on court (On/Off page): are the other team's shots different with a player on court?

Pure helpers (no file I/O); build_teammate_shots.py reads and writes.

teammate_shots.py seen from the other side, with its rules: the same matched shots (ten known players, no garbage time),
the same minimums and the same test of luck. A player's club is the defending one, so the shots are the opponents' in the
games he was on court in, and each opposing shooter is compared with himself. His own and his teammates' shots never
count. Measures: p = points scored, q = expected points (xPTS), rim = at the rim.
"""
import teammate_shots as ts

MEASURES = ('p', 'q', 'rim')
# published name, name in the totals, per how many shots
SHOWN = (('pts', 'p', ts.PER), ('q', 'q', ts.PER), ('rim', 'rim', 100))


def club_seasons(matched):
    """{code: {club: totals}} of one season, from teammate_shots.match(..., sides=True).

    totals: on and off = opponents' shots with him on court and without, g = games, w, and per measure [a, v]."""
    return ts.club_seasons(matched.assign(team=matched['opp'], five=matched['against']), measures=MEASURES)


def _halves(found, measure):
    """[r, players]: careers of the odd seasons against those of the even ones, for the players listed in both."""
    odd, even = (ts.careers([r for r in found if r[0] % 2 == rest], MEASURES) for rest in (1, 0))
    return ts.correlation([(ts.lift(odd[c], measure), ts.lift(even[c], measure)) for c in sorted(odd)
                           if c in even and ts.is_listed(odd[c]) and ts.is_listed(even[c])])


def _check(totals, seasons):
    """What About quotes, from the completed `seasons` only."""
    found = ts.rows(totals, seasons)
    sums = ts.careers(found, MEASURES)
    listed = [c for c in sorted(sums) if ts.is_listed(sums[c])]
    pairs = ts.season_pairs(found)[1]
    out = {'from': seasons[0] if seasons else None, 'to': seasons[-1] if seasons else None, 'listed': len(listed)}
    for name, m, per in SHOWN:
        marked = ts.marks(sums, listed, m)
        spread = ts.real_spread(sums, listed, m)
        out[name] = {'marked': len(marked), 'up': list(marked.values()).count(1),
                     'spread': None if spread is None else ts.shown(per * spread),
                     'season_r': ts.correlation([(ts.lift(a[3], m), ts.lift(b[3], m)) for a, b in pairs]),
                     'halves': _halves(found, m)}
    return out


def payload(totals, open_season=None):
    """shots_allowed.json. `totals` = {season: {code: {name, clubs: club_seasons(...)[code]}}}; `open_season` = the
    unfinished one, left out of `check`."""
    seasons = sorted(totals)
    sums = ts.careers(ts.rows(totals, seasons), MEASURES)
    listed = [c for c in sorted(sums) if ts.is_listed(sums[c])]
    marked = {name: ts.marks(sums, listed, m) for name, m, _ in SHOWN}
    names = {code: p['name'] for s in seasons for code, p in totals[s].items()}     # the latest season wins
    players = {}
    for code in listed:
        c = sums[code]
        entry = {'on': c['on'], 'off': c['off']}
        for name, m, per in SHOWN:
            entry[name] = [ts.shown(per * ts.lift(c, m)), ts.shown(per * ts.Z * ts.se(c, m))]
            if code in marked[name]:
                entry[name].append(1)
        players[code] = entry
    return {'season': seasons[-1] if seasons else None, 'listed': len(listed), 'min': ts.LISTED, 'players': players,
            'marked': {name: sorted(([c, names[c], side] for c, side in found.items()), key=lambda r: (r[1], r[0]))
                       for name, found in marked.items()},
            'check': _check(totals, [s for s in seasons if s != open_season])}
