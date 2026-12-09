"""Pure builders for career-page game logs: box-score season rows, alias detection, gap fill, game files."""
import copy

import pandas as pd

from fetch_player_career_stats import (
    build_name_index, career_summary, normalize_name, season_label,
)

GAME_COLS = ['gc', 'date', 'ph', 'rd', 'team', 'opp', 'home', 'won', 'tp', 'op', 'st', 'min', 'pts',
             'fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta', 'oreb', 'dreb', 'reb', 'ast', 'stl', 'tov',
             'blk', 'pf', 'pir', 'pm']

# game-file column -> player_games column
_SRC = {'gc': 'gamecode', 'date': 'date', 'ph': 'phase', 'rd': 'round', 'team': 'team', 'opp': 'opp',
        'home': 'home', 'won': 'won', 'tp': 'team_pts', 'op': 'opp_pts', 'st': 'starter', 'min': 'minutes',
        'pts': 'pts', 'fg2m': 'fg2m', 'fg2a': 'fg2a', 'fg3m': 'fg3m', 'fg3a': 'fg3a', 'ftm': 'ftm',
        'fta': 'fta', 'oreb': 'oreb', 'dreb': 'dreb', 'reb': 'reb', 'ast': 'ast', 'stl': 'stl',
        'tov': 'tov', 'blk': 'blk', 'pf': 'pf', 'pir': 'pir', 'pm': 'plus_minus'}
_BOOL = {'home', 'won', 'st'}

# Game Finder season files: one list per column; 'p' is the player code, 'sec' is minutes in whole seconds
FINDER_COLS = ['p', 'gc', 'date', 'ph', 'rd', 'team', 'opp', 'home', 'won', 'tp', 'op', 'st', 'sec', 'pts',
               'fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta', 'oreb', 'dreb', 'reb', 'ast', 'stl', 'tov',
               'blk', 'pf', 'pir', 'pm']


def _pct(made, att):
    return round(made / att * 100, 1) if att > 0 else None


def box_season_row(games, season, team_names):
    """One player's games in one season -> season row shaped like an API row, with source 'box'."""
    g = games.sort_values(['date', 'gamecode'], kind='stable')
    gp = len(g)
    codes = list(dict.fromkeys(g['team']))
    code = f'E{season}'

    def avg(col, nd=1):
        return round(float(g[col].sum()) / gp, nd)

    sums = {c: float(g[c].sum()) for c in ('fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta')}
    return {
        'season': season_label(code),
        'season_code': code,
        'team_code': ';'.join(codes),
        'team_name': ' / '.join(team_names.get(c, c) for c in codes),
        'gp': gp,
        'ppg': avg('pts'), 'rpg': avg('reb'), 'oreb': avg('oreb'), 'dreb': avg('dreb'),
        'apg': avg('ast'), 'spg': avg('stl'), 'bpg': avg('blk'), 'tpg': avg('tov'),
        'fg2_pct': _pct(sums['fg2m'], sums['fg2a']),
        'fg3_pct': _pct(sums['fg3m'], sums['fg3a']),
        'ft_pct': _pct(sums['ftm'], sums['fta']),
        'pir': avg('pir'),
        'fg2_made': avg('fg2m', 2), 'fg2_att': avg('fg2a', 2),
        'fg3_made': avg('fg3m', 2), 'fg3_att': avg('fg3a', 2),
        'ft_made': avg('ftm', 2), 'ft_att': avg('fta', 2),
        'source': 'box',
    }


def find_aliases(box_codes_names, career_players):
    """Box code -> career code, for box codes absent from career data whose normalized name matches
    exactly one career player. Ambiguous (colliding) names are not aliased."""
    index, collisions = build_name_index(career_players)
    aliases = {}
    for code, name in box_codes_names.items():
        if code in career_players:
            continue
        key = normalize_name(name)
        if key in collisions:
            continue
        target = index.get(key)
        if target is not None:
            aliases[code] = target
    return aliases


