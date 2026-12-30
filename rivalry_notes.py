"""Rules for Rivalry Notes: shareable all-time facts about a pair of EuroLeague clubs.

All functions take a DataFrame with the ``player_games`` columns (one row per player per game).
Team facts cover every season in the frame ("since" its first, `data_from`); text uses ``{t:CODE}`` tokens for clubs
(the page fills in names) and writes dates, scores and numbers out in full.

The rows of the SuproLeague (`suproleague`) count as meetings too. A sentence about a set of games that has some of them
names both competitions (`_scope`), one about a single such game says SuproLeague.
"""
import json
import os
import re
from contextlib import contextmanager
from contextvars import ContextVar
from itertools import combinations

import pandas as pd

import round_hooks
import season_formats
import suproleague
from player_games import normalize_player_id
from season_config import FIBA_SEASONS, FIRST_BOX_SEASON, season_label

_FIRST = ContextVar('first_season', default=FIRST_BOX_SEASON)       # of the data the facts are written from

_MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
_COLUMNS = ['season', 'gamecode', 'date', 'phase', 'round', 'home', 'away', 'home_pts', 'away_pts',
            'winner', 'loser', 'win_pts', 'lose_pts', 'margin']

MIN_STREAK = 3
MIN_SNAPPED_RUN = 4
# Records need about three seasons of history (6 meetings) to mean anything.
MIN_RECORD_MEETINGS = 6
MIN_MARGIN_RECORD = 15
# Designer's call: a "matchup record set last game" needs a real history to beat, so 5 earlier meetings.
MIN_FRESH_RECORD_HISTORY = 5
MIN_PERFECT_GAMES = 5
MIN_FIRST_WIN_LOSSES = 4
# Designer's call: a single-game "matchup high" is only a record with a few meetings behind it.
MIN_HIGH_MEETINGS = 6
# Set after reading all 190 pairs: a points leader over one or two meetings is trivia, and a top-5 "pass" in a
# short series is noise, so both need a real history.
MIN_LEADER_MEETINGS = 5
MIN_PASS_MEETINGS = 10
MIN_PLAYER_GAMES = 10
MIN_BREAKOUT_EARLIER = 3
MIN_BREAKOUT_POINTS = 15
TOP_PASS_RANK = 5
MAX_BOTH_SIDES = 3
PLAYOFF_WINS = 3   # playoff series are best-of-5

_TEAM_STATS = [('pts', 'points'), ('fg3a', 'three-point attempts'), ('fg3m', 'three-pointers made')]


def first_season(games):
    """The first season of the data: the box scores', or an earlier one where `games` has FIBA's."""
    return min(FIRST_BOX_SEASON, int(pd.to_numeric(games['season']).min())) if len(games) else FIRST_BOX_SEASON


@contextmanager
def data_from(games):
    """Write the facts of these `games`: "since" is their `first_season`."""
    token = _FIRST.set(first_season(games))
    try:
        yield
    finally:
        _FIRST.reset(token)


def _since():
    return season_label(_FIRST.get())


def fmt_date(iso):
    """'2026-12-11' -> 'Dec 11, 2026'."""
    y, m, d = str(iso)[:10].split('-')
    return f'{_MONTHS[int(m) - 1]} {int(d)}, {int(y)}'


def _supro(rows):
    """Which of these rows are of SuproLeague games."""
    return suproleague.is_supro(pd.to_numeric(rows['season']), pd.to_numeric(rows['gamecode'], errors='coerce')).astype(bool)


def _is_supro(r):
    return bool(suproleague.is_supro(int(r['season']), int(r['gamecode'])))


def _scope(rows):
    """What these games are called."""
    mine = _supro(rows)
    if not mine.any():
        return 'EuroLeague'
    return 'SuproLeague' if mine.all() else 'EuroLeague and SuproLeague'


def _t(code):
    return '{t:%s}' % code


def _a(n):
    """Indefinite article for a number written in digits: 'an 11-game', 'a 4-game'."""
    return 'an' if n in (8, 11, 18) or str(n).startswith('8') else 'a'


def _times(n):
    return {1: 'once', 2: 'twice'}.get(n, f'{n} times')


