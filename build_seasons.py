"""Build the season pages: one file per EuroLeague season with games, and the index.

Reads:  data_cache/player_games_{S}.csv, data_cache/coaches_{S}.json (as build_clubs.py does), data_cache/team_totals_{S}.json,
        data_cache/final_standings.json,
        standings_{S}.json (current season), schedule_{S}.json, docs/data/series/{S}.json, docs/data/impact/{S}.json
        (seasons with play-by-play only),
        docs/data/current/pace.json (from calculate_game_records.py), dashboard.json (archived and current: numbering of the
        series), docs/data/{S}/{gamecode}.json (only whether it exists: `replay` of completed seasons),
        data_cache/suproleague/ and docs/data/series/{S}s.json (the second competition of 2000-01, when the folder is there),
        data_cache/fiba/ (FIBA's seasons before 2000-01, when the folder is there)
Writes: docs/data/season_pages/index.json, docs/data/season_pages/{S}.json and {S}s.json

  python build_seasons.py [--cache-dir D] [--data-dir D] [--out D]

Every season is read on each run; files are rewritten only when their bytes change. The rules are those of build_clubs.py,
so both pages always show the same: a completed season without box scores or coach codes is an error (exit 1, nothing
written), and here also one without a final, except the stopped season. Trouble with the current season keeps the old files (a
message, exit 0). A missing standings, series, impact, pace or team totals file only leaves gaps (a warning).

In the files: `score` of a final is [winner's, loser's]; `summary` has {t:CODE} and {p:code} tokens, and every player in it
is in leaders.pts; `min_gp` = the games a player needs to be in `leaders`. The SuproLeague's page has `comp` and no `prev`,
`next` or trend; its row in the index is `suproleague`, beside `seasons`. The pages of FIBA's seasons have no trend,
and no page compares its season's numbers with theirs; their rows are in `seasons`.
"""
import argparse
import os
import sys

import clubs
import coach_pages
import player_games
import season_story
import seasons
import series_history
import suproleague
import team_totals
from page_data import (DATA_DIR, load_games, load_impact, load_schedule, load_series, load_standings,
                       load_fiba, load_supro, read_json, replay_check, write_files)
from season_config import BOX_SEASONS, CURRENT_SEASON

USECOLS = clubs.USECOLS + ['stl', 'blk']


def _league(d):
    return [{k: r[k] for k in ('season', 'pace', 'pts_per_game')} for r in d['league']]


def forfeits(season, cache_dir):
    """[{gamecode, home, away, score}] of the season's games that were not played (`player_games.FORFEIT_SCORES`), in the
    order of the schedule. Without a schedule the list is empty, with a warning."""
    wanted = {gc: list(score) for (s, gc), score in player_games.FORFEIT_SCORES.items() if s == season}
    if not wanted:
        return []
    found = []
    for r in load_schedule(season, cache_dir) or []:
        gc = int(str(r['gamecode']).split('_')[-1])
        if gc in wanted:
            found.append({'gamecode': gc, 'home': r['homecode'], 'away': r['awaycode'], 'score': wanted[gc]})
    if len(found) != len(wanted):
        print(f'WARNING {season}: forfeited games missing in schedule_{season}.json')
    return found


def load_totals(played, cache_dir):
    """`team_totals.frame` of the seasons; one without a readable file has no three-point share, with a warning."""
    frames = []
    for s in played:
        try:
            found = team_totals.read(s, cache_dir)
            problem = f'{team_totals.path(s, cache_dir)} is missing or has no games'
        except ValueError as e:
            found, problem = team_totals.frame([]), str(e)
        if found.empty:
            print(f'WARNING {s}: no three-point share; {problem}')
        frames.append(found)
    return team_totals.joined(frames)


def check_finals(played, status, finals):
    """Raises ValueError (`seasons` = where) for a season that is over but has no final."""
    missing = [s for s in played if status[s] == 'done' and s not in finals]
    if missing:
        e = ValueError(f"the box scores of {', '.join(map(str, missing))} have no final")
        e.seasons = missing
        raise e


