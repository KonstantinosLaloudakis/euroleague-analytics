"""Build the data of the scoring clock (the "When he scores" card on Careers).

Reads:  docs/data/rotations/{S}/*.json, PBP via build_lineups.pbp_source(S), data_cache/player_games_{S}.csv
Writes: docs/data/scoring_clock.json

  python build_scoring_clock.py        # every season, in parallel

Numbers in scoring_clock.py. The file is rewritten only when its bytes change. Trouble with the current season keeps the
old file (a message, exit 0); a completed season without court times, play-by-play or box scores stops it (exit 1,
nothing written). Before the current season's first rotation file it is built without it.

  season  the latest season used
  listed  number of players: 2,500+ minutes on court and 1,000+ points in the games used
  marked  [[code, "SURNAME, FIRST", 1 more late or -1 less]] by name: the last five minutes beyond chance
  kept    how many of `marked` are also marked, the same way, when the same test (same players and correction) leaves
          the free throws out
  check   completed seasons only, quoted by About: from and to = the first and last of them; listed, marked, kept and
          kept_more (the kept that are marked for scoring more late); season_r [r, pairs] of the difference between
          consecutive seasons; fade {n seasons, players, then = mean difference of the career before, now = mean in the
          season, again = share above 0, all_above = that share for every player whose career before the season was long
          enough to be listed, whatever it showed}; role {ast, reb} = correlation of the difference with assists and
          rebounds per minute; league {all, field} points per 40 minutes on court in the eight blocks, with and without
          free throws
  players {code: g games used, out = his box score games left out, early (only when true) = some have minute-only
          clocks, m minutes and p points and f points without free throws by block (eight of five minutes, then
          overtime), l and lf the league's per 40 in his seasons and minutes, last [his, expected, range] per 40 in the
          last five (null when untestable), beyond (only when marked)}

The difference is his points over the league's in the last five minutes less the same in the rest of regulation.
"""
import argparse
import json
import os
import sys
import traceback
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

import clubs
import coach_pages
import scoring_clock
from build_lineups import pbp_source
from build_onoff import write_if_changed
from player_games import DTYPES
from season_config import ALL_SEASONS, CURRENT_SEASON

OUT_PATH = os.path.join('docs', 'data', 'scoring_clock.json')
ROTATIONS = os.path.join('docs', 'data', 'rotations')
PBP_COLUMNS = ['Gamecode', 'PLAYER_ID', 'PLAYTYPE', 'MINUTE', 'MARKERTIME', 'PERIOD', 'POINTS_A']
NEEDED = 0.8        # a current season's games that must have play-by-play, and box scores
BOX_COLUMNS = sorted({*coach_pages.USECOLS, 'player_id', 'ast', 'reb', 'minutes'})


def load_rotations(season, rotations):
    """{gamecode: rotation file} of the season."""
    directory = os.path.join(rotations, str(season))
    out = {}
    if os.path.isdir(directory):
        for name in os.listdir(directory):
            stem, ext = os.path.splitext(name)
            if ext == '.json' and stem.isdigit():
                with open(os.path.join(directory, name), encoding='utf-8') as f:
                    out[int(stem)] = json.load(f)
    return out


def build_season(season, cache_dir, rotations):
    """(used games, box score rows) of one season; None without court times; a string that says why when a source is
    missing."""
    files = load_rotations(season, rotations)
    if not files:
        return None
    path = pbp_source(season)
    if not os.path.exists(path):
        return f'no play-by-play ({path})'
    box_path = os.path.join(cache_dir, f'player_games_{season}.csv')
    box = pd.read_csv(box_path, dtype=DTYPES, usecols=BOX_COLUMNS) if os.path.exists(box_path) else None
    if box is None or box.empty:
        return 'no box scores'
    pbp = pd.read_csv(path, low_memory=False, usecols=lambda c: c in PBP_COLUMNS)
    lacking = [c for c in PBP_COLUMNS if c not in pbp]
    if lacking:
        return f'play-by-play lacks {", ".join(lacking)} ({path})'
    pbp.attrs['season'] = season
    scored = scoring_clock.points(pbp)
    played = {gc for gc, _ in scored}
    used = sorted(set(files) & played)
    if not used:
        return f'no play-by-play of a game with court times ({path})'
    if season == CURRENT_SEASON:
        if len(used) < NEEDED * len(files):
            return f'play-by-play for only {len(used)} of {len(files)} games'
        boxed = set(used) & set(box['gamecode'].astype(int))
        if len(boxed) < NEEDED * len(used):
            return f'box scores for only {len(boxed)} of {len(used)} games'
    return [scoring_clock.game(season, gc, files[gc], scored) for gc in used], box


def try_season(season, cache_dir, rotations):
    """`build_season`, with any error as the reason."""
    try:
        return build_season(season, cache_dir, rotations)
    except Exception as e:
        traceback.print_exc()
        return f'{type(e).__name__}: {e}'


def open_season(box):
    """The current season while it has games and no champion yet, else None; `box` = all box score rows."""
    mine = box[box['season'] == CURRENT_SEASON]
    return None if mine.empty else clubs.open_season(coach_pages.team_games(mine), CURRENT_SEASON)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', default=OUT_PATH)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--rotations', default=ROTATIONS)
    ap.add_argument('--jobs', type=int, default=min(6, os.cpu_count() or 1))
    args = ap.parse_args(argv)
    seasons = list(ALL_SEASONS)
    rest = ([args.cache_dir] * len(seasons), [args.rotations] * len(seasons))
    jobs = min(args.jobs, len(seasons))
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            results = dict(zip(seasons, pool.map(try_season, seasons, *rest)))
    else:
        results = dict(zip(seasons, map(try_season, seasons, *rest)))
    if results.get(CURRENT_SEASON, 0) is None:          # before its first game
        del results[CURRENT_SEASON]

    failed = {s: 'no court times' if r is None else r for s, r in results.items() if r is None or isinstance(r, str)}
    broken = [s for s in failed if s != CURRENT_SEASON]
    if broken:
        for s in broken:
            print(f'build_scoring_clock: {s}: {failed[s]}; nothing written', file=sys.stderr)
        return 1
    if failed:
        print(f'{CURRENT_SEASON}: {failed[CURRENT_SEASON]}; old file kept')
        return 0
    try:
        games = [g for r in results.values() for g in r[0]]
        box = pd.concat([r[1] for r in results.values()], ignore_index=True)
        payload = scoring_clock.payload(games, box, open_season=open_season(box))
    except Exception as e:
        if CURRENT_SEASON not in results:
            raise
        traceback.print_exc()
        print(f'{CURRENT_SEASON}: {type(e).__name__}: {e}; old file kept')
        return 0
    os.makedirs(os.path.dirname(args.out) or '.', exist_ok=True)
    changed = write_if_changed(args.out, payload)
    print(f"{len(games)} games, {payload['listed']} players, {len(payload['marked'])} marked"
          f"{'' if changed else '; nothing changed'}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
