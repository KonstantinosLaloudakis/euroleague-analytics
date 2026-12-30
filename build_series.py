"""Build the playoff series of every season for the Series page.

Reads:  data_cache/player_games_{S}.csv; docs/data/archive/{S}/dashboard.json (only whether it exists);
        data_cache/suproleague/ (the second competition of 2000-01, when the folder is there);
        data_cache/fiba/ (FIBA's seasons before 2000-01, when the folder is there)
Writes: docs/data/series/{S}.json, {S}s.json and docs/data/series/index.json (`suproleague` = the row of {S}s.json)

  python build_series.py [--cache-dir D] [--archive-dir D] [--out D]

Every season is read on each run (a few seconds); files are rewritten only when their bytes change. A completed
season without box scores, or with playoff games missing, is an error (exit 1, nothing written). The current season
never stops the nightly refresh: it has no file before its first playoff game, and after a problem its old file stays
(a warning, exit 0).
"""
import argparse
import json
import os
import sys

import pandas as pd

import fiba_seasons
import player_games
import series_history
import suproleague
from build_onoff import write_if_changed
from season_config import BOX_SEASONS, CURRENT_SEASON, FIBA_SEASONS

OUT_DIR = os.path.join('docs', 'data', 'series')
ARCHIVE_DIR = os.path.join('docs', 'data', 'archive')


def load_season(season, cache_dir, complete):
    """{slot: series} of one season. Raises ValueError when a completed season is not complete."""
    path = os.path.join(cache_dir, f'player_games_{season}.csv')
    if not os.path.exists(path):
        if complete:
            raise ValueError(f'{path} is missing')
        return {}
    pg = pd.read_csv(path, dtype=player_games.DTYPES, usecols=series_history.USECOLS)
    try:
        return series_history.season_series(pg, complete)
    except ValueError as e:
        raise ValueError(f'{season}: {e}') from e


def load_current(season, cache_dir, out_dir):
    """The current season's series; whatever goes wrong is a warning and the file of an earlier run is kept."""
    old = {}
    try:
        with open(os.path.join(out_dir, f'{season}.json'), encoding='utf-8') as f:
            old = json.load(f)['series']
        series_history.index_row(season, old, False)
    except FileNotFoundError:
        pass
    except Exception as e:      # noqa: BLE001 - never block the refresh
        print(f'WARNING {season}: old file unusable ({type(e).__name__}: {e})')
        old = {}
    try:
        new = load_season(season, cache_dir, complete=False)
    except Exception as e:      # noqa: BLE001 - never block the refresh
        print(f'WARNING {season}: {type(e).__name__}: {e}; ' + ('old file kept' if old else 'left out'))
        return old
    if old and not new:
        print(f'WARNING {season}: no playoff games in {cache_dir} any more; old file kept')
        return old
    return new


def load_supro(cache_dir):
    """{slot: series} of the SuproLeague, None without its folder."""
    pg = suproleague.load(cache_dir, usecols=series_history.USECOLS)
    return None if pg is None else series_history.season_series(pg, True, comp=suproleague.COMP)


def load_fiba_series(cache_dir):
    """{season: {slot: series}} of FIBA's seasons, {} without its folder."""
    # with the games without any player: they are among the earlier meetings of a series
    rows = fiba_seasons.load(cache_dir, usecols=series_history.USECOLS, placeholders=True)
    if rows is None:
        return {}
    out = {}
    for s, g in rows.groupby('season'):
        try:
            out[int(s)] = series_history.season_series(g, True)
        except ValueError as e:
            raise ValueError(f'{s}: {e}') from e
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--archive-dir', default=ARCHIVE_DIR)
    ap.add_argument('--out', default=OUT_DIR)
    args = ap.parse_args(argv)
    seasons = {}
    try:
        for s in BOX_SEASONS:
            if s == CURRENT_SEASON:
                seasons[s] = load_current(s, args.cache_dir, args.out)
            else:
                seasons[s] = load_season(s, args.cache_dir, complete=True)
        supro = load_supro(args.cache_dir)
        seasons.update(load_fiba_series(args.cache_dir))
    except ValueError as e:
        print(f'build_series: {e}; nothing written', file=sys.stderr)
        return 1
    if not seasons.get(CURRENT_SEASON):
        print(f'{CURRENT_SEASON}: no playoff games yet')
        seasons.pop(CURRENT_SEASON, None)

    rows = [series_history.index_row(s, series, os.path.exists(os.path.join(args.archive_dir, str(s), 'dashboard.json')))
            for s, series in sorted(seasons.items(), reverse=True)]
    os.makedirs(args.out, exist_ok=True)
    changed = sum(write_if_changed(os.path.join(args.out, f'{s}.json'), {'season': s, 'series': series})
                  for s, series in seasons.items() if series)
    for s in FIBA_SEASONS:          # of a build that had the folder
        path = os.path.join(args.out, f'{s}.json')
        if s not in seasons and os.path.exists(path):
            os.remove(path)
    index = {'seasons': rows}
    supro_path = os.path.join(args.out, f'{suproleague.PAGE_ID}.json')
    if supro:
        changed += write_if_changed(supro_path, {'season': suproleague.SEASON, 'comp': suproleague.COMP, 'series': supro})
        index['suproleague'] = series_history.index_row(suproleague.SEASON, supro, False, comp=suproleague.COMP)
    elif os.path.exists(supro_path):
        os.remove(supro_path)
    changed += write_if_changed(os.path.join(args.out, 'index.json'), index)
    for r in rows + ([index['suproleague']] if supro else []):
        print(f"  {r['season']}{r.get('comp', '').lower()}: " + ('no playoffs' if 'played' in r else 'no champion yet' if not r['champion'] else
                                      f"{r['champion']} beat {r['runner_up']} {r['score'][0]}-{r['score'][1]}"))
    print(f'{sum(len(s) for s in seasons.values()) + len(supro or {})} series, {changed} file(s) changed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
