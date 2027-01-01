"""Player-game table: one row per player per game from the official EuroLeague box score.

Normalizes the frames returned by ``BoxScoreData.get_players_boxscore_stats`` (or, through
``v2_box``, the league's v2 game stats) into the ``COLUMNS`` schema. The table is written to ``data_cache/player_games_{season}.csv``;
this module is pure normalization (no network, no file I/O).
"""
import os
import re
from datetime import datetime

import pandas as pd

from season_config import FIRST_SEASON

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


# Reviewed: (season, stray code) -> the person's code. The live feeds list these players under a second code in one to
# three games; the league's v2 game stats have the same games under the code given here, and the stray code belongs to
# nobody. Applied to every download (`game_rows`, `fix_codes`) and to the stored files. `tests/test_player_codes.py`
# finds new ones. After an addition: correct the stored files and rebuild that season.
CODE_FIXES = {
    (2007, 'MAD991'): 'KSF',        # Pablo Aguilar, Real Madrid, game 9
    (2007, '1'): '000668',          # Mustafa Shakur, Prokom, game 40
    (2008, 'A1'): 'JDQ',            # Luksa Andric, Cibona, game 3
    (2008, 'TGY'): 'THY',           # Strahinja Milosevic, Partizan, game 12
    (2015, '005983'): '005353',     # Omer Yurtseven, Fenerbahce, games 3 and 14
    (2022, '011974'): '010754',     # Lucas Mari, Valencia, games 162, 169 and 176
}


# Reviewed: (season, gamecode, code) -> (code, name) of the teammate who played that game. The live feeds note it under
# the wrong player of the club; the league's v2 game stats and its season statistics have the one given here. Applied like
# `CODE_FIXES`.
LINE_FIXES = {
    (2007, 219, 'TFS'): ('AOU', 'SHARP, DERRICK'),          # Maccabi - Barcelona; Fizer was injured since February
    (2014, 110, '000134'): ('000738', 'KINSEY, TARENCE'),   # Nizhny Novgorod - Kazan; Dijon Thompson never played for them
}


# Reviewed: (season, gamecode, code) -> 'mm:ss' of a player with statistics but no playing time in the live box score,
# from the league's v2 game stats; None where those have no time either (the row's minutes stay empty). Everybody else
# without playing time did not play and gets no row.
NO_TIME = {
    (2007, 32, 'LGQ'): None,        # Jeremy Leloup, Le Mans: 1 assist
    (2007, 141, 'LKE'): '00:19',    # Mark Dickel, Brose: 2 points
    (2007, 163, 'AWI'): None,       # Roberts Stelmahers, Liege: 2 points, his only game that season
    (2007, 209, 'APH'): None,       # Fragiskos Alvertis, Panathinaikos: 2 points
    (2009, 74, 'LXL'): '14:10',     # Siim-Sander Vene, Zalgiris: 1 point, 4 rebounds
    (2010, 127, 'JUO'): '34:48',    # Vassilis Spanoulis, Olympiacos: 14 points, 4 assists
    (2011, 72, 'ALR'): '02:00',     # Aleksey Savrasenko, Kazan: 2 points
}


# Reviewed: codes of players who share their full name with another player (different birth dates): never merged by name.
NAMESAKES = {
    '012711',       # Marko Simonovic, born 1999 (Red Star 2023-24); LRU is the one born 1986
    'BEL',          # John Brown, born 1974; 010588 is the one born 1992
    'AFS',          # Patrick Baldwin, born 1972; 014728 is the one born 2002
    'JMJ',          # Petar Popovic; 007398 is the one born 1996
}


# Reviewed: a code the league uses for two clubs. code -> (last season of the club that gets a code of its own, that
# code). Applied to everything downloaded with a club code, so no reader has to know.
TEAM_FIXES = {
    'ULK': (2005, 'UKS'),       # Ulker, which closed in 2006; 'ULK' is Fenerbahce from 2006-07
}


# Reviewed: games given to a team without being played, with the score (home, away) they were given with. They have no
# box score: they count in the official standings only.
FORFEIT_SCORES = {
    (2001, 264): (2, 0),        # Maccabi - Ulker
    (2003, 200): (20, 0),       # Maccabi - Valencia
}
FORFEITS = set(FORFEIT_SCORES)


