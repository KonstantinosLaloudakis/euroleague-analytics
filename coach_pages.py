"""Coach pages: career records, style of play and the new-coach bounce (pure functions).

Everything starts from `team_games` (one row per team per game, from the player box scores and the official team totals)
with the coach codes added by `add_coaches`. An unknown coach is None: the game counts for the teams and the league averages, not for any
coach's record.
"""
import math

import numpy as np
import pandas as pd

import fiba_seasons
import season_formats
import suproleague
from player_games import unknown_starters
from season_config import FIBA_SEASONS

MIN_RANK = 100          # games for the win-percentage rank
MIN_STYLE = 30          # games for a style profile and for the coaches it is compared with
MIN_MEETINGS = 4        # games against another coach to be listed
MAX_RIVALS = 15
CLOSE_MARGIN = 5
ROTATION_MINUTES = 10
WINDOW = 8              # games before and after a coaching change
STAND_IN = 4            # a spell shorter than this is a stand-in for the bounce
SD_PRE, SD_SEASON, SD_GAMES = 2.0, 2.0, 6.0     # kernel widths of the "similar teams" comparison
BOOTSTRAP, SEED = 2000, 20261222        # resamples for the standard error; a fixed seed keeps the files stable

PHASES = ['RS', 'TS', 'PI', 'PO', 'FF']
PLAYOFFS = ('PO', 'FF')
POSTSEASON = ('PI', 'PO', 'FF')
PO_LOSSES = 3           # play-off defeats that end a season (best of five)
STAGES = ['rs', 'ts', 'pi', 'po', 'ff', 'final', 'title']      # `finish`, lowest first
BOX = ['fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta', 'oreb', 'dreb', 'ast', 'tov', 'pf']
USECOLS = ['season', 'gamecode', 'date', 'phase', 'round', 'team', 'opp', 'home', 'won', 'team_pts', 'opp_pts',
           'starter', 'minutes'] + BOX
# the shots and the split of the rebounds: a team-game in which one player's line lacks them has no sum of them
WHOLE_LINES = ['fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta', 'oreb', 'dreb']
# metric -> decimals of the shown values
METRICS = {'pace': 1, 'ortg': 1, 'drtg': 1, 'fg3_rate': 4, 'ast_rate': 4, 'tov_rate': 4, 'oreb_rate': 4,
           'fta_rate': 4, 'pf_rate': 4, 'rotation': 2, 'bench': 4}


class UnknownRound(ValueError):
    """Playoff games with a round that the season's format (`season_formats`) does not have."""

    def __init__(self, rounds, season=season_formats.SERIES_FINAL):
        super().__init__(f"unknown playoff round(s) {', '.join(map(str, rounds))} in {season}")
        self.seasons = [season]


class UnknownPhase(ValueError):
    """Games with a phase outside PHASES; `seasons` = where they are."""

    def __init__(self, phases, seasons):
        super().__init__(f"unknown game phase(s) {', '.join(phases)} in {', '.join(map(str, seasons))}")
        self.seasons = seasons


def _r(x, nd):
    """Rounded float, None for a missing value, never -0.0."""
    return None if x is None or not math.isfinite(x) else round(float(x), nd) + 0.0


# ── Team-games ───────────────────────────────────────────────────────────────

def overtimes(minutes, o_minutes):
    """Overtimes of each game from the two teams' player minutes.

    The shorter total counts: some old box scores miss players or credit too many minutes to one team, and the
    shorter total always matches the play-by-play."""
    return ((np.fmin(minutes, o_minutes) / 5 - 40) / 5).round().clip(lower=0).astype(int)


