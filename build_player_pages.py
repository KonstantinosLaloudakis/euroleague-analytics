"""Pipeline step: per-player game files, career-data gap fill, and link/search index rebuild."""
import glob
import json
import os
import sys

import pandas as pd

import eurocup
import fiba_seasons
import player_games
import suproleague
import team_totals
import transfer_clubs
from clubs import VOID, counted
from fetch_player_career_stats import (
    OUT_FULL, OUT_INDEX, OUT_SEARCH, build_name_index, build_search_index, career_summary, normalize_name,
    season_count,
)
from player_pages import (
    add_codes, fill_gaps, find_aliases, finder_season, finder_team_season, game_file, protect_later_names, records_rankings,
)
from season_config import BOX_SEASONS, COMPLETED_BOX_SEASONS, CURRENT_SEASON, FIBA_SEASONS, FIRST_SEASON

PLAYERS_DIR = os.path.join('docs', 'data', 'players')
FINDER_DIR = os.path.join('docs', 'data', 'finder')
CAREERS_DIR = os.path.join('docs', 'data', 'careers')
RECORDS_PATH = os.path.join('docs', 'data', 'current', 'records.json')
CSV_GLOB = os.path.join('data_cache', 'player_games_*.csv')
KNOWN_PHASES = {'RS', 'TS', 'PI', 'PO', 'FF'}


def _dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


def _write_if_changed(path, data):
    """Write bytes unless the file already holds them. Returns True if written."""
    if os.path.exists(path):
        with open(path, 'rb') as f:
            if f.read() == data:
                return False
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)
    return True


def default_schedule_loader(season):
    from fetch_player_games import schedule_path
    path = schedule_path(season)
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8') as f:
        return json.load(f)


ACRONYMS = {'AJ', 'CSKA', 'BC', 'KK', 'BK', 'PAOK', 'AEK', 'ASVEL', 'CB', 'UNICS', 'MBC', 'SIG', 'SLUC',
            'FC', 'AS', 'SK', 'KD'}
_VOWELS = set('AEIOUY')


def smart_title(name):
    """Title-case an uppercase club name, keeping acronyms and short vowel-less words uppercase."""
    out = []
    for w in str(name).split():
        bare = w.strip('.,')
        if bare in ACRONYMS or (2 <= len(bare) <= 4 and bare.isalpha() and not (set(bare) & _VOWELS)):
            out.append(w)
        else:
            out.append(w.title())
    return ' '.join(out)


def _team_names(rows):
    names = {}
    for r in rows:
        for code, name in ((r.get('homecode'), r.get('hometeam')), (r.get('awaycode'), r.get('awayteam'))):
            if code and name:
                names[code] = smart_title(name)
    return names


def api_team_names(players):
    """team code -> official name from API season rows (not box), latest season wins; joined codes skipped."""
    best = {}
    for p in players.values():
        for s in p.get('seasons') or []:
            code = s.get('team_code') or ''
            if s.get('source') == 'box' or ';' in code or not s.get('team_name'):
                continue
            if code not in best or s['season_code'] > best[code][0]:
                best[code] = (s['season_code'], s['team_name'])
    return {c: n for c, (_, n) in best.items()}


def strip_box_rows(players, index):
    """Remove everything an earlier build added: box season rows, box-only players and their index entries.
    Players keeping API rows get career and index entry recomputed. Returns (players, index)."""
    players = dict(players)
    index = list(index)
    gone = set()
    for code in list(players):
        p = players[code]
        seasons = p.get('seasons') or []
        kept = [r for r in seasons if r.get('source') != 'box']
        if len(kept) == len(seasons):
            continue
        if not kept:
            del players[code]
            gone.add(code)
            continue
        p = dict(p)
        p['seasons'] = kept
        p['career'] = career_summary(kept)
        players[code] = p
        for e in index:
            if e['code'] == code:
                e['seasons'] = len(kept)
                e['current_team'] = kept[0]['team_code']
    return players, [e for e in index if e['code'] not in gone]


