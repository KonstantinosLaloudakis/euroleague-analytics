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
file the old files stay (a message, exit 0), and also with box scores of fewer than MIN_SHARE of the games its schedule
has as played, so a lost cache cannot delete or shrink its pages. A missing standings, series or impact file only leaves
gaps (a warning).

`replay` is true for every game of the current season: the replay files come hours or days after the box scores, and the
Replay page says so until then.

Names: `players` in a club file has every {p:} of its story, `coaches` every {c:}.
"""
import argparse
import json
import os
import re
import sys

import club_history
import club_story
import clubs
import coach_pages
import coaches
from build_coaches import load, load_schedule
from build_onoff import write_if_changed
from season_config import ALL_SEASONS, CURRENT_SEASON

DATA_DIR = os.path.join('docs', 'data')
USECOLS = clubs.USECOLS + ['round', 'stl', 'blk']
MIN_SHARE = 0.8         # of the current season's played games that must have box scores


# ── Input files that may be missing ──────────────────────────────────────────

def read_json(path, parse, default):
    """parse(content of the file); `default` and a warning when it is missing or not as expected."""
    try:
        with open(path, encoding='utf-8') as f:
            return parse(json.load(f))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f'WARNING {path}: {type(e).__name__}: {e}')
        return default


def _final_tables(d):
    return {s: {'RS': [{k: r[k] for k in ('group', 'pos', 'code')} for r in phases['RS']]} for s, phases in d.items()}


def _latest_round(d):
    """The latest table of standings_{S}.json in the shape of final_standings.json."""
    rounds = d['rounds']
    return [{'group': 'Regular Season', 'pos': r['position'], 'code': r['code']}
            for r in (rounds[max(rounds, key=int)] if rounds else [])]


def load_standings(cache_dir, current, started):
    """{season: {'RS': rows}}; the current season's table is the one after its latest round."""
    out = read_json(os.path.join(cache_dir, 'final_standings.json'), _final_tables, {})
    if started and str(current) not in out:
        out[str(current)] = {'RS': read_json(f'standings_{current}.json', _latest_round, [])}
    return out


def _finals(d):
    return {r['season']: {'winner': r['champion'], 'loser': r['runner_up'], 'score': r['score']}
            for r in d['seasons'] if r.get('champion')}


def _pair(e):
    return e['round'], frozenset((e.get(side) or {}).get('team') for side in ('high_seed', 'low_seed'))


def load_series(season, data_dir, current):
    """{team: [ids of its playoff series]} as the Series page numbers them: from the season's dashboard where that page
    uses one, matched by round and teams, as in series-core.js."""
    path = os.path.join(data_dir, 'series', f'{season}.json')
    if not os.path.exists(path):
        return {}       # no playoffs (yet)
    series = read_json(path, lambda d: {k: _pair(e) for k, e in d['series'].items()}, {})
    dash = os.path.join(data_dir, *(('current',) if season == current else ('archive', str(season))), 'dashboard.json')
    ids = {}
    if os.path.exists(dash):
        ids = read_json(dash, lambda d: {_pair(e): k for k, e in d['series'].items()}
                        if season != current or d['season'] == current else {}, {})
    out = {}
    for k, pair in series.items():
        for team in pair[1]:
            out.setdefault(team, []).append(ids.get(pair, k))
    return out


def load_impact(season, data_dir):
    """{player: (rating of the season, wins added)}."""
    return read_json(os.path.join(data_dir, 'impact', f'{season}.json'),
                     lambda d: {r['code']: (r['rapm'], r['wins']) for r in d['rows']}, {})


# ── Payloads ─────────────────────────────────────────────────────────────────

def check_scores(pg):
    """Raises ValueError (`seasons` = where) for games without a score."""
    bad = pg[pg[['team_pts', 'opp_pts']].isna().any(axis=1)]
    if not bad.empty:
        e = ValueError('no score for ' + ', '.join(f'{s} game {gc}' for s, gc in sorted(set(zip(bad['season'], bad['gamecode'])))))
        e.seasons = sorted(set(bad['season']))
        raise e


