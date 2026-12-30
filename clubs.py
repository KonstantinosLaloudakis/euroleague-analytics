"""Club pages: season rows, ratings, best seasons, leaders, records and coaches of every club (pure functions).

`pg` = player-games (`USECOLS` of player_games_{S}.csv), `tg` = one row per team per game in playing order, from
`coach_pages.team_games` and `coach_pages.add_coaches`. Seasons are start years.
"""
import numpy as np
import pandas as pd

import coach_pages
from coach_pages import PLAYOFFS, STAGES
from player_games import unknown_starters
from season_formats import LAST_TOP16, SERIES_FINAL

# The league expelled these clubs and annulled all their results. Their games are left out of every team result and
# kept in player totals, so those agree with the Careers pages.
VOID = {2021: {'CSK', 'UNK', 'DYR'}}
# Wins the league took off afterwards. A note only: records are the results as played.
PENALTIES = {(2022, 'PAN'): 2}
STOPPED = 2019          # the season that ended after 28 rounds, without playoffs
FIRST_PLAYIN = 2023     # the first season with a play-in before the playoffs

RIDGE = 2               # shrinkage of the ratings
MIN_RANKED = 3          # ranked seasons a club needs for a list of best seasons
LEADERS = ['gp', 'pts', 'reb', 'ast', 'pir']
BESTS = ['pts', 'reb', 'ast', 'fg3m', 'pir']
USECOLS = coach_pages.USECOLS + ['player_id', 'player_name', 'pts', 'reb', 'pir']

# team stat -> is the highest value ranked first? For pace that is only an order, neither end is better.
STATS = {'ortg': True, 'drtg': False, 'pace': True, 'fg3_rate': True, 'efg': True, 'opp_efg': False, 'tov_rate': False,
         'opp_tov_rate': True, 'oreb_rate': True, 'dreb_rate': True, 'fta_rate': True, 'opp_fta_rate': False}
NOT_SHARES = ('ortg', 'drtg', 'pace')

# `finish` values, lowest first. A stopped season ranks as a regular season.
ORDER = {'expelled': -2, 'playing': -1, 'stopped': STAGES.index('rs'), **{s: i for i, s in enumerate(STAGES)}}
UNRANKED = ('playing', 'expelled')


# ── Annulled games ───────────────────────────────────────────────────────────

def is_void(season, team, opp):
    """Was the game annulled?"""
    return bool({team, opp} & VOID.get(season, set()))


def _expelled(tg):
    """Mask of the rows of expelled clubs."""
    mask = pd.Series(False, index=tg.index)
    for season, codes in VOID.items():
        mask |= (tg['season'] == season) & tg['team'].isin(codes)
    return mask


def _void(tg):
    """Mask of the rows of annulled games: `is_void` for a whole frame."""
    return _expelled(tg) | _expelled(tg[['season', 'opp']].rename(columns={'opp': 'team'}))


def counted(tg):
    """`tg` without annulled games."""
    return tg[~_void(tg)]


# ── Ratings ──────────────────────────────────────────────────────────────────

def ratings(tg):
    """{(season, team): {rating, rank, teams}}: points per game better than an average team of that season, for the
    opponents met and the venue. The rating is not rounded.

    The home edge is the season's mean home margin outside the Final Four (one neutral venue). With y = the margin
    without it, r solves (X'X + RIDGE I) r = X'y over team-game rows, +1 for the team and -1 for the opponent."""
    out = {}
    for season, g in counted(tg).groupby('season'):
        venue = g['phase'] != 'FF'
        edge = g.loc[venue & g['home'], 'margin'].mean() if venue.any() else 0.0
        y = g['margin'] - np.where(venue, np.where(g['home'], edge, -edge), 0.0)
        teams = sorted(set(g['team']) | set(g['opp']))
        at = {t: i for i, t in enumerate(teams)}
        x = np.zeros((len(g), len(teams)))
        x[np.arange(len(g)), g['team'].map(at)] = 1
        x[np.arange(len(g)), g['opp'].map(at)] = -1
        r = np.linalg.solve(x.T @ x + RIDGE * np.eye(len(teams)), x.T @ y.to_numpy())
        level = r.round(9)          # equal but for floating-point noise = the same rank
        for t, i in at.items():
            out[(int(season), t)] = {'rating': float(r[i]), 'rank': int((level > level[i]).sum()) + 1,
                                     'teams': len(teams)}
    return out


