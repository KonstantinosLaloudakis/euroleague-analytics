"""Rules for Rivalry Notes: shareable all-time facts about a pair of Euroleague clubs.

All functions take a DataFrame with the ``player_games`` columns (one row per player per game).
Team facts cover every season in the frame ("since 2007-08"); text uses ``{t:CODE}`` tokens for clubs
(the page fills in names) and writes dates, scores and numbers out in full.
"""
import json
import re
from itertools import combinations

import pandas as pd

import round_hooks
from player_games import normalize_player_id
from season_config import FIRST_SEASON, season_label

SINCE = season_label(FIRST_SEASON)

_MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
_COLUMNS = ['season', 'gamecode', 'date', 'phase', 'round', 'home', 'away', 'home_pts', 'away_pts',
            'winner', 'loser', 'win_pts', 'lose_pts', 'margin']

MIN_STREAK = 3
MIN_SNAPPED_RUN = 4
MIN_RECORD_MEETINGS = 3
# Designer's call: a "matchup record set last game" needs a real history to beat, so 5 earlier meetings.
MIN_FRESH_RECORD_HISTORY = 5
MIN_PERFECT_GAMES = 5
MIN_FIRST_WIN_LOSSES = 4
# Designer's call: a single-game "matchup high" is only a record with a few meetings behind it.
MIN_HIGH_MEETINGS = 3
MIN_PLAYER_GAMES = 10
MIN_BREAKOUT_EARLIER = 3
MIN_BREAKOUT_POINTS = 15
TOP_PASS_RANK = 5
MAX_BOTH_SIDES = 3

_TEAM_STATS = [('pts', 'points'), ('fg3a', 'three-point attempts'), ('fg3m', 'three-pointers made')]


def fmt_date(iso):
    """'2026-12-11' -> 'Dec 11, 2026'."""
    y, m, d = str(iso)[:10].split('-')
    return f'{_MONTHS[int(m) - 1]} {int(d)}, {int(y)}'


def _t(code):
    return '{t:%s}' % code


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
    if wins[a] == wins[b]:
        text = f"{_t(a)} and {_t(b)} are tied {wins[a]}-{wins[b]} in the Euroleague series since {SINCE}."
    else:
        lead, other = (a, b) if wins[a] > wins[b] else (b, a)
        text = (f"{_t(lead)} lead the Euroleague series with {_t(other)} "
                f"{wins[lead]}-{wins[other]} since {SINCE}.")
    return _fact('series', text, value=len(m))


def _streak_facts(m, a, b):
    winners = list(m['winner'])
    last = m.iloc[-1]
    w, loser = last['winner'], last['loser']
    out = []
    run = _run_length([x == w for x in winners])
    if run >= MIN_STREAK:
        if run == len(m):
            text = (f"{_t(w)} have won every Euroleague meeting since {SINCE} against {_t(loser)} "
                    f"({run} games).")
        else:
            text = (f"{_t(w)} have won {run} straight Euroleague games against {_t(loser)} "
                    f"(since {fmt_date(m.iloc[len(m) - run]['date'])}).")
        out.append(_fact('streak_active', text, date=last['date'], value=run))
    prior = _run_length([x == loser for x in winners[:-1]])
    if prior >= MIN_SNAPPED_RUN:
        if prior == len(m) - 1:
            tail = f", who had won every earlier meeting since {SINCE}"
        else:
            tail = f" (since {fmt_date(m.iloc[len(m) - 1 - prior]['date'])})"
        text = (f"{_t(w)}'s {_score(last)} win on {fmt_date(last['date'])} snapped a {prior}-game "
                f"Euroleague losing streak against {_t(loser)}{tail}.")
        out.append(_fact('streak_snapped', text, date=last['date'], cites_last=True, value=prior))
    return out


def _home_streak_facts(m, a, b):
    out = []
    last = m.iloc[-1]
    for club, other in ((a, b), (b, a)):
        hg = m[(m['home'] == club) & (m['phase'] != 'FF')]   # Final Four home flags are nominal
        if hg.empty:
            continue
        lost = [w != club for w in hg['winner']]
        run = _run_length(lost)
        if run >= MIN_STREAK:
            if run == len(hg):
                text = (f"{_t(club)} have lost every Euroleague home game against {_t(other)} "
                        f"since {SINCE} ({run} games).")
            else:
                text = (f"{_t(club)} have lost their last {run} Euroleague home games against "
                        f"{_t(other)} (since {fmt_date(hg.iloc[len(hg) - run]['date'])}).")
            out.append(_fact('home_streak', text, date=hg.iloc[-1]['date'], value=run))
        elif (not lost[-1] and last['phase'] != 'FF' and last['home'] == club
              and hg.iloc[-1]['gamecode'] == last['gamecode'] and hg.iloc[-1]['season'] == last['season']):
            prior = _run_length(lost[:-1])
            if prior >= MIN_SNAPPED_RUN:
                wins_before = hg.iloc[:len(hg) - 1 - prior]
                since = fmt_date(wins_before.iloc[-1]['date']) if len(wins_before) else SINCE
                text = (f"{_t(club)}'s {_score(last)} win on {fmt_date(last['date'])} was their first "
                        f"Euroleague home win over {_t(other)} since {since}, after {prior} straight "
                        f"home losses.")
                out.append(_fact('home_streak', text, date=last['date'], cites_last=True, value=prior))
    return out


