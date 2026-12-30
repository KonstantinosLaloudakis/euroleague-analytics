"""Every playoff series of a season from the official box scores (pure functions).

Input: the rows of data_cache/player_games_{S}.csv. A series has the same shape as an entry of dashboard.json's
`series`, so the Series page draws both with the same code. Old seasons have no seeds, so `high_seed` is simply the
team that hosted game 1 (for one game: the home team on paper).
"""
import pandas as pd

import coach_pages
import season_formats

EARLIER = ('RS', 'TS')      # regular season and, until 2015-16, the Top 16
BEST_OF_5_WINS = 3
TOP_PLAYERS = 5
USECOLS = ['season', 'gamecode', 'date', 'phase', 'round', 'team', 'opp', 'home', 'won', 'team_pts', 'opp_pts',
           'player_id', 'player_name', 'minutes', 'pts', 'reb', 'ast', 'pir']
ROUND_OF_16 = 8     # series of `season_formats.SERIES_FINAL`'s first playoff round
LABELS = {'sf1': 'Semifinal 1', 'sf2': 'Semifinal 2', 'final': 'Final', 'third': 'Third place'}


def game_rows(pg):
    """One dict per game in playing order, from the home team's rows."""
    home = pg[pg['home'].astype(bool)].drop_duplicates('gamecode').sort_values(['date', 'gamecode'], kind='stable')
    return [{'gamecode': int(r.gamecode), 'date': r.date, 'phase': r.phase, 'round': int(r.round), 'home': r.team,
             'away': r.opp, 'home_score': int(r.team_pts), 'away_score': int(r.opp_pts),
             'winner': r.team if r.won else r.opp} for r in home.itertuples()]


def _pair(g):
    return frozenset((g['home'], g['away']))


def _wins(games):
    """(wins of game 1's home team, wins of its opponent)."""
    first = sum(g['winner'] == games[0]['home'] for g in games)
    return first, len(games) - first


def top_players(pg, team, gamecodes):
    """The team's best by average PIR, by points where PIR is missing (`pir` is None then), among those who played at
    least half of these games."""
    played = (pg['minutes'] > 0) | pg['minutes'].isna()      # empty = the minutes of the game are unknown
    rows = pg[(pg['team'] == team) & pg['gamecode'].isin(gamecodes) & played]
    out = []
    for code, g in rows.groupby('player_id'):
        if 2 * len(g) < len(gamecodes):
            continue
        avg = g[['minutes', 'pts', 'reb', 'ast', 'pir']].astype(float).mean()
        shown = {k: None if pd.isna(avg[k]) else round(avg[k], 1) + 0.0 for k in avg.index}
        out.append(((0 if pd.isna(avg['pir']) else -avg['pir'], -avg['pts'], code), {
            'code': code, 'name': g['player_name'].iloc[-1], 'gp': len(g), 'min': shown['minutes'],
            **{k: shown[k] for k in ('pts', 'reb', 'ast', 'pir')}}))
    return [p for _, p in sorted(out, key=lambda x: x[0])][:TOP_PLAYERS]


def _entry(slot, kind, label, games, need, all_games, pg):
    """One series. need = wins that decide it."""
    high, low = games[0]['home'], games[0]['away']
    wins = _wins(games)
    winner = high if wins[0] >= need else low if wins[1] >= need else None
    codes = [g['gamecode'] for g in games]
    return {
        'id': slot, 'round': kind, 'label': label,
        'format': 'single_game' if need == 1 else f'best_of_{2 * need - 1}',
        'high_seed': {'team': high, 'seed': None}, 'low_seed': {'team': low, 'seed': None},
        'wins': {'high': wins[0], 'low': wins[1]}, 'status': 'completed' if winner else 'in_progress',
        'winner': winner,
        'games': [{'game_num': i, 'status': 'completed', **{k: g[k] for k in (
            'date', 'home', 'away', 'home_score', 'away_score', 'winner', 'gamecode')}} for i, g in enumerate(games, 1)],
        'rs_h2h': [{k: g[k] for k in ('phase', 'round', 'date', 'home', 'away', 'home_score', 'away_score', 'winner',
                                      'gamecode')}
                   for g in all_games if g['phase'] in EARLIER and _pair(g) == _pair(games[0])],
        'players': {t: top_players(pg, t, codes) for t in (high, low)},
    }