def official(tg, totals):
    """`tg` with BOX from the official team totals (`team_totals.frame`), which also count the rebounds and turnovers
    credited to no player. A team game they lack, or have with another score, keeps the sum of its players."""
    keys = ['season', 'gamecode', 'team']
    t = tg[keys].merge(totals[keys + ['pts'] + BOX], on=keys, how='left').set_index(tg.index)
    use = (t['pts'] == tg['team_pts'].astype(float)).to_numpy()
    return tg.assign(**{c: tg[c].astype(float).where(~use, t[c]) for c in BOX})


def _with_gaps(tg, pg, comp):
    """The sums of `team_games` with NaN for what is missing: a sum of no figures at all, a sum of `WHOLE_LINES` that
    lacks one player's line, and every box figure of the clubs whose players' lines are incomplete
    (`suproleague.NO_TEAM_FIGURES`; without `comp` the table is FIBA's: `fiba_seasons.INCOMPLETE`). FIBA's `rotation`
    also needs the minutes of every player."""
    sums = BOX + ['minutes']
    by = pg.groupby(['season', 'gamecode', 'team'])      # in the row order of `tg`
    found, lines = by[sums].count(), by.size().to_numpy()
    have = {c: found[c].to_numpy() for c in sums}
    tg = tg.assign(**{c: tg[c].astype(float).where(have[c] == lines if c in WHOLE_LINES else have[c] > 0)
                      for c in sums})
    tg['rotation'] = tg['rotation'].where(tg['minutes'].notna() if comp else have['minutes'] == lines)
    short = (tg['team'].isin(suproleague.NO_TEAM_FIGURES) if comp else
             pd.Series([key in fiba_seasons.INCOMPLETE for key in zip(tg['season'], tg['team'])], index=tg.index))
    tg.loc[short, BOX + ['rotation']] = np.nan
    return tg


