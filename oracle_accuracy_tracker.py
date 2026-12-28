"""
Oracle Accuracy Tracker for EuroLeague.

Two modes:
  1. Backtest  — replays the Oracle's game formula on every played game,
                 rating each round only from games played before its first
                 day (adjusted net, Elo, home splits, home advantage), as
                 the Oracle would have before the round. Round 1 uses last
                 season's Elo only. Saves
                 oracle_backtest_predictions.json.
  2. Track     — reads backtest + the official (pre-round) oracle forecasts,
                 matches against actual results, and computes accuracy metrics.
                 Saves oracle_accuracy.json + oracle_accuracy.png.

Usage:
    python oracle_accuracy_tracker.py              # backtest + track + visualize
    python oracle_accuracy_tracker.py --no-backtest  # skip backtest regeneration
"""

from season_config import CURRENT_SEASON
from round_files import ROUNDS_DIR, round_out, round_path
import json
import os
import argparse
from datetime import datetime

import numpy as np
import pandas as pd

from oracle_forecasts import official_forecasts
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec

from calculate_elo import _load_prior_season_elos, elo_ratings
from oracle_model import NEUTRAL_PHASE, add_season_threes, forecast_net, game_forecast, team_split_stats


def round_of(game_code, rounds):
    """Round of a game: its schedule gameday, else (code - 1) // 10 + 1
    (play-in and playoffs, as the adjusted ratings number them)."""
    return rounds.get(game_code, (game_code - 1) // 10 + 1)


def load_schedule(path):
    """({game code: regular-season round}, {game code: date}) from a schedule_{S}.json."""
    if not os.path.exists(path):
        return {}, {}
    with open(path, encoding='utf-8') as f:
        schedule = json.load(f)
    rounds, dates = {}, {}
    for g in schedule:
        try:
            code = int(str(g['gamecode']).split('_')[-1])
        except (KeyError, ValueError):
            continue
        if g.get('round') == 'RS':
            try:
                rounds[code] = int(g['gameday'])
            except (KeyError, ValueError):
                pass
        try:
            dates[code] = datetime.strptime(g['date'], '%b %d, %Y')
        except (KeyError, ValueError):
            pass
    return rounds, dates


def neutral_games(path):
    """Codes of the Final Four games in a schedule_{S}.json: one venue, so no home advantage."""
    if not os.path.exists(path):
        return set()
    with open(path, encoding='utf-8') as f:
        return {int(str(g['gamecode']).split('_')[-1]) for g in json.load(f) if g.get('round') == NEUTRAL_PHASE}


def round_starts(rounds, dates):
    """{round: first scheduled date} over every scheduled game with a date."""
    starts = {}
    for code, d in dates.items():
        r = round_of(code, rounds)
        starts[r] = min(starts.get(r, d), d)
    return starts


def games_before(played, rnd, start):
    """Played games the Oracle had before round `rnd`: dated before its first
    day; by round number when either date is missing."""
    if start is None:
        return played[played['Round'] < rnd]
    dated = played['Date'].notna()
    return played[(dated & (played['Date'] < start))
                  | (~dated & (played['Round'] < rnd))]


def forecast_round(games, known, prior_elos, neutral=frozenset()):
    """Backtest records for one round's games, rated from `known` games only.

    With no known games (round 1) the forecast rests on last season's Elo alone.
    Three-point luck is discounted when `known` has oracle_model.THREE_COLUMNS.
    `neutral` = game codes without a home side (neutral_games).
    """
    known = known.sort_values('GameCode')
    adj = forecast_net(known.to_dict('records'))
    elo = dict(prior_elos)
    elo.update(elo_ratings(known.to_dict('records'), prior_elos)[0])
    stats = team_split_stats(known)

    records = []
    for row in games.itertuples(index=False):
        home, away = row.LocalTeam, row.RoadTeam
        prob, margin = game_forecast(home, away, adj, elo, stats, neutral=int(row.GameCode) in neutral)
        home_win_prob = round(prob, 1)
        predicted_winner = home if home_win_prob >= 50 else away
        actual_winner = row.Winner
        prob_correct = home_win_prob / 100 if actual_winner == home else (100 - home_win_prob) / 100
        records.append({
            'GameCode':        int(row.GameCode),
            'Round':           int(row.Round),
            'Home':            home,
            'Away':            away,
            'HomeWinProb':     home_win_prob,
            'PredictedMargin': round(margin, 2),
            'PredictedWinner': predicted_winner,
            'ActualWinner':    actual_winner,
            'Correct':         predicted_winner == actual_winner,
            'ProbCorrect':     round(prob_correct, 4),
            'KnownGames':      len(known),
        })
    return records


def backtest(results, rounds, dates, prior_elos, neutral=frozenset()):
    """Records for every played game, each rated from the games before its round."""
    played = results[(results['LocalScore'] > 0) & (results['RoadScore'] > 0)
                     & (results['LocalTeam'] != 'UNKNOWN')
                     & (results['RoadTeam'] != 'UNKNOWN')].copy()
    played['GameCode'] = played['GameCode'].astype(int)
    played['Round'] = [round_of(gc, rounds) for gc in played['GameCode']]
    played['Date'] = [dates.get(gc) for gc in played['GameCode']]
    played['Date'] = pd.to_datetime(played['Date'])
    starts = round_starts(rounds, dates)

    records = []
    for rnd in sorted(played['Round'].unique()):
        start = starts.get(rnd)
        known = games_before(played, rnd, None if start is None else pd.Timestamp(start))
        records += forecast_round(played[played['Round'] == rnd], known, prior_elos, neutral)
    return records


def run_backtest():
    """
    Generate oracle predictions for every played game, each round rated only
    from the games before it. Saves oracle_backtest_predictions.json.
    """
    print("Running historical backtest (ratings as of each round)...")
    results = pd.read_json('mvp_game_results.json')
    results = add_season_threes(results, CURRENT_SEASON)
    schedule = f'schedule_{CURRENT_SEASON}.json'
    rounds, dates = load_schedule(schedule)
    records = backtest(results, rounds, dates, _load_prior_season_elos(CURRENT_SEASON), neutral_games(schedule))

    with open(round_out('oracle_backtest_predictions.json'), 'w') as f:
        json.dump(records, f, indent=2)
    print(f"Backtest saved: {len(records)} games across "
          f"{len(set(r['Round'] for r in records))} rounds.")
    return records


def results_by_game(results, rounds):
    """{(round, home, away): (game code, winner)} of played games. The round tells a
    regular-season game from a playoff game of the same two teams on the same court."""
    played = results[(results['LocalScore'] > 0) & (results['RoadScore'] > 0)]
    return {(round_of(int(r.GameCode), rounds), r.LocalTeam, r.RoadTeam): (int(r.GameCode), r.Winner)
            for r in played.itertuples(index=False)}


def load_oracle_forecasts():
    """
    Scan for saved oracle forecast JSONs and extract predictions that have
    matching actual results.
    """
    results = pd.read_json('mvp_game_results.json')
    actual_map = results_by_game(results, load_schedule(f'schedule_{CURRENT_SEASON}.json')[0])

    # Grade only each round's pre-round forecast, so a game is graded once
    # and never with a forecast made after it was played.
    records = []
    for round_num, fname in sorted(official_forecasts(ROUNDS_DIR).items()):
        with open(fname) as f:
            data = json.load(f)

        preds = data.get('predictions', [])
        for p in preds:
            home, away = p['Local'], p['Road']
            code, actual = actual_map.get((round_num, home, away), (None, None))
            if actual is None:
                continue  # game not yet played

            home_win_prob    = p['HomeWinProb']
            predicted_winner = home if home_win_prob >= 50 else away
            correct          = predicted_winner == actual
            prob_correct     = home_win_prob / 100 if actual == home else (100 - home_win_prob) / 100

            records.append({
                'GameCode':        code,
                'Round':           round_num,
                'Home':            home,
                'Away':            away,
                'HomeWinProb':     home_win_prob,
                'PredictedWinner': predicted_winner,
                'ActualWinner':    actual,
                'Correct':         correct,
                'ProbCorrect':     round(prob_correct, 4),
                'Source':          fname,
            })

    return records


def merge_records(backtest_records, live_records):
    """Live forecasts plus backtest records for games no live forecast graded.

    A game is counted once; the live forecast wins.
    """
    live_games = {r['GameCode'] for r in live_records}
    return [r for r in backtest_records if r['GameCode'] not in live_games] + list(live_records)


def compute_metrics(records):
    """Compute accuracy, Brier score, log-loss, and calibration buckets."""
    if not records:
        return {}

    df = pd.DataFrame(records)
    n  = len(df)

    accuracy   = df['Correct'].mean()
    brier      = ((df['ProbCorrect'] - 1) ** 2).mean()   # MSE vs outcome=1
    log_loss   = -np.log(df['ProbCorrect'].clip(0.01, 0.99)).mean()

    # Calibration buckets: group by predicted confidence
    df['Conf'] = df['HomeWinProb'].apply(lambda p: p if p >= 50 else 100 - p)
    bins   = [50, 60, 70, 80, 90, 101]
    labels = ['50-60%', '60-70%', '70-80%', '80-90%', '90%+']
    df['Bucket'] = pd.cut(df['Conf'], bins=bins, labels=labels, right=False)

    calibration = []
    for bucket in labels:
        sub = df[df['Bucket'] == bucket]
        if len(sub) == 0:
            continue
        calibration.append({
            'Bucket':       bucket,
            'Count':        len(sub),
            'Accuracy':     round(sub['Correct'].mean() * 100, 1),
            'AvgConfidence':round(sub['Conf'].mean(), 1),
        })

    # Per-round accuracy
    per_round = (
        df[df['Round'] > 0]
        .groupby('Round')
        .agg(Games=('Correct', 'count'), Accuracy=('Correct', 'mean'))
        .reset_index()
        .sort_values('Round')
    )
    per_round['Accuracy'] = (per_round['Accuracy'] * 100).round(1)

    return {
        'n_games':     n,
        'accuracy':    round(accuracy * 100, 1),
        'brier_score': round(brier, 4),
        'log_loss':    round(log_loss, 4),
        'calibration': calibration,
        'per_round':   per_round.to_dict(orient='records'),
    }


def visualize(metrics, records):
    """Generate oracle_accuracy.png."""
    per_round   = pd.DataFrame(metrics['per_round'])
    calibration = pd.DataFrame(metrics['calibration'])

    fig = plt.figure(figsize=(16, 10))
    fig.patch.set_facecolor('#0f172a')

    gs = gridspec.GridSpec(2, 2, figure=fig, hspace=0.45, wspace=0.35)

    ax_trend = fig.add_subplot(gs[0, :])   # full-width top
    ax_cal   = fig.add_subplot(gs[1, 0])
    ax_dist  = fig.add_subplot(gs[1, 1])

    text_color  = '#e2e8f0'
    grid_color  = '#334155'
    accent      = '#fbbf24'
    green       = '#22c55e'
    blue        = '#38bdf8'

    for ax in [ax_trend, ax_cal, ax_dist]:
        ax.set_facecolor('#1e293b')
        ax.tick_params(colors=text_color, labelsize=9)
        for spine in ax.spines.values():
            spine.set_edgecolor(grid_color)
        ax.grid(color=grid_color, linewidth=0.5, alpha=0.6)

    # ── Top: per-round accuracy trend ────────────────────────────────────────
    MIN_FULL_ROUND = 5  # rounds with fewer games are makeup/rescheduled games
    if not per_round.empty:
        full   = per_round[per_round['Games'] >= MIN_FULL_ROUND]
        makeup = per_round[per_round['Games'] <  MIN_FULL_ROUND]

        # Main trend line through full rounds only
        ax_trend.plot(full['Round'], full['Accuracy'],
                      color=accent, linewidth=2.0, marker='o', markersize=5,
                      label='Full round (≥5 games)')
        # Makeup games as hollow markers — not connected to the line
        if not makeup.empty:
            ax_trend.scatter(makeup['Round'], makeup['Accuracy'],
                             color='#94a3b8', s=50, marker='o', zorder=5,
                             linewidths=1.5, facecolors='none',
                             label='Makeup game (<5 games)')

        ax_trend.axhline(metrics['accuracy'], color=green, linewidth=1.5,
                         linestyle='--', label=f"Season avg {metrics['accuracy']}%")
        ax_trend.axhline(50, color='#64748b', linewidth=1.0, linestyle=':')
        ax_trend.set_ylim(0, 110)
        ax_trend.set_xlabel('Round', color=text_color, fontsize=10)
        ax_trend.set_ylabel('Accuracy %', color=text_color, fontsize=10)
        ax_trend.set_title('Prediction Accuracy by Round', color=text_color,
                            fontsize=13, fontweight='bold')
        ax_trend.legend(facecolor='#1e293b', labelcolor=text_color, fontsize=9)
        # Annotate full rounds
        for _, row in full.iterrows():
            ax_trend.annotate(f"{row['Accuracy']:.0f}%",
                              (row['Round'], row['Accuracy']),
                              textcoords='offset points', xytext=(0, 8),
                              color=text_color, fontsize=7, ha='center')
        # Annotate makeup games with game count
        for _, row in makeup.iterrows():
            ax_trend.annotate(f"{row['Accuracy']:.0f}%\n(n={row['Games']})",
                              (row['Round'], row['Accuracy']),
                              textcoords='offset points', xytext=(0, 10),
                              color='#94a3b8', fontsize=7, ha='center')

    # ── Bottom-left: calibration bar chart ───────────────────────────────────
    if not calibration.empty:
        x = range(len(calibration))
        bars = ax_cal.bar(x, calibration['Accuracy'], color=blue, alpha=0.8, width=0.6)
        # Overlay expected (midpoint of confidence bucket)
        mids = [55, 65, 75, 85, 95]
        for i, mid in enumerate(mids[:len(calibration)]):
            ax_cal.plot(i, mid, marker='D', color=accent, markersize=7, zorder=5)
        ax_cal.set_xticks(list(x))
        ax_cal.set_xticklabels(calibration['Bucket'], rotation=30, ha='right')
        ax_cal.set_ylim(0, 110)
        ax_cal.set_ylabel('Actual Win Rate %', color=text_color, fontsize=10)
        ax_cal.set_title('Calibration by Confidence Bucket\n(diamond = expected)',
                          color=text_color, fontsize=11, fontweight='bold')
        for bar, acc, cnt in zip(bars, calibration['Accuracy'], calibration['Count']):
            ax_cal.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 2,
                        f"{acc:.0f}%\n(n={cnt})", ha='center', va='bottom',
                        color=text_color, fontsize=8)

    # ── Bottom-right: confidence distribution ────────────────────────────────
    df = pd.DataFrame(records)
    conf = df['HomeWinProb'].apply(lambda p: p if p >= 50 else 100 - p)
    ax_dist.hist(conf, bins=20, range=(50, 100), color=accent, alpha=0.8, edgecolor='#0f172a')
    ax_dist.set_xlabel('Confidence %', color=text_color, fontsize=10)
    ax_dist.set_ylabel('Games', color=text_color, fontsize=10)
    ax_dist.set_title('Distribution of Prediction Confidence',
                       color=text_color, fontsize=11, fontweight='bold')

    # ── Header summary ────────────────────────────────────────────────────────
    fig.suptitle(
        f"ORACLE ACCURACY TRACKER  —  {metrics['n_games']} games  |  "
        f"Accuracy: {metrics['accuracy']}%  |  "
        f"Brier: {metrics['brier_score']:.4f}  |  "
        f"Log-loss: {metrics['log_loss']:.4f}",
        color=accent, fontsize=14, fontweight='bold', y=0.98
    )

    round_suffix = os.environ.get('EUROLEAGUE_ROUND_SUFFIX', '')
    outfile = round_out(f'oracle_accuracy{round_suffix}.png')
    plt.savefig(outfile, dpi=150, bbox_inches='tight', facecolor='#0f172a')
    print(f"Saved {outfile}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--no-backtest', action='store_true',
                        help='Skip backtest regeneration, use existing file')
    args = parser.parse_args()

    # 1. Backtest
    if not args.no_backtest or not os.path.exists(round_path('oracle_backtest_predictions.json')):
        backtest_records = run_backtest()
    else:
        with open(round_path('oracle_backtest_predictions.json')) as f:
            backtest_records = json.load(f)
        print(f"Loaded existing backtest: {len(backtest_records)} games.")

    # 2. Merge with any live oracle forecast JSONs that have played results
    live_records = load_oracle_forecasts()
    if live_records:
        print(f"Found {len(live_records)} verified predictions from saved oracle forecasts.")

    # Combine — live forecasts take priority over backtest for same game
    all_records = merge_records(backtest_records, live_records)

    # 3. Compute metrics
    metrics = compute_metrics(all_records)

    print(f"\n{'='*60}")
    print(f"  ORACLE ACCURACY SUMMARY — {metrics['n_games']} games")
    print(f"{'='*60}")
    print(f"  Overall accuracy : {metrics['accuracy']}%")
    print(f"  Brier score      : {metrics['brier_score']}  (lower = better, random = 0.25)")
    print(f"  Log-loss         : {metrics['log_loss']}  (lower = better, random = 0.693)")
    print(f"\n  Calibration by confidence bucket:")
    for b in metrics['calibration']:
        print(f"    {b['Bucket']:8s}  {b['Count']:3d} games  →  actual win rate {b['Accuracy']}%")

    # 4. Save metrics JSON
    round_suffix = os.environ.get('EUROLEAGUE_ROUND_SUFFIX', '')
    out_json = round_out(f'oracle_accuracy{round_suffix}.json')
    with open(out_json, 'w') as f:
        json.dump(metrics, f, indent=2)
    print(f"\nMetrics saved to {out_json}")

    # 5. Visualize
    visualize(metrics, all_records)
