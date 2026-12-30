"""The seasons FIBA ran (season_config.FIBA_SEASONS), from the group stage on, from FIBA's history pages into
data_cache/fiba/. By hand, once: never part of refresh_all.py or CI.

    python fetch_fiba_seasons.py --pages DIR      # reads saved pages, asks only for those not there, saves them
    python fetch_fiba_seasons.py                  # asks for everything (one request every 1.5 seconds)

Reads each season's game list, player list and every player's page (the game log), with the code of
`fetch_suproleague.py`. It writes games.json, player_games.csv, people.json and crowds.csv only when every check
passes. FIBA's data goes into these files alone, never into the league's.

`known` in people.json means that the league has a code for the person, from a box score or from its register of birth
dates (birth_dates.json). It does not mean that the site already has a page for them: a code of the register alone has
none.
"""
import argparse
import json
import os
import sys

import pandas as pd

import fetch_suproleague
import fiba_files
import fiba_seasons
import player_games
import suproleague
from fetch_birth_dates import AGES, FIXED
from fetch_suproleague import plain, words
from projections import whole_age
from season_config import FIBA_SEASONS

EDITIONS = range(fiba_seasons.FIRST_EDITION, fiba_seasons.FIRST_EDITION + len(FIBA_SEASONS))

# FIBA's number of a club (organisationId) -> our code
CLUBS = {
    228: 'TEL', 224: 'PAU', 306: 'IST', 320: 'PAN', 601: 'CSK', 260: 'LEV', 798: 'UKS', 257: 'BER', 556: 'PAR',
    638: 'ASV', 258: 'SPL', 250: 'PES', 307: 'IRA', 350: 'CIB', 667: 'OLY', 298: 'VIR', 252: 'BAR', 247: 'MAD',
    284: 'LJU', 592: 'TRE', 255: 'LMG', 244: 'PAO', 896: 'FOR', 358: 'EST', 262: 'JOV', 668: 'ZAL', 552: 'MIL',
    395: 'RED', 280: 'ZAD', 308: 'AEK', 312: 'ULK', 1152: 'BUD', 239: 'ARI', 8027: 'CTU', 1012: 'MAL', 366: 'DYN',
    243: 'NIO', 701: 'CHA', 369: 'JER', 672: 'BAS', 282: 'CHO',
    # clubs of these seasons only, with the league's EuroCup code
    227: 'ANT', 237: 'BEN', 310: 'CAS', 377: 'KAL', 1773: 'LAS', 905: 'MAN', 674: 'SAR', 826: 'SEV', 74898: 'TTK',
    370: 'VAR', 375: 'BUR',
    # and those the league has no code for
    388: 'ANB', 301: 'DHE', 347: 'GKI', 583: 'PBR', 561: 'FCP', 1146: 'SMR',
}
# FIBA's roundCode -> (our phase, what to add to FIBA's gameDay). The qualifying rounds PR1 and PR2 are left out. The
# Final Four ('F4') is one round, after the last playoff round of its season.
ROUNDS = {
    'SFR': ('RS', 0), 'PO': ('PO', 14),                                                 # to 1995-96
    'PR': ('RS', 0), 'QR': ('RS', 10), 'EFPO': ('PO', 16), 'QFPO': ('PO', 19),          # from 1996-97
    'F4': ('FF', None),
}
QUALIFYING = {'PR1', 'PR2'}
# FIBA numbers of players whose game log is empty: left out until it is there
NO_LOG = {
    197929,     # Marco de Waard, Den Helder
    181485,     # Ramon Rivas, Barcelona and AEK
    370860,     # Ron Rowan, PAOK
    369350,     # Gabriel Olpretean, one game
    22141,      # Alon Stein, four games
}
# FIBA ids of the games without a single player's line: a row for each team with the score alone
NO_ROWS = {15718, 15721}

