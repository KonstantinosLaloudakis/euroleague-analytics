"""The scoring clock (Careers page): in which part of the game a player has scored, per minute on court.

Pure helpers (no file I/O); build_scoring_clock.py writes docs/data/scoring_clock.json with them.

A game counts when it has court times (rotation file) and play-by-play. Blocks are eight of five minutes and, ninth,
everything after the 40th minute. The league's rate of a season and block is all players' points over their minutes in
it; a player's league line weighs those rates by his own minutes. The only thing tested is the last five minutes
(block 8) against the rest of regulation, both over the league's: d = x8/e8 - xr/er, with a standard error from games.
"""
import numpy as np
import pandas as pd

import shot_quality
from pbp_order import in_play_order
from possessions import MAKE_POINTS

POINTS = {**MAKE_POINTS, 'FTM': 1}
BLOCKS = 9
REG = 8                       # regulation blocks; the last of them is the one tested
LAST = REG - 1
MIN_MINUTES = 2500            # listed: minutes on court and points in the games used
MIN_POINTS = 1000
SEASON_MINUTES = 500          # a season of `check`
SEASON_POINTS = 150
Z = 1.96


def blocks(iv):
    """Seconds on court in each block; `iv` = a rotation player's runs [start, end, pm]."""
    out = [0] * BLOCKS
    for start, end, *_ in iv:
        for b in range(BLOCKS):
            hi = (b + 1) * 300 if b < REG else end
            out[b] += max(0, min(end, hi) - max(start, b * 300))
    return out


