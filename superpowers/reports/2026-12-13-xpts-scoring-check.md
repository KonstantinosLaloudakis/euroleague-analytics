# xPTS scoring check, 2026-12-13

**Verdict: do not adopt expected free throws.** Pooled first-half → second-half correlation (margin): expected free throws **0.402** vs current **0.462** (below the current measure); expected free throws wins **5 of 20 seasons** (fewer than half). Rule (spec): adopt if the pooled correlation is at least the current measure's and it wins in at least half the seasons.

- Paired bootstrap over team-seasons (2000 resamples), difference in pooled r (expected free throws − current): margin -0.060 (95% interval -0.088 to -0.031; 0% of resamples ≥ 0); win share -0.036 (-0.065 to -0.007; 1% ≥ 0).
- Same comparison with win share as the target: pooled r 0.384 vs 0.420; expected free throws wins 7 of 20 seasons.
- For scale, the actual margin itself: pooled r 0.652 (margin), 0.629 (win share). Paired bootstrap, actual − current expected margin: +0.190 (95% interval +0.119 to +0.261; 100% of resamples ≥ 0).
- The leftover (actual − current expected margin, per game) is not just luck: its first-half mean correlates 0.476 with its second-half mean (412 team-seasons). Free throws made are on both sides, so the leftover is a team's field-goal points above expectation minus its opponents' (shot-making at both ends), and teams that shoot well, or hold opponents to poor shooting, tend to keep doing it.

## What was measured

Expected points (xPTS) value every field goal by where it was taken: the league make rate for that kind of shot (two or three, the side or corner of the court, the distance in 30 cm steps) times its value. A team's expected points in a game add its free throws; the question here is which free throws.

- **Current**: field-goal xPTS + the free throws the team actually made.
- **Candidate (expected free throws)**: field-goal xPTS + free-throw attempts × the league's free-throw percentage that season (all games, all phases). Getting to the line counts; whether the shooter then made them is treated like shot making, as luck or skill outside the expectation.

Two checks, both built to be rerun for any later change to the model:

1. **Per shot**: does the shot model predict makes and misses on seasons it has not seen? Each season is held out in turn and its shots are scored with make rates from all the other seasons. Lower is better for both scores (log loss: a coin flip is 0.693; Brier: mean squared error of the probability, a coin flip is 0.25). Shots with an unreliable location use the other seasons' make rate for twos or threes.
2. **Per game, predictive**: does a team's average margin measure over the first half of its regular season (RS + Top 16, ordered by date) predict its actual results in the second half? Correlation r across team-seasons, higher is better. This is the test the spec chose: within a game, actual free throws decide the result, so the current measure fits same-game results better by construction; what matters is which one tells you more about the games to come.

## Part 2: predictive check (2007-08 to 2026-27)

412 team-seasons (teams with at least 6 regular-season games with shot data for both teams). 2026-27 is in progress: its teams have 16 regular-season games with shot data each, so its halves are short.

| Measure (first half) | r with second-half margin | r with second-half win share | Seasons best of three (margin) |
|---|---|---|---|
| Actual margin | 0.652 | 0.629 | 15 |
| Expected margin, actual free throws (current) | 0.462 | 0.420 | 3 |
| Expected margin, expected free throws (candidate) | 0.402 | 0.384 | 2 |

Per season (r with second-half margin; win share in brackets). "Winner" compares expected free throws with the current measure.

| Season | Teams | League FT% | Actual | Current | Expected FT | Winner |
|---|---|---|---|---|---|---|
| 2007-08 | 24 | 73.3% | 0.728 (0.625) | 0.468 (0.300) | 0.463 (0.297) | current |
| 2008-09 | 24 | 74.9% | 0.777 (0.681) | 0.590 (0.618) | 0.570 (0.624) | current |
| 2009-10 | 24 | 73.8% | 0.603 (0.600) | 0.429 (0.293) | 0.240 (0.144) | current |
| 2010-11 | 24 | 74.1% | 0.667 (0.595) | 0.454 (0.394) | 0.425 (0.365) | current |
| 2011-12 | 24 | 74.9% | 0.662 (0.714) | 0.318 (0.337) | 0.214 (0.258) | current |
| 2012-13 | 24 | 73.5% | 0.744 (0.733) | 0.587 (0.593) | 0.528 (0.581) | current |
| 2013-14 | 24 | 73.5% | 0.674 (0.578) | 0.687 (0.557) | 0.693 (0.581) | expected FT |
| 2014-15 | 24 | 73.9% | 0.825 (0.790) | 0.377 (0.220) | 0.285 (0.197) | current |
| 2015-16 | 24 | 74.7% | 0.675 (0.689) | 0.546 (0.532) | 0.556 (0.564) | expected FT |
| 2016-17 | 16 | 75.7% | 0.807 (0.645) | 0.697 (0.735) | 0.609 (0.673) | current |
| 2017-18 | 16 | 76.4% | 0.766 (0.825) | -0.110 (-0.064) | -0.317 (-0.260) | current |
| 2018-19 | 16 | 76.7% | 0.796 (0.795) | 0.513 (0.472) | 0.391 (0.333) | current |
| 2019-20 | 18 | 77.3% | 0.579 (0.771) | 0.627 (0.690) | 0.486 (0.605) | current |
| 2020-21 | 18 | 79.4% | 0.501 (0.508) | 0.140 (0.015) | 0.120 (-0.015) | current |
| 2021-22 | 18 | 77.3% | 0.474 (0.552) | 0.770 (0.801) | 0.742 (0.768) | current |
| 2022-23 | 18 | 78.4% | 0.639 (0.627) | 0.467 (0.421) | 0.415 (0.343) | current |
| 2023-24 | 18 | 77.4% | 0.370 (0.514) | 0.124 (0.213) | 0.161 (0.288) | expected FT |
| 2024-25 | 18 | 78.0% | 0.736 (0.710) | 0.245 (0.217) | 0.262 (0.232) | expected FT |
| 2025-26 | 20 | 78.4% | 0.533 (0.560) | 0.663 (0.657) | 0.675 (0.672) | expected FT |
| 2026-27 | 20 | 76.9% | 0.408 (0.280) | 0.689 (0.483) | 0.646 (0.516) | current |