def _margin_fact(m, a, b):
    best = m[m['margin'] == m['margin'].max()].iloc[-1]   # tie: most recent
    text = (f"{_t(best['winner'])}'s {_score(best)} win over {_t(best['loser'])} on {fmt_date(best['date'])} "
            f"is the widest margin ({best['margin']} points) in a Euroleague game between the clubs "
            f"since {SINCE}.")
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
    tg['_gc'] = pd.to_numeric(tg['gamecode'], errors='coerce')
    return tg.sort_values(['date', '_gc']).reset_index(drop=True)


def _team_record_facts(m, games, a, b):
    tg = _team_games(m, games)
    last = m.iloc[-1]
    in_last = (tg['season'] == last['season']) & (tg['gamecode'] == last['gamecode'])
    earlier, current = tg[~in_last], tg[in_last]
    fresh_stats = set()
    out = []
    if len(m) - 1 >= MIN_FRESH_RECORD_HISTORY:
        for stat, label in _TEAM_STATS:
            for r in current.itertuples(index=False):
                val = getattr(r, stat)
                rival = current[current['team'] != r.team][stat].max()
                if val > earlier[stat].max() and val > rival:
                    other = b if r.team == a else a
                    out.append(_fact('team_record', _record_text(stat, label, r.team, other, val, last['date']),
                                     date=last['date'], cites_last=True, value=val, key='team_record_fresh'))
                    fresh_stats.add(stat)
    if 'pts' not in fresh_stats:
        top = tg[tg['pts'] == tg['pts'].max()].iloc[-1]   # tie: most recent
        other = b if top['team'] == a else a
        out.append(_fact('team_record', _record_text('pts', 'points', top['team'], other, top['pts'], top['date']),
                         date=top['date'], cites_last=top['date'] == last['date'], value=top['pts']))
    return out


def _record_text(stat, label, team, other, val, date):
    if stat == 'pts':
        what = f"{int(val)} points"
    elif stat == 'fg3a':
        what = f"{int(val)} three-point attempts"
    else:
        what = f"{int(val)} three-pointers made"
    return (f"{_t(team)}'s {what} on {fmt_date(date)} were the most by either club in a Euroleague "
            f"meeting with {_t(other)} since {SINCE}.")


def _ff_round_names(m, games):
    """{(season, gamecode): 'semifinal' | 'final' | 'third-place game'} for the pair's Final Four games."""
    names = {}
    ff = games[games['phase'] == 'FF']   # both team rows: either club can be the day-one winner
    for _, g in m[m['phase'] == 'FF'].iterrows():
        season_ff = ff[ff['season'] == g['season']]
        first_day = season_ff['date'].min()
        if g['date'] == first_day:
            names[(g['season'], g['gamecode'])] = 'semifinal'
            continue
        day_one = season_ff[(season_ff['date'] == first_day) & season_ff['won'].astype(bool)]
        day_one_winners = set(day_one['team'])
        both_won = {g['home'], g['away']} <= day_one_winners
        names[(g['season'], g['gamecode'])] = 'final' if both_won else 'third-place game'
    return names


def _big_game_facts(m, games, a, b):
    out = []
    ff = m[m['phase'] == 'FF']
    if len(ff):
        names = _ff_round_names(m, games)
        parts = [f"{r.season + 1} {names[(r.season, r.gamecode)]} ({_t(r.winner)} {r.win_pts}-{r.lose_pts})"
                 for r in ff.itertuples(index=False)]
        n = len(ff)
        games_word = 'game' if n == 1 else 'games'
        text = (f"{_t(a)} and {_t(b)} have met in {n} Euroleague Final Four {games_word} since {SINCE}: "
                f"{'; '.join(parts)}.")
        out.append(_fact('big_games', text, date=ff.iloc[-1]['date'],
                         cites_last=ff.iloc[-1]['date'] == m.iloc[-1]['date'], value=n))
    po = m[m['phase'] == 'PO']
    if len(po):
        parts = []
        for season, grp in po.groupby('season', sort=True):
            wa, wb = int((grp['winner'] == a).sum()), int((grp['winner'] == b).sum())
            if wa == wb:
                result = f"{_t(a)} and {_t(b)} split {wa}-{wb}"
            else:
                lead = a if wa > wb else b
                result = f"{_t(lead)} won {max(wa, wb)}-{min(wa, wb)}"
            parts.append(f"{season_label(season)} playoffs ({result})")
        n = len(parts)
        text = (f"{_t(a)} and {_t(b)} have met in {n} Euroleague playoff series since {SINCE}: "
                f"{'; '.join(parts)}.")
        out.append(_fact('big_games', text, date=po.iloc[-1]['date'],
                         cites_last=po.iloc[-1]['date'] == m.iloc[-1]['date'], value=n))
    return out


