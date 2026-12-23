"""Build the Projections page's file: what to expect of each player, and how good such projections have been.

Reads:  data_cache/player_games_{S}.csv, data_cache/coaches_{S}.json, data_cache/birth_dates.json,
        docs/data/impact/{S}.json, schedule_{S}.json
Writes: docs/data/projections.json

  python build_projections.py [--cache-dir D] [--data-dir D] [--out F]

Every season is read and every number refitted on each run; the file is rewritten only when its bytes change. A completed
season without box scores or coach codes is an error (exit 1, nothing written). Trouble with the current season keeps the
old file (a message, exit 0). A missing impact file only leaves impact out for that season, with a warning.

"Done" seasons are the completed ones and the current one once it has a champion; the fit, k, the ranges and the test use
them. In the file: `now` = the current season once it has games (`over` = it has a champion; `none` = players with
REST_FROM games or more and no projection), `next` = the season after the latest done one (null while the current season
is open), `test` = each season from FIRST_TEST on projected from earlier ones only. A player's `s` is per stat
[expected, low, high, last, now, rest of season, low, high], the first four in `next`; `last` = the latest regular season
of the three before; `why` = {stat: projections.reasons} for the stats that have one, {} without any. The rest of the
season and its range are null for impact, before REST_FROM games, once the season is over, when the player's latest club
has fewer than projections.REST_LEFT fixtures left in schedule_{S}.json, and for everyone without a usable schedule
(a warning).
"""
import argparse
import os
import sys
from collections import Counter

import numpy as np
import pandas as pd

import clubs
import coach_pages
import fetch_birth_dates
import projections as pr
from build_onoff import write_if_changed
from page_data import DATA_DIR, load_games, load_impact
from season_config import ALL_SEASONS, CURRENT_SEASON

REST_FROM = 5           # games from which the rest of the season is shown (and a player is missed in `none`)
MISSES = 5


def _r(x, nd=1):
    """Rounded float, None for a missing value, never -0.0."""
    return None if x is None or not np.isfinite(x) else round(float(x), nd) + 0.0


def _mean(values):
    return float(np.mean(values)) if len(values) else None


# ── The test ─────────────────────────────────────────────────────────────────

def _compare(rows, first, second):
    """Mean absolute error of two predictions of `rows['actual']`, and the seasons the second wins."""
    a, b = np.abs(rows['actual'] - rows[first]), np.abs(rows['actual'] - rows[second])
    by = pd.DataFrame({'a': a, 'b': b}).groupby(rows['season']).mean()
    return _r(_mean(a), 2), _r(_mean(b), 2), int((by['b'] < by['a']).sum()), len(by)


def _right(rows):
    """[share of players who moved the projected way, the same for the third with the largest projected change]."""
    projected = rows['p'] - rows['last']
    right = np.sign(rows['actual'] - rows['last']) == np.sign(projected)
    big = projected.abs() >= projected.abs().quantile(2 / 3)
    return [_r(_mean(right), 2), _r(_mean(right[big]), 2)]


def _names(pg):
    """{player: name in the latest game}."""
    return pg.groupby('player_id')['player_name'].last().to_dict()


def _clubs(pg, season):
    """{player: club of the latest game of `season`}."""
    return pg[pg['season'] == season].groupby('player_id')['team'].last().to_dict()


def games_left(schedule, pg, season):
    """{club: fixtures of `season` still to play} from the rows of its schedule, without those already in the box scores.
    {} and a warning when the schedule cannot be used: none, rows without their fields, or a club of the box scores that
    it does not know."""
    g = pg[pg['season'] == season]
    seen = set(g['gamecode'])
    try:
        known, left = set(), Counter()
        for r in schedule:
            sides = r['homecode'], r['awaycode']
            known.update(sides)
            if str(r['played']).lower() != 'true' and int(str(r['gamecode']).split('_')[-1]) not in seen:
                left.update(sides)
        unknown = sorted(set(g['team']) - known)
        why = f"no fixtures of {', '.join(unknown)}" if unknown else None
    except (KeyError, TypeError, ValueError) as e:
        why = f'{type(e).__name__}: {e}'
    if why:
        print(f'WARNING schedule_{season}.json: {why}; no rest of the season')
        return {}
    return left


