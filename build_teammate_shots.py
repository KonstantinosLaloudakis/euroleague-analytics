"""Build the data of the career card on the On/Off page: "Better shots for teammates" and "Opponents' shots with him on
court", from one reading of a season.

Reads:  data_cache/pbp_lineups_{S}.csv, data/shot_data_{S}_{S}.csv, data_cache/player_games_{S}.csv,
        docs/data/shots/index.json (constants), docs/data/current/player_index.json
Writes: data_cache/teammate_shots_{S}.json and data_cache/shots_allowed_{S}.json (a season's totals, committed),
        docs/data/teammate_shots.json, and shots_allowed.json beside it

  python build_teammate_shots.py                        # the current season's totals; the others are read
  python build_teammate_shots.py --all --lineups DIR    # every season (local; DIR = where pbp_lineups_{S}.csv are)

--all is needed after build_lineups.py --all, build_shot_quality.py --all, a change of the garbage-time rule or of the
method. Numbers in teammate_shots.py and shots_allowed.py. Files are rewritten only when their bytes change. A
completed season without either of its totals (--all: without its lineups, shots or box scores) stops the run (exit 1,
nothing written). Trouble with the current season, also shots of under 80% of its box-score games or under 80% of its
shots matched to ten players, keeps the old files of both (a message, exit 0). Before its first game it is left out.

A season's totals (teammate_shots_{S}.json)
  season   starting year
  players  {code: name, clubs {CODE: on and off = teammates' shots with him on court and without, g = games, w, and
           per measure [a, v]: q expected points, rim, three, k = points above expected}}; only club-seasons with 150+
           shots on both sides

teammate_shots.json
  season   the latest season used
  listed   number of players with `min`+ teammate shots with him on court and `min`+ without
  min
  marked   [[code, "SURNAME, FIRST", 1 better shots or -1 worse]] by name: beyond chance
  players  {code: d = expected points per 50 teammate shots with him less without, r = luck alone (+-), on, off, rim,
           three, mid = the change of the share of teammates' shots there in points of percentage (2 decimals, so that
           the card rounds once), beyond (only when
           marked)}
  check    completed seasons only, quoted by About: from and to; listed, marked, up (marked above zero); bar {min,
           listed, marked} = the same test with a higher minimum; spread = the real spread between listed players;
           season_r {quality, new_club, making} [r, pairs] between a player's consecutive seasons (club-seasons of
           300+ and 300+); fade {n, players, then, now, again, all_above}: the seasons of players whose career before
           was listed and above its luck range (and, all_above, the share above 0 for every listed career)

shots_allowed_{S}.json
  season, players as above, with on and off = opponents' shots with him on court and without, and the measures p =
  points, q, rim

shots_allowed.json
  season, listed, min as above, for the opponents' shots
  players  {code: on, off, pts, q, rim}: each [with him less without, luck alone (+-)], pts and q per 50 opponents'
           shots, rim per 100 of them; a third element 1 where the measure is beyond chance
  marked   {pts, q, rim: [[code, "SURNAME, FIRST", 1 more or -1 fewer]] by name}
  check    completed seasons only: from, to, listed, and pts, q, rim, each {marked, up, spread = real spread between
           listed players, season_r [r, pairs] between consecutive club-seasons of 300+ and 300+, halves [r, players]:
           careers of odd against even seasons, for players listed in both}
"""
import argparse
import json
import os
import sys
import traceback
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

import build_shot_quality
import clubs
import coach_pages
import garbage_time
import shots_allowed
import teammate_shots
from build_onoff import load_name_fallback, write_if_changed
from player_games import DTYPES
from season_config import ALL_SEASONS, CURRENT_SEASON

OUT_PATH = os.path.join('docs', 'data', 'teammate_shots.json')
SHOTS_DIR = os.path.join('docs', 'data', 'shots')
PLAYER_INDEX = os.path.join('docs', 'data', 'current', 'player_index.json')
LINEUP_COLUMNS = ['Gamecode', 'NUMBEROFPLAY', 'PLAYTYPE', 'PLAYER_ID', 'PLAYER', 'CODETEAM', 'PERIOD',
                  'MARKERTIME', 'POINTS_A', 'POINTS_B']
