"""A club's story: a few sentences written from its numbers (pure functions).

Each rule turns the club's data into facts {kind, season, weight, text}; `story` keeps the strongest ones and puts them
in time order. Texts carry tokens the page fills in: {t:CODE} a club, {p:code} a player, {c:code} a coach, {s:2012} a
season. In the rules @ stands for the club itself, which becomes its name and "the club" in turn.

club = {code, rows (clubs.season_rows), leaders (clubs.leaders), finals ({season: {winner, loser, score: [w, l], best_of
of a final series, whose score is wins}}),
current (season), active (plays in it), names ({coach code: name})}

A row with `comp` is a season of the SuproLeague, and a sentence about it says so; `finals` then has its final.
"""
import re

from clubs import LAST_TOP16, ORDER, STOPPED
from season_config import FIBA_SEASONS, FIRST_BOX_SEASON
from season_formats import SERIES_FINAL, has_round_of_16
from story_text import _and, _count, _n, _nth, _s, _t, _wl, since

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
LONG = 2                # added for each season of a playoff run and each Final Four of a club with finals
MAX_RUN = WEIGHTS['scorer'] - 1         # however long the run
MAX_FF_TOTAL = MAX_RUN - 1

FIRST = ('return', 'swing')     # told before the season's other sentences

STAGE = {'title': 'the title', 'final': 'the final', 'ff': 'the Final Four', 'po': 'the playoffs', 'pi': 'the play-in',
         'ts': 'the Top 16'}
ORDINALS = ['', 'first', 'second', 'third', 'fourth', 'fifth']
SERIES_STAGE = {'ts': 'the round of 16', 'po': 'the quarterfinals', 'ff': 'the semifinals'}     # as that season had them
KNOCKOUT_STAGE = {'ts': 'the round of 16', 'po': 'the quarterfinals'}     # the SuproLeague and FIBA's seasons


def _series_year(r):
    """Is it the EuroLeague's season with a final series? The SuproLeague of that year had a Final Four."""
    return r['season'] == SERIES_FINAL and not r.get('comp')


def _stage(finish, *rows):
    """The name of the stage `finish` in the seasons of these rows, None for one that has none."""
    words = [SERIES_STAGE if _series_year(r) else KNOCKOUT_STAGE if r.get('comp') or r['season'] in FIBA_SEASONS else STAGE
             for r in rows]
    names = {w.get(finish, STAGE.get(finish)) for w in words}
    if len(names) == 1:
        return names.pop()
    return 'the last 16' if finish == 'ts' else STAGE.get(finish)    # a round of 16 in one season, a Top 16 in another


def _since(club):
    """'since ...' the start of the data: the first season that has a final, no later than the box scores start."""
    return since(min([FIRST_BOX_SEASON, *club['finals']]))


def _the_league(r):
    return 'the SuproLeague' if r.get('comp') else 'the league'


def _name_of(r):
    """The row's season after "the": '{s:2000} SuproLeague', else the season alone."""
    return _s(r['season']) + (' SuproLeague' if r.get('comp') else '')


def _in(r):
    """The row's season after "in", "from" or "to"."""
    return ('the ' if r.get('comp') else '') + _name_of(r)


# ── The club's own wording ──────────────────────────────────────────────────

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
    an end of their own (stopped, expelled, in progress) are not compared, nor seasons of two competitions: a rating is
    against its own competition's average. So FIBA's last season is not compared with the first of the league's either,
    when the competition split and changed hands."""
    pairs = []
    done = _done(club)
    for a, b in zip(done, done[1:]):
        if b['season'] != a['season'] + 1 or a.get('comp') != b.get('comp') or (a['season'] in FIBA_SEASONS) != (
                b['season'] in FIBA_SEASONS):
            continue
        if None in (a['rating'], b['rating']) or 'stopped' in (a['finish'], b['finish']):
            continue
        change = b['rating'] - a['rating']
        record = b['w'] / b['gp'] - a['w'] / a['gp']
        stages = ORDER[b['finish']] - ORDER[a['finish']]
        rise = change >= MIN_RISE and record > 0 and stages > 0
        fall = change <= -MIN_FALL and record < 0 and ORDER[a['finish']] >= ORDER['po'] > ORDER[b['finish']]
        if rise or fall:
            pairs.append((abs(change), b['season'], a, b))
    return max(pairs, key=lambda p: p[:2])[2:] if pairs else None


def _bad_year(club, r):
    """[the season before `r`] when `r` is the season of the club's big rise, else []."""
    swing = _swing(club)
    return [swing[0]] if swing and swing[1] is r and r['rating'] > swing[0]['rating'] else []


