"""Rules for the Season Hub round hooks: career milestones and hot streaks.

All functions take a DataFrame with the ``player_games`` columns. Career totals
cover every season in the frame (its first is `since`); streaks and "upcoming"
only look at the current season.
"""
import calendar
import json
import os

import pandas as pd
import requests

import suproleague
from player_games import normalize_player_id
from season_config import FIRST_BOX_SEASON

STEPS = {'pts': 1000, 'reb': 500, 'ast': 500, 'fg3m': 100, 'gp': 100}
STREAKS = [('pts20', 3), ('pts10', 8), ('three', 8), ('pir15', 5), ('dd', 3)]

_PRIORITY = {'pts': 0, 'ast': 1, 'reb': 2, 'fg3m': 3, 'gp': 4}
MAX_REACHED_WITH_UPCOMING = 3
MAX_PER_STREAK_TYPE = 2

_STREAK_TEST = {
    'pts20': lambda r: r['pts'] >= 20,
    'pts10': lambda r: r['pts'] >= 10,
    'three': lambda r: r['fg3m'] >= 1,
    'pir15': lambda r: r['pir'] >= 15,
    'dd': lambda r: int(r['pts'] >= 10) + int(r['reb'] >= 10) + int(r['ast'] >= 10) >= 2,
}


def _in_season(games, season):
    return games[games['season'].astype(str) == str(season)]


def _sorted(df):
    return df.assign(_gc=pd.to_numeric(df['gamecode'], errors='coerce')).sort_values(
        ['date', '_gc']).drop(columns='_gc')


def _round_num(cur):
    return pd.to_numeric(cur['round'], errors='coerce')


def latest_round(cur):
    """(phase, round): the highest round number played this season (rounds rise across phases)."""
    nums = _round_num(cur)
    rnd = int(nums.max())
    first = _sorted(cur[nums == rnd]).iloc[0]
    return str(first['phase']), rnd


def round_games(cur):
    """Every game dated on or after the first game of the latest round (makeups included)."""
    nums = _round_num(cur)
    start = cur.loc[nums == nums.max(), 'date'].min()
    return cur[cur['date'] >= start]


def played_recently(cur, player_id):
    """True if the player is in one of his team's last two games this season."""
    mine = _sorted(cur[cur['player_id'] == player_id])
    if mine.empty:
        return False
    team = mine.iloc[-1]['team']
    team_games = _sorted(cur[cur['team'] == team].drop_duplicates('gamecode'))
    last_two = set(team_games['gamecode'].tail(2))
    return bool(set(mine['gamecode']) & last_two)


def _latest_info(cur):
    """player_id -> (name, team) from the player's latest game."""
    last = _sorted(cur).drop_duplicates('player_id', keep='last')
    return {r.player_id: (r.player_name, r.team) for r in last.itertuples()}


