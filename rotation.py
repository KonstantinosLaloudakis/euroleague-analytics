"""Per-game rotation data: who was on court when, from detailed stints. Pure; no file I/O."""


def game_length(periods):
    """Game seconds: 2400 regulation plus 300 per overtime period (max PERIOD above 4)."""
    top = max(int(p) for p in periods)
    return 2400 + 300 * (top - 4 if top > 4 else 0)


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
            'gt': None if gt_start is None else [gt_start, length], 'players': ordered}