def team_facts(m, games, a, b):
    """Team-level facts for the pair (``m`` from ``meetings``); [] when they never met."""
    if m.empty:
        return []
    facts = [_series_fact(m, a, b)]
    facts += _streak_facts(m, a, b)
    facts += _home_streak_facts(m, a, b)
    if len(m) >= MIN_RECORD_MEETINGS:
        facts.append(_margin_fact(m, a, b))
        facts += _team_record_facts(m, games, a, b)
    facts += _big_game_facts(m, games, a, b)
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
    sub = sub[sub['team'].isin((a, b))].copy()
    sub['player_id'] = sub['player_id'].map(normalize_player_id)
    sub['won'] = sub['won'].astype(bool)
    sub['_gc'] = pd.to_numeric(sub['gamecode'], errors='coerce')
    sub = sub.sort_values(['date', '_gc', 'player_id']).drop_duplicates(['season', 'gamecode', 'player_id'])
    return sub.reset_index(drop=True)


def player_names(games, ids):
    """id (normalized) -> raw player_name from that player's latest row."""
    want = {normalize_player_id(i) for i in ids}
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
        detail = ', '.join(f"{w}-{k - w} with {_t(t)}" for t, k, w in splits)
        text = (f"{_p(pid)} is {wins}-{n - wins} in Euroleague games between {_t(a)} and {_t(b)} "
                f"since {SINCE} ({detail}).")
        out.append(_pfact('player_perfect', text, active_ids, date=g['date'].iloc[-1], value=n))
    return out


def _last_rows(rows, last):
    return rows[(rows['season'] == last['season']) & (rows['gamecode'] == last['gamecode'])]


def _first_win_facts(rows, last, a, b, active_ids):
    cur = _last_rows(rows, last)
    earlier = rows.drop(cur.index)
    out = []
    for r in cur[cur['won']].itertuples(index=False):
        prev = earlier[earlier['player_id'] == r.player_id]
        losses = int((~prev['won']).sum())
        if len(prev) and prev['won'].sum() == 0 and losses >= MIN_FIRST_WIN_LOSSES:
            text = (f"{_p(r.player_id)} won his first Euroleague game against {_t(r.opp)} for {_t(r.team)} "
                    f"on {fmt_date(last['date'])}, after {losses} losses.")
            out.append(_pfact('player_first_win', text, active_ids, date=last['date'], cites_last=True,
                              value=losses))
    return out


def _high_fact(rows, m, a, b, active_ids):
    if len(m) < MIN_HIGH_MEETINGS or rows['pts'].max() <= 0:
        return []
    top = rows[rows['pts'] == rows['pts'].max()].iloc[-1]   # tie: most recent game
    text = (f"{_p(top['player_id'])}'s {int(top['pts'])} points on {fmt_date(top['date'])} are the most in a "
            f"Euroleague game between {_t(a)} and {_t(b)} since {SINCE}.")
    return [_pfact('player_high', text, active_ids, date=top['date'], value=top['pts'])]


def _leader_facts(rows, last, a, b, active_ids):
    after = rows.groupby('player_id')['pts'].sum()
    if after.empty or after.max() <= 0:
        return []
    latest = rows.groupby('player_id')['date'].max()
    top = max(after[after == after.max()].index, key=lambda i: (latest[i], i))   # tie: most recent player
    text = (f"{_p(top)} leads all players in points in Euroleague games between {_t(a)} and {_t(b)} "
            f"since {SINCE} ({int(after[top])}).")
    out = [_pfact('player_leader', text, active_ids, date=latest[top], value=after[top])]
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
        text = (f"{_p(pid)} passed {_p(q)} for {_ordinal(rank_after)} in points in Euroleague games "
                f"between {_t(a)} and {_t(b)} since {SINCE} ({int(after[pid])}).")
        out.append(_pfact('player_leader', text, active_ids, date=last['date'], cites_last=True,
                          value=after[pid], key='player_leader_pass'))
    return out


