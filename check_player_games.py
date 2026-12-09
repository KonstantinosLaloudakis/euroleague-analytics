"""Validate data_cache/player_games_{season}.csv against other sources (report only, exit 0).

Compares with mvp_all_game_stats_{S}.json (box score) and docs/data/current/game_highs.json
(play-by-play based, so approximate), and reports per-season coverage.
"""
import json
import os

import pandas as pd

from fetch_player_games import CACHE_DIR, schedule_path
from incremental_fetch import played_gamecodes
from player_games import DTYPES
from player_pages import season_mismatches
from season_config import ALL_SEASONS

CAREER_PATH = os.path.join('docs', 'data', 'current', 'player_career_stats.json')

HIGHS_PATH = os.path.join('docs', 'data', 'current', 'game_highs.json')
# table column -> mvp_all_game_stats stat key
MVP_STATS = {'pts': 'points', 'reb': 'totalRebounds', 'ast': 'assistances', 'pir': 'valuation'}
# game_highs key -> table column
HIGHS_COLUMNS = {'points': 'pts', 'rebounds': 'reb', 'assists': 'ast', 'threes': 'fg3m', 'pir': 'pir'}


def compare_with_mvp_stats(table, mvp_games):
    """Messages for player-games whose pts/reb/ast/pir differ or that exist in one source only.

    Only games present in the table are compared (unfetched games are reported by coverage()).
    """
    columns = [c for c in MVP_STATS if c in table.columns]
    mine = {(int(r['gamecode']), str(r['player_id'])): r for _, r in table.iterrows()}
    games = set(table['gamecode'].astype(int))
    theirs = {}
    for game in mvp_games:
        gc = int(game['Gamecode'])
        if gc not in games:
            continue
        for side in ('local.players', 'road.players'):
            for p in game.get(side) or []:
                stats = p.get('stats') or {}
                if (stats.get('timePlayed') or 0) > 0:
                    theirs[(gc, str(p['player']['person']['code']).strip())] = stats

    messages = []
    for key in sorted(set(mine) | set(theirs)):
        gc, pid = key
        if key not in theirs:
            messages.append(f"game {gc} player {pid}: in table, not in mvp stats")
        elif key not in mine:
            messages.append(f"game {gc} player {pid}: in mvp stats, not in table")
        else:
            for col in columns:
                a, b = mine[key][col], theirs[key].get(MVP_STATS[col]) or 0
                if int(a) != int(b):
                    messages.append(f"game {gc} player {pid}: {col} table={int(a)} mvp={int(b)}")
    return messages


def compare_with_game_highs(tables, highs):
    """Messages for game-high lines whose stat differs from the table (play-by-play highs are approximate)."""
    messages = []
    for stat, col in HIGHS_COLUMNS.items():
        for row in highs.get(stat, []):
            table = tables.get(row['season'])
            if table is None:
                continue
            match = table[(table['gamecode'] == row['gamecode']) & (table['player_id'].astype(str) == str(row['player']))]
            expected = row['line'].get(stat)
            if match.empty and not (table['gamecode'] == row['gamecode']).any():
                continue  # game not fetched: reported by coverage()
            if match.empty:
                messages.append(f"{row['season']} game {row['gamecode']} player {row['player']}: not in table ({stat})")
            elif int(match.iloc[0][col]) != int(expected):
                messages.append(f"{row['season']} game {row['gamecode']} player {row['player']}: "
                                f"{col} table={int(match.iloc[0][col])} highs={expected}")
    return messages


def coverage(table, played):
    """Games/rows in the table, played gamecodes absent from it, and gamecodes with an empty date."""
    have = set(table['gamecode'].astype(int)) if len(table) else set()
    no_date = set()
    if len(table):
        dates = table['date'].fillna('').astype(str).str.strip()
        no_date = set(table.loc[dates == '', 'gamecode'].astype(int))
    return {'games': len(have), 'rows': len(table),
            'missing': sorted(set(played) - have), 'no_date': sorted(no_date)}


def points_mismatches(table):
    """Messages for (gamecode, team) whose summed player pts differ from the team's box-score total."""
    messages = []
    for (gc, team), g in table.groupby(['gamecode', 'team']):
        total = g['team_pts'].iloc[0]
        if pd.isna(total) or int(g['pts'].sum()) != int(total):
            messages.append(f"game {gc} {team}: players pts={int(g['pts'].sum())} team_pts={total}")
    return messages


def played_or_none(season):
    """Played gamecodes from the season's schedule, or None when the schedule file is missing."""
    try:
        return played_gamecodes(schedule_path(season))
    except FileNotFoundError:
        return None


def _load_table(season):
    path = os.path.join(CACHE_DIR, f'player_games_{season}.csv')
    if not os.path.exists(path):
        return None
    return pd.read_csv(path, dtype=DTYPES)


def _print_messages(title, messages):
    print(f"\n{title}: {len(messages)} differences")
    for m in messages[:20]:
        print('  ' + m)


def career_consistency(tables, career_path=CAREER_PATH):
    """Box-score vs API season rows (GP exact, PPG/RPG/APG within 0.1). Returns (count, 10 largest) or None."""
    if not tables or not os.path.exists(career_path):
        return None
    with open(career_path, encoding='utf-8') as f:
        players = json.load(f)['players']
    games = pd.concat(list(tables.values()), ignore_index=True)
    found = season_mismatches(games, players)
    found.sort(key=lambda m: (-m['diff'], m['code'], m['season_code'], m['field']))
    return len(found), found[:10]


def main():
    tables, mvp_messages, points_messages = {}, [], []
    for season in ALL_SEASONS:
        table = _load_table(season)
        if table is None:
            print(f"{season}: not fetched")
            continue
        tables[season] = table
        played = played_or_none(season)
        cov = coverage(table, played or [])
        if played is None:
            missing = 'unknown (schedule missing)'
        else:
            missing = f"{len(cov['missing'])} (first: {cov['missing'][:10]})" if cov['missing'] else 'none'
        print(f"{season}: {cov['rows']} rows, {cov['games']} games, missing {missing}, "
              f"no_date {cov['no_date'][:10] or 'none'}")
        mvp_path = f'mvp_all_game_stats_{season}.json'
        if os.path.exists(mvp_path):
            with open(mvp_path, encoding='utf-8') as f:
                mvp_messages += [f"{season} {m}" for m in compare_with_mvp_stats(table, json.load(f))]
        points_messages += [f"{season} {m}" for m in points_mismatches(table)]

    _print_messages('team points (sum of player pts vs team_pts)', points_messages)
    _print_messages('mvp_all_game_stats comparison', mvp_messages)
    result = career_consistency(tables)
    if result is None:
        print("\nbox vs API season rows: skipped (no tables or career file)")
    else:
        count, top = result
        print(f"\nbox vs API season rows: {count} mismatches (10 largest)")
        for m in top:
            print(f"  {m['code']} {m['season_code']} {m['field']}: box={m['box']} api={m['api']} diff={m['diff']}")
    if os.path.exists(HIGHS_PATH):
        with open(HIGHS_PATH, encoding='utf-8') as f:
            _print_messages('game_highs comparison', compare_with_game_highs(tables, json.load(f)))


if __name__ == '__main__':
    main()
