"""Who draws fouls and of what kind: the count of one game, a season's players, the fit on the role, careers, the fixed
figures of the finished seasons and what Fouls Drawn says about them (pure functions).

Rules: superpowers/specs/2026-12-31-fouls-drawn-design.md, file shapes in superpowers/reference/players.md. A "drawn
foul" is an `RV` row of the play-by-play, or `fd` of the box score (`player_games`). It is offensive (the other team's
`OF`), one that brought its player free throws, or neither. Rates are per 40 minutes. `fixed`, `fit_role` and so
`findings` are given finished seasons only: the caller filters.
"""
import numpy as np
import pandas as pd

from player_games import normalize_player_id
from season_config import FIRST_SEASON, season_label
from timeouts import FT_TYPES, LIVE_BALL
from xpts_eval import pearson

KINDS = ('ft', 'off', 'other')
ROLE = ('fg2a', 'fg3a', 'ast', 'tov', 'oreb')
MIN_PER_GAME = 10           # a season's minimum: minutes for each game of the club that played most
MIN_GAMES = 5
CAREER_MINUTES = 2000
NOT_PLAYS = {'IN', 'OUT', 'TOUT', 'TOUT_TV', 'AG', 'FV'}   # dropped before rows are counted
OF_REACH = 4                # rows from an offensive foul to the foul drawn on it
FT_REACH = 8                # rows from a trip's first shot back to its foul
TOP = 5
MIN_FG3A = 60               # attempts of a season whose three-point percentage is compared
R2_RANGE = (0.2, 0.6)       # outside it "role explains only part of it" is not said
NEXT_SHARE, ABOVE_SHARE = 0.5, 0.9                          # what "drawing fouls lasts" needs


def _text(column):
    return [v.strip() if isinstance(v, str) else '' for v in column.to_numpy()]


def game_kinds(plays):
    """{player: (all fouls drawn, led to free throws, offensive)} of one game's play-by-play rows in file order; the
    player code comes without its leading 'P'."""
    rows = [row for row in zip(_text(plays['PLAYTYPE']), _text(plays['CODETEAM']), _text(plays['PLAYER_ID']),
                               _text(plays['MARKERTIME'])) if row[0] not in NOT_PLAYS]
    ptype, team, player, clock = map(list, zip(*rows)) if rows else ([], [], [], [])
    n = len(rows)

    offensive = set()
    for i in range(n):
        if ptype[i] != 'OF':
            continue
        near = [j for j in range(max(0, i - OF_REACH), min(n, i + OF_REACH + 1))
                if ptype[j] == 'RV' and team[j] != team[i] and clock[j] == clock[i] and j not in offensive]
        if near:
            offensive.add(min(near, key=lambda j: (abs(j - i), -j)))        # equally near: the later one

    drew_shots, shooter = set(), None
    for i in range(n):
        if ptype[i] in LIVE_BALL or ptype[i] == 'RV':
            shooter = None
        if ptype[i] not in FT_TYPES or player[i] == shooter:
            continue
        shooter = player[i]                                                 # the first shot of a trip
        for j in range(i - 1, max(-1, i - FT_REACH - 1), -1):
            if ptype[j] == 'RV' and player[j] == shooter and j not in drew_shots and j not in offensive:
                between = range(j + 1, i)
                if not any(ptype[k] in FT_TYPES and player[k] != shooter
                           or (ptype[k] in LIVE_BALL or ptype[k] == 'RV') and clock[k] != clock[j] for k in between):
                    drew_shots.add(j)
                break

    out = {}
    for i in range(n):
        if ptype[i] == 'RV' and player[i]:
            code = normalize_player_id(player[i])
            drawn, ft, off = out.get(code, (0, 0, 0))
            out[code] = (drawn + 1, ft + (i in drew_shots), off + (i in offensive))
    return out


def _latest_first(clubs):
    """Clubs listed oldest first, once each, the latest first."""
    return list(dict.fromkeys(clubs[::-1]))