# (FIBA's number, FIBA's game id) -> why the line's rebounds lose their split into offensive and defensive; the total stays
NO_SPLIT = {
    (103906, 16766): 'Orlando Phillips with 21 offensive and 1 defensive rebounds: at the basket Pau-Orthez attacked '
                     'the two sides have 51 rebounds (27 offensive, 24 defensive) from 36 missed shots and free throws, '
                     "while the game's total is within the limit: the split is wrong, not the total",
}
# FIBA's number -> (our code, why), decided by hand: the rule (the same birth date and a word of the name) misses them,
# some only with the league's own date (fetch_birth_dates.FIXED)
BY_HAND = {
    22704: ('AKH', 'the same birth date; Bazarevitch is Bazarevich'),
    108201: ('AGJ', 'the same name, born in the same month; Olimpija Ljubljana here and in 2000-01'),
    104676: ('AIG', 'the same birth date; Valeriy Dayneko is Valeri Daineko'),
    105422: ('AKN', 'the same birth date; Evgeny Kisurin is Eugeny Kissourine'),
    104679: ('ADH', 'the same name, born in the same month; Barcelona here and in 2000-01'),
    110478: ('ACA', 'the same birth date; Brougkos is the Greek spelling of John Brugos'),
    111816: ('AQL', 'the same name and day, the month may be a slip (April and October)'),
    126839: ('ASH', 'the same birth date; Miloserdov is Milosserdov'),
    115658: ('ABC', 'the same name and day, one year apart'),
    122915: ('AEW', 'the same name and day, three years apart'),
    102236: ('BSE', 'Juan Antonio Morales is Juanan Morales, born the same year; the league\'s date is a 1 January'),
    102404: ('ABE', 'Gerrit Hammink, born in the same year on the same day of another month'),
    117084: ('BFP', 'Giancarlo Marcaccini, born three days apart'),
    115542: ('AJB', 'Christopher Corchiani is Chris Corchiani, born five days apart'),
    107619: ('AJT', 'Henry Williams (junior), born five days apart'),
    111627: ('ACC', 'Spencer Dunkley, British, born in the same year'),
    121287: ('ABZ', 'Michael Andersen, the Danish center, born two years apart'),
    121152: ('AJA', 'Elmer Bennett, born one day apart; Baskonia in 2000-01'),
    111591: ('BTK', 'Kenneth Miller Tolbert is Kenneth Miller, who plays for Spain'),
    125124: ('AXE', 'Alexandre Bachminov is Alexandr Bashminov of CSKA, born on the same day a month apart'),
    116353: ('AUT', 'the same birth date; Tsalikis-Vouktsevits is the Greek name of Dusan Vukcevic of Olympiacos'),
    115673: ('BAJ', 'the same birth date; Ntousan Koutsopoulos is the Greek name of Dusan Jelic'),
    111374: ('ADN', 'Dilglay Marcelo Damiao: published biographies; FIBA has Damio, born the same day of another month, '
                    'and Fortitudo here and in 2000-01'),
    128224: ('TFW', 'Iakovos Tsakalidis is Jake Tsakalidis: published biographies; born the same day of another month'),
}
# Reviewed: the same name as somebody on the site and still another person
APART = {
    109119: 'JMJ',      # Petar Popovic born 1959 is neither of the two born 1979 and 1996
}
# FIBA's number -> the everyday name of a new player: the 100 with the most points, reviewed
NAMES = {
    5662: 'DANILOVIC, PREDRAG', 102140: 'HARNISCH, HENNING', 105071: 'ARLAUCKAS, JOE', 102539: 'PASPALJ, ZARKO',
    110271: 'KATTASH, ODED', 105129: 'YOUNG, MICHAEL', 108058: 'JAMCHI, DORON', 102543: 'PRELEVIC, BRANISLAV',
    107324: 'BINELLI, AUGUSTO', 181400: 'CONCEICAO, JEAN-JACQUES', 107630: 'FASSOULAS, PANAGIOTIS',
    108655: 'WELP, CHRISTIAN', 105198: 'FIRINCIOGLU, RESAT', 107637: 'VILLACAMPA, JORDI', 107845: 'GALIS, NIKOS',
    107848: 'RADULOVIC, ZDRAVKO', 104351: 'VARNER, BILL', 106863: 'BERRY, WALTER',
    112766: 'FERNANDEZ, XAVI', 102229: 'JOFRESA, RAFAEL', 106642: 'ANDERSON, MICHAEL', 119810: 'HENRIE, DARREN',
    104642: 'MORETTI, PAOLO', 115689: 'RUDD, DELANEY', 118415: 'WILKINS, DOMINIQUE', 107635: 'JIMENEZ, ANDRES',
    102386: 'RUSCONI, STEFANO', 108779: 'LISBOA, CARLOS', 104207: 'THOMPSON, CORNY', 108056: 'DANIEL, MOTTI',
    108998: 'PRESSLEY, HAROLD', 107614: 'RIVA, ANTONELLO', 107639: 'ANTUNEZ, JOSE MIGUEL', 111519: 'GODFREAD, DAN',
    102293: 'OCCANSEY, HUGUES', 117708: 'HOWARD, BRIAN', 117587: 'MCRAE, CONRAD', 107682: 'VOLKOV, ALEXANDER',
    109040: 'NAGLIC, ARAMIS', 111691: 'ZURIC, IVICA', 108200: 'HAUPTMAN, DUSAN', 119724: 'WHITE, RANDY',
    105518: 'BIRIUKOV, JOSE', 115414: 'THOMPSON, JOHN', 102276: 'ADAMS, GEORGES', 104593: 'FORTE, FREDERIC',
    102515: 'VETRA, GUNDARS', 242093: 'BRUNAMONTI, ROBERTO', 102475: 'OYGUC, TAMER',
    107685: 'SAN EPIFANIO, JUAN ANTONIO', 104147: 'SMITH, MIKEL', 106279: 'WHEELER, CLINTON',
    105650: 'JOHNSON, KANNARD', 102237: 'ORENGA, JUAN ANTONIO', 107748: 'ENE, ORHUN', 105642: 'RICHARDSON, MICHEAL RAY',
    102797: 'CARTER, HOWARD', 110614: 'TVRDIC, DAMIR', 117737: 'STOJAKOVIC, PEJA', 107837: 'DACOURY, RICHARD',
    111952: 'WUCHERER, DENIS', 106752: 'GALILEA, JOSE LUIS', 102321: 'PATAVOUKAS, KOSTAS',
    107702: 'MORANDOTTI, RICCARDO', 108389: 'AISA, JUAN', 107072: 'DAWSON, TONY', 120113: 'GRANT, JOSH',
    102463: 'AYDIN, VOLKAN', 107700: 'CARERA, FLAVIO', 119975: 'SCOTT, RICHARD', 112567: 'STEPANIA, VLADIMER',
    102233: 'MARTIN, ANTONIO', 121054: 'TURKOGLU, HEDO', 107686: 'VECINA, RAFAEL', 103912: 'PINONE, JOHN',
    103962: 'REDDEN, WILLIE', 111924: 'LASA, JOSE', 117528: 'GARRICK, TOM', 109209: 'SHACKLEFORD, CHARLES',
    109242: 'TARPLEY, ROY', 125697: 'KING, FRANKIE', 119829: 'JOHNSON, EDDIE', 108781: 'NEVES, PEDRO',
    107636: 'MONTERO, JOSE ANTONIO', 107615: 'VESCOVI, FRANCESCO', 105639: 'MITCHELL, MIKE', 104582: 'JOFRESA, TOMAS',
    111076: 'APAYDIN, HALIL', 107641: 'ANDREU, ENRIQUE', 117800: 'WEBB, MARCUS', 106821: 'KORFAS, JOHN',
    107550: 'PERASOVIC, VELIMIR', 102532: 'KUKOC, TONI', 111686: 'NOSOV, VITALY', 107684: 'SOKK, TIIT',
    105430: 'EVLIYAOGLU, MURAT', 197913: 'SARLIJA, STIPE', 102538: 'NAKIC, IVO', 107350: 'GRACHEV, IGOR', 109629: 'SHAMSID-DEEN, ABDUL',
    # names the rule gets wrong
    126206: 'BAKER, LAMARK',
    102541: 'MYLONAS, MIROSLAV', 109059: 'MILICEVIC, MIRKO', 130418: 'DI SPALATRO, JOSEPH',
    15655: 'DE SOUSA MOREIRA, RAUL', 23624: 'SELORES RAMOS, SERGIO',
}


