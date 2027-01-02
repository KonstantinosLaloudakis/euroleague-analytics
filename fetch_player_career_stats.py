import json
import os
import sys
import unicodedata
import pandas as pd
from euroleague_api.player_stats import PlayerStats
from season_config import ALL_SEASONS, CURRENT_SEASON, FIRST_SEASON

OUT_FULL  = os.path.join('docs', 'data', 'current', 'player_career_stats.json')
OUT_INDEX = os.path.join('docs', 'data', 'current', 'player_index.json')
OUT_SEARCH = os.path.join('docs', 'data', 'current', 'search_index.json')

SEASONS = ALL_SEASONS


def season_label(code):
    """'E2024' -> '2024-25'"""
    year = int(code[1:])
    return f"{year}-{str(year + 1)[-2:]}"


def normalize_name(name):
    """Uppercase + strip diacritics for robust name→code lookup across API endpoints."""
    nfkd = unicodedata.normalize('NFD', name.upper())
    return ''.join(c for c in nfkd if not unicodedata.combining(c))


def pct_to_float(val):
    """Convert '52.1%' -> 52.1, or pass through if already numeric."""
    if val is None:
        return None
    if isinstance(val, str):
        s = val.strip('%')
        try:
            return float(s)
        except ValueError:
            return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


# Per-game display stats (rounded to 1 decimal for display)
STAT_COLS = ['gp', 'ppg', 'rpg', 'oreb', 'dreb', 'apg',
             'spg', 'bpg', 'tpg', 'fg2_pct', 'fg3_pct', 'ft_pct', 'pir']
# Made/attempted stored per season for attempt-weighted career % computation
MADE_ATT_COLS = ['fg2_made', 'fg2_att', 'fg3_made', 'fg3_att', 'ft_made', 'ft_att']


def games_with(season, key):
    """The games of a season row that have the per-game figure `key`, of the row's GP: 0 without the figure, else the
    row's `have[key]` where it misses some games, else all of them. `have` counts box-score games; on a row with `tot_gp`
    (another number of those than GP) as many of the GP are taken to miss the figure."""
    if season.get(key) is None:
        return 0
    gp = season['gp'] or 0
    have = (season.get('have') or {}).get(key)
    if have is None:
        return gp
    return max(gp - (season['tot_gp'] - have), 0) if 'tot_gp' in season else have


def _season_sum(season, key):
    """The sum behind a season row's average `key`. `tot` of a row has the exact sum (`player_pages.season_totals`); a
    row without it (before build_player_pages.py has run, or no box scores) only its average."""
    if key in season.get('tot', {}):
        return season['tot'][key]
    return (season.get(key) or 0) * games_with(season, key)


def _games_summed(season, key):
    """The games `_season_sum` covers: with `tot`, the box-score games behind it (`have[key]`, else `tot_gp`, else GP),
    which need not be the league's GP; without, `games_with`."""
    if key in season.get('tot', {}):
        return (season.get('have') or {}).get(key, season.get('tot_gp', season['gp'] or 0))
    return games_with(season, key)


# career percentage -> the keys of its makes and attempts
_PCT_SUMS = {'fg2_pct': ('fg2_made', 'fg2_att'), 'fg3_pct': ('fg3_made', 'fg3_att'), 'ft_pct': ('ft_made', 'ft_att')}


def career_value(seasons, key):
    """The unrounded career figure `key` of the season rows, None without one: a percentage is all makes over all
    attempts x 100, an average the sum divided by the games it covers (`_games_summed`). `career_summary` rounds it;
    the Records lists are ranked by it."""
    played = [s for s in seasons if s.get('gp')]
    if key in _PCT_SUMS:
        made, att = (sum(_season_sum(s, k) for s in played) for k in _PCT_SUMS[key])
        return made / att * 100 if att > 0 else None
    have = [s for s in played if s.get(key) is not None]
    return sum(_season_sum(s, key) for s in have) / sum(_games_summed(s, key) for s in have) if have else None


def _total(seasons, key):
    """The sum behind the averages `key`; None where no season with games has the figure."""
    played = [s for s in seasons if s['gp']]
    if played and all(s[key] is None for s in played):
        return None
    return round(sum(_season_sum(s, key) for s in seasons), 1)


