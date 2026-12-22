"""Every playoff series of a season from the official box scores (pure functions).

Input: the rows of data_cache/player_games_{S}.csv. A series has the same shape as an entry of dashboard.json's
`series`, so the Series page draws both with the same code. Old seasons have no seeds, so `high_seed` is simply the
team that hosted game 1 (for one game: the home team on paper).
"""
import coach_pages

EARLIER = ('RS', 'TS')      # regular season and, until 2015-16, the Top 16
BEST_OF_5_WINS = 3
TOP_PLAYERS = 5
USECOLS = ['season', 'gamecode', 'date', 'phase', 'round', 'team', 'opp', 'home', 'won', 'team_pts', 'opp_pts',
           'player_id', 'player_name', 'minutes', 'pts', 'reb', 'ast', 'pir']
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
    """The team's best by average PIR among those who played at least half of these games."""
    rows = pg[(pg['team'] == team) & pg['gamecode'].isin(gamecodes) & (pg['minutes'] > 0)]
    out = []
    for code, g in rows.groupby('player_id'):
        if 2 * len(g) < len(gamecodes):
            continue
        avg = g[['minutes', 'pts', 'reb', 'ast', 'pir']].astype(float).mean()
        out.append(((-avg['pir'], -avg['pts'], code), {
            'code': code, 'name': g['player_name'].iloc[-1], 'gp': len(g), 'min': round(avg['minutes'], 1),
            **{k: round(avg[k], 1) + 0.0 for k in ('pts', 'reb', 'ast', 'pir')}}))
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


def season_series(pg, complete):
    """{slot: series} of one season, {} without playoff games.

    qf1 and qf4 lead to sf1, qf2 and qf3 to sf2 (home team's side first), as on the bracket page; until both semifinals
    are played the quarterfinals are numbered in game-code order. A quarterfinal is decided by the most wins any team
    has once the Final Four has begun (2 in 2007-08, 3 since), by 3 before that.
    complete: the season is over, so a missing or odd game raises ValueError."""
    games = game_rows(pg)
    ff = _final_four(pg, games)
    pairs = {}
    for g in games:
        if g['phase'] == 'PO':
            pairs.setdefault(_pair(g), []).append(g)
    if not pairs and not ff:
        return {}
    if len(pairs) > 4 or (complete and (len(pairs) < 4 or not {'sf1', 'sf2', 'final'} <= set(ff))):
        raise ValueError(f"{len(pairs)} quarterfinals and {', '.join(sorted(ff)) or 'no Final Four games'}")

    need = max((max(_wins(p)) for p in pairs.values()), default=BEST_OF_5_WINS) if ff else BEST_OF_5_WINS
    by_code = sorted(pairs.values(), key=lambda p: min(g['gamecode'] for g in p))
    slots = {f'qf{i}': p for i, p in enumerate(by_code, 1)}
    if 'sf2' in ff:
        won_by = {p[0]['home'] if _wins(p)[0] >= need else p[0]['away']: p for p in by_code if max(_wins(p)) >= need}
        order = [ff['sf1']['home'], ff['sf2']['home'], ff['sf2']['away'], ff['sf1']['away']]
        if set(order) != set(won_by):
            raise ValueError(f"semifinalists {', '.join(sorted(order))} but quarterfinals won by "
                             f"{', '.join(sorted(won_by))}")
        slots = {f'qf{i}': won_by[t] for i, t in enumerate(order, 1)}

    out = {s: _entry(s, 'qf', f'Quarterfinal {s[2:]}', p, need, games, pg) for s, p in slots.items()}
    for s in ('sf1', 'sf2', 'final', 'third'):
        if s in ff:
            out[s] = _entry(s, s.rstrip('12'), LABELS[s], [ff[s]], 1, games, pg)
    return out


def index_row(season, series, dash):
    """The season's line in index.json. dash: its final dashboard is archived. {} = no playoffs that season."""
    if not series:
        return {'season': season, 'played': False}
    row = {'season': season, 'champion': None, 'runner_up': None, 'score': None, 'dash': dash}
    final = series.get('final')
    if final and final['winner']:
        g = final['games'][0]
        row.update(champion=g['winner'], runner_up=g['away'] if g['winner'] == g['home'] else g['home'],
                   score=sorted((g['home_score'], g['away_score']), reverse=True))
    return row
