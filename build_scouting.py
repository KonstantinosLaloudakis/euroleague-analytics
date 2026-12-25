"""Build the Scouting Report's files: how each listed player plays, the club numbers beside him, what of a player's
numbers lasts after a change of club and what happened after earlier moves.

Reads:  data_cache/player_games_{S}.csv, data_cache/coaches_{S}.json, data_cache/team_totals_{S}.json,
        data_cache/birth_dates.json, data_cache/pbp_{S}.csv (current season: the file build_lineups.pbp_source picks),
        data/shot_data_{S}_{S}.csv, schedule_{S}.json
Writes: data_cache/roles_{S}.json = {player code: [baskets followed by a teammate's assist, baskets]},
        docs/data/scouting/index.json and {code}.json per listed player

  python build_scouting.py [--all] [--cache-dir D] [--data-dir D] [--out D]

Reading every season of play-by-play is too slow for every run, so the roles files are committed: the default run
rewrites the current season, --all every season. Every other number is made again on each run. Files are rewritten only
when their bytes change, and the files of players no longer listed are removed. A completed season without box scores,
coach codes or roles is an error (exit 1, no page file written). Trouble with the current season keeps the old files (a
message, exit 0). A season without shot data only leaves its shots out, with a warning.

In index.json: `season` = the latest with games, `over` = it has a champion. `clubs` = {club: {stat: [value, rank,
clubs ranked], gp: games behind them}}. A player's `s` = the season of his numbers (this one, or the one before until he
reaches the bar); `tm`, only on those who played for more than one club in it = those clubs in playing order; `p` = the share of the other listed players he does better than;
`l` = his latest season that reaches the bar of the lasting rows, null without one; then `b` = those numbers of season
`s`, shown without ranges. Parts 4 and 5 (`lasting`, `after`)
use completed seasons only.
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

import build_lineups
import clubs
import coach_pages
import fetch_birth_dates
import projections
import scouting
import shot_quality
import team_totals
from build_onoff import write_if_changed
from page_data import DATA_DIR, load_games, write_files
from season_config import ALL_SEASONS, CURRENT_SEASON

CACHE_DIR = build_lineups.CACHE_DIR
PBP_COLUMNS = ['Gamecode', 'CODETEAM', 'PLAYER_ID', 'PLAYTYPE']
SHOT_DIR = 'data'
SHOT_COLUMNS = ['ID_PLAYER', 'ID_ACTION', 'COORD_X', 'COORD_Y']
CLUB_STATS = ['fg3_rate', 'efg', 'tov_rate', 'oreb_rate', 'dreb_rate', 'fta_rate']
# his place among the listed players: stat -> is more better?
PLACES = {'tov': False, 'oreb': True, 'dreb': True}
SHARES = ('asd', 'used', 'f3', 'efg', 'ftr', 'p3')     # 3 decimals, the other numbers 1


def _roles_path(season, cache_dir):
    return os.path.join(cache_dir, f'roles_{season}.json')


def _pbp_path(season, cache_dir):
    """The current season of the real cache is read from the same file as the lineups."""
    if season == CURRENT_SEASON and os.path.realpath(cache_dir) == os.path.realpath(CACHE_DIR):
        return build_lineups.pbp_source(season)
    return os.path.join(cache_dir, f'pbp_{season}.csv')


def write_roles(season, cache_dir=CACHE_DIR):
    """Count one season's assisted baskets; True when its file changed. Raises when the play-by-play cannot be read
    or has no baskets."""
    path = _pbp_path(season, cache_dir)
    roles = scouting.assisted(pd.read_csv(path, usecols=PBP_COLUMNS, low_memory=False))
    if not roles:
        raise ValueError(f'no baskets in {path}')
    return write_if_changed(_roles_path(season, cache_dir), dict(sorted(roles.items())))


def load_roles(season, cache_dir=CACHE_DIR):
    """{player code: [assisted, baskets]} as stored; {} when the season has no file."""
    try:
        with open(_roles_path(season, cache_dir), encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


# ── The page ─────────────────────────────────────────────────────────────────

def _r(x, nd=1):
    """Rounded float, None for a missing value, never -0.0."""
    return None if x is None or not np.isfinite(x) else round(float(x), nd) + 0.0


def _values(row, keys):
    return {k: _r(row[k], 3 if k in SHARES else 1) for k in keys}


def places(players):
    """{player: {stat: the share of the other listed players with a value he does better than}} for PLACES."""
    out = {p: {} for p in players['player']}
    for stat, more in PLACES.items():
        values = players[stat].round(9) * (1 if more else -1)       # equal but for floating-point noise
        others = values.count() - 1
        worse = values.rank(method='min') - 1
        for player, n in zip(players['player'], worse):
            out[player][stat] = _r(n / others, 3) if others > 0 and np.isfinite(n) else None
    return out


def _lasting_values(row):
    """The values of the lasting rows of one season; the three-point percentage only with enough tries."""
    v = _values(row, scouting.LASTING)
    if row['fg3a'] < scouting.L_THREES:
        v['p3'] = None
    return v


def _latest(table, season):
    """{player: the values of his latest season, this one or the last, that reaches the bar of the lasting rows}."""
    rows = table[table['season'].isin([season - 1, season]) & scouting.reaches_bar(table)]
    out = {}
    for r in rows.sort_values('season', kind='stable').to_dict('records'):
        out[r['player']] = {'s': int(r['season']), 'v': _lasting_values(r)}
    return out


def _histories(pg, table, roles, shots, players):
    """{code: the payload of his file}."""
    teams = pg.groupby(['season', 'player_id'])['team'].unique()
    league = {s: _r(sum(a for a, _ in r.values()) / sum(b for _, b in r.values()), 3) if r else None
              for s, r in roles.items()}
    out = {}
    for r in table[table['player'].isin(players)].sort_values('season', kind='stable').itertuples():
        out.setdefault(r.player, {'c': r.player, 'seasons': []})['seasons'].append({
            's': int(r.season), 't': list(teams[(r.season, r.player)]), 'gp': int(r.gp), 'mpg': _r(r.mpg),
            'asd': roles.get(r.season, {}).get(r.player, [0, 0]), 'lg': league.get(r.season),
            'shots': shots.get(r.player, {}).get(int(r.season), [])})
    return out


def build(pg, roles, born, totals, current, shots):
    """(index payload, {code: payload of the player's file}). `pg` = player-games, `roles` = {season: {code: [assisted,
    baskets]}}, `born` = {player: birth date}, `totals` = team_totals.frame, `shots` = {code: {season: [[x, y,
    made]]}}."""
    pg = pg.sort_values(['season', 'date', 'gamecode'], kind='stable')
    tg = coach_pages.team_games(pg, totals)
    table = scouting.season_table(pg, roles, totals)
    waiting = clubs.open_season(tg, current)
    seasons = sorted(int(s) for s in table['season'].unique())
    season = current if current in seasons else seasons[-1]
    last = max((s for s in seasons if s != waiting), default=season - 1)        # the last completed season

    listed = scouting.listed(table, season)
    names = pg.groupby('player_id')['player_name'].last().to_dict()
    place, latest = places(listed), _latest(table, season)
    players = [{'c': r['player'], 'n': names[r['player']], 't': r['team'],
                'age': projections.whole_age(born.get(r['player']), season), 's': int(r['s']), 'gp': int(r['gp']),
                'mpg': _r(r['mpg']), 'pts': _r(r['pts']), 'v': _values(r, ('asd', 'used', 'f3', 'efg', 'ftr')),
                'p': place[r['player']], 'l': latest.get(r['player'])}
               for r in listed.to_dict('records')]
    # without a season that reaches the bar, the same numbers of the listed season stand without ranges
    for p, r in zip(players, listed.to_dict('records')):
        if p['l'] is None:
            p['b'] = _lasting_values(r)
    teams = pg.groupby(['season', 'player_id'])['team'].unique()
    for p in players:
        theirs = list(teams[(p['s'], p['c'])])
        if len(theirs) > 1:
            p['tm'] = theirs
    now = tg[tg['season'] == season]
    stats, games = clubs.team_stats(now), now.groupby('team').size()
    index = {
        'season': season, 'over': waiting is None, 'players': players,
        'clubs': {team: {**{k: [v[k]['v'], v[k]['rank'], v[k]['teams']] for k in CLUB_STATS}, 'gp': int(games[team])}
                  for (_, team), v in sorted(stats.items())},
        'sd': {k: _r(listed[k].std(), 3) for k in ('asd', 'used', 'f3')},
        'lasting': scouting.lasting(scouting.movers(table, last)),
        'after': scouting.after(pg, table, last)}
    return index, _histories(pg, table, roles, shots, {p['c'] for p in players})


def load_shots(seasons, players):
    """{code: {season: [[x, y, made]]}}: the field goals of `players` with a place that shot_quality takes as right."""
    out = {}
    for season in seasons:
        path = os.path.join(SHOT_DIR, f'shot_data_{season}_{season}.csv')
        try:
            shots = pd.read_csv(path, usecols=SHOT_COLUMNS, low_memory=False)
        except (OSError, ValueError) as e:
            print(f'WARNING {path}: {type(e).__name__}: {e}; no shots of {season}')
            continue
        shots['ID_PLAYER'] = shots['ID_PLAYER'].astype(str).str.strip()
        shots = shots[shots['ID_PLAYER'].str.removeprefix('P').isin(players)]
        df = shot_quality.prepare(shots.assign(ID_ACTION=shots['ID_ACTION'].astype(str).str.strip()), season)
        df = df[df['reliable']]
        for code, x, y, made in zip(df['code'], df['COORD_X'], df['COORD_Y'], df['made']):
            out.setdefault(code, {}).setdefault(season, []).append([int(float(x)), int(float(y)), int(made)])
    return out


def _about(season, read):
    """read(), with the season on a ValueError."""
    try:
        return read()
    except (ValueError, KeyError, TypeError) as e:
        error = ValueError(f'{season}: {type(e).__name__}: {e}')
        error.seasons = [season]
        raise error from e


def load_inputs(cache_dir):
    """(player-games, roles, team totals) of every season; None when the current season's box scores are behind."""
    loaded = load_games(cache_dir, ALL_SEASONS, CURRENT_SEASON, clubs.USECOLS)
    if not loaded:
        return None
    pg = loaded[0]
    seasons = sorted(int(s) for s in pg['season'].unique())
    roles = {s: _about(s, lambda: load_roles(s, cache_dir)) for s in seasons}
    missing = [s for s in seasons if not roles[s]]
    if missing:
        error = ValueError(f"no assisted baskets of {', '.join(map(str, missing))} in {cache_dir}")
        error.seasons = missing
        raise error
    totals = pd.concat([_about(s, lambda: team_totals.frame([s], cache_dir)) for s in seasons], ignore_index=True)
    return pg, roles, totals


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--all', action='store_true', help='count the assisted baskets of every season again')
    parser.add_argument('--cache-dir', default=CACHE_DIR)
    parser.add_argument('--data-dir', default=DATA_DIR)
    parser.add_argument('--out', help='default: scouting in the data folder')
    args = parser.parse_args(argv)
    failed = []
    for season in ALL_SEASONS if args.all else [CURRENT_SEASON]:
        try:
            changed = write_roles(season, args.cache_dir)
        except (OSError, ValueError) as e:
            print(f'{season}: assisted baskets not counted, old file kept ({e})')
            if season != CURRENT_SEASON:
                failed.append(season)
            continue
        print(f'roles {season}: {"written" if changed else "unchanged"}')
    if failed:
        print('build_scouting: no page file written', file=sys.stderr)
        return 1
    try:
        inputs = load_inputs(args.cache_dir)
        if inputs is None:
            return 0
        pg, roles, totals = inputs
        born = fetch_birth_dates.load(os.path.join(args.cache_dir, 'birth_dates.json'))
        season = int(pg['season'].max())
        players = set(scouting.listed(scouting.season_table(pg, {}), season)['player'])
        shots = load_shots(sorted(int(s) for s in pg['season'].unique()), players)
        index, histories = build(pg, roles, born, totals, CURRENT_SEASON, shots)
    except ValueError as e:
        print(f'build_scouting: {e}; nothing written', file=sys.stderr)
        return 0 if getattr(e, 'seasons', None) == [CURRENT_SEASON] else 1
    files = {'index.json': index, **{f'{code}.json': payload for code, payload in histories.items()}}
    changed, removed = write_files(args.out or os.path.join(args.data_dir, 'scouting'), files)
    print(f"{index['season']}: {len(index['players'])} players, {len(index['lasting'])} lasting rows; "
          f'{changed} file(s) changed, {removed} removed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