def team_games(pg, totals=None, comp=None):
    """One row per team per game in playing order: result, stage, overtime flag, effective shooting (`efg`) and the
    style metrics. The metrics are only right with `totals` (`team_totals.frame`); all the rest is the same without.
    `pg` needs `round` only for `season_formats.SERIES_FINAL`, with `comp` and with `ot`.

    FIBA's table (`fiba_seasons.load`; its seasons are `FIBA_SEASONS`) and the SuproLeague's (`suproleague.load`, with
    comp = 'S') are passed on their own, each with the column `ot`: their overtimes are that column (some minutes are
    wrong) and what is missing stays empty (`_with_gaps`). ValueError for FIBA's rows beside other seasons or without
    `ot`, and for the SuproLeague's table without `comp`."""
    nineties = pg['season'].isin(FIBA_SEASONS)
    fiba = bool(nineties.any())
    if fiba and not (nineties.all() and 'ot' in pg and pg['ot'].notna().all()):
        raise ValueError("pass FIBA's table on its own, with the column 'ot' (fiba_seasons.load)")
    if not comp and len(pg) and suproleague.supro_rows(pg).all():
        raise ValueError(f"the SuproLeague's table needs comp='{suproleague.COMP}'")
    gaps = bool(comp) or fiba
    pg = pg.assign(_rot=pg['minutes'] >= ROTATION_MINUTES,
                   _bench=pg['minutes'].where(~pg['starter'].fillna(False).astype(bool), 0.0), _unknown=unknown_starters(pg))
    first = {c: (c, 'first') for c in ('date', 'phase', 'opp', 'home', 'won', 'team_pts', 'opp_pts')}
    if 'round' in pg:
        first['round'] = ('round', 'first')
    if comp and 'ot' not in pg:
        raise ValueError("comp: the table needs the column 'ot' (suproleague.load with it in usecols)")
    if gaps:
        first['ot'] = ('ot', 'first')
    sums = {c: (c, 'sum') for c in BOX + ['minutes']}
    tg = pg.groupby(['season', 'gamecode', 'team'], as_index=False).agg(
        **first, **sums, rotation=('_rot', 'sum'), bench_min=('_bench', 'sum'), unknown=('_unknown', 'any'))
    if totals is not None:
        tg = official(tg, totals)
    if gaps:
        tg = _with_gaps(tg, pg, comp)
    other = tg[['season', 'gamecode', 'team', 'minutes'] + BOX].rename(
        columns={'team': 'opp', **{c: 'o_' + c for c in BOX + ['minutes']}})
    tg = tg.merge(other, on=['season', 'gamecode', 'opp'], how='left')
    for c in ('team_pts', 'opp_pts'):
        tg[c] = tg[c].astype(float)
    tg['home'], tg['won'] = tg['home'].astype(bool), tg['won'].astype(bool)
    tg['margin'] = tg['team_pts'] - tg['opp_pts']
    tg['ot'] = tg['ot'].astype(int) if gaps else overtimes(tg['minutes'], tg['o_minutes'])

    def poss(p):
        return tg[p + 'fg2a'] + tg[p + 'fg3a'] + 0.44 * tg[p + 'fta'] - tg[p + 'oreb'] + tg[p + 'tov']
    ps = ((poss('') + poss('o_')) / 2).where(lambda s: s > 0)
    fga, fgm = tg['fg2a'] + tg['fg3a'], tg['fg2m'] + tg['fg3m']
    tg['pace'] = ps * 40 / (40 + 5 * tg['ot'])
    tg['ortg'] = 100 * tg['team_pts'] / ps
    tg['drtg'] = 100 * tg['opp_pts'] / ps
    tg['efg'] = (tg['fg2m'] + 1.5 * tg['fg3m']) / fga.where(fga > 0)
    tg['fg3_rate'] = tg['fg3a'] / fga.where(fga > 0)
    tg['ast_rate'] = tg['ast'] / fgm.where(fgm > 0)
    tg['tov_rate'] = tg['tov'] / ps
    boards = tg['oreb'] + tg['o_dreb']
    tg['oreb_rate'] = tg['oreb'] / boards.where(boards > 0)
    tg['fta_rate'] = tg['fta'] / fga.where(fga > 0)
    tg['pf_rate'] = tg['pf'] / ps
    tg['rotation'] = tg['rotation'].astype(float)
    tg['bench'] = (tg['bench_min'] / tg['minutes'].where(tg['minutes'] > 0)).mask(tg['unknown'])
    tg = tg.sort_values(['season', 'date', 'gamecode', 'home'], ascending=[True, True, True, False], kind='stable')
    tg = tg.reset_index(drop=True)
    tg['stage'] = _stages(tg, comp)
    return tg[['season', 'gamecode', 'date', 'phase', 'stage', 'team', 'opp', 'home', 'won', 'margin', 'ot', 'efg']
              + list(METRICS)]


def final_game(ff):
    """Gamecode of the final among one season's Final Four rows: the game between the winners of the first two games
    (by date, gamecode). None while it has not been played."""
    ff = ff.sort_values(['date', 'gamecode'], kind='stable')
    codes = list(dict.fromkeys(ff['gamecode']))
    if len(codes) < 3:
        return None
    winners = set(ff[ff['gamecode'].isin(codes[:2]) & ff['won']]['team'])
    for gc in codes[2:]:
        if set(ff[ff['gamecode'] == gc]['team']) == winners:
            return gc
    return None


def _series_stages(tg, stage):
    """Sets the playoff stages of `season_formats.SERIES_FINAL`: the round tells them, and the winner of the final series
    has `title` in all its games. Until the final is decided both teams are only semifinalists (`ff`)."""
    season = season_formats.SERIES_FINAL
    mine = tg[(tg['season'] == season) & (tg['phase'] == 'PO')]
    if mine.empty:
        return
    rounds = pd.Series([season_formats.playoff_round(season, 'PO', r) for r in mine['round']], index=mine.index)
    if rounds.isna().any():
        raise UnknownRound(sorted({int(r) for r in mine.loc[rounds.isna(), 'round']}))
    reached = {'r16': 'ts', 'qf': 'po', 'sf': 'ff', 'final': 'ff'}
    stage[mine.index] = rounds.map({k: STAGES.index(v) for k, v in reached.items()})
    final = mine[rounds == 'final']
    wins = final.groupby('team')['won'].sum()
    if len(wins) and wins.max() >= season_formats.wins_needed(season, 'final'):
        stage[final.index] = np.where(final['team'] == wins.idxmax(), STAGES.index('title'), STAGES.index('final'))


