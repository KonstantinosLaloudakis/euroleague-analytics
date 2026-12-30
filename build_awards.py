"""Build the Awards files: every winner (awards_history.py), the players' titles and our numbers beside each winner.

Reads:  data_cache/player_games_{S}.csv, data_cache/coaches_{S}.json, data_cache/coach_people.json,
        data_cache/birth_dates.json, docs/data/impact/{S}.json, schedule_{S}.json, data_cache/suproleague/, data_cache/fiba/
Writes: docs/data/awards/index.json, docs/data/awards/details.json

  python build_awards.py [--cache-dir D] [--data-dir D] [--out D]

Every season is read on each run; a file is rewritten only when its bytes change. The failure rules are those of
build_greatest_teams.py: a completed season without box scores or coach codes, or a winner whose code has no game for the
listed club, is an error (exit 1, nothing written); such trouble with the current season keeps the old files (exit 0).
A missing impact file or birth-date file only gives a warning.

index.json: `rows` = every winner, newest season first (`n` = name: "LAST, FIRST" for a player, "First Last" for a coach as
on the coach pages; `c` = code or null; `t` = club code, or its name; `one` = named by one source only), `rs_trophy` =
the first season whose Top Scorer counts the regular season only, `titles` =
{player: [[season, club]]} from `numbers_from` (the first season there is) on, a SuproLeague title as [season, club, 'S'], `names` = theirs, `early` = the players with awards or titles who were
old enough to have played before `numbers_from` (or have no birth date): their lists here may not be their whole career.
details.json: per season with numbers, `lists` (the best five of each) and `win` = {award: [numbers]} in the order of the
rows of `index.json`; a value is [number, place or null] and is left out when we have none. Seasons before play-by-play
have no impact numbers or lists. Without a birth date a winner has no `young` number; without any birth dates there is no
`young` list.
"""
import argparse
import os
import sys

import awards
import awards_history
import clubs
import coach_pages
import coaches
import fetch_birth_dates
import fiba_seasons
import seasons
import suproleague
from page_data import DATA_DIR, load_fiba, load_games, load_impact, load_supro, write_files
from season_config import BOX_SEASONS, CURRENT_SEASON


def _numbers(award, code, club, lists, played, club_rows, born):
    """The numbers beside one winner."""
    if code is None:
        return {}
    if award == 'coach':
        r = club_rows[club]
        return {'w': r['w'], 'l': r['l'], 'finish': r['finish'],
                'rating': None if r['rating'] is None else round(r['rating'], 2) + 0.0, 'place': r['rank'], 'of': r['teams']}
    wanted = [name for name in awards.LISTS[award] if name in lists and (name != 'young' or code in born)]
    found = {name: awards.value(lists[name], code, awards.DECIMALS[name]) for name in wanted}
    first = awards.LISTS[award][0]
    if first == 'def':      # impact counts the whole season
        gp = int(played.get(code, 0))
    else:
        gp = int(lists['pir' if first == 'young' else first]['gp'].get(code, 0))     # `young` has the games of `pir`
    out = {'gp': gp, **{name: v for name, v in found.items() if v is not None}}
    if award == 'f4mvp' and 'f4' in out:
        out['pts'] = round(float(lists['f4'].at[code, 'pts']), 1)
    return out


def season_details(season, pg, rows, born, impact, names, club_rows):
    """The season's entry of details.json. rows = its winners, club_rows = {club: season row}."""
    lists = awards.season_lists(season, pg, born, impact)
    played = pg[pg['minutes'] > 0]['player_id'].value_counts()
    win = {}
    for _, award, _, code, club, *_ in rows:
        win.setdefault(award, []).append(_numbers(award, code, club, lists, played, club_rows, born))
    shown = {name: awards.top_list(t, names, awards.DECIMALS[name]) for name, t in lists.items()}
    return {'lists': {**shown, 'clubs': awards.club_list(club_rows)}, 'win': win}