def _final_four(pg, games):
    """{'sf1', 'sf2', 'final', 'third': game} for the Final Four games played so far."""
    ff = [g for g in games if g['phase'] == 'FF']
    out = dict(zip(('sf1', 'sf2'), ff))
    if len(ff) > 2:
        final = coach_pages.final_game(pg[pg['phase'] == 'FF'])
        for g in ff[2:]:
            out['final' if g['gamecode'] == final else 'third'] = g
    return out


def _by_code(series):
    return sorted(series, key=lambda p: min(g['gamecode'] for g in p))


def _winner(games, need):
    """The team with `need` wins in these games, None while there is none."""
    wins = _wins(games)
    return games[0]['home'] if wins[0] >= need else games[0]['away'] if wins[1] >= need else None


def _feeders(prefix, order, series, need):
    """{prefix1: series, ...}: each of `series` in the slot of its winner, `order` = the teams of the round after in slot
    order. While that is unknown (None), by game code."""
    if not order:
        return {f'{prefix}{i}': p for i, p in enumerate(_by_code(series), 1)}
    won_by = {w: p for p in series for w in [_winner(p, need)] if w}
    if set(order) != set(won_by):
        name = 'quarterfinals' if prefix == 'qf' else 'round of 16'
        raise ValueError(f"{name} won by {', '.join(sorted(won_by))} but the next round has {', '.join(sorted(order))}")
    return {f'{prefix}{i}': won_by[t] for i, t in enumerate(order, 1)}


def _quarterfinals(semifinals, series, need):
    """qf1 and qf4 lead to sf1, qf2 and qf3 to sf2, home team's side first. semifinals = [(home, away)] of sf1 and sf2."""
    order = None
    if len(semifinals) == 2:
        (a, d), (b, c) = semifinals
        order = [a, b, c, d]
    return _feeders('qf', order, series, need)


def _by_round(games, season, comp):
    """{kind: series in game-code order} of the games with phase PO."""
    found = {}
    for g in games:
        if g['phase'] == 'PO':
            kind = season_formats.playoff_round(season, 'PO', g['round'], comp)
            if kind is None:
                raise coach_pages.UnknownRound([g['round']], season)
            found.setdefault(kind, {}).setdefault(_pair(g), []).append(g)
    return {k: _by_code(v.values()) for k, v in found.items()}


def _final_series(pg, games, complete):
    """`season_series` of `season_formats.SERIES_FINAL`: four rounds of series, told apart by the round number."""
    season = season_formats.SERIES_FINAL
    by_round = _by_round(games, season, None)
    found = {k: by_round.get(k, []) for k in season_formats.FINAL_SERIES_ROUNDS}
    if not any(found.values()):
        return {}
    need = {k: season_formats.wins_needed(season, k) for k in found}
    counts = {'r16': ROUND_OF_16, 'qf': 4, 'sf': 2, 'final': 1}
    if any(len(found[k]) > n for k, n in counts.items()) or (complete and any(
            len(found[k]) != n or not all(_winner(p, need[k]) for p in found[k]) for k, n in counts.items())):
        raise ValueError(', '.join(f'{len(found[k])} {k}' for k in counts) + ' series')

    def hosts(p):
        return p[0]['home'], p[0]['away']
    final = {'final': p for p in found['final']}
    sf = {f'sf{i}': p for i, p in enumerate(found['sf'], 1)}
    qf = _quarterfinals([hosts(p) for p in sf.values()], found['qf'], need['qf'])
    order = [t for i in range(1, 5) for t in hosts(qf[f'qf{i}'])] if len(qf) == 4 else None
    r16 = _feeders('r', order, found['r16'], need['r16'])

    out = {s: _entry(s, 'r16', 'Round of 16', p, need['r16'], games, pg) for s, p in r16.items()}
    out.update({s: _entry(s, 'qf', f'Quarterfinal {s[2:]}', p, need['qf'], games, pg) for s, p in qf.items()})
    for s, p in {**sf, **final}.items():
        kind = s.rstrip('12')
        out[s] = _entry(s, kind, LABELS[s], p, need[kind], games, pg)
    return out


