"""Scoring check for the expected-points (xPTS) model; writes a markdown report (local, reads every season).

  python evaluate_xpts.py                    # report to superpowers/reports/{today}-xpts-scoring-check.md
  python evaluate_xpts.py --out path.md

Part 1, per shot (leave-one-season-out): each season's field goals scored with make rates from every other
season, for the current bins (value x sector x 30 cm distance) and two baselines (league make rate by value;
4 zones: rim, mid-range, corner three, other three). Unreliable locations use the other seasons' make rate for
the value in both location models.
Part 2, per game (predictive): first-half mean of a margin measure vs second-half actual margin and win share,
per team-season (RS + TS). Measures: actual margin, current expected margin (actual free throws), expected
margin with expected free throws (FTA x the season's league free-throw percentage).
Decision rule (the xPTS scoring spec): adopt expected free throws if its pooled first-half -> second-half correlation
(margin) is at least the current measure's and it wins in at least half the seasons.
Pure helpers live in xpts_eval.py.
"""
import argparse
import os
import sys
import time
from datetime import date

import numpy as np
import pandas as pd

import build_shot_quality as bsq
import shot_games as sg
import shot_quality as sq
import xpts_eval as xe
from player_games import DTYPES
from season_config import ALL_SEASONS, CURRENT_SEASON, season_label

MODELS = [('value', 'Make rate by value (2 or 3)'), ('zone', '4 zones (rim, mid, corner 3, other 3)'),
          ('bins', 'Current bins (value x sector x 30 cm)')]
MEASURES = [('margin', 'Actual margin'), ('cur', 'Expected margin, actual free throws (current)'),
            ('xft', 'Expected margin, expected free throws (candidate)')]
N_BOOT = 2000


def _zone4(df):
    return np.where(df['zone'] == 'three', np.where(df['sector'] == 'corner', 'corner', 'above'), df['zone'])


def load_all(root='.', cache_dir=bsq.CACHE_DIR):
    loaded, boxes = {}, {}
    for s in ALL_SEASONS:
        df = bsq.load_season(s, root, cache_dir)
        if df is None:
            print(f'{s}: shot or player_games file missing, skipped')
            continue
        df['zone4'] = _zone4(df)
        loaded[s] = df
        boxes[s] = pd.read_csv(os.path.join(root, cache_dir, f'player_games_{s}.csv'), dtype=DTYPES)
    return loaded, boxes


def per_shot(loaded):
    """{season: {model: scores}} plus 'pooled', every season held out in turn."""
    rel = {s: d[d['reliable']] for s, d in loaded.items()}
    counts = {
        'bins': {s: sq.bin_rates(r) for s, r in rel.items()},
        'zone': {s: r.groupby(['value', 'zone4'])['made'].agg(att='size', made='sum').reset_index()
                 for s, r in rel.items()},
        'value': {s: d.groupby('value')['made'].agg(att='size', made='sum').reset_index()
                  for s, d in loaded.items()},
    }
    keys = {'bins': sq.KEYS, 'zone': ['value', 'zone4'], 'value': ['value']}
    out, made_all, probs_all = {}, [], {m: [] for m, _ in MODELS}
    for s, d in loaded.items():
        vr = xe.loso_rates(counts['value'], s, ['value']).set_index('value')['rate']
        value_p = d['value'].map(vr).to_numpy(dtype=float)
        out[s] = {}
        for m, _ in MODELS:
            if m == 'value':
                p = value_p
            else:
                rates = xe.loso_rates(counts[m], s, keys[m])
                p = d[keys[m]].merge(rates, on=keys[m], how='left')['rate'].to_numpy(dtype=float)
                p = np.where(d['reliable'].to_numpy(), p, value_p)
            out[s][m] = xe.shot_scores(d['made'], p)
            probs_all[m].append(p)
        made_all.append(d['made'].to_numpy())
    made = np.concatenate(made_all)
    out['pooled'] = {m: xe.shot_scores(made, np.concatenate(probs_all[m])) for m, _ in MODELS}
    return out


def team_games_all(loaded, boxes):
    """(team-game measures for every season, {season: (ft_pct, games, skipped)})."""
    pooled = bsq.pooled_counts(loaded)
    parts, info = [], {}
    for s, d in loaded.items():
        box = boxes[s]
        df = bsq.season_xpts(d, pooled)
        games, skipped = sg.game_rows(df, sg.team_games(box))
        pct = xe.league_ft_pct(box)
        ft = box.groupby(['gamecode', 'team'], as_index=False).agg(
            date=('date', 'first'), ftm=('ftm', 'sum'), fta=('fta', 'sum'))
        parts.append(xe.team_game_measures(games, ft, pct, s))
        info[s] = (pct, len(games), skipped)
    return pd.concat(parts, ignore_index=True), info