def _fiba_data_page(s, pg, tg, tables, rows, final, finals, data_dir, comp=None, no_box=None):
    """(the season page, its row for the index) of a season in FIBA's data, without play-by-play or trend: the
    SuproLeague's (`comp`) or one before it. tables, rows: of that table alone; finals = those the summary compares."""
    page_id = suproleague.PAGE_ID if comp else s
    series = load_series(page_id, data_dir, CURRENT_SEASON)
    if not series:
        print(f'WARNING {page_id}: no playoff series; run build_series.py')
    leaders = seasons.leaders(pg, tg, [], s)
    row = seasons.index_row(s, tg, rows, final, leaders, CURRENT_SEASON, comp=comp)
    lines = seasons.playoffs(series, [])
    best_games = seasons.best_games(pg, s, comp=comp)
    for g in lines + [g for top in best_games.values() for g in top]:
        g['replay'] = False         # no play-by-play
    page = {
        'season': s, **({'comp': comp} if comp else {}), 'status': row['status'], 'prev': None, 'next': None,
        'format': seasons.format_facts(s, tables, {e['id']: e for e in series}, comp=comp),
        'champion': row['champion'], 'runner_up': row['runner_up'], 'final': {**final, 'replay': False},
        'summary': season_story.summary({
            'season': s, **({'comp': comp} if comp else {}), 'status': row['status'], 'teams': seasons.teams(s, rows),
            'finals': finals, 'scorers': seasons.scorers(pg, tg, s), 'regular': clubs.regular_records(tg, s)}),
        'standings': seasons.standings(s, tables, rows), 'series': lines, 'ratings': seasons.ratings(s, rows),
        'min_gp': seasons.min_gp(tg, s), 'leaders': leaders, 'best_games': best_games, 'trend': {},
        'notes': seasons.notes(s, rows, comp=comp, no_box=no_box)}
    return page, row


def supro_page(cache_dir, data_dir):
    """(the SuproLeague's season page, its row for the index), None without its folder."""
    found = load_supro(cache_dir, USECOLS)
    if not found:
        return None
    pg, tg = found
    s, comp = suproleague.SEASON, suproleague.COMP
    tables = {str(s): suproleague.tables(cache_dir)}
    rows = clubs.season_rows(tg, tables, CURRENT_SEASON, [], comp=comp)
    final = seasons.final(s, pg, tg, comp=comp)
    check_finals([s], {s: 'done'}, {s: final} if final else {})
    return _fiba_data_page(s, pg, tg, tables, rows, final, {s: final}, data_dir, comp=comp)


def _no_box(pg, tg, season):
    """(club, games) for the club in the season's games without a box score, None without any."""
    blank = tg[(tg['season'] == season) & ~tg['gamecode'].isin(pg.loc[pg['season'] == season, 'gamecode'])]
    if blank.empty:
        return None
    found = blank['team'].value_counts()
    return str(found.index[0]), int(found.iloc[0])


def fiba_pages(cache_dir, data_dir, league_finals):
    """{season: (its page, its row for the index)} of FIBA's seasons, {} without the folder. Their summaries compare a
    final with those of every season; `prev` and `next` link them among themselves."""
    found = load_fiba(cache_dir, USECOLS)
    if not found:
        return {}
    pg, tg, tables = found
    rows = clubs.season_rows(tg, tables, CURRENT_SEASON, [])
    played = sorted(int(s) for s in tg['season'].unique())
    finals = {s: f for s in played for f in [seasons.final(s, pg, tg)] if f}
    check_finals(played, {s: 'done' for s in played}, finals)
    out = {s: _fiba_data_page(s, pg, tg, tables, rows, finals[s], {**finals, **league_finals}, data_dir,
                              no_box=_no_box(pg, tg, s)) for s in played}
    for before, after in zip(played, played[1:]):
        out[before][0]['next'], out[after][0]['prev'] = after, before
    return out