def read_season(pages, edition):
    """(games from the group stage on, players, logs) of one season, the logs checked against FIBA's season lines."""
    games, players, logs = fetch_suproleague.read_pages(pages, str(edition))
    fetch_suproleague.check_logs(players, logs, NO_LOG)
    games = {i: g for i, g in games.items() if g['round']['roundCode'] not in QUALIFYING}
    logs = {number: [g for g in log if g['roundCode'] not in QUALIFYING] for number, (log, _) in logs.items()}
    return games, players, logs


def league_people(cache_dir):
    """code -> (name, birth date) of everybody the league has a code for: those of its box scores, and those of its
    register of birth dates alone."""
    with open(os.path.join(cache_dir, 'birth_dates.json'), encoding='utf-8') as f:
        register = {code: (p['name'], (p.get('birthDate') or '')[:10]) for code, p in json.load(f).items() if p}
    return {**register, **fetch_suproleague.known_people(cache_dir)}


def build_people(players, logs, ours, supro):
    """{our code: {fiba, name, born, known, why?}} and {FIBA number: our code}, for everybody with a line. `ours`: code ->
    (name, birth date) of everybody the league has a code for; `supro`: the SuproLeague's people."""
    everyone = {**ours, **{code: (p['name'], p['born']) for code, p in supro.items()}}
    numbers = {p['fiba']: code for code, p in supro.items()}
    people, codes, unreviewed = {}, {}, []
    for number, p in players.items():
        if not logs.get(number):
            continue
        born = p['dateOfBirth']
        name = words(f"{p['firstName']} {p['lastName']}")
        new = NAMES.get(number) or f"{plain(p['lastName'])}, {plain(p['firstName']).split()[0]}"
        code, why = numbers.get(number), None
        if code is None and number in BY_HAND:
            code, why = BY_HAND[number]
        elif code is None:
            likely = [c for c, (n, b) in everyone.items() if b == born and name & words(n) and c != APART.get(number)]
            namesakes = [c for c, (n, _) in everyone.items()           # FIBA's full name, or the name we would give
                         if words(n) in (name, words(new)) and number not in APART]
            if len(likely) == 1:
                code = likely[0]
            elif likely or namesakes:
                unreviewed.append(f'{number} {p["firstName"]} {p["lastName"]} {born}: {likely or namesakes}')
        if code is None:
            code = f'F{number}'
            people[code] = {'fiba': number, 'name': new, 'born': born, 'known': False}
        else:
            known_name, known_born = everyone[code]
            people[code] = {'fiba': number, 'name': known_name, 'born': known_born or born, 'known': True}
            if not known_born:
                why = "We have no birth date: this is FIBA's" + (f'; {why}' if why else '')
            elif known_born != born:
                why = f'FIBA has him born {born}' + (f': {why}' if why else '')
            if league_day := FIXED.get(code, (None, None, None))[2]:
                why = f'The league has him born {league_day}' + (f': {why}' if why else '')
            if why:
                people[code]['why'] = why
        codes[number] = code
    if unreviewed:
        raise ValueError('pairs to review (BY_HAND, APART):\n' + '\n'.join(unreviewed))
    if len(people) != len(codes):
        raise ValueError('one code for two FIBA numbers')
    return people, codes


