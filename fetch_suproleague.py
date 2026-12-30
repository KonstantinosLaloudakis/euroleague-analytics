"""The SuproLeague of 2000-01 from FIBA's history pages into data_cache/suproleague/. By hand, once: never part of
refresh_all.py or CI.

    python fetch_suproleague.py --pages DIR      # reads saved pages, asks only for those not there, saves them
    python fetch_suproleague.py                  # asks for everything (one request every 1.5 seconds)

Reads the game list, the player list and every player's page (his game log). It writes games.json, player_games.csv and
people.json only when every check passes. FIBA's data goes into these files alone, never into the league's.
"""
import argparse
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request

import pandas as pd

import player_games
import suproleague
from fetch_birth_dates import FIXED
from season_config import BOX_SEASONS

BASE = 'https://www.fiba.basketball/en/history/112-fiba-mens-european-club-competitions-tier-1/'
EDITION = '2177'
PAUSE = 1.5             # seconds between requests

# FIBA's teamId -> our club code
CLUBS = {
    183778: 'PAN', 59862: 'CSK', 196019: 'SPL', 29793: 'UKS', 59969: 'BER', 237108: 'ASV', 37321: 'LIE',
    218875: 'WRO', 186665: 'SIE', 35111: 'RAA',
    59799: 'TEL', 24462: 'IST', 238867: 'PAR', 24515: 'IRA', 192056: 'PES', 236755: 'PAU', 259848: 'OOS',
    146939: 'MES', 24155: 'LEV', 259359: 'LUL',
}
# roundCode -> (our phase, what to add to FIBA's gameDay)
ROUNDS = {'QR': ('RS', 0), 'EFPO': ('PO', 18), 'QFPO': ('PO', 21), 'F4': ('FF', 24)}
# FIBA's game ids whose minutes are wrong (all players together far short of the game): stored empty
BROKEN_MINUTES = {3243, 3252, 3392}
# FIBA numbers of players whose game log is empty: left out until it is there
NO_LOG = {370860}       # Ronald Rowan, Siena

# Reviewed one by one: FIBA's number -> the code the player has on the site already. Everybody else is new.
KNOWN = {
    18829: 'ASG', 24282: 'AVV', 102354: 'AOS', 102371: 'BSL', 102563: 'ARC', 104677: 'AYW', 104884: 'AQV',
    105390: 'APO', 105424: 'AYC', 105567: 'AVG', 105571: 'APK', 106266: 'AQZ', 106717: 'AZB', 107309: 'AXX',
    107553: 'APG', 107750: 'AWK', 107840: 'BHV', 107942: 'AZJ', 108115: 'APH', 108206: 'BPV', 108289: 'AWJ',
    108292: 'APN', 108310: 'APM', 108314: 'AXG', 108461: 'CQY', 108516: 'AZI', 109061: 'AXU', 109120: 'BSK',
    109150: 'AUF', 109450: 'BEV', 109680: 'AYA', 109862: 'AYH', 110130: 'ARS', 110199: 'AYU', 110204: 'AYX',
    110239: 'AEV', 110259: 'TGI', 110261: 'KNI', 110272: 'AOX', 110630: 'AXF', 111149: 'ARA', 111371: 'AVE',
    111739: 'AYD', 111972: 'KFH', 112267: 'AWE', 112369: 'AVJ', 112459: 'BEW', 112476: 'AXZ', 112478: 'AVX',
    115794: 'AYZ', 116048: 'AWD', 116140: 'AXT', 116167: 'AVF', 116228: 'AQY', 116320: 'BCX', 116482: 'AYT',
    116924: 'AWP', 117032: 'AVK', 117951: 'BAG', 117980: 'AOT', 117983: 'AOU', 118000: 'BWC', 118029: 'DCC',
    118280: 'AYR', 118342: 'APD', 118345: 'CNK', 118396: 'AQM', 118520: 'BAF', 118521: 'ATF', 118558: 'API',
    118584: 'AQX', 119625: 'APL', 119853: 'APC', 120522: 'AZH', 120602: 'ATD', 121047: 'BDQ', 121052: 'ARR',
    121055: 'ARQ', 121147: 'ARO', 121223: 'BTS', 121467: 'AUG', 121468: 'AVC', 121470: 'AUL', 121471: 'BAU',
    121547: 'BBH', 121549: 'ASY', 121579: 'APB', 121590: 'BXE', 121740: 'BVQ', 121907: 'AUR', 121910: 'AUH',
    122088: 'ARU', 122091: 'ARV', 122332: 'APP', 122426: 'CUC', 123004: 'BWJ', 123579: 'CJW', 123850: '003530',
    124552: 'ARE', 124748: 'BVP', 124763: 'BEZ', 124871: 'APS', 125110: 'BUX', 125459: 'JJW', 125851: 'AWF',
    126285: 'AOY', 126286: 'JGM', 126432: 'CBV', 126557: 'AVH', 127027: 'AYS', 127153: 'CFN', 127299: 'ATJ',
    127368: 'AWM', 127518: 'AZK', 127598: 'JMM', 127772: 'AUN', 127827: 'BBI', 128715: 'AVD', 128977: 'COL',
    129338: 'ARB', 129348: 'BCS', 129396: 'BVE', 129488: 'CUS', 129927: 'AWO', 129970: 'LJM', 130259: 'ARN',
    130411: 'AOV', 130469: 'CJB', 130546: 'AUJ', 130548: 'BWT', 130727: 'AQO', 131020: 'ATC', 131709: 'CJA',
    131810: 'AVY', 132068: '000592', 132428: 'AVU', 133270: 'AZM', 133277: 'AZF', 133377: 'AWA', 133685: 'AWN',
    133690: 'AQF', 133766: 'JKO', 133783: 'AVI', 133870: 'DHI', 134359: 'ARD', 135880: 'ATH', 136315: 'LCB',
    136517: 'AOW', 136624: 'BZP', 136778: 'JHU', 242094: 'AVL',
    # Arthur Long, one game for Baskonia on 2003-02-06: we have no birth date for ours. BeBasket's profile of Art Long
    # lists that game with the same line (10 points, 5 of 6, away to Zalgiris); RealGM and Italian Wikipedia list both clubs.
    125890: 'BTZ',
}
# of those, the ones FIBA has born on another day than we do (our date stays, unless fetch_birth_dates.FIXED has it)
OTHER_BIRTH_DATE = {109061, 118342, 110261, 107750, 124763, 118396, 129927, 110239, 104677, 116140}
# of those, the ones FIBA writes so differently that name and birth date do not suggest them
OTHER_NAME = {108310, 119853, 130727, 121740, 128977}
# Reviewed: the same birth date and a common name word, or the same full name, and still two people (or not sure enough)
APART = {
    136601: 'BDI',      # Joseph Allen Stephens is not Jerome Allen
}
# new players whose name does not come out right from surname and first given name
NEW_NAMES = {125738: 'WALDMAN, ALAN'}       # 'H Alan'


