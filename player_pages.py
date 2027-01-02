"""Pure builders for career-page game logs: box-score season rows, alias detection, gap fill, game files,
and the Records page's top-25 lists."""
import copy
import math
import re

import pandas as pd

import clubs
import coach_pages
import fiba_seasons
import suproleague
from fetch_player_career_stats import (
    build_name_index, career_summary, career_value, games_with, normalize_name, season_count, season_label, since_first_season,
)
from player_games import NAMESAKES
from season_config import FIBA_SEASONS, FIRST_SEASON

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

# season-row key of a per-game average -> (player_games column, decimals)
_AVERAGES = {'ppg': ('pts', 1), 'rpg': ('reb', 1), 'oreb': ('oreb', 1), 'dreb': ('dreb', 1), 'apg': ('ast', 1),
             'spg': ('stl', 1), 'bpg': ('blk', 1), 'tpg': ('tov', 1), 'pir': ('pir', 1), 'fg2_made': ('fg2m', 2),
             'fg2_att': ('fg2a', 2), 'fg3_made': ('fg3m', 2), 'fg3_att': ('fg3a', 2), 'ft_made': ('ftm', 2),
             'ft_att': ('fta', 2)}

# Game Finder season files: one list per column; 'p' is the player code, 'sec' is minutes in whole seconds
FINDER_COLS = ['p', 'gc', 'date', 'ph', 'rd', 'team', 'opp', 'home', 'won', 'tp', 'op', 'st', 'sec', 'pts',
               'fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta', 'oreb', 'dreb', 'reb', 'ast', 'stl', 'tov',
               'blk', 'pf', 'pir', 'pm']

# Game Finder team files: one row per team per game, the official score and the players' box scores added up
FINDER_TEAM_COLS = ['gc', 'date', 'ph', 'rd', 'team', 'opp', 'home', 'won', 'tp', 'op', 'ot', 'fg2m', 'fg2a',
                    'fg3m', 'fg3a', 'ftm', 'fta', 'oreb', 'dreb', 'reb', 'ast', 'stl', 'tov', 'blk', 'pf', 'pir']
_TEAM_FIRST = ['date', 'ph', 'rd', 'opp', 'home', 'won', 'tp', 'op']
_TEAM_SUMS = FINDER_TEAM_COLS[FINDER_TEAM_COLS.index('fg2m'):]


def _pct(made, att):
    return round(made / att * 100, 1) if att > 0 else None


def season_totals(games):
    """The sums behind the averages, by the key of the average; without those no game has."""
    sums = {key: games[col].sum(min_count=1) for key, (col, _) in _AVERAGES.items()}
    return {key: int(v) for key, v in sums.items() if pd.notna(v)}


def games_missing(games):
    """A season row's `have`: by the key of the average, the games with the figure, for each figure that misses some of
    `games` but not all."""
    counts = {key: int(games[col].count()) for key, (col, _) in _AVERAGES.items()}
    return {key: n for key, n in counts.items() if 0 < n < len(games)}


def box_season_row(games, season, team_names, comp=None):
    """One player's games in one season and competition -> season row shaped like an API row, with source 'box' and
    `comp` when given. An average uses the games that have the figure; with none it is None. `tot` = `season_totals`:
    career figures add those up, not the rounded averages. `have` = `games_missing`: a career average is divided by the
    games it counts."""
    g = games.sort_values(['date', 'gamecode'], kind='stable')
    gp = len(g)
    codes = list(dict.fromkeys(g['team']))
    code = f'E{season}'

    counts = {key: int(g[col].count()) for key, (col, _) in _AVERAGES.items()}

    def avg(key):
        col, nd = _AVERAGES[key]
        return round(float(g[col].sum()) / counts[key], nd) if counts[key] else None

    have = games_missing(g)
    tot = season_totals(g)
    sums = {c: float(g[c].sum()) for c in ('fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta')}
    return {
        'season': season_label(code),
        'season_code': code,
        'team_code': ';'.join(codes),
        'team_name': ' / '.join(team_names.get(c, c) for c in codes),
        'gp': gp,
        'ppg': avg('ppg'), 'rpg': avg('rpg'), 'oreb': avg('oreb'), 'dreb': avg('dreb'),
        'apg': avg('apg'), 'spg': avg('spg'), 'bpg': avg('bpg'), 'tpg': avg('tpg'),
        'fg2_pct': _pct(sums['fg2m'], sums['fg2a']),
        'fg3_pct': _pct(sums['fg3m'], sums['fg3a']),
        'ft_pct': _pct(sums['ftm'], sums['fta']),
        'pir': avg('pir'),
        **{key: avg(key) for key in ('fg2_made', 'fg2_att', 'fg3_made', 'fg3_att', 'ft_made', 'ft_att')},
        'source': 'box',
        **({'have': have} if have else {}),
        **({'tot': tot} if tot else {}),
        **({'comp': comp} if comp else {}),
    }