def points(pbp):
    """{(gamecode, code): [points by block, the same without free throws]} of one season's play-by-play in file order.

    A basket's block comes from its MINUTE, kept inside its period; without one it is the end of the period."""
    df = in_play_order(pbp)
    kind = df['PLAYTYPE'].astype(str).str.strip()
    keep = kind.isin(POINTS) & df['PLAYER_ID'].notna() & df['PERIOD'].notna()
    df, kind = df[keep], kind[keep]
    period = pd.to_numeric(df['PERIOD']).astype(int).to_numpy()
    first, final = (period - 1) * 10 + 1, period * 10
    minute = pd.to_numeric(df['MINUTE'], errors='coerce').to_numpy(dtype=float)
    minute = np.clip(np.where(np.isnan(minute), final, minute), first, final)
    block = np.where(period <= 4, (minute - 1) // 5, REG).astype(int)
    code = df['PLAYER_ID'].astype(str).str.strip().str.removeprefix('P')
    out = {}
    for gc, c, t, b in zip(df['Gamecode'], code, kind, block):
        row = out.setdefault((int(gc), c), [[0] * BLOCKS, [0] * BLOCKS])
        row[0][b] += POINTS[t]
        if t != 'FTM':
            row[1][b] += POINTS[t]
    return out


def game(season, gc, rotation, scored):
    """One used game for `payload`: the rotation file's players with their seconds and points (`scored` = `points`)."""
    none = [[0] * BLOCKS, [0] * BLOCKS]
    players = []
    for p in rotation['players']:
        code = str(p['code'] or '').strip()
        if code:
            pts, field = scored.get((gc, code), none)
            players.append((code, p['name'], blocks(p['iv']), pts, field))
    return {'season': season, 'gc': gc, 'approx': bool(rotation['approx']), 'players': players}


def names(games):
    """{code: name in his latest game}."""
    out = {}
    for g in sorted(games, key=lambda g: (g['season'], g['gc'])):
        out.update({p[0]: p[1] for p in g['players']})
    return out


class _Rows:
    """Every player-game of the used games, as arrays, with what the league would have scored in his minutes."""

    def __init__(self, games):
        rows = sorted((g['season'], g['gc'], p[0], g['approx'], p[2], p[3], p[4])
                      for g in games for p in g['players'] if sum(p[2]) or sum(p[3]))
        self.season = np.array([r[0] for r in rows], dtype=int)
        self.gc = np.array([r[1] for r in rows], dtype=int)
        self.approx = np.array([r[3] for r in rows], dtype=bool)
        self.codes, self.who = np.unique(np.array([r[2] for r in rows], dtype=str), return_inverse=True)
        shape = (len(rows), BLOCKS)
        self.min = np.array([r[4] for r in rows], dtype=float).reshape(shape) / 60
        self.pts = np.array([r[5] for r in rows], dtype=float).reshape(shape)
        self.field = np.array([r[6] for r in rows], dtype=float).reshape(shape)
        self.exp, self.field_exp = np.zeros(shape), np.zeros(shape)
        for s in np.unique(self.season):
            i = self.season == s
            minutes = self.min[i].sum(0)
            for points_, exp in ((self.pts, self.exp), (self.field, self.field_exp)):
                rate = np.divide(points_[i].sum(0), minutes, out=np.zeros(BLOCKS), where=minutes > 0)
                exp[i] = self.min[i] * rate

    def sums(self, column, mask):
        """`column` (rows, or rows by block) summed per player over the rows of `mask`."""
        out = np.zeros((len(self.codes),) + column.shape[1:])
        np.add.at(out, self.who[mask], column[mask])
        return out

    def careers(self, mask, field=False):
        """Per player over the rows of `mask`: minutes and points of the games used, and the test: last and rest (his
        points over the league's in the last five and in the rest of regulation), d, se (nan where one is missing).
        `field` = the test on points without free throws; `pts` stays all points, the list rule's."""
        points_, exp = (self.field, self.field_exp) if field else (self.pts, self.exp)
        x8, e8 = points_[:, LAST], exp[:, LAST]
        xr, er = points_[:, :LAST].sum(1), exp[:, :LAST].sum(1)
        X8, E8, Xr, Er = (self.sums(c, mask) for c in (x8, e8, xr, er))
        nan = np.full(len(self.codes), np.nan)
        ok = (E8 > 0) & (Er > 0)
        last = np.divide(X8, E8, out=nan.copy(), where=ok)
        rest = np.divide(Xr, Er, out=nan.copy(), where=ok)
        w, has = self.who, ok[self.who] & mask
        err = np.zeros(len(w))
        err[has] = ((x8[has] - last[w[has]] * e8[has]) / E8[w[has]]
                    - (xr[has] - rest[w[has]] * er[has]) / Er[w[has]])
        se = np.where(ok, np.sqrt(self.sums(err ** 2, has)), np.nan)
        return {'min': self.sums(self.min.sum(1), mask), 'pts': self.sums(self.pts.sum(1), mask),
                'last': last, 'rest': rest, 'd': last - rest, 'se': se}


def _listed(c):
    # a hair of slack: minutes are sums of seconds over 60
    return (c['min'] >= MIN_MINUTES - 1e-6) & (c['pts'] >= MIN_POINTS)


def _marks(c, who):
    """{player index: 1 or -1} of the players of `who` whom luck does not explain."""
    rows = [{'i': i, 'pts': float(c['d'][i]), 'xpts': 0, 'var': float(c['se'][i] ** 2)}
            for i in who if np.isfinite(c['se'][i])]
    shot_quality.mark_beyond(rows)
    return {r['i']: 1 if r['pts'] > 0 else -1 for r in rows if r.get('beyond')}


def _kept(marks, rows, mask, listed):
    """How many of `marks` are also marked, the same way, when the test leaves the free throws out."""
    field = _marks(rows.careers(mask, field=True), listed)
    return [side for i, side in marks.items() if field.get(i) == side]


def _correlation(x, y):
    """r, None with under 3 pairs or nothing to tell apart."""
    x, y = np.array(x, dtype=float), np.array(y, dtype=float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    if len(x) < 3 or np.ptp(x) < 1e-9 or np.ptp(y) < 1e-9:
        return None
    return round(float(np.corrcoef(x, y)[0, 1]), 2) + 0.0


def _mean(values, places=2):
    return round(float(np.mean(values)), places) if len(values) else None


def _check(rows, box, open_season):
    """What About quotes, from completed seasons only."""
    done = rows.season != (-1 if open_season is None else open_season)
    career = rows.careers(done)
    listed = np.flatnonzero(_listed(career))
    seasons = sorted(int(s) for s in np.unique(rows.season[done]))
    one = {}                                    # season -> careers of that season alone
    big = {}                                    # season -> players with enough of it
    for s in seasons:
        c = one[s] = rows.careers(rows.season == s)
        big[s] = np.flatnonzero((c['min'] >= SEASON_MINUTES - 1e-6) & (c['pts'] >= SEASON_POINTS)
                                & np.isfinite(c['d']))
    pairs = [(one[s]['d'][i], one[s + 1]['d'][i]) for s in seasons if s + 1 in one
             for i in np.intersect1d(big[s], big[s + 1])]

    fade, every, players = [], [], set()
    for s in seasons[1:]:
        before = rows.careers(done & (rows.season < s))
        eligible = _listed(before) & np.isfinite(before['se'])
        for i in big[s]:
            if not eligible[i]:
                continue
            now = one[s]['d'][i]
            every.append(now > 0)
            if before['d'][i] > Z * before['se'][i]:
                fade.append((before['d'][i], now))
                players.add(i)

    role = {}
    mine = box if open_season is None else box[box['season'] != open_season]
    mine = mine.groupby('player_id')[['ast', 'reb', 'minutes']].sum()
    mine = mine.reindex(rows.codes[listed])
    for key in ('ast', 'reb'):
        per = (mine[key] / mine['minutes'].where(mine['minutes'] > 0)).to_numpy(dtype=float)
        role[key] = _correlation(career['d'][listed], per)

    minutes = rows.min[done].sum(0)
    league = {name: [round(float(40 * v[done].sum(0)[b] / minutes[b]), 1) if minutes[b] > 0 else None
                     for b in range(REG)]
              for name, v in (('all', rows.pts), ('field', rows.field))}
    marks = _marks(career, listed)
    kept = _kept(marks, rows, done, listed)
    return {'from': seasons[0] if seasons else None, 'to': seasons[-1] if seasons else None,
            'listed': int(len(listed)), 'marked': len(marks), 'kept': len(kept), 'kept_more': kept.count(1),
            'season_r': [_correlation([p[0] for p in pairs], [p[1] for p in pairs]), len(pairs)],
            'fade': {'n': len(fade), 'players': len(players), 'then': _mean([a for a, _ in fade]),
                     'now': _mean([b for _, b in fade]), 'again': _mean([b > 0 for _, b in fade]),
                     'all_above': _mean(every)},
            'role': role, 'league': league}


def _per40(expected, minutes):
    return [round(float(40 * e / m), 1) if m > 0 else None for e, m in zip(expected[:REG], minutes[:REG])]


def payload(games, box, open_season=None):
    """scoring_clock.json. `games` = `game` results; `box` = box score rows of all seasons (season, gamecode,
    player_id, ast, reb, minutes); `open_season` = the unfinished one, left out of `check`."""
    rows = _Rows(games)
    box = box.assign(player_id=box['player_id'].astype(str).str.strip())
    used = np.ones(len(rows.season), dtype=bool)
    career = rows.careers(used)
    listed = np.flatnonzero(_listed(career))
    marks = _marks(career, listed)
    totals = {k: rows.sums(getattr(rows, k), used) for k in ('min', 'pts', 'field', 'exp', 'field_exp')}

    codes = set(rows.codes[listed])
    seen = {c: set() for c in codes}
    early = set()
    for i, c in enumerate(rows.codes[rows.who]):
        if c in seen:
            seen[c].add((int(rows.season[i]), int(rows.gc[i])))
            if rows.approx[i]:
                early.add(c)
    boxed = box[box['player_id'].isin(codes) & (box['minutes'] > 0)]
    out_games = {c: len(set(zip(g['season'].astype(int), g['gamecode'].astype(int))) - seen[c])
                 for c, g in boxed.groupby('player_id')}

    name = names(games)
    players = {}
    for i in listed:
        code = str(rows.codes[i])
        m, l = totals['min'][i], _per40(totals['exp'][i], totals['min'][i])
        entry = {'g': len(seen[code]), 'out': out_games.get(code, 0)}
        if code in early:
            entry['early'] = True
        entry.update({'m': [round(float(v), 1) for v in m], 'p': [int(v) for v in totals['pts'][i]],
                      'f': [int(v) for v in totals['field'][i]], 'l': l,
                      'lf': _per40(totals['field_exp'][i], m), 'last': None})
        if np.isfinite(career['se'][i]):
            league = 40 * totals['exp'][i][LAST] / m[LAST]
            entry['last'] = [round(float(40 * totals['pts'][i][LAST] / m[LAST]), 1),
                             round(float(career['rest'][i] * league), 1),
                             round(float(Z * career['se'][i] * league), 1)]
        if i in marks:
            entry['beyond'] = True
        players[code] = entry
    marked = sorted(([str(rows.codes[i]), name[str(rows.codes[i])], side] for i, side in marks.items()),
                    key=lambda r: (r[1], r[0]))
    return {'season': int(rows.season.max()) if len(rows.season) else None, 'listed': int(len(listed)),
            'marked': marked, 'kept': len(_kept(marks, rows, used, listed)),
            'check': _check(rows, box, open_season), 'players': players}