def past_test(past, rest, k, pg, last):
    """`past` = {stat: projections.history}, `rest` = {stat: projections.rest_test}, `k` = {stat: k}."""
    stats, right = {}, {}
    for stat, rows in past.items():
        compared = rows[rows['last'].notna()]
        same, proj, won, of = _compare(compared, 'last', 'p')
        stats[stat] = {'same': same, 'proj': proj, 'won': won, 'of': of, 'inside': _r(pr.inside_share(rows), 2)}
        right[stat] = _right(compared)
    mixed = {}
    for stat, rows in rest.items():
        now, mix, won, of = _compare(rows.rename(columns={'rest': 'actual'}), 'now', 'p')
        mixed[stat] = {'now': now, 'mix': mix, 'won': won, 'of': of, 'inside': _r(pr.inside_share(rows), 2),
                       'k': k[stat]}
    worst = past['impact'][past['impact']['season'] == last]
    worst = worst.assign(size=worst['miss'].abs()).sort_values(['size', 'player'], ascending=[False, True]).head(MISSES)
    names, teams = _names(pg), _clubs(pg, last)
    return {'first': pr.FIRST_TEST, 'last': last, 'seasons': int(past['pts']['season'].nunique()), 'stats': stats,
            'rest': mixed, 'right': right,
            'misses': {'season': last, 'rows': [[r.player, names[r.player], teams[r.player], _r(r.p), _r(r.actual)]
                                                for r in worst.itertuples()]}}


# ── Players ──────────────────────────────────────────────────────────────────

def _why(found, player, year, born):
    """{stat: reasons} of the stats that have one, in the order of pr.STATS."""
    out = {}
    for stat in pr.STATS:
        rows = found[stat]
        if player in rows.index and np.isfinite(rows.at[player, 'change']):
            r = rows.loc[player]
            why = pr.reasons(stat, r['change'], r['age_effect'], r['usual'], pr.whole_age(born.get(player), year),
                             int(r['missed']), int(r['seasons']))
            if why:
                out[stat] = why
    return out


def _values(found, player, stat):
    """[expected, low, high, last] of one stat."""
    if player not in found[stat].index:
        return [None] * 4
    r = found[stat].loc[player]
    return [_r(r[k]) for k in ('exp', 'lo', 'hi', 'last')]


def season_players(found, listed, pg, year, born, team_season, now=None, mix=None, left=None):
    """The players of `listed`, sorted by code. `found` = {stat: projections.project of `year`}. With `now` (the season
    table of `year`, by player) each has the games and averages so far, with `mix` ({stat: (k, range model)}) and `left`
    (`games_left`) also the rest of the season."""
    names, teams = _names(pg), _clubs(pg, team_season)
    out = []
    for player in sorted(listed):
        row = {'c': player, 'n': names[player], 't': teams[player], 'age': pr.whole_age(born.get(player), year)}
        so_far = None if now is None else now.loc[player]
        if now is not None:
            row.update(gp=int(so_far['gp']), mpg=_r(so_far['min']))
        row.update(ls=int(found['pts'].at[player, 'ls']), why=_why(found, player, year, born), s={})
        for stat in pr.STATS:
            values = _values(found, player, stat)
            if now is not None:
                rest = [None] * 3
                if (mix and stat in mix and so_far['gp'] >= REST_FROM and player in found[stat].index
                        and left.get(teams[player], 0) >= pr.REST_LEFT):
                    k, model = mix[stat]
                    p = pr.blend(so_far['gp'], so_far[stat], found[stat].at[player, 'exp'], k)
                    low, high = pr.interval(model, p, stat)
                    rest = [_r(p), _r(low), _r(high)]
                values += [_r(so_far[stat]), *rest]
            row['s'][stat] = values
        out.append(row)
    return out


