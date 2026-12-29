"""Leaders by shot zone: who scores most and most accurately from each part of the court.

Pure (no file access); build_shot_quality.py does the reading and writing.

- Zones: `close` = a two within CLOSE_CM of the basket, `long` = any other two; threes are `corner` or `other`
  by the sector of shot_quality.prepare. Shots at exactly (0, 0) or without coordinates are in no zone.
- Close ends at 3 m, not at the 1.5 m of the page's "rim": arenas record twos differently, and at 1.5 m even
  visiting teams' accuracy depends on the arena (about 5 points of FG%, again the next season); within 3 m that
  falls to about 2.5 (spec: superpowers/specs/2026-12-29-zone-leaders-design.md).
- A player is compared with the league's plain accuracy in the zone that season. `beyond`
  (shot_quality.mark_beyond, once per list) marks a result that an average shooter with as many attempts
  would not explain.
"""
import numpy as np

import shot_quality as sq

CLOSE_CM = 300
ZONES = ('close', 'long', 'corner', 'other')
MIN_SEASON = {'close': 60, 'long': 30, 'corner': 25, 'other': 60}
MIN_CAREER = {'close': 300, 'long': 150, 'corner': 100, 'other': 300}
FULL_FLOOR = 150   # the attempts the page's main list asks for in a finished season
TOP = 5


def season_min(floor):
    """A season's minimum attempts by zone, when the page's main list asks for `floor` attempts."""
    return {z: round(n * floor / FULL_FLOOR) for z, n in MIN_SEASON.items()}


def _zone(df):
    two = np.where(df['d'] <= CLOSE_CM, 'close', 'long')
    return np.where(df['value'] == 2, two, np.where(df['sector'] == 'corner', 'corner', 'other'))


def _season_list(season_file, zone, minimum):
    """The players of one season file with `minimum` attempts in a zone, those beyond chance marked."""
    att, made = season_file['league'][zone]
    rows = []
    for player in season_file['players']:
        n, m = player.get(zone, (0, 0))
        if n and n >= minimum:
            p = made / att
            rows.append({'code': player['code'], 'fga': n, 'pts': m, 'xpts': n * p, 'var': n * p * (1 - p),
                         'above': m / n - p})   # not (pts - xpts) / fga: equal FG% must tie exactly
    sq.mark_beyond(rows)
    return rows


def season_zones(season, df, floor):
    """A season's file from its prepared shots (columns code, name, team, value, sector, d, made)."""
    located = df['d'] > 0   # False without coordinates too
    shots, left_out = df[located], df[~located]
    shots = shots.assign(shot_zone=_zone(shots))

    counts = df.groupby(['code', 'team']).size().reset_index(name='n') \
        .sort_values(['code', 'n', 'team'], ascending=[True, False, True])
    teams = counts.groupby('code')['team'].apply(list).to_dict()
    names = df.drop_duplicates('code', keep='last').set_index('code')['name'].to_dict()

    league = {z: [0, 0] for z in ZONES}
    players = {}
    by_player = shots.groupby(['code', 'shot_zone'])['made'].agg(att='size', made='sum')
    for (code, zone), att, made in by_player.itertuples():
        player = players.setdefault(code, {'code': code, 'name': names[code], 'teams': teams[code]})
        player[zone] = [int(att), int(made)]
        league[zone][0] += int(att)
        league[zone][1] += int(made)

    payload = {'season': season, 'min': season_min(floor), 'league': league,
               'left_out': [len(left_out), int(left_out['made'].sum())],
               'players': [players[code] for code in sorted(players)]}
    payload['beyond'] = {z: sorted(r['code'] for r in _season_list(payload, z, payload['min'][z]) if r.get('beyond'))
                         for z in ZONES}
    return payload


def _totals(files, seasons, zone):
    """Each player's sums over these seasons in one zone, from the season files' whole-number counts."""
    totals = {}
    for s in sorted(seasons):
        att, made = files[s]['league'][zone]
        for player in files[s]['players']:
            if zone not in player:
                continue
            n, m = player[zone]
            p = made / att
            t = totals.setdefault(player['code'], {'code': player['code'], 'first': s, 'fga': 0, 'pts': 0,
                                                   'xpts': 0.0, 'var': 0.0})
            t.update(name=player['name'], last=s)
            t['fga'] += n
            t['pts'] += m
            t['xpts'] += n * p
            t['var'] += n * p * (1 - p)
    return totals