def meetings(games, a, b):
    """One row per game between ``a`` and ``b``, sorted by (date, gamecode)."""
    rows = games[(games['team'] == a) & (games['opp'] == b)].drop_duplicates(['season', 'gamecode'])
    out = []
    for r in rows.itertuples(index=False):
        mine, theirs = int(r.team_pts), int(r.opp_pts)
        home_is_a = bool(r.home)
        home, away = (a, b) if home_is_a else (b, a)
        home_pts, away_pts = (mine, theirs) if home_is_a else (theirs, mine)
        a_won = mine > theirs
        out.append({
            'season': int(r.season), 'gamecode': r.gamecode, 'date': r.date, 'phase': r.phase,
            'round': r.round, 'home': home, 'away': away, 'home_pts': home_pts, 'away_pts': away_pts,
            'winner': a if a_won else b, 'loser': b if a_won else a,
            'win_pts': max(mine, theirs), 'lose_pts': min(mine, theirs), 'margin': abs(mine - theirs)})
    df = pd.DataFrame(out, columns=_COLUMNS)
    if df.empty:
        return df
    df['_gc'] = pd.to_numeric(df['gamecode'], errors='coerce')
    return df.sort_values(['date', '_gc']).drop(columns='_gc').reset_index(drop=True)


def _fact(ftype, text, date=None, cites_last=False, value=0, key=None):
    return {'type': ftype, 'key': key or ftype, 'text': text, 'players': [], 'date': date,
            'cites_last': cites_last, 'active': False, 'value': float(value)}


def _score(r):
    return f"{r['win_pts']}-{r['lose_pts']}"


def _run_length(flags):
    """Length of the trailing run of True in ``flags``."""
    n = 0
    for f in reversed(flags):
        if not f:
            break
        n += 1
    return n


def _series_fact(m, a, b):
    wins = {a: int((m['winner'] == a).sum()), b: int((m['winner'] == b).sum())}
    league = _scope(m)
    if wins[a] == wins[b]:
        text = f"{_t(a)} and {_t(b)} are tied {wins[a]}-{wins[b]} in the {league} series since {_since()}."
    else:
        lead, other = (a, b) if wins[a] > wins[b] else (b, a)
        text = (f"{_t(lead)} lead the {league} series with {_t(other)} "
                f"{wins[lead]}-{wins[other]} since {_since()}.")
    return _fact('series', text, value=len(m))


def _win_since(won, after, home, loser):
    """'EuroLeague win over {t:…} since Jan 1, 2019': `won` = the earlier win, `after` = the games since it. A
    SuproLeague win is never cited as the last one of another competition."""
    scope, since = _scope(after), fmt_date(won['date'])
    if _is_supro(won) and scope != 'SuproLeague':
        return f"{home}win over {_t(loser)} since a SuproLeague win on {since}"
    return f"{scope} {home}win over {_t(loser)} since {since}"


def _streak_facts(m, a, b):
    winners = list(m['winner'])
    last = m.iloc[-1]
    w, loser = last['winner'], last['loser']
    out = []
    run = _run_length([x == w for x in winners])
    if run >= MIN_STREAK:
        if run == len(m):
            text = f"{_t(w)} have won all {run} {_scope(m)} meetings with {_t(loser)} since {_since()}."
        else:
            text = (f"{_t(w)} have won {run} straight {_scope(m.iloc[len(m) - run:])} games against {_t(loser)} "
                    f"(since {fmt_date(m.iloc[len(m) - run]['date'])}).")
        out.append(_fact('streak_active', text, date=last['date'], value=run))
    prior = _run_length([x == loser for x in winners[:-1]])
    if prior >= MIN_SNAPPED_RUN:
        head = f"{_t(w)}'s {_score(last)} win on {fmt_date(last['date'])}"
        if prior == len(m) - 1:
            # "first win since 2000-01" would read as "since a win in 2000-01"
            text = (f"{head} was their first in {len(m)} {_scope(m)} meetings with {_t(loser)} since {_since()}, "
                    f"ending {_a(prior)} {prior}-game losing streak.")
        else:
            # the game before the run was the winner's previous win in the matchup (no draws)
            text = (f"{head} was their first {_win_since(m.iloc[len(m) - 2 - prior], m.iloc[len(m) - 1 - prior:], '', loser)}, "
                    f"snapping {_a(prior)} {prior}-game losing streak.")
        out.append(_fact('streak_snapped', text, date=last['date'], cites_last=True, value=prior))
    return out


