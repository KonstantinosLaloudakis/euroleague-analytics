"""Who the defence fouls, by its foul count in the quarter: the fouls drawn of one game, a player's position from the
box scores, and how the fouls move between guards, forwards and centers (pure functions). Used by `build_team_fouls`.

A foul drawn is an `RV` row, matched to the nearest foul of the other team at the same clock. A player's usual share of
the fouls on the five on court comes from the fouls below the limit in the other half of the season's games, so that a
foul never helps to predict itself. Positions: `fit_positions.py`.
"""
import numpy as np
import pandas as pd

from onoff import player_code
from shot_quality import LUCK_Z
from team_fouls import LATE_LEFT, LIMIT, TEAM_FOULS
from timeouts import row_clock

REACH = 6                   # rows between a foul and the foul drawn on it
MAX_BEFORE = 6              # the last group: this many fouls or more
ROUNDS, PRIOR = 40, 3       # of the fit of the usual shares; PRIOR = fouls at the average added to every player
POSITIONS = ('Guard', 'Forward', 'Center')
STYLE = ('ast', 'fg3a', 'oreb', 'dreb', 'blk', 'stl', 'tov', 'fg2a', 'pf')
SHRINK = 150                # minutes at the league's average added to a player's season
MODEL_PATH = 'position_model.json'


def drawn_fouls(plays, fives):
    """[{team, player, five, per, left, before, offensive}] of one game's rows in play order. `fives` = {team: the five
    player codes on court per row, or None}. `before` = the other team's fouls in the quarter before this one."""
    ptype = [str(t).strip() if isinstance(t, str) else '' for t in plays['PLAYTYPE'].to_numpy()]
    team = [str(c).strip() if isinstance(c, str) else '' for c in plays['CODETEAM'].to_numpy()]
    player = [player_code(p) for p in plays['PLAYER_ID'].to_numpy()]
    per, rem = row_clock(plays)
    n, count, number = len(ptype), {}, {}
    for i in range(n):
        if ptype[i] in TEAM_FOULS and 1 <= per[i] <= 4:
            number[i] = count[team[i], per[i]] = count.get((team[i], per[i]), 0) + 1

    out, used = [], set()
    for i in range(n):
        if ptype[i] != 'RV' or not 1 <= per[i] <= 4:
            continue
        near = [j for j in range(max(0, i - REACH), min(n, i + REACH + 1)) if j in number and j not in used
                and team[j] != team[i] and per[j] == per[i] and rem[j] == rem[i]]
        if not near:
            continue
        j = min(near, key=lambda j: (abs(j - i), j))
        used.add(j)
        five = fives[team[i]][i] if team[i] in fives else None
        if five and len(set(five)) == 5 and player[i] in five:
            out.append({'team': team[i], 'player': player[i], 'five': tuple(five), 'per': per[i], 'left': rem[i],
                        'before': number[j] - 1, 'offensive': ptype[j] == 'OF'})
    return out


def style(box):
    """`STYLE` per 40 minutes less the league's rate, a row a player, from one season's box scores; few minutes count
    little (`SHRINK`)."""
    b = box[box['minutes'] > 0]
    b = b.assign(player_id=b['player_id'].astype(str).str.strip(), dreb=b['reb'] - b['oreb'])
    sums = b.groupby('player_id')[[*STYLE, 'minutes']].sum()
    league = sums[list(STYLE)].sum() / sums['minutes'].sum() * 40
    rate = sums[list(STYLE)].div(sums['minutes'], axis=0) * 40
    return (rate - league).mul(sums['minutes'] / (sums['minutes'] + SHRINK), axis=0)


def positions(box, model):
    """{player: 'Guard', 'Forward' or 'Center'} of one season's box scores, from how each one played."""
    x = style(box)
    z = (x.to_numpy() - np.array(model['mean'])) / np.array(model['sd'])
    score = z @ np.array(model['coef']).T + np.array(model['intercept'])
    return {code: model['classes'][k] for code, k in zip(x.index, score.argmax(axis=1))}


