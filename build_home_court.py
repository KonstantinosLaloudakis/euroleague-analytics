"""Build the data of Home Court: what playing at home is worth since 1991-92, the crowds, the games abroad.

Reads:  data_cache/player_games_{S}.csv (with coaches_{S}.json, through page_data.load_games, and schedule_{S}.json),
        data_cache/game_info_{S}.csv, data_cache/fiba/ and data_cache/suproleague/ (when the folders are there),
        docs/data/{S}/ (which games have a Replay page), docs/constants.js (club names)
Writes: docs/data/home_court.json

  python build_home_court.py [--cache-dir D] [--data-dir D] [--out F]

Results, scores and home clubs come from the box scores; the games lists only add arena, crowd and quarters, joined by
game. The season being played is the current one while it has no champion: it is in `rows`, the games abroad, the crowds
and the largest crowds, but in no average over seasons, and `current` names it.

A completed season with missing results, or whose games list is missing or lacks games of the box scores, is an error
(exit 1, nothing written); the current season's list counts as such once that season has a champion, as the season is
then in the averages. So is a
FIBA folder without its crowds.csv: without them the games abroad are not recognised and the averages move. Trouble with
the current season alone keeps the old file (a message, exit 0); a games list of it that is missing or lags behind is
only a warning: those games have no crowd, and none of them counts as abroad.
A broken games list of the current season (also a game without its code, or a code twice) keeps the old file too
(exit 0), even once it has a champion.
"""
import argparse
import os
import sys

import pandas as pd

import clubs
import coach_pages
import fetch_game_info
import fiba_seasons
import home_court
import suproleague
from build_onoff import write_if_changed
from page_data import DATA_DIR, check_scores, load_games, load_supro, replay_check
from season_config import BOX_SEASONS, CURRENT_SEASON

SCORES = ['season', 'gamecode', 'date', 'phase', 'team', 'opp', 'home', 'team_pts', 'opp_pts']
BOX = ['season', 'gamecode', 'home', 'fg2m', 'fg2a', 'fg3m', 'ftm', 'tov', 'pf']
INFO = ['season', *fetch_game_info.COLUMNS]
CROWDS = ['season', 'gamecode', 'arena', 'arena_code', 'crowd']


def _games(rows, comp=None):
    """One row a game of a table of player-games: from the first row of the home side."""
    mine = rows[rows['home'].astype(bool)].drop_duplicates(['season', 'gamecode'])
    out = mine[['season', 'gamecode', 'date', 'phase']].assign(
        comp=comp, home=mine['team'], away=mine['opp'], hs=mine['team_pts'].astype(int))
    return out.assign(**{'as': mine['opp_pts'].astype(int)})


def load_info(cache_dir, played, current):
    """The stored games lists of the seasons of `played`, {season: the game codes of its box scores}. ValueError for a
    season whose list is missing or lacks some of those games, unless it is `current`, the one being played: that is a
    warning. ValueError also for a game without its code or a code twice. The error's `seasons` names the season: `main`
    keeps the old file for CURRENT_SEASON, also between its final and the rollover."""
    frames = []
    for s in sorted(played):
        path = fetch_game_info.path(s, cache_dir)
        try:
            table = fetch_game_info.load(s, cache_dir)
            if table is not None and fetch_game_info.odd_codes(table):
                raise ValueError(f'{path}: a game without its code, or a code twice')
            missing = 0 if table is None else len(played[s] - set(table['gamecode']))
            said = f'{path} is missing' if table is None else (
                f"{path} lacks {missing} of the season's games in the box scores" if missing else None)
            if said and s != current:
                raise ValueError(said)
        except ValueError as e:
            e.seasons = [s]
            raise
        if said:
            print(f'WARNING {said}: no crowds of its missing games, and games abroad are not recognised among them')
        if table is not None:
            frames.append(table.assign(season=s))
    return pd.concat(frames, ignore_index=True)[INFO] if frames else pd.DataFrame(columns=INFO)


