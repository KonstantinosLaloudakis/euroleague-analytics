"""Per-game rotation data: who was on court when, from detailed stints. Pure; no file I/O."""


def game_length(periods):
    """Game seconds: 2400 regulation plus 300 per overtime period (max PERIOD above 4)."""
    top = max(int(p) for p in periods)
    return 2400 + 300 * (top - 4 if top > 4 else 0)


LINEUP_SECONDS = 90    # a five is listed from 1.5 minutes together


def five_totals(stints, players):
    """{(side, the five's places in `players`): (seconds, margin from its side)} over all stints."""
    place = {(p['t'], p['name']): i for i, p in enumerate(players)}
    totals = {}
    for s in stints:
        margin = int(round(s['pts_a'] - s['pts_b']))
        for side, sign in (('a', 1), ('b', -1)):
            if len(s['lineup_' + side]) != 5:
                continue
            key = (side, tuple(sorted(place[side, name] for name in s['lineup_' + side])))
            sec, net = totals.get(key, (0, 0))
            totals[key] = (sec + s['sec'], net + sign * margin)
    return totals


def top_lineups(totals):
    """Per side the fives Replay lists: the two best margins, and the worst when it is negative and another one.
    Equal margins: the longer time first, then the order of players."""
    out = {}
    for side in 'ab':
        rows = sorted(((net, sec, who) for (t, who), (sec, net) in totals.items()
                       if t == side and sec >= LINEUP_SECONDS), key=lambda r: (-r[0], -r[1], r[2]))
        listed = rows[:2]
        worst = min(rows, key=lambda r: (r[0], -r[1], r[2]), default=None)
        if worst and worst[0] < 0 and worst not in listed:
            listed.append(worst)
        out[side] = [{'p': list(who), 's': sec, 'n': net} for net, sec, who in listed]
    return out


def game_rotation(stints, codes, length, approx):
    """Per-game rotation dict (without `gc`), or None when the stints cover under 90% of `length`.

    `stints` come from `lineup_utils.extract_stints_detailed` (contiguous in time); `codes` maps a
    lineup name to its career code or None. A player's `iv` runs merge consecutive stints he is in,
    so a sub out and in at the same second stays one run. pm is from the player's own side."""
    if not stints or sum(s['sec'] for s in stints) < 0.9 * length:
        return None

    first = stints[0]
    players = {}    # (side, name) -> player dict
    open_run = {}   # (side, name) -> [start, end, pm] of the run still open
    for s in stints:
        end = s['start'] + s['sec']
        for side, lineup, own, opp in (('a', s['lineup_a'], s['pts_a'], s['pts_b']),
                                       ('b', s['lineup_b'], s['pts_b'], s['pts_a'])):
            pm = int(round(own - opp))
            here = set()
            for name in lineup:
                key = (side, name)
                here.add(key)
                if key not in players:
                    players[key] = {'code': codes.get(name), 'name': name, 't': side,
                                    'st': int(name in first['lineup_' + side]),
                                    'sec': 0, 'pm': 0, 'iv': []}
                p = players[key]
                p['sec'] += s['sec']
                p['pm'] += pm
                run = open_run.get(key)
                if run is None:
                    # A run starting where the previous one ended (a zero-length stint between) continues it
                    if p['iv'] and p['iv'][-1][1] == s['start']:
                        run = p['iv'][-1]
                    else:
                        run = [s['start'], end, 0]
                        p['iv'].append(run)
                    open_run[key] = run
                run[1] = end
                run[2] += pm
            for key in [k for k in open_run if k[0] == side and k not in here]:
                del open_run[key]

    ordered = sorted(players.values(),
                     key=lambda p: (p['t'], -p['st'], p['iv'][0][0], p['name']))
    gt_start = next((s['start'] for s in stints if s.get('gt')), None)
    return {'ta': first['team_a'], 'tb': first['team_b'], 'len': length, 'approx': bool(approx),
            'gt': None if gt_start is None else [gt_start, length], 'players': ordered,
            'lu': top_lineups(five_totals(stints, ordered))}


def team_heat(games):
    """Season summary per team from per-game rotation dicts (the `players`/`ta`/`tb` shape of the
    game files): `{code: {'games', 'players': [{code, name, gp, gs, mpg, heat}]}}`.

    `heat[m]` (m = 0..39) is the share, 0-100, of the team's games in which the player is on court
    at second 60*m + 30 (a run covers start <= t < end). A player is keyed by code, else name, so a
    traded player appears under each team with that team's games only; a listed player with 0
    seconds counts in gp but adds nothing to heat. Ordered by mpg, then gp (both descending), then name."""
    teams = {}
    for g in games:
        for side, code in (('a', g['ta']), ('b', g['tb'])):
            team = teams.setdefault(code, {'games': 0, 'players': {}})
            team['games'] += 1
            for p in g['players']:
                if p['t'] != side:
                    continue
                acc = team['players'].setdefault(p['code'] or p['name'], {
                    'code': p['code'], 'name': p['name'], 'gp': 0, 'gs': 0, 'sec': 0, 'on': [0] * 40})
                acc['gp'] += 1
                acc['gs'] += int(p['st'])
                acc['sec'] += p['sec']
                for m in range(40):
                    t = 60 * m + 30
                    if any(s <= t < e for s, e, _ in p['iv']):
                        acc['on'][m] += 1
    out = {}
    for code, team in teams.items():
        n = team['games']
        rows = [{'code': a['code'], 'name': a['name'], 'gp': a['gp'], 'gs': a['gs'],
                 'mpg': round(a['sec'] / a['gp'] / 60, 1),
                 'heat': [int(round(100 * c / n)) for c in a['on']]}
                for a in team['players'].values()]
        rows.sort(key=lambda r: (-r['mpg'], -r['gp'], r['name']))
        out[code] = {'games': n, 'players': rows}
    return out