def _per40(total, minutes):
    return None if not minutes else total / minutes * 40


def _rounded(value, digits):
    return None if value is None else round(float(value), digits)


def season_rows(pg, kinds):
    """The file of one season without `exp`, from its `player_games` frame. `kinds` = {gamecode: game_kinds(...)} of the
    games with play-by-play, None for a season before it. Lines without minutes count nowhere."""
    lines = pg[pg['minutes'] > 0].sort_values(['date', 'gamecode'], kind='stable').copy()
    season = int(pg['season'].iloc[0])
    games = lines.groupby('team')['gamecode'].nunique()
    minimum = MIN_PER_GAME * int(games.max() if len(games) else 0)

    split = []                  # per line: [ft, off, other], NaN where not known
    for gc, code, drawn in zip(lines['gamecode'], lines['player_id'], lines['fd']):
        game = None if kinds is None else kinds.get(int(gc))
        _, ft, off = (0, 0, 0) if game is None else game.get(code, (0, 0, 0))
        other = drawn - ft - off
        split.append([np.nan] * 3 if game is None or other < 0 else [ft, off, other])
    lines[list(KINDS)] = np.array(split, dtype=float).reshape(-1, len(KINDS))

    minutes = float(lines['minutes'].sum())
    known = lines.dropna(subset=list(KINDS))
    league = {'fd': _rounded(_per40(lines['fd'].sum(), minutes), 4)}
    league.update({k: _rounded(_per40(known[k].sum(), float(known['minutes'].sum())), 4) for k in KINDS})

    players = []
    for code, x in lines.groupby('player_id'):
        m, drawn = x['minutes'].to_numpy(dtype=float), x['fd'].to_numpy(dtype=float)
        total = round(float(m.sum()), 2)
        players.append({
            'c': code, 'n': x['player_name'].iloc[-1], 't': _latest_first(list(x['team'])), 'g': len(x), 'm': total,
            'fd': int(drawn.sum()),
            's': [round(float(v), 3) for v in ((drawn * drawn).sum(), (drawn * m).sum(), (m * m).sum())],
            'r': [int(x[role].sum()) for role in ROLE],
            'x': [int(x['pts'].sum()), int(x['fg3m'].sum())],
            'k': None if x[list(KINDS)].isna().any().any() else [int(x[k].sum()) for k in KINDS],
            'l': total >= minimum and len(x) >= MIN_GAMES,
        })
    return {'season': season, 'games': int(lines['gamecode'].nunique()), 'min': minimum, 'league': league,
            'inputs': {role: _rounded(_per40(lines[role].sum(), minutes), 4) for role in ROLE}, 'players': players}


def role_inputs(season):
    """(codes, X, y) of a season's listed players: the role (`ROLE`) and the fouls drawn, per 40 minutes less the
    league's rate."""
    listed = [p for p in season['players'] if p['l']]
    x = np.array([[_per40(total, p['m']) - season['inputs'][role] for role, total in zip(ROLE, p['r'])]
                  for p in listed], dtype=float).reshape(-1, len(ROLE))
    y = np.array([_per40(p['fd'], p['m']) - season['league']['fd'] for p in listed], dtype=float)
    return [p['c'] for p in listed], x, y


def fit_role(seasons):
    """{'b': [const, one per `ROLE`], 'r2', 'n'} of a linear fit on the listed players of `seasons`; None without any."""
    inputs = [role_inputs(s)[1:] for s in seasons]
    n = sum(len(y) for _, y in inputs)
    if not n:
        return None
    x = np.vstack([x for x, _ in inputs])
    y = np.concatenate([y for _, y in inputs])
    a = np.column_stack([np.ones(n), x])
    b = np.linalg.lstsq(a, y, rcond=None)[0]
    spread = ((y - y.mean()) ** 2).sum()
    r2 = 1 - ((y - a @ b) ** 2).sum() / spread if spread else 0.0
    return {'b': [round(float(v), 4) for v in b], 'r2': round(float(r2), 4), 'n': n}