Per game the two expected margins differ by 2.2 points on average (90th percentile 4.5): free-throw points made above or below the league percentage, team minus opponent, which the candidate removes. That difference is not pure luck: its first-half mean correlates 0.311 with its second-half mean across the same team-seasons, so teams that out-shoot their opponents at the line keep doing it, and the current measure keeps that signal while the candidate throws it away.

## Part 1: per-shot check, leave one season out

Pooled over every held-out season:

| Model | Shots | Log loss | Brier |
|---|---|---|---|
| Make rate by value (2 or 3) | 635,341 | 0.6773 | 0.2422 |
| 4 zones (rim, mid, corner 3, other 3) | 635,341 | 0.6503 | 0.2290 |
| Current bins (value x sector x 30 cm) | 635,341 | 0.6359 | 0.2236 |

Per season (log loss; lower is better):

| Season | Shots | By value | 4 zones | Current bins | Bins vs 4 zones |
|---|---|---|---|---|---|
| 2007-08 | 27,209 | 0.6784 | 0.6693 | 0.6672 | -0.0020 |
| 2008-09 | 21,880 | 0.6779 | 0.6588 | 0.6416 | -0.0172 |
| 2009-10 | 21,416 | 0.6762 | 0.6547 | 0.6392 | -0.0155 |
| 2010-11 | 22,302 | 0.6763 | 0.6509 | 0.6372 | -0.0137 |
| 2011-12 | 22,387 | 0.6778 | 0.6503 | 0.6355 | -0.0148 |
| 2012-13 | 30,116 | 0.6791 | 0.6554 | 0.6404 | -0.0151 |
| 2013-14 | 30,493 | 0.6789 | 0.6528 | 0.6378 | -0.0150 |
| 2014-15 | 31,065 | 0.6780 | 0.6477 | 0.6334 | -0.0143 |
| 2015-16 | 30,403 | 0.6780 | 0.6449 | 0.6323 | -0.0127 |
| 2016-17 | 31,928 | 0.6808 | 0.6425 | 0.6282 | -0.0143 |
| 2017-18 | 31,876 | 0.6807 | 0.6460 | 0.6322 | -0.0138 |
| 2018-19 | 31,820 | 0.6787 | 0.6436 | 0.6271 | -0.0166 |
| 2019-20 | 31,108 | 0.6792 | 0.6481 | 0.6344 | -0.0137 |
| 2020-21 | 39,465 | 0.6801 | 0.6498 | 0.6342 | -0.0156 |
| 2021-22 | 36,198 | 0.6750 | 0.6455 | 0.6296 | -0.0159 |
| 2022-23 | 39,939 | 0.6750 | 0.6508 | 0.6345 | -0.0164 |
| 2023-24 | 41,331 | 0.6761 | 0.6518 | 0.6359 | -0.0159 |
| 2024-25 | 41,533 | 0.6744 | 0.6517 | 0.6387 | -0.0130 |
| 2025-26 | 51,751 | 0.6737 | 0.6502 | 0.6350 | -0.0152 |
| 2026-27 | 21,121 | 0.6734 | 0.6457 | 0.6312 | -0.0145 |

The current bins beat the 4-zone baseline in 20 of 20 held-out seasons.

## Method notes

- Seasons: every season with a shot file and box scores. Regular season = RS + TS.
- Part 1 rates come only from the other seasons (no shrinkage toward the held-out season); a bin with no attempts elsewhere uses the other seasons' make rate for its value. Bins and zones use shots with a reliable location; the value baseline uses all field goals.
- Part 2 uses the production expected points (season bin rates shrunk toward the all-seasons rate, k = 25); games without shot data for both teams are left out. Within each team-season the first half is the first n // 2 games by date (then game code).
- Part 2's expected points are in-sample: each season's bin rates include its second-half shots. That favours the expected measures (league-wide, and only slightly per team), so "actual beats expected" is conservative; the current and candidate measures share the same bias, so their comparison is unaffected.
- "Wins a season": the measure's correlation in that season is higher than the other's. The bootstrap resamples team-seasons with replacement and recomputes both pooled correlations on the same sample (paired), seed 0.
- Script: `evaluate_xpts.py` (helpers in `xpts_eval.py`).