def season_series(pg, complete, comp=None):
    """{slot: series} of one season, {} without playoff games.

    `season_formats.SERIES_FINAL` also has r1-r8, the round of 16 (r1 and r2 lead to qf1 and so on), and series in every
    round. qf1 and qf4 lead to sf1, qf2 and qf3 to sf2 (home team's side first), as on the bracket page; until both semifinals
    are played the quarterfinals are numbered in game-code order. A quarterfinal is decided by the most wins any team
    has once the Final Four has begun (2 in 2007-08, 3 since), by 3 before that.
    complete: the season is over, so a missing or odd game raises ValueError.

    comp = 'S': `pg` is the SuproLeague's table alone. It also has r1-r8, best of 3 like its quarterfinals, and so do
    FIBA's seasons from 1996-97. Their `pg` may have the rows without a player (`fiba_seasons.load(placeholders=True)`),
    so that `rs_h2h` has every earlier meeting."""
    games = game_rows(pg)
    season = int(pg['season'].iloc[0]) if games else None
    if season == season_formats.SERIES_FINAL and not comp:
        return _final_series(pg, games, complete)
    ff = _final_four(pg, games)
    by_round = _by_round(games, season, comp)
    pairs, sixteen = by_round.get('qf', []), by_round.get('r16', [])
    if not by_round and not ff:
        return {}
    quarterfinals = 4 if season_formats.has_quarterfinals(season, comp) else 0
    required = {'sf1', 'sf2', 'final'}
    if season_formats.third_place_required(season, comp):
        required.add('third')
    if len(pairs) > quarterfinals or (complete and (len(pairs) < quarterfinals or not required <= set(ff))):
        raise ValueError(f"{len(pairs)} quarterfinals and {', '.join(sorted(ff)) or 'no Final Four games'}")
    r16_need = season_formats.wins_needed(season, 'r16', comp)
    if len(sixteen) > ROUND_OF_16 or (season_formats.has_round_of_16(season, comp) and complete and (
            len(sixteen) < ROUND_OF_16 or not all(_winner(p, r16_need) for p in sixteen))):
        raise ValueError(f'{len(sixteen)} round of 16 series')

    need = season_formats.wins_needed(season, 'qf', comp) or (
        max((max(_wins(p)) for p in pairs), default=BEST_OF_5_WINS) if ff else BEST_OF_5_WINS)
    semifinals = [(ff[s]['home'], ff[s]['away']) for s in ('sf1', 'sf2') if s in ff and quarterfinals]
    slots = _quarterfinals(semifinals, pairs, need)
    order = [t for i in range(1, 5) for t in (slots[f'qf{i}'][0]['home'], slots[f'qf{i}'][0]['away'])] \
        if sixteen and len(slots) == 4 else None

    out = {s: _entry(s, 'r16', 'Round of 16', p, r16_need, games, pg)
           for s, p in _feeders('r', order, sixteen, r16_need).items()}
    out.update({s: _entry(s, 'qf', f'Quarterfinal {s[2:]}', p, need, games, pg) for s, p in slots.items()})
    for s in ('sf1', 'sf2', 'final', 'third'):
        if s in ff:
            out[s] = _entry(s, s.rstrip('12'), LABELS[s], [ff[s]], 1, games, pg)
    return out


def index_row(season, series, dash, comp=None):
    """The season's line in index.json. dash: its final dashboard is archived. {} = no playoffs that season."""
    mark = {'comp': comp} if comp else {}
    if not series:
        return {'season': season, **mark, 'played': False}
    row = {'season': season, **mark, 'champion': None, 'runner_up': None, 'score': None, 'dash': dash}
    final = series.get('final')
    if final and final['winner']:
        g = final['games'][0]
        champion = final['winner']
        row.update(champion=champion, runner_up=g['away'] if champion == g['home'] else g['home'])
        if final['format'] == 'single_game':
            row['score'] = sorted((g['home_score'], g['away_score']), reverse=True)
        else:
            row.update(score=sorted(final['wins'].values(), reverse=True), best_of=int(final['format'].rsplit('_', 1)[1]))
    return row