def add_expected(season, fit):
    """A copy of the season file with `exp`, the fouls drawn per 40 minutes expected from a listed player's role; None
    for the others, and for everybody without a fit."""
    expected = {}
    if fit:
        codes, x, _ = role_inputs(season)
        values = season['league']['fd'] + fit['b'][0] + x @ np.array(fit['b'][1:])
        expected = {code: round(float(v), 4) for code, v in zip(codes, values)}
    return {**season, 'players': [{**p, 'exp': expected.get(p['c'])} for p in season['players']]}


def careers(seasons):
    """The career file: players with `CAREER_MINUTES` or more over `seasons`, listed or not in each.

    `exp` is the career's rate less the minutes-weighted difference of its listed seasons, so that rate, expected and
    difference add up; `k` comes from the seasons with kinds (`km` minutes), if those hold `CAREER_MINUTES`."""
    mine = {}
    for s in sorted(seasons, key=lambda s: s['season']):
        for p in s['players']:
            mine.setdefault(p['c'], []).append((s['season'], p))

    players = []
    for code, rows in sorted(mine.items()):
        total = lambda key: sum(p[key] for _, p in rows)
        minutes = round(total('m'), 2)
        if minutes < CAREER_MINUTES:
            continue
        drawn = total('fd')
        listed = [p for _, p in rows if p.get('exp') is not None]
        weight = sum(p['m'] for p in listed)
        expected = None
        if weight:
            diff = sum((_per40(p['fd'], p['m']) - p['exp']) * p['m'] for p in listed) / weight
            expected = round(_per40(drawn, minutes) - diff, 4)
        known = [p for _, p in rows if p['k'] is not None]
        km = round(float(sum(p['m'] for p in known)), 2)
        players.append({
            'c': code, 'n': rows[-1][1]['n'],
            't': _latest_first([club for _, p in rows for club in p['t'][::-1]]),
            'from': rows[0][0], 'to': rows[-1][0], 'g': total('g'), 'm': minutes, 'fd': drawn,
            's': [round(sum(p['s'][i] for _, p in rows), 3) for i in range(3)],
            'k': [sum(p['k'][i] for p in known) for i in range(len(KINDS))] if km >= CAREER_MINUTES else None,
            'km': km, 'exp': expected,
        })
    return {'min': CAREER_MINUTES, 'players': players}


def most(seasons):
    """{'min', 'avg', 'players': [{'c', 'n', 'v'}]}: the `TOP` careers of `seasons` by fouls drawn per 40 minutes, the
    highest first, and the rate of everybody over the same seasons; None without a listed career."""
    seasons = list(seasons)
    listed = careers(seasons)['players']
    if not listed:
        return None
    best = sorted(listed, key=lambda p: -_per40(p['fd'], p['m']))[:TOP]
    lines = [p for s in seasons for p in s['players']]
    return {'min': CAREER_MINUTES, 'avg': round(_per40(sum(p['fd'] for p in lines), sum(p['m'] for p in lines)), 2),
            'players': [{'c': p['c'], 'n': p['n'], 'v': round(_per40(p['fd'], p['m']), 2)} for p in best]}


def _r(pairs):
    """{'r', 'n'} of (this season, next season) pairs; a pair with a missing side is left out."""
    pairs = [(a, b) for a, b in pairs if a is not None and b is not None]
    r = pearson(*np.array(pairs, dtype=float).reshape(-1, 2).T)
    return {'r': _rounded(r, 2), 'n': len(pairs)}