def _home_streak_facts(m, a, b):
    out = []
    last = m.iloc[-1]
    winners = list(m['winner'])
    overall_run = _run_length([x == last['winner'] for x in winners])
    overall_start = m.iloc[len(m) - overall_run]['date']
    snapped = _run_length([x == last['loser'] for x in winners[:-1]])
    snapped_since = (m.iloc[len(m) - 2 - snapped]['date'] if snapped < len(m) - 1 else None) \
        if snapped >= MIN_SNAPPED_RUN else False
    for club, other in ((a, b), (b, a)):
        hg = m[(m['home'] == club) & (m['phase'] != 'FF')]   # Final Four home flags are nominal
        if hg.empty:
            continue
        lost = [w != club for w in hg['winner']]
        run = _run_length(lost)
        if run >= MIN_STREAK:
            if (last['winner'] == other and overall_run >= MIN_STREAK
                    and str(hg.iloc[len(hg) - run]['date']) >= str(overall_start)):
                continue   # implied by the other club's overall winning streak
            if run == len(hg):
                text = (f"{_t(club)} have lost all {run} of their {_scope(hg)} home games against {_t(other)} "
                        f"since {_since()}.")
            else:
                text = (f"{_t(club)} have lost their last {run} {_scope(hg.iloc[len(hg) - run:])} home games against "
                        f"{_t(other)} (since {fmt_date(hg.iloc[len(hg) - run]['date'])}).")
            out.append(_fact('home_streak', text, date=hg.iloc[-1]['date'], value=run))
        elif (not lost[-1] and last['phase'] != 'FF' and last['home'] == club
              and hg.iloc[-1]['gamecode'] == last['gamecode'] and hg.iloc[-1]['season'] == last['season']):
            prior = _run_length(lost[:-1])
            if prior >= MIN_SNAPPED_RUN:
                wins_before = hg.iloc[:len(hg) - 1 - prior]
                since_date = wins_before.iloc[-1]['date'] if len(wins_before) else None
                if snapped_since is not False and since_date == snapped_since:
                    continue   # same "first win since" as the overall streak_snapped fact
                head = f"{_t(club)}'s {_score(last)} win on {fmt_date(last['date'])}"
                if since_date is None:
                    text = (f"{head} was their first in {len(hg)} {_scope(hg)} home games against {_t(other)} "
                            f"since {_since()}.")
                else:
                    since = _win_since(wins_before.iloc[-1], hg.iloc[len(hg) - 1 - prior:], 'home ', other)
                    text = f"{head} was their first {since}, after {prior} straight home losses."
                out.append(_fact('home_streak', text, date=last['date'], cites_last=True, value=prior))
    return out


def _margin_fact(m, a, b):
    tied = m[m['margin'] == m['margin'].max()]
    best = tied.iloc[-1]   # tie: most recent
    widest = 'is tied for the widest margin' if len(tied) > 1 else 'is the widest margin'
    league, word = _scope(m), 'SuproLeague ' if _is_supro(best) else ''
    among = 'the EuroLeague and SuproLeague games' if ' and ' in league else f'a {league} game'
    text = (f"{_t(best['winner'])}'s {_score(best)} {word}win over {_t(best['loser'])} on {fmt_date(best['date'])} "
            f"{widest} ({best['margin']} points) in {among} between the clubs since {_since()}.")
    return _fact('margin_record', text, date=best['date'], cites_last=best['date'] == m.iloc[-1]['date'],
                 value=best['margin'])


def _team_games(m, games):
    """One row per (game, club) for the meetings: pts (official), fg3m, fg3a."""
    keys = m[['season', 'gamecode']]
    sub = games.merge(keys, on=['season', 'gamecode'])
    sub = sub[sub['team'].isin(set(m['home']) | set(m['away']))]
    tg = sub.groupby(['season', 'gamecode', 'team'], as_index=False).agg(
        fg3m=('fg3m', 'sum'), fg3a=('fg3a', 'sum'))
    rows = []
    for g in m.itertuples(index=False):
        for team, pts in ((g.home, g.home_pts), (g.away, g.away_pts)):
            rows.append({'season': g.season, 'gamecode': g.gamecode, 'date': g.date, 'team': team, 'pts': pts})
    pts = pd.DataFrame(rows)
    tg = pts.merge(tg, on=['season', 'gamecode', 'team'], how='left').fillna({'fg3m': 0, 'fg3a': 0})
    tg = _without_unknown_shots(tg, sub)
    tg['_gc'] = pd.to_numeric(tg['gamecode'], errors='coerce')
    return tg.sort_values(['date', '_gc']).reset_index(drop=True)


def _without_unknown_shots(tg, sub):
    """In FIBA's seasons a player's log or shots can be missing: the team's threes of that game are then unknown."""
    old = sub[sub['season'].isin(FIBA_SEASONS)]
    if old.empty:
        return tg
    by = old.groupby(['season', 'gamecode', 'team'])
    scored = by['pts'].sum()
    lines = by.size() - by['fg3a'].count()
    tg = tg.astype({'fg3m': float, 'fg3a': float})
    for i, r in tg[tg['season'].isin(FIBA_SEASONS)].iterrows():
        key = (r['season'], r['gamecode'], r['team'])
        if key not in scored.index or scored[key] != r['pts'] or lines[key]:
            tg.loc[i, ['fg3m', 'fg3a']] = float('nan')
    return tg


