"""Better shots for teammates (On/Off page): do a player's teammates get better shots with him on court than without?

Pure helpers (no file I/O); build_teammate_shots.py reads and writes. shots_allowed.py uses the same matching, totals and
tests for the opponents' shots.

A shot is a field goal of the shot file with its expected points (xPTS). It counts when both teams have five known
players on the play-by-play row it is, and it is not in garbage time.

For one player, club and season: the shots of his teammates (never his own) in the games where he was on court for at
least one of the club's counted shots. Each shooter is compared with himself (x~ and on~ = the value and "he was on
court" less the shooter's means): w = sum(on~^2), a = sum(on~ x~), the lift is a / w, and its variance comes from games
(one score sum(on~ e) a game, e = the residual). A career adds a, v and w over the club-seasons that have enough shots
with and without him. The same is done for being at the rim, being a three and points above expected.
"""
import numpy as np
import pandas as pd

import shot_quality
from lineup_utils import FGA_TYPES, parse_lineup, play_rows
from onoff import norm_name, player_code, resolve_codes

MIN_SHOTS = 150        # a club-season: teammate shots with him on court, and without
LISTED = 2000          # a career: the same
BAR = 3000             # `check`: how many marks stand with a higher minimum
PAIR = 300             # `check`: a club-season long enough to compare with another
PER = 50               # figures are per 50 teammate shots
Z = 1.96
MEASURES = ('q', 'rim', 'three', 'k')     # expected points, at the rim, a three, points above expected
KEYS = ['gc', 'num', 'code', 'action']


# ── Matching ─────────────────────────────────────────────────────────────────

def _season_names(lineups):
    """{name: code} of the season's play-by-play rows, for the names with one code."""
    events = lineups[['PLAYER', 'PLAYER_ID']].dropna().drop_duplicates()
    seen = {}
    for name, pid in events.itertuples(index=False):
        code = player_code(pid)
        if code:
            seen.setdefault(norm_name(name), set()).add(code)
    return {name: next(iter(codes)) for name, codes in seen.items() if len(codes) == 1}


def _court(lineups, box, fallback, wp):
    """One row per field goal of the play-by-play: the shooter's team, its five as codes, what is missing, whether it
    is in garbage time, and the defending club (opp) with its five (against).

    A name gets its code from the game's own play-by-play rows, else from the box score of that game and team, else from
    the season's play-by-play, else from `fallback` ({name: code})."""
    known = {norm_name(k): v for k, v in fallback.items()}
    known.update(_season_names(lineups))
    boxed = {}
    for gc, team, name, code in zip(box['gamecode'], box['team'], box['player_name'], box['player_id']):
        boxed.setdefault((int(gc), str(team).strip()), {})[norm_name(name)] = str(code).strip()
    columns = [c for c in lineups.columns if c.startswith('Lineup_')]
    out = []
    for gc, game in lineups.groupby('Gamecode', sort=True):
        mine = {c[len('Lineup_'):]: c for c in columns if game[c].notna().any()}
        if len(mine) != 2:
            continue
        game, garbage = play_rows(game, wp)
        events = game[['PLAYER_ID', 'PLAYER']].dropna()
        id_to_name = dict(zip(events['PLAYER_ID'], events['PLAYER']))
        fives = {team: [parse_lineup(v) for v in game[column]] for team, column in mine.items()}
        codes = {}
        for team in mine:
            names = {n for five in fives[team] if five for n in five}
            box_names = boxed.get((int(gc), team), {})
            codes[team] = resolve_codes(names, id_to_name,
                                        {n: box_names.get(norm_name(n)) or known.get(norm_name(n)) for n in names})
        kinds = game['PLAYTYPE'].astype(str).str.strip().to_numpy()
        shooting = game['CODETEAM'].astype(str).str.strip().to_numpy()
        numbers, shooters = game['NUMBEROFPLAY'].to_numpy(), game['PLAYER_ID'].to_numpy()
        for i in np.flatnonzero(np.isin(kinds, list(FGA_TYPES))):
            team, code = shooting[i], player_code(shooters[i])
            if team not in mine or code is None:
                continue
            other = next(t for t in mine if t != team)
            five, against = fives[team][i], fives[other][i]
            status, ids, theirs = 'no_lineup', None, None
            if five and against:
                ids = [codes[team].get(n) for n in five]
                theirs = [codes[other].get(n) for n in against]
                known_all = all(ids) and all(theirs) and len(set(ids)) == 5 and len(set(theirs)) == 5
                status = 'matched' if known_all else 'no_code'
            found = status == 'matched'
            out.append((int(gc), int(numbers[i]), kinds[i], code, team, tuple(sorted(ids)) if found else None, status,
                        bool(garbage[i]), other, tuple(sorted(theirs)) if found else None))
    return pd.DataFrame(out, columns=['gc', 'num', 'action', 'code', 'team', 'five', 'status', 'garbage', 'opp',
                                      'against'])