def _figures(p):
    """The figures of a listed player's season that are compared with the next one."""
    rate = _per40(p['fd'], p['m'])
    threes = p['r'][ROLE.index('fg3a')]
    return {'fd': rate, 'diff': None if p['exp'] is None else rate - p['exp'],
            'ast': _per40(p['r'][ROLE.index('ast')], p['m']), 'pts': _per40(p['x'][0], p['m']),
            'fg3': p['x'][1] / threes if threes >= MIN_FG3A else None,
            'off': None if p['k'] is None else _per40(p['k'][KINDS.index('off')], p['m'])}


def fixed(seasons, fit):
    """The fixed figures of the finished seasons; {} without any.

    `repeat`: players listed in two seasons in a row (`moved`: one club in each, not the same one). `top`: of the `TOP`
    highest rates of each season (`of`), those listed again (`n`), their mean above the league then (`now`) and the next
    season (`next`), and how many of them were still above it (`above`)."""
    if not seasons:
        return {}
    seasons = sorted((add_expected(s, fit) for s in seasons), key=lambda s: s['season'])
    by_year = {s['season']: s for s in seasons}

    known = [p['k'] for s in seasons for p in s['players'] if p['k'] is not None]
    sums = [sum(k[i] for k in known) for i in range(len(KINDS))]
    kinds = {k: round(v / sum(sums), 4) for k, v in zip(KINDS, sums)} if sum(sums) else None

    pairs, moved, top, of = [], [], [], 0
    for year, s in by_year.items():
        later = by_year.get(year + 1)
        if later is None:
            continue
        listed = [p for p in s['players'] if p['l']]
        again = {p['c']: p for p in later['players'] if p['l']}
        for p in listed:
            q = again.get(p['c'])
            if q is None:
                continue
            a, b = _figures(p), _figures(q)
            pairs.append((a, b))
            if len(p['t']) == len(q['t']) == 1 and p['t'] != q['t']:
                moved.append((a['fd'], b['fd']))
        best = sorted(listed, key=lambda p: -_per40(p['fd'], p['m']))[:TOP]
        of += len(best)
        top += [(_per40(p['fd'], p['m']) - s['league']['fd'],
                 _per40(again[p['c']]['fd'], again[p['c']]['m']) - later['league']['fd'])
                for p in best if p['c'] in again]

    repeat = {key: _r([(a[key], b[key]) for a, b in pairs]) for key in ('fd', 'diff', 'ast', 'pts', 'fg3', 'off')}
    repeat['moved'] = _r(moved)
    now, later_mean = (round(float(np.mean(v)), 2) for v in zip(*top)) if top else (None, None)
    return {'span': {'from': seasons[0]['season'], 'to': seasons[-1]['season']}, 'kinds': kinds, 'fit': fit,
            'repeat': repeat,
            'top': {'n': len(top), 'of': of, 'now': now, 'next': later_mean, 'above': sum(b > 0 for _, b in top)}}


def findings(fixed):
    """{'lasts', 'role', 'kinds'}: a sentence each, only those the fixed figures support."""
    out = {}
    top, fit, kinds = fixed.get('top'), fixed.get('fit'), fixed.get('kinds')
    if top and top['n'] and top['next'] >= NEXT_SHARE * top['now'] and top['above'] >= ABOVE_SHARE * top['n']:
        out['lasts'] = ('Drawing fouls lasts. Of the five players fouled most per 40 minutes each season, those listed '
                        f"again the next season had been {top['now']:.1f} fouls per 40 minutes above the league and "
                        f"were still {top['next']:.1f} above.")
    if fit and R2_RANGE[0] <= fit['r2'] <= R2_RANGE[1]:
        out['role'] = ('Role explains only part of it. How much a player shoots, passes, loses the ball and rebounds in '
                       f"attack accounts for about {round(100 * fit['r2'])}% of the differences between players.")
    if kinds:
        out['kinds'] = (f"About {round(100 * kinds['ft'])}% of drawn fouls bring the player free throws and "
                        f"{round(100 * kinds['off'])}% are offensive fouls by an opponent. The rest bring neither "
                        f'(since {season_label(FIRST_SEASON)}).')
    return out
