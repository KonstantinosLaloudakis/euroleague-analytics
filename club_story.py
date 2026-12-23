"""A club's story: a few sentences written from its numbers (pure functions).

Each rule turns the club's data into facts {kind, season, weight, text}; `story` keeps the strongest ones and puts them
in time order. Texts carry tokens the page fills in: {t:CODE} a club, {p:code} a player, {c:code} a coach, {s:2012} a
season. In the rules @ stands for the club itself, which becomes its name and "the club" in turn.

club = {code, rows (clubs.season_rows), leaders (clubs.leaders), finals ({season: {winner, loser, score: [w, l]}}),
current (season), active (plays in it), names ({coach code: name})}
"""
import re

from clubs import LAST_TOP16, ORDER, STOPPED
from season_config import FIRST_SEASON, season_label

SINCE = f'since {season_label(FIRST_SEASON)}'

MAX_FACTS = 7
MIN_FACTS = 2
MAX_MENTIONS = 2        # sentences a season may appear in
MIN_RUN = 4             # playoff seasons in a row
MIN_AWAY = 2            # seasons missed before a return
MIN_RISE = 5.0          # rating points between two seasons in a row
MIN_FALL = 8.0
TOP_AT_STOP = 3
MIN_RATED = 5           # games before this season's rating rank means something
SHOWN_RANK = 3          # a champion's rating rank is told from here down
CLOSE_FINAL = 3         # points
MAX_LISTED = 3          # seasons listed in one sentence
MAIN_COACH = 0.75       # share of the season's games a coach needs to be named for it

WEIGHTS = {'title': 100, 'expelled': 95, 'final': 90, 'ff': 85, 'furthest': 80, 'scorer': 73, 'stopped': 60,
           'return': 58, 'swing': 55, 'ff_total': 50, 'run': 50}
LONG = 2                # added for each season of a playoff run and each of many Final Fours

FIRST = ('return', 'swing')     # told before the season's other sentences

STAGE = {'title': 'the title', 'final': 'the final', 'ff': 'the Final Four', 'po': 'the playoffs', 'pi': 'the play-in',
         'ts': 'the Top 16'}
WORDS = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten']
ORDINALS = ['', 'first', 'second', 'third', 'fourth', 'fifth']


# ── Wording ──────────────────────────────────────────────────────────────────

def _s(season):
    return '{s:%d}' % season


def _t(code):
    return '{t:%s}' % code


def _n(n):
    return WORDS[n] if n < len(WORDS) else str(n)


def _nth(n):
    """1 -> '1st', 12 -> '12th'."""
    return f"{n}{'th' if n % 100 in (11, 12, 13) else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _count(n, word):
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def _and(items):
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def _wl(r):
    return f"{r['w']}-{r['l']}"


def _out(r):
    """How a season without playoffs ended, after "and"."""
    return 'missed the playoffs' if r['season'] > LAST_TOP16 else 'went out in the regular season'


# ── The club's seasons ───────────────────────────────────────────────────────

def _coach(club, r):
    """' under {c:X}' for the coach of (nearly) the whole season, else ''."""
    for c in r['coaches']:
        if c['gp'] >= MAIN_COACH * r['gp'] and club['names'].get(c['code']):
            return ' under {c:%s}' % c['code']
    return ''


def _open(club):
    """Is the current season still without a champion?"""
    now = club['current']
    return now not in club['finals'] and not any(r['season'] == now and r['finish'] in ('title', 'final') for r in club['rows'])


def _done(club):
    """The seasons that are over for everyone, oldest first."""
    return [r for r in club['rows'][::-1] if r['season'] != club['current'] or not _open(club)]


def _got_to(club, *stages):
    """Seasons whose furthest stage is one of `stages`, oldest first, the current one included."""
    return [r for r in club['rows'][::-1] if r['reached'] in stages]


