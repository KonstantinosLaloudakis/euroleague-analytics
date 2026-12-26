"""The numbers of the Next Round page: what a game is worth, what to expect from it, who missed the last one.

No files are read here; `build_next_round.py` does that.
"""
from collections import Counter

import numpy as np

LINES = (1, 4, 6, 8, 10)    # finishing places a club plays for
EXTRA_LINES = (1, 8)        # shown only when a result moves them clearly more than the others:
EXTRA_GAP = 3.0             # by this many points at least (or when none of the others counts)
MIN_GAP = 3.0               # points between "after a win" and "after a loss" before a line counts
MIN_ERRORS = 3.0            # and that many standard errors of the simulation
MIN_SIMULATED = 100         # seasons with the game won, and with it lost, before a split says anything
STYLES = ('threes', 'pace')
STYLE_PHASES = ('RS', 'TS')
FIRST_STYLE = 2015          # first season "What to expect" learns from
MIN_GAMES = 8               # both clubs, before "What to expect"
FIFTH = 0.2                 # a clear case is beyond the highest or lowest fifth of the predictions
MIN_MINUTES = 20            # a game, in the games he played for the club
MIN_PLAYED = 5
MAX_MISSED = 5              # games in a row; longer absences are old news


# ── What's at stake ──────────────────────────────────────────────────

def _now(inside):
    """The simulated chance, for a club without a published one: one decimal, two when one would claim "none" or
    "all"."""
    share = np.sum(inside) / len(inside) * 100
    now = float(round(share, 1))
    return float(round(share, 2)) if now in (0.0, 100.0) else now


def club_stake(ranks, won, published=None):
    """{k, now, win, loss} for the line a club's game matters most to, or None.

    Of the lines that count, the one of top 4, 6 and 10 that differs most (a tie: the better place); first place or
    the top 8 (the larger, a tie: first place) instead when it differs EXTRA_GAP points more, or alone.

    ranks: its finishing place (0 = first) in every simulated season; won: whether it won this game there;
    published: {k: chance the Season Hub shows}, which `now` is wherever it has the line.
    """
    wins = int(won.sum())
    losses = len(won) - wins
    if min(wins, losses) < MIN_SIMULATED:
        return None
    counting = {}
    for k in LINES:
        inside = ranks < k
        p, q = float(inside[won].mean()), float(inside[~won].mean())
        gap = round((p - q) * 100, 6)
        error = 100 * np.sqrt(p * (1 - p) / wins + q * (1 - q) / losses)
        if gap >= MIN_GAP and gap >= MIN_ERRORS * error:
            now = (published or {}).get(k)
            counting[k] = gap, {'k': k, 'now': _now(inside) if now is None else now,
                                'win': round(p * 100, 2), 'loss': round(q * 100, 2)}

    def largest(lines):
        return max((counting[k] for k in lines if k in counting), key=lambda c: c[0], default=None)

    usual = largest(k for k in LINES if k not in EXTRA_LINES)
    extra = largest(EXTRA_LINES)
    if extra and (usual is None or round(extra[0] - usual[0], 6) >= EXTRA_GAP):
        return extra[1]
    return usual and usual[1]


def game_stakes(ranks, margin, home, away, published=(None, None)):
    """{h, a} stakes from the simulated places (sims, teams) and this game's simulated home margins; `published`:
    the home and the away club's published chances."""
    won = margin > 0
    return {'h': club_stake(ranks[:, home], won, published[0]),
            'a': club_stake(ranks[:, away], ~won, published[1])}


def ordered(games):
    """Most at stake first, then date, time, game code; games already played last."""
    def key(g):
        worth = sum(s['win'] - s['loss'] for s in (g.get('stakes') or {}).values() if s)
        return 'score' in g, -round(worth, 6), g['date'], g['time'], g['gc']
    return sorted(games, key=key)


# ── What to expect ───────────────────────────────────────────────────

def style_games(cols, data):
    """[{gc, date, h, a, threes, pace}] from one season's Game Finder team rows (column-major)."""
    games = {}
    for values in zip(*data):
        row = dict(zip(cols, values))
        if row['ph'] in STYLE_PHASES:
            games.setdefault(row['gc'], []).append(row)
    out = []
    for gc, rows in sorted(games.items()):
        if len(rows) != 2:
            continue
        home, away = sorted(rows, key=lambda r: not r['home'])
        shots = sum(r['fg2a'] + r['fg3a'] for r in rows)
        # possessions as in coach_pages.team_games: a team's and its opponent's, averaged, per 40 minutes
        poss = sum(r['fg2a'] + r['fg3a'] + 0.44 * r['fta'] - r['oreb'] + r['tov'] for r in rows) / 2
        if not shots or poss <= 0:
            continue
        out.append({'gc': gc, 'date': home['date'], 'h': home['team'], 'a': away['team'],
                    'threes': 100 * (home['fg3a'] + away['fg3a']) / shots,
                    'pace': poss * 40 / (40 + 5 * home['ot'])})
    return out