def match(shots, lineups, box, fallback, wp, sides=False):
    """(counted shots, counts) of one season.

    `shots` = the shot file with xpts and zone (Gamecode, NUM_ANOT, ID_ACTION, code); `lineups` = pbp_lineups;
    `box` = player_games; `wp` = the garbage-time win probability. counts: shots, how many have no play-by-play row, no
    two lineups of five, a name without a code, how many are matched to ten players, and of those how many are garbage
    time. `sides`: the counted shots also have opp (the defending club) and against (its five codes)."""
    shots = pd.DataFrame({'gc': shots['Gamecode'].astype(int), 'num': shots['NUM_ANOT'].astype(int),
                          'action': shots['ID_ACTION'].astype(str).str.strip(),
                          'code': shots['code'].astype(str).str.strip(),
                          'xpts': shots['xpts'], 'pts': shots['pts'], 'zone': shots['zone']})
    court = _court(lineups, box, fallback, wp).drop_duplicates(KEYS)
    if not sides:
        court = court.drop(columns=['opp', 'against'])
    joined = shots.merge(court, on=KEYS, how='left')
    status = joined['status'].fillna('no_row')
    count = {'shots': len(joined), **{s: int((status == s).sum()) for s in ('no_row', 'no_lineup', 'no_code', 'matched')}}
    matched = joined[status == 'matched']
    garbage = matched['garbage'].astype(bool)
    count['garbage'] = int(garbage.sum())
    return matched[~garbage].reset_index(drop=True), count


# ── A season's totals ────────────────────────────────────────────────────────

def _six(x):
    return round(float(x), 6) + 0.0


def club_seasons(shots, measures=MEASURES):
    """{code: {club: totals}} of one season's counted shots (gc, num, action, code, team, five, xpts, pts, zone).

    totals: on and off = teammate shots with him on court and without, g = games, w, and per measure of `measures`
    (MEASURES, or p = points) [a, v]."""
    out = {}
    for team, t in shots.sort_values(['team'] + KEYS).groupby('team', sort=True):
        players = sorted(set().union(*t['five']))
        place = {p: j for j, p in enumerate(players)}
        court = np.zeros((len(t), len(players)), dtype=bool)
        for i, five in enumerate(t['five']):
            court[i, [place[p] for p in five]] = True
        shooter, game = t['code'].to_numpy(), t['gc'].to_numpy()
        values = {'q': t['xpts'].to_numpy(dtype=float), 'rim': (t['zone'] == 'rim').to_numpy(dtype=float),
                  'three': (t['zone'] == 'three').to_numpy(dtype=float),
                  'k': (t['pts'] - t['xpts']).to_numpy(dtype=float), 'p': t['pts'].to_numpy(dtype=float)}
        for p, j in place.items():
            keep = np.isin(game, game[court[:, j]]) & (shooter != p)
            on = court[keep, j].astype(float)
            n, n_on = len(on), int(on.sum())
            if n_on < MIN_SHOTS or n - n_on < MIN_SHOTS:
                continue
            who = np.unique(shooter[keep], return_inverse=True)[1]
            games = np.unique(game[keep], return_inverse=True)[1]
            g = int(games.max()) + 1
            each = np.bincount(who)

            def within(v):
                return v - (np.bincount(who, v) / each)[who]

            x = within(on)
            w = float(x @ x)
            row = {'on': n_on, 'off': n - n_on, 'g': g, 'w': _six(w)}
            for key in measures:
                y = within(values[key][keep])
                a = float(x @ y)
                residual = y - (a / w if w > 1e-9 else 0.0) * x
                scores = np.bincount(games, x * residual)
                row[key] = [_six(a), _six((scores @ scores) * g / (g - 1) if g > 1 else 0.0)]
            out.setdefault(p, {})[team] = row
    return out


# ── Careers ──────────────────────────────────────────────────────────────────

def rows(totals, seasons):
    """(season, code, club, totals) of those seasons, in order."""
    return [(s, code, club, t) for s in seasons for code, p in sorted(totals[s].items())
            for club, t in sorted(p['clubs'].items())]


def careers(club_rows, measures=MEASURES):
    """{code: sums of on, off, w and each measure's a and v} over club-seasons."""
    out = {}
    for _, code, _, t in club_rows:
        c = out.setdefault(code, {'on': 0, 'off': 0, 'w': 0.0, **{m: [0.0, 0.0] for m in measures}})
        for key in ('on', 'off', 'w'):
            c[key] += t[key]
        for m in measures:
            c[m] = [c[m][0] + t[m][0], c[m][1] + t[m][1]]
    return out


def is_listed(c, least=None):
    least = LISTED if least is None else least
    return c['on'] >= least and c['off'] >= least and c['w'] > 1e-9


def lift(c, measure='q'):
    return c[measure][0] / c['w']


def se(c, measure='q'):
    return float(np.sqrt(c[measure][1])) / c['w']


