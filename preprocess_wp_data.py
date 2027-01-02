"""
Pre-process PBP CSVs into compact JSON for the GitHub Pages WP Replay dashboard.
Reads data_cache/pbp_{year}.csv files and outputs:
  docs/data/seasons.json         — List of available seasons
  docs/data/{year}/games.json    — Game index for each season
  docs/data/{year}/{gc}.json     — Scoring timeline for each game
"""

import pandas as pd
import numpy as np
import json
import os
import argparse
import functools
from collections import Counter
from bisect import bisect_right

from lineup_utils import FGA_TYPES, FTA_TYPES
from pbp_order import in_play_order
from play_codes import FOULS
from season_config import ALL_SEASONS, season_label

from wp_model_utils import game_edge, predict_wp, predict_wp_batch, seconds_elapsed, OVERTIME, REGULATION


def parse_marker_time(marker_str, period):
    if pd.isna(marker_str):
        return None
    try:
        parts = str(marker_str).split(':')
        minutes = int(parts[0])
        seconds = int(parts[1])
        period_seconds_left = max(minutes * 60 + seconds, 0)     # the feed once wrote 00:-1
        if period <= 4:
            remaining_periods = 4 - period
            total_remaining = period_seconds_left + remaining_periods * 600
        else:
            total_remaining = period_seconds_left
        return total_remaining
    except (ValueError, IndexError):
        return None


def detect_team_a(game, teams):
    """Auto-detect which team maps to POINTS_A."""
    scoring = game[game['POINTS_A'].notna() & game['CODETEAM'].isin(teams)]
    prev_a, prev_b = 0, 0
    for _, row in scoring.iterrows():
        try:
            a, b = int(float(row['POINTS_A'])), int(float(row['POINTS_B']))
        except (ValueError, TypeError):
            continue
        team = row['CODETEAM']
        if a > prev_a and b == prev_b:
            return team
        elif b > prev_b and a == prev_a:
            return [t for t in teams if t != team][0]
        prev_a, prev_b = a, b
    return teams[0]


def steady_clock(elapsed):
    """For each play, the index of the play whose clock it takes, so that time never runs backwards.

    A few plays carry a wrong clock. The longest run of times that fits the order of play is trusted, and every other
    play takes the clock of the trusted play before it (or of the first one, at the start)."""
    tails, tail_at, back = [], [], [None] * len(elapsed)
    for i, e in enumerate(elapsed):
        k = bisect_right(tails, e)
        back[i] = tail_at[k - 1] if k else None
        if k == len(tails):
            tails.append(e)
            tail_at.append(i)
        else:
            tails[k], tail_at[k] = e, i
    trusted, i = set(), tail_at[-1] if tail_at else None
    while i is not None:
        trusted.add(i)
        i = back[i]
    out, last = [], min(trusted, default=None)
    for i in range(len(elapsed)):
        last = i if i in trusted else last
        out.append(last)
    return out