def fill_gaps(career_players, games, team_names_by_season):
    """Add (player, season) pairs present in the box scores but absent from career data.

    Returns (new players dict, report list of {'code', 'season'}). The input is not mutated;
    career is recomputed only for touched players."""
    players = copy.deepcopy(career_players)
    report = []
    for code, pg in games.groupby('player_id', sort=True):
        existing = {s['season_code'] for s in players[code]['seasons']} if code in players else set()
        touched = False
        for season, sg in pg.groupby('season', sort=True):
            season_code = f'E{int(season)}'
            if season_code in existing:
                continue
            if code not in players:
                last = pg.sort_values(['date', 'gamecode'], kind='stable').iloc[-1]
                players[code] = {'name': str(last['player_name']), 'image': None, 'position': '',
                                 'nationality': '', 'seasons': [], 'career': {}}
            row = box_season_row(sg, int(season), team_names_by_season.get(int(season), {}))
            players[code]['seasons'].append(row)
            report.append({'code': code, 'season': season_code})
            touched = True
        if touched:
            p = players[code]
            p['seasons'].sort(key=lambda s: s['season_code'], reverse=True)
            p['career'] = career_summary(p['seasons'])
    return players, report


def _cell(col, value):
    if pd.isna(value):
        return None
    if col in _BOOL:
        return 1 if bool(value) else 0
    if col == 'min':
        return round(float(value), 2)
    if col in ('gc', 'rd', 'tp', 'op', 'pm'):
        return int(value)
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if hasattr(value, 'item'):
        return value.item()
    return value


def season_mismatches(games, players, tolerance=0.1):
    """Compare box-score season aggregates with API season rows for players present in both.

    Returns records {'code', 'season_code', 'field', 'box', 'api', 'diff'} where GP differs or
    PPG/RPG/APG differ by more than `tolerance`. Seasons with several API rows are skipped."""
    out = []
    for code, pg in games.groupby('player_id', sort=True):
        if code not in players:
            continue
        api_rows = {}
        for s in players[code].get('seasons') or []:
            if s.get('source') != 'box':
                api_rows.setdefault(s['season_code'], []).append(s)
        for season, sg in pg.groupby('season', sort=True):
            season_code = f'E{int(season)}'
            rows = api_rows.get(season_code)
            if not rows or len(rows) != 1:
                continue
            box = box_season_row(sg, int(season), {})
            api = rows[0]
            for field in ('gp', 'ppg', 'rpg', 'apg'):
                a, b = box[field], api.get(field)
                if b is None:
                    continue
                diff = abs(a - b)
                if diff > (0 if field == 'gp' else tolerance + 1e-9):
                    out.append({'code': code, 'season_code': season_code, 'field': field,
                                'box': a, 'api': b, 'diff': round(diff, 2)})
    return out


def game_file(code, games, player_games=None):
    """Per-player file: {'code', 'cols', 'seasons': {'<S>': [[...], ...]}}, rows by date then gamecode.

    `player_games` may hold this player's rows already (callers doing many players group once)."""
    pg = games[games['player_id'] == code] if player_games is None else player_games
    g = pg.sort_values(['date', 'gamecode'], kind='stable')
    seasons = {}
    for season, sg in g.groupby('season', sort=True):
        seasons[str(int(season))] = [
            [_cell(c, row[_SRC[c]]) for c in GAME_COLS] for _, row in sg.iterrows()
        ]
    return {'code': code, 'cols': list(GAME_COLS), 'seasons': seasons}


def finder_season(season, sg):
    """Column-major finder file for one season: {'season', 'cols', 'data': [[...] per column]},
    rows ordered by date, gamecode, team, player code."""
    g = sg.sort_values(['date', 'gamecode', 'team', 'player_id'], kind='stable')
    data = []
    for c in FINDER_COLS:
        if c == 'p':
            data.append([str(v) for v in g['player_id']])
        elif c == 'sec':
            data.append([None if pd.isna(v) else int(round(float(v) * 60)) for v in g['minutes']])
        else:
            data.append([_cell(c, v) for v in g[_SRC[c]]])
    return {'season': int(season), 'cols': list(FINDER_COLS), 'data': data}