def get(path, pages=None):
    """The HTML of one page: the saved file in `pages` if there is one, else from FIBA (and saved there)."""
    saved = pages and os.path.join(pages, re.sub(r'\W+', '_', path) + '.html')
    if saved and os.path.exists(saved):
        with open(saved, encoding='utf-8') as f:
            return f.read()
    time.sleep(PAUSE)
    print(f'asking for {path}', flush=True)
    with urllib.request.urlopen(urllib.request.Request(BASE + path, headers={'User-Agent': 'Mozilla/5.0'}),
                                timeout=40) as response:
        data = response.read()
    if saved:
        with open(saved, 'wb') as f:
            f.write(data)
    return data.decode('utf-8')


def unpack(html):
    """The text of the data a page carries in its scripts."""
    parts = []
    for part in html.split('self.__next_f.push([1,"')[1:]:
        end = part.find('"])</script>')
        if end >= 0:
            parts.append(json.loads(f'"{part[:end]}"'))
    return ''.join(parts)


def objects(text, start):
    """Every JSON object in `text` that begins with `start`."""
    decoder, found, i = json.JSONDecoder(), [], text.find(start)
    while i >= 0:
        try:
            found.append(decoder.raw_decode(text, i)[0])
        except ValueError:
            pass
        i = text.find(start, i + 1)
    return found


def read_pages(pages, edition=EDITION):
    """(games, players, logs) of one of FIBA's competitions, each by FIBA's id; a log is (its games, FIBA's season
    line)."""
    games = {g['gameId']: g for g in objects(unpack(get(f'{edition}/games', pages)), '{"gameId":') if 'teamA' in g}
    listed = unpack(get(f'{edition}/players', pages))
    players = {p['playerId']: p for p in objects(listed, '{"playerId":') if 'firstName' in p}
    slugs = {int(m[1]): m[0] for m in re.finditer(r'players/(\d+)-[^"\\ ]+', listed)}
    logs = {}
    for number in players:
        text = unpack(get(f'{edition}/{slugs[number]}', pages))
        key = '"playerGamesStats":'
        at = text.find(key)
        stats = json.JSONDecoder().raw_decode(text, at + len(key))[0] if at >= 0 else {}
        logs[number] = (stats.get('gameStatistics') or [], stats.get('accumulatedStatistics') or {})
    return games, players, logs