def process_game(game_df, teams, edge=None):
    """Process a single game into a scoring timeline, in the order of play.

    `edge` = the margin team A is expected to win by before tip-off (wp_model_utils.game_edge)."""
    team_a = detect_team_a(game_df, teams)
    team_b = [t for t in teams if t != team_a][0]

    plays = []
    last_a, last_b = 0, 0

    for _, row in game_df.iterrows():
        pts_a = row.get('POINTS_A')
        pts_b = row.get('POINTS_B')
        if pd.isna(pts_a) or pd.isna(pts_b):
            continue
        try:
            pts_a, pts_b = int(float(pts_a)), int(float(pts_b))
        except (ValueError, TypeError):
            continue
            
        if pts_a == last_a and pts_b == last_b:
            continue

        period = int(row['PERIOD']) if pd.notna(row['PERIOD']) else 1
        left = parse_marker_time(row.get('MARKERTIME'), period)
        if left is None:
            continue
        elapsed = seconds_elapsed(period, left - (4 - period) * 600 if period <= 4 else left)

        player = str(row.get('PLAYER', '')) if pd.notna(row.get('PLAYER')) else ''
        team = str(row.get('CODETEAM', '')) if pd.notna(row.get('CODETEAM')) else ''
        play_info = str(row.get('PLAYINFO', '')) if pd.notna(row.get('PLAYINFO')) else ''
        desc = f"{player} ({team})" + (f" — {play_info}" if play_info else "")
        plays.append((elapsed, left, period, pts_a, pts_b, desc))
        last_a, last_b = pts_a, pts_b

    timeline = []
    for source, (_, _, _, a, b, desc) in zip(steady_clock([p[0] for p in plays]), plays):
        e, left, period = plays[source][:3]
        timeline.append({
            'e': e,                        # seconds since tip-off (overtimes after the 40 minutes)
            's': left,                     # seconds left in regulation, or in the overtime being played
            'a': a,                        # team A score
            'b': b,                        # team B score
            'p': period,                   # period
            'd': desc,                     # play description
        })
    if timeline:
        probs = predict_wp_batch([t['a'] - t['b'] for t in timeline], [t['s'] for t in timeline], edge)
        for t, w in zip(timeline, probs):
            t['w'] = round(float(w), 4)    # WP for team A

    # Add final buzzer. Only a score proves an overtime: some regulation games have stray period-5 rows after the end.
    last_period = max([4] + [p[2] for p in plays])
    final_wp = 1.0 if last_a > last_b else (0.0 if last_a < last_b else 0.5)
    timeline.append({
        'e': REGULATION + (last_period - 4) * OVERTIME, 's': 0, 'a': last_a, 'b': last_b,
        'w': final_wp, 'p': last_period, 'd': 'Final Buzzer',
    })

    return timeline, team_a, team_b, last_a, last_b


def scoring_runs(timeline, team_a, team_b, minimum=8):
    """Unanswered runs of `minimum`+ points: team, points, start and end in seconds since tip-off."""
    runs = []
    team, pts, start = None, 0, None
    last_a, last_b = 0, 0
    for t in timeline:
        if t['a'] == last_a and t['b'] == last_b:
            continue                       # the final buzzer
        scorer = team_a if t['a'] > last_a else team_b
        gained = (t['a'] - last_a) if t['a'] > last_a else (t['b'] - last_b)
        if scorer == team:
            pts += gained
        else:
            if pts >= minimum:
                runs.append({'t': team, 'p': pts, 'st': start, 'en': t['e']})
            team, pts, start = scorer, gained, t['e']
        last_a, last_b = t['a'], t['b']
    if pts >= minimum:
        runs.append({'t': team, 'p': pts, 'st': start, 'en': timeline[-1]['e']})
    return runs


@functools.lru_cache(maxsize=1)
def play_figures():
    """Play code -> the figures it adds to, as the official box score counts them (every feed since 2007-08)."""
    from possessions import MAKE_POINTS        # here: possessions imports this module (through big_moments)
    table = {code: {'fga': 1} for code in FGA_TYPES}
    for code in ('3FGM', '3FGA', '3FGAB'):
        table[code]['fg3a'] = 1
    for code, points in MAKE_POINTS.items():
        table[code].update(pts=points, fgm=1, **({'fg3m': 1} if points == 3 else {}))
    table.update({code: {'fta': 1} for code in FTA_TYPES})
    table['FTM'].update(pts=1, ftm=1)
    table.update(O={'reb': 1, 'orb': 1}, D={'reb': 1, 'drb': 1}, AS={'ast': 1}, ST={'stl': 1}, TO={'to': 1},
                 FV={'blk': 1}, AG={'blocked': 1}, RV={'drawn': 1})
    table.update({code: {'fouls': 1} for code in FOULS | {'OF'}})     # an offensive foul counts here too
    return table


def count_plays(codes):
    """The figures of a set of plays."""
    total, table = Counter(), play_figures()
    for code in codes:
        total.update(table.get(code, {}))
    return total


def pir(s):
    """The league's Performance Index Rating of one line."""
    return (s['pts'] + s['reb'] + s['ast'] + s['stl'] + s['blk'] + s['drawn']
            - (s['fga'] - s['fgm']) - (s['fta'] - s['ftm']) - s['to'] - s['blocked'] - s['fouls'])