def _swing(club):
    """(before, after): of two seasons in a row, the biggest rise in rating that came with a better record and a better
    finish, or the biggest fall that did the opposite and cost the playoffs. None without one. Seasons without a rating or
    an end of their own (stopped, expelled, in progress) are not compared."""
    pairs = []
    done = _done(club)
    for a, b in zip(done, done[1:]):
        if b['season'] != a['season'] + 1 or None in (a['rating'], b['rating']) or 'stopped' in (a['finish'], b['finish']):
            continue
        change = b['rating'] - a['rating']
        record = b['w'] / b['gp'] - a['w'] / a['gp']
        stages = ORDER[b['finish']] - ORDER[a['finish']]
        rise = change >= MIN_RISE and record > 0 and stages > 0
        fall = change <= -MIN_FALL and record < 0 and ORDER[a['finish']] >= ORDER['po'] > ORDER[b['finish']]
        if rise or fall:
            pairs.append((abs(change), b['season'], a, b))
    return max(pairs, key=lambda p: p[:2])[2:] if pairs else None


def _after(club, r):
    """', a year after going 7-23' when `r` is the season of the club's big rise, else ''."""
    swing = _swing(club)
    return f', a year after going {_wl(swing[0])}' if swing and swing[1] is r and r['rating'] > swing[0]['rating'] else ''


# ── Rules ────────────────────────────────────────────────────────────────────

def _fact(kind, season, text, weight=None, about=()):
    """`season` = where the sentence belongs in time (its last season), None for the club's whole history; `about` =
    seasons it tells about without naming them."""
    return {'kind': kind, 'season': season, 'text': text, 'weight': WEIGHTS[kind] if weight is None else weight,
            'about': {int(s) for s in re.findall(r'\{s:(\d+)\}', text)} | set(about)}


def _beat(club, r):
    """('beating', '{t:BBB} 80-70') of the final the club won; None when the final is unknown."""
    f = club['finals'].get(r['season'])
    if not f:
        return None
    a, b = f['score']
    return 'edging' if a - b <= CLOSE_FINAL else 'beating', f"{_t(f['loser'])} {a}-{b}"


def _one_title(club, r, before):
    """before = the club's earlier title seasons (since the data starts)."""
    won = ['won the title', 'was champion again'][len(before)] if len(before) < 2 else 'won another title'
    text = f"@ {won} in {_s(r['season'])}"
    if r['rank'] and r['rank'] >= SHOWN_RANK:
        text += f" with only the {_nth(r['rank'])}-best rating in the league"
    after, beat, coach = _after(club, r), _beat(club, r), _coach(club, r)
    text += after + (f', {beat[0]} {beat[1]} in the final' if beat else '')
    if coach and coach in [_coach(club, b) for b in before]:
        coach = ', again' + coach
    elif coach and after and not beat:
        coach = ',' + coach
    return text + coach + '.'


def _titles_in_a_row(club, run):
    n = len(run)
    coach = [_coach(club, r) for r in run]
    same = coach[0] if len(set(coach)) == 1 else ''
    text = '@ won ' + ('back-to-back titles' if n == 2 else f'{_n(n)} titles in a row') + same
    parts, last = [], None
    for r, c in zip(run, coach):
        beat = _beat(club, r)
        verb = f'{beat[0]} ' if beat and beat[0] != last else ''
        last = beat[0] if beat else last
        parts.append((f"{verb}{beat[1]} in the {_s(r['season'])} final" if beat else f"in {_s(r['season'])}") + ('' if same else c))
    text += ', ' + _and(parts)
    low = [(i, r['rank']) for i, r in enumerate(run, 1) if r['rank'] and r['rank'] >= SHOWN_RANK]
    if len(low) == n:
        text += f", with only the {_and([_nth(k) + '-' for _, k in low[:-1]] + [_nth(low[-1][1]) + '-best'])} ratings in the league"
    elif low:
        text += ', ' + _and([f'the {ORDINALS[i]} with only the {_nth(k)}-best rating' for i, k in low]) + ' in the league'
    return text + '.'