def find_aliases(box_codes_names, career_players):
    """Box code -> career code, for box codes absent from career data whose normalized name matches
    exactly one career player. Ambiguous (colliding) names and reviewed `NAMESAKES` are not aliased."""
    index, collisions = build_name_index(career_players)
    aliases = {}
    for code, name in box_codes_names.items():
        if code in career_players or code in NAMESAKES:
            continue
        key = normalize_name(name)
        if key in collisions:
            continue
        target = index.get(key)
        if target is not None:
            aliases[code] = target
    return aliases


def protect_later_names(name_to_code, players, games):
    """The name index, where a name the box scores carry since FIRST_SEASON never leads to a career that ended before it:
    the feeds can spell a later player unlike the career file does. A name that is missing or held by such a career goes
    to the later code, and is left out when several later codes share it."""
    early = players.keys() - since_first_season(players).keys()
    later = games[games['season'] >= FIRST_SEASON]
    codes = {}
    for name, code in zip(later['player_name'], later['player_id']):
        codes.setdefault(normalize_name(name), set()).add(code)
    index = dict(name_to_code)
    for name, found in codes.items():
        if name not in index or index[name] in early:
            if len(found) == 1:
                index[name] = next(iter(found))
            else:
                index.pop(name, None)
    return index


def add_codes(name_to_code, players):
    """The name index with a '#CODE' entry for each career no name leads to (a retired namesake). The site links a code only
    when it is a value of the index; no name starts with '#'."""
    named = set(name_to_code.values())
    return {**name_to_code, **{f'#{code}': code for code in players if code not in named}}


def fill_gaps(career_players, games, team_names_by_season, comp=None):
    """Add (player, season) pairs present in the box scores but absent from career data, and give the rows that are
    there the exact totals of their games (`tot`), where a figure misses in some of them `have`, and where the row
    counts another number of games than the box scores their number (`tot_gp`); their GP, averages and percentages stay
    the league's.

    comp: `games` are the second competition's; its rows carry `comp`, stand beside the league's row of the same season
    and come first of the two.

    Returns (new players dict, report list of {'code', 'season'}). The input is not mutated;
    career is recomputed only for touched players."""
    players = copy.deepcopy(career_players)
    report = []
    for code, pg in games.groupby('player_id', sort=True):
        existing = {s['season_code']: s for s in players[code]['seasons'] if s.get('comp') == comp} \
            if code in players else {}
        touched = False
        for season, sg in pg.groupby('season', sort=True):
            season_code = f'E{int(season)}'
            if season_code in existing:
                row = existing[season_code]
                row['tot'] = season_totals(sg)
                row.pop('have', None)       # a league row stays from one build to the next
                if have := games_missing(sg):
                    row['have'] = have
                row.pop('tot_gp', None)
                if len(sg) != row['gp']:
                    row['tot_gp'] = len(sg)
                touched = True
                continue
            if code not in players:
                last = pg.sort_values(['date', 'gamecode'], kind='stable').iloc[-1]
                players[code] = {'name': str(last['player_name']), 'image': None, 'position': '',
                                 'nationality': '', 'seasons': [], 'career': {}}
            row = box_season_row(sg, int(season), team_names_by_season.get(int(season), {}), comp)
            players[code]['seasons'].insert(0 if comp else len(players[code]['seasons']), row)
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