def marks(sums, listed, measure='q'):
    """{code: 1 or -1} of the players of `listed` (keys of `sums` = careers) whom luck does not explain."""
    tested = [{'code': c, 'pts': lift(sums[c], measure), 'xpts': 0, 'var': se(sums[c], measure) ** 2} for c in listed]
    shot_quality.mark_beyond(tested)
    return {r['code']: 1 if r['pts'] > 0 else -1 for r in tested if r.get('beyond')}


def real_spread(sums, listed, measure='q'):
    """The spread between the listed players that luck does not explain (a lift per shot); None under two of them."""
    if len(listed) < 2:
        return None
    lifts = [lift(sums[c], measure) for c in listed]
    noise = np.mean([se(sums[c], measure) ** 2 for c in listed])
    return float(np.sqrt(max(0.0, np.var(lifts, ddof=1) - noise)))


def season_pairs(club_rows):
    """(the club-seasons of PAIR shots on each side, the pairs of a player's consecutive ones among them)."""
    long = [r for r in club_rows if r[3]['on'] >= PAIR and r[3]['off'] >= PAIR and r[3]['w'] > 1e-9]
    by_player = {}
    for r in long:
        by_player.setdefault((r[1], r[0]), []).append(r)
    return long, [(a, b) for a in long for b in by_player.get((a[1], a[0] + 1), [])]


def correlation(pairs):
    """[r, number of pairs]; r = None with under 3 pairs or nothing to tell apart."""
    x, y = (np.array(v, dtype=float) for v in (zip(*pairs) if pairs else ([], [])))
    if len(x) < 3 or np.ptp(x) < 1e-9 or np.ptp(y) < 1e-9:
        return [None, len(x)]
    return [round(float(np.corrcoef(x, y)[0, 1]), 2) + 0.0, len(x)]


def _mean(values, places=2):
    return round(float(np.mean(values)), places) + 0.0 if len(values) else None


def _check(totals, seasons):
    """What About quotes, from the completed `seasons` only."""
    found = rows(totals, seasons)
    sums = careers(found)
    listed = [c for c in sorted(sums) if is_listed(sums[c])]
    marked = marks(sums, listed)
    higher = [c for c in sorted(sums) if is_listed(sums[c], BAR)]
    spread = real_spread(sums, listed)
    if spread is not None:
        spread = round(PER * spread, 1)

    long, pairs = season_pairs(found)
    season_r = {'quality': correlation([(lift(a[3]), lift(b[3])) for a, b in pairs]),
                'new_club': correlation([(lift(a[3]), lift(b[3])) for a, b in pairs if a[2] != b[2]]),
                'making': correlation([(lift(a[3], 'k'), lift(b[3], 'k')) for a, b in pairs])}

    fade, every, players = [], [], set()
    for s in seasons:
        before = careers([r for r in found if r[0] < s])
        for _, code, _, t in (r for r in long if r[0] == s):
            c = before.get(code)
            if not c or not is_listed(c):
                continue
            now = lift(t)
            every.append(now > 0)
            if lift(c) > Z * se(c):
                fade.append((PER * lift(c), PER * now))
                players.add(code)
    return {'from': seasons[0] if seasons else None, 'to': seasons[-1] if seasons else None,
            'listed': len(listed), 'marked': len(marked), 'up': list(marked.values()).count(1),
            'bar': {'min': BAR, 'listed': len(higher), 'marked': len(marks(sums, higher))},
            'spread': spread, 'season_r': season_r,
            'fade': {'n': len(fade), 'players': len(players), 'then': _mean([a for a, _ in fade]),
                     'now': _mean([b for _, b in fade]), 'again': _mean([b > 0 for _, b in fade]),
                     'all_above': _mean(every)}}


def shown(x, places=1):
    return round(float(x), places) + 0.0


def payload(totals, open_season=None):
    """teammate_shots.json. `totals` = {season: {code: {name, clubs: club_seasons(...)[code]}}}; `open_season` = the
    unfinished one, left out of `check`."""
    seasons = sorted(totals)
    sums = careers(rows(totals, seasons))
    listed = [c for c in sorted(sums) if is_listed(sums[c])]
    marked = marks(sums, listed)
    names = {code: p['name'] for s in seasons for code, p in totals[s].items()}     # the latest season wins
    players = {}
    for code in listed:
        c = sums[code]
        rim, three = 100 * lift(c, 'rim'), 100 * lift(c, 'three')
        entry = {'d': shown(PER * lift(c)), 'r': shown(PER * Z * se(c)), 'on': c['on'], 'off': c['off'],
                 'rim': shown(rim, 2), 'three': shown(three, 2), 'mid': shown(-(rim + three), 2)}
        if code in marked:
            entry['beyond'] = True
        players[code] = entry
    return {'season': seasons[-1] if seasons else None, 'listed': len(listed), 'min': LISTED,
            'marked': sorted(([c, names[c], side] for c, side in marked.items()), key=lambda r: (r[1], r[0])),
            'check': _check(totals, [s for s in seasons if s != open_season]), 'players': players}
