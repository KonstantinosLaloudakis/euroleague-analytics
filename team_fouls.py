"""Team fouls by quarter and what the bonus is worth: the count of one game, a season's team table, the fixed figures of
the finished seasons and what The Bonus says about them (pure functions).

Rules: superpowers/specs/2026-12-31-the-bonus-design.md, file shapes in superpowers/reference/teams.md. A team is "at the
limit" with LIMIT or more fouls in the quarter; an attack is a possession of `possessions.game_possessions`. A game =
{gc, teams: (code, code), coaches: {team: code or None}, fouls, attacks} with the last two from `count_game`.
"""
import math
from bisect import bisect_left

import numpy as np
import pandas as pd

import play_codes
from possessions import SHOTS, game_possessions
from season_config import season_label
from shot_quality import LUCK_Z, luck_range, mark_beyond
from story_text import _n
from timeouts import FT_TYPES, row_clock
from xpts_eval import pearson

LIMIT = 4
BENCH = frozenset({'C', 'B', 'F', 'BF'})                    # coach and bench fouls: not the team's
TEAM_FOULS = (play_codes.FOULS - BENCH) | {'OF'}
QUARTER = 600
# A foul's free throws are looked for up to the next of these. Not 'O' and not a bench foul: the feed lists both between
# a foul and its free throws (the shooting team's rebound of a missed one, a technical called at the same stoppage).
FT_STOP = SHOTS | TEAM_FOULS | {'TO', 'D', 'ST', 'EP', 'BP'}
# These two do not end it at the foul's own clock: the older feed lists a turnover and its steal before the free throws.
SAME_CLOCK = {'TO', 'ST'}
# What the older feed can list between a turnover and the offensive foul that caused it.
AFTER_TURNOVER = {'OF', 'RV', 'AS', 'ST', 'FV', 'AG'}
LATE_LEFT = 120             # seconds of the 4th quarter left out of what an attack is worth
SHORT_LEFT = 15             # ... and attacks that start with this little left in any quarter
MAX_K = 7                   # the last group of team fouls: this many or more
STEPS = 6                   # steps 0-1 to 5-6
MIN_MARK = 10               # games before a team can be marked
MIN_STINT = 10              # games of a coach at a club in a season before they count
MIN_COACH = 100             # such games of a listed coach, at two or more clubs
MIN_CLUB = 50               # games at a club before it is named in the sentence about two coaches
MIN_CLUBS = 3
RESAMPLES, SEED = 1000, 1
FIXED_KEYS = ('span', 'fts', 'reach', 'value', 'limit', 'steps', 'line', 'spread', 'repeat', 'high', 'low', 'coaches',
              'carry', 'target')

FOUL_COLUMNS = ['gc', 'team', 'per', 'left', 'num', 'code', 'fts', 'made']
ATTACK_COLUMNS = ['gc', 'team', 'opp', 'per', 'left', 'fouls', 'pts', 'garbage']


def count_game(g, score, garbage):
    """{'fouls', 'attacks'} of quarters 1 to 4 of one prepared game. `score` = {team: points} (names the two teams),
    `garbage` = flag per row.

    A foul: team, per, left (seconds in the quarter), num (the team's foul number in it), code, fts and made (the free
    throws it brought). An attack: team, opp, per, left and fouls (the other team's in the quarter) when it began, pts,
    garbage."""
    ptype = [str(t).strip() if isinstance(t, str) else '' for t in g['PLAYTYPE'].to_numpy()]
    codes = [str(c).strip() if isinstance(c, str) else '' for c in g['CODETEAM'].to_numpy()]
    per, rem = row_clock(g)
    n = len(ptype)
    fouls, rows = [], {}
    for i in range(n):
        team = codes[i]
        if ptype[i] not in TEAM_FOULS or team not in score or not 1 <= per[i] <= 4:
            continue
        mine = rows.setdefault((team, per[i]), [])
        mine.append(i)
        fts = made = 0
        for j in range(i + 1, n):
            if per[j] != per[i] or ptype[j] in FT_STOP and not (ptype[j] in SAME_CLOCK and rem[j] == rem[i]):
                break
            if ptype[j] in FT_TYPES and codes[j] != team:
                fts += 1
                made += ptype[j] == 'FTM'
        fouls.append({'team': team, 'per': per[i], 'left': rem[i], 'num': len(mine), 'code': ptype[i], 'fts': fts,
                      'made': made})

    attacks, before = [], None
    for q in game_possessions(g):
        r, team, began = q['row'], q['team'], q['began']
        p, opens, before = per[r], per[r] != before, per[r]
        if team not in score or not 1 <= p <= 4:
            continue
        opp = next(t for t in score if t != team)
        earlier = began is not None and per[began] != p
        count, left = 0, QUARTER if opens or earlier else rem[r if began is None else began]
        if not (opens or earlier):
            count = bisect_left(rows.get((opp, p), []), r if began is None else began)
            if began is not None:
                j = began + 1
                while j < n and ptype[j] in AFTER_TURNOVER:
                    count += ptype[j] == 'OF' and codes[j] == opp
                    j += 1
        attacks.append({'team': team, 'opp': opp, 'per': p, 'left': left, 'fouls': count, 'pts': q['pts'],
                        'garbage': bool(garbage[r])})
    return {'fouls': fouls, 'attacks': attacks}