BOX_COLUMNS = sorted({*coach_pages.USECOLS, 'player_id', 'player_name'})
NEEDED = 0.8        # of the current season: shots matched to ten players, and games with shots


def totals_path(season, cache_dir):
    return os.path.join(cache_dir, f'teammate_shots_{season}.json')


def allowed_path(season, cache_dir):
    return os.path.join(cache_dir, f'shots_allowed_{season}.json')


def load_totals(seasons, cache_dir, path=totals_path):
    """{season: players} of the stored totals that can be read."""
    out = {}
    for season in seasons:
        try:
            with open(path(season, cache_dir), encoding='utf-8') as f:
                out[season] = json.load(f)['players']
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return out


def load_box(season, cache_dir):
    """The season's player-games, None without the file or without rows."""
    path = os.path.join(cache_dir, f'player_games_{season}.csv')
    if not os.path.exists(path):
        return None
    box = pd.read_csv(path, dtype=DTYPES, usecols=BOX_COLUMNS)
    return None if box.empty else box


def lineups_path(season, lineups_dir):
    return os.path.join(lineups_dir, f'pbp_lineups_{season}.csv')


def build_season(season, cache_dir, lineups_dir, root, constants):
    """(players of the teammates' totals, players of the opponents' totals, match counts); a string that says why when a
    source is missing."""
    path = lineups_path(season, lineups_dir)
    if not os.path.exists(path):
        return f'no lineup file ({path})'
    box = load_box(season, cache_dir)
    shots = None if box is None else build_shot_quality.load_season(season, root, cache_dir)
    if shots is None:
        return 'no shot file or box scores'
    if constants is None:
        return 'no shot constants (docs/data/shots/index.json)'
    pooled = pd.DataFrame(constants['pooled_rates'], columns=build_shot_quality.POOL_COLS)
    shots = build_shot_quality.season_xpts(shots, pooled, constants['k'])
    lineups = pd.read_csv(path, low_memory=False,
                          usecols=lambda c: c in LINEUP_COLUMNS or c.startswith('Lineup_'))
    lacking = [c for c in LINEUP_COLUMNS if c not in lineups]
    if lacking:
        return f'lineup file lacks {", ".join(lacking)} ({path})'
    lineups.attrs['season'] = season
    matched, count = teammate_shots.match(shots, lineups, box, load_name_fallback(PLAYER_INDEX),
                                          garbage_time.model_wp(), sides=True)
    if season == CURRENT_SEASON and count['matched'] < NEEDED * max(count['shots'], 1):
        return f"only {count['matched']} of {count['shots']} shots matched to ten players"
    if season == CURRENT_SEASON:
        games = set(box['gamecode'].astype(int))
        shot = games & set(shots['Gamecode'].astype(int))
        if len(shot) < NEEDED * len(games):
            return f'shots of only {len(shot)} of {len(games)} games'
    ordered = box.sort_values(['date', 'gamecode'], kind='stable')
    names = dict(zip(ordered['player_id'].astype(str).str.strip(), ordered['player_name']))
    mine, theirs = ({code: {'name': names.get(code, code), 'clubs': totals[code]} for code in sorted(totals)}
                    for totals in (teammate_shots.club_seasons(matched), shots_allowed.club_seasons(matched)))
    return mine, theirs, count


def try_season(*args):
    """`build_season`, with any error as the reason."""
    try:
        return build_season(*args)
    except Exception as e:
        traceback.print_exc()
        return f'{type(e).__name__}: {e}'


def not_started(cache_dir, lineups_dir):
    """The current season without a game: no box scores, no lineups and no totals yet."""
    try:
        box = load_box(CURRENT_SEASON, cache_dir)
    except Exception:
        return False
    return (box is None and not os.path.exists(lineups_path(CURRENT_SEASON, lineups_dir))
            and not any(os.path.exists(p(CURRENT_SEASON, cache_dir)) for p in (totals_path, allowed_path)))


