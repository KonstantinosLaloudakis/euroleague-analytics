"""Player-game table: one row per player per game from the official EuroLeague box score.

Normalizes the frames returned by ``BoxScoreData.get_players_boxscore_stats`` (or, through
``v2_box``, the league's v2 game stats) into the ``COLUMNS`` schema. The table is written to ``data_cache/player_games_{season}.csv``;
this module is pure normalization (no network, no file I/O).
"""
from datetime import datetime

import pandas as pd

COLUMNS = ['season', 'gamecode', 'date', 'phase', 'round', 'team', 'opp', 'home', 'won', 'team_pts', 'opp_pts',
           'player_id', 'player_name', 'starter', 'minutes', 'pts', 'fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta',
           'oreb', 'dreb', 'reb', 'ast', 'stl', 'tov', 'blk', 'blk_against', 'pf', 'fd', 'pir', 'plus_minus']

# Readers of the table must use these dtypes: ids keep leading zeros ('003367') and nullable
# integer columns survive NaN without turning into floats on the next write.
DTYPES = {'player_id': str, 'date': str, 'phase': str, 'round': 'Int64', 'team_pts': 'Int64',
          'opp_pts': 'Int64', 'plus_minus': 'Int64'}

# output column -> box-score column
STAT_COLUMNS = {
    'pts': 'Points', 'fg2m': 'FieldGoalsMade2', 'fg2a': 'FieldGoalsAttempted2', 'fg3m': 'FieldGoalsMade3',
    'fg3a': 'FieldGoalsAttempted3', 'ftm': 'FreeThrowsMade', 'fta': 'FreeThrowsAttempted',
    'oreb': 'OffensiveRebounds', 'dreb': 'DefensiveRebounds', 'reb': 'TotalRebounds', 'ast': 'Assistances',
    'stl': 'Steals', 'tov': 'Turnovers', 'blk': 'BlocksFavour', 'blk_against': 'BlocksAgainst',
    'pf': 'FoulsCommited', 'fd': 'FoulsReceived', 'pir': 'Valuation',
}


def parse_minutes(value):
    """'32:03' -> 32.05 decimal minutes; None for DNP, blank, NaN or 00:00."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    if ':' not in text:
        return None
    try:
        mins, secs = text.split(':')
        total = int(mins) + int(secs) / 60
    except ValueError:
        return None
    return round(total, 2) if total > 0 else None


def normalize_player_id(value):
    """Strip whitespace and one leading 'P' ('PBFY' -> 'BFY'); other IDs are unchanged."""
    text = str(value).strip()
    return text[1:] if text.startswith('P') else text


def v2_box(payload):
    """The league's v2 game stats payload as a live box-score frame, for `game_rows`; None unless both teams have
    points and their players' points add up to the team total (the feed is blank or half filled otherwise)."""
    rows = []
    for side, home in (('local', 1), ('road', 0)):
        data = (payload or {}).get(side) or {}
        players = data.get('players') or []
        total = (data.get('total') or {}).get('points') or 0
        if not total or sum(p['stats']['points'] for p in players) != total:
            return None
        team = players[0]['player']['club']['code']
        for p in players:
            person, stats = p['player']['person'], p['stats']
            mins, secs = divmod(int(stats['timePlayed']), 60)
            row = {'Home': home, 'Team': team, 'Player_ID': person['code'], 'Player': ' '.join(person['name'].split()),
                   'IsStarter': int(bool(stats['startFive'])), 'Minutes': f'{mins:02d}:{secs:02d}',
                   'Plusminus': stats['plusMinus']}
            row.update({src: stats[src[0].lower() + src[1:]] for src in STAT_COLUMNS.values()})
            rows.append(row)
        rows.append({'Home': home, 'Team': team, 'Player_ID': 'Total', 'Points': total})
    return pd.DataFrame(rows)


def schedule_context(schedule_rows):
    """gamecode -> {'date', 'phase', 'round'} from schedule_{S}.json rows."""
    context = {}
    for row in schedule_rows:
        try:
            gamecode = int(str(row['gamecode']).split('_')[-1])
            context[gamecode] = {
                'date': datetime.strptime(row['date'], '%b %d, %Y').strftime('%Y-%m-%d'),
                'phase': row['round'],
                'round': int(row['gameday']),
            }
        except (KeyError, ValueError, TypeError):
            continue  # one malformed row must not abort the season; its game gets empty context
    return context


def game_rows(box, season, gamecode, context):
    """One row per player who played (minutes > 0), columns exactly ``COLUMNS``."""
    context = context or {}
    ids = box['Player_ID'].astype(str).str.strip()
    totals = box[ids == 'Total']
    team_pts = {int(r['Home']): pd.to_numeric(r['Points'], errors='coerce') for _, r in totals.iterrows()}
    team_code = {int(r['Home']): r['Team'] for _, r in totals.iterrows()}

    players = box[~ids.isin(['Team', 'Total'])].copy()
    players['minutes'] = players['Minutes'].map(parse_minutes)
    players = players[players['minutes'].notna()]

    home = players['Home'].astype(int)
    out = pd.DataFrame(index=players.index)
    out['season'] = season
    out['gamecode'] = gamecode
    out['date'] = context.get('date')
    out['phase'] = context.get('phase')
    out['round'] = pd.array([context.get('round')] * len(out), dtype='Int64')
    out['team'] = players['Team']
    out['opp'] = (1 - home).map(team_code)
    out['home'] = home == 1
    out['team_pts'] = pd.array(home.map(team_pts), dtype='Int64')
    out['opp_pts'] = pd.array((1 - home).map(team_pts), dtype='Int64')
    out['won'] = out['team_pts'] > out['opp_pts']
    out['player_id'] = players['Player_ID'].map(normalize_player_id)
    out['player_name'] = players['Player']
    out['starter'] = players['IsStarter'] == 1
    out['minutes'] = players['minutes']
    for col, src in STAT_COLUMNS.items():
        out[col] = pd.to_numeric(players[src], errors='coerce').fillna(0).astype(int)
    out['plus_minus'] = pd.array(pd.to_numeric(players['Plusminus'], errors='coerce').round(), dtype='Int64')
    return out[COLUMNS].reset_index(drop=True)