def short_names(players):
    """(team, full name) of each player -> surname, with as much of the first name as tells two of a team apart."""
    split = [(team, *[part.strip() for part in (name.split(',', 1) + [''])[:2]]) for team, name in players]
    names = []
    for (team, last, first), (_, full) in zip(split, players):
        others = [f for t, l, f in split if (t, l) == (team, last) and f != first]
        if ',' not in full:
            names.append(full)
        elif not others:
            names.append(last.title())
        else:
            size = next((n for n in range(1, len(first)) if not any(f.startswith(first[:n]) for f in others)), len(first))
            names.append(f'{first[:size].title()}. {last.title()}')
    return names


def without_nobody(plays):
    """Drops the feed's ids for nobody (coaches, and in 2007-08 players who were not in the game), whose plays the
    official figures do not count: they have no shirt number and never shoot or come on. Team plays (no id) stay."""
    real = plays['DORSAL'].notna() | plays['PLAYTYPE'].isin(FGA_TYPES | FTA_TYPES | {'IN', 'OUT'})
    return plays[(plays['PLAYER_ID'] == '') | real.groupby(plays['PLAYER_ID']).transform('any')]


def box_lines(plays, team_a, team_b):
    """One line per player id, team A first and by points; with them the impact list, which shows the same names."""
    codes = {team_a.strip(): team_a, team_b.strip(): team_b}      # as the game file names them
    plays = plays[plays['CODETEAM'].isin(codes)]
    lines = []
    for _, own in plays[(plays['PLAYER_ID'] != '') & (plays['PLAYER'] != '')].groupby('PLAYER_ID', sort=False):
        if own['PLAYTYPE'].isin(FOULS).all():       # fouled on the bench only: no line, as in the official box score
            continue
        lines.append((codes[own['CODETEAM'].iloc[0]], own['PLAYER'].iloc[0], count_plays(own['PLAYTYPE'])))
    names = short_names([(team, player) for team, player, _ in lines])
    keys = ('pts', 'reb', 'ast', 'stl', 'blk', 'to', 'fgm', 'fga', 'fg3m', 'fg3a', 'ftm', 'fta')
    box = [{'t': team, 'n': name, **{k: s[k] for k in keys}, 'pir': pir(s)}
           for (team, _, s), name in zip(lines, names)]
    impact = [{'n': name, 'p': s['pts'], 'h': s['reb'] + s['ast'] + s['stl'], 't': team}
              for (team, _, s), name in sorted(zip(lines, names), key=lambda x: x[0][1])]
    return (sorted(box, key=lambda x: (x['t'] != team_a, -x['pts'])),
            [p for p in impact if p['p'] > 0 or p['h'] > 0])


def four_factors(plays, team_a, team_b):
    """eFG%, TOV%, ORB% and FT rate of both teams, team rebounds and turnovers included."""
    totals = {team: count_plays(plays.loc[plays['CODETEAM'] == team.strip(), 'PLAYTYPE']) for team in (team_a, team_b)}
    factors = []
    for team, other in ((team_a, team_b), (team_b, team_a)):
        s = totals[team]
        possessions = s['fga'] + 0.44 * s['fta'] + s['to']
        rebounds = s['orb'] + totals[other]['drb']
        factors.append({'t': team,
                        'eFG': round((s['fgm'] + 0.5 * s['fg3m']) / s['fga'] * 100, 1) if s['fga'] else 0,
                        'TOV': round(s['to'] / possessions * 100, 1) if possessions else 0,
                        'ORB': round(s['orb'] / rebounds * 100, 1) if rebounds else 0,
                        'FTR': round(s['fta'] / s['fga'] * 100, 1) if s['fga'] else 0})
    return factors


def stripped(game_df):
    """The plays the box score counts, without the spaces the feed puts around codes, ids and names."""
    columns = ['CODETEAM', 'PLAYER_ID', 'PLAYER', 'PLAYTYPE']
    plays = game_df[columns].fillna('').astype(str).apply(lambda column: column.str.strip())
    plays['DORSAL'] = game_df.get('DORSAL')
    return without_nobody(plays)