def check_logs(players, logs, no_log=NO_LOG):
    """Each log has as many games, and as many points, as FIBA's own season line for the player."""
    wrong = []
    for number, (log, season) in logs.items():
        if not log and number in no_log:
            continue
        have = len(log), sum(g['points'] or 0 for g in log)
        line = players[number]['gamesPlayed'], season.get('totalPoints')
        if have != line:
            wrong.append(f'{number} {players[number]["lastName"]}: log {have}, season line {line} (games, points)')
    if wrong:
        raise ValueError('logs that miss their season line:\n' + '\n'.join(wrong))


def plain(text):
    """Capitals without accents, as the league writes names."""
    text = text.translate(str.maketrans({'đ': 'dj', 'Đ': 'Dj', 'ı': 'i', 'ł': 'l', 'Ł': 'L', 'ø': 'o', 'ß': 'ss'}))
    return unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode().upper()


def words(name):
    return set(re.findall('[A-Z]+', plain(name)))


def known_people(cache_dir):
    """code -> (name in the latest box score, our birth date) of everybody in the league's files."""
    names = {}
    paths = [os.path.join(cache_dir, f) for f in sorted(os.listdir(cache_dir))]
    frames = [pd.read_csv(p, dtype=player_games.DTYPES, usecols=['date', 'gamecode', 'player_id', 'player_name'])
              for p in player_games.of_seasons(paths, BOX_SEASONS)]
    for row in pd.concat(frames).sort_values(['date', 'gamecode'], kind='stable').itertuples():
        names[row.player_id] = row.player_name
    with open(os.path.join(cache_dir, 'birth_dates.json'), encoding='utf-8') as f:
        born = json.load(f)
    return {code: (name, ((born.get(code) or {}).get('birthDate') or '')[:10]) for code, name in names.items()}


def build_people(players, logs, ours):
    """{our code: {fiba, name, born, known, why?}} and {FIBA number: our code}, for everybody with a game log."""
    people, codes, unreviewed = {}, {}, []
    for number, p in players.items():
        if not logs[number][0]:
            continue
        born = p['dateOfBirth']
        name = words(f"{p['firstName']} {p['lastName']}")
        code = KNOWN.get(number)
        if code is None:
            likely = [c for c, (n, b) in ours.items() if b == born and name & words(n) and c != APART.get(number)]
            if likely:
                unreviewed.append(f'{number} {p["firstName"]} {p["lastName"]} {born}: {likely}')
            code = f'F{number}'
            new = NEW_NAMES.get(number) or f"{plain(p['lastName'])}, {plain(p['firstName']).split()[0]}"
            people[code] = {'fiba': number, 'name': new, 'born': born, 'known': False}
        else:
            people[code] = {'fiba': number, 'name': ours[code][0], 'born': ours[code][1], 'known': True}
            if not ours[code][1]:       # we have none: FIBA's
                people[code].update(born=born, why='We have no birth date for him: this is FIBA\'s')
            elif number in OTHER_BIRTH_DATE and born != ours[code][1]:
                people[code]['why'] = f'FIBA has him born {born}'
            elif born != ours[code][1]:
                unreviewed.append(f'{number} {p["lastName"]}: born {born}, {code} {ours[code][1]}')
            elif number in OTHER_NAME:
                people[code]['why'] = f"FIBA writes him {p['firstName']} {p['lastName']}"
        if league_day := FIXED.get(code, (None, None, None))[2]:
            reason = people[code].get('why')
            people[code]['why'] = f'The league has him born {league_day}' + (f': {reason}' if reason else '')
        codes[number] = code
    if unreviewed:
        raise ValueError('pairs to review (KNOWN, APART, OTHER_BIRTH_DATE):\n' + '\n'.join(unreviewed))
    if len(people) != len(codes):
        raise ValueError('one code for two FIBA numbers')
    return people, codes


def build_games(games):
    """games.json, codes from 1001 by date and then FIBA's id; and {FIBA id: row}."""
    order = sorted(games, key=lambda i: (games[i]['gameDateTime'][:10], i))
    out = {}
    for n, i in enumerate(order, 1):
        g = games[i]
        phase = ROUNDS[g['round']['roundCode']][0]
        out[i] = {'gamecode': suproleague.AFTER + n, 'fiba': i, 'date': g['gameDateTime'][:10], 'phase': phase,
                  'round': None, 'home': CLUBS[g['teamA']['teamId']], 'away': CLUBS[g['teamB']['teamId']],
                  'score': [g['teamAScore'], g['teamBScore']], 'ot': int(g['currentPeriod'].startswith('OT')),
                  'group': g['groupPairingCode'] if phase == 'RS' else None}
    return out


