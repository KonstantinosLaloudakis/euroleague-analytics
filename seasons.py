"""Season pages: final standings, format, leaders, best games and trends of every season (pure functions).

What the club pages show too (finish, rating, rank, results without annulled games) comes from `clubs`, so the pages agree.
`pg` and `tg` are those of clubs.py, of all seasons; `pg` also needs `stl` and `blk`. `rows` = `clubs.season_rows`, `tables`
= final_standings.json. Every function picks its `season` (start year) from them.

Player numbers (leaders, best games) include the annulled games of 2021-22, as on the Careers pages.
"""
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal

import pandas as pd

import clubs
import fiba_seasons
import season_formats
import series_history
import suproleague
from coach_pages import STAGES
from season_config import FIBA_SEASONS

LEADERS = ['pts', 'reb', 'ast', 'stl', 'blk', 'pir']        # per game; `impact` comes with them
EXPELLED = 'expelled'
DECIMALS = 5        # of the trend numbers, as in the league history: rounded here and again on the page they could differ


def _rating(r):
    """The rating as the club pages show it."""
    return None if r.get('rating') is None else round(r['rating'], 2) + 0.0


# ── Teams ────────────────────────────────────────────────────────────────────

def teams(season, rows):
    """The season's rows with their `code`, best rating first and expelled clubs last."""
    found = [{'code': t, **r} for t, rs in rows.items() for r in rs if r['season'] == season]
    return sorted(found, key=lambda r: (r['rating'] is None, -(r['rating'] or 0), r['code']))


def ratings(season, rows):
    """[{code, rating, rank, w, l, finish}] of all teams with a rating, best first; w and l = all games as played."""
    return [{'code': r['code'], 'rating': _rating(r), **{k: r[k] for k in ('rank', 'w', 'l', 'finish')}}
            for r in teams(season, rows) if r['rating'] is not None]


def standings(season, tables, rows):
    """{'RS': [{group, rows}], 'TS': [...], 'expelled': [{code, w, l}]}: one table per group with the official places, wins
    and losses. `group` is None for a single table. `penalty` = wins the league took off (they are missing in `w`), in the
    regular season only. Expelled clubs are in no table; theirs are the results before they were annulled."""
    by = {r['code']: r for r in teams(season, rows)}
    out = {'RS': [], 'TS': []}
    for phase, found in out.items():
        groups = {}
        for e in tables.get(str(season), {}).get(phase, []):
            r = by.get(e['code'], {})
            if r.get('finish') != EXPELLED:
                groups.setdefault(e['group'], []).append({
                    **{k: e[k] for k in ('code', 'pos', 'w', 'l')}, 'finish': r.get('finish'), 'rating': _rating(r),
                    'rank': r.get('rank'), 'penalty': r.get('penalty') if phase == 'RS' else None})
        found += [{'group': g if len(groups) > 1 or phase == 'TS' else None, 'rows': sorted(groups[g], key=lambda r: r['pos'])}
                  for g in sorted(groups)]
    gone = sorted((r for r in by.values() if r['finish'] == EXPELLED), key=lambda r: (-r['w'], r['l'], r['code']))
    return {**out, 'expelled': [{k: r[k] for k in ('code', 'w', 'l')} for r in gone]}


def format_facts(season, tables, series, playin=(), comp=None):
    """{teams, groups, top16, playin, qf, final_four}, and `r16` where there was a round of 16 series. teams = all that started the
    season, expelled clubs too; None without a table. groups = regular-season tables, 1 = everybody in one. The playoffs are described once `series` (the season's
    entries of docs/data/series) has any; played play-in games (`playin`) show there is a play-in before that."""
    table = tables.get(str(season), {})
    regular = table.get('RS', [])
    formats = {}
    for e in series.values():
        formats.setdefault(e['round'], e['format'])
    return {**({'r16': formats['r16']} if 'r16' in formats else {}),
            'teams': len({r['code'] for r in regular} | clubs.VOID.get(season, set())) if regular else None,
            'groups': len({r['group'] for r in regular}), 'top16': bool(table.get('TS')),
            'playin': bool(playin) or bool(series) and season >= clubs.FIRST_PLAYIN,
            'qf': formats.get('qf'),
            'final_four': season_formats.has_final_four(season, comp) and bool({'sf', 'final'} & set(formats))}


# ── Playoffs ─────────────────────────────────────────────────────────────────

ROUNDS = ['pi', 'r16', 'qf', 'sf', 'third', 'final']       # in the order they are played
LABELS = {'r16': 'Round of 16', 'qf': 'Quarterfinal', 'sf': 'Semifinal', 'third': 'Third-place game',
          'final': 'Final'}     # for an entry without one