def possible_birth_date(born, seasons):
    """`born`, or None when it gives an impossible age in one of the `seasons` the player played: the limits of
    fetch_birth_dates.py."""
    return born if born and all(whole_age(born, s) in AGES for s in seasons) else None


def build_games(season, games, days):
    """The season's games.json entries by FIBA id, codes from 1 by date and then FIBA's id. `days`: FIBA id -> FIBA's
    gameDay, which only the logs have; a game without a line takes it from the others of its round and date."""
    def day(i):
        if i in days:
            return days[i]
        same = {days[j] for j in days
                if (games[j]['round']['roundCode'], games[j]['gameDateTime'][:10])
                == (games[i]['round']['roundCode'], games[i]['gameDateTime'][:10])}
        if len(same) != 1:
            raise ValueError(f'game {i}: its day is not known')
        return same.pop()

    rounds = {i: ROUNDS[g['round']['roundCode']] for i, g in games.items()}
    final_four = max(day(i) + add for i, (phase, add) in rounds.items() if phase == 'PO') + 1
    out = {}
    for n, i in enumerate(sorted(games, key=lambda i: (games[i]['gameDateTime'][:10], i)), 1):
        g, (phase, add) = games[i], rounds[i]
        period = g['currentPeriod'] or ''           # one game has none, and had no overtime
        out[i] = {'season': season, 'gamecode': n, 'fiba': i, 'date': g['gameDateTime'][:10], 'phase': phase,
                  'round': final_four if add is None else day(i) + add,
                  'home': CLUBS[g['teamA']['organisationId']], 'away': CLUBS[g['teamB']['organisationId']],
                  'score': [g['teamAScore'], g['teamBScore']], 'ot': int(period[2:]) if period.startswith('OT') else 0,
                  'group': g['groupPairingCode'] if phase == 'RS' else None}
    return out