def behind_schedule(pg, schedule):
    """(games with box scores, played games in the schedule) of the current season when too many are missing, else None."""
    have = pg[pg['season'] == CURRENT_SEASON]['gamecode'].nunique()
    played = sum(str(r.get('played')).lower() == 'true' for r in schedule or [])
    return (have, played) if have < MIN_SHARE * played else None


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
    check_scores(pg)
    tg = coach_pages.add_coaches(coach_pages.team_games(pg), codes)
    seasons = sorted(int(s) for s in tg['season'].unique())
    names = coaches.coach_names(cache_dir)
    playing = coach_pages.still_playing(tg, CURRENT_SEASON, schedule)
    rows = clubs.season_rows(tg, load_standings(cache_dir, CURRENT_SEASON, CURRENT_SEASON in seasons), CURRENT_SEASON, playing)
    finals = read_json(os.path.join(data_dir, 'series', 'index.json'), _finals, {})
    rosters, stats, games = clubs.rosters(pg), clubs.team_stats(pg, tg), clubs.game_lists(pg, tg)
    series = {s: load_series(s, data_dir, CURRENT_SEASON) for s in seasons}
    impact = {s: load_impact(s, data_dir) for s in seasons}
    replays = {s: set(os.listdir(d)) if os.path.isdir(d := os.path.join(data_dir, str(s))) else set() for s in seasons}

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
                g['replay'] = s == CURRENT_SEASON or f"{g['gc']}.json" in replays[s]
            files[f'{code}/{s}.json'] = {
                'code': code, 'season': s, 'row': r, 'prev': mine[i + 1]['season'] if i + 1 < len(mine) else None,
                'next': mine[i - 1]['season'] if i else None, 'series': series[s].get(code, []),
                'roster': rosters[s, code], 'stats': stats[s, code], 'games': games[s, code]}
    files['index.json'] = index_page(pages, tg)
    return files


def remove_stale(out_dir, files):
    """Delete the .json files of clubs and seasons that are not in `files`, and folders left empty."""
    n = 0
    for folder, _, found in os.walk(out_dir, topdown=False):
        below = os.path.relpath(folder, out_dir).replace(os.sep, '/')
        for f in found:
            if f.endswith('.json') and (f if below == '.' else f'{below}/{f}') not in files:
                os.remove(os.path.join(folder, f))
                n += 1
        if below != '.' and not os.listdir(folder):
            os.rmdir(folder)
    return n


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--data-dir', default=DATA_DIR)
    ap.add_argument('--out', help='default: clubs/ in the data folder')
    args = ap.parse_args(argv)
    try:
        pg, codes = load(args.cache_dir, ALL_SEASONS, CURRENT_SEASON, USECOLS)
        schedule = load_schedule(CURRENT_SEASON, args.cache_dir)
        behind = behind_schedule(pg, schedule)
        if behind:
            print(f'WARNING {CURRENT_SEASON}: box scores of {behind[0]} games, but {behind[1]} played in the schedule; '
                  'old files kept, nothing written')
            return 0
        files = build(pg, codes, schedule, args.cache_dir, args.data_dir)
    except ValueError as e:
        print(f'build_clubs: {e}; nothing written', file=sys.stderr)
        return 0 if getattr(e, 'seasons', None) == [CURRENT_SEASON] else 1
    out = args.out or os.path.join(args.data_dir, 'clubs')
    changed = 0
    for name, payload in files.items():
        path = os.path.join(out, *name.split('/'))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        changed += write_if_changed(path, payload)
    removed = remove_stale(out, files)
    index = files['index.json']
    print(f"{len(index['clubs'])} clubs, {len(files) - len(index['clubs']) - 1} team-seasons, "
          f"{pg[['season', 'gamecode']].drop_duplicates().shape[0]} games; {changed} file(s) changed, {removed} removed")
    return 0


if __name__ == '__main__':
    sys.exit(main())