def _one_game(line, g):
    return {**line, 'home': g['home'], 'away': g['away'], 'score': [g['home_score'], g['away_score']], 'winner': g['winner'],
            'best_of': 1, 'gamecode': g['gamecode'], 'date': g['date']}


def playoffs(series, playin):
    """One line per series, first round first: [{id, round, label, home, away, score, winner, best_of, gamecode, date}].

    series = entries of docs/data/series/{S}.json; playin = the play-in games (`series_history.game_rows`), which have no
    series, so their `id` is None. score = wins, or points when it was one game (`best_of` 1); only then there is a gamecode
    and a date. home = the host of game 1. winner is None while a series goes on."""
    out = [_one_game({'id': None, 'round': 'pi', 'label': 'Play-in'}, g) for g in playin]
    for e in series:
        line = {'id': e['id'], 'round': e['round'], 'label': e.get('label') or LABELS[e['round']]}
        if e['format'] == 'single_game':
            out.append(_one_game(line, {**e['games'][0], 'winner': e['winner']}))
        else:
            out.append({**line, 'home': e['high_seed']['team'], 'away': e['low_seed']['team'],
                        'score': [e['wins']['high'], e['wins']['low']], 'winner': e['winner'],
                        'best_of': int(e['format'].rsplit('_', 1)[1]), 'gamecode': None, 'date': None})
    return sorted(out, key=lambda r: (ROUNDS.index(r['round']), r['id'] or ''))


def notes(season, rows, forfeits=(), comp=None, no_box=None):
    """What the page has to explain: {'key': 'stopped'}, {'key': 'annulled', 'teams'} (expelled clubs),
    {'key': 'penalty', 'team', 'wins'} (wins the league took off), {'key': 'forfeit', 'games'} (games not played,
    [{gamecode, home, away, score}]; they are in the standings only) and {'key': 'split_europe'}.

    comp = 'S': the SuproLeague's page has {'key': 'supro_missing'} (no PIR, starters or coaches in its data) and
    {'key': 'no_team_figures', 'teams'} (`suproleague.NO_TEAM_FIGURES`) instead.

    A page of FIBA's seasons has {'key': 'fiba', 'renamed'} (the season from which the competition was called the
    EuroLeague), {'key': 'fiba_missing'}, {'key': 'incomplete', 'team', 'why'} per club with a missing log
    (`fiba_seasons.INCOMPLETE`), {'key': 'no_box', 'team', 'games'} (`no_box` = (club, games of it without a box score))
    and {'key': 'two_stages'} where the tables count two group stages."""
    if season in FIBA_SEASONS and not comp:
        return ([{'key': 'fiba', 'renamed': season_formats.FIBA_RENAMED}, {'key': 'fiba_missing'}]
                + [{'key': 'incomplete', 'team': team, 'why': why}
                   for (s, team), why in sorted(fiba_seasons.INCOMPLETE.items()) if s == season]
                + ([{'key': 'no_box', 'team': no_box[0], 'games': no_box[1]}] if no_box else [])
                + ([{'key': 'two_stages'}] if season in season_formats.FIBA_ROUND_OF_16 else []))
    if comp:
        gaps = sorted(r['code'] for r in teams(season, rows) if r['code'] in suproleague.NO_TEAM_FIGURES)
        return [{'key': 'supro_missing'}] + ([{'key': 'no_team_figures', 'teams': gaps}] if gaps else [])
    mine = sorted(teams(season, rows), key=lambda r: r['code'])
    gone = [r['code'] for r in mine if r['finish'] == EXPELLED]
    return ([{'key': 'stopped'}] if season == clubs.STOPPED else []) + ([{'key': 'annulled', 'teams': gone}] if gone else []) \
        + [{'key': 'penalty', 'team': r['code'], 'wins': r['penalty']} for r in mine if r['penalty']] \
        + ([{'key': 'forfeit', 'games': list(forfeits)}] if forfeits else []) \
        + ([{'key': 'split_europe'}] if season == season_formats.SPLIT_EUROPE else [])


# ── Players ──────────────────────────────────────────────────────────────────

def _average(total, games):
    """One decimal; an exact half goes to the even digit, as in the league's averages on the Careers pages."""
    return float((Decimal(int(total)) / int(games)).quantize(Decimal('0.1'), ROUND_HALF_EVEN))


def min_gp(tg, season):
    """Games a player needs to be a season leader: half of the most games any club played, annulled ones included. None
    without games."""
    most = tg[tg['season'] == season].groupby('team').size().max()
    return None if most != most else int(most + 1) // 2


def _qualified(pg, tg, season):
    """Totals, the games that have each figure (`with_{figure}`) and games played (`gp`) of the players with `min_gp`
    games."""
    by = pg[pg['season'] == season].groupby('player_id')
    t = by[LEADERS].sum().join(by[LEADERS].count().add_prefix('with_')).assign(gp=by.size())
    return t[t['gp'] >= (min_gp(tg, season) or 0)]