# ── Seasons ──────────────────────────────────────────────────────────────────

def _wl(g):
    w = int(g['won'].sum())
    return [w, len(g) - w]


def _finish(season, team, stage, current, playing):
    """How the season ended for a team that got to `stage` (index into STAGES)."""
    if team in VOID.get(season, ()):
        return 'expelled'
    if season == STOPPED:
        return 'stopped'
    if season == current and team in playing:
        return 'playing'
    return STAGES[stage]


def season_rows(tg, standings, current, playing, comp=None):
    """{team: [season row]}, newest first.

    standings = {'2011': {'RS': [{group, pos, code, ...}]}} as in final_standings.json; a team without an entry gets
    no place. playing = teams still in the `current` season. An expelled club's row has its results before they were
    annulled, without `reached`, rating, rank and place. `reached` is the furthest stage so far, also while `finish` is
    "playing". `coaches` are in order of their first game; unknown ones are left out.
    `rating` is not rounded, so that `best` can order near-ties: round it when writing.
    comp = 'S': `tg` and `standings` are the SuproLeague's alone, and every row says so."""
    rated = ratings(tg)
    place = {(int(s), r['code']): r for s, phases in standings.items() for r in phases.get('RS', [])}
    out = {}
    for (season, team), g in tg[~_void(tg) | _expelled(tg)].groupby(['season', 'team']):
        season = int(season)
        finish = _finish(season, team, g['stage'].max(), current, playing)
        venue = g[g['phase'] != 'FF']
        rating = rated.get((season, team), {})
        table = place.get((season, team), {}) if finish != 'expelled' else {}
        w, l = _wl(g)
        out.setdefault(team, []).append({
            'season': season, **({'comp': comp} if comp else {}), 'gp': len(g), 'w': w, 'l': l,
            'margin': round(float(g['margin'].mean()), 2) + 0.0,
            'home': _wl(venue[venue['home']]), 'away': _wl(venue[~venue['home']]),
            'po': _wl(g[g['phase'].isin(PLAYOFFS)]), 'finish': finish,
            'reached': None if finish == 'expelled' else STAGES[g['stage'].max()], 'rating': rating.get('rating'),
            'rank': rating.get('rank'), 'teams': rating.get('teams'),
            'place': table.get('pos'), 'group': table.get('group'),
            'coaches': [{'code': c, 'gp': len(s), 'w': int(s['won'].sum())}
                        for c, s in g.dropna(subset=['coach']).groupby('coach', sort=False)],
            'penalty': PENALTIES.get((season, team))})
    return {t: rows[::-1] for t, rows in out.items()}


def regular_records(tg, season):
    """{team: [wins, losses]} of the regular season alone, without annulled games."""
    g = counted(tg[(tg['season'] == season) & (tg['phase'] == 'RS')])
    return {t: _wl(rows) for t, rows in g.groupby('team')}


def open_season(tg, current):
    """The current season while it has games and no champion yet, else None."""
    g = tg[tg['season'] == current]
    return None if g.empty or (g['stage'] == STAGES.index('title')).any() else current


def best(rows, limit=5, without=None):
    """The club's best seasons, by finish and then rating; [] with fewer than MIN_RANKED seasons to rank.
    Two ratings of different competitions are each against their own field: with the same finish the newer season of
    the two comes first. The season `without` is left out: give it `open_season`, which matters for clubs that are already eliminated."""
    ranked = [r for r in rows if r['finish'] not in UNRANKED and r['season'] != without]
    if len(ranked) < MIN_RANKED:
        return []
    ranked.sort(key=lambda r: (-ORDER[r['finish']], -r['rating'], -r['season']))
    out = [r for r in ranked if not r.get('comp')]
    for r in (r for r in ranked if r.get('comp')):        # before the first season of its finish that is older
        key = (ORDER[r['finish']], r['season'])
        at = next((i for i, o in enumerate(out) if (ORDER[o['finish']], o['season']) < key), len(out))
        out.insert(at, r)
    return [r['season'] for r in out[:limit]]