def finder_team_season(season, sg, totals=None):
    """Column-major team file for one season's player rows, without annulled games: {'season', 'cols', 'data'},
    rows ordered by date, gamecode, home team first. The box score is the official team total in `totals`
    (`team_totals.load`); a team game it lacks, or has with another score, adds up the players.

    The rows of the SuproLeague and of FIBA's seasons (both with the column `ot`; FIBA's with the rows of games without
    any player) have no official totals: a figure none of the players has is empty, so is a sum of
    `coach_pages.WHOLE_LINES` that lacks one player's line and every figure of a club in
    `suproleague.NO_TEAM_FIGURES` or `fiba_seasons.INCOMPLETE`, and overtime is `ot` (some minutes are wrong)."""
    g = clubs.counted(sg)
    tg = g.groupby(['gamecode', 'team'], as_index=False).agg(
        **{c: (_SRC[c], 'first') for c in _TEAM_FIRST},
        **{c: (_SRC[c], 'sum') for c in _TEAM_SUMS}, minutes=('minutes', 'sum'))
    if totals:
        for i, gc, team, pts in tg[['gamecode', 'team', 'tp']].itertuples():
            official = totals.get(int(gc), {}).get(team)
            if official and pd.notna(pts) and official['pts'] == pts:
                tg.loc[i, _TEAM_SUMS] = [official[_SRC[c]] for c in _TEAM_SUMS]
    other = tg[['gamecode', 'team', 'minutes']].rename(columns={'team': 'opp', 'minutes': 'o_minutes'})
    tg = tg.merge(other, on=['gamecode', 'opp'], how='left').rename(columns={'gamecode': 'gc'})
    tg['ot'] = coach_pages.overtimes(tg['minutes'], tg['o_minutes'])
    nineties = season in FIBA_SEASONS
    gaps = g if nineties else g[suproleague.supro_rows(g)]
    if len(gaps):
        short = {club for year, club in fiba_seasons.INCOMPLETE if year == season} if nineties \
            else suproleague.NO_TEAM_FIGURES
        by = gaps.groupby(['gamecode', 'team'])
        sums = by[[_SRC[c] for c in _TEAM_SUMS]].sum(min_count=1)
        whole = [_SRC[c] for c in _TEAM_SUMS if c in coach_pages.WHOLE_LINES]
        sums[whole] = sums[whole].where(by[whole].count().eq(by.size(), axis=0))
        sums = sums.astype(object)
        sums.loc[sums.index.get_level_values('team').isin(short)] = None
        at = tg['gc'] > (0 if nineties else suproleague.AFTER)
        keys = pd.MultiIndex.from_frame(tg.loc[at, ['gc', 'team']])
        tg[_TEAM_SUMS] = tg[_TEAM_SUMS].astype(object)
        tg.loc[at, _TEAM_SUMS] = sums.loc[keys].to_numpy()
        tg.loc[at, 'ot'] = by['ot'].first().loc[keys].to_numpy()
    tg = tg.sort_values(['date', 'gc', 'home'], ascending=[True, True, False], kind='stable')
    return {'season': int(season), 'cols': list(FINDER_TEAM_COLS),
            'data': [[_cell(c, v) for v in tg[c]] for c in FINDER_TEAM_COLS]}


# ── All-Time Records (records.html) ───────────────────────────────────────────
RECORDS_TOP = 25
RECORDS_MIN_SEASON_GP = 15
RECORDS_MIN_GP_OPTIONS = (0, 50, 100, 200)
# category -> (career-total key, career-average key, season key); totals are rounded, except PIR.
RECORDS_CATEGORIES = {
    'scoring':    ('total_pts', 'ppg', 'ppg'),
    'playmaking': ('total_ast', 'apg', 'apg'),
    'rebounding': ('total_reb', 'rpg', 'rpg'),
    'defense':    ('total_stl', 'spg', 'spg'),
    'efficiency': ('pir', 'fg2_pct', 'pir'),
}
_PER_GAME = {'ppg', 'apg', 'rpg', 'spg', 'pir'}     # averages a game may lack; a percentage has its own attempts