def _after(club, r):
    """', a year after going 7-23' or ''. The fact is then `about` that season too."""
    return ''.join(f', a year after going {_wl(a)}' for a in _bad_year(club, r))


def _seasons(rows):
    return [r['season'] for r in rows]


# ── Rules ────────────────────────────────────────────────────────────────────

def _fact(kind, season, text, weight=None, about=(), instead=None):
    """`season` = where the sentence belongs in time (its last season), None for the club's whole history; `about` =
    seasons it tells about without naming them; `instead` = a text that names fewer seasons, for when `text` would
    mention one too often."""
    return {'kind': kind, 'season': season, 'text': text, 'weight': WEIGHTS[kind] if weight is None else weight,
            'about': _named(text) | set(about), 'instead': instead}


def _named(text):
    return {int(s) for s in re.findall(r'\{s:(\d+)\}', text)}


def _beat(club, r):
    """('beating', '{t:BBB} 80-70', 'final') of the final the club won, 'final series' for one; None when the final is
    unknown."""
    f = club['finals'].get(r['season'])
    if not f:
        return None
    a, b = f['score']
    series = f.get('best_of')
    verb = 'edging' if not series and a - b <= CLOSE_FINAL else 'beating'
    return verb, f"{_t(f['loser'])} {a}-{b}", 'final series' if series else 'final'


def _one_title(club, r, before):
    """before = the club's earlier title seasons (since the data starts)."""
    won = ['won the title', 'was champion again'][len(before)] if len(before) < 2 else 'won another title'
    text = f"@ {won} in {_in(r)}"
    if r['rank'] and r['rank'] >= SHOWN_RANK:
        text += f" with only the {_nth(r['rank'])}-best rating in {_the_league(r)}"
    after, beat, coach = _after(club, r), _beat(club, r), _coach(club, r)
    text += after + (f', {beat[0]} {beat[1]} in the {beat[2]}' if beat else '')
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
        parts.append((f"{verb}{beat[1]} in the {_name_of(r)} {beat[2]}" if beat else f"in {_in(r)}") + ('' if same else c))
    text += ', ' + _and(parts)
    low = [(i, r['rank']) for i, r in enumerate(run, 1) if r['rank'] and r['rank'] >= SHOWN_RANK]
    if any(run[i - 1].get('comp') for i, _ in low):      # each rank in its own competition
        text += ', ' + _and([f'the {ORDINALS[i]} with only the {_nth(k)}-best rating in {_the_league(run[i - 1])}'
                             for i, k in low])
    elif len(low) == n:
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
        yield _fact('title', run[-1]['season'], text, about=_seasons(_bad_year(club, run[0])) if len(run) == 1 else ())


def _finals_lost(club):
    lost = _got_to(club, 'final')
    if not lost:
        return
    r, finals, about = lost[-1], club['finals'], ()
    won = [t['season'] for t in _got_to(club, 'title')]
    if len(lost) == 1:
        back = any(s < r['season'] for s in won)
        text = f"@ {'was back in' if back else 'reached'} the final in {_in(r)}{_coach(club, r)}"
        if r['season'] in finals:
            a, b = finals[r['season']]['score']
            what = 'the final series ' if finals[r['season']].get('best_of') else ''
            text += f", losing {what}{a}-{b} to {_t(finals[r['season']]['winner'])}"
        text += _after(club, r)
        about = _seasons(_bad_year(club, r))
    else:
        text = f"@ {'also ' if any(s < r['season'] for s in won) else ''}lost {_n(len(lost))} finals: " + _and(
            [(f"to {_t(finals[x['season']]['winner'])} " if x['season'] in finals else '') + f"in {_in(x)}" for x in lost])
    yield _fact('final', r['season'], text + '.', about=about)


def _only_this_season(club):
    """Is the current season the club's only one? The last sentence says how far it got."""
    return _seasons(club['rows']) == [club['current']]