def build(pg, codes, schedule, cache_dir, data_dir):
    """{path below the output folder: payload}, the index last."""
    tg = coach_pages.add_coaches(coach_pages.team_games(pg), codes)
    played = sorted(int(s) for s in tg['season'].unique())
    status = {s: seasons.status(s, tg, CURRENT_SEASON) for s in played}
    finals = {s: f for s in played for f in [seasons.final(s, pg, tg)] if f}
    check_finals(played, status, finals)
    playing = coach_pages.still_playing(tg, CURRENT_SEASON, schedule)
    tables = load_standings(cache_dir, CURRENT_SEASON, CURRENT_SEASON in played)
    rows = clubs.season_rows(tg, tables, CURRENT_SEASON, playing)
    pace = read_json(os.path.join(data_dir, 'current', 'pace.json'), _league, [])
    replay = replay_check(data_dir, CURRENT_SEASON)
    totals = load_totals(played, cache_dir)
    for s, n in sorted(seasons.left_out(pg, totals).items()):
        print(f'WARNING {s}: the three-point share leaves out {n} game(s) without team totals')

    nineties = fiba_pages(cache_dir, data_dir, finals)
    before = max(nineties, default=None)        # the season before the first of the league's
    files, index = {}, []
    for s, (page, row) in sorted(nineties.items()):
        files[f'{s}.json'] = page
        index.append(row)
    if nineties:
        files[f'{before}.json']['next'] = played[0]
    for i, s in enumerate(played):
        final, series = finals.get(s), load_series(s, data_dir, CURRENT_SEASON)
        if not tables.get(str(s), {}).get('RS'):
            print(f'WARNING {s}: no official table' + ('' if s == CURRENT_SEASON else '; run fetch_final_standings.py'))
        if final and not series:
            print(f'WARNING {s}: no playoff series; run build_series.py')
        if any(not e.get('label') for e in series):
            print(f'WARNING {s}: a playoff series without a label; run build_series.py')
        leaders = seasons.leaders(pg, tg, load_impact(s, data_dir), s)
        row = seasons.index_row(s, tg, rows, final, leaders, CURRENT_SEASON)
        playin = series_history.game_rows(pg[(pg['season'] == s) & (pg['phase'] == 'PI')])
        lines = seasons.playoffs(series, playin)
        best_games = seasons.best_games(pg, s)
        for g in lines + [g for top in best_games.values() for g in top]:
            g['replay'] = g['gamecode'] is not None and replay(s, g['gamecode'])
        files[f'{s}.json'] = {
            'season': s, 'status': status[s], 'prev': played[i - 1] if i else before,
            'next': played[i + 1] if i + 1 < len(played) else None,
            'format': seasons.format_facts(s, tables, {e['id']: e for e in series}, playin),
            'champion': row['champion'], 'runner_up': row['runner_up'],
            'final': final and {**final, 'replay': replay(s, final['gamecode'])},
            'summary': season_story.summary({
                'season': s, 'status': status[s], 'teams': seasons.teams(s, rows), 'finals': finals,
                'scorers': seasons.scorers(pg, tg, s), 'regular': clubs.regular_records(tg, s)}),
            'standings': seasons.standings(s, tables, rows), 'series': lines, 'ratings': seasons.ratings(s, rows),
            'min_gp': seasons.min_gp(tg, s), 'leaders': leaders, 'best_games': best_games,
            'trend': seasons.trend(s, pace, pg, totals), 'notes': seasons.notes(s, rows, forfeits(s, cache_dir))}
        index.append(row)
    files['index.json'] = {'season': played[-1], 'current': CURRENT_SEASON if CURRENT_SEASON in played else None,
                           'seasons': index[::-1]}
    supro = supro_page(cache_dir, data_dir)
    if supro:
        files[f'{suproleague.PAGE_ID}.json'], files['index.json']['suproleague'] = supro
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--data-dir', default=DATA_DIR)
    ap.add_argument('--out', help='default: season_pages/ in the data folder')
    args = ap.parse_args(argv)
    try:
        loaded = load_games(args.cache_dir, BOX_SEASONS, CURRENT_SEASON, USECOLS)
        if not loaded:
            return 0
        files = build(*loaded, args.cache_dir, args.data_dir)
    except ValueError as e:
        print(f'build_seasons: {e}; nothing written', file=sys.stderr)
        return 0 if getattr(e, 'seasons', None) == [CURRENT_SEASON] else 1
    changed, removed = write_files(args.out or os.path.join(args.data_dir, 'season_pages'), files)
    print(f'{len(files) - 1} season pages; {changed} file(s) changed, {removed} removed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