def build(players_dir=PLAYERS_DIR, career_path=OUT_FULL, index_path=OUT_INDEX, csv_glob=CSV_GLOB,
          schedule_loader=default_schedule_loader, search_path=OUT_SEARCH, required_seasons=None,
          finder_dir=FINDER_DIR, careers_dir=CAREERS_DIR, records_path=RECORDS_PATH,
          totals_loader=team_totals.load, eurocup_seasons=None):
    """The rows of the SuproLeague and of FIBA's seasons (`suproleague.load` and `fiba_seasons.load` from the folder of
    `csv_glob`) join the league's after the checks that are made on the league's alone, and before the careers are
    built. The players they alone have never take over a name.

    The EuroCup (`eurocup.careers`, from the same folder; `eurocup_seasons` are its `required`) goes into the career
    files alone."""
    report = {'files_written': 0, 'files_unchanged': 0, 'gap_rows': 0, 'new_players': 0,
              'aliases': {}, 'unknown_phases': [], 'missing_seasons': [], 'error': None,
              'taken_over_names': [], 'finder_written': 0, 'finder_unchanged': 0,
              'summed_games': {}, 'careers_written': 0, 'careers_unchanged': 0, 'careers_removed': 0}

    required = list(COMPLETED_BOX_SEASONS if required_seasons is None else required_seasons)
    missing = [s for s in required
               if not glob.glob(csv_glob.replace('*', str(s)) if '*' in csv_glob else csv_glob)]
    if missing:
        report['missing_seasons'] = missing
        report['error'] = (f"missing player_games CSV for season(s) {missing}; refusing to build "
                           f"(it would drop their box-score rows). Fetch or commit them first.")
        return report

    paths = player_games.of_seasons(sorted(glob.glob(csv_glob)), BOX_SEASONS)
    frames = [pd.read_csv(p, dtype=player_games.DTYPES) for p in paths]
    games = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=player_games.COLUMNS)

    if len(games):   # decided on whole teams, so before the rows are split up by player
        unknown = player_games.unknown_starters(games)
        games['starter'] = games['starter'].astype('boolean').mask(unknown)

    supro = suproleague.load(os.path.dirname(csv_glob))
    fiba, unplayed = fiba_seasons.load(os.path.dirname(csv_glob), placeholders=True), None
    if fiba is not None:        # the games without any player have a row for each team: for the team files alone
        unplayed, fiba = fiba[fiba['player_id'].isna()], fiba[fiba['player_id'].notna()]

    with open(career_path, encoding='utf-8') as f:
        career = json.load(f)
    players, index = strip_box_rows(career['players'], career['index'])

    report['unknown_phases'] = sorted(set(games['phase'].dropna()) - KNOWN_PHASES)

    box = games.sort_values(['date', 'gamecode'], kind='stable').drop_duplicates('player_id', keep='last')
    aliases = find_aliases(dict(zip(box['player_id'], box['player_name'])), players)
    if aliases:
        games = games.copy()
        games['player_id'] = games['player_id'].replace(aliases)
    report['aliases'] = aliases
    # their new players never take part in find_aliases
    others = [(rows.assign(player_id=rows['player_id'].replace(aliases)), comp)
              for rows, comp in ((supro, suproleague.COMP), (fiba, None)) if rows is not None]

    seasons = sorted({int(s) for s in games['season'].dropna()})
    schedules = {s: schedule_loader(s) for s in seasons}
    api_names = api_team_names(players)
    names_by_season = {s: {**_team_names(rows), **player_games.CLUB_NAMES, **api_names} for s, rows in schedules.items()}
    if fiba is not None:        # no sponsor of a later year: the site's plain names
        plain = {c: transfer_clubs.team_name(c) for c in sorted({*fiba['team'], *fiba['opp'], *unplayed['team']})}
        names_by_season.update(dict.fromkeys(FIBA_SEASONS, plain))

    new_players, gaps = fill_gaps(players, games, names_by_season)
    created = [g['code'] for g in gaps if g['code'] not in players]
    league = set(new_players)
    for rows, comp in others:
        new_players, more = fill_gaps(new_players, rows, names_by_season, comp=comp)
        gaps += more
        games = pd.concat([games, rows], ignore_index=True)
    added = set(new_players) - league       # players of the SuproLeague or FIBA's seasons alone
    touched = {g['code'] for g in gaps}
    report['gap_rows'] = len(gaps)
    report['new_players'] = len({*created, *added})

    by_code = {e['code']: e for e in index}
    for code in sorted(touched):
        p = new_players[code]
        entry = {'code': code, 'name': p['name'], 'current_team': p['seasons'][0]['team_code'],
                 'seasons': season_count(p['seasons'])}
        if code in by_code:
            by_code[code].update(entry)
        else:
            index.append(entry)
    career['index'] = sorted(index, key=lambda x: x['name'])
    career['players'] = new_players

    _write_if_changed(career_path, _dump(career))
    if careers_dir:
        try:
            cups = eurocup.careers(os.path.dirname(csv_glob), aliases, eurocup_seasons)
        except Exception as e:      # fetched data: whatever is wrong with it must not stop the EuroLeague's pages
            print(f'WARNING: EuroCup not read, the published EuroCup tables stay: {e!r}')
            cups = None
        _write_careers(careers_dir, new_players, cups, report)
    if records_path:
        _write_if_changed(records_path, _dump(records_rankings(new_players)))
    name_to_code, _ = build_name_index({c: p for c, p in new_players.items() if c not in added})
    _, api_collisions = build_name_index(players)
    report['taken_over_names'] = sorted(
        n for n in api_collisions
        if name_to_code.get(n) in created)
    name_to_code = protect_later_names(name_to_code, new_players, games)
    if added:                   # a new player of those never takes over a name
        later = {normalize_name(n) for n in games.loc[games['season'] >= FIRST_SEASON, 'player_name']}
        for name, code in build_name_index({c: new_players[c] for c in sorted(added)})[0].items():
            if name not in later:
                name_to_code.setdefault(name, code)
    _write_if_changed(index_path, _dump(add_codes(name_to_code, new_players)))

    current_rows = schedules.get(CURRENT_SEASON)
    if current_rows is None:
        current_rows = schedule_loader(CURRENT_SEASON)
    if search_path:
        _write_if_changed(search_path, _dump(build_search_index(new_players, current_rows, CURRENT_SEASON)))

    for code, pg in sorted(games.groupby('player_id', sort=True), key=lambda kv: kv[0]):
        if _write_if_changed(os.path.join(players_dir, f'{code}.json'), _dump(game_file(code, games, pg))):
            report['files_written'] += 1
        else:
            report['files_unchanged'] += 1

    if finder_dir:
        _write_finder(finder_dir, games, unplayed, new_players, report, names_by_season, totals_loader)
    return report