def extract_advanced_stats(game_df, team_a, team_b):
    stats = {}
    gc = game_df['Gamecode'].iloc[0] if 'Gamecode' in game_df else '?'      # for the error messages
    
    # Calculate Quarter Margins
    try:
        q_scores = game_df.groupby('PERIOD')[['POINTS_A', 'POINTS_B']].max().reset_index()
        q_scores['Q_PTS_A'] = q_scores['POINTS_A'].diff().fillna(q_scores['POINTS_A'])
        q_scores['Q_PTS_B'] = q_scores['POINTS_B'].diff().fillna(q_scores['POINTS_B'])
        
        q_margins = []
        for _, row in q_scores.iterrows():
            q_margins.append({
                'p': int(row['PERIOD']),
                'a': int(row['Q_PTS_A']),
                'b': int(row['Q_PTS_B'])
            })
        stats['q'] = q_margins
    except Exception as e:
        print(f'    [Error] game {gc}: quarters: {e}')
        stats['q'] = []
        
    # Box score, player impact and four factors
    try:
        stats['b'], stats['i'] = box_lines(stripped(game_df), team_a, team_b)
    except Exception as e:
        print(f'    [Error] game {gc}: box score and player impact: {e}')
        stats['b'], stats['i'] = [], []
    try:
        stats['f'] = four_factors(stripped(game_df), team_a, team_b)
    except Exception as e:
        print(f'    [Error] game {gc}: four factors: {e}')
        stats['f'] = []

    # Top Lineups
    try:
        def get_cont_time(period, clock):
            if pd.isna(clock) or pd.isna(period): return 0.0
            try:
                m, s = map(int, str(clock).split(':'))
                minutes_remaining = m + s/60.0
                period = int(period)
                if period <= 4: return (period - 1) * 10.0 + (10.0 - minutes_remaining)
                else: return 40.0 + (period - 5) * 5.0 + (5.0 - minutes_remaining)
            except: return 0.0

        game_df['GameTimeMinute'] = game_df.apply(lambda row: get_cont_time(row['PERIOD'], row['MARKERTIME']), axis=1)
        active_lineups = {team_a: set(), team_b: set()}
        curr_a = {'l': frozenset(), 'st': 0.0, 'pf': 0, 'pa': 0}
        curr_b = {'l': frozenset(), 'st': 0.0, 'pf': 0, 'pa': 0}
        stints = []
        pra, prb = 0, 0
        
        for i in range(len(game_df)):
            row = game_df.iloc[i]
            time, ptype, team = row['GameTimeMinute'], row['PLAYTYPE'], row['CODETEAM']
            pa, pb = row.get('POINTS_A'), row.get('POINTS_B')
            try: pa, pb = int(float(pa)), int(float(pb))
            except: pa, pb = pra, prb
            
            p = str(row['PLAYER']) if pd.notna(row['PLAYER']) else None
            if p and ptype in ['IN', 'OUT']:
                clean = p.split(',')[0].title() if ',' in p else p
                if team == team_a:
                    stints.append({'t': team_a, 'l': frozenset(active_lineups[team_a]), 'd': time - curr_a['st'], 'pf': pa - curr_a['pf'], 'pa': pb - curr_a['pa']})
                    if ptype == 'IN': active_lineups[team_a].add(clean)
                    elif clean in active_lineups[team_a]: active_lineups[team_a].remove(clean)
                    curr_a = {'l': frozenset(active_lineups[team_a]), 'st': time, 'pf': pa, 'pa': pb}
                elif team == team_b:
                    stints.append({'t': team_b, 'l': frozenset(active_lineups[team_b]), 'd': time - curr_b['st'], 'pf': pb - curr_b['pf'], 'pa': pa - curr_b['pa']})
                    if ptype == 'IN': active_lineups[team_b].add(clean)
                    elif clean in active_lineups[team_b]: active_lineups[team_b].remove(clean)
                    curr_b = {'l': frozenset(active_lineups[team_b]), 'st': time, 'pf': pb, 'pa': pa}
            pra, prb = pa, pb

        final_time = game_df['GameTimeMinute'].iloc[-1] if not game_df.empty else 40.0
        stints.append({'t': team_a, 'l': curr_a['l'], 'd': final_time - curr_a['st'], 'pf': pra - curr_a['pf'], 'pa': prb - curr_a['pa']})
        stints.append({'t': team_b, 'l': curr_b['l'], 'd': final_time - curr_b['st'], 'pf': prb - curr_b['pf'], 'pa': pra - curr_b['pa']})
        
        sdf = pd.DataFrame(stints)
        sdf = sdf[sdf['l'].apply(len) == 5].copy()
        if not sdf.empty:
            sdf['l_str'] = sdf['l'].apply(lambda x: ' + '.join(sorted(list(x))))
            agg = sdf.groupby(['t', 'l_str']).agg({'d': 'sum', 'pf': 'sum', 'pa': 'sum'}).reset_index()
            agg['net'] = agg['pf'] - agg['pa']
            agg = agg[agg['d'] >= 1.5]
            
            top_lu = []
            for t in [team_a, team_b]:
                t_agg = agg[agg['t'] == t].sort_values('net', ascending=False)
                for _, r in t_agg.head(2).iterrows():
                    top_lu.append({'t': r['t'], 'l': r['l_str'], 'd': round(r['d'], 1), 'n': int(r['net'])})
                bot = t_agg.tail(1)
                if not bot.empty and bot.iloc[0]['net'] < 0:
                    top_lu.append({'t': bot.iloc[0]['t'], 'l': bot.iloc[0]['l_str'], 'd': round(bot.iloc[0]['d'], 1), 'n': int(bot.iloc[0]['net'])})
            stats['l'] = top_lu
        else: stats['l'] = []
    except Exception as e:
        print(f'    [Error] game {gc}: lineups: {e}')
        stats['l'] = []

    return {k: stats[k] for k in ('q', 'i', 'f', 'l', 'b')}


