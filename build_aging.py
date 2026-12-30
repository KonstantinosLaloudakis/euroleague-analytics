"""Build the data of How Players Age: ages since 1991-92, the curves, the youngest and oldest and the findings.

Reads:  data_cache/player_games_{S}.csv (with coaches_{S}.json, through page_data.load_games, and schedule_{S}.json),
        data_cache/birth_dates.json, data_cache/fiba/ and data_cache/suproleague/ (when the folders are there),
        docs/data/impact/{S}.json, docs/data/current/player_career_stats.json (the names Careers uses)
Writes: docs/data/aging.json

  python build_aging.py [--cache-dir D] [--data-dir D] [--out F]

The season being played is the current one while it has no champion: it is in `rows`, the lists and `clubs`, but in no
sentence or curve, and `current` names it. A completed season with missing data is an error (exit 1, nothing written).
Trouble with the current season alone keeps the old file (a message, exit 0), and so does a missing file of birth dates
(a warning).
"""
import argparse
import os
import sys

import pandas as pd

import aging
import clubs
import coach_pages
import fetch_birth_dates
import fiba_seasons
import seasons
import suproleague
from build_onoff import write_if_changed
from page_data import DATA_DIR, load_fiba, load_games, load_impact, load_supro, read_json
from season_config import BOX_SEASONS, CURRENT_SEASON, FIRST_SEASON

USECOLS = list(dict.fromkeys(clubs.USECOLS + aging.SKILLS))


def birth_dates(cache_dir):
    """{code: 'YYYY-MM-DD'}: FIBA's days for its own players, the league's over them; {} without the league's file."""
    league = fetch_birth_dates.load(os.path.join(cache_dir, 'birth_dates.json'))
    if not league:
        return {}
    people = {**fiba_seasons.people(cache_dir), **suproleague.people(cache_dir)}
    return {**{code: p['born'] for code, p in people.items() if p['born']}, **league}


def load_rows(cache_dir):
    """(player-games of all competitions with `comp`, {season: champions}, the season being played or None); None when
    the current season's box scores are too far behind its schedule."""
    loaded = load_games(cache_dir, BOX_SEASONS, CURRENT_SEASON, USECOLS)
    if not loaded:
        return None
    pg = loaded[0]
    tg = coach_pages.team_games(pg)
    tables, champions = [pg.assign(comp=None)], {}

    def add(season_games, rows, comp=None):
        for s in sorted(season_games['season'].unique()):
            final = seasons.final(int(s), rows, season_games, comp=comp)
            if final:
                champions.setdefault(int(s), []).append((final['winner'], comp))

    add(tg, pg)
    supro = load_supro(cache_dir, USECOLS)
    if supro:
        add(supro[1], supro[0], suproleague.COMP)
        tables.append(supro[0].assign(comp=suproleague.COMP))
    fiba = load_fiba(cache_dir, USECOLS)
    if fiba:
        add(fiba[1], fiba[0])
        tables.append(fiba[0].assign(comp=None))
    return pd.concat(tables, ignore_index=True), champions, clubs.open_season(tg, CURRENT_SEASON)


def career_names(data_dir):
    """{code: name} as Careers has them; {} and a warning without its file."""
    return read_json(os.path.join(data_dir, 'current', 'player_career_stats.json'),
                     lambda d: {code: p['name'] for code, p in d['players'].items()}, {})


def load_ratings(finished, data_dir):
    """(season, code, impact) of the finished seasons with play-by-play; a season without ratings is a ValueError."""
    frames = []
    for s in finished:
        if s < FIRST_SEASON:
            continue
        rows = load_impact(s, data_dir, keys=('code', 'rapm'))
        if not rows:
            e = ValueError(f'no impact ratings of {s}')
            e.seasons = [s]
            raise e
        frames.append(pd.DataFrame(rows).rename(columns={'rapm': 'impact'}).assign(season=s))
    return pd.concat(frames, ignore_index=True) if frames else aging.no_impact()


def build(pg, champions, current, ratings):
    """The payload of aging.json. pg = the player-games with `born`, ratings = `load_ratings`."""
    played = sorted(int(s) for s in pg['season'].unique())
    done = pg[pg['season'] != current]
    finished = [s for s in played if s != current]
    first, last = finished[0], finished[-1]
    rows = aging.season_rows(pg, champions)
    ten = aging.constant_clubs(pg, FIRST_SEASON, last)
    averages = aging.club_average(pg, ten)
    for r in rows:
        if r['s'] >= FIRST_SEASON and r['s'] in averages:
            r['ten'] = averages[r['s']]
    table = aging.player_seasons(done, ratings)
    curves = {k: aging.curve(table, k) for k in ('min', 'pts', 'impact')}
    best = aging.best_years(curves)
    payload = {
        'current': current if any(r['s'] == current for r in rows) else None, 'first': first, 'rows': rows, 'ten': ten,
        'ages': list(aging.AGES), 'curves': curves, 'best': best and list(best),
        'skills': aging.skill_changes(table), 'eras': aging.era_changes(table, first, last),
        'back': aging.back(table, last), 'lists': aging.mark_lists(pg), 'by_age': aging.best_by_age(done),
        'min_games': aging.MIN_GAMES,
        'clubs': aging.club_ages(pg, rows[-1]['s']), 'unknown': aging.unknown(pg)}
    return {**payload, **aging.findings(payload)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--data-dir', default=DATA_DIR)
    ap.add_argument('--out', help='default: aging.json in the data folder')
    args = ap.parse_args(argv)
    try:
        born = birth_dates(args.cache_dir)
        if not born:
            print('WARNING no birth dates; old file kept, nothing written')
            return 0
        loaded = load_rows(args.cache_dir)
        if not loaded:
            return 0
        pg, champions, current = loaded
        pg = aging.one_name(pg.assign(born=pg['player_id'].map(born)), career_names(args.data_dir))
        finished = sorted(int(s) for s in pg['season'].unique() if s != current)
        payload = build(pg, champions, current, load_ratings(finished, args.data_dir))
    except ValueError as e:
        print(f'build_aging: {e}; nothing written', file=sys.stderr)
        return 0 if getattr(e, 'seasons', None) == [CURRENT_SEASON] else 1
    changed = write_if_changed(args.out or os.path.join(args.data_dir, 'aging.json'), payload)
    print(f"{len(payload['rows'])} seasons; aging.json {'written' if changed else 'unchanged'}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