def build(pg, tg, born, impact, current, schedule=None):
    """The payload of the file. `pg` = player-games, `tg` = coach_pages.team_games of them, `born` = {player: birth date},
    `impact` = {(season, player): rating},
    `schedule` = the rows of the current season's schedule, None without one."""
    pg = pg.sort_values(['season', 'date', 'gamecode'], kind='stable')
    table = pr.season_table(pg, impact)
    avg = pr.league_average(table)
    waiting = clubs.open_season(tg, current)
    seasons = sorted(int(s) for s in table['season'].unique())
    last = max(s for s in seasons if s != waiting)

    past = {stat: pr.history(table, avg, born, stat, last) for stat in pr.STATS}
    games = pg.rename(columns={'minutes': 'min'})
    cuts = {stat: pr.rest_history(games, past[stat], stat) for stat in pr.REST_STATS}
    rest = {stat: pr.rest_test(cuts[stat]) for stat in pr.REST_STATS}
    k = {stat: pr.best_k(c['n'], c['now'], c['pre'], c['rest']) for stat, c in cuts.items()}

    def projected(year):
        return {stat: pr.project(table, avg, born, stat, year, past[stat]) for stat in pr.STATS}

    now = after = None
    if current in seasons:
        found = projected(current)
        so_far = table[table['season'] == current].set_index('player')
        listed = so_far.index.intersection(found['pts'].index)
        mix = {stat: (k[stat], pr.fit_range(rest[stat]['p'], rest[stat]['miss']))
               for stat in pr.REST_STATS} if waiting else None
        left = games_left(schedule, pg, current) if waiting else None
        names, teams = _names(pg), _clubs(pg, current)
        missed = so_far[so_far['gp'] >= REST_FROM].index.difference(listed)
        now = {'season': current, 'over': waiting is None,
               'players': season_players(found, listed, pg, current, born, current, now=so_far, mix=mix,
                                        left=left),
               'none': [[p, names[p], teams[p]] for p in sorted(missed)]}
    if waiting is None:
        found = projected(last + 1)
        listed = table.loc[(table['season'] == last) & pr.regular(table), 'player']
        listed = [p for p in listed if p in found['pts'].index]
        after = {'season': last + 1, 'players': season_players(found, listed, pg, last + 1, born, last)}
    return {'stats': pr.STATS, 'now': now, 'next': after, 'test': past_test(past, rest, k, pg, last)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--data-dir', default=DATA_DIR)
    ap.add_argument('--out', help='default: projections.json in the data folder')
    args = ap.parse_args(argv)
    try:
        loaded = load_games(args.cache_dir, ALL_SEASONS, CURRENT_SEASON, clubs.USECOLS)
        if not loaded:
            return 0
        pg = loaded[0]
        born = fetch_birth_dates.load(os.path.join(args.cache_dir, 'birth_dates.json'))
        impact = {(s, r['code']): r['rapm'] for s in sorted(int(s) for s in pg['season'].unique())
                  for r in load_impact(s, args.data_dir)}
        payload = build(pg, coach_pages.team_games(pg), born, impact, CURRENT_SEASON, schedule=loaded[2])
    except ValueError as e:
        print(f'build_projections: {e}; nothing written', file=sys.stderr)
        return 0 if getattr(e, 'seasons', None) == [CURRENT_SEASON] else 1
    changed = write_if_changed(args.out or os.path.join(args.data_dir, 'projections.json'), payload)
    shown = ', '.join(f"{key} {payload[key]['season']}: {len(payload[key]['players'])} players"
                      for key in ('now', 'next') if payload[key])
    print(f"{shown}; file {'changed' if changed else 'unchanged'}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