# Reviewed: (season, gamecode) -> why the players' points miss the final score. The game is kept and the official score
# counts; any other such game is refused.
SCORE_DIFFERENCES = {
    # a player with points but no playing time in the box score gets no row (`game_rows`); the league's season
    # statistics leave that line out too
    (2000, 132): 'Evans, David Scott (Ljubljana): 1 point, no playing time',
    (2003, 34): 'Llompart, Pedro (Valencia): 2 points, no playing time',
}


def fix_team(season, code):
    """A club code of the league with `TEAM_FIXES` applied; a code that needs no fix comes back unchanged."""
    fix = TEAM_FIXES.get(str(code).strip())
    return fix[1] if fix and season <= fix[0] else code


# clubs of the early seasons, of the SuproLeague and of FIBA's seasons that no official season row names, without the sponsor of one year (as in docs/constants.js)
CLUB_NAMES = {
    'AEK': 'AEK Athens', 'COL': 'Cologne', 'DYN': 'Dynamo Moscow', 'EST': 'Estudiantes', 'FOR': 'Fortitudo Bologna',
    'FRA': 'Skyliners Frankfurt', 'JER': 'Hapoel Jerusalem', 'LON': 'London Towers', 'LUG': 'Lugano',
    'MES': 'Krka Novo Mesto', 'NAP': 'Napoli', 'OOS': 'Oostende', 'OVA': 'Ovarense', 'PAO': 'PAOK', 'PAU': 'Pau-Orthez',
    'PEM': 'Ural Great Perm', 'PER': 'Peristeri', 'PES': 'Pesaro', 'PET': 'St. Petersburg Lions', 'TRE': 'Treviso',
    'UKS': 'Ulker', 'VER': 'Verona', 'WRO': 'Slask Wroclaw', 'ZAD': 'Zadar',
    # in the SuproLeague only
    'IRA': 'Iraklis', 'LEV': 'Bayer Leverkusen', 'LUL': 'Plannja Lulea', 'RAA': 'Maccabi Raanana', 'SPL': 'Split',
    # in FIBA's seasons only (before 2000-01)
    'ANB': 'Antibes', 'ANT': 'Antwerp', 'BEN': 'Benfica', 'BUR': 'Tofas Bursa', 'CAS': 'Caserta', 'DHE': 'Den Helder',
    'FCP': 'Porto', 'GKI': 'Guildford Kings', 'KAL': 'Kalev Tallinn', 'LAS': 'Pivovarna Lasko', 'MAN': 'Manresa',
    'PBR': 'Paris Basket Racing', 'SAR': 'Avtodor Saratov', 'SEV': 'Caja San Fernando Sevilla', 'SMR': 'Samara',
    'TTK': 'Turk Telekom', 'VAR': 'Varese',
}


def unknown_starters(games):
    """Rows of a player-games frame for which whether the player started is not known (old box scores): in a team-game
    with fewer than five marked starters the unmarked rows, with more than five all of its rows, marked or not."""
    starter = games['starter'].fillna(False).astype(bool)      # not known at all in the SuproLeague
    starters = starter.groupby([games['season'], games['gamecode'], games['team']]).transform('sum')
    return (~starter & (starters < 5)) | (starters > 5)


def of_seasons(paths, seasons):
    """The paths named ``player_games_{S}.csv`` with S in `seasons`, order kept. The folder also holds seasons with box
    scores only, so whoever globs it says which seasons it wants."""
    named = ((path, re.fullmatch(r'player_games_(\d{4})\.csv', os.path.basename(path))) for path in paths)
    return [path for path, m in named if m and int(m[1]) in seasons]


def fix_code(season, value, prefix='P'):
    """A player code of the live feeds with `CODE_FIXES` applied. `prefix` = what the feed puts before the code (play-by-
    play and shots: 'P'; '' for bare codes). A code that needs no fix comes back unchanged."""
    if value is None or pd.isna(value):
        return value
    code = CODE_FIXES.get((int(season), normalize_player_id(value)))
    return value if code is None else prefix + code