def _final_fours(club):
    """Final Fours that did not lead to a final; many of them are counted together with those that did."""
    only = _got_to(club, 'ff')
    finals = _got_to(club, 'final', 'title')
    if not only or _only_this_season(club):
        return
    last, n = only[-1], len(only) + len(finals)
    weight = min(WEIGHTS['ff_total'] + LONG * n, MAX_FF_TOTAL) if finals else None
    about = ()
    if len(only) > MAX_LISTED:
        last = max([last] + finals, key=lambda r: r['season'])
        if any(map(_series_year, only + finals)):          # no Final Four to count that season
            was = 'has been' if club['active'] else 'was'
            text = f'@ {was} among the last four {_n(n)} times {_since(club)}'
            if finals:
                text += f', reaching the final in {_n(len(finals))} of them'
        else:
            text = f"@ {'has ' if club['active'] else ''}reached {_n(n)} Final Fours {_since(club)}"
            if finals:
                text += f', and the final in {_n(len(finals))} of them'
    else:
        # each title has a sentence of its own, the finals lost share one at the latest of them
        told = _seasons(_got_to(club, 'title') + _got_to(club, 'final')[-1:])
        also = 'also ' if any(s < last['season'] for s in told) else ''
        listed = _and([_in(r) for r in only])
        if len(only) == 1 and _series_year(only[0]):
            text = f'@ {also}reached the semifinals in {listed}'
        elif any(map(_series_year, only)):
            text = f'@ was {also}among the last four in {listed}'
        elif n == 1:
            text = f"@ reached its only Final Four {_since(club)} in {listed}"
        else:
            text = f'@ {also}reached the Final Four in {listed}'
        if len(only) == 1:
            text += _coach(club, last) + _after(club, last)
            about = _seasons(_bad_year(club, last))
    yield _fact('ff', last['season'], text + '.', weight, about)


def _furthest(club):
    """For clubs without a Final Four: how far they got."""
    if _got_to(club, 'ff', 'final', 'title') or _only_this_season(club):
        return
    for stage in ('po', 'pi', 'ts'):
        top = _got_to(club, stage)
        if top:
            break
    before = [r for r in club['rows'] if r['season'] != club['current']]
    if len(before) == 1 and before[0]['finish'] != 'expelled' and top in ([], before):
        yield _only_season(club, before[0], len(club['rows']) > 1)
    elif top:
        yield _furthest_stage(club, stage, top)
    else:
        yield from _regular_seasons(club)


def _only_season(club, r, back):
    """The one season of a club, or the one before this season (`back`)."""
    season, stage = _in(r), _stage(r['finish'], r)
    played = f"@ played in {season}" if r.get('comp') else f'@ played in the EuroLeague in {season}'
    if r['finish'] == 'stopped':
        text = f"@ went {_wl(r)} in {season}" if back else f'{played}, going {_wl(r)}'
        text += ' before the season was stopped'
    elif back:
        text = f'@ went {_wl(r)} in {season} and ' + (f'reached {stage}' if stage else _out(r))
    else:
        text = (f'{played}, going {_wl(r)} and '
                + (f'reaching {stage}' if stage else 'out in the regular season'))
    return _fact('furthest', r['season'], text + _one_win_short([r]) + '.')


def _one_win_short(top):
    """Which of the playoff seasons `top` ended with a loss in the deciding game of the series. Not told for a season whose
    playoff record also holds a round of 16."""
    close = [r for r in top if r['finish'] == 'po' and not has_round_of_16(r['season'], r.get('comp'))
             and r['po'][1] - r['po'][0] == 1]
    if not close:
        return ''
    if len(top) == len(close) <= 2:
        return ', one win short of the Final Four' + (' both times' if len(top) == 2 else '')
    return f", and in {_and([_in(r) for r in close[-MAX_LISTED:]])} it was one win short of the Final Four"


def _furthest_stage(club, stage, top):
    went, was = ('has gone', 'is') if club['active'] else ('went', 'was')
    text = f'The furthest @ {went} {_since(club)} {was} {_stage(stage, *top)}, '
    if len(top) > MAX_LISTED:
        text += f"reached {_n(len(top))} times, most recently in {_in(top[-1])}"
    else:
        text += f"in {_and([_in(r) for r in top])}"
    return _fact('furthest', top[-1]['season'], text + _one_win_short(top) + '.')


def _regular_seasons(club):
    """For clubs that never got further. The stopped season counts like the others."""
    over = [r for r in _done(club) if r['finish'] != 'expelled']
    if not over:
        return
    if club['active']:
        best = max(over, key=lambda r: (r['w'] / r['gp'], r['season']))
        same = [r for r in over if (r['w'], r['l']) == (best['w'], best['l'])][-MAX_LISTED:]
        when = 'before this season' if _open(club) else 'in that time'
        text = (f'{_since(club).capitalize()} @ has not gone past the regular season; its best record {when} is {_wl(best)}, in '
                + _and([_in(r) + (' (stopped early)' if r['finish'] == 'stopped' else '') for r in same]))
    else:
        w, gp = sum(r['w'] for r in over), sum(r['gp'] for r in over)
        if not any(r.get('comp') for r in over):
            text = (f'played in the EuroLeague in {_and([_s(s) for s in _seasons(over)])}' if len(over) <= MAX_LISTED else
                    f'played {_n(len(over))} EuroLeague seasons {_since(club)}')
        elif len(over) <= MAX_LISTED:
            text = 'played in ' + _and([f"the {_name_of(r)}" + ('' if r.get('comp') else ' EuroLeague') for r in over])
        else:
            text = f'played {_n(len(over))} seasons in the EuroLeague and the SuproLeague {_since(club)}'
        text = f'@ {text} without getting past the regular season, winning {w} of {_count(gp, "game")}'
    yield _fact('furthest', over[-1]['season'], text + '.')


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
    by = {r['season']: r for r in club['rows']}
    in_a_row = f'reached the playoffs {_n(n)} seasons in a row'
    when = _and([f'from {_in(by[r[0]])} to {_in(by[r[-1]])}' for r in longest])
    stopped = ''
    if any(r[0] < STOPPED < r[-1] for r in longest):
        stopped = f', not counting {_s(STOPPED)}, which was stopped before the playoffs'
    goes_on = club['active'] and len(longest) == 1 and longest[0] is runs[-1]
    yield _fact('run', longest[-1][-1], f'@ {in_a_row}{times}, {when}{stopped}.', min(WEIGHTS['run'] + LONG * n, MAX_RUN),
                instead=f'@ has {in_a_row}{stopped}.' if goes_on else None)