def splits(tgm):
    """One row per team-season: first-half mean of each measure, second-half margin and win share."""
    base = None
    for m, _ in MEASURES:
        h = xe.half_split(tgm, m).rename(columns={'first': m})
        base = h if base is None else base.merge(h[['season', 'team', m]], on=['season', 'team'])
    return base


def _f(x, nd=3):
    return '–' if x is None else f'{x:.{nd}f}'


def _r_table(sp, target):
    rows = {}
    for s, g in sp.groupby('season'):
        rows[s] = {m: xe.pearson(g[m], g[target]) for m, _ in MEASURES} | {'n': len(g)}
    pooled = {m: xe.pearson(sp[m], sp[target]) for m, _ in MEASURES}
    return rows, pooled


def _wins(rows, a='cur', b='xft'):
    valid = [r for r in rows.values() if r[a] is not None and r[b] is not None]
    return sum(r[b] > r[a] for r in valid), len(valid)


def _best_counts(rows):
    counts = {m: 0 for m, _ in MEASURES}
    for r in rows.values():
        vals = {m: r[m] for m, _ in MEASURES if r[m] is not None}
        if vals:
            counts[max(vals, key=vals.get)] += 1
    return counts


def build_report(shot, sp, info, tgm, n_boot=N_BOOT):
    rows_m, pooled_m = _r_table(sp, 'second_margin')
    rows_w, pooled_w = _r_table(sp, 'second_win')
    wins_m, n_m = _wins(rows_m)
    wins_w, n_w = _wins(rows_w)
    boot_m = xe.bootstrap_r_diff(sp['cur'], sp['xft'], sp['second_margin'], n_boot)
    boot_w = xe.bootstrap_r_diff(sp['cur'], sp['xft'], sp['second_win'], n_boot)
    boot_a = xe.bootstrap_r_diff(sp['cur'], sp['margin'], sp['second_margin'], n_boot)
    left = tgm.assign(left=tgm['margin'] - tgm['cur'])
    left_split = xe.half_split(left.assign(margin=left['left']), 'left')
    left_persist = xe.pearson(left_split['first'], left_split['second_margin'])
    adopt = pooled_m['xft'] >= pooled_m['cur'] and 2 * wins_m >= n_m
    seasons = sorted(rows_m)
    lab = lambda s: season_label(s)  # noqa: E731
    first, last = lab(min(seasons)), lab(max(seasons))
    cur_note = ''
    if CURRENT_SEASON in rows_m:
        gp = tgm[(tgm['season'] == CURRENT_SEASON) & tgm['phase'].isin(sg.REGULAR_PHASES)].groupby('team').size()
        span = f'{gp.min()}' if gp.min() == gp.max() else f'{gp.min()}–{gp.max()}'
        cur_note = (f' {lab(CURRENT_SEASON)} is in progress: its teams have {span} regular-season '
                    'games with shot data each, so its halves are short.')

    L = []
    L.append(f'# xPTS scoring check, {date.today().isoformat()}')
    L.append('')
    L.append(f"**Verdict: {'adopt' if adopt else 'do not adopt'} expected free throws.** "
             f"Pooled first-half → second-half correlation (margin): expected free throws "
             f"**{_f(pooled_m['xft'])}** vs current **{_f(pooled_m['cur'])}** "
             f"({'at least' if pooled_m['xft'] >= pooled_m['cur'] else 'below'} the current measure); "
             f"expected free throws wins **{wins_m} of {n_m} seasons** "
             f"({'at least' if 2 * wins_m >= n_m else 'fewer than'} half). "
             f"Rule (spec): adopt if the pooled correlation is at least the current measure's and it wins in at "
             f"least half the seasons.")
    L.append('')
    L.append(f"- Paired bootstrap over team-seasons ({n_boot} resamples), difference in pooled r "
             f"(expected free throws − current): margin {boot_m['diff']:+.3f} "
             f"(95% interval {boot_m['lo']:+.3f} to {boot_m['hi']:+.3f}; {100 * boot_m['share_ge0']:.0f}% of "
             f"resamples ≥ 0); win share {boot_w['diff']:+.3f} ({boot_w['lo']:+.3f} to {boot_w['hi']:+.3f}; "
             f"{100 * boot_w['share_ge0']:.0f}% ≥ 0).")
    L.append(f"- Same comparison with win share as the target: pooled r {_f(pooled_w['xft'])} vs "
             f"{_f(pooled_w['cur'])}; expected free throws wins {wins_w} of {n_w} seasons.")
    L.append(f"- For scale, the actual margin itself: pooled r {_f(pooled_m['margin'])} (margin), "
             f"{_f(pooled_w['margin'])} (win share). Paired bootstrap, actual − current expected margin: "
             f"{boot_a['diff']:+.3f} (95% interval {boot_a['lo']:+.3f} to {boot_a['hi']:+.3f}; "
             f"{100 * boot_a['share_ge0']:.0f}% of resamples ≥ 0).")
    L.append(f"- The leftover (actual − current expected margin, per game) is not just luck: its first-half mean "
             f"correlates {_f(left_persist)} with its second-half mean ({len(left_split)} team-seasons). Free throws "
             f"made are on both sides, so the leftover is a team's field-goal points above expectation minus its "
             f"opponents' (shot-making at both ends), and teams that shoot well, or hold opponents to poor "
             f"shooting, tend to keep doing it.")
    L.append('')
    L.append('## What was measured')
    L.append('')
    L.append('Expected points (xPTS) value every field goal by where it was taken: the league make rate for that '
             'kind of shot (two or three, the side or corner of the court, the distance in 30 cm steps) times its '
             'value. A team\'s expected points in a game add its free throws; the question here is which free '
             'throws.')
    L.append('')
    L.append('- **Current**: field-goal xPTS + the free throws the team actually made.')
    L.append('- **Candidate (expected free throws)**: field-goal xPTS + free-throw attempts × the league\'s '
             'free-throw percentage that season (all games, all phases). Getting to the line counts; '
             'whether the shooter then made them is treated like shot making, as luck or skill outside the '
             'expectation.')
    L.append('')
    L.append('Two checks, both built to be rerun for any later change to the model:')
    L.append('')
    L.append('1. **Per shot**: does the shot model predict makes and misses on seasons it has not seen? Each '
             'season is held out in turn and its shots are scored with make rates from all the other seasons. '
             'Lower is better for both scores (log loss: a coin flip is 0.693; Brier: mean squared error of the '
             'probability, a coin flip is 0.25). Shots with an unreliable location use the other seasons\' make '
             'rate for twos or threes.')
    L.append('2. **Per game, predictive**: does a team\'s average margin measure over the first half of its '
             'regular season (RS + Top 16, ordered by date) predict its actual results in the second half? '
             'Correlation r across team-seasons, higher is better. This is the test the spec chose: within a '
             'game, actual free throws decide the result, so the current measure fits same-game results better '
             'by construction; what matters is which one tells you more about the games to come.')
    L.append('')
    L.append(f'## Part 2: predictive check ({first} to {last})')
    L.append('')
    L.append(f'{len(sp)} team-seasons (teams with at least {xe.MIN_GAMES} regular-season games with shot data '
             f'for both teams).{cur_note}')
    L.append('')
    L.append('| Measure (first half) | r with second-half margin | r with second-half win share | '
             'Seasons best of three (margin) |')
    L.append('|---|---|---|---|')
    best = _best_counts(rows_m)
    for m, name in MEASURES:
        L.append(f'| {name} | {_f(pooled_m[m])} | {_f(pooled_w[m])} | {best[m]} |')
    L.append('')
    L.append('Per season (r with second-half margin; win share in brackets). "Winner" compares expected free '
             'throws with the current measure.')
    L.append('')
    L.append('| Season | Teams | League FT% | Actual | Current | Expected FT | Winner |')
    L.append('|---|---|---|---|---|---|---|')
    for s in seasons:
        r, w = rows_m[s], rows_w[s]
        win = '–' if r['cur'] is None or r['xft'] is None else ('expected FT' if r['xft'] > r['cur'] else 'current')
        cell = lambda m: f"{_f(r[m])} ({_f(w[m])})"  # noqa: E731
        L.append(f"| {lab(s)} | {r['n']} | {100 * info[s][0]:.1f}% | {cell('margin')} | {cell('cur')} | "
                 f"{cell('xft')} | {win} |")
    L.append('')
    diff = (tgm['xft'] - tgm['cur']).abs()
    luck = tgm.assign(luck=tgm['cur'] - tgm['xft'])
    luck_split = xe.half_split(luck.assign(margin=luck['luck']), 'luck')
    persist = xe.pearson(luck_split['first'], luck_split['second_margin'])
    L.append(f'Per game the two expected margins differ by {diff.mean():.1f} points on average '
             f'(90th percentile {diff.quantile(0.9):.1f}): free-throw points made above or below the league '
             f'percentage, team minus opponent, which the candidate removes. That difference is not pure luck: '
             f'its first-half mean correlates {_f(persist)} with its second-half mean across the same team-seasons, '
             f'so teams that out-shoot their opponents at the line keep doing it, and the current measure keeps '
             f'that signal while the candidate throws it away.')
    L.append('')
    L.append('## Part 1: per-shot check, leave one season out')
    L.append('')
    L.append('Pooled over every held-out season:')
    L.append('')
    L.append('| Model | Shots | Log loss | Brier |')
    L.append('|---|---|---|---|')
    for m, name in MODELS:
        sc = shot['pooled'][m]
        L.append(f"| {name} | {sc['n']:,} | {_f(sc['log_loss'], 4)} | {_f(sc['brier'], 4)} |")
    L.append('')
    L.append('Per season (log loss; lower is better):')
    L.append('')
    L.append('| Season | Shots | By value | 4 zones | Current bins | Bins vs 4 zones |')
    L.append('|---|---|---|---|---|---|')
    for s in sorted(k for k in shot if k != 'pooled'):
        sc = shot[s]
        d = sc['bins']['log_loss'] - sc['zone']['log_loss']
        L.append(f"| {lab(s)} | {sc['bins']['n']:,} | {_f(sc['value']['log_loss'], 4)} | "
                 f"{_f(sc['zone']['log_loss'], 4)} | {_f(sc['bins']['log_loss'], 4)} | {d:+.4f} |")
    bins_better = sum(shot[s]['bins']['log_loss'] < shot[s]['zone']['log_loss'] for s in shot if s != 'pooled')
    L.append('')
    L.append(f'The current bins beat the 4-zone baseline in {bins_better} of {len(shot) - 1} held-out seasons.')
    L.append('')
    L.append('## Method notes')
    L.append('')
    L.append('- Seasons: every season with a shot file and box scores. Regular season = RS + TS.')
    L.append('- Part 1 rates come only from the other seasons (no shrinkage toward the held-out season); a bin '
             'with no attempts elsewhere uses the other seasons\' make rate for its value. Bins and zones use '
             'shots with a reliable location; the value baseline uses all field goals.')
    L.append('- Part 2 uses the production expected points (season bin rates shrunk toward the all-seasons '
             f'rate, k = {bsq.PRIOR_K}); games without shot data for both teams are left out. Within each '
             'team-season the first half is the first n // 2 games by date (then game code).')
    L.append('- Part 2\'s expected points are in-sample: each season\'s bin rates include its second-half shots. '
             'That favours the expected measures (league-wide, and only slightly per team), so "actual beats '
             'expected" is conservative; the current and candidate measures share the same bias, so their '
             'comparison is unaffected.')
    L.append('- "Wins a season": the measure\'s correlation in that season is higher than the other\'s. The '
             'bootstrap resamples team-seasons with replacement and recomputes both pooled correlations on the '
             'same sample (paired), seed 0.')
    L.append('- Script: `evaluate_xpts.py` (helpers in `xpts_eval.py`).')
    L.append('')
    return '\n'.join(L), adopt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--out', default=os.path.join(
        'superpowers', 'reports', f'{date.today().isoformat()}-xpts-scoring-check.md'))
    args = parser.parse_args(argv)
    t = time.time()
    loaded, boxes = load_all()
    if len(loaded) < 2:
        print('need at least two seasons with shot data')
        return 1
    print(f'loaded {len(loaded)} seasons [{time.time() - t:.0f}s]')
    shot = per_shot(loaded)
    print(f'per-shot scores done [{time.time() - t:.0f}s]')
    tgm, info = team_games_all(loaded, boxes)
    sp = splits(tgm)
    text, adopt = build_report(shot, sp, info, tgm)
    os.makedirs(os.path.dirname(args.out) or '.', exist_ok=True)
    with open(args.out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print(f"verdict: {'adopt' if adopt else 'do not adopt'} expected free throws; wrote {args.out} "
          f'[{time.time() - t:.0f}s]')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