@functools.lru_cache(maxsize=1)
def season_shots(year):
    """One season's shot rows, or None without a shot file."""
    path = f'data/shot_data_{year}_{year}.csv'
    return pd.read_csv(path, low_memory=False) if os.path.exists(path) else None


def minute_period(minute):
    """Period of a game minute as the shot feed counts it (1-40, then five a period of overtime)."""
    return (minute - 1) // 10 + 1 if minute <= 40 else 5 + (minute - 41) // 5


def published_shots(game_file):
    """The shots in the game file already on disk: kept when the shot data lacks the game."""
    try:
        with open(game_file, encoding='utf-8') as f:
            return json.load(f)['adv']['s']
    except (OSError, ValueError, KeyError):
        return []


def extract_shot_data(year, gamecode, team_a, team_b):
    try:
        shots_df = season_shots(year)
        if shots_df is None: return []
        shots_df = shots_df[shots_df['Gamecode'] == gamecode]
        if shots_df.empty: return []
        
        shots_df = shots_df[shots_df['ID_ACTION'].str.contains('2FG|3FG', na=False)].copy()
        shots_df['COORD_X'] = pd.to_numeric(shots_df['COORD_X'], errors='coerce')
        shots_df['COORD_Y'] = pd.to_numeric(shots_df['COORD_Y'], errors='coerce')
        shots_df = shots_df.dropna(subset=['COORD_X', 'COORD_Y'])
        shots_df['MADE'] = shots_df['ID_ACTION'].str.contains('2FGM|3FGM', na=False).astype(int)
        
        shots_list = []
        for _, r in shots_df.iterrows():
            t = r['TEAM']
            if t not in [team_a, team_b]: continue
            p = str(r.get('PLAYER', ''))
            clean = p.split(',')[0].title() if ',' in p else p
            shots_list.append({
                't': t,
                'n': clean,
                'x': float(r['COORD_X']),
                'y': float(r['COORD_Y']),
                'm': int(r['MADE']),
                'q': minute_period(int(r['MINUTE'])),      # the feed has no period column
            })
        return shots_list
    except Exception as e:
        print(f'      [Shot Parsing Error]: {e}')
        return []