def season_record(season, games):
    """One season as three tables: `fouls`, `attacks` and `teams`, a row a team-game (gc, team, coach, fouls, d =
    attacks it defended at the limit, e = attacks against a team at the limit)."""
    fouls = pd.DataFrame([{**f, 'gc': x['gc']} for x in games for f in x['fouls']], columns=FOUL_COLUMNS)
    attacks = pd.DataFrame([{**a, 'gc': x['gc']} for x in games for a in x['attacks']], columns=ATTACK_COLUMNS)
    teams = pd.DataFrame([(x['gc'], t, x['coaches'].get(t)) for x in games for t in x['teams']],
                         columns=['gc', 'team', 'coach'])
    at_limit = attacks[attacks['fouls'] >= LIMIT]
    for name, table, key in (('fouls', fouls, 'team'), ('d', at_limit, 'opp'), ('e', at_limit, 'team')):
        n = table.groupby(['gc', key]).size().rename(name).rename_axis(['gc', 'team']).reset_index()
        teams = teams.merge(n, on=['gc', 'team'], how='left')
        teams[name] = teams[name].fillna(0).astype(int)
    return {'season': season, 'fouls': fouls, 'attacks': attacks, 'teams': teams}


def _team_seasons(teams):
    """{team: {g, fouls, d, e, net, ci, var}} of a team-game table, unrounded."""
    out = {}
    for team, x in teams.groupby('team'):
        net = (x['e'] - x['d']).to_numpy(dtype=float)
        var = float(net.var(ddof=1) / len(net)) if len(net) > 1 else None
        out[team] = {'g': len(net), 'fouls': float(x['fouls'].mean()), 'd': float(x['d'].mean()),
                     'e': float(x['e'].mean()), 'net': float(net.mean()), 'var': var,
                     'ci': None if var is None else LUCK_Z * math.sqrt(var)}
    return out


def season_file(season, games):
    """The payload of {season}.json."""
    teams = _team_seasons(season_record(season, games)['teams'])
    tested = {c: {'pts': t['net'], 'xpts': 0, 'var': t['var']} for c, t in teams.items() if t['g'] >= MIN_MARK}
    mark_beyond(tested.values())
    out = {}
    for code, t in sorted(teams.items()):
        out[code] = {'g': t['g'], **{k: _r(t[k], 2) for k in ('fouls', 'd', 'e', 'net', 'ci')}}
        if tested.get(code, {}).get('beyond'):
            out[code]['beyond'] = True
    return {'season': season, 'games': len(games), 'teams': out}


# ── Fixed figures ────────────────────────────────────────────────────────────

def _r(x, nd):
    return None if x is None else round(float(x), nd) + 0.0


def shares(fouls):
    """[{k, n, share}]: of the personal fouls that were a team's k-th of a quarter, the % that brought two or more free
    throws."""
    cm = fouls[fouls['code'] == 'CM']
    k = cm['num'].clip(upper=MAX_K)
    out = []
    for i in range(1, MAX_K + 1):
        x = cm[k == i]
        out.append({'k': i, 'n': len(x), 'share': _r((x['fts'] >= 2).mean() * 100, 1) if len(x) else None})
    return out


