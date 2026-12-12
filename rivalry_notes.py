"""Rules for Rivalry Notes: shareable all-time facts about a pair of Euroleague clubs.

All functions take a DataFrame with the ``player_games`` columns (one row per player per game).
Team facts cover every season in the frame ("since 2007-08"); text uses ``{t:CODE}`` tokens for clubs
(the page fills in names) and writes dates, scores and numbers out in full.
"""
import pandas as pd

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