def process_season(year):
    """Process one season's PBP data."""
    csv_path = f'data_cache/pbp_{year}.csv'
    if not os.path.exists(csv_path):
        print(f"  [SKIP] {csv_path} not found")
        return None

    print(f"  Processing season {year}-{str(year+1)[-2:]}...")
    df = pd.read_csv(csv_path, low_memory=False)

    # Get unique gamecodes
    gamecodes = sorted(df['Gamecode'].unique())
    games_index = []
    out_dir = f'docs/data/{year}'
    os.makedirs(out_dir, exist_ok=True)

    for gc in gamecodes:
        game = in_play_order(df[df['Gamecode'] == gc])      # file order is play order (pbp_order.py)
        teams = [t for t in game['CODETEAM'].dropna().unique() if t and str(t).strip()]
        if len(teams) < 2:
            continue

        try:
            edge = game_edge(year, gc)     # the home side is team A in every game of the feed
            timeline, team_a, team_b, score_a, score_b = process_game(game, teams, edge)
            adv = extract_advanced_stats(game, team_a, team_b)
            adv['r'] = scoring_runs(timeline, team_a, team_b)
            shots = (extract_shot_data(year, gc, team_a, team_b)
                     or published_shots(os.path.join(out_dir, f'{gc}.json')))
            if shots: adv['s'] = shots
            
            
            # Extract Round
            round_val = game['Round'].dropna().iloc[0] if not game['Round'].dropna().empty else "Unknown"
            
            # Extract Full Team Names
            ta_name = game[game['CODETEAM'] == team_a]['TEAM'].dropna().iloc[0] if not game[game['CODETEAM'] == team_a]['TEAM'].dropna().empty else team_a
            tb_name = game[game['CODETEAM'] == team_b]['TEAM'].dropna().iloc[0] if not game[game['CODETEAM'] == team_b]['TEAM'].dropna().empty else team_b

        except Exception as e:
            print(f"    Error on gamecode {gc}: {e}")
            continue

        if len(timeline) < 5:
            continue

        # Save game timeline
        game_file = os.path.join(out_dir, f'{gc}.json')
        with open(game_file, 'w') as f:
            json.dump({'ta': team_a, 'tb': team_b, 'w0': round(predict_wp(0, REGULATION, edge), 4),   # before tip-off
                       'timeline': timeline, 'adv': adv}, f,
                     separators=(',', ':'))

        games_index.append({
            'gc': int(gc),
            'rnd': int(round_val) if str(round_val).isdigit() else str(round_val),
            'ta': team_a,
            'ta_name': str(ta_name),
            'tb': team_b,
            'tb_name': str(tb_name),
            'sa': int(score_a),
            'sb': int(score_b),
        })

    # Save games index
    index_file = os.path.join(out_dir, 'games.json')
    with open(index_file, 'w') as f:
        json.dump(games_index, f, separators=(',', ':'))

    print(f"    Processed {len(games_index)} games for {year}")
    return {'season': year, 'label': season_label(year), 'count': len(games_index)}


def existing_season_meta(year, data_root='docs/data'):
    """seasons.json entry for a season that was not reprocessed this run."""
    index_file = os.path.join(data_root, str(year), 'games.json')
    if not os.path.exists(index_file):
        return None
    with open(index_file) as f:
        count = len(json.load(f))
    return {'season': year, 'label': season_label(year), 'count': count}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description='Build WP replay JSON from data_cache/pbp_{year}.csv')
    parser.add_argument('--seasons', type=int, nargs='+', default=None,
                        help='Seasons to (re)process (default: every season). '
                             'seasons.json always lists every season with replay data.')
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    targets = set(args.seasons) if args.seasons else set(ALL_SEASONS)
    os.makedirs('docs/data', exist_ok=True)
    seasons_meta = []

    for year in sorted(set(ALL_SEASONS) | targets):
        result = process_season(year) if year in targets else None
        if result is None:
            result = existing_season_meta(year)
        if result:
            seasons_meta.append(result)

    # Save seasons index
    with open('docs/data/seasons.json', 'w') as f:
        json.dump(seasons_meta, f, indent=2)

    print(f"\nDone! Processed {len(targets)} season(s); seasons.json lists {len(seasons_meta)}.")
    print(f"Total games: {sum(s['count'] for s in seasons_meta)}")


if __name__ == '__main__':
    main()