def _knockout_stages(mine, stage, comp):
    """Sets the stages of `mine`, the series games of the SuproLeague (comp) or of FIBA's seasons: the round of 16 ranks
    as a Top 16, a quarterfinal as playoffs."""
    for season, games in mine.groupby('season'):
        rounds = pd.Series([season_formats.playoff_round(season, 'PO', r, comp) for r in games['round']],
                           index=games.index, dtype=object)
        if rounds.isna().any():
            raise UnknownRound(sorted({int(r) for r in games.loc[rounds.isna(), 'round']}), int(season))
        stage[games.index] = rounds.map({'r16': STAGES.index('ts'), 'qf': STAGES.index('po')})


def _stages(tg, comp=None):
    """Index into STAGES per row; the final is `title` for its winner."""
    stage = tg['phase'].str.lower().map({s: i for i, s in enumerate(STAGES)})
    if stage.isna().any():
        bad = tg[stage.isna()]
        raise UnknownPhase(sorted(set(bad['phase'].astype(str))), sorted({int(s) for s in bad['season']}))
    for season, ff in tg[tg['phase'] == 'FF'].groupby('season'):
        gc = final_game(ff)
        if gc is not None:
            m = (tg['season'] == season) & (tg['gamecode'] == gc)
            stage[m] = np.where(tg.loc[m, 'won'], STAGES.index('title'), STAGES.index('final'))
    series = tg['phase'] == 'PO'
    if comp:
        _knockout_stages(tg[series], stage, comp)
    else:
        _series_stages(tg, stage)
        fiba = series & tg['season'].isin(FIBA_SEASONS)
        if fiba.any():
            _knockout_stages(tg[fiba], stage, None)
    return stage.astype(int)


def add_coaches(tg, codes):
    """`tg` with `coach` and `opp_coach` from codes = {(season, gamecode): (home coach, away coach)}."""
    pairs = [codes.get(k, (None, None)) for k in zip(tg['season'], tg['gamecode'])]
    out = tg.copy()
    out['coach'] = pd.Series([p[0] if h else p[1] for p, h in zip(pairs, tg['home'])], index=tg.index, dtype=object)
    out['opp_coach'] = pd.Series([p[1] if h else p[0] for p, h in zip(pairs, tg['home'])], index=tg.index, dtype=object)
    return out


def misplaced(tg):
    """(season, gamecode, team, coach) where a coach has a single game with a team between two games with another
    team: the source probably lists him on the wrong side."""
    out = []
    for (season, coach), g in tg.dropna(subset=['coach']).groupby(['season', 'coach']):
        teams = list(g['team'])
        for i in range(1, len(teams) - 1):
            if teams.count(teams[i]) == 1 and teams[i - 1] == teams[i + 1]:
                out.append((int(season), int(g['gamecode'].iloc[i]), teams[i], coach))
    return sorted(out)


# ── Records ──────────────────────────────────────────────────────────────────

def _gw(rows):
    return [len(rows), int(rows['won'].sum())]


