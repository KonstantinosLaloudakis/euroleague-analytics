# Three-point luck (2026-12-23)

**In short:** points above expectation on threes mostly fade within a season. Counting them at about half in the team
ratings makes the Oracle's forecasts slightly better. The page shows the adjusted margin and the Oracle uses the discount.

## What carries over

Points above expectation per game (location xPTS, production method), first half of the regular season against the second,
392 completed team-seasons with 6+ games:

| | Correlation |
|---|---|
| Own twos | 0.44 |
| Opponents' twos | 0.30 |
| Own threes | 0.18 |
| Opponents' threes | 0.07 |

## Would it improve the Oracle?

Rule set before running: adopt only if log loss improves overall and in at least half the seasons, and the margin gain's 95%
interval excludes zero.

Walk-forward, 2013-14 to 2025-26 (3,803 games). Every round is rated only from earlier games. The scores fed to the adjusted
net rating keep a share w of three-point luck = 3 x (threes made - league percentage so far x attempts), from box scores.
For each season w is chosen (grid of 0.1) by log loss on earlier seasons only, and the logistic model (adjusted net gap,
Elo gap, k = 6) is fitted on the five seasons before it. Elo uses real results.

| | Now | With the discount | Difference (95% interval) | Seasons better |
|---|---|---|---|---|
| Log loss | 0.6062 | 0.6055 | -0.0007 (-0.0023 to +0.0009) | 9 of 13 |
| Margin, mean squared error | | | -0.59 (-1.15 to -0.07) | 11 of 13 |
| Margin, RMSE | 11.851 | 11.826 | | |
| Winners picked | 67.3% | 67.3% | | |

The chosen w was 0.4 in seven seasons, 0.5 in five and 0.6 in one. Win chances move by 1.8 points on average, 14 at most.
**The rule is met; the gain is small.** The same discount on twos made forecasts worse (exploratory run, 2008-09 to 2025-26).

The seasons were already used in an exploratory run that suggested the idea, so this is not a fully fresh test.

## In the Oracle

Adopted with w = 0.5 (`oracle_model.forecast_net`), refitted on 2021-22 to 2025-26 (1,690 games): adjusted net weight
0.0508 -> 0.0641, Elo 0.1578 -> 0.1549, home edge 64.9% both. With the discount off the refit reproduces the old coefficients.

This season was not used in any test above. Its first 185 games, each round rated from earlier games only:

| | Before | With the discount |
|---|---|---|
| Log loss | 0.6613 | 0.6586 |
| Margin, RMSE | 11.82 | 11.75 |
| Winners picked | 105 | 104 |

185 games are too few to prove anything on their own; they point the same way. Win chances move by 1.4 points on average,
7 at most, and three picks change.
