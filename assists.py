"""Where assists land (Playmaking page): the spot of every assisted basket and what that spot is worth.

Pure helpers (no file I/O); build_assists.py writes docs/data/assists/ with them and describes the files.

Which assist belongs to which basket is `scouting.links`, as on the Scouting Report. A spot is a zone of Shot Quality,
with the threes split into corner and above the break; its worth is the shot's expected points (xPTS). A basket whose
shot row is missing counts as a basket and an assist but has no zone and no worth.
"""
from collections import Counter

import numpy as np

import scouting

ZONES = ['rim', 'corner', 'above', 'mid']
UNKNOWN = len(ZONES)        # the fifth place of a zone list: no shot row
MIN_AST = 60                # matched assists in a season to be listed
FLOOR = 20                  # the lowest bar of a season being played
SEASON_GAMES = 38           # games of a club that MIN_AST stands for


def zone_of(zone, sector):
    """The zone of a prepared shot (`shot_quality.prepare`)."""
    return sector if zone == 'three' else zone


def min_assists(games, open_):
    """The listing bar; `games` = the most games by a team so far, used while the season is being played."""
    if not open_:
        return MIN_AST
    return min(MIN_AST, max(FLOOR, round(MIN_AST * games / SEASON_GAMES)))


def _mean(total, n):
    return round(total / n, 3) if n else None


class _Zones:
    """Baskets by zone, and the sum of expected points of those with a zone."""

    def __init__(self):
        self.n = [0] * (UNKNOWN + 1)
        self.xpts = [0.0] * len(ZONES)

    def add(self, spot):
        """`spot` = (zone, xPTS), None without a shot row."""
        if spot is None:
            self.n[UNKNOWN] += 1
            return
        z = ZONES.index(spot[0])
        self.n[z] += 1
        self.xpts[z] += spot[1]

    def exp(self):
        return _mean(sum(self.xpts), sum(self.n[:UNKNOWN]))


def season_file(season, pbp, spots, open_):
    """{S}.json from one season's play-by-play (Gamecode, NUMBEROFPLAY, CODETEAM, PLAYER_ID, PLAYER, PLAYTYPE, each
    game's rows in file order) and `spots` = {(gamecode, NUMBEROFPLAY, player code): (zone, xPTS)} of its made shots."""
    # a game fetched again moves to the end of the file, so the games are put in order first
    pbp = pbp.sort_values('Gamecode', kind='stable')
    game = pbp['Gamecode'].to_numpy()
    ids = pbp['NUMBEROFPLAY'].to_numpy()
    team, player, kind, name = (pbp[c].fillna('').astype(str).str.strip().to_numpy()
                                for c in ('CODETEAM', 'PLAYER_ID', 'PLAYTYPE', 'PLAYER'))
    code = [p.removeprefix('P') for p in player]

    played = {}                                     # (team, code): games he appears in
    team_games = {}
    for gc, t, p in zip(game, team, code):
        if t:
            team_games.setdefault(t, set()).add(gc)
            if p:
                played.setdefault((t, p), set()).add(gc)

    assisted, baskets, unassisted = _Zones(), _Zones(), _Zones()
    pairs, clubs, players, names = {}, {}, {}, {}
    threes = Counter()
    for i, j in scouting.links(pbp):
        spot = spots.get((int(game[i]), int(ids[i]), code[i]))
        baskets.add(spot)
        if j is None:
            unassisted.add(spot)
            continue
        passer, scorer, t = code[j], code[i], team[i]
        if not passer or passer == scorer or not t:        # no known passer
            continue
        assisted.add(spot)
        pair = (t, passer, scorer)
        pairs.setdefault(pair, _Zones()).add(spot)
        threes[pair] += kind[i] == '3FGM'
        clubs.setdefault(t, _Zones()).add(spot)
        mine = players.setdefault(passer, {'t': {}, 'zones': _Zones()})
        mine['t'][t] = None                                # his clubs in the order met
        mine['zones'].add(spot)
        names[passer], names[scorer] = name[j], name[i]

    teams = {}
    for t in sorted(clubs):
        rows = sorted(([p, s, *z.n, int(threes[t, p, s])] for (club, p, s), z in pairs.items() if club == t),
                      key=lambda r: (-sum(r[2:7]), r[0], r[1]))
        codes = sorted({c for r in rows for c in r[:2]})
        teams[t] = {'players': {c: len(played[t, c]) for c in codes}, 'pairs': rows, 'zones': clubs[t].n,
                    'exp': clubs[t].exp()}
    bar = min_assists(max(map(len, team_games.values()), default=0), open_)
    return {
        'season': season, 'min': bar,
        'league': {'assisted': assisted.n, 'baskets': baskets.n,
                   'worth': [_mean(x, n) for x, n in zip(assisted.xpts, assisted.n)],
                   'exp': assisted.exp(), 'unassisted': unassisted.exp()},
        'names': dict(sorted(names.items())),
        'teams': teams,
        'players': {p: {'t': list(v['t']), 'zones': v['zones'].n, 'exp': v['zones'].exp()}
                    for p, v in sorted(players.items()) if sum(v['zones'].n) >= bar},
    }


# ── Across seasons ───────────────────────────────────────────────────────────

def _correlation(pairs):
    """[r, pairs]; r is None with under 3 pairs or nothing to tell apart."""
    n = len(pairs)
    if n < 3:
        return [None, n]
    x, y = np.array(pairs, dtype=float).T
    if np.ptp(x) < 1e-9 or np.ptp(y) < 1e-9:
        return [None, n]
    return [round(float(np.corrcoef(x, y)[0, 1]), 2) + 0.0, n]


def _against_league(f):
    """{code: (club, expected points less the league's)} of the passers of one club with MIN_AST and a value."""
    return {p: (v['t'][0], v['exp'] - f['league']['exp']) for p, v in f['players'].items()
            if len(v['t']) == 1 and sum(v['zones']) >= MIN_AST and v['exp'] is not None
            and f['league']['exp'] is not None}


def lasting(files, open_season):
    """{same: [r, n], moved: [r, n]}: a passer's expected points against the league's, one finished season with the
    next, for those at the same club in both and at another. `open_season` = the unfinished one or None."""
    done = {f['season']: _against_league(f) for f in files if f['season'] != open_season}
    found = {'same': [], 'moved': []}
    for season, first in sorted(done.items()):
        second = done.get(season + 1, {})
        for p in sorted(set(first) & set(second)):
            (club, x), (then, y) = first[p], second[p]
            found['same' if club == then else 'moved'].append((x, y))
    return {k: _correlation(v) for k, v in found.items()}


def index_file(files, open_):
    """index.json from the season files; `open_` = the latest of them is still being played."""
    seasons = sorted(f['season'] for f in files)
    return {'season': seasons[-1], 'open': open_, 'seasons': seasons,
            'lasting': lasting(files, seasons[-1] if open_ else None)}