def build(pg, codes, schedule, cache_dir, data_dir):
    """{file name: payload}."""
    winners = awards.winner_rows(awards_history.WINNERS)
    awards.check(winners, pg, codes)
    tg = coach_pages.add_coaches(coach_pages.team_games(pg), codes)
    played = sorted(int(s) for s in tg['season'].unique())
    team_rows = clubs.season_rows(tg, {}, CURRENT_SEASON, coach_pages.still_playing(tg, CURRENT_SEASON, schedule))
    names = clubs.player_names(pg, set(pg['player_id']))
    coach_names = coaches.coach_names(cache_dir)
    born = fetch_birth_dates.load(os.path.join(cache_dir, 'birth_dates.json'))
    if not born:
        print('WARNING no birth dates: no Rising Star numbers, and every player with honours counts as `early`')

    rows = []
    for season, award, name, code, club, _, confirmed in winners:
        stored = (coach_names if award == 'coach' else names).get(code, name)
        rows.append({'s': season, 'a': award, 'n': stored, 'c': code, 't': club, **({} if confirmed else {'one': True})})

    finals = {s: seasons.final(s, pg, tg) for s in played}
    titles = awards.titles(pg, {s: f['winner'] for s, f in finals.items() if f})
    supro = load_supro(cache_dir, clubs.USECOLS)
    if supro:       # the season of two competitions has two champions
        spg, stg = supro
        s = suproleague.SEASON
        champion = seasons.final(s, spg, stg, comp=suproleague.COMP)['winner']
        for code, won in awards.titles(spg, {s: champion}).items():
            titles[code] = sorted(titles.get(code, []) + [[*t, suproleague.COMP] for t in won], key=lambda t: t[0])
        names = {**clubs.player_names(spg, set(spg['player_id'])), **names}
        if born:
            people = suproleague.people(cache_dir)
            born = {**{c: p['born'] for c, p in people.items() if p['born']}, **born}
    details = {}
    for s in played:
        if s in awards_history.WINNERS:
            impact = load_impact(s, data_dir, ('code', 'rapm', 'drapm', 'q', 'gp'), ('rapm', 'drapm')) or None
            details[str(s)] = season_details(s, pg[pg['season'] == s], [w for w in winners if w[0] == s], born, impact, names,
                                             {t: r for t, rs in team_rows.items() for r in rs if r['season'] == s})
    first, early_born = BOX_SEASONS[0], born
    fiba = load_fiba(cache_dir, clubs.USECOLS)
    if fiba:        # the champions of FIBA's seasons
        fpg, ftg, _ = fiba
        won = {int(s): seasons.final(int(s), fpg, ftg)['winner'] for s in ftg['season'].unique()}
        for code, found in awards.titles(fpg, won).items():
            titles[code] = sorted(found + titles.get(code, []), key=lambda t: t[0])
        names = {**clubs.player_names(fpg, set(fpg['player_id'])), **names}
        first = min(won)
        if born:    # only for `early`: the numbers beside the winners stay as they are
            people = fiba_seasons.people(cache_dir)
            early_born = {**{c: p['born'] for c, p in people.items() if p['born']}, **born}
    index = {'first': awards_history.FIRST, 'numbers_from': first,
             'not_awarded': sorted(awards_history.NOT_AWARDED), 'rs_trophy': awards.RS_TROPHY, 'rows': rows, 'titles': titles,
             'names': {c: names[c] for c in titles},
             'early': awards.early({r['c'] for r in rows if r['c'] and r['a'] != 'coach'} | set(titles), early_born, first)}
    return {'index.json': index, 'details.json': details}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache-dir', default='data_cache')
    ap.add_argument('--data-dir', default=DATA_DIR)
    ap.add_argument('--out', help='default: awards/ in the data folder')
    args = ap.parse_args(argv)
    try:
        loaded = load_games(args.cache_dir, BOX_SEASONS, CURRENT_SEASON, clubs.USECOLS)
        if not loaded:
            return 0
        files = build(*loaded, args.cache_dir, args.data_dir)
    except ValueError as e:
        print(f'build_awards: {e}; nothing written', file=sys.stderr)
        return 0 if getattr(e, 'seasons', None) == [CURRENT_SEASON] else 1
    changed, removed = write_files(args.out or os.path.join(args.data_dir, 'awards'), files)
    print(f"{len(files['index.json']['rows'])} winners, {len(files['index.json']['titles'])} players with titles; "
          f'{changed} file(s) changed, {removed} removed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
