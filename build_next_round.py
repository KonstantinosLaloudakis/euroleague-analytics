"""Build the data of the Next Round page.

Reads:  official_schedule_{S}.xml, mvp_game_results.json, data_cache/elo_season_snapshots.json (the season
        simulation's own inputs, through simulate_monte_carlo), docs/data/current/dashboard.json (the Oracle's
        forecast), data_cache/player_games_{S}.csv, docs/data/finder/teams/{S}.json
Writes: docs/data/current/next_round.json, only when its bytes change. Numbers in next_round.py.

The page is an extra: with a missing or unreadable input, or any other error, the old file stays (a message, exit 0).

next_round.json
  season
  round    the round the games belong to (null unless open)
  status   'open'; 'over' = every regular-season game is played and has its score; 'waiting' = otherwise, no
           forecast of an unplayed game yet (or a last score still missing)
  games    most at stake first, played games last: {h, a, date (ISO), time, gc} and either
           score [h, a], or
           p (home win chance, %), m (home margin),
           stakes {h, a}: {k (top k: 1, 4, 6, 8 or 10), now, win, loss} in %, or null when neither result changes
                  enough (or one of the two results comes up in under 100 simulated seasons)
                  now = the chance the Season Hub shows (dashboard.json `teams`: top4_pct, top6_pct, top10_pct, and
                  for 1 and 8 the sum of those positions of seed_distribution; one decimal; the simulation's own
                  only for a club without one). win and loss are this run's simulation: exactly 0 or 100 only when
                  none or all of those seasons. A published now of 0 or 100 is what the Season Hub shows and may stand
                  for under 0.05 or over 99.95. now can differ a little from the simulation behind win and loss
           style  {threes: [expected % of shots, 1 more or -1 fewer than usual], pace: [possessions, 1 or -1]},
                  clear cases only
           out    [{t: club, c: player code, n: name, k: games missed in a row}]
  league   {threes, pace} of this season's games so far (null before the first)
  check    completed seasons only, About quotes it:
           style {from, to, seasons, games, threes: {r, right}, pace: {r, right}}
           back  {from, to, none, one, two, more: {n, share}}: how often a regular (20+ minutes) played the next
                 game after missing none, 1, 2 or 3 to 5 (`more`) in a row
"""
import argparse
import json
import os
import sys
import traceback
import xml.etree.ElementTree as ET
from datetime import datetime

import numpy as np
import pandas as pd

import next_round
from build_onoff import write_if_changed
from player_games import DTYPES
from season_config import CURRENT_SEASON, COMPLETED_SEASONS
from simulate_monte_carlo import load_rs_fixtures, load_season, round_seed, simulate_season
from team_aliases import NAME_TO_CODE

OUT_PATH = os.path.join('docs', 'data', 'current', 'next_round.json')
DASHBOARD = os.path.join('docs', 'data', 'current', 'dashboard.json')
FINDER = os.path.join('docs', 'data', 'finder', 'teams')
SIMULATIONS = 10000
BOX_COLUMNS = ['gamecode', 'date', 'phase', 'team', 'player_id', 'player_name', 'minutes']
RECENT = next_round.MAX_MISSED + 1      # a club's latest results that must be in the box scores


def _json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def schedule():
    """{gamecode: {round, date, time, h, a}} of the regular season."""
    items = ET.parse(f'official_schedule_{CURRENT_SEASON}.xml').getroot().findall('item')
    clubs = {gc: (h, a) for gc, h, a, _ in load_rs_fixtures(items, NAME_TO_CODE)[0]}
    out = {}
    for item in items:
        gc = int(item.findtext('gamecode').split('_')[-1])
        if gc in clubs and (item.findtext('round') or 'RS').strip().upper() == 'RS':
            date = datetime.strptime(item.findtext('date').strip(), '%b %d, %Y').date().isoformat()
            out[gc] = {'round': int(item.findtext('gameday')), 'date': date,
                       'time': (item.findtext('startime') or '').strip(),
                       'h': clubs[gc][0], 'a': clubs[gc][1]}
    return out


def finder_games(season):
    f = _json(os.path.join(FINDER, f'{season}.json'))
    return next_round.style_games(f['cols'], f['data'])


def box_scores(season):
    path = os.path.join('data_cache', f'player_games_{season}.csv')
    box = pd.read_csv(path, dtype=DTYPES, usecols=BOX_COLUMNS)
    return box[box['phase'].isin(next_round.STYLE_PHASES)]


def past_check():
    """(style model, the check block) from the completed seasons."""
    model, style = next_round.style_model(
        {s: finder_games(s) for s in COMPLETED_SEASONS if s >= next_round.FIRST_STYLE})
    back = next_round.return_check({s: box_scores(s) for s in COMPLETED_SEASONS})
    return model, {'style': style, 'back': back}


def forecasts(dashboard):
    """(round, {(home, away): the Oracle's prediction}) as the Season Hub shows it; (None, {}) without one."""
    oracle = dashboard.get('oracle') or {}
    number = oracle.get('round')
    return number, {(p['Local'], p['Road']): p for p in oracle.get('predictions') or []
                    if p.get('Round', number) == number}