def _season_rows(g, ends):
    """The coach's season table, newest first. ends = {(season, team): (first game's coach, last game's coach, row
    labels of the team's games, games without a known coach)}; `before` = the team's games before his first,
    `no_coach` (only when there are any) = the last of `ends`."""
    out = []
    code = g['coach'].iloc[0]
    for (season, team), s in g.groupby(['season', 'team'], sort=False):
        po = s[s['phase'].isin(PLAYOFFS)]
        first, last, rows, unknown = ends[(season, team)]
        w = int(s['won'].sum())
        out.append((s.index[-1], {
            'season': int(season), 'team': team, 'gp': len(s), 'w': w, 'l': len(s) - w,
            'margin': _r(s['margin'].mean(), 2), 'po_w': int(po['won'].sum()), 'po_l': int((~po['won']).sum()),
            'finish': STAGES[s['stage'].max()],
            'took_over': first is not None and first != code, 'left': last is not None and last != code,
            'before': int((rows < s.index[0]).sum()), **({'no_coach': unknown} if unknown else {})}))
    return [r for _, r in sorted(out, key=lambda x: -x[0])]


def _splits(g):
    """[games, wins] by place, closeness and phase. Home and away leave out the Final Four (one neutral venue)."""
    venue = g[g['phase'] != 'FF']
    out = {'home': _gw(venue[venue['home']]), 'away': _gw(venue[~venue['home']]),
           'close': _gw(g[(g['margin'].abs() <= CLOSE_MARGIN) | (g['ot'] > 0)])}
    for p in PHASES:
        out[p] = _gw(g[g['phase'] == p])
    return out


def _rivals(g, names):
    out = [{'code': c, 'name': names.get(c), 'gp': len(r), 'w': int(r['won'].sum())}
           for c, r in g.dropna(subset=['opp_coach']).groupby('opp_coach')]
    out = [r for r in out if r['gp'] >= MIN_MEETINGS]
    return sorted(out, key=lambda r: (-r['gp'], -r['w'], r['name'] or '', r['code']))[:MAX_RIVALS]


def _rank(values):
    """{key: value} -> {key: rank}, highest first, ties share the better rank."""
    order = sorted(values.values(), reverse=True)
    return {k: order.index(v) + 1 for k, v in values.items()}


def records(tg, names, people, season):
    """code -> the page payload without `style` and `changes`; `active` = coached in `season`."""
    ends = {k: (s['coach'].iloc[0], s['coach'].iloc[-1], s.index, int(s['coach'].isna().sum()))
            for k, s in tg.groupby(['season', 'team'])}
    out = {}
    for code, g in tg.dropna(subset=['coach']).groupby('coach'):
        seasons = _season_rows(g, ends)
        finish = [STAGES.index(s['finish']) for s in seasons]
        w = int(g['won'].sum())
        p = people.get(code) or {}
        out[code] = {
            'code': code, 'name': names.get(code), 'country': p.get('country') or None,
            'born': p.get('born') or None, 'first': int(g['season'].min()), 'last': int(g['season'].max()),
            'active': bool((g['season'] == season).any()), 'teams': list(dict.fromkeys(g['team'])),
            'career': {
                'gp': len(g), 'w': w, 'l': len(g) - w, 'margin': _r(g['margin'].mean(), 2), 'rank_w': None,
                'rank_pct': None, 'po_w': sum(s['po_w'] for s in seasons), 'po_l': sum(s['po_l'] for s in seasons),
                'ff': sum(f >= STAGES.index('ff') for f in finish),
                'finals': sum(f >= STAGES.index('final') for f in finish),
                'titles': sum(f == STAGES.index('title') for f in finish)},
            'seasons': seasons, 'splits': _splits(g), 'rivals': _rivals(g, names)}
    by_w = _rank({c: p['career']['w'] for c, p in out.items()})
    by_pct = _rank({c: p['career']['w'] / p['career']['gp'] for c, p in out.items() if p['career']['gp'] >= MIN_RANK})
    for c, p in out.items():
        p['career']['rank_w'] = by_w[c]
        p['career']['rank_pct'] = by_pct.get(c)
    return out


# ── Style ────────────────────────────────────────────────────────────────────