def totals(rows):
    """Sums over the season rows. An expelled season counts as a season, its results do not. A Final Four counts as soon
    as the club has played in it."""
    valid = [r for r in rows if r['finish'] != 'expelled']

    def reached(stage):
        return sum(ORDER[r['reached']] >= ORDER[stage] for r in valid)
    return {'seasons': len(rows), **{k: sum(r[k] for r in valid) for k in ('gp', 'w', 'l')},
            'po': [sum(r['po'][i] for r in valid) for i in (0, 1)],
            'ff': reached('ff'), 'finals': reached('final'), 'titles': reached('title')}


# ── Players ──────────────────────────────────────────────────────────────────

def player_names(pg, codes):
    """{player: name in the latest game}, with any club: the spelling can change, even within a season."""
    g = pg[pg['player_id'].isin(codes)].sort_values(['date', 'gamecode'], kind='stable')
    return g.groupby('player_id')['player_name'].last().to_dict()


def _have(counts, games):
    """{'have': {figure: the games that have it}} for the figures that miss some of the `games` but not all, {} when
    none does: such a figure is per that many games."""
    some = {k: int(c) for k, c in counts.items() if 0 < c < games}
    return {'have': some} if some else {}


def leaders(pg, team, n=10):
    """{stat: top `n` players by total at the club, [{code, name, gp, v, f, l}]}; f, l = first and last season of the
    games that have the figure. Annulled games count. On a tie the player with fewer games comes first. A game without a PIR (the SuproLeague's and FIBA's)
    is not among the games of the PIR list. A row of another total that misses some of the player's games has `have`
    (`_have`)."""
    mine = pg[pg['team'] == team]
    by = mine.groupby('player_id')
    figures = [k for k in LEADERS if k != 'gp']
    t = by[figures].sum()
    found = by[[k for k in figures if k != 'pir']].count()
    t['gp'] = by.size()
    span = {k: (mine if k == 'gp' else mine[mine[k].notna()]).groupby('player_id')['season'].agg(['min', 'max'])
            for k in LEADERS}
    games = {k: 'gp' for k in LEADERS}
    games['pir'], t['with_pir'] = 'with_pir', by['pir'].count()
    top = {k: t[t[k] > 0].sort_values([k, games[k], 'player_id'], ascending=[False, True, True])[:n] for k in LEADERS}
    names = player_names(pg, {c for d in top.values() for c in d.index})
    return {k: [{'code': c, 'name': names[c], 'gp': int(gp), 'v': int(v), 'f': int(span[k].at[c, 'min']),
                 'l': int(span[k].at[c, 'max']), **(_have({k: found.at[c, k]}, gp) if k in found else {})}
                for c, gp, v in zip(d.index, d[games[k]], d[k])] for k, d in top.items()}


# ── Records ──────────────────────────────────────────────────────────────────

def _game(r):
    """A game from the club's side; score = [own points, opponent's points]."""
    return {'season': int(r['season']), 'gamecode': int(r['gamecode']), 'date': r['date'], 'opp': r['opp'],
            'home': bool(r['home']), 'score': [int(r['team_pts']), int(r['opp_pts'])]}


def _longest_run(g, won):
    """The longest run of wins (or losses), the first one on a tie: {n, from: game, to: game}; None without any."""
    top, start = None, None
    for i, w in enumerate(g['won']):
        if w != won:
            start = None
            continue
        start = i if start is None else start
        if top is None or i - start > top[1] - top[0]:
            top = (start, i)
    return top and {'n': top[1] - top[0] + 1, 'from': _game(g.iloc[top[0]]), 'to': _game(g.iloc[top[1]])}