def career_summary(seasons):
    """Career block from season rows: GP total, raw totals, averages (the sum over the games that have the figure divided
    by them), attempt-weighted %."""
    total_gp = sum(s['gp'] for s in seasons if s['gp'])

    career = {'gp': total_gp,
              'total_pts': _total(seasons, 'ppg'),
              'total_ast': _total(seasons, 'apg'),
              'total_reb': _total(seasons, 'rpg'),
              'total_stl': _total(seasons, 'spg')}

    for c in [c for c in STAT_COLS if c != 'gp' and c not in _PCT_SUMS] + list(_PCT_SUMS):
        value = career_value(seasons, c)
        career[c] = None if value is None else round(value, 1)
    return career


def _last_season(p):
    """The last season of a career; one without season rows counts as FIRST_SEASON."""
    return max((int(s['season_code'][1:]) for s in p.get('seasons') or []), default=FIRST_SEASON)


def since_first_season(players):
    """The careers that reach FIRST_SEASON or later: the only ones a feed of those seasons can mean."""
    return {code: p for code, p in players.items() if _last_season(p) >= FIRST_SEASON}


def build_name_index(players):
    """normalized name -> code and the set of colliding names. On a collision the later listed player wins, but one whose
    career ended before FIRST_SEASON never takes the name from a later career, and of two such the later career wins."""
    name_to_code = {}
    collisions = set()
    ranks = {}
    for code, p in players.items():
        key = normalize_name(p['name'])
        rank = min(_last_season(p), FIRST_SEASON)       # every career from FIRST_SEASON on ranks the same
        if key in name_to_code and name_to_code[key] != code:
            collisions.add(key)
            if rank < ranks[key]:
                continue
        name_to_code[key] = code
        ranks[key] = rank
    return name_to_code, collisions


def season_count(seasons):
    """Seasons of a career: a season played in both of its competitions (rows without and with `comp`) is one."""
    plain = {s.get('season_code') for s in seasons if not s.get('comp')}
    return len(seasons) - sum(1 for s in seasons if s.get('comp') and s.get('season_code') in plain)


def build_search_index(players, schedule_rows, season):
    """Compact player/team list for the nav search box (docs/data/current/search_index.json)."""
    entries = []
    for code, p in players.items():
        seasons = p.get('seasons') or []
        if not seasons:
            continue
        years = [int(s['season_code'][1:]) for s in seasons]
        entries.append({
            'c': code,
            'n': p['name'],
            't': seasons[0]['team_code'].replace(';', '/'),
            'f': min(years),
            'l': max(years),
            's': season_count(seasons),
        })
    teams = {r['homecode']: r['hometeam'] for r in schedule_rows}
    return {
        'season': season,
        'players': entries,
        'teams': [{'c': c, 'n': n} for c, n in sorted(teams.items())],
    }


def write_search_index(players):
    schedule_path = f'schedule_{CURRENT_SEASON}.json'
    if os.path.exists(schedule_path):
        with open(schedule_path, encoding='utf-8') as f:
            schedule_rows = json.load(f)
    else:
        print(f"  Warning: {schedule_path} missing — search index will have no teams")
        schedule_rows = []
    idx = build_search_index(players, schedule_rows, CURRENT_SEASON)
    with open(OUT_SEARCH, 'w', encoding='utf-8') as f:
        json.dump(idx, f, ensure_ascii=False, separators=(',', ':'))
    print(f"Wrote {OUT_SEARCH} ({len(idx['players'])} players, {len(idx['teams'])} teams)")
    return idx