def _by_game(residual, games):
    """The sum of the squared sums of a game's residuals."""
    return float((residual.groupby(games).sum() ** 2).sum())


def _value(a):
    k = a['fouls'].clip(upper=MAX_K)
    out = []
    for i in range(MAX_K + 1):
        x = a[k == i]
        if len(x):
            mean = x['pts'].mean()
            out.append({'k': i, 'n': len(x), 'pts': _r(mean, 3),
                        'e': _r(luck_range(_by_game(x['pts'] - mean, x['game']), len(x)), 3)})
    return out


def _slope(a, x):
    """{v, e}: the points `x` (a flag per attack) goes with, among attacks of the same season, quarter and minute."""
    cell = [a['season'], a['per'], a['left'] // 60]
    x = x.astype(float)
    dx = x - x.groupby(cell).transform('mean')
    dy = a['pts'] - a['pts'].groupby(cell).transform('mean')
    sxx = float((dx * dx).sum())
    if not sxx:
        return {'v': None, 'e': None}
    v = float((dx * dy).sum()) / sxx
    return {'v': _r(v, 3), 'e': _r(luck_range(_by_game(dx * (dy - v * dx), a['game']), sxx), 3)}


def _correlation(pairs):
    return pearson(*np.array(pairs, dtype=float).reshape(-1, 2).T)


def _repeat(teams):
    """Do a club's balances agree: between the two halves of a season (every other game), and with the next season?"""
    teams = teams.assign(net=teams['e'] - teams['d'])
    halves = teams.assign(half=teams.groupby(['season', 'team']).cumcount() % 2)
    halves = halves.groupby(['season', 'team', 'half'])['net'].mean().unstack().reindex(columns=[0, 1]).dropna()
    season = teams.groupby(['season', 'team'])['net'].mean()
    pairs = [(v, season[s + 1, t]) for (s, t), v in season.items() if (s + 1, t) in season.index]
    half = _correlation(halves.to_numpy()) if len(halves) else None
    return {'half': _r(half, 2), 'next': {'r': _r(_correlation(pairs), 2), 'n': len(pairs)}}


def _stints(teams):
    """The team-games of coaches with MIN_STINT or more games at the club that season, with x = attacks defended at the
    limit less the league's average of the season."""
    teams = teams.assign(x=teams['d'] - teams.groupby('season')['d'].transform('mean')).dropna(subset=['coach'])
    return teams[teams.groupby(['season', 'team', 'coach'])['x'].transform('size') >= MIN_STINT]


def _family(coach):
    first, _, family = coach['name'].partition(' ')
    return family or first, coach['name']


def _coaches(stints, names):
    out = []
    for code, x in stints.groupby('coach'):
        clubs = x.groupby('team')['x']
        if len(x) < MIN_COACH or clubs.ngroups < 2:
            continue
        out.append({'k': code, 'name': names.get(code) or code, 'n': len(x), 'v': _r(x['x'].mean(), 2),
                    'e': _r(LUCK_Z * x['x'].std() / math.sqrt(len(x)), 2),
                    'clubs': [{'c': c, 'n': len(v), 'v': _r(v.mean(), 2)} for c, v in clubs]})
    return sorted(out, key=_family)


def _carry(stints):
    """Does a coach's figure go along: to another club, and at the same club into the next season?"""
    clubs = stints.groupby(['coach', 'team'])['x'].mean()
    by_coach = []
    for _, mine in clubs.groupby(level=0):
        if len(mine) > 1:
            by_coach.append([(a, b) for i, a in enumerate(mine) for j, b in enumerate(mine) if i != j])
    pairs = [p for mine in by_coach for p in mine]
    rng = np.random.default_rng(SEED)
    drawn = []
    for _ in range(RESAMPLES if _correlation(pairs) is not None else 0):
        r = _correlation([p for i in rng.integers(0, len(by_coach), len(by_coach)) for p in by_coach[i]])
        if r is not None:
            drawn.append(r)
    lo, hi = np.percentile(drawn, [2.5, 97.5]) if drawn else (None, None)

    seasons = {}
    for (season, team, coach), v in stints.groupby(['season', 'team', 'coach'])['x'].mean().items():
        seasons.setdefault((season, team), []).append((coach, v))
    same, new = [], []
    for (season, team), mine in seasons.items():
        for coach, v in mine:
            for other, w in seasons.get((season + 1, team), []):
                (same if coach == other else new).append((v, w))
    return {'club': {'r': _r(_correlation(pairs), 2), 'lo': _r(lo, 2), 'hi': _r(hi, 2), 'pairs': len(pairs) // 2,
                     'coaches': len(by_coach)},
            'same': {'r': _r(_correlation(same), 2), 'n': len(same)},
            'new': {'r': _r(_correlation(new), 2), 'n': len(new)}}


def fixed(records, names=None, target=None):
    """The figures of the finished seasons from their `season_record`s; `names` = {coach code: name}, `target` = who is
    fouled (`foul_targets.shift`). Without a record every figure is empty."""
    if not records:
        return {**dict.fromkeys(FIXED_KEYS), 'fts': [], 'value': [], 'steps': [], 'high': [], 'low': [], 'coaches': []}
    records = sorted(records, key=lambda r: r['season'])
    fouls, attacks, teams = (pd.concat([r[k].assign(season=r['season']) for r in records], ignore_index=True)
                             for k in ('fouls', 'attacks', 'teams'))
    games = len(teams) // 2

    fifth = fouls[fouls['num'] == LIMIT + 1]
    quarters = 2 * games
    reach = {'all': _r(100 * len(fifth) / (4 * quarters), 1),
             'q': [_r(100 * (fifth['per'] == p).sum() / quarters, 1) for p in (1, 2, 3, 4)],
             'left': int(round(fifth['left'].median())) if len(fifth) else None}

    worth = attacks[~attacks['garbage'].astype(bool) & ~((attacks['per'] == 4) & (attacks['left'] <= LATE_LEFT))
                    & (attacks['left'] > SHORT_LEFT)]
    worth = worth.assign(game=worth['season'].astype(str) + '/' + worth['gc'].astype(str),
                         pts=worth['pts'].astype(float))
    steps = []
    for k in range(STEPS):
        x = worth[worth['fouls'].isin((k, k + 1))]
        steps.append({'a': k, 'b': k + 1, **_slope(x, x['fouls'] == k + 1)})

    net = []
    for r in records:
        net += [(r['season'], c, t['net']) for c, t in _team_seasons(r['teams']).items()]
    lo, hi = np.percentile([v for _, _, v in net], [5, 95])
    high, low = ([{'s': s, 'c': c, 'net': _r(v, 1)} for s, c, v in sorted(net, key=lambda x: (sign * x[2], x[0], x[1]))[:5]]
                 for sign in (-1, 1))

    extra = fouls[(fouls['code'] == 'CM') & (fouls['num'] > LIMIT)]
    stints = _stints(teams)
    return {'span': {'from': records[0]['season'], 'to': records[-1]['season'], 'games': games},
            'fts': shares(fouls), 'reach': reach, 'value': _value(worth),
            'limit': _slope(worth, worth['fouls'] >= LIMIT), 'steps': steps,
            'line': _r(extra['made'].sum() / len(teams), 2), 'spread': {'lo': _r(lo, 2), 'hi': _r(hi, 2)},
            'repeat': _repeat(teams), 'high': high, 'low': low, 'coaches': _coaches(stints, names or {}),
            'carry': _carry(stints), 'target': target}


# ── Findings ─────────────────────────────────────────────────────────────────

def _part(title, text, note=None, card=None):
    return {'title': title, 'text': text, 'note': note, **({'card': card} if card else {})}


def _whole(v):
    return int(abs(v) + 0.5)


def _signed(v, nd):
    text = f'{abs(v):.{nd}f}'
    return f'−{text}' if v < 0 and float(text) else text


def _plus(v):
    text = _signed(v, 1)
    return f'+{text}' if v > 0 and float(text) else text


def _seasons(f):
    return f"{season_label(f['span']['from'])} to {season_label(f['span']['to'])}"


def _jump(f):
    """(share of the fourth, share of the fifth) with two or more free throws, or None."""
    if not f['fts']:
        return None
    fourth, fifth = f['fts'][LIMIT - 1]['share'], f['fts'][LIMIT]['share']
    return None if fourth is None or fifth is None else (fourth, fifth)


def _price(f):
    jump, reach = _jump(f), f['reach']
    if not jump or not reach or reach['left'] is None:
        return None
    fourth, fifth = jump
    card = f'Personal fouls that bring two or more free throws, by the team’s foul number in the quarter. EuroLeague, {_seasons(f)}.'
    if not fourth or fifth < 2 * fourth:
        return _part('Free throws by team foul', f'Of the personal fouls that are a team’s fourth in a quarter, {fourth}% '
                     f"bring two free throws; of its fifth, {fifth}%. A team gets that far in {_whole(reach['all'])}% of "
                     'quarters.', card=card)
    minutes = max(_whole(reach['left'] / 60), 1)
    return _part('The fifth foul changes the price', 'Of the personal fouls among a team’s first four fouls in a quarter, '
                 f'about one in {_n(_whole(100 / fourth))} brings two free throws. Of those that are its fifth, '
                 f"{_whole(fifth)}% do. A team gets that far in {_whole(reach['all'])}% of quarters, typically with about "
                 f"{minutes} minute{'' if minutes == 1 else 's'} left.", card=card)


def _step(f, a):
    step = next((s for s in f['steps'] if s['a'] == a), None)
    return step if step and step['v'] is not None else None


def _clean_step(f):
    """Is the step where the rule changes beyond its range, with none where it does not?"""
    before, at = _step(f, LIMIT - 2), _step(f, LIMIT - 1)
    return bool(before and at and at['v'] > at['e'] and abs(before['v']) <= before['e'])


def _value_part(f):
    pts = {v['k']: v['pts'] for v in f['value']}
    at = _step(f, LIMIT - 1)
    if not at or LIMIT not in pts or LIMIT - 1 not in pts:
        return None
    note = (f"Compared in the same season, quarter and minute, the step is {_signed(at['v'], 2)} ±{at['e']:.2f} "
            'points.')
    card = (f"Points an attack by the other team’s fouls at its start, {_seasons(f)}. Lines show the luck range. Three to four "
            f"adds {_signed(at['v'], 2)} ±{at['e']:.2f} in the same season and minute.")
    text = (f'An attack against a team with four fouls brings {pts[LIMIT]:.2f} points, against {pts[LIMIT - 1]:.2f} with '
            'three.')
    if not _clean_step(f):
        return _part('Points an attack by team fouls', text, note, card)
    return _part('An attack becomes worth more',
                 f'{text} Between two and three fouls, where the rule changes nothing, we find no difference.', note, card)


def _moves(steps):
    """Do the fouls go from guards to centers at the limit, beyond luck, in the largest step of all?"""
    at = next((s for s in steps if s['a'] == LIMIT - 1), None)
    if not at or None in (at['Guard']['v'], at['Center']['v']):
        return False
    largest = max(abs(s[p]['v'] or 0) for s in steps for p in ('Guard', 'Center') if s is not at)
    return (at['Guard']['v'] < -at['Guard']['e'] and at['Center']['v'] > at['Center']['e']
            and min(-at['Guard']['v'], at['Center']['v']) > largest)


def _target(f):
    t = f.get('target')
    share = {s['k']: s for s in t['share']} if t else {}
    at = next((s for s in t['steps'] if s['a'] == LIMIT - 1), None) if t else None
    if not at or LIMIT not in share or LIMIT - 1 not in share or None in (at['Guard']['v'], at['Center']['v']):
        return None
    three, four = share[LIMIT - 1], share[LIMIT]
    note = ('Against what the five players on court usually draw, in the same minute of the quarter: guards '
            f"{_plus(at['Guard']['v'])} ±{at['Guard']['e']:.1f} points, centers {_plus(at['Center']['v'])} "
            f"±{at['Center']['e']:.1f}. Positions are estimated from the box scores.")
    card = (f'Share of a team’s fouls on attacking players, by who is fouled, {_seasons(f)}. Positions are estimated from '
            'the box scores.')
    text = (f"Of a team’s fouls on attacking players, {three['Guard']:.1f}% are on guards when it has three fouls in "
            f"the quarter and {four['Guard']:.1f}% when it has four. For centers it is {three['Center']:.1f}% and "
            f"{four['Center']:.1f}%.")
    if not _moves(t['steps']):
        return _part('Who is fouled at the limit', text, note, card)
    return _part('Fouls move from guards to centers', f'{text} No other foul of the quarter changes it as much.', note, card)


def _small(f):
    """Is the balance of nine teams in ten worth under a point a game, lost at one end and gained at the other?"""
    spread, limit = f['spread'], f['limit']
    return bool(spread and limit and limit['v'] is not None and limit['v'] > 0 and spread['lo'] < 0 < spread['hi']
                and max(-spread['lo'], spread['hi']) * limit['v'] < 1)


def _size(f):
    spread, limit = f['spread'], f['limit']
    if not spread or not limit or limit['v'] is None or f['line'] is None:
        return None
    lo, hi = spread['lo'] * limit['v'], spread['hi'] * limit['v']
    start = (f"Teams make about {_whole(f['line'])} free throws a game after the other team’s fifth and later fouls of a "
             'quarter')
    note = 'A balance is a habit, not a mistake: a foul can also stop a basket, and this page does not measure that.'
    card = (f'Points a game, {_seasons(f)}. The ends are those of nine teams in ten. A foul can also stop a basket: that '
            'is not measured.')
    if not _small(f):
        return _part('What the balance is worth', f'{start}. For nine in ten teams the balance is worth between '
                     f'{_signed(lo, 1)} and {_signed(hi, 1)} points a game.', note, card)
    return _part('It decides little', f'{start}, but many of those attacks would have scored anyway. For nine in ten teams, '
                 'playing more or fewer attacks against a team at the limit than their opponents do is worth between '
                 f'{abs(lo):.1f} points a game lost and {hi:.1f} gained.', note, card)


def _most(coaches, sign):
    """(name, clubs compared) of the coach furthest on one side of the average at every one of MIN_CLUBS or more clubs:
    the one whose smallest difference is largest. None when there is nobody."""
    found = []
    for c in coaches:
        mine = [sign * x['v'] for x in c['clubs'] if x['n'] >= MIN_CLUB]
        if len(mine) >= MIN_CLUBS and min(mine) > 0:
            found.append((min(mine), c['name'], len(mine)))
    return max(found, key=lambda x: x[0])[1:] if found else None


def _strength(r):
    return 'strong' if r >= .5 else 'moderate' if r >= .3 else 'weak'


def _habit(f):
    club = f['carry']['club'] if f['carry'] else None
    if not club or club['r'] is None or club['lo'] is None:
        return None
    note = 'Clubs that keep a coach also keep players, so only the same coach at another club is a fair test.'
    card = (f'Attacks a game defended with four or more fouls in the quarter (at the limit), against average, {_seasons(f)}. '
            'By family name; lines show the luck range.')
    over = f"Over {club['coaches']} coaches"
    if club['lo'] <= 0:
        return _part('Coaches and team fouls', f'{over} we find no clear link between one club and the next.', note, card)
    said = []
    for sign, word in ((1, 'more'), (-1, 'fewer')):
        found = _most(f['coaches'], sign)
        if not found:
            continue
        name, n = found
        said.append(f'teams coached by {name} fewer at all {_n(n)}' if word == 'fewer' and said else
                    f'teams coached by {name} defended {word} attacks at the limit than average at all {_n(n)} clubs '
                    'we can compare')
    first = ', and '.join(said)
    first = f'{first[0].upper()}{first[1:]}. ' if first else ''
    return _part('The habit partly moves with the coach', f"{first}{over} the link between one club and the next is "
                 f"{_strength(club['r'])}, but beyond luck.", note, card)


def findings(f):
    """{'lede', 'parts'}: the sentences of the page from the fixed figures. A part without its figures is None."""
    parts = {'price': _price(f), 'value': _value_part(f), 'target': _target(f), 'size': _size(f), 'habit': _habit(f)}
    jump, lede = _jump(f), None
    if jump:
        fourth, fifth = jump
        if fifth >= 2 * fourth and fifth >= 75:
            lede = 'From a team’s fifth foul in a quarter, most personal fouls bring two free throws.'
            if _clean_step(f) and _small(f):
                lede += (f" Once a team has four, an attack against it is worth about {_signed(f['limit']['v'], 2)} points "
                         'more, which adds up to little over a game.')
        else:
            lede = (f'From a team’s fifth foul in a quarter, {_whole(fifth)}% of personal fouls bring two free throws.')
    return {'lede': lede, 'parts': parts}