def records(pg, tg, team):
    """The club's single-game records and longest runs, the earliest one on a tie; None where there is none.

    Team records and runs use counted games; a run goes on over the summer. Player bests include annulled games."""
    mine = pg[pg['team'] == team].sort_values(['season', 'date', 'gamecode'], kind='stable')
    points = mine.drop_duplicates(['season', 'gamecode'])[['season', 'gamecode', 'team_pts', 'opp_pts']]
    g = counted(tg[tg['team'] == team]).merge(points, on=['season', 'gamecode'], how='left')
    wins, losses = g[g['won']], g[~g['won']]

    def first(d, col, high=True):
        return None if d.empty else d.loc[d[col].idxmax() if high else d[col].idxmin()]

    def game(*args):
        r = first(*args)
        return None if r is None else _game(r)
    played = (mine['minutes'] > 0) | mine['minutes'].isna()      # empty = the minutes of the game are unknown
    top = {k: first(mine[played & (mine[k] > 0)], k) for k in BESTS}
    names = player_names(pg, {r['player_id'] for r in top.values() if r is not None})
    return {'biggest_win': game(wins, 'margin'), 'biggest_loss': game(losses, 'margin', False),
            'most_points': game(g, 'team_pts'), 'fewest_allowed': game(g, 'opp_pts', False),
            'win_run': _longest_run(g, True), 'loss_run': _longest_run(g, False),
            'players': {k: None if r is None else {'code': r['player_id'], 'name': names[r['player_id']],
                                                   'v': int(r[k]), **_game(r)} for k, r in top.items()}}


# ── Coaches ──────────────────────────────────────────────────────────────────

def coaches_at(tg, team, current=None, playing=()):
    """The club's head coaches, most games first: [{code, seasons, gp, w, l, finish, reached}].

    `seasons` = how many; `finish` = the best finish with the club, from the coach's own games; `reached` = the furthest
    stage of those games, also in a season in progress. `finish_season` = SERIES_FINAL where a Top 16, playoffs or Final Four finish
    was reached only in that season, which had its own words for them. Annulled games are left out, except that a season in which the
    club itself was expelled counts as a season. current, playing: as in `season_rows`; only the coach of the club's
    latest game (with a known coach) is still playing."""
    mine = tg[tg['team'] == team]
    mine = mine[~_void(mine) | _expelled(mine)].dropna(subset=['coach'])
    now = mine[mine['season'] == current]['coach'].tail(1).tolist()
    out = []
    for code, g in mine.groupby('coach'):
        valid = counted(g)
        w, l = _wl(valid)
        finishes = [(int(s), _finish(int(s), team, stage, current, playing if code in now else ()))
                    for s, stage in g.groupby('season')['stage'].max().items()]
        # of a full season and a stopped one with the same rank, the full one
        best = max((f for _, f in finishes), key=lambda f: (ORDER[f], f != 'stopped'))
        out.append({'code': code, 'seasons': g['season'].nunique(), 'gp': len(valid), 'w': w, 'l': l, 'finish': best,
                    'reached': None if valid.empty else STAGES[valid['stage'].max()]})
        if best in ('ts', 'po', 'ff') and {s for s, f in finishes if f == best} == {SERIES_FINAL}:
            out[-1]['finish_season'] = SERIES_FINAL
    return sorted(out, key=lambda c: (-c['gp'], -c['w'], c['code']))


# ── Team-season pages ────────────────────────────────────────────────────────

GAME = ['season', 'gamecode', 'team']


def _pct(made, attempts):
    return round(100 * float(made) / float(attempts), 1) if attempts else None


def rosters(pg):
    """{(season, team): [player]}, most minutes first: totals of all games for the team, annulled ones included; fg2,
    fg3 and ft are percentages, None without an attempt. A total is None when no game of the player has the figure; a
    row whose minutes miss a game has `min_gp` = the games they are summed over, and one with another total that misses
    some has `have` (`_have`). pg also needs `stl` and `blk`. shared = the player also played for another team that
    season. gs = None when it is not known for one of the player's games whether they started it
    (`player_games.unknown_starters`)."""
    totalled = ['pts', 'reb', 'ast', 'stl', 'tov', 'blk', 'pir']
    sums = ['minutes'] + totalled + ['fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta']
    names = player_names(pg, set(pg['player_id']))
    teams = pg.groupby(['season', 'player_id'])['team'].nunique()
    t = pg.assign(_unknown=unknown_starters(pg)).groupby(['season', 'team', 'player_id']).agg(
        gp=('gamecode', 'size'), gs=('starter', 'sum'), unknown=('_unknown', 'any'),
        with_min=('minutes', 'count'), **{f'with_{k}': (k, 'count') for k in totalled},
        **{k: (k, 'sum') for k in sums}).reset_index()
    out = {}
    for r in t.sort_values(['minutes', 'player_id'], ascending=[False, True]).to_dict('records'):
        code = r['player_id']
        out.setdefault((r['season'], r['team']), []).append({
            'code': code, 'name': names[code], 'gp': r['gp'], 'gs': None if r['unknown'] else int(r['gs']),
            'min': round(r['minutes'], 1) if r['with_min'] else None,
            **({'min_gp': int(r['with_min'])} if r['with_min'] < r['gp'] else {}),
            **{k: int(r[k]) if r[f'with_{k}'] else None for k in totalled},
            **_have({k: r[f'with_{k}'] for k in totalled}, r['gp']),
            'fg2': _pct(r['fg2m'], r['fg2a']), 'fg3': _pct(r['fg3m'], r['fg3a']), 'ft': _pct(r['ftm'], r['fta']),
            'shared': bool(teams[r['season'], code] > 1)})
    return out