# FIBA's field of a player's game -> our column
FIGURES = {
    'pts': 'points', 'fg2m': 'twoPointsMade', 'fg2a': 'twoPointsAttempted', 'fg3m': 'threePointsMade',
    'fg3a': 'threePointsAttempted', 'ftm': 'freeThrowsMade', 'fta': 'freeThrowsAttempted',
    'oreb': 'offensiveRebounds', 'dreb': 'defensiveRebounds', 'reb': 'rebounds', 'ast': 'assists', 'stl': 'steals',
    'tov': 'turnovers', 'blk': 'blockedShots', 'pf': 'personalFouls',
}


def build_rows(logs, games, codes, people):
    """player_games.csv: the columns of the league's tables; what FIBA does not have stays empty. Sets the games'
    rounds, which only the logs know."""
    rows = []
    for number, (log, _) in logs.items():
        for g in log:
            game = games[g['gameId']]
            game['round'] = g['gameDay'] + ROUNDS[g['roundCode']][1]
            team = CLUBS[g['teamId']]
            home = team == game['home']
            scored, allowed = game['score'] if home else game['score'][::-1]
            seconds = g['playDurationInSeconds']
            minutes = round(seconds / 60, 2) if seconds and g['gameId'] not in BROKEN_MINUTES else None
            row = {'season': suproleague.SEASON, 'gamecode': game['gamecode'], 'date': game['date'],
                   'phase': game['phase'], 'round': game['round'], 'team': team,
                   'opp': game['away'] if home else game['home'], 'home': home, 'won': scored > allowed,
                   'team_pts': scored, 'opp_pts': allowed, 'player_id': codes[number],
                   'player_name': people[codes[number]]['name'], 'minutes': minutes}
            row.update({column: g[field] for column, field in FIGURES.items()})
            rows.append(row)
    out = pd.DataFrame(rows, columns=player_games.COLUMNS)
    out = out.sort_values(['gamecode', 'home', 'player_id'], ascending=[True, False, True], ignore_index=True)
    # a whole team without a foul: not noted down
    fouls = out.groupby(['gamecode', 'team'])['pf'].transform('sum')
    out['pf'] = out['pf'].astype('Int64').mask(fouls == 0)
    return out


def check_rows(rows, games):
    """Points must give the final score and minutes the length of the game, but where reviewed."""
    ot = {g['gamecode']: g['ot'] for g in games.values()}
    broken = {games[i]['gamecode'] for i in BROKEN_MINUTES}
    teams = rows.groupby(['gamecode', 'team']).agg(pts=('pts', 'sum'), score=('team_pts', 'first'),
                                                   minutes=('minutes', 'sum')).reset_index()
    missed = set(teams[teams['pts'] != teams['score']]['gamecode'])
    if missed != set(suproleague.INCOMPLETE):
        raise ValueError(f'points miss the score in {sorted(missed)}, reviewed {sorted(suproleague.INCOMPLETE)}')
    # Siena's are short by the minutes of the player whose log is empty, also where he did not score
    full = teams[~teams['gamecode'].isin(broken) & (teams['team'] != CLUBS[186665])]
    off = full[(full['minutes'] - 200 - 25 * full['gamecode'].map(ot)).abs() > 3]
    if len(off):
        raise ValueError(f'minutes far from the length of the game:\n{off.to_string(index=False)}')


def build(pages, cache_dir):
    """(games, rows, people), checked."""
    games, players, logs = read_pages(pages)
    check_logs(players, logs)
    people, codes = build_people(players, logs, known_people(cache_dir))
    games = build_games(games)
    rows = build_rows(logs, games, codes, people)
    check_rows(rows, games)
    return sorted(games.values(), key=lambda g: g['gamecode']), rows, people


def write(folder, games, rows, people):
    """The three files; a game and a person to a line."""
    def line(x):
        return json.dumps(x, ensure_ascii=False)

    os.makedirs(folder, exist_ok=True)
    listed = ',\n'.join(line(g) for g in games)
    named = ',\n'.join(f'{line(code)}: {line(p)}' for code, p in sorted(people.items()))
    for name, text in (('games.json', f'[\n{listed}\n]\n'), ('people.json', f'{{\n{named}\n}}\n')):
        with open(os.path.join(folder, name), 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
    rows.to_csv(os.path.join(folder, 'player_games.csv'), index=False, lineterminator='\n')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pages', help='folder with saved pages')
    ap.add_argument('--cache-dir', default='data_cache')
    args = ap.parse_args(argv)
    try:
        games, rows, people = build(args.pages, args.cache_dir)
    except ValueError as e:
        print(f'fetch_suproleague: {e}\nnothing written', file=sys.stderr)
        return 1
    write(os.path.join(args.cache_dir, suproleague.FOLDER), games, rows, people)
    new = sum(not p['known'] for p in people.values())
    print(f'{len(games)} games, {len(rows)} rows, {len(people)} players ({new} new)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
