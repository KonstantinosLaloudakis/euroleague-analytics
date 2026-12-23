"""What the clock does to a shot: each field goal's situation, read from the play-by-play before it.

Pure helpers (no file I/O); build_shot_quality.py writes docs/data/shots/clock.json with them.

Only the previous live event and the clock are used, never anything that depends on the outcome (fouls,
assists, blocks, dunk/layup labels, the shot file's own FASTBREAK flags). The feed has no shot clock, so
"late" is the time since the possession started, or since the team's own offensive rebound.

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
import pandas as pd

from big_moments import _is_minute_only
from possessions import MAKE_POINTS, SHOTS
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
    out, period = [], None
    kind, by, at, who = 'start', '', 0, ''   # previous live event: what, team, clock, player
    poss = None                              # (how it started, team, clock)
    for i, t in enumerate(types):
        team, rem = teams[i], rems[i]
        if periods[i] != period:
            period, poss = periods[i], None
            kind, by, at, who = 'start', '', rem, ''
        if t in SHOTS:
            if poss is None or poss[1] != team:
                start = {'score': 'score' if by != team else 'other', 'steal': 'steal', 'dreb': 'dreb'}.get(kind, 'other')
                poss = (start, team, at)
            own = kind == 'oreb' and by == team
            rebounder = 'team' if not who else 'self' if who == players[i] else 'mate'
            out.append((ids[i], t, players[i], situation(rem, at - rem, poss[2] - rem, poss[0], own, rebounder)))
            made = t in MAKE_POINTS
            kind, by, at, who = 'score' if made else 'miss', team, rem, players[i]
            if made:
                poss = None
        elif t in FT_TYPES:
            made = t == 'FTM'
            kind, by, at, who = 'score' if made else 'miss', team, rem, players[i]
            if made:
                poss = None
        elif t == 'O':
            kind, by, at, who = 'oreb', team, rem, players[i]
        elif t == 'D':
            kind, by, at, who = 'dreb', team, rem, players[i]
            poss = ('dreb', team, rem)
        elif t == 'ST':
            kind, by, at, who = 'steal', team, rem, players[i]
            poss = ('steal', team, rem)
        elif t == 'TO':
            stolen = any(types[j] == 'ST' for j in range(max(0, i - 2), min(len(types), i + 3)))
            kind, by, at, who = 'steal' if stolen else 'turnover', '', rem, ''
            poss = None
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