def milestones(games, season, limit=5):
    cur = _in_season(games, season)
    if cur.empty:
        return []
    info = _latest_info(cur)
    in_round = round_games(cur)
    round_ids = set(in_round['player_id'])

    totals = games.groupby('player_id')[['pts', 'reb', 'ast', 'fg3m']].sum()
    totals['gp'] = games.groupby('player_id').size()
    round_sums = in_round.groupby('player_id')[['pts', 'reb', 'ast', 'fg3m']].sum()
    round_sums['gp'] = in_round.groupby('player_id').size()
    season_sums = cur.groupby('player_id')[['pts', 'reb', 'ast', 'fg3m']].sum()
    season_gp = cur.groupby('player_id').size()

    reached, upcoming = [], []
    for pid in info:
        name, team = info[pid]
        best = None
        if pid in round_ids:
            for stat, step in STEPS.items():
                total = int(totals.at[pid, stat])
                before = total - int(round_sums.at[pid, stat])
                if total // step > before // step:
                    value = total // step * step
                    key = (_PRIORITY[stat], -value / step)
                    if best is None or key < best[0]:
                        best = (key, stat, value)
        if best:
            reached.append({'kind': 'reached', 'player_id': pid, 'name': name, 'team': team,
                            'stat': best[1], 'value': best[2], 'gap': 0,
                            'step': STEPS[best[1]]})
            continue
        if not played_recently(cur, pid):
            continue
        best = None
        for stat, step in STEPS.items():
            total = int(totals.at[pid, stat])
            gap = (total // step + 1) * step - total
            if stat == 'gp':
                ratio = float(gap) if gap == 1 else None
            else:
                avg = season_sums.at[pid, stat] / season_gp[pid]
                ratio = gap / avg if avg > 0 and gap <= avg else None
            if ratio is not None and (best is None or ratio < best[0]):
                best = (ratio, stat, total + gap, gap)
        if best:
            upcoming.append((best[0], name, {'kind': 'upcoming', 'player_id': pid, 'name': name,
                                             'team': team, 'stat': best[1], 'value': best[2],
                                             'gap': best[3],
                                             'step': STEPS[best[1]]}))

    reached.sort(key=lambda e: (_PRIORITY[e['stat']], -e['value'] / STEPS[e['stat']], e['name']))
    upcoming.sort(key=lambda t: (t[0], t[1]))
    upcoming = [t[2] for t in upcoming]
    n_reached = min(len(reached), max(MAX_REACHED_WITH_UPCOMING, limit - len(upcoming)), limit)
    return reached[:n_reached] + upcoming[:limit - n_reached]


def streaks(cur, limit=5):
    if cur.empty:
        return []
    round_ids = set(round_games(cur)['player_id'])
    info = _latest_info(cur)
    cur = _sorted(cur)
    out = []
    for pid, g in cur.groupby('player_id', sort=False):
        if pid not in round_ids:
            continue
        best = None
        for key, minimum in STREAKS:
            test = _STREAK_TEST[key]
            length = 0
            for _, row in g[::-1].iterrows():
                if not test(row):
                    break
                length += 1
            if length >= minimum:
                cand = (length / minimum, length, key)
                if best is None or cand[:2] > best[:2]:
                    best = cand
        if best:
            name, team = info[pid]
            out.append({'player_id': pid, 'name': name, 'team': team, 'type': best[2],
                        'length': best[1], 'all_season': best[1] == len(g), '_r': best[0]})
    out.sort(key=lambda e: (-e['_r'], -e['length'], e['name']))
    for e in out:
        del e['_r']
    picked, per_type = [], {}
    for e in out:
        if per_type.get(e['type'], 0) < MAX_PER_STREAK_TYPE:
            per_type[e['type']] = per_type.get(e['type'], 0) + 1
            picked.append(e)
    return picked[:limit]


def build_round_hooks(games, season):
    cur = _in_season(games, season)
    if cur.empty:
        return {'season': season, 'phase': None, 'round': None, 'milestones': [], 'streaks': []}
    phase, rnd = latest_round(cur)
    first = int(pd.to_numeric(games['season']).min())      # only said where it is before the box scores
    return {'season': season, 'phase': phase, 'round': rnd, **({'since': first} if first < FIRST_BOX_SEASON else {}),
            'milestones': milestones(games, season), 'streaks': streaks(cur)}


def _int_or_none(v):
    return None if pd.isna(v) else int(v)


def on_this_day(games, birthdays, per_group=3):
    """'MM-DD' -> games (PIR, then points) plus birthdays.

    A SuproLeague game has no PIR (`pir` is None, `comp` = 'S'): it is ordered by its points among the others' PIR. So
    is a game of FIBA's seasons, which may also lack rebounds or assists (None).
    Per day: the top ``per_group`` games from years before the latest game's year, plus the top
    ``per_group`` from that year on, so the page (which drops the current year) always has history.
    """
    out = {}
    for m in range(1, 13):
        for d in range(1, calendar.monthrange(2024, m)[1] + 1):
            out[f'{m:02d}-{d:02d}'] = {'games': [], 'birthdays': []}
    df = games[games['date'].notna()].copy()
    df['_pts'] = pd.to_numeric(df['pts'], errors='coerce').astype(float).fillna(0)
    pir = pd.to_numeric(df['pir'], errors='coerce').astype(float)
    df['_supro'] = suproleague.is_supro(pd.to_numeric(df['season'], errors='coerce'),
                                        pd.to_numeric(df['gamecode'], errors='coerce')).astype(bool)
    # FIBA's seasons and the SuproLeague: a figure may be missing, and PIR always is
    df['_gaps'] = df['_supro'] | (pd.to_numeric(df['season'], errors='coerce') < FIRST_BOX_SEASON)
    df['_pir'] = pir.mask(df['_gaps'] & pir.isna(), df['_pts']).fillna(0)
    df = df.sort_values(['_pir', '_pts'], ascending=False, kind='stable')
    build_year = int(str(df['date'].max())[:4]) if len(df) else 0
    counts = {}
    for r, supro, gaps, rank in zip(df.itertuples(), df['_supro'], df['_gaps'], df['_pir']):
        figure = _int_or_none if gaps else int
        date = str(r.date)
        day = out.get(date[5:10])
        if day is None:
            continue
        group = (date[5:10], int(date[:4]) >= build_year)
        if counts.get(group, 0) >= per_group:
            continue
        counts[group] = counts.get(group, 0) + 1
        ordered = (-rank, -int(r.pts))
        day['games'].append((ordered, {
            'year': int(date[:4]), 'season': int(r.season), 'gamecode': int(r.gamecode),
            'player_id': r.player_id, 'name': r.player_name, 'team': r.team, 'opp': r.opp,
            'pts': int(r.pts), 'reb': figure(r.reb), 'ast': figure(r.ast), 'pir': figure(r.pir),
            'team_pts': _int_or_none(r.team_pts), 'opp_pts': _int_or_none(r.opp_pts), **({'comp': 'S'} if supro else {})}))
    for day in out.values():
        day['games'] = [g for _, g in sorted(day['games'], key=lambda x: x[0])]
    for b in sorted(birthdays, key=lambda b: (b['birth_date'][:4], b['name'])):
        day = out.get(b['birth_date'][5:10])
        if day is not None:
            day['birthdays'].append({'player_id': b['player_id'], 'name': b['name'],
                                     'year': int(b['birth_date'][:4])})
    return out


def fetch_birthdays(season, cache_path, get=requests.get):
    """Roster birth dates for the season; falls back to the cache file, else []."""
    url = (f'https://api-live.euroleague.net/v2/competitions/E/seasons/E{season}'
           f'/people?personType=J')
    try:
        resp = get(url, timeout=10)
        resp.raise_for_status()
        out = []
        for item in resp.json()['data']:
            p = item['person']
            if p.get('birthDate') and p.get('code'):
                out.append({'player_id': normalize_player_id(p['code']), 'name': p['name'],
                            'birth_date': p['birthDate'][:10]})
        if not out:
            raise ValueError('empty roster')
    except Exception:
        try:
            with open(cache_path, encoding='utf-8') as f:
                cached = json.load(f)
            return cached if isinstance(cached, list) else []
        except Exception:
            return []
    try:
        os.makedirs(os.path.dirname(cache_path) or '.', exist_ok=True)
        with open(cache_path, 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False)
    except OSError:
        pass
    return out