def _usual(five, drawer, n):
    """A weight per player: a player draws a foul with the chance of their weight among those of the five."""
    own = np.bincount(drawer, minlength=n) + PRIOR
    w = np.ones(n)
    for _ in range(ROUNDS):
        met = np.bincount(five.ravel(), np.repeat(1 / w[five].sum(axis=1), 5), minlength=n)
        w = own / (met + PRIOR)
        w /= w.mean()
    return w


def _step(x, y, cell, game):
    """{v, e}, in points of share: what the flag `x` adds to `y` in the same `cell` (quarter and minute), with a range
    that takes a game's fouls together."""
    mean = lambda v: (np.bincount(cell, v) / np.maximum(np.bincount(cell), 1))[cell]
    dx = x - mean(x)
    spread = (dx ** 2).sum()
    if not spread:
        return {'v': None, 'e': None}
    v = (dx @ y) / spread
    rest = y - mean(y) - v * dx
    e = LUCK_Z * np.sqrt((np.bincount(game, dx * rest) ** 2).sum()) / spread
    return {'v': round(float(100 * v), 1), 'e': round(float(100 * e), 1)}


def shift(records, model):
    """{n, agree, season, share, steps} from the finished seasons' {season, drawn, positions}; None without fouls.

    `share`: per foul count before the foul (0 to MAX_BEFORE or more) the % of the fouls each position drew. `steps`:
    from one count to the next, each position's share against what the five on court usually draw."""
    rows = [{**d, 'season': r['season']} for r in records for d in r.get('drawn') or []]
    if not rows:
        return None
    d = pd.DataFrame(rows)
    where = {r['season']: r['positions'] for r in records if r.get('drawn')}
    ids, kind = {}, []
    five = np.empty((len(d), 5), dtype=int)
    for i, (season, team, codes) in enumerate(zip(d['season'], d['team'], d['five'])):
        for j, code in enumerate(codes):
            key = (season, team, code)
            if key not in ids:
                ids[key] = len(ids)
                known = where[season].get(code)
                kind.append(POSITIONS.index(known) if known else -1)
            five[i, j] = ids[key]
    kind = np.array(kind)
    drawer = np.array([ids[k] for k in zip(d['season'], d['team'], d['player'])])
    game = pd.factorize(d['season'].astype(str) + '/' + d['gc'].astype(str))[0]
    half = d.groupby('season')['gc'].transform(lambda g: pd.factorize(g)[0] % 2).to_numpy()
    before, on_attack = d['before'].to_numpy(), ~d['offensive'].to_numpy(dtype=bool)

    chance = np.zeros(five.shape)
    for h in (0, 1):
        learn, use = (half != h) & on_attack & (before < LIMIT), half == h
        w = _usual(five[learn], drawer[learn], len(ids))[five[use]]
        chance[use] = w / w.sum(axis=1, keepdims=True)

    keep = on_attack & ~((d['per'] == 4) & (d['left'] <= LATE_LEFT)).to_numpy() & (kind[five] >= 0).all(axis=1)
    if not keep.any():
        return None
    group = np.minimum(before, MAX_BEFORE)[keep]
    cell = (d['per'] * 100 + d['left'] // 60).to_numpy(dtype=int)[keep]
    got = {p: (kind[drawer] == k)[keep].astype(float) for k, p in enumerate(POSITIONS)}
    extra = {p: got[p] - (chance * (kind[five] == k)).sum(axis=1)[keep] for k, p in enumerate(POSITIONS)}
    share = [{'k': k, 'n': int((group == k).sum()),
              **{p: round(float(100 * got[p][group == k].mean()), 1) for p in POSITIONS}}
             for k in range(MAX_BEFORE + 1) if (group == k).any()]
    steps = []
    for k in range(MAX_BEFORE):
        two = (group == k) | (group == k + 1)
        steps.append({'a': k, 'b': k + 1, **{p: _step((group[two] == k + 1).astype(float), extra[p][two], cell[two],
                                                      game[keep][two]) if two.any() else {'v': None, 'e': None}
                                             for p in POSITIONS}})
    return {'n': int(keep.sum()), 'agree': model['agree'], 'season': model['season'], 'share': share, 'steps': steps}