def _fiba_crowds(module, cache_dir):
    """The crowds FIBA has, with its city where it names no arena. ValueError without them."""
    table = module.crowds(cache_dir)
    if table.empty:
        raise ValueError(f"{os.path.join(cache_dir, module.FOLDER, 'crowds.csv')} is missing or has no games")
    return table.assign(arena=table['arena'].fillna(table['city']), arena_code=None)[CROWDS]


def load(cache_dir):
    """(games as `home_court` wants them, the box figures of every team-game of the league, the games lists, the season
    being played or None); None when the current season's box scores are too far behind its schedule."""
    loaded = load_games(cache_dir, BOX_SEASONS, CURRENT_SEASON, clubs.USECOLS)
    if not loaded:
        return None
    pg = loaded[0]
    games = [_games(pg)]
    current = clubs.open_season(coach_pages.team_games(pg), CURRENT_SEASON)
    played = {int(s): set(codes.astype(int)) for s, codes in pg.groupby('season')['gamecode']}
    info = load_info(cache_dir, played, current)
    crowds = [info[CROWDS]]
    supro = load_supro(cache_dir, clubs.USECOLS)
    if supro:
        games.append(_games(supro[0], suproleague.COMP))
        crowds.append(_fiba_crowds(suproleague, cache_dir))
    # also the rows of the games without any player, which `load_fiba` leaves out and whose scores its team-games lack
    fiba = fiba_seasons.load(cache_dir, usecols=SCORES, placeholders=True)
    if fiba is not None:
        check_scores(fiba)
        games.append(_games(fiba))
        crowds.append(_fiba_crowds(fiba_seasons, cache_dir))
    crowds = pd.concat([c for c in crowds if len(c)] or crowds[:1], ignore_index=True)
    games = pd.concat(games, ignore_index=True).astype({'season': int, 'gamecode': int})
    games = games.merge(crowds.astype({'season': int, 'gamecode': int}), on=['season', 'gamecode'], how='left',
                        validate='one_to_one')
    games['crowd'] = games['crowd'].astype(float)
    games['abroad'] = home_court.abroad(games)
    box = pg.groupby(BOX[:3], as_index=False)[BOX[3:]].sum()
    return games, box, info, current


def build(games, box, info, current, replay):
    """The payload of home_court.json; replay(season, gamecode): is there a Replay page?"""
    done = games[games['season'] != current]
    new = home_court.new_games(games, current)
    double, groups = home_court.crowd_groups(done)
    rows = home_court.season_rows(games)
    top = home_court.largest(games)
    for r in top:
        if replay(r['s'], r['g']):
            r['r'] = True
    payload = {
        'current': None if current is None else int(current), 'first': rows[0]['s'], 'no_crowds': home_court.NO_CROWDS,
        'rows': rows, 'spans': home_court.spans(games, current),
        'sources': {**home_court.sources(box.merge(new[['season', 'gamecode']], on=['season', 'gamecode'])),
                    'quarters': home_court.quarters(info, new)},
        'double': double, 'groups': groups, 'abroad': home_court.abroad_summary(games),
        'clubs': home_court.club_edges(done), 'crowds': home_court.club_crowds(games, current), 'largest': top}
    return {**payload, **home_court.findings(payload)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--data-dir', default=DATA_DIR)
    ap.add_argument('--out', help='default: home_court.json in the data folder')
    args = ap.parse_args(argv)
    try:
        loaded = load(args.cache_dir)
        if not loaded:
            return 0
        games, box, info, current = loaded
        payload = build(games, box, info, current, replay_check(args.data_dir, CURRENT_SEASON))
    except ValueError as e:
        forgiven = getattr(e, 'seasons', None) == [CURRENT_SEASON]
        print(f"build_home_court: {'WARNING ' if forgiven else ''}{e}; nothing written", file=sys.stderr)
        return 0 if forgiven else 1
    if current is not None:
        for club, arena in home_court.unlisted(games):
            print(f'WARNING {club} played at home in {arena} for the first time: if that is in another country, add it '
                  'to home_court.ABROAD, else to home_court.AT_HOME')
    changed = write_if_changed(args.out or os.path.join(args.data_dir, 'home_court.json'), payload)
    print(f"{len(payload['rows'])} seasons; home_court.json {'written' if changed else 'unchanged'}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