def _team_record_facts(m, games, a, b):
    tg = _team_games(m, games)
    last = m.iloc[-1]
    in_last = (tg['season'] == last['season']) & (tg['gamecode'] == last['gamecode'])
    earlier, current = tg[~in_last], tg[in_last]
    fresh_stats = set()
    out = []
    if len(m) - 1 >= MIN_FRESH_RECORD_HISTORY:
        for r in current.itertuples(index=False):
            stats = []
            for stat, label in _TEAM_STATS:
                val = getattr(r, stat)
                rival = current[current['team'] != r.team][stat].max()
                # "the most" cannot be said where an earlier meeting's count is unknown
                if val > earlier[stat].max() and val > rival and not earlier[stat].isna().any():
                    stats.append((stat, val))
                    fresh_stats.add(stat)
            if stats:
                other = b if r.team == a else a
                out.append(_fact('team_record', _record_text(stats, r.team, other, last['date'], _scope(tg)),
                                 date=last['date'], cites_last=True, value=stats[0][1], key='team_record_fresh'))
    if 'pts' not in fresh_stats:
        tied = tg[tg['pts'] == tg['pts'].max()]
        top = tied.iloc[-1]   # tie: most recent
        other = b if top['team'] == a else a
        out.append(_fact('team_record', _record_text([('pts', top['pts'])], top['team'], other, top['date'],
                                                     _scope(tg), tied=len(tied) > 1, supro=_is_supro(top)),
                         date=top['date'], cites_last=top['date'] == last['date'], value=top['pts']))
    return out


_STAT_WORDS = {'pts': 'points', 'fg3a': 'three-point attempts', 'fg3m': 'three-pointers made'}


def _record_text(stats, team, other, date, league, tied=False, supro=False):
    """stats: [(stat, value)] set by ``team`` in one game, in _TEAM_STATS order. league: the meetings compared (`_scope`);
    supro: was that game the SuproLeague's?"""
    parts = [f"{int(v)} {_STAT_WORDS[s]}" for s, v in stats]
    what = parts[0] if len(parts) == 1 else ', '.join(parts[:-1]) + ' and ' + parts[-1]
    most = 'were tied for the most' if tied else 'were each the most' if len(parts) > 1 else 'were the most'
    meetings = f'the {league} meetings' if ' and ' in league else f'a {league} meeting'
    game = ' (SuproLeague)' if supro and ' and ' in league else ''
    return (f"{_t(team)}'s {what} on {fmt_date(date)}{game} {most} by either club in {meetings} "
            f"with {_t(other)} since {_since()}.")


def _ff_round_names(m, games):
    """{(season, gamecode): 'semifinal' | 'final' | 'third-place game'} for the pair's Final Four games."""
    names = {}
    ff = games[games['phase'] == 'FF']   # both team rows: either club can be the day-one winner
    supro = _supro(ff)
    for _, g in m[m['phase'] == 'FF'].iterrows():
        season_ff = ff[(ff['season'] == g['season']) & (supro == _is_supro(g))]      # each competition had its own
        first_day = season_ff['date'].min()
        if g['date'] == first_day:
            names[(g['season'], g['gamecode'])] = 'semifinal'
            continue
        day_one = season_ff[(season_ff['date'] == first_day) & season_ff['won'].astype(bool)]
        day_one_winners = set(day_one['team'])
        both_won = {g['home'], g['away']} <= day_one_winners
        names[(g['season'], g['gamecode'])] = 'final' if both_won else 'third-place game'
    return names