def _enough(t, stat, season, least):
    """In FIBA's seasons, where games miss figures, only the players with `least` games that have `stat`."""
    return t[t[f'with_{stat}'] >= least] if season in FIBA_SEASONS else t


def leaders(pg, tg, impact, season, n=10):
    """{stat: top `n`, [{code, name, team, teams, gp, v}]} for LEADERS (per game) and `impact`.

    A player needs `min_gp` games, for whichever club (in FIBA's seasons `min_gp` games that have the figure); v is over
    those of them that have the figure, and a row where that is not all of them has `have`: {stat: games}. On a tie more games come first. `teams` starts
    with his main club: the one he played most games for, the later one if level. impact = the rows of the season's impact
    file; they also need its own mark (`q`)."""
    g = pg[pg['season'] == season].sort_values(['date', 'gamecode'], kind='stable', ignore_index=True)
    if g.empty:
        return {k: [] for k in LEADERS + ['impact']}
    spells = {}
    for (code, team), s in g.groupby(['player_id', 'team']):
        spells.setdefault(code, []).append((-len(s), -s.index.max(), team))
    clubs_of = {code: [t for _, _, t in sorted(found)] for code, found in spells.items()}
    t = _qualified(pg, tg, season)

    top = {}
    for k in LEADERS:
        by = _enough(t[t[k] > 0], k, season, min_gp(tg, season)).assign(v=lambda d: d[k] / d[f'with_{k}']).sort_values(['v', 'gp', 'player_id'],
                                                                             ascending=[False, False, True])
        top[k] = [(c, gp, _average(total, have), {} if have == gp else {'have': {k: int(have)}})
                  for c, gp, total, have in zip(by.index[:n], by['gp'], by[k], by[f'with_{k}'])]
    rated = [(r['code'], t.at[r['code'], 'gp'], r['rapm']) for r in impact if r['q'] and r['code'] in t.index]
    top['impact'] = [(*r, {}) for r in sorted(rated, key=lambda r: (-r[2], -r[1], r[0]))[:n]]
    names = clubs.player_names(pg, {r[0] for found in top.values() for r in found})
    return {k: [{'code': c, 'name': names[c], 'team': clubs_of[c][0], 'teams': clubs_of[c], 'gp': int(games), 'v': float(v),
                 **have} for c, games, v, have in found] for k, found in top.items()}


def scorers(pg, tg, season):
    """The scoring leader as in `leaders`, or all of them when several have exactly the same average."""
    t = _enough(_qualified(pg, tg, season), 'pts', season, min_gp(tg, season))
    average = t['pts'] / t['with_pts']
    return leaders(pg, tg, [], season, int((average == average.max()).sum()))['pts']


def best_games(pg, season, n=5, comp=None):
    """{stat: the `n` highest single games, [{code, name, team, opp, home, v, gamecode, date, score: [own, opponent's]}]}, the
    earlier one first on a tie. The SuproLeague (comp = 'S') and FIBA's seasons have no PIR, so that list is empty and
    every row has `pir`: None."""
    no_pir = bool(comp) or season in FIBA_SEASONS
    played = (pg['minutes'] > 0) | pg['minutes'].isna()      # empty = the minutes of the game are unknown
    g = pg[(pg['season'] == season) & played]
    top = {k: g[g[k] > 0].sort_values([k, 'date', 'gamecode', 'player_id'], ascending=[False, True, True, True])[:n]
           for k in clubs.BESTS}
    names = clubs.player_names(pg, {c for d in top.values() for c in d['player_id']})
    return {k: [{'code': r['player_id'], 'name': names[r['player_id']], 'team': r['team'], 'opp': r['opp'], 'home': bool(r['home']),
                 'v': int(r[k]), 'gamecode': int(r['gamecode']), 'date': r['date'], 'score': [int(r['team_pts']), int(r['opp_pts'])],
                 **({'pir': None} if no_pir else {})}
                for r in d.to_dict('records')] for k, d in top.items()}


# ── The league ───────────────────────────────────────────────────────────────

def shown(v):
    """The number as a page shows it with one decimal (toFixed)."""
    return Decimal(v).quantize(Decimal('0.1'), ROUND_HALF_UP)


def _shots(games, totals):
    """(a row per team-game of `games` with the two- and three-pointers tried of its official total, whether the game
    has the totals of both teams)."""
    team_games = games.drop_duplicates(['season', 'gamecode', 'team'])
    tried = totals.set_index(['season', 'gamecode', 'team'])[['fg2a', 'fg3a']].reindex(
        pd.MultiIndex.from_frame(team_games[['season', 'gamecode', 'team']]))
    return tried, tried.notna().all(axis=1).groupby(level=['season', 'gamecode']).transform('all').astype(bool)