def _row(game, team, **more):
    """What a row says of its game."""
    home = team == game['home']
    scored, allowed = game['score'] if home else game['score'][::-1]
    return {'season': game['season'], 'gamecode': game['gamecode'], 'date': game['date'], 'phase': game['phase'],
            'round': game['round'], 'team': team, 'opp': game['away'] if home else game['home'], 'home': home,
            'won': scored > allowed, 'team_pts': scored, 'opp_pts': allowed, **more}


def build_rows(logs, games, codes, people):
    """The rows as FIBA has them; `minutes` still in seconds. What FIBA does not have stays empty."""
    rows = []
    for number, log in logs.items():
        for g in log:
            game = games[g['gameId']]
            if (number, g['gameId']) in NO_SPLIT:
                g = {**g, 'offensiveRebounds': None, 'defensiveRebounds': None}
            team = CLUBS[g['teamOrganisationId']]
            if team not in (game['home'], game['away']):
                raise ValueError(f"player {number}: {team} did not play game {g['gameId']}")
            row = _row(game, team, player_id=codes[number], player_name=people[codes[number]]['name'],
                       minutes=g['playDurationInSeconds'])
            row.update({column: g[field] for column, field in fetch_suproleague.FIGURES.items() if column != 'blk'})
            rows.append(row)
    return rows


def clean(rows):
    """Empties what cannot be right, by the rules of the design; `rows`: the table of one or more seasons with `minutes`
    in seconds and `ot`."""
    rows = rows.copy()
    team_game = ['season', 'gamecode', 'team']
    figures = ['minutes', 'fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta', 'oreb', 'dreb', 'reb', 'ast', 'stl', 'tov', 'pf']
    rows[figures] = rows[figures].astype('Float64')
    teams = rows.groupby(team_game)[figures].sum(min_count=1)

    def marked(flags):
        """The rows of the team-games for which `flags` (by team-game) is true."""
        return pd.MultiIndex.from_frame(rows[team_game]).isin(flags[flags.fillna(False)].index)

    opp = teams.reset_index().merge(teams.reset_index(), on=['season', 'gamecode'], suffixes=('', '_opp'))
    opp = opp[opp['team'] != opp['team_opp']].set_index(team_game).reindex(teams.index)
    missed = sum(opp[f'fg{n}a{s}'] - opp[f'fg{n}m{s}'] for n in (2, 3) for s in ('', '_opp'))
    missed += sum(opp[f'fta{s}'] - opp[f'ftm{s}'] for s in ('', '_opp'))
    length = (200 + 25 * rows.groupby(team_game)['ot'].first()) * 60

    # more than 10 minutes off the length of the game; and a line with figures and no time
    rows.loc[marked((teams['minutes'] - length).abs() > 600) | (rows['minutes'] == 0).fillna(False), 'minutes'] = pd.NA
    # more rebounds than shots were missed
    rows.loc[marked(opp['reb'] + opp['reb_opp'] - missed > 5), ['oreb', 'dreb', 'reb']] = pd.NA
    # more assists than baskets; more steals than the other side's turnovers
    rows.loc[marked(teams['ast'] - teams['fg2m'] - teams['fg3m'] > 3), 'ast'] = pd.NA
    rows.loc[marked(opp['stl'] - opp['tov_opp'] > 5), 'stl'] = pd.NA
    # shots that do not give the points (the points do give the score)
    shots = ['fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta']
    rows.loc[(rows['pts'] != 2 * rows['fg2m'] + 3 * rows['fg3m'] + rows['ftm']).fillna(False), shots] = pd.NA
    # a whole team without one: not noted down
    for column in ('ast', 'stl', 'tov', 'pf', 'reb'):
        rows.loc[marked(teams[column] == 0), [column] if column != 'reb' else ['oreb', 'dreb', 'reb']] = pd.NA
    rows.loc[marked((teams['oreb'] == 0) & (teams['reb'] > 0)), ['oreb', 'dreb']] = pd.NA

    whole = [c for c in figures if c != 'minutes']
    rows[whole] = rows[whole].astype('Int64')
    rows['minutes'] = (rows['minutes'] / 60).round(2)
    return rows


