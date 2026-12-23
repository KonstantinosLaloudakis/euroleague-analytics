"""Club pages: season rows, ratings, best seasons, leaders, records and coaches of every club (pure functions).

`pg` = player-games (`USECOLS` of player_games_{S}.csv), `tg` = one row per team per game in playing order, from
`coach_pages.team_games` and `coach_pages.add_coaches`. Seasons are start years.
"""
import numpy as np
import pandas as pd

import coach_pages
from coach_pages import PLAYOFFS, STAGES

# The league expelled these clubs and annulled all their results. Their games are left out of every team result and
# kept in player totals, so those agree with the Careers pages.
VOID = {2021: {'CSK', 'UNK', 'DYR'}}
# Wins the league took off afterwards. A note only: records are the results as played.
PENALTIES = {(2022, 'PAN'): 2}
STOPPED = 2019          # the season that ended after 28 rounds, without playoffs
LAST_TOP16 = 2015       # the last season with a second group stage

RIDGE = 2               # shrinkage of the ratings
MIN_RANKED = 3          # ranked seasons a club needs for a list of best seasons
LEADERS = ['gp', 'pts', 'reb', 'ast', 'pir']
BESTS = ['pts', 'reb', 'ast', 'fg3m', 'pir']
USECOLS = coach_pages.USECOLS + ['player_id', 'player_name', 'pts', 'reb', 'ast', 'pir']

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


def season_rows(tg, standings, current, playing):
    """{team: [season row]}, newest first.

    standings = {'2011': {'RS': [{group, pos, code, ...}]}} as in final_standings.json; a team without an entry gets
    no place. playing = teams still in the `current` season. An expelled club's row has its results before they were
    annulled, without `reached`, rating, rank and place. `reached` is the furthest stage so far, also while `finish` is
    "playing". `coaches` are in order of their first game; unknown ones are left out.
    `rating` is not rounded, so that `best` can order near-ties: round it when writing."""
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
            'season': season, 'gp': len(g), 'w': w, 'l': l, 'margin': round(float(g['margin'].mean()), 2) + 0.0,
            'home': _wl(venue[venue['home']]), 'away': _wl(venue[~venue['home']]),
            'po': _wl(g[g['phase'].isin(PLAYOFFS)]), 'finish': finish,
            'reached': None if finish == 'expelled' else STAGES[g['stage'].max()], 'rating': rating.get('rating'),
            'rank': rating.get('rank'), 'teams': rating.get('teams'),
            'place': table.get('pos'), 'group': table.get('group'),
            'coaches': [{'code': c, 'gp': len(s), 'w': int(s['won'].sum())}
                        for c, s in g.dropna(subset=['coach']).groupby('coach', sort=False)],
            'penalty': PENALTIES.get((season, team))})
    return {t: rows[::-1] for t, rows in out.items()}


def open_season(tg, current):
    """The current season while it has games and no champion yet, else None."""
    g = tg[tg['season'] == current]
    return None if g.empty or (g['stage'] == STAGES.index('title')).any() else current


def best(rows, limit=5, without=None):
    """The club's best seasons, by finish and then rating; [] with fewer than MIN_RANKED seasons to rank.
    The season `without` is left out: give it `open_season`, which matters for clubs that are already eliminated."""
    ranked = [r for r in rows if r['finish'] not in UNRANKED and r['season'] != without]
    if len(ranked) < MIN_RANKED:
        return []
    ranked.sort(key=lambda r: (-ORDER[r['finish']], -r['rating'], -r['season']))
    return [r['season'] for r in ranked[:limit]]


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


def leaders(pg, team, n=10):
    """{stat: top `n` players by total at the club, [{code, name, gp, v, f, l}]}; f, l = first and last season. Annulled
    games count. On a tie the player with fewer games comes first."""
    by = pg[pg['team'] == team].groupby('player_id')
    t = by[[k for k in LEADERS if k != 'gp']].sum()
    t['gp'], t['f'], t['l'] = by.size(), by['season'].min(), by['season'].max()
    top = {k: t[t[k] > 0].sort_values([k, 'gp', 'player_id'], ascending=[False, True, True])[:n] for k in LEADERS}
    names = player_names(pg, {c for d in top.values() for c in d.index})
    return {k: [{'code': c, 'name': names[c], 'gp': int(gp), 'v': int(v), 'f': int(f), 'l': int(l)}
                for c, gp, v, f, l in zip(d.index, d['gp'], d[k], d['f'], d['l'])] for k, d in top.items()}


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
    top = {k: first(mine[(mine['minutes'] > 0) & (mine[k] > 0)], k) for k in BESTS}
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
    stage of those games, also in a season in progress. Annulled games are left out, except that a season in which the
    club itself was expelled counts as a season. current, playing: as in `season_rows`; only the coach of the club's
    latest game (with a known coach) is still playing."""
    mine = tg[tg['team'] == team]
    mine = mine[~_void(mine) | _expelled(mine)].dropna(subset=['coach'])
    now = mine[mine['season'] == current]['coach'].tail(1).tolist()
    out = []
    for code, g in mine.groupby('coach'):
        valid = counted(g)
        w, l = _wl(valid)
        finishes = [_finish(int(s), team, stage, current, playing if code in now else ())
                    for s, stage in g.groupby('season')['stage'].max().items()]
        # of a full season and a stopped one with the same rank, the full one
        out.append({'code': code, 'seasons': g['season'].nunique(), 'gp': len(valid), 'w': w, 'l': l,
                    'finish': max(finishes, key=lambda f: (ORDER[f], f != 'stopped')),
                    'reached': None if valid.empty else STAGES[valid['stage'].max()]})
    return sorted(out, key=lambda c: (-c['gp'], -c['w'], c['code']))
