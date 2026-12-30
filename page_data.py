"""What build_clubs.py and build_seasons.py share: reading the inputs of every season and writing the page files.

A file that may be missing or broken (standings, series, impact) leaves a gap and a warning, and so does a row the pages
cannot use (a table with a row without a place is left out whole). `current` = CURRENT_SEASON.
"""
import json
import os

import coach_pages
import fiba_seasons
import suproleague
from build_coaches import load, load_schedule
from build_onoff import write_if_changed
from season_config import FIRST_SEASON

DATA_DIR = os.path.join('docs', 'data')
MIN_SHARE = 0.8         # of the current season's played games that must have box scores


# ── Games ────────────────────────────────────────────────────────────────────

def check_scores(pg):
    """Raises ValueError (`seasons` = where) for games without a score."""
    bad = pg[pg[['team_pts', 'opp_pts']].isna().any(axis=1)]
    if not bad.empty:
        e = ValueError('no score for ' + ', '.join(f'{s} game {gc}' for s, gc in sorted(set(zip(bad['season'], bad['gamecode'])))))
        e.seasons = sorted(set(bad['season']))
        raise e


def behind_schedule(pg, schedule, current):
    """(games with box scores, played games in the schedule) of the current season when too many are missing, else None."""
    have = pg[pg['season'] == current]['gamecode'].nunique()
    played = sum(str(r.get('played')).lower() == 'true' for r in schedule or [])
    return (have, played) if have < MIN_SHARE * played else None


def load_games(cache_dir, seasons, current, usecols):
    """(player-games, coach codes, schedule of the current season) as from build_coaches.py; None and a warning when the
    current season's box scores are too far behind its schedule. ValueError for a season that cannot be read or lacks a
    score."""
    pg, codes = load(cache_dir, seasons, current, usecols)
    schedule = load_schedule(current, cache_dir)
    behind = behind_schedule(pg, schedule, current)
    if behind:
        print(f'WARNING {current}: box scores of {behind[0]} games, but {behind[1]} played in the schedule; '
              'old files kept, nothing written')
        return None
    check_scores(pg)
    return pg, codes, schedule


def load_supro(cache_dir, usecols):
    """(player-games, team-games) of the SuproLeague, None without its folder."""
    pg = suproleague.load(cache_dir, usecols=list(usecols) + ['ot'])
    if pg is None:
        return None
    check_scores(pg)
    return pg, _team_games(pg, suproleague.COMP)


def load_fiba(cache_dir, usecols):
    """(player-games, team-games, final tables) of FIBA's seasons, None without its folder. The tables are in the
    shape of final_standings.json: {'1991': {'RS': rows}}. The team-games also count the games without any player. The
    player rows do not have them: a club's game list, records and series need their scores from
    `fiba_seasons.load(..., placeholders=True)`."""
    usecols = list(usecols) + ['ot']
    rows = fiba_seasons.load(cache_dir, usecols=usecols + ['player_id'], placeholders=True)
    if rows is None:
        return None
    check_scores(rows)
    pg = rows[rows['player_id'].notna()].reset_index(drop=True)
    if 'player_id' not in usecols:
        pg = pg.drop(columns='player_id')
    return pg, _team_games(rows), {str(s): t for s, t in fiba_seasons.tables(cache_dir).items()}


def _team_games(pg, comp=None):
    """The team-games of a table of FIBA's data, which names no coaches."""
    return coach_pages.add_coaches(coach_pages.team_games(pg, comp=comp), {})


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
    return {s: {phase: [{k: r[k] for k in ('group', 'pos', 'code', 'w', 'l')} for r in rows]
                for phase, rows in (('RS', phases['RS']), ('TS', phases.get('TS', [])))} for s, phases in d.items()}


def _latest_round(d):
    """The latest table of standings_{S}.json in the shape of final_standings.json."""
    rounds = d['rounds']
    return [{'group': 'Regular Season', 'pos': r['position'], 'code': r['code'], 'w': r['wins'], 'l': r['losses']}
            for r in (rounds[max(rounds, key=int)] if rounds else [])]