def check_rows(rows, games):
    """Every game has lines, but the reviewed ones, and the points give the final score, but where reviewed."""
    played = set(zip(rows['season'], rows['gamecode']))
    without = {g['fiba'] for g in games if (g['season'], g['gamecode']) not in played}
    if without != NO_ROWS:
        raise ValueError(f'games without a line: {sorted(without)}, reviewed {sorted(NO_ROWS)}')
    teams = rows.groupby(['season', 'gamecode', 'team'])[['pts', 'team_pts']].agg({'pts': 'sum', 'team_pts': 'first'})
    if (teams['pts'] > teams['team_pts']).any():
        raise ValueError(f"more points than the score:\n{teams[teams['pts'] > teams['team_pts']]}")
    missed = teams[teams['pts'] < teams['team_pts']].reset_index()
    found = set(zip(missed['season'], missed['team']))
    if found != set(fiba_seasons.INCOMPLETE):
        raise ValueError(f'points miss the score of {sorted(found)}, reviewed {sorted(fiba_seasons.INCOMPLETE)}')


def build(pages, cache_dir):
    """(games, rows, people, crowds), checked."""
    supro = suproleague.people(cache_dir)
    if not supro:
        raise ValueError("the SuproLeague's people are needed to know who is who")
    seasons, players, logs = [], {}, {}
    for edition in EDITIONS:
        games, listed, season_logs = read_season(pages, edition)
        seasons.append((fiba_seasons.season_of(edition), games, season_logs))
        players.update(listed)                  # the name of the latest season
        for number, log in season_logs.items():
            logs.setdefault(number, []).extend(log)
    people, codes = build_people(players, logs, league_people(cache_dir), supro)
    for number, code in codes.items():
        played = [season for season, _, season_logs in seasons if season_logs.get(number)]
        people[code]['born'] = possible_birth_date(people[code]['born'], played)

    games, rows, listed_games = [], [], {}
    for season, fiba_games, season_logs in seasons:
        listed_games.update(fiba_games)
        days = {g['gameId']: g['gameDay'] for log in season_logs.values() for g in log}
        ours = build_games(season, fiba_games, days)
        games += ours.values()
        rows += build_rows(season_logs, ours, codes, people)
    table = pd.DataFrame(rows, columns=player_games.COLUMNS)
    table['ot'] = table.merge(pd.DataFrame(games)[['season', 'gamecode', 'ot']], on=['season', 'gamecode'],
                              how='left')['ot'].to_numpy()
    check_rows(table, games)
    table = clean(table)[player_games.COLUMNS].astype(dict.fromkeys(fiba_files.WHOLE, 'Int64'))

    listed = set(zip(table['season'], table['gamecode']))
    empty = [_row(g, team) for g in games if (g['season'], g['gamecode']) not in listed
             for team in (g['home'], g['away'])]
    table = pd.concat([table, pd.DataFrame(empty, columns=player_games.COLUMNS).astype(table.dtypes.to_dict())],
                      ignore_index=True)
    table = table.sort_values(['season', 'gamecode', 'home', 'player_id'], ascending=[True, True, False, True],
                              ignore_index=True)
    crowds = fiba_files.crowd_rows(listed_games, [(g['season'], g['gamecode'], g['fiba']) for g in games])
    return games, table, people, crowds


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pages', help='folder with saved pages')
    ap.add_argument('--cache-dir', default='data_cache')
    args = ap.parse_args(argv)
    try:
        games, rows, people, crowds = build(args.pages, args.cache_dir)
    except ValueError as e:
        print(f'fetch_fiba_seasons: {e}\nnothing written', file=sys.stderr)
        return 1
    folder = os.path.join(args.cache_dir, fiba_seasons.FOLDER)
    fetch_suproleague.write(folder, games, rows, people)
    fiba_files.write_crowds(folder, crowds)
    new = sum(not p['known'] for p in people.values())
    print(f'{len(games)} games, {len(rows)} rows, {len(people)} players ({new} new)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