def open_season(cache_dir):
    """The current season while it has games and no champion yet, else None."""
    box = load_box(CURRENT_SEASON, cache_dir)
    return None if box is None else clubs.open_season(coach_pages.team_games(box), CURRENT_SEASON)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--all', action='store_true', help='make the totals of every season again')
    ap.add_argument('--lineups', help='folder of pbp_lineups_{S}.csv (default: the cache folder)')
    ap.add_argument('--out', default=OUT_PATH)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--root', default='.', help='folder of the shot files')
    ap.add_argument('--jobs', type=int, default=min(8, os.cpu_count() or 1), help='processes for --all')
    args = ap.parse_args(argv)
    lineups_dir = args.lineups or args.cache_dir
    seasons = list(ALL_SEASONS)
    if not_started(args.cache_dir, lineups_dir):
        seasons = [s for s in seasons if s != CURRENT_SEASON]

    build = seasons if args.all else [s for s in seasons if s == CURRENT_SEASON]
    constants = build_shot_quality.stored_constants(SHOTS_DIR)
    rest = ([v] * len(build) for v in (args.cache_dir, lineups_dir, args.root, constants))
    jobs = min(args.jobs, len(build))
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            results = dict(zip(build, pool.map(try_season, build, *rest)))
    else:
        results = dict(zip(build, map(try_season, build, *rest)))

    paths = (totals_path, allowed_path)
    built = [{s: r[i] for s, r in results.items() if not isinstance(r, str)} for i in range(len(paths))]
    failed = {s: r for s, r in results.items() if isinstance(r, str)}
    read = [s for s in seasons if s not in results]
    stored = [load_totals(read, args.cache_dir, path) for path in paths]
    for path, have in zip(paths, stored):
        for s in read:
            if s not in have:
                failed.setdefault(s, f'no totals ({path(s, args.cache_dir)})')
    broken = sorted(s for s in failed if s != CURRENT_SEASON)
    if broken:
        for s in broken:
            print(f'build_teammate_shots: {s}: {failed[s]}; nothing written', file=sys.stderr)
        return 1
    if failed:
        print(f'{CURRENT_SEASON}: {failed[CURRENT_SEASON]}; old files kept')
        return 0
    try:
        totals = [{**old, **new} for old, new in zip(stored, built)]
        opened = open_season(args.cache_dir) if CURRENT_SEASON in totals[0] else None
        payload, allowed = (module.payload(t, open_season=opened)
                            for module, t in zip((teammate_shots, shots_allowed), totals))
    except Exception as e:
        if CURRENT_SEASON not in seasons:
            raise
        traceback.print_exc()
        print(f'{CURRENT_SEASON}: {type(e).__name__}: {e}; old files kept')
        return 0
    written = 0
    for path, new in zip(paths, built):
        for season, players in sorted(new.items()):
            written += write_if_changed(path(season, args.cache_dir), {'season': season, 'players': players})
    os.makedirs(os.path.dirname(args.out) or '.', exist_ok=True)
    allowed_out = os.path.join(os.path.dirname(args.out), 'shots_allowed.json')
    written += write_if_changed(args.out, payload)
    written += write_if_changed(allowed_out, allowed)
    for season, r in sorted(results.items()):
        c = r[2]
        print(f"{season}: {c['matched']} of {c['shots']} shots matched ({c['matched'] / max(c['shots'], 1):.1%}); "
              f"no lineup row {c['no_row']}, no two fives {c['no_lineup']}, a name without a code "
              f"{c['no_code']}; garbage time {c['garbage']}")
    by_measure = ', '.join(f'{m} {len(found)}' for m, found in allowed['marked'].items())
    print(f"{os.path.basename(args.out)}: {payload['listed']} players, {len(payload['marked'])} marked; "
          f"{os.path.basename(allowed_out)}: {allowed['listed']} players, marked {by_measure}; "
          f"{written} file(s) changed")
    return 0


if __name__ == '__main__':
    sys.exit(main())