def _placed(path, season, rows):
    """The table, or [] and a warning when a row has no place to order it by."""
    bad = [r['code'] for r in rows if not isinstance(r['pos'], int)]
    if bad:
        print(f"WARNING {path}: {season}: no position for {', '.join(map(str, bad))}; table left out")
    return [] if bad else rows


def load_standings(cache_dir, current, started):
    """{season: {'RS': rows, 'TS': rows}}; the current season's table is the one after its latest round."""
    path = os.path.join(cache_dir, 'final_standings.json')
    out = {s: {phase: _placed(path, s, rows) for phase, rows in phases.items()}
           for s, phases in read_json(path, _final_tables, {}).items()}
    if started and str(current) not in out:
        path = f'standings_{current}.json'
        out[str(current)] = {'RS': _placed(path, current, read_json(path, _latest_round, []))}
    return out


def _pair(e):
    return e['round'], frozenset((e.get(side) or {}).get('team') for side in ('high_seed', 'low_seed'))


def load_series(season, data_dir, current):
    """The season's playoff series (entries of docs/data/series/{S}.json) with the `id` the Series page uses: from the
    season's dashboard where that page uses one, matched by round and teams, as in series-core.js."""
    path = os.path.join(data_dir, 'series', f'{season}.json')
    if not os.path.exists(path):
        return []       # no playoffs (yet)
    series = read_json(path, lambda d: [(k, _pair(e), e) for k, e in d['series'].items()], [])
    dash = os.path.join(data_dir, *(('current',) if season == current else ('archive', str(season))), 'dashboard.json')
    ids = {}
    if os.path.exists(dash):
        ids = read_json(dash, lambda d: {_pair(e): k for k, e in d['series'].items()}
                        if season != current or d['season'] == current else {}, {})
    out = []
    for k, pair, e in series:
        if e.get('format') == 'single_game' and not e.get('games'):
            print(f'WARNING {path}: {k} is one game, but has none; left out')
        else:
            out.append({**e, 'id': ids.get(pair, k)})
    return out


def load_impact(season, data_dir, keys=('code', 'rapm', 'wins', 'q'), ratings=('rapm',)):
    """The players of the season's impact file: [{`keys`}], without those who lack one of the `ratings`. Seasons before
    play-by-play have none."""
    if season < FIRST_SEASON:
        return []
    path = os.path.join(data_dir, 'impact', f'{season}.json')
    rows = read_json(path, lambda d: [{k: r[k] for k in keys} for r in d['rows']], [])
    bad = [r['code'] for r in rows if not all(isinstance(r[k], (int, float)) for k in ratings)]
    if bad:
        print(f"WARNING {path}: no rating for {', '.join(map(str, bad))}; left out")
    return [r for r in rows if r['code'] not in bad]


def replay_check(data_dir, current):
    """replay(season, gamecode): is there a Replay page for the game? Always true for the current season: its files come hours
    or days after the box scores, and the Replay page says so until then."""
    found = {}

    def replay(season, gamecode):
        if season == current:
            return True
        if season not in found:
            folder = os.path.join(data_dir, str(season))
            found[season] = set(os.listdir(folder)) if os.path.isdir(folder) else set()
        return f'{gamecode}.json' in found[season]
    return replay


# ── Writing ──────────────────────────────────────────────────────────────────

def _remove_stale(out_dir, files):
    """Delete the .json files that are not in `files`, and folders left empty."""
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


def write_files(out_dir, files):
    """Write {path below out_dir: payload} where the bytes change and remove all other .json files: (changed, removed)."""
    changed = 0
    for name, payload in files.items():
        path = os.path.join(out_dir, *name.split('/'))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        changed += write_if_changed(path, payload)
    return changed, _remove_stale(out_dir, files)