def averages(games, dates):
    """{date: (league, clubs)} from the games before that date: league {threes, pace} (None without a game),
    clubs {code: {n, threes, pace}}."""
    games = sorted(games, key=lambda g: g['date'])
    total, clubs, out, i = Counter(), {}, {}, 0
    for date in sorted(set(dates)):
        while i < len(games) and games[i]['date'] < date:
            g = games[i]
            for who in (total, clubs.setdefault(g['h'], Counter()), clubs.setdefault(g['a'], Counter())):
                who.update({'n': 1, **{s: g[s] for s in STYLES}})
            i += 1
        out[date] = (_means(total) if total else None,
                     {c: {'n': v['n'], **_means(v)} for c, v in clubs.items()})
    return out


def _means(total):
    return {s: total[s] / total['n'] for s in STYLES}


def _lean(league, clubs, home, away):
    """How far the two clubs together stand from the league, per stat; None until both have played enough."""
    two = clubs.get(home), clubs.get(away)
    if any(c is None or c['n'] < MIN_GAMES for c in two):
        return None
    return {s: two[0][s] - league[s] + two[1][s] - league[s] for s in STYLES}


def style_model(seasons):
    """(model, check) from completed seasons' games ({season: style_games}).

    model: {stat: {b, high, low}}, expected = league + b * lean (least squares through the origin), a clear case
    beyond `high` or `low`. check: {from, to, seasons, games, threes: {r, right}, pace: {r, right}}.
    """
    leans, results = {s: [] for s in STYLES}, {s: [] for s in STYLES}
    for games in seasons.values():
        before = averages(games, [g['date'] for g in games])
        for g in games:
            league, clubs = before[g['date']]
            lean = _lean(league, clubs, g['h'], g['a'])
            if lean:
                for s in STYLES:
                    leans[s].append(lean[s])
                    results[s].append(g[s] - league[s])
    model, check = {}, {'from': min(seasons), 'to': max(seasons), 'seasons': len(seasons),
                        'games': len(leans[STYLES[0]])}
    for s in STYLES:
        x, y = np.array(leans[s]), np.array(results[s])
        b = float((x * y).sum() / (x * x).sum())
        said = b * x
        high, low = np.quantile(said, 1 - FIFTH), np.quantile(said, FIFTH)
        model[s] = {'b': b, 'high': float(high), 'low': float(low)}
        clear = (said > high) | (said < low)
        check[s] = {'r': round(float(np.corrcoef(said, y)[0, 1]), 2),
                    'right': round(float(100 * ((y > 0) == (said > 0))[clear].mean()), 1) if clear.any() else None}
    return model, check


def expect(model, league, clubs, home, away):
    """{stat: [expected, 1 or -1]} for the clear cases only."""
    lean = league and _lean(league, clubs, home, away)
    out = {}
    for s in STYLES if lean else ():
        said = model[s]['b'] * lean[s]
        if said > model[s]['high'] or said < model[s]['low']:
            out[s] = [round(league[s] + said, 1), 1 if said > 0 else -1]
    return out


# ── Missed the last game ─────────────────────────────────────────────

def walk_games(box):
    """Go through one season's player-games in date order.

    Returns (absent, seen): `absent` = {club: [{c, n, k}]}, the regulars who have missed its latest 1 to 5 games,
    most minutes first; `seen` = {games missed before (3 = 3 to 5): [games played next, games]}, how often such a
    regular played the club's next game (longer absences, which the page does not list, are not counted). A regular averages MIN_MINUTES in at least MIN_PLAYED games for the
    club and has not played for another club since.
    """
    box = box.sort_values(['date', 'gamecode'], kind='stable')
    squads, latest, names, seen = {}, {}, {}, {k: [0, 0] for k in range(4)}

    def regular(club, player, p):
        return p['games'] >= MIN_PLAYED and p['minutes'] >= MIN_MINUTES * p['games'] and latest[player] == club

    for _, game in box.groupby(['date', 'gamecode'], sort=True):
        for club, rows in game.groupby('team', sort=True):
            played = {r.player_id: r for r in rows.itertuples() if r.minutes > 0}
            squad = squads.setdefault(club, {})
            for player, p in squad.items():
                if p['missed'] <= MAX_MISSED and regular(club, player, p):
                    count = seen[min(p['missed'], 3)]
                    count[0] += player in played
                    count[1] += 1
                if player not in played:
                    p['missed'] += 1
            for player, r in played.items():
                p = squad.setdefault(player, {'games': 0, 'minutes': 0.0, 'missed': 0})
                p['games'] += 1
                p['minutes'] += r.minutes
                p['missed'] = 0
                latest[player], names[player] = club, r.player_name
    absent = {}
    for club, squad in squads.items():
        out = [(-p['minutes'] / p['games'], names[c], c, p['missed']) for c, p in squad.items()
               if 1 <= p['missed'] <= MAX_MISSED and regular(club, c, p)]
        absent[club] = [{'c': c, 'n': n, 'k': k} for _, n, c, k in sorted(out)]
    return absent, seen


def return_check(boxes):
    """{from, to, none, one, two, more: {n, share}} over completed seasons' player-games ({season: frame}): how
    often a regular played the next game, by how many he had just missed."""
    total = {k: [0, 0] for k in range(4)}
    for box in boxes.values():
        for k, (back, games) in walk_games(box)[1].items():
            total[k][0] += back
            total[k][1] += games
    return {'from': min(boxes), 'to': max(boxes),
            **{name: {'n': total[k][1], 'share': round(100 * total[k][0] / total[k][1], 1) if total[k][1] else None}
               for k, name in enumerate(('none', 'one', 'two', 'more'))}}