def _titles(club):
    runs = []
    for r in _got_to(club, 'title'):
        if runs and r['season'] == runs[-1][-1]['season'] + 1:
            runs[-1].append(r)
        else:
            runs.append([r])
    before = []
    for run in runs:
        text = _one_title(club, run[0], before) if len(run) == 1 else _titles_in_a_row(club, run)
        before += run
        yield _fact('title', run[-1]['season'], text)


def _finals_lost(club):
    lost = _got_to(club, 'final')
    if not lost:
        return
    r, finals = lost[-1], club['finals']
    won = [t['season'] for t in _got_to(club, 'title')]
    if len(lost) == 1:
        back = any(s < r['season'] for s in won)
        text = f"@ {'was back in' if back else 'reached'} the final in {_s(r['season'])}{_coach(club, r)}"
        if r['season'] in finals:
            a, b = finals[r['season']]['score']
            text += f", losing {a}-{b} to {_t(finals[r['season']]['winner'])}"
        text += _after(club, r)
    else:
        text = f"@ {'also ' if any(s < r['season'] for s in won) else ''}lost {_n(len(lost))} finals: " + _and(
            [(f"to {_t(finals[x['season']]['winner'])} " if x['season'] in finals else '') + f"in {_s(x['season'])}" for x in lost])
    yield _fact('final', r['season'], text + '.')


def _final_fours(club):
    """Final Fours that did not lead to a final; many of them are counted together with those that did."""
    only = _got_to(club, 'ff')
    finals = _got_to(club, 'final', 'title')
    if not only:
        return
    last = only[-1]
    if len(only) > MAX_LISTED:
        n = len(only) + len(finals)
        text = f"@ {'has ' if club['active'] else ''}reached {_n(n)} Final Fours {SINCE}"
        if finals:
            text += f', and the final in {_n(len(finals))} of them'
        yield _fact('ff', max(r['season'] for r in only + finals), text + '.', WEIGHTS['ff_total'] + LONG * n if finals else None)
    elif len(only) == 1 and not finals:
        yield _fact('ff', last['season'], f"@ reached its only Final Four {SINCE} in {_s(last['season'])}{_coach(club, last)}"
                                          f'{_after(club, last)}.')
    else:
        # each title has a sentence of its own, the finals lost share one at the latest of them
        told = [r['season'] for r in _got_to(club, 'title')] + [r['season'] for r in _got_to(club, 'final')[-1:]]
        also = 'also ' if any(s < last['season'] for s in told) else ''
        text = f"@ {also}reached the Final Four in {_and([_s(r['season']) for r in only])}"
        yield _fact('ff', last['season'], text + (_coach(club, last) + _after(club, last) if len(only) == 1 else '') + '.')


def _furthest(club):
    """For clubs without a Final Four: how far they got."""
    if _got_to(club, 'ff', 'final', 'title'):
        return
    for stage in ('po', 'pi', 'ts'):
        top = _got_to(club, stage)
        if top:
            break
    now = [r for r in club['rows'] if r['season'] == club['current']]
    over = [r for r in _done(club) if r['finish'] not in ('stopped', 'expelled')]
    if len(club['rows']) - len(now) == 1 and over and (not top or top == over) and not (now and over[0] in now):
        yield _only_season(club, over[0], bool(now))
    elif top:
        yield _furthest_stage(club, stage, top)
    elif over:
        yield _regular_seasons(club, over)


def _only_season(club, r, back):
    """The one season of a club, or the one before this season (`back`)."""
    if back:
        text = f"@ went {_wl(r)} in {_s(r['season'])} and " + (_out(r) if r['finish'] == 'rs' else f"reached {STAGE[r['finish']]}")
    else:
        end = 'out in the regular season' if r['finish'] == 'rs' else f"reaching {STAGE[r['finish']]}"
        text = f"@ played in the Euroleague in {_s(r['season'])}, going {_wl(r)} and {end}"
    return _fact('furthest', r['season'], text + _one_win_short([r]) + '.')