def _big_game_facts(m, games, a, b, current_season=None):
    out = []
    ff = m[m['phase'] == 'FF']
    if len(ff):
        names = _ff_round_names(m, games)
        league = _scope(ff)
        # where every game is the SuproLeague's, the head of the sentence says so already
        parts = [f"{r.season + 1} {'SuproLeague ' if s and league != 'SuproLeague' else ''}{names[(r.season, r.gamecode)]} "
                 f"({_t(r.winner)} {r.win_pts}-{r.lose_pts})" for r, s in zip(ff.itertuples(index=False), _supro(ff))]
        n = len(ff)
        where = 'the Final Four (EuroLeague and SuproLeague)' if ' and ' in league else f'the {league} Final Four'
        text = (f"{_t(a)} and {_t(b)} have met {_times(n)} at {where} since {_since()}: "
                f"{'; '.join(parts)}.")
        out.append(_fact('big_games', text, date=ff.iloc[-1]['date'],
                         cites_last=ff.iloc[-1]['date'] == m.iloc[-1]['date'], value=n))
    po = m[m['phase'] == 'PO']
    if len(po):
        parts = []
        results = []
        for (season, supro), grp in po.groupby(['season', _supro(po)], sort=True):
            comp = suproleague.COMP if supro else None
            wa, wb = int((grp['winner'] == a).sum()), int((grp['winner'] == b).sum())
            if season == current_season and max(wa, wb) < PLAYOFF_WINS:
                # best-of-5 not decided yet: never say "won" or "split"
                if wa == wb:
                    result = f"the series is tied {wa}-{wb}"
                else:
                    result = f"{_t(a if wa > wb else b)} lead the series {max(wa, wb)}-{min(wa, wb)}"
            elif wa == wb:
                result = f"split {wa}-{wb}"
            else:
                lead = a if wa > wb else b
                result = f"{_t(lead)} won the series {max(wa, wb)}-{min(wa, wb)}"
                if season_formats.playoff_round(season, 'PO', grp['round'].iloc[0], comp) == 'final':
                    result = f"final: {result}"
            results.append(result)
            parts.append(f"{season_label(season)}{' SuproLeague' if supro else ''} ({result})")
        n = len(parts)
        if _scope(po) == 'SuproLeague':           # one season: naming it and the competition twice reads as a stutter
            # "that season" is the one of `since`, so another one has to be named
            one = int(po['season'].iloc[0])
            when = "that season's" if one == _FIRST.get() else f'the {season_label(one)}'
            text = (f"{_t(a)} and {_t(b)} have met {_times(n)} in the playoffs since {_since()}, "
                    f"in {when} SuproLeague ({results[0]}).")
        else:
            text = (f"{_t(a)} and {_t(b)} have met {_times(n)} in the {_scope(po)} playoffs since {_since()}: "
                    f"{'; '.join(parts)}.")
        out.append(_fact('big_games', text, date=po.iloc[-1]['date'],
                         cites_last=po.iloc[-1]['date'] == m.iloc[-1]['date'], value=n))
    return out


def team_facts(m, games, a, b, season=None):
    """Team-level facts for the pair (``m`` from ``meetings``); [] when they never met."""
    if m.empty:
        return []
    facts = [_series_fact(m, a, b)]
    facts += _streak_facts(m, a, b)
    facts += _home_streak_facts(m, a, b)
    if len(m) >= MIN_RECORD_MEETINGS:
        if m['margin'].max() >= MIN_MARGIN_RECORD:
            facts.append(_margin_fact(m, a, b))
        facts += _team_record_facts(m, games, a, b)
    facts += _big_game_facts(m, games, a, b, season)
    return facts


# ---------------------------------------------------------------- player facts

def _ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _p(pid):
    return '{p:%s}' % pid


def _pfact(ftype, text, active_ids, **kw):
    f = _fact(ftype, text, **kw)
    f['players'] = re.findall(r'\{p:([^}]+)\}', text)
    f['active'] = any(p in active_ids for p in f['players'])
    return f


def _pair_rows(games, m, a, b):
    """One row per player per meeting (either club), ids normalized, in game order."""
    sub = games.merge(m[['season', 'gamecode']], on=['season', 'gamecode'])
    sub = sub[sub['team'].isin((a, b)) & sub['player_id'].notna()].copy()     # not the games without any player
    sub['player_id'] = sub['player_id'].map(normalize_player_id)
    sub['won'] = sub['won'].astype(bool)
    sub['_gc'] = pd.to_numeric(sub['gamecode'], errors='coerce')
    sub = sub.sort_values(['date', '_gc', 'player_id']).drop_duplicates(['season', 'gamecode', 'player_id'])
    return sub.reset_index(drop=True)


def player_names(games, ids):
    """id (normalized) -> raw player_name from that player's latest row."""
    want = {normalize_player_id(i) for i in ids}
    games = games[games['player_id'].notna()]
    df = games.assign(_id=games['player_id'].map(normalize_player_id))
    df = df[df['_id'].isin(want)].assign(_gc=lambda d: pd.to_numeric(d['gamecode'], errors='coerce'))
    df = df.sort_values(['date', '_gc'])
    return dict(zip(df['_id'], df['player_name']))   # later rows overwrite earlier ones