def styles(tg):
    """code -> {gp, metrics: {metric: {v, lg, z, pct}}} for coaches with MIN_STYLE+ games."""
    cols = list(METRICS)
    mean = tg.groupby('season')[cols].mean()
    sd = tg.groupby(['season', 'team'])[cols].mean().groupby('season').std(ddof=0)
    sd = sd.where(sd > 1e-9)
    lg = mean.loc[tg['season']].set_axis(tg.index)
    z = (tg[cols] - lg) / sd.loc[tg['season']].set_axis(tg.index)
    by = tg['coach']
    n = by.value_counts()
    ranked = sorted(c for c in n.index if n[c] >= MIN_STYLE)
    v, lg, z = (d.groupby(by).mean() for d in (tg[cols], lg, z))
    out = {}
    for c in ranked:
        metrics = {}
        for k, nd in METRICS.items():
            others = z.loc[[o for o in ranked if o != c], k].dropna()
            mine = z.at[c, k]
            pct = None if others.empty or not np.isfinite(mine) else int(round(100 * float((others < mine).mean())))
            metrics[k] = {'v': _r(v.at[c, k], nd), 'lg': _r(lg.at[c, k], nd), 'z': _r(mine, 3), 'pct': pct}
        out[c] = {'gp': int(n[c]), 'metrics': metrics}
    return out


# ── New-coach bounce ─────────────────────────────────────────────────────────

def adjusted_margins(tg):
    """Margin of each team-game corrected for the opponent (its average margin that season) and for the venue: the
    season's mean home margin, which is the whole home edge (+edge at home, -edge away). The Final Four is played at
    one neutral venue, as in `clubs.ratings`."""
    avg = tg.groupby(['season', 'team'])['margin'].mean()
    venue = tg['phase'] != 'FF'
    edge = tg['season'].map(tg[venue & tg['home']].groupby('season')['margin'].mean()).where(venue, 0.0)
    opp = pd.Series([avg[k] for k in zip(tg['season'], tg['opp'])], index=tg.index)
    return tg['margin'] + opp - edge.where(tg['home'], -edge)


def spells(seq):
    """[(coach, [positions])] of consecutive games after dropping stand-ins: while a spell shorter than STAND_IN is
    left, the shortest one (earliest first) goes and its neighbours join when they are the same coach."""
    out = []
    for i, c in enumerate(seq):
        if out and out[-1][0] == c:
            out[-1][1].append(i)
        else:
            out.append((c, [i]))
    while out:
        k = min(range(len(out)), key=lambda j: len(out[j][1]))
        if len(out[k][1]) >= STAND_IN:
            break
        del out[k]
        if 0 < k < len(out) and out[k - 1][0] == out[k][0]:
            out[k - 1][1].extend(out.pop(k)[1])
    return out


def _windows(adj, won, cuts):
    """Rows (pre, season to date, games played, post, win share before, after) for each cut: WINDOW games each side."""
    return [(adj[k - WINDOW:k].mean(), adj[:k].mean(), k, adj[k:k + WINDOW].mean(), won[k - WINDOW:k].mean(),
             won[k:k + WINDOW].mean()) for k in cuts]


def _expected(t, t_team, c, c_team, n_teams):
    """(similarity, similarity x post, similarity x wins) summed per comparison team-season: changed teams x
    team-seasons. A team-season is never compared with itself."""
    d2 = (((t[:, None, :3] - c[None, :, :3]) / np.array([SD_PRE, SD_SEASON, SD_GAMES])) ** 2).sum(axis=2)
    d2[t_team[:, None] == c_team[None, :]] = np.inf
    near = d2.min(axis=1, keepdims=True)
    # relative to the nearest window, so a team unlike any other still gets its nearest ones
    k = np.exp(-(d2 - np.where(np.isfinite(near), near, 0)) / 2)
    team = np.zeros((len(c), n_teams))
    team[np.arange(len(c)), c_team] = 1
    return k @ team, (k * c[:, 3]) @ team, (k * c[:, 5]) @ team