def _one_win_short(top):
    """Which of the playoff seasons `top` ended with a loss in the deciding game of the series."""
    close = [r for r in top if r['finish'] == 'po' and r['po'][1] - r['po'][0] == 1]
    if not close:
        return ''
    if len(top) == len(close) <= 2:
        return ', one win short of the Final Four' + (' both times' if len(top) == 2 else '')
    return f", and in {_and([_s(r['season']) for r in close[-MAX_LISTED:]])} it was one win short of the Final Four"


def _furthest_stage(club, stage, top):
    went, was = ('has gone', 'is') if club['active'] else ('went', 'was')
    text = f'The furthest @ {went} {SINCE} {was} {STAGE[stage]}, '
    if len(top) > MAX_LISTED:
        text += f"reached {_n(len(top))} times, most recently in {_s(top[-1]['season'])}"
    else:
        text += f"in {_and([_s(r['season']) for r in top])}"
    return _fact('furthest', top[-1]['season'], text + _one_win_short(top) + '.')


def _regular_seasons(club, over):
    last = over[-1]['season']
    if club['active']:
        best = max(over, key=lambda r: (r['w'] / r['gp'], r['season']))
        same = [r for r in over if (r['w'], r['l']) == (best['w'], best['l'])][-MAX_LISTED:]
        text = (f"{SINCE[0].upper()}{SINCE[1:]} @ has not gone past the regular season; its best record in that time is "
                f"{_wl(best)}, in {_and([_s(r['season']) for r in same])}")
    else:
        w, gp = sum(r['w'] for r in over), sum(r['gp'] for r in over)
        when = _and([_s(r['season']) for r in over]) if len(over) <= MAX_LISTED else f'{_n(len(over))} seasons {SINCE}'
        times = 'both times' if len(over) == 2 else 'each time'
        text = f'@ played in the Euroleague in {when}, going out in the regular season {times} and winning {w} of {_count(gp, "game")}'
    return _fact('furthest', last, text + '.')


def _runs(club):
    """Every run of playoff seasons, [[season, ...]]. The stopped season neither breaks a run nor adds to it, and neither
    does a season in progress that has not got that far."""
    runs, last = [[]], None
    for r in club['rows'][::-1]:
        if last is not None and r['season'] != last + 1:
            runs.append([])
        last = r['season']
        if r['reached'] and ORDER[r['reached']] >= ORDER['po']:
            runs[-1].append(r['season'])
        elif r['finish'] not in ('stopped', 'playing'):
            runs.append([])
    return runs


def _playoff_run(club):
    runs = _runs(club)
    n = max(map(len, runs))
    if n < MIN_RUN:
        return
    longest = [r for r in runs if len(r) == n]
    times = {1: '', 2: ' twice'}.get(len(longest), f' {_n(len(longest))} times')
    text = f'@ reached the playoffs {_n(n)} seasons in a row{times}, ' + _and([f'from {_s(r[0])} to {_s(r[-1])}' for r in longest])
    if any(r[0] < STOPPED < r[-1] for r in longest):
        text += f', not counting {_s(STOPPED)}, which was stopped before the playoffs'
    yield _fact('run', longest[-1][-1], text + '.', WEIGHTS['run'] + LONG * n)


def _return(club):
    rows = club['rows'][::-1]
    gaps = [(b['season'] - a['season'] - 1, b['season'], b) for a, b in zip(rows, rows[1:])]
    away, season, r = max(gaps, key=lambda g: g[:2], default=(0, None, None))
    if away < MIN_AWAY or (len(rows) == 2 and season != club['current']):     # those two are already listed
        return
    text = f'@ returned to the Euroleague in {_s(season)} after {_n(away)} seasons away'
    if r['reached'] and ORDER[r['reached']] >= ORDER['po']:
        text += f" and went straight to {STAGE[r['reached']]}"
    yield _fact('return', season, text + '.')


def _rise_or_fall(club):
    swing = _swing(club)
    if not swing:
        return
    a, b = swing
    if b['rating'] > a['rating']:
        text = f"@ went from {_wl(a)} in {_s(a['season'])} to {_wl(b)} and {STAGE[b['finish']]} a year later."
    else:
        text = f"@ went from {STAGE[a['finish']]} in {_s(a['season'])} to {_wl(b)} and no playoffs a year later."
    yield _fact('swing', b['season'], text, about=[b['season']])