def top_player(roster):
    """The player with the highest total PIR, of points where nobody has a PIR, fewer games first on a tie:
    {code, name, pts, pir}, both per game."""
    by = 'pts' if all(p['pir'] is None for p in roster) else 'pir'
    p = min(roster, key=lambda p: (-(p[by] or 0), p['gp'], p['code']))
    return {'code': p['code'], 'name': p['name'],
            **{k: None if p[k] is None else round(p[k] / p.get('have', {}).get(k, p['gp']), 1) for k in ('pts', 'pir')}}


def team_stats(tg):
    """{(season, team): {stat: {v, rank, teams}}} for STATS: means over the games, as in `coach_pages.styles`, so they
    differ a little from a season's totals. Ratings and pace as in `coach_pages.team_games`, all others in percent (eFG;
    turnovers per possession; rebounds taken at that basket; free throws and three-pointers tried per shot tried).

    Counted games only; an expelled club has the values of the games it played and no ranks. Equal values share a rank.
    A team without shooting figures in any game (`coach_pages.team_games` with `comp`) has no values at all."""
    other = tg[GAME + ['efg', 'tov_rate', 'oreb_rate', 'fta_rate']].rename(columns=lambda c: c if c in GAME else f'opp_{c}')
    t = tg.merge(other.rename(columns={'team': 'opp'}), on=['season', 'gamecode', 'opp'], how='left')
    t['dreb_rate'] = 1 - t['opp_oreb_rate']
    v = t[~_void(t) | _expelled(t)].groupby(['season', 'team'])[list(STATS)].mean()
    v[[k for k in STATS if k not in NOT_SHARES]] *= 100
    v.loc[t.groupby(['season', 'team'])['efg'].count().reindex(v.index) == 0] = np.nan
    valid = v[~_expelled(v.reset_index()).to_numpy()].round(9)      # equal but for floating-point noise = the same rank
    by = valid.groupby('season')
    ranks = pd.DataFrame({k: by[k].rank(method='min', ascending=not high) for k, high in STATS.items()}).reindex(v.index)
    teams = by.transform('count').reindex(v.index)

    def stat(key, k):
        x, rank = v.at[key, k], ranks.at[key, k]
        ranked = pd.notna(rank)
        return {'v': round(float(x), 1) + 0.0 if pd.notna(x) else None, 'rank': int(rank) if ranked else None,
                'teams': int(teams.at[key, k]) if ranked else None}
    return {key: {k: stat(key, k) for k in STATS} for key in v.index}


def game_lists(pg, tg):
    """{(season, team): [game]} in playing order, annulled games marked `void`. pg also needs `round`."""
    points = pg.drop_duplicates(GAME)[GAME + ['round', 'team_pts', 'opp_pts']]
    t = tg.assign(void=_void(tg)).merge(points, on=GAME, how='left')
    out = {}
    for r in t.to_dict('records'):
        out.setdefault((r['season'], r['team']), []).append({
            'gc': r['gamecode'], 'date': r['date'], 'phase': r['phase'], 'round': None if pd.isna(r['round']) else int(r['round']),
            'opp': r['opp'], 'home': r['home'], 'pf': int(r['team_pts']), 'pa': int(r['opp_pts']), 'won': r['won'],
            'ot': r['ot'], 'void': r['void']})
    return out