def _bootstrap_se(t, t_team, k, ky, n_teams):
    """Standard error of mean(post - expected): team-seasons are drawn again with replacement, changed and unchanged
    ones together, so it covers both groups and the overlap of windows within a team."""
    if len(set(t_team)) < 2:
        return None
    draws = (np.random.default_rng(SEED).random((BOOTSTRAP, n_teams)) * n_teams).astype(int)
    times = np.zeros((BOOTSTRAP, n_teams))
    np.add.at(times, (np.arange(BOOTSTRAP)[:, None], draws), 1)
    with np.errstate(invalid='ignore', divide='ignore'):
        exp = (times @ ky.T) / (times @ k.T)        # resample x change
        w = times[:, t_team] * np.isfinite(exp)
        means = (w * np.where(np.isfinite(exp), t[:, 3] - exp, 0)).sum(axis=1) / w.sum(axis=1)
    return float(np.nanstd(means, ddof=1))


def bounce(tg, names):
    """What happened after coaching changes, against similar teams that did not change coach at that point.

    The comparison windows are every cut before a team-season's first change with WINDOW games on each side (all cuts
    when it never changed). The games after a cut count whoever coached them: leaving out teams that changed later
    would keep only the ones that recovered."""
    adj = adjusted_margins(tg)
    changes, treated, control, t_team, c_team = [], [], [], [], []
    n_teams = 0
    for (season, team), g in tg.groupby(['season', 'team']):
        sp = spells([c if isinstance(c, str) else None for c in g['coach']])
        keep = [i for _, pos in sp for i in pos]
        a, w = adj[g.index].to_numpy()[keep], g['won'].to_numpy(dtype=float)[keep]
        if sp and sp[0][0] is not None:
            last = len(a) - WINDOW if len(sp) == 1 else min(len(a) - WINDOW, len(sp[0][1]) - 1)
            cuts = _windows(a, w, range(WINDOW, last + 1))
            control += cuts
            c_team += [n_teams] * len(cuts)
        start = 0
        for (old, before), (new, after) in zip(sp, sp[1:]):
            start += len(before)
            if old is None or new is None or len(before) < WINDOW or len(after) < WINDOW:
                continue
            treated += _windows(a, w, [start])
            t_team.append(n_teams)
            changes.append({'season': int(season), 'team': team, 'old': old, 'new': new,
                            'old_name': names.get(old), 'new_name': names.get(new)})
        n_teams += 1
    out = {'n': len(changes), 'window': WINDOW, 'pre': None, 'post': None, 'expected': None, 'diff': None, 'se': None,
           'w_pre': None, 'w_post': None, 'w_expected': None, 'changes': []}
    if not changes:
        return out
    t, c = np.array(treated), np.array(control).reshape(-1, 6)
    t_team, c_team = np.array(t_team), np.array(c_team, dtype=int)
    exp, w_exp, se = np.full(len(t), np.nan), np.full(len(t), np.nan), None
    if len(c):
        k, ky, kw = _expected(t, t_team, c, c_team, n_teams)
        total = k.sum(axis=1)
        total[total == 0] = np.nan
        exp, w_exp = ky.sum(axis=1) / total, kw.sum(axis=1) / total
        se = _bootstrap_se(t, t_team, k, ky, n_teams)
    out.update(pre=_r(t[:, 0].mean(), 2), post=_r(t[:, 3].mean(), 2), expected=_r(exp.mean(), 2),
               diff=_r((t[:, 3] - exp).mean(), 2), se=_r(se, 2), w_pre=_r(t[:, 4].mean(), 4),
               w_post=_r(t[:, 5].mean(), 4), w_expected=_r(w_exp.mean(), 4))
    for ch, row, e in zip(changes, t, exp):
        ch.update(pre=_r(row[0], 2), post=_r(row[3], 2), w_pre=_r(row[4], 4), w_post=_r(row[5], 4), expected=_r(e, 2))
    out['changes'] = sorted(changes, key=lambda x: (-x['season'], x['team']))
    return out