def _above(row):
    """FG% above the league, as a fraction."""
    return (row['pts'] - row['xpts']) / row['fga']


def _career_list(files, seasons, zone):
    """Careers with MIN_CAREER attempts in a zone, those beyond chance marked, most accurate first."""
    rows = [t for t in _totals(files, seasons, zone).values() if t['fga'] >= MIN_CAREER[zone]]
    sq.mark_beyond(rows)
    # rounded: (pts - xpts) / fga of two equal records can differ in the last bit, and a tie goes by code
    return sorted(rows, key=lambda r: (-round(_above(r), 12), r['code']))


def _mean(values, nd):
    return round(sum(values) / len(values), nd) if values else None


def _correlation(pairs):
    """{'r', 'n'} of (x, y) pairs; r is None for fewer than 3 pairs or a side that never varies."""
    r = None
    if len(pairs) >= 3:
        x, y = np.array(pairs).T
        if np.ptp(x) > 0 and np.ptp(y) > 0:
            r = round(float(np.corrcoef(x, y)[0, 1]), 2)
    return {'r': r, 'n': len(pairs)}


def _check_zone(files, done, zone):
    """What the finished seasons `done` say about one zone, with the full season minimum."""
    lists = {s: _season_list(files[s], zone, MIN_SEASON[zone]) for s in done}
    last = done[-1]

    pairs, top = [], []   # (above the league in one season, the same the season after)
    for s in done:
        following = {r['code']: r['above'] for r in lists.get(s + 1, [])}
        best = sorted(lists[s], key=lambda r: (-r['above'], r['code']))[:TOP]
        pairs += [(r['above'], following[r['code']]) for r in lists[s] if r['code'] in following]
        top += [(r['above'], following[r['code']]) for r in best if r['code'] in following]

    halves = [_totals(files, [s for s in done if s % 2 == odd], zone) for odd in (0, 1)]
    half_min = MIN_CAREER[zone] / 2
    odd_even = [tuple(_above(h[code]) for h in halves) for code in sorted(set(halves[0]) & set(halves[1]))
                if all(h[code]['fga'] >= half_min for h in halves)]

    careers = _career_list(files, done, zone)
    marked = [r for r in careers if r.get('beyond')]
    in_zone = sum(files[s]['league'][zone][0] for s in done)
    in_zones = sum(files[s]['league'][z][0] for s in done for z in ZONES)
    att, made = files[last]['league'][zone]
    return {
        'share': round(in_zone / in_zones, 3) if in_zones else None,
        'league': round(made / att, 3) if att else None,
        'listed': len(lists[last]),
        'marked': sum('beyond' in r for r in lists[last]),
        'marked_per_season': _mean([sum('beyond' in r for r in lists[s]) for s in done], 1),
        'next': _correlation(pairs),
        'top5': {'now': _mean([a for a, _ in top], 3), 'next': _mean([b for _, b in top], 3), 'n': len(top)},
        'careers': {'listed': len(careers), 'marked': len(marked), 'above': sum(_above(r) > 0 for r in marked)},
        'odd_even': _correlation(odd_even),
    }


def career_zones(files, completed):
    """career.json from every season's file {season: payload}; `check` uses the `completed` ones only."""
    lists = {}
    for z in ZONES:
        lists[z] = []
        for r in _career_list(files, files, z):
            row = {'code': r['code'], 'name': r['name'], 'first': r['first'], 'last': r['last'], 'fga': r['fga'],
                   'made': r['pts'], 'exp': round(r['xpts'], 3), 'var': round(r['var'], 3)}
            if r.get('beyond'):
                row['beyond'] = True
            lists[z].append(row)
    done = sorted(set(files) & set(completed))
    check = None
    if done:
        check = {'from': done[0], 'to': done[-1], 'zones': {z: _check_zone(files, done, z) for z in ZONES}}
    return {'min': MIN_CAREER, 'lists': lists, 'check': check}
