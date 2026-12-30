"""A season in short: up to MAX_FACTS sentences written from its numbers (pure functions), with the tokens of the club stories.

Each rule turns the season's data into facts {kind, season, weight, text}. `summary` keeps the strongest and leaves them in the
order of RULES, which is the reading order.

data = {season, comp ('S' for the SuproLeague, else absent), status (seasons.status), teams (seasons.teams),
finals ({season: seasons.final} of every season with one),
scorers (seasons.scorers), regular (clubs.regular_records; only needed while the season is in progress)}
"""
from club_story import CLOSE_FINAL, MAX_LISTED, MIN_RATED, SHOWN_RANK
from clubs import LAST_TOP16
from season_config import FIRST_BOX_SEASON, season_label
from season_formats import SERIES_FINAL, has_round_of_16
from story_text import _and, _count, _n, _nth, _t, _wl, since

MAX_FACTS = 5
SURPRISE_RANK = 7       # a Final Four team's rating rank is a surprise from here down

WEIGHTS = {'title': 100, 'stopped': 100, 'record': 100, 'expelled': 95, 'table': 90, 'best': 80, 'surprise': 75, 'scorer': 70,
           'final': 60}


def _fact(data, kind, text):
    return {'kind': kind, 'season': data['season'], 'weight': WEIGHTS[kind], 'text': text}


def _league(data):
    return 'the SuproLeague' if data.get('comp') else 'the league'


def _margin(final):
    return final['score'][0] - final['score'][1]


def _final(data):
    return data['finals'].get(data['season'])


def _ranked(data):
    """The teams with a rating, best first."""
    return sorted((t for t in data['teams'] if t['rank']), key=lambda t: t['rank'])


def _leader(data):
    """The team on top of the final table of the stopped season."""
    return next((t for t in data['teams'] if t['place'] == 1), None) if data['status'] == 'stopped' else None


# ── Rules ────────────────────────────────────────────────────────────────────

def _title(data):
    f = _final(data)
    if not f:
        return
    rank = next(t['rank'] for t in data['teams'] if t['code'] == f['winner'])
    low = f' with only the {_nth(rank)}-best rating in {_league(data)}' if rank >= SHOWN_RANK else ''
    series = f.get('best_of')        # the score of a final series is its wins, not points
    verb = 'edging' if not series and _margin(f) <= CLOSE_FINAL else 'beating'
    where = 'final series' if series else 'final'
    won = f"won the {season_label(data['season'])} SuproLeague" if data.get('comp') else 'won the title'
    yield _fact(data, 'title', f"{_t(f['winner'])} {won}{low}, {verb} {_t(f['loser'])} {f['score'][0]}-{f['score'][1]} "
                               f'in the {where}.')


def _the_final(data):
    """What was special about the final, next to those of the other seasons that were one game. It follows the sentence
    about the title. These finals are the EuroLeague's, so the SuproLeague's is not compared with them."""
    f, finals = _final(data), [x for x in data['finals'].values() if not x.get('best_of')]
    if not f or f.get('best_of') or data.get('comp'):
        return
    margin, margins = _margin(f), [_margin(x) for x in finals]
    # the data starts with the first season that has a final, and no later than the box scores do
    when = since(min([FIRST_BOX_SEASON, *data['finals']]))
    if f['ot']:
        n = sum(x['ot'] > 0 for x in finals)
        text = f"It was {'the only final' if n == 1 else f'one of {_n(n)} finals'} {when} that went to overtime."
    elif margin <= CLOSE_FINAL:
        n = sum(m <= margin for m in margins)
        points = 'a single point' if margin == 1 else f'{_n(margin)} points or fewer'
        text = (f'It was the closest final {when}.' if n == 1 else f'It was one of {_n(n)} finals {when} decided by {points}.')
    elif margin == max(margins) and len(margins) > 1:
        text = (f'It was the most one-sided final {when}.' if margins.count(margin) == 1 else
                f'No final {when} has had a bigger winning margin.')
    else:
        return
    yield _fact(data, 'final', text)


def _stopped(data):
    if data['status'] == 'stopped':
        rounds = max(t['gp'] for t in data['teams'])
        yield _fact(data, 'stopped', f'The season was stopped after {rounds} rounds, without playoffs or a champion.')


def _table(data):
    top = _leader(data)
    if top:
        also = ' and also had the best rating' if top['rank'] == 1 else ''
        yield _fact(data, 'table', f"{_t(top['code'])} was top of the table at {_wl(top)}{also}.")