def _perfect_facts(rows, a, b, active_ids):
    out = []
    for pid, g in rows.groupby('player_id'):
        wins = int(g['won'].sum())
        n = len(g)
        if n < MIN_PERFECT_GAMES or wins not in (0, n):
            continue
        splits = sorted(((t, len(x), int(x['won'].sum())) for t, x in g.groupby('team')),
                        key=lambda s: (-s[1], s[0]))
        if len(splits) == 1:
            team = splits[0][0]
            other = b if team == a else a
            text = (f"{_p(pid)} is {wins}-{n - wins} with {_t(team)} in {_scope(g)} games against {_t(other)} "
                    f"since {_since()}.")
        else:
            detail = ', '.join(f"{w}-{k - w} with {_t(t)}" for t, k, w in splits)
            text = (f"{_p(pid)} is {wins}-{n - wins} in {_scope(g)} games between {_t(a)} and {_t(b)} "
                    f"since {_since()} ({detail}).")
        f = _pfact('player_perfect', text, active_ids, date=g['date'].iloc[-1], value=n)
        if not f['active']:
            f['key'] = 'player_perfect_past'   # a retired player's record ranks below the team facts
        elif wins == 0:
            f['key'] = 'player_perfect_winless'   # an all-loss record is less shareable than an all-win one
        out.append(f)
    return out


def _last_rows(rows, last):
    return rows[(rows['season'] == last['season']) & (rows['gamecode'] == last['gamecode'])]


def _may_predate_data(prev):
    """True when the player's earlier rows reach the first season, so he may have older games we can't see."""
    return bool(len(prev)) and int(prev['season'].min()) <= _FIRST.get()


def _first_win_facts(rows, last, a, b, active_ids):
    cur = _last_rows(rows, last)
    earlier = rows.drop(cur.index)
    out = []
    for r in cur[cur['won']].itertuples(index=False):
        # only his games for this club: games for the other club were not against this opponent
        prev = earlier[(earlier['player_id'] == r.player_id) & (earlier['team'] == r.team)]
        losses = int((~prev['won']).sum())
        if (len(prev) and prev['won'].sum() == 0 and losses >= MIN_FIRST_WIN_LOSSES
                and not _may_predate_data(prev)):
            text = (f"{_p(r.player_id)} won his first {_scope(prev)} game for {_t(r.team)} against {_t(r.opp)} "
                    f"on {fmt_date(last['date'])}, after {losses} losses.")
            out.append(_pfact('player_first_win', text, active_ids, date=last['date'], cites_last=True,
                              value=losses))
    return out


def _high_fact(rows, m, a, b, active_ids):
    if len(m) < MIN_HIGH_MEETINGS or rows['pts'].max() <= 0:
        return []
    tied = rows[rows['pts'] == rows['pts'].max()]
    top = tied.iloc[-1]   # tie: most recent game
    most = 'are tied for the most' if len(tied) > 1 else 'are the most'
    league, word = _scope(rows), 'SuproLeague ' if _is_supro(top) else ''
    among = 'the EuroLeague and SuproLeague games' if ' and ' in league else f'a {league} game'
    text = (f"{_p(top['player_id'])}'s {int(top['pts'])} {word}points on {fmt_date(top['date'])} {most} by a player "
            f"in {among} between {_t(a)} and {_t(b)} since {_since()}.")
    return [_pfact('player_high', text, active_ids, date=top['date'], value=top['pts'])]


def _leader_facts(rows, m, a, b, active_ids, fresh=True):
    """The career points leader (>= MIN_LEADER_MEETINGS meetings) and, when the last meeting is fresh and the
    series is long enough, players who moved up the top 5 in it. A move into 1st replaces the leader fact."""
    after = rows.groupby('player_id')['pts'].sum()
    if len(m) < MIN_LEADER_MEETINGS or after.empty or after.max() <= 0:
        return []
    last = m.iloc[-1]
    latest = rows.groupby('player_id')['date'].max()
    leaders = after[after == after.max()].index
    top = max(leaders, key=lambda i: (latest[i], i))   # tie: most recent player
    verb = 'is tied for the most' if len(leaders) > 1 else 'has scored the most'
    league = _scope(rows)
    text = (f"{_p(top)} {verb} points in {league} games between {_t(a)} and {_t(b)} "
            f"since {_since()} ({int(after[top])}).")
    out = [_pfact('player_leader', text, active_ids, date=latest[top], value=after[top])]
    if not fresh or len(m) < MIN_PASS_MEETINGS:
        return out
    cur = _last_rows(rows, last)
    before = rows.drop(cur.index).groupby('player_id')['pts'].sum().reindex(after.index, fill_value=0)
    for pid in sorted(cur['player_id'], key=lambda i: (-after[i], i)):
        rank_after = 1 + int((after > after[pid]).sum())
        rank_before = 1 + int((before > before[pid]).sum())
        if rank_after > TOP_PASS_RANK or rank_after >= rank_before:
            continue
        passed = [q for q in after.index if before[q] > before[pid] and after[q] < after[pid]]
        if not passed:
            continue
        q = max(passed, key=lambda i: (after[i], latest[i], i))
        text = (f"On {fmt_date(last['date'])}, {_p(pid)} moved past {_p(q)} into {_ordinal(rank_after)} place "
                f"in points in {league} games between {_t(a)} and {_t(b)} since {_since()} "
                f"({int(after[pid])} to {int(after[q])}).")
        out.append(_pfact('player_leader', text, active_ids, date=last['date'], cites_last=True,
                          value=after[pid], key='player_leader_pass'))
        if rank_after == 1 and pid == top:
            out = [f for f in out if f['key'] == 'player_leader_pass']
    return out