def _return(club):
    rows = club['rows'][::-1]
    gaps = [(b['season'] - a['season'] - 1, b['season'], b) for a, b in zip(rows, rows[1:])]
    # "returned to the EuroLeague" needs a season in it before the absence
    gaps = [g for g in gaps if not g[2].get('comp') and not all(x.get('comp') for x in rows if x['season'] < g[1])]
    away, season, r = max(gaps, key=lambda g: g[:2], default=(0, None, None))
    if away < MIN_AWAY or (len(rows) == 2 and season != club['current']):     # those two are already listed
        return
    text = f'@ returned to the EuroLeague in {_s(season)} after {_n(away)} seasons away'
    if r['reached'] and ORDER[r['reached']] >= ORDER['po']:
        text += f" and went straight to {_stage(r['reached'], r)}"
    yield _fact('return', season, text + '.')


def _rise_or_fall(club):
    swing = _swing(club)
    if not swing:
        return
    a, b = swing
    if b['rating'] > a['rating']:
        text = f"@ went from {_wl(a)} in {_in(a)} to {_wl(b)} and {_stage(b['finish'], b)} a year later."
    else:
        text = f"@ went from {_stage(a['finish'], a)} in {_in(a)} to {_wl(b)} and no playoffs a year later."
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
    """The player with the most points for the club, or the two who share the lead."""
    top = [p for p in club['leaders'].get('pts', []) if p['v'] == club['leaders']['pts'][0]['v']]
    if len(top) not in (1, 2):
        return
    who, points = _and(['{p:%s}' % p['code'] for p in top]), top[0]['v']
    games = _count(top[0]['gp'], 'game')
    if len(club['rows']) == 1:
        playing = club['rows'][0]['finish'] == 'playing'
        verb = 'led' if not playing else 'leads' if len(top) == 1 else 'lead'
        text = f"{who} {verb} the team with {_count(points, 'point')} " + (f'in {games}' if len(top) == 1 else 'each')
    else:
        have = club['active'] and all(p['l'] == club['current'] for p in top)
        if len(top) == 1:
            text = f"{who} {'has ' if have else ''}scored more points for @ than anyone else {_since(club)}: {points:,} in {games}"
        else:
            text = f"{who} {'have ' if have else ''}each scored {_count(points, 'point')} for @, more than anyone else {_since(club)}"
    yield _fact('scorer', None, text + '.')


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
    and the current season last. Every title is told, past MAX_FACTS too. A season is told about in at most MAX_MENTIONS
    of them. [] under MIN_FACTS."""
    facts = sorted((f for rule in RULES for f in rule(club)), key=lambda f: -f['weight'])
    named = {s for f in facts if f['kind'] in ('title', 'final', 'ff', 'furthest') for s in f['about']}
    facts = [f for f in facts if f['kind'] != 'swing' or f['season'] not in named]      # it would only repeat them
    now = _now(club)
    kept = [now] if now else []
    for f in facts:
        told = [s for k in kept for s in k['about']]

        def fits(about):
            return all(told.count(s) < MAX_MENTIONS for s in about)
        if not fits(f['about']) and f['instead']:
            f = {**f, 'text': f['instead'], 'about': _named(f['instead'])}
        if (len(kept) < MAX_FACTS or f['kind'] == 'title') and fits(f['about']):
            kept.append(f)
    if len(kept) < MIN_FACTS:
        return []
    kept.sort(key=lambda f: (f is now, f['season'] is None, f['season'] or 0, f['kind'] not in FIRST, -f['weight']))
    return [{k: f[k] for k in ('kind', 'season', 'text')} for f in _name(kept, club['code'])]