def fix_codes(df, season, column):
    """`df` (play-by-play or shots of one season) with `CODE_FIXES` applied to `column`, and `LINE_FIXES` to it and the
    player's name."""
    if df is None or df.empty or column not in df.columns:
        return df
    out = df.assign(**{column: df[column].map(lambda v: fix_code(season, v))})
    for (s, gamecode, old), (new, name) in LINE_FIXES.items():
        if s == int(season) and 'Gamecode' in out.columns:
            rows = (pd.to_numeric(out['Gamecode'], errors='coerce') == gamecode) & (out[column].astype(str).str.strip() == f'P{old}')
            if rows.any():
                out.loc[rows, [column, 'PLAYER']] = [f'P{new}', name]
    return out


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


def v2_box(payload, check=True):
    """The league's v2 game stats payload as a live box-score frame, for `game_rows`; None unless both teams have
    points and their players' points add up to the team total (the feed is blank or half filled otherwise).
    check=False accepts players whose points miss the total (`SCORE_DIFFERENCES`)."""
    rows = []
    for side, home in (('local', 1), ('road', 0)):
        data = (payload or {}).get(side) or {}
        players = data.get('players') or []
        total = (data.get('total') or {}).get('points') or 0
        if not total or not players or (check and sum(p['stats']['points'] for p in players) != total):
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
        rows.append({'Home': home, 'Team': team, 'Player_ID': 'Total',
                     **{src: data['total'].get(src[0].lower() + src[1:]) for src in STAT_COLUMNS.values()}})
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


def game_rows(box, season, gamecode, context, fixes=True, no_time=None):
    """One row per player who played (minutes > 0, or a line of `NO_TIME`), columns exactly ``COLUMNS``.
    fixes=False leaves out `NO_TIME` and `LINE_FIXES`, which name games of the EuroLeague: another competition has the
    same season and game numbers. `CODE_FIXES` applies to both: it joins two codes of one person. `no_time` is another
    competition's own table in the shape of `NO_TIME`, used in its place."""
    no_time_lines, line_fixes = (NO_TIME, LINE_FIXES) if fixes else ({}, {})
    if no_time is not None:
        no_time_lines = no_time
    context = context or {}
    ids = box['Player_ID'].astype(str).str.strip()
    totals = box[ids == 'Total']
    team_pts = {int(r['Home']): pd.to_numeric(r['Points'], errors='coerce') for _, r in totals.iterrows()}
    team_code = {int(r['Home']): r['Team'] for _, r in totals.iterrows()}

    players = box[~ids.isin(['Team', 'Total'])].copy()
    players['minutes'] = players['Minutes'].map(parse_minutes)
    lines = [(int(season), int(gamecode), normalize_player_id(v)) for v in players['Player_ID']]
    untimed = pd.Series([line in no_time_lines for line in lines], index=players.index, dtype=bool) & players['minutes'].isna()
    given = pd.Series([parse_minutes(no_time_lines.get(line)) for line in lines], index=players.index, dtype=float)
    players['minutes'] = players['minutes'].astype(float).fillna(given)
    owners = pd.Series([line_fixes.get(line) for line in lines], index=players.index, dtype=object)
    for i in owners.dropna().index:
        players.loc[i, ['Player_ID', 'Player']] = owners[i]
    players = players[players['minutes'].notna() | untimed]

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
    out['player_id'] = [fix_code(season, normalize_player_id(v), prefix='') for v in players['Player_ID']]
    out['player_name'] = players['Player']
    out['starter'] = players['IsStarter'] == 1
    out['minutes'] = players['minutes']
    for col, src in STAT_COLUMNS.items():
        out[col] = pd.to_numeric(players[src], errors='coerce').fillna(0).astype(int)
    # before play-by-play the box scores give 0 for everybody: missing, not zero
    plus_minus = pd.to_numeric(players['Plusminus'], errors='coerce').round() if season >= FIRST_SEASON else None
    out['plus_minus'] = pd.array([None] * len(out) if plus_minus is None else plus_minus, dtype='Int64')
    return out[COLUMNS].reset_index(drop=True)
