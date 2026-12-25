"""What the clock does to a shot: each field goal's situation, read from the play-by-play before it.

Pure helpers (no file I/O); build_shot_quality.py writes docs/data/shots/clock.json with them.

How and when the possession started comes from possessions.game_possessions. Besides that only the previous live
event and the clock are used, never anything that depends on the outcome (fouls, assists, blocks, dunk/layup
labels, the shot file's own FASTBREAK flags). The feed has no shot clock, so "late" is the time since the
possession started, or since the team's own offensive rebound. A team that shoots free throws and goes on (an
unsportsmanlike foul) starts again from there.

Situations do not overlap; a shot takes the first one that fits, in the order of SITUATIONS:
- buzzer        last 2 s of a period
- putback       within 3 s of the shooter's own offensive rebound
- kickout       within 3 s of a teammate's offensive rebound
- steal         within 4 s of a steal
- break         within 5-8 s of a steal, or 8 s of a defensive rebound
- late          21 s or more into the possession (23 after a made basket or free throw, 12 after an
                offensive rebound)
- other         everything else
The definitions and what they were tested on: superpowers/reports/2026-12-23-shot-timing-check.md.
"""
from bisect import bisect_right

import pandas as pd

from big_moments import _is_minute_only
from possessions import SHOTS, game_possessions
from timeouts import FT_TYPES, prepare_game, row_clock

SITUATIONS = ['buzzer', 'putback', 'kickout', 'steal', 'break', 'late', 'other']
ZONES = ['rim', 'mid', 'three']
BUZZER_S = 2
PUTBACK_S = 3
STEAL_S = 4
BREAK_S = 8
LATE_S = 21
LATE_AFTER_SCORE_S = 23
LATE_AFTER_OREB_S = 12
MIN_TIMED = 0.5  # a season needs this share of its shots with a real clock
JOIN = ['Gamecode', 'NUM_ANOT', 'ID_ACTION', 'code']
STARTED = {'steal': 'steal', 'rebound': 'dreb', 'score': 'score'}   # a possession's start as situation() names it


def _text(v):
    return v.strip() if isinstance(v, str) else ''


def situation(rem, since_event, since_start, start, own_rebound, rebounder):
    """One shot's situation. rem = seconds left in the period; since_event = seconds since the previous live
    event; since_start = seconds since the possession started; start = how it started ('steal', 'dreb', 'score' or
    'other'); own_rebound = the previous live event was the team's offensive rebound, by rebounder
    ('self', 'mate' or 'team'). A negative time (clock corrected in the feed) fits no timed situation."""
    if rem <= BUZZER_S:
        return 'buzzer'
    if own_rebound:
        if 0 <= since_event <= PUTBACK_S and rebounder != 'team':
            return 'putback' if rebounder == 'self' else 'kickout'
        return 'late' if since_event >= LATE_AFTER_OREB_S else 'other'
    if start == 'steal' and 0 <= since_start <= STEAL_S:
        return 'steal'
    if start in ('steal', 'dreb') and 0 <= since_start <= BREAK_S:
        return 'break'
    return 'late' if since_start >= (LATE_AFTER_SCORE_S if start == 'score' else LATE_S) else 'other'


def game_situations(game_df):
    """[(play id, action, player code, situation)] for a game's field goals, or [] when its clock shows
    minutes only."""
    g = prepare_game(game_df)
    if _is_minute_only(g['MARKERTIME'].to_numpy()):
        return []
    types = [_text(x) for x in g['PLAYTYPE']]
    teams = [_text(x) for x in g['CODETEAM']]
    players = [_text(x).lstrip('P') for x in g['PLAYER_ID']]
    ids = g['NUMBEROFPLAY'].tolist()
    periods, rems = row_clock(g)
    possessions = game_possessions(g)
    firsts = [q['row'] for q in possessions]
    out, period = [], None
    oreb, by, at, who = False, '', 0, ''     # previous live event: offensive rebound?, team, clock, player
    opened = 0                               # its clock when the current possession's first event came
    thrown = {}                              # team -> row of its last free throw
    for i, t in enumerate(types):
        team, rem = teams[i], rems[i]
        if periods[i] != period:
            period = periods[i]
            oreb, by, at, who = False, '', rem, ''
        k = bisect_right(firsts, i) - 1
        if k >= 0 and firsts[k] == i:
            opened = at
        if t in SHOTS:
            q = possessions[k] if k >= 0 and possessions[k]['team'] == team else None
            if q is None or q['row'] <= thrown.get(team, -1):   # after its own free throws the ball is put in again
                start, since = 'other', at
            else:
                start = STARTED.get(q['start'], 'other')
                since = opened if q['began'] is None else rems[q['began']]
            own = oreb and by == team
            rebounder = 'team' if not who else 'self' if who == players[i] else 'mate'
            out.append((ids[i], t, players[i], situation(rem, at - rem, since - rem, start, own, rebounder)))
        elif t in FT_TYPES:
            thrown[team] = i
        if t in SHOTS or t in FT_TYPES or t in ('O', 'D', 'ST', 'TO'):
            oreb, by, at, who = t == 'O', team, rem, players[i]
    return out


def season_situations(pbp):
    """One row per timed field goal of a season's play-by-play: JOIN columns plus `situation`."""
    rows = [(int(gc), *r) for gc, g in pbp.groupby('Gamecode', sort=False) for r in game_situations(g)]
    return pd.DataFrame(rows, columns=JOIN + ['situation']).drop_duplicates(JOIN)


def season_table(shots, pbp):
    """{'shots', 'timed', 'rows': {situation: {zone: [attempts, made, expected makes]}}} from shots with xpts, or None
    when under MIN_TIMED of them have a real clock. A shot without its play-by-play row is left out."""
    if not len(shots):
        return None
    key = shots.assign(ID_ACTION=shots['ID_ACTION'].str.strip(), code=shots['code'].str.strip())
    df = key.merge(season_situations(pbp), on=JOIN, how='inner', validate='many_to_one')
    if len(df) < MIN_TIMED * len(shots):
        return None
    df['exp'] = df['xpts'] / df['value']
    g = df.groupby(['situation', 'zone']).agg(n=('made', 'size'), made=('made', 'sum'), exp=('exp', 'sum'))
    rows = {}
    for s in SITUATIONS:
        cells = {z: [int(g.loc[(s, z), 'n']), int(g.loc[(s, z), 'made']), round(float(g.loc[(s, z), 'exp']), 2)]
                 if (s, z) in g.index else [0, 0, 0.0] for z in ZONES}
        rows[s] = cells
    return {'shots': len(shots), 'timed': len(df), 'rows': rows}
