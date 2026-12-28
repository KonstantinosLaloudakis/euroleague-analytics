"""Build the club pages: one file per club, one per team-season, and the index.

Reads:  data_cache/player_games_{S}.csv, data_cache/coaches_{S}.json, data_cache/coach_people.json,
        data_cache/final_standings.json, standings_{S}.json (current season), schedule_{S}.json,
        docs/data/series/, docs/data/impact/{S}.json, dashboard.json (archived and current: numbering of the series),
        docs/data/{S}/{gamecode}.json (only whether it exists: `replay` of completed seasons)
Writes: docs/data/clubs/index.json, docs/data/clubs/{CODE}.json, docs/data/clubs/{CODE}/{S}.json

  python build_clubs.py [--cache-dir D] [--data-dir D] [--out D]

Every season is read on each run. Files are rewritten only when their bytes change; files of clubs and seasons that no
longer exist are removed. A completed season without box scores or coach codes is an error (exit 1, nothing written).
The current season never stops the nightly refresh: with an unknown game phase, a game without a score or an unreadable
file the old files stay (a message, exit 0), and also with box scores of fewer than page_data.MIN_SHARE of the games
its schedule has as played, so a lost cache cannot delete or shrink its pages. A missing standings, series or impact
file only leaves gaps (a warning).

`replay` is true for every game of the current season: the replay files come hours or days after the box scores, and the
Replay page says so until then.

Names: `players` in a club file has every {p:} of its story, `coaches` every {c:}.
"""
import argparse
import os
import re
import sys

import club_history
import club_story
import clubs
import coach_pages
import coaches
import team_totals
from page_data import (DATA_DIR, load_games, load_impact, load_series, load_standings, read_json, replay_check,
                       write_files)
from season_config import BOX_SEASONS, CURRENT_SEASON

USECOLS = clubs.USECOLS + ['stl', 'blk']


# ── Payloads ─────────────────────────────────────────────────────────────────

def _finals(d):
    return {r['season']: {'winner': r['champion'], 'loser': r['runner_up'], 'score': r['score'],
                          'best_of': r.get('best_of')}        # a final series: the score is its wins
            for r in d['seasons'] if r.get('champion')}


def club_page(code, rows, pg, tg, names, finals, playing, latest):
    """The club's file; `rows` = its season rows with `top`, ratings not rounded."""
    leaders = clubs.leaders(pg, code)
    story = club_story.story({'code': code, 'rows': rows, 'leaders': leaders, 'finals': finals, 'current': CURRENT_SEASON,
                              'active': any(r['season'] == CURRENT_SEASON for r in rows), 'names': names})
    told = {p for f in story for p in re.findall(r'\{p:(\w+)\}', f['text'])}
    return {'code': code, 'active': rows[0]['season'] == latest, 'first': rows[-1]['season'], 'last': rows[0]['season'],
            'totals': clubs.totals(rows), 'earlier': club_history.earlier(code), 'story': story,
            'best': clubs.best(rows, without=clubs.open_season(tg, CURRENT_SEASON)), 'seasons': rows, 'leaders': leaders,
            'records': clubs.records(pg, tg, code),
            'coaches': [{**c, 'name': names.get(c['code'])} for c in clubs.coaches_at(tg, code, CURRENT_SEASON, playing)],
            'players': dict(sorted(clubs.player_names(pg, told).items()))}


def index_page(pages, tg):
    """`season` = the latest with games, which is last season between the rollover and the first game; `current` = the clubs
    of the current season, empty until then; `a` = the club plays in `season`."""
    rows = []
    for p in pages.values():
        t = p['totals']
        rows.append({'c': p['code'], 'f': p['first'], 'l': p['last'], 'n': t['seasons'], 'gp': t['gp'], 'w': t['w'],
                     'l_': t['l'], 'ff': t['ff'], 'fi': t['finals'], 'ti': t['titles'], 'et': len(p['earlier']),
                     'a': p['active']})
    rows.sort(key=lambda r: (-r['ti'], -r['fi'], -r['ff'], -r['w'], r['c']))
    return {'season': int(tg['season'].max()), 'seasons': sorted(int(s) for s in tg['season'].unique()),
            'current': sorted(tg[tg['season'] == CURRENT_SEASON]['team'].unique()), 'clubs': rows}