def fetch_career_stats():
    force = '--force' in sys.argv
    if os.path.exists(OUT_FULL) and not force:
        print("player_career_stats.json exists — use --force to re-fetch")
        return

    print(f"Fetching per-season player traditional stats ({SEASONS[0]}-{SEASONS[-1]})…")
    ps = PlayerStats()

    frames = []
    for season_year in SEASONS:
        season_code = f"E{season_year}"
        print(f"  Fetching {season_label(season_code)}…", end=' ', flush=True)
        try:
            df = ps.get_player_stats_single_season(
                'traditional', season_year, statistic_mode='PerGame'
            )
            df['seasonCode'] = season_code
            frames.append(df)
            print(f"{len(df)} players")
        except Exception as e:
            print(f"ERROR: {e}")

    if not frames:
        print("No data fetched — aborting.")
        return

    df = pd.concat(frames, ignore_index=True)
    print(f"Total rows: {len(df)}")

    col_map = {
        'player.code':              'player_code',
        'player.name':              'player_name',
        'player.imageUrl':          'image_url',
        'player.team.code':         'team_code',
        'player.team.name':         'team_name',
        'gamesPlayed':              'gp',
        'pir':                      'pir',
        'pointsScored':             'ppg',
        'totalRebounds':            'rpg',
        'offensiveRebounds':        'oreb',
        'defensiveRebounds':        'dreb',
        'assists':                  'apg',
        'steals':                   'spg',
        'blocks':                   'bpg',
        'turnovers':                'tpg',
        'twoPointersMade':          'fg2_made',
        'twoPointersAttempted':     'fg2_att',
        'threePointersMade':        'fg3_made',
        'threePointersAttempted':   'fg3_att',
        'freeThrowsMade':           'ft_made',
        'freeThrowsAttempted':      'ft_att',
        'twoPointersPercentage':    'fg2_pct_raw',
        'threePointersPercentage':  'fg3_pct_raw',
        'freeThrowsPercentage':     'ft_pct_raw',
    }
    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})

    for raw_col, final_col in [('fg2_pct_raw', 'fg2_pct'),
                                ('fg3_pct_raw', 'fg3_pct'),
                                ('ft_pct_raw',  'ft_pct')]:
        if raw_col in df.columns:
            df[final_col] = df[raw_col].apply(pct_to_float)
            df.drop(columns=[raw_col], inplace=True)

    stat_cols = STAT_COLS
    made_att_cols = MADE_ATT_COLS

    players_dict = {}
    index_list   = []
    for code, grp in df.groupby('player_code', sort=False):
        grp = grp.sort_values('seasonCode', ascending=False)
        row0 = grp.iloc[0]

        seasons = []
        for _, r in grp.iterrows():
            s = {
                'season':      season_label(r['seasonCode']),
                'season_code': r['seasonCode'],
                'team_code':   str(r.get('team_code', '')),
                'team_name':   str(r.get('team_name', '')),
            }
            for c in stat_cols:
                val = r.get(c)
                s[c] = round(float(val), 1) if pd.notna(val) else None
            for c in made_att_cols:
                val = r.get(c)
                s[c] = round(float(val), 2) if pd.notna(val) else None
            seasons.append(s)

        career = career_summary(seasons)

        name = str(row0.get('player_name', ''))
        raw_img = row0.get('image_url')
        image_url = str(raw_img) if raw_img and pd.notna(raw_img) else None
        players_dict[code] = {
            'name':        name,
            'image':       image_url,
            'position':    '',
            'nationality': '',
            'seasons':     seasons,
            'career':      career,
        }

        current_team = seasons[0]['team_code'] if seasons else ''
        index_list.append({
            'code':         code,
            'name':         name,
            'current_team': current_team,
            'seasons':      len(seasons),
        })

    name_to_code, name_collisions = build_name_index(players_dict)

    if name_collisions:
        print(f"  Warning: {len(name_collisions)} name collision(s) in index: {name_collisions}")

    out = {
        'index':   sorted(index_list, key=lambda x: x['name']),
        'players': players_dict,
    }

    os.makedirs(os.path.dirname(OUT_FULL), exist_ok=True)
    with open(OUT_FULL, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    print(f"Wrote {OUT_FULL} ({len(players_dict)} players)")

    with open(OUT_INDEX, 'w', encoding='utf-8') as f:
        json.dump(name_to_code, f, ensure_ascii=False, separators=(',', ':'))
    print(f"Wrote {OUT_INDEX} ({len(name_to_code)} entries)")

    write_search_index(players_dict)


if __name__ == '__main__':
    fetch_career_stats()