def left_out(pg, totals):
    """{season: the regular-season and Top 16 games `trend` leaves out of fg3_rate}, for seasons with some totals."""
    games = pg[pg['season'].isin(totals['season'].unique()) & pg['phase'].isin(series_history.EARLIER)]
    _, whole = _shots(games, totals)
    gone = whole[~whole].index.droplevel('team').unique()
    return {int(s): int(n) for s, n in gone.get_level_values('season').value_counts().items()}


def trend(season, pace_league, pg, totals):
    """{pace, pts, fg3_rate}, each {v, prev, diff}: the season, the one before (None without it) and the difference between
    the two as shown with one decimal. pace_league = `league` of pace.json; totals = `team_totals.frame`.

    A season pace.json lacks has no pace, and its points a game (per team) come from the box scores. fg3_rate = threes per
    100 shots tried, from the official totals as on How the Game Changed: a game that lacks one team's totals is left out,
    and a season without any has none. Points and threes are those of the regular season and Top 16. FIBA's seasons have
    no trend and no league season is compared with one, also when `pg` has their rows."""
    pg = pg[~pg['season'].isin(FIBA_SEASONS)]
    pace = {r['season']: r for r in pace_league}
    games = pg[pg['season'].isin([season - 1, season]) & pg['phase'].isin(series_history.EARLIER)]
    team_games = games.drop_duplicates(['season', 'gamecode', 'team'])
    scored = team_games.groupby('season')['team_pts'].mean()

    def points(s):
        v = pace.get(s, {}).get('pts_per_game')
        return round(float(scored[s]), DECIMALS) if v is None and s in scored else v
    tried, whole = _shots(games, totals)
    share = {int(s): round(float(100 * r['fg3a'] / (r['fg2a'] + r['fg3a'])), DECIMALS)
             for s, r in tried[whole].groupby(level='season').sum().iterrows() if r['fg2a'] + r['fg3a'] > 0}

    def change(value):
        v, prev = value(season), value(season - 1)
        return {'v': v, 'prev': prev, 'diff': None if None in (v, prev) else float(shown(v) - shown(prev)) + 0.0}
    return {'pace': change(lambda s: pace.get(s, {}).get('pace')), 'pts': change(points),
            'fg3_rate': change(share.get)}


def status(season, tg, current):
    """'stopped', 'playing' (the current season until it has a champion, also before its first game) or 'done'."""
    if season == clubs.STOPPED:
        return 'stopped'
    over = ((tg['season'] == season) & (tg['stage'] == STAGES.index('title'))).any()
    return 'playing' if season == current and not over else 'done'


def final(season, pg, tg, comp=None):
    """{winner, loser, score: [winner's, loser's], date, gamecode, ot (overtimes)}; None while there was no final. For a
    final series the score is its wins, `best_of` is added and the rest is of the deciding game."""
    won = tg[(tg['season'] == season) & (tg['stage'] == STAGES.index('title'))]
    if won.empty:
        return None
    r = won.iloc[-1]        # a final series has a row per game, in playing order
    need = season_formats.wins_needed(season, 'final', comp)
    if need:
        w = int(won['won'].sum())
        return {'winner': r['team'], 'loser': r['opp'], 'score': [w, len(won) - w], 'date': r['date'],
                'gamecode': int(r['gamecode']), 'ot': int(r['ot']), 'best_of': 2 * need - 1}
    box = pg[(pg['season'] == season) & (pg['gamecode'] == r['gamecode']) & (pg['team'] == r['team'])].iloc[0]
    return {'winner': r['team'], 'loser': r['opp'], 'score': [int(box['team_pts']), int(box['opp_pts'])], 'date': r['date'],
            'gamecode': int(r['gamecode']), 'ot': int(r['ot'])}


def index_row(season, tg, rows, final, leaders, current, comp=None):
    """The season's line in the list of seasons. final, leaders: from the functions above. teams = all that started the
    season; games = those that count."""
    mine = teams(season, rows)
    scorer = next(iter(leaders['pts']), None)
    return {'season': season, **({'comp': comp} if comp else {}), 'status': status(season, tg, current),
            'champion': final and final['winner'], 'runner_up': final and final['loser'], 'score': final and final['score'], 'teams': len(mine),
            'games': int(clubs.counted(tg[tg['season'] == season])['gamecode'].nunique()),
            'scorer': scorer and {k: scorer[k] for k in ('code', 'name', 'team', 'v')},
            'top': next(({'code': r['code'], 'rating': _rating(r)} for r in mine if r['rating'] is not None), None)}