def build(pg, codes, schedule, cache_dir, data_dir):
    """{path below the output folder: payload}, the index last."""
    tg = coach_pages.add_coaches(coach_pages.team_games(pg, team_totals.frame(BOX_SEASONS, cache_dir)), codes)
    seasons = sorted(int(s) for s in tg['season'].unique())
    names = coaches.coach_names(cache_dir)
    playing = coach_pages.still_playing(tg, CURRENT_SEASON, schedule)
    rows = clubs.season_rows(tg, load_standings(cache_dir, CURRENT_SEASON, CURRENT_SEASON in seasons), CURRENT_SEASON, playing)
    finals = read_json(os.path.join(data_dir, 'series', 'index.json'), _finals, {})
    rosters, stats, games = clubs.rosters(pg), clubs.team_stats(tg), clubs.game_lists(pg, tg)
    series = {}
    for s in seasons:
        for e in load_series(s, data_dir, CURRENT_SEASON):
            for side in ('high_seed', 'low_seed'):
                series.setdefault((s, e[side]['team']), []).append(e['id'])
    impact = {s: {r['code']: (r['rapm'], r['wins']) for r in load_impact(s, data_dir)} for s in seasons}
    replay = replay_check(data_dir, CURRENT_SEASON)

    pages, files = {}, {}
    for code in sorted(rows):
        mine = rows[code]
        for r in mine:
            r['top'] = clubs.top_player(rosters[r['season'], code])
            r['coaches'] = [{'code': c['code'], 'name': names.get(c['code']), 'gp': c['gp'], 'w': c['w']} for c in r['coaches']]
        pages[code] = files[f'{code}.json'] = club_page(code, mine, pg, tg, names, finals, playing, seasons[-1])
        for i, r in enumerate(mine):
            s = r['season']
            r['rating'] = None if r['rating'] is None else round(r['rating'], 2) + 0.0      # after `best` has used it
            for p in rosters[s, code]:
                p['impact'], p['wins'] = impact[s].get(p['code'], (None, None))
            for g in games[s, code]:
                g['replay'] = replay(s, g['gc'])
            files[f'{code}/{s}.json'] = {
                'code': code, 'season': s, 'row': r, 'prev': mine[i + 1]['season'] if i + 1 < len(mine) else None,
                'next': mine[i - 1]['season'] if i else None, 'series': series.get((s, code), []),
                'roster': rosters[s, code], 'stats': stats[s, code], 'games': games[s, code]}
    files['index.json'] = index_page(pages, tg)
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--data-dir', default=DATA_DIR)
    ap.add_argument('--out', help='default: clubs/ in the data folder')
    args = ap.parse_args(argv)
    try:
        loaded = load_games(args.cache_dir, BOX_SEASONS, CURRENT_SEASON, USECOLS)
        if not loaded:
            return 0
        files = build(*loaded, args.cache_dir, args.data_dir)
    except ValueError as e:
        print(f'build_clubs: {e}; nothing written', file=sys.stderr)
        return 0 if getattr(e, 'seasons', None) == [CURRENT_SEASON] else 1
    changed, removed = write_files(args.out or os.path.join(args.data_dir, 'clubs'), files)
    index = files['index.json']
    print(f"{len(index['clubs'])} clubs, {len(files) - len(index['clubs']) - 1} team-seasons, "
          f"{loaded[0][['season', 'gamecode']].drop_duplicates().shape[0]} games; {changed} file(s) changed, {removed} removed")
    return 0


if __name__ == '__main__':
    sys.exit(main())
