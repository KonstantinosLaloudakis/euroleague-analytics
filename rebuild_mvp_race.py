"""Rebuild past MVP race snapshots (mvp_rankings_{S}_R{N}.json).

Each round's ladder is recomputed from the season as it stood after that
round (games of gamedays 1..N): box scores, standings, clutch stats and WPA,
all with the current MVP formula. Run it after changing the formula so the
MVP race timeline is consistent from round to round.

Reads mvp_parsed_games.json, mvp_game_results.json, mvp_standings_derived.json,
schedule_{S}.json and data_cache/pbp_{S}.csv. The current round is left to the
pipeline. Rounds where nobody has 5 games yet are skipped (no file written).

Usage:
    python rebuild_mvp_race.py              # every round before the current one
    python rebuild_mvp_race.py --through 12
"""
import argparse
from round_files import round_out
import json
import os
import tempfile

import pandas as pd

from calculate_mvp_scores import compute_mvp_rankings
from calculate_wpa import play_wpa, summarize_wpa
from clutchStats import analyze_clutch_stats
from parse_mvp_data import compute_standings
from season_config import CURRENT_SEASON


def schedule_rounds(schedule):
    """{game code: gameday} for played regular-season games of a schedule list."""
    rounds = {}
    for g in schedule:
        if g.get('round') != 'RS' or str(g.get('played', '')).lower() != 'true':
            continue
        try:
            rounds[int(str(g['gamecode']).split('_')[-1])] = int(g['gameday'])
        except (KeyError, ValueError):
            continue
    return rounds


def games_through(rounds, n):
    """Game codes played in gamedays 1..n."""
    return {gc for gc, r in rounds.items() if r <= n}


def clutch_frame(pbp, season):
    """Clutch stats rows for a play-by-play cut (empty frame when none)."""
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, 'clutch.json')
        analyze_clutch_stats(season, season, full_df=pbp.copy(), output_path=out)
        if not os.path.exists(out):
            return pd.DataFrame()
        with open(out, encoding='utf-8') as f:
            return pd.DataFrame(json.load(f).get(str(season), []))


def wpa_lookup(plays):
    """{PLAYER NAME (upper): season WPA} from play_wpa rows."""
    summary = summarize_wpa(plays)
    return {p.upper().strip(): w for p, w in zip(summary['Player'], summary['Action_WPA'])}


def current_round(standings_path='mvp_standings_derived.json'):
    """The pipeline's round number: max team GP (see refresh_all)."""
    with open(standings_path, encoding='utf-8') as f:
        return max(t.get('GP', 0) for t in json.load(f).values())


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--through', type=int,
                        help='last round to rebuild (default: the round before the current one)')
    args = parser.parse_args()

    season = CURRENT_SEASON
    through = args.through or current_round() - 1

    games = pd.read_json('mvp_parsed_games.json')
    with open('mvp_game_results.json', encoding='utf-8') as f:
        results = json.load(f)
    with open(f'schedule_{season}.json', encoding='utf-8') as f:
        rounds = schedule_rounds(json.load(f))
    pbp = pd.read_csv(f'data_cache/pbp_{season}.csv', low_memory=False)
    plays = play_wpa(pbp)  # once: WPA per play is the same in every cut

    for n in range(1, through + 1):
        codes = games_through(rounds, n)
        ranking = compute_mvp_rankings(
            games[games['GameCode'].isin(codes)],
            compute_standings([r for r in results if int(r['GameCode']) in codes]),
            clutch_frame(pbp[pbp['Gamecode'].isin(codes)], season),
            wpa_lookup(plays[plays['Gamecode'].isin(codes)]),
        )
        out = round_out(f'mvp_rankings_{season}_R{n}.json')
        if ranking.empty:
            print(f"R{n}: nobody has 5 games yet, skipped")
            continue
        ranking.to_json(out, orient='records', indent=4)
        top = ', '.join(name.split(',')[0].title() for name in ranking['PlayerName'].head(5))
        print(f"R{n}: {len(codes)} games, {len(ranking)} ranked -> {out} (top 5: {top})")


if __name__ == '__main__':
    main()