def _games_fact(rows, a, b, active_ids):
    counts = rows.groupby('player_id').size()
    if counts.empty or counts.max() < MIN_PLAYER_GAMES:
        return []
    latest = rows.groupby('player_id')['date'].max()
    top = max(counts[counts == counts.max()].index, key=lambda i: (latest[i], i))   # tie: most recent
    text = (f"{_p(top)} has played {int(counts[top])} Euroleague games between {_t(a)} and {_t(b)}, "
            f"the most since {SINCE}.")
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
    verb = 'has' if len(names) == 1 else 'have all' if len(names) > 2 else 'have both'
    text = (f"{who} {verb} played in Euroleague games between {_t(a)} and {_t(b)} for both clubs "
            f"since {SINCE}.")
    return [_pfact('both_sides', text, active_ids, date=max(latest[i] for i in shown), value=len(both))]


def _breakout_facts(rows, last, a, b, active_ids):
    cur = _last_rows(rows, last)
    earlier = rows.drop(cur.index)
    out = []
    for r in cur.itertuples(index=False):
        prev = earlier[earlier['player_id'] == r.player_id]
        if len(prev) < MIN_BREAKOUT_EARLIER or r.pts < MIN_BREAKOUT_POINTS or r.pts <= prev['pts'].max():
            continue
        if r.pts > prev['pts'].sum():
            tail = f"were more than his previous {len(prev)} meetings combined"
        else:
            tail = f"were his most in the matchup, topping his previous best of {int(prev['pts'].max())}"
        text = (f"{_p(r.player_id)}'s {int(r.pts)} points on {fmt_date(last['date'])} {tail} in Euroleague "
                f"games between {_t(a)} and {_t(b)}.")
        out.append(_pfact('player_breakout', text, active_ids, date=last['date'], cites_last=True,
                          value=r.pts))
    return out


def player_facts(games, m, a, b, active_ids):
    """Player-level facts for the pair (``m`` from ``meetings``); [] when they never met."""
    if m.empty:
        return []
    active_ids = {normalize_player_id(i) for i in active_ids}
    rows = _pair_rows(games, m, a, b)
    last = m.iloc[-1]
    facts = _perfect_facts(rows, a, b, active_ids)
    facts += _first_win_facts(rows, last, a, b, active_ids)
    facts += _high_fact(rows, m, a, b, active_ids)
    facts += _leader_facts(rows, last, a, b, active_ids)
    facts += _games_fact(rows, a, b, active_ids)
    facts += _both_sides_fact(rows, a, b, active_ids)
    facts += _breakout_facts(rows, last, a, b, active_ids)
    return facts


# ---------------------------------------------------------------- ranking and pair notes

PRIORITY = ['streak_snapped', 'player_perfect', 'streak_active', 'home_streak', 'team_record_fresh', 'big_games',
            'player_first_win', 'player_leader', 'player_high', 'margin_record', 'player_games', 'both_sides',
            'player_breakout', 'series', 'team_record']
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
    order.sort(key=lambda f: (not is_fresh(f), PRIORITY.index(f['key']), not f['active'], -f['value']))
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
    facts = team_facts(m, games, a, b) + player_facts(games, m, a, b, active_ids)
    ranked_src = rank_facts(facts, fresh)
    ids = set()
    for f in ranked_src:
        ids.update(re.findall(r'\{p:([^}]+)\}', f['text']))
    entry = {
        'meetings': len(m),
        'wins': {a: int((m['winner'] == a).sum()), b: int((m['winner'] == b).sum())},
        'last': {'date': str(last['date']), 'season': int(last['season']), 'round': _native(last['round']),
                 'phase': str(last['phase']), 'home': last['home'], 'away': last['away'],
                 'home_pts': int(last['home_pts']), 'away_pts': int(last['away_pts'])},
        'facts': ranked_src}
    return entry, ids


def current_teams(games, season, schedule_path):
    """Sorted codes of the clubs in the current season's rows; the schedule's clubs before round one."""
    cur = round_hooks._in_season(games, season)
    if not cur.empty:
        return sorted(set(cur['team']))
    with open(schedule_path, encoding='utf-8') as fh:
        sched = json.load(fh)
    return sorted({g[k] for g in sched for k in ('homecode', 'awaycode') if g.get(k)})


def build_rivalry_notes(games, season, teams):
    """The whole rivalry_notes.json payload: every pair of ``teams``."""
    cur = round_hooks._in_season(games, season)
    active_ids = {normalize_player_id(i) for i in cur['player_id']}
    pairs, ids = {}, set()
    for a, b in combinations(sorted(teams), 2):
        entry, used = pair_notes(games, a, b, season, active_ids)
        pairs[f'{a}-{b}'] = entry
        ids |= used
    return {'season': int(season), 'since': SINCE, 'players': player_names(games, ids), 'pairs': pairs}