def _games_fact(rows, a, b, active_ids):
    counts = rows.groupby('player_id').size()
    if counts.empty or counts.max() < MIN_PLAYER_GAMES:
        return []
    latest = rows.groupby('player_id')['date'].max()
    tops = counts[counts == counts.max()].index
    top = max(tops, key=lambda i: (latest[i], i))   # tie: most recent
    most = 'tied for the most' if len(tops) > 1 else 'the most'
    text = (f"{_p(top)} has played {int(counts[top])} {_scope(rows)} games between {_t(a)} and {_t(b)}, "
            f"{most} of any player since {_since()}.")
    return [_pfact('player_games', text, active_ids, date=latest[top], value=counts[top])]


def _both_sides_fact(rows, a, b, active_ids):
    clubs = rows.groupby('player_id')['team'].nunique()
    both = list(clubs[clubs == 2].index)
    if not both:
        return []
    counts = rows.groupby('player_id').size()
    latest = rows.groupby('player_id')['date'].max()
    both.sort(key=lambda i: (i not in active_ids, -counts[i], i))
    shown = both[:MAX_BOTH_SIDES]
    names = [_p(i) for i in shown]
    who = names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1]
    if len(both) > len(shown):
        verb = f"are among the {len(both)} players who have"
    else:
        verb = 'has' if len(names) == 1 else 'have'
    text = (f"{who} {verb} played for both clubs in {_scope(rows)} games between {_t(a)} and {_t(b)} "
            f"since {_since()}.")
    return [_pfact('both_sides', text, active_ids, date=max(latest[i] for i in shown), value=len(both))]


def _breakout_facts(rows, last, a, b, active_ids):
    cur = _last_rows(rows, last)
    earlier = rows.drop(cur.index)
    out = []
    for r in cur.itertuples(index=False):
        prev = earlier[earlier['player_id'] == r.player_id]
        if (len(prev) < MIN_BREAKOUT_EARLIER or r.pts < MIN_BREAKOUT_POINTS or r.pts <= prev['pts'].max()
                or _may_predate_data(prev)):
            continue
        pts, best, total = int(r.pts), int(prev['pts'].max()), int(prev['pts'].sum())
        head = f"{_p(r.player_id)}'s {pts} points on {fmt_date(last['date'])}"
        scope = f"{_scope(prev)} games between {_t(a)} and {_t(b)}"
        if pts > total:
            text = f"{head} were more than he had scored in his previous {len(prev)} {scope} combined ({total})."
        elif pts >= 2 * best:
            # a new high that only edges the old one is not worth sharing; doubling it is
            doubled = 'doubled' if pts == 2 * best else 'more than doubled'
            text = f"{head} {doubled} his previous high of {best} in {scope}."
        else:
            continue
        out.append(_pfact('player_breakout', text, active_ids, date=last['date'], cites_last=True,
                          value=r.pts))
    return out


def player_facts(games, m, a, b, active_ids, fresh=True):
    """Player-level facts for the pair (``m`` from ``meetings``); [] when they never met. ``fresh``: the last
    meeting is in the current season's latest round (top-5 "pass" facts are only written then)."""
    if m.empty:
        return []
    active_ids = {normalize_player_id(i) for i in active_ids}
    rows = _pair_rows(games, m, a, b)
    last = m.iloc[-1]
    facts = _perfect_facts(rows, a, b, active_ids)
    facts += _first_win_facts(rows, last, a, b, active_ids)
    facts += _high_fact(rows, m, a, b, active_ids)
    facts += _leader_facts(rows, m, a, b, active_ids, fresh)
    facts += _games_fact(rows, a, b, active_ids)
    facts += _both_sides_fact(rows, a, b, active_ids)
    facts += _breakout_facts(rows, last, a, b, active_ids)
    return facts


# ---------------------------------------------------------------- ranking and pair notes