def _write_careers(careers_dir, players, cups, report):
    """One file per player ({code}.json: the player's object from player_career_stats.json, plus `eurocup` from `cups`
    for who played there), so the Careers and Compare pages load only the players they show. With `cups` None a file
    keeps the `eurocup` it has. Files for codes no longer in the career data go."""
    os.makedirs(careers_dir, exist_ok=True)
    for code in sorted(players):
        path = os.path.join(careers_dir, f'{code}.json')
        cup = (cups or {}).get(code)
        if cups is None and os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                cup = json.load(f).get('eurocup')
        obj = {**players[code], 'eurocup': cup} if cup else players[code]
        report['careers_written' if _write_if_changed(path, _dump(obj)) else 'careers_unchanged'] += 1
    for name in sorted(os.listdir(careers_dir)):
        if name.endswith('.json') and name[:-5] not in players:
            os.remove(os.path.join(careers_dir, name))
            report['careers_removed'] += 1


def _write_finder(finder_dir, games, unplayed, new_players, report, names_by_season, totals_loader):
    """Per-season player and team finder files, players.json (code -> name) and index.json, from the
    alias-remapped games. `unplayed`: the rows of FIBA's games without any player (None without FIBA's folder)."""
    def put(name, obj):
        key = 'finder_written' if _write_if_changed(os.path.join(finder_dir, name), _dump(obj)) \
            else 'finder_unchanged'
        report[key] += 1

    seasons = sorted({int(s) for s in games['season'].dropna()})
    for season in seasons:
        sg = games[games['season'] == season]
        put(f'{season}.json', finder_season(season, sg))
        if season in FIBA_SEASONS:      # no official totals
            placeholders = unplayed[unplayed['season'] == season]
            if len(placeholders):
                sg = pd.concat([sg, placeholders], ignore_index=True)
            put(os.path.join('teams', f'{season}.json'), finder_team_season(season, sg))
            continue
        totals = totals_loader(season)
        ours = sg[~suproleague.supro_rows(sg)]          # only the league's have official totals
        without = sorted(gc for gc, score in team_totals.scores(counted(ours)).items()
                         if not team_totals.matches(totals.get(gc), score))
        if without:
            report['summed_games'][season] = without
        put(os.path.join('teams', f'{season}.json'), finder_team_season(season, sg, totals))

    latest = games.sort_values(['date', 'gamecode'], kind='stable').drop_duplicates('player_id', keep='last')
    csv_names = dict(zip(latest['player_id'], latest['player_name']))
    names = {code: (new_players.get(code) or {}).get('name') or csv_names[code]
             for code in sorted(set(games['player_id']))}
    put('players.json', names)
    teams = sorted(set(games['team'].dropna()) | set(games['opp'].dropna()))
    team_names = {}
    for season in sorted(names_by_season):          # later seasons win; API names already win inside each season
        team_names.update(names_by_season[season])
    short = {}          # season -> clubs without team figures, a log of their players missing
    for season, club in sorted(fiba_seasons.INCOMPLETE):
        if unplayed is not None and season in seasons:
            short.setdefault(str(season), []).append(club)
    put('index.json', {'seasons': seasons, 'current': CURRENT_SEASON, 'teams': teams,
                       'names': {c: team_names[c] for c in teams if c in team_names},
                       'annulled': {str(s): sorted(codes) for s, codes in VOID.items()},
                       **({'incomplete': short} if short else {})})


if __name__ == '__main__':
    rep = build()
    if rep['error']:
        print(f"ERROR: {rep['error']}", file=sys.stderr)
        sys.exit(1)
    print(f"Player pages: {rep['files_written']} written, {rep['files_unchanged']} unchanged, "
          f"{rep['gap_rows']} gap rows, {rep['new_players']} new players")
    print(f"Finder: {rep['finder_written']} written, {rep['finder_unchanged']} unchanged")
    for season, gcs in rep['summed_games'].items():
        print(f"  WARNING: {season}: {len(gcs)} games without official team totals add up the players: {gcs[:10]}")
    print(f"Careers: {rep['careers_written']} written, {rep['careers_unchanged']} unchanged, "
          f"{rep['careers_removed']} removed")
    if rep['aliases']:
        print(f"  Aliases: {rep['aliases']}")
    if rep['taken_over_names']:
        print(f"  Names taken over by box-only players (already colliding): {rep['taken_over_names']}")
    if rep['unknown_phases']:
        print(f"  Unknown phases: {rep['unknown_phases']}")