def _published(team, k):
    """The Season Hub's chance of the top k in a dashboard team row, or None. It publishes the top 4, 6 and 10 as such;
    first place and the top 8 are summed from the chance of each position."""
    if k not in next_round.EXTRA_LINES:
        return team.get(f'top{k}_pct')
    seeds = team.get('seed_distribution') or {}
    places = [seeds.get(str(p)) for p in range(1, k + 1)]
    return None if None in places else min(100.0, round(sum(places), 1))


def published_chances(dashboard):
    """{club: {k: the Season Hub's chance of the top k}} from the dashboard; empty when its export had none (it then
    holds zeros for every club)."""
    out = {t['team']: {k: _published(t, k) for k in next_round.LINES} for t in dashboard.get('teams') or []}
    return out if any(v[max(next_round.LINES)] for v in out.values()) else {}


def _absences(clubs, games, done, box, absent):
    """out [{t, c, n, k}] of one game; a club whose latest played games (`done`, with or without a score yet) are
    not all in the box scores is left out."""
    out = []
    for club in clubs:
        theirs = sorted((g['date'], gc) for gc, g in games.items() if gc in done and club in (g['h'], g['a']))
        have = set(box.loc[box['team'] == club, 'gamecode'])
        missing = [gc for _, gc in theirs[-RECENT:] if gc not in have]
        if missing:
            print(f'{club}: games {missing} not in the box scores; no absences')
            continue
        out += [{'t': club, **player} for player in absent.get(club, [])]
    return out


def payload(data, games, dashboard, seed, box, current, model, check):
    """The file from the loaded inputs.

    data: simulate_monte_carlo.load_season; games: schedule(); box: this season's player-games (None before the
    first game); current: this season's style games; model, check: past_check.
    """
    teams = data['teams']
    index = {t: i for i, t in enumerate(teams)}
    score = {(teams[h], teams[a]): [hp, ap] for h, a, hp, ap in data['played']}
    scored = {gc for gc, g in games.items() if (g['h'], g['a']) in score}
    season_so_far = next_round.averages(current, ['9999'])['9999'][0]
    out = {'season': CURRENT_SEASON, 'round': None, 'status': 'waiting', 'games': [],
           'league': {s: season_so_far and round(season_so_far[s], 1) for s in next_round.STYLES},
           'check': check}
    if games and not data['remaining'] and len(scored) == len(games):
        out['status'] = 'over'
        return out

    number, predicted = forecasts(dashboard)
    unplayed = {gc for gc, _, _ in data['remaining']}
    done = set(games) - unplayed        # a game the schedule calls played may still lack its score
    this_round = {gc: g for gc, g in games.items() if g['round'] == number}
    open_games = {gc: g for gc, g in this_round.items() if gc in unplayed and (g['h'], g['a']) in predicted}
    if not open_games:
        return out
    if scored and box is None:
        raise FileNotFoundError(f'games have been played but there are no box scores of {CURRENT_SEASON}')

    margins = []
    ranks, _ = simulate_season(len(teams), data['played'], [(h, a) for _, h, a in data['remaining']],
                               data['prior'], SIMULATIONS, np.random.default_rng(seed), margins=margins)
    margin = {gc: m for (gc, _, _), m in zip(data['remaining'], margins)}
    absent = {} if box is None else next_round.walk_games(box)[0]
    before = next_round.averages(current, [g['date'] for g in open_games.values()])
    published = published_chances(dashboard)

    rows = []
    for gc, g in this_round.items():
        row = {'h': g['h'], 'a': g['a'], 'date': g['date'], 'time': g['time'], 'gc': gc}
        if gc in scored:
            row['score'] = score[g['h'], g['a']]
        elif gc in open_games:
            forecast = predicted[g['h'], g['a']]
            league, clubs = before[g['date']]
            row.update(p=forecast['HomeWinProb'], m=forecast['Margin'],
                       stakes=next_round.game_stakes(ranks, margin[gc], index[g['h']], index[g['a']],
                                                     (published.get(g['h']), published.get(g['a']))),
                       style=next_round.expect(model, league, clubs, g['h'], g['a']),
                       out=[] if box is None else _absences((g['h'], g['a']), games, done, box, absent))
        else:
            print(f"{g['h']}-{g['a']}: neither a score nor a forecast; left out")
            continue
        rows.append(row)
    out.update(round=number, status='open', games=next_round.ordered(rows))
    return out


def build():
    data = load_season()
    if data is None:
        raise ValueError('the season simulation has no inputs')
    dashboard = _json(DASHBOARD)
    if dashboard['season'] != CURRENT_SEASON:
        raise ValueError(f"the dashboard is of season {dashboard['season']}")
    seed = round_seed()         # as Title Race; run by hand, the dashboard's round is that round
    if seed is None:
        seed = dashboard.get('round') or 0
    played = bool(data['played'])
    box = box_scores(CURRENT_SEASON) if played else None
    current = finder_games(CURRENT_SEASON) if played else []
    return payload(data, schedule(), dashboard, seed, box, current, *past_check())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', default=OUT_PATH)
    args = ap.parse_args(argv)
    try:
        out = build()
        json.dumps(out, allow_nan=False)        # a NaN would break the page
        os.makedirs(os.path.dirname(args.out) or '.', exist_ok=True)
        written = write_if_changed(args.out, out)
    except Exception as e:
        traceback.print_exc()
        print(f'build_next_round: {type(e).__name__}: {e}; old file kept')
        return 0
    print(f"next round: {out['status']}, round {out['round']}, {len(out['games'])} games; "
          f"{'written' if written else 'unchanged'}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