# Builder's order after reading all 190 pairs: team streaks lead, an active player's perfect record next,
# a retired player's after the all-time records.
PRIORITY = ['streak_snapped', 'streak_active', 'player_perfect', 'home_streak', 'team_record_fresh', 'big_games',
            'player_perfect_winless', 'player_first_win', 'player_leader_pass', 'player_leader', 'player_high', 'player_perfect_past',
            'margin_record', 'player_games', 'both_sides', 'player_breakout', 'series', 'team_record']
PLAYER_TYPES = {'player_perfect', 'player_first_win', 'player_high', 'player_leader', 'player_games',
                'both_sides', 'player_breakout'}
MAX_FACTS = 8
MAX_PER_PLAYER_TYPE = 2
MAX_PER_PLAYER = 2


def rank_facts(facts, fresh, cap=MAX_FACTS):
    """Order facts (fresh first, then PRIORITY, active, value, recency, text) and apply the caps."""
    def is_fresh(f):
        return bool(fresh and f['cites_last'])

    order = sorted(facts, key=lambda f: f['text'])
    order.sort(key=lambda f: str(f['date']) if f['date'] is not None else '', reverse=True)   # stable
    def key(f):
        return 'team_record' if f['key'] == 'team_record_fresh' and not is_fresh(f) else f['key']

    order.sort(key=lambda f: (not is_fresh(f), PRIORITY.index(key(f)), not f['active'], -f['value']))
    out, per_type, per_player = [], {}, {}
    for f in order:
        if len(out) >= cap:
            break
        if f['type'] in PLAYER_TYPES and per_type.get(f['type'], 0) >= MAX_PER_PLAYER_TYPE:
            continue
        if any(per_player.get(p, 0) >= MAX_PER_PLAYER for p in set(f['players'])):
            continue
        out.append(f)
        per_type[f['type']] = per_type.get(f['type'], 0) + 1
        for p in set(f['players']):
            per_player[p] = per_player.get(p, 0) + 1
    return [{'type': f['type'], 'text': f['text'], 'fresh': is_fresh(f)} for f in out]


def _native(v):
    return None if pd.isna(v) else int(v)


def pair_notes(games, a, b, season, active_ids):
    """(entry for the pair, ids of players its facts reference)."""
    m = meetings(games, a, b)
    if m.empty:
        return {'meetings': 0, 'wins': {a: 0, b: 0}, 'last': None, 'facts': []}, set()
    last = m.iloc[-1]
    cur = round_hooks._in_season(games, season)
    fresh = (not cur.empty) and str(last['date']) >= str(round_hooks.round_games(cur)['date'].min())
    with data_from(games):
        facts = team_facts(m, games, a, b, season) + player_facts(games, m, a, b, active_ids, fresh)
    ranked_src = rank_facts(facts, fresh)
    ids = set()
    for f in ranked_src:
        ids.update(re.findall(r'\{p:([^}]+)\}', f['text']))
    supro = int(_supro(m).sum())
    entry = {
        **({'supro': supro} if supro else {}),
        'meetings': len(m),
        'wins': {a: int((m['winner'] == a).sum()), b: int((m['winner'] == b).sum())},
        'last': {'date': str(last['date']), 'season': int(last['season']), 'round': _native(last['round']),
                 'phase': str(last['phase']), 'home': last['home'], 'away': last['away'],
                 'home_pts': int(last['home_pts']), 'away_pts': int(last['away_pts']),
                 **({'comp': suproleague.COMP} if _is_supro(last) else {})},
        'facts': ranked_src}
    return entry, ids


def current_teams(games, season, schedule_path):
    """Sorted codes of the clubs in the current season's rows united with the schedule's clubs (a club may not
    have played yet)."""
    cur = round_hooks._in_season(games, season)
    teams = set(cur['team'])
    if os.path.exists(schedule_path):
        with open(schedule_path, encoding='utf-8') as fh:
            sched = json.load(fh)
        teams |= {g[k] for g in sched for k in ('homecode', 'awaycode') if g.get(k)}
    elif not teams:
        open(schedule_path, encoding='utf-8')   # nothing to go on: raise the missing-file error
    return sorted(teams)


def build_rivalry_notes(games, season, teams):
    """The whole rivalry_notes.json payload: every pair of ``teams``."""
    cur = round_hooks._in_season(games, season)
    active_ids = {normalize_player_id(i) for i in cur['player_id']}
    pairs, ids = {}, set()
    for a, b in combinations(sorted(teams), 2):
        entry, used = pair_notes(games, a, b, season, active_ids)
        pairs[f'{a}-{b}'] = entry
        ids |= used
    return {'season': int(season), 'since': season_label(first_season(games)), 'players': player_names(games, ids), 'pairs': pairs}
