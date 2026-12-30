"""
Game Highs: single-game player records from the official box scores.

lines() turns player-game tables into one stat line per player and game.
build_output() ranks the top lines per stat for
docs/data/current/game_highs.json (written by build_game_highs.py).
"""
from datetime import date

import pandas as pd

import coach_pages
from pbp_games import rank_by, season_span
from season_config import FIBA_SEASONS, season_label

# list name -> box-score column, in the order of the page's cards
STATS = {'points': 'pts', 'rebounds': 'reb', 'assists': 'ast', 'threes': 'fg3m', 'steals': 'stl', 'blocks': 'blk',
         'pir': 'pir'}
CONTENT_KEYS = tuple(STATS) + ('games_scanned', 'current_season')


def lines(pg, comp=None):
    """Player-game tables -> one line per player and game, in plain Python types.
    comp: `pg` is the second competition's table with its column `ot`; each line carries `comp`. In that table and in
    FIBA's (`fiba_seasons.load`, on its own, with `ot`) a missing stat is None."""
    tg = coach_pages.team_games(pg, comp=comp)
    gaps = bool(comp) or bool(pg['season'].isin(FIBA_SEASONS).any())
    overtime = set(tg[tg['ot'] > 0][['season', 'gamecode']].itertuples(index=False, name=None))
    keys = ['season', 'phase', 'round', 'gamecode', 'player_id', 'player_name', 'team', 'opp', 'home', 'won',
            'team_pts', 'opp_pts']
    columns = [pg[c].tolist() for c in keys + list(STATS.values())]
    out = []
    for (season, phase, rnd, gamecode, player, name, team, opp, home, won, team_pts, opp_pts,
         *values) in zip(*columns):
        out.append({
            'season': season, 'phase': phase, 'round': None if pd.isna(rnd) else int(rnd), 'gamecode': gamecode,
            'player': player, 'player_name': None if pd.isna(name) else name, 'team': team, 'opp': opp,
            'home': bool(home), 'won': bool(won),
            'final': f'{int(team_pts)}-{int(opp_pts)}', 'ot': (season, gamecode) in overtime,
            # only FIBA's data may lack a stat; a gap in the league's data raises
            'line': {stat: None if gaps and pd.isna(v) else int(v) for stat, v in zip(STATS, values)},
            **({'comp': comp} if comp else {}),
        })
    return out


def build_output(lines, current_season, replay, generated=None):
    """`replay(season, gamecode)`: is there a Replay page for the game?"""
    out = {
        'generated': generated or date.today().isoformat(),
        'seasons': season_span(lines),
        'current_season': current_season,
        'games_scanned': len({(l['season'], l['gamecode']) for l in lines}),
    }
    for stat in STATS:
        rows = rank_by([{**l, 'value': l['line'][stat]} for l in lines if l['line'][stat] is not None], 'value')
        for r in rows:
            r['season_label'] = season_label(r['season'])
            r['has_replay'] = replay(r['season'], r['gamecode'])
        out[stat] = rows
    return out