# ── Payloads ─────────────────────────────────────────────────────────────────

def current_coaches(tg, season):
    """team -> coach of its latest game of `season` with a known coach."""
    g = tg[tg['season'] == season].dropna(subset=['coach'])
    return {t: c for t, c in sorted(g.groupby('team')['coach'].last().items())}


def still_playing(tg, season, schedule=None):
    """Teams whose `season` is not over. schedule = rows of schedule_{S}.json (round, played, homecode, awaycode,
    gamecode), or None.

    Everyone until the regular season is complete and the postseason has fixtures or games. After that a team is still
    in when it has a fixture left, won its latest postseason game (the next round may not be scheduled yet), is in a
    play-off series nobody has won yet, or finished above the play-in places and waits for an opponent. Nobody once there is a champion."""
    g = tg[tg['season'] == season]
    teams = set(g['team'])
    seen = set(g['gamecode'])
    left = [r for r in schedule or [] if str(r.get('played')).lower() != 'true'
            and int(str(r['gamecode']).split('_')[-1]) not in seen]
    fixtures = [r for r in left if r.get('round') in POSTSEASON]
    post = g[g['phase'].isin(POSTSEASON)]
    if post.empty and (not fixtures or len(fixtures) < len(left)):
        return sorted(teams)
    if (g['stage'] == STAGES.index('title')).any():
        return []
    alive = {r[side] for r in fixtures for side in ('homecode', 'awaycode') if r.get(side)}
    latest = post.groupby('team')['won'].last()
    alive |= set(latest[latest].index)
    if not (g['phase'] == 'FF').any():
        alive |= set(g[g['phase'] == 'PO']['team'])     # without the eliminated ones, below
    if not g['phase'].isin(PLAYOFFS).any():
        play_in = set(post['team']) | {r[side] for r in fixtures if r['round'] == 'PI' for side in ('homecode', 'awaycode')}
        wins = g[~g['phase'].isin(POSTSEASON)].groupby('team')['won'].sum()
        best = max((wins.get(t, 0) for t in play_in), default=math.inf)
        alive |= set(wins[wins >= best].index) - play_in
    losses = post[(post['phase'] == 'PO') & ~post['won']]['team'].value_counts()
    return sorted((alive & teams) - set(losses[losses >= PO_LOSSES].index))


def build(tg, names, people, current_season, schedule=None):
    """(index payload, {code: page payload}) from `add_coaches` output. `season` in the index is the latest season with
    games, which is last season between the rollover and the first game; `current` is empty then."""
    season = int(tg['season'].max())
    names = {c: names.get(c) or c for c in tg['coach'].dropna().unique()}
    pages = records(tg, names, people, season)
    style, b = styles(tg), bounce(tg, names)
    for code, p in pages.items():
        p['style'] = style.get(code)
        p['changes'] = [c for c in b['changes'] if code in (c['old'], c['new'])]
    rows = []
    for p in sorted(pages.values(), key=lambda p: (-p['career']['w'], p['career']['l'], p['name'], p['code'])):
        c = p['career']
        rows.append({'c': p['code'], 'n': p['name'], 't': p['teams'], 'f': p['first'], 'l': p['last'], 'gp': c['gp'],
                     'w': c['w'], 'l_': c['l'], 'm': c['margin'], 'pw': c['po_w'], 'pl': c['po_l'], 'ff': c['ff'],
                     'fi': c['finals'], 'ti': c['titles'], 'a': p['active']})
    index = {'season': season, 'seasons': sorted(int(s) for s in tg['season'].unique()), 'min_rank': MIN_RANK,
             'min_style': MIN_STYLE, 'coaches': rows, 'current': current_coaches(tg, current_season),
             'playing': still_playing(tg, season, schedule), 'bounce': b}
    return index, pages