def _best(data):
    """The team with the best rating and how far it got, unless it was the champion."""
    best, f = _ranked(data)[0], _final(data)
    code, reached = _t(best['code']), best['reached']
    if data['status'] == 'stopped':
        if best is not _leader(data):
            yield _fact(data, 'best', f'The best rating belonged to {code}.')
    elif f and best['code'] == f['loser']:
        yield _fact(data, 'best', f'The losing finalist had the best rating in {_league(data)}.')
    elif f and best['code'] != f['winner']:
        second = 'lost in the round of 16' if has_round_of_16(data['season'], data.get('comp')) else 'went out in the Top 16'
        how = {'ff': 'lost in the semifinals', 'po': 'lost in the quarterfinals', 'pi': 'lost in the play-in',
               'ts': second}.get(reached) or (
                   'missed the playoffs' if data['season'] > LAST_TOP16 else 'went out in the regular season')
        yield _fact(data, 'best', f'The best rating belonged to {code}, which {how}.')


def _surprise(data):
    """The lowest-rated team of the last four. The champion's rank is in its own sentence."""
    f = _final(data)
    if not f:
        return
    low = [t for t in _ranked(data) if t['reached'] in ('ff', 'final', 'title')][-1]
    if low['rank'] < SURPRISE_RANK or low['code'] == f['winner']:
        return
    series_year = data['season'] == SERIES_FINAL and not data.get('comp')
    of = 'among the last four' if series_year else 'of the Final Four'
    who = (f'The losing finalist was the surprise {of}' if low['code'] == f['loser'] else
           f"The biggest surprise {of} was {_t(low['code'])}")
    yield _fact(data, 'surprise', f"{who}, rated only {_nth(low['rank'])} in {_league(data)}.")


def _expelled(data):
    gone = sorted(t['code'] for t in data['teams'] if t['finish'] == 'expelled')
    if gone:
        yield _fact(data, 'expelled', f"The league expelled {_and([_t(c) for c in gone])} during the season and annulled "
                                      f"{'its' if len(gone) == 1 else 'their'} results.")


def _scorer(data):
    """The scoring leader, or those who are level."""
    top = data['scorers']
    if not 1 <= len(top) <= MAX_LISTED:
        return
    playing = data['status'] == 'playing'
    who = _and(['{p:%s} of %s' % (p['code'], _and([_t(t) for t in p['teams']])) for p in top])
    verb = 'led' if not playing else 'leads' if len(top) == 1 else 'lead'
    each = {1: ' ', 2: ', both ', 3: ', all '}[len(top)]
    games = f" over {_count(top[0]['gp'], 'game')}" if len(top) == 1 else ''
    yield _fact(data, 'scorer', f"{who} {verb} {_league(data)} in scoring{' so far' if playing else ''}{each}with "
                                f"{top[0]['v']:.1f} points per game{games}.")


def _regular_season_over(data):
    """Somebody is out or has gone further, and no box score is missing: all have played as many games."""
    return (any(t['finish'] != 'playing' or t['reached'] != 'rs' for t in _ranked(data))
            and len({sum(r) for r in data['regular'].values()}) == 1)


def _record_so_far(data):
    """The best regular-season record of the season in progress, and the best rating with it when one team has both. Teams
    that share it are in the order of the official table."""
    best = _ranked(data)[0]
    teams = [{**t, 'w': w, 'l': l} for t in _ranked(data) for w, l in [data['regular'][t['code']]]]
    share = max(t['w'] / (t['w'] + t['l']) for t in teams)
    top = sorted((t for t in teams if t['w'] / (t['w'] + t['l']) == share), key=lambda t: (t['place'] or len(teams), t['rank']))
    alone, over = len(top) == 1, _regular_season_over(data)
    level = len({_wl(t) for t in top}) == 1
    who = (f'{_n(len(top)).capitalize()} teams' if len(top) > MAX_LISTED else
           _and([_t(t['code']) + ('' if level else f' ({_wl(t)})') for t in top]))
    did = ('finished the regular season with the best record' if over else
           f"{'has' if alone else 'share'} the best record so far")
    text = f"{who} {did}{f', {_wl(top[0])}' if level else ''}"
    both = alone and top[0]['code'] == best['code']
    if both:
        text += ', and has the best rating so far' if over else ', and also the best rating'
    yield _fact(data, 'record', text + '.')
    if not both:
        yield _fact(data, 'best', f"{_t(best['code'])} has the best rating so far.")


RULES = [_title, _the_final, _stopped, _table, _best, _surprise, _expelled, _scorer]
SO_FAR = [_record_so_far, _expelled, _scorer]


# ── The summary ──────────────────────────────────────────────────────────────

def summary(data):
    """[{kind, season, weight, text}] in reading order. A season in progress gets sentences about the season so far, and none
    until every team has played MIN_RATED games."""
    playing = data['status'] == 'playing'
    teams = _ranked(data)
    if not teams or (playing and min(t['gp'] for t in teams) < MIN_RATED):
        return []
    facts = [f for rule in (SO_FAR if playing else RULES) for f in rule(data)]
    kept = sorted(facts, key=lambda f: -f['weight'])[:MAX_FACTS]
    return [f for f in facts if f in kept]