def _js_round(x):
    """Math.round: halves round up (Python's round() rounds halves to even)."""
    return int(math.floor(x + 0.5))


def _js_key_order(players):
    """Codes in the order JavaScript iterates the parsed object: integer-like keys first, ascending."""
    ints = sorted((k for k in players if re.fullmatch(r'0|[1-9][0-9]*', k)), key=int)
    return ints + [k for k in players if k not in set(ints)]


def records_rankings(players):
    """Top-25 lists for the Records page, precomputed for each career-minimum option so the page
    needs no per-player data. Same rules and tie order as the browser code it replaces:
    career lists for players with career GP >= the minimum, season lists for seasons with GP >= 15,
    each sorted by value (descending, stable). A career list of an average or a percentage is sorted by the unrounded
    figure (`career_value`), so that players who show the same value stand in their true order.

    A per-game average counts only the games that have the figure, for the minimum too; where that is fewer than the
    career's or the season's games (the SuproLeague and FIBA's seasons miss some), its row holds them in place of the
    season's games, or as a third value of a career row."""
    order = _js_key_order(players)
    top = lambda rows, value=1: sorted(rows, key=lambda r: -r[value])[:RECORDS_TOP]

    career, used = {}, set()
    for min_gp in RECORDS_MIN_GP_OPTIONS:
        lists = {}
        for cat, (total_key, avg_key, _) in RECORDS_CATEGORIES.items():
            tot, avg = [], []           # (what to sort by, row)
            for code in order:
                c = players[code].get('career') or {}
                gp = c.get('gp') or 0
                seasons = players[code].get('seasons') or []

                def row(key, value, counts):        # [code, value] and the games that count, where not all do
                    have = gp - sum((s['gp'] or 0) - games_with(s, key) for s in seasons) if counts else gp
                    return (have, [code, value, *([have] if have != gp else [])])

                def exact(key):             # the unrounded figure behind the shown one
                    value = career_value(seasons, key)
                    return c[key] if value is None else value

                if c.get(total_key) is not None:
                    v = c[total_key]
                    have, found = row(total_key, v if total_key == 'pir' else _js_round(v), total_key == 'pir')
                    if have >= min_gp:
                        tot.append((exact(total_key) if total_key == 'pir' else found[1], found))
                if c.get(avg_key) is not None:
                    have, found = row(avg_key, c[avg_key], avg_key in _PER_GAME)
                    if have >= min_gp:
                        avg.append((exact(avg_key), found))
            lists[cat] = {name: [row for _, row in top(rows, 0)] for name, rows in (('career', tot), ('avg', avg))}
            used.update(r[0] for r in lists[cat]['career'] + lists[cat]['avg'])
        career[str(min_gp)] = lists

    season = {}
    for cat, (_, _, key) in RECORDS_CATEGORIES.items():
        rows = []
        for code in order:
            for s in players[code].get('seasons') or []:
                if not s.get('gp') or games_with(s, key) < RECORDS_MIN_SEASON_GP:
                    continue
                rows.append([code, s['season'], s.get('team_code'), s.get('team_name'), games_with(s, key), s[key],
                             *([s['comp']] if s.get('comp') else [])])
        season[cat] = top(rows, 5)
        used.update(r[0] for r in season[cat])

    first = min((s['season'] for p in players.values() for s in p.get('seasons') or []), default=None)

    supro = [code for code in order if code in used
             and any(s.get('comp') == suproleague.COMP for s in players[code].get('seasons') or [])]

    return {
        **({'suproleague': supro} if supro else {}),
        'first_season': None if first is None else int(first[:4]),
        'top': RECORDS_TOP, 'min_season_gp': RECORDS_MIN_SEASON_GP,
        'min_gp_options': list(RECORDS_MIN_GP_OPTIONS),
        'players': {code: [players[code]['name'], season_count(players[code].get('seasons') or []),
                           (players[code].get('career') or {}).get('gp') or 0]
                    for code in order if code in used},
        'career': career, 'season': season,
    }