def _stopped(club):
    for r in club['rows']:
        if r['finish'] == 'stopped' and r['place'] and r['place'] <= TOP_AT_STOP:
            place = 'top of' if r['place'] == 1 else f"{_nth(r['place'])} in"
            yield _fact('stopped', r['season'], f"@ was {place} the table at {_wl(r)} when the {_s(r['season'])} season was "
                                                'stopped, with no playoffs and no champion.')


def _expelled(club):
    for r in club['rows']:
        if r['finish'] == 'expelled':
            yield _fact('expelled', r['season'], f"The league expelled @ during {_s(r['season'])} and annulled its results, "
                                                 f'which stood at {_wl(r)}.')


def _scorer(club):
    if not club['leaders'].get('pts'):
        return
    p = club['leaders']['pts'][0]
    who, games = '{p:%s}' % p['code'], _count(p['gp'], 'game')
    still = club['active'] and p['l'] == club['current']
    if len(club['rows']) == 1:
        text = f"{who} {'leads' if still else 'led'} the team with {_count(p['v'], 'point')} in {games}."
    else:
        text = f"{who} {'has ' if still else ''}scored more points for @ than anyone else {SINCE}: {p['v']:,} in {games}."
    yield _fact('scorer', None, text)


def _now(club):
    """The current season: "so far" while the club is in it, what happened once it is out."""
    r = next((r for r in club['rows'] if r['season'] == club['current']), None)
    if r is None or not club['active']:
        return None
    season, reached = _s(r['season']), r['reached']
    if r['finish'] == 'playing':
        text = f'@ is {_wl(r)} so far in {season}'
        if reached in ('pi', 'po', 'ff'):
            text += f' and in {STAGE[reached]}'
    else:
        end = {'rs': _out(r), 'pi': 'lost in the play-in', 'po': 'lost in the playoffs',
               'ff': 'lost its Final Four semifinal'}.get(r['finish'])      # a final has its own sentence
        text = f'@ went {_wl(r)} in {season}' + (f' and {end}' if end else '')
    if r['rank'] and r['gp'] >= MIN_RATED:
        text += f", {_nth(r['rank'])} in the league by rating"
    return _fact('now', r['season'], text + '.', 0)


RULES = [_titles, _finals_lost, _final_fours, _furthest, _playoff_run, _return, _rise_or_fall, _stopped, _expelled, _scorer]


# ── The story ────────────────────────────────────────────────────────────────

def _name(facts, code):
    """Replace @ with the club's name and "the club" in turn, the name first."""
    turn = 0
    for f in facts:
        if '@' in f['text']:
            club = _t(code) if turn % 2 == 0 else 'the club'
            text = f['text'].replace('@', club)
            f['text'] = text[0].upper() + text[1:]
            turn += 1
    return facts


def story(club):
    """[{kind, season, text}]: up to MAX_FACTS sentences, the strongest ones in time order, the leading scorer near the end
    and the current season last. A season is told about in at most MAX_MENTIONS of them. [] under MIN_FACTS."""
    facts = sorted((f for rule in RULES for f in rule(club)), key=lambda f: -f['weight'])
    named = {s for f in facts if f['kind'] in ('title', 'final', 'ff', 'furthest') for s in f['about']}
    facts = [f for f in facts if f['kind'] != 'swing' or f['season'] not in named]      # it would only repeat them
    now = _now(club)
    kept = [now] if now else []
    for f in facts:
        told = [s for k in kept for s in k['about']]
        if len(kept) < MAX_FACTS and all(told.count(s) < MAX_MENTIONS for s in f['about']):
            kept.append(f)
    if len(kept) < MIN_FACTS:
        return []
    kept.sort(key=lambda f: (f is now, f['season'] is None, f['season'] or 0, f['kind'] not in FIRST, -f['weight']))
    return [{k: f[k] for k in ('kind', 'season', 'text')} for f in _name(kept, club['code'])]
