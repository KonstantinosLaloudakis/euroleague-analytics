# Impact ratings v2: validation (2026-12-22)

Model and settings: `impact.py` (docstring) and `superpowers/plans/2026-12-22-impact-v2.md`. All 20 seasons, garbage
time left out. "v1" is the two-pass rating shipped on 2026-12-12.

## How it was judged

The December attempt at a stronger box-score part was judged by its closeness to the old ratings and by famous names.
Neither says whether a rating is right. This time every version had to predict results it had not seen:

1. **Hidden games:** five folds of games per season; rate on four, predict the fifth with the line-ups that played.
2. **Next season:** ratings of season S predict the stints of S+1 (players under 200 possessions share one constant).
3. **Early season:** rate on the games up to the date teams had played about N, predict the rest of the season.

Score: share of squared error removed, compared with home court only. *Game* = final margin. *Within game* = which
stretches of the same game go better; team strength cancels out, so it tests how credit is split between teammates.
It is small by nature because a stint is mostly luck. Box weights always came from other seasons than the one tested.
Penalties, prior weight and feature set were chosen on the even seasons (2008-09, 2010-11, ...) in test 1 only.

## Results (final settings)

| Test | v1 | v2 | Seasons better |
|---|---|---|---|
| Hidden games: game | 12.4% | 13.3% | 10 of 20 (+1.1 ± 0.6) |
| Hidden games: all stints | 0.44% | 0.64% | 20 of 20 |
| Hidden games: within game | 0.11% | 0.25% | 19 of 20 |
| Next season, from one season: game | 9.6% | 10.6% | 16 of 19 |
| Next season, from one season: within game | 0.063% | 0.110% | |
| Next season, from three seasons: game | 11.4% | 11.9% | 13 of 19 |
| Next season, players who changed teams: t value of their ratings | 4.6 | 6.1 | |
| After about 2 / 4 / 7 / 10 / 15 games: game | 2.0 / 4.7 / 7.0 / 8.7 / 8.1% | 2.9 / 4.7 / 8.0 / 10.0 / 9.1% | 13 / 11 / 16 / 17 / 13 of 20 |

On the odd seasons alone (not used for choosing), hidden games: game 11.8% -> 13.0%, within game 0.10% -> 0.23%.

**Read it honestly:** the split of credit between teammates is clearly better. The gain on final margins is likely but
not certain in test 1. A team-only rating (no player information) predicts margins about as well as v2 in tests 1 and
3; it says nothing about players, which is what this rating is for.

## What mattered

- **Learning the box weights out of sample.** With weights learned from the same games the stats came from, every
  strong prior did worse than v1 on margins (8.5-11.6% against 14%, first bench). This was the December failure.
- **A team effect.** Without it, credit for a good team goes to whoever the box score likes.
- **Minutes per game.** Within-game score 0.14% without it, 0.23% with it (odd seasons, version before the last two fixes). User decision.
- **Prior weight 0.7.** At 1.0 the ratings spread too far and margins got worse.
- **A fixed feature scale.** Scaling by the season's own spread was worse than no players at all after two rounds.
- **Eight fold draws and ridge 0.1 on the weights.** With one draw and a tiny ridge a single player moved by up to
  1.0 with the random split; now at most 0.2 (mean 0.02-0.04), at the same accuracy.

## Shipped constants

Penalties 8000 (player) and 700 (team), prior weight 0.7. Replacement -2.29, now measured (v1 used the assumed -2.0
because its measured value was -0.18). Points per win 32.861, unchanged. Spread of qualified single-season ratings
2.22 (v1 1.55); correlation with v1 0.755.

## Career list, top 30 (wins added; v1 rank in brackets)

1 Tavares 29.8 (1), 2 James 29.3 (2), 3 Calathes 27.3 (11), 4 Campazzo 26.6 (12), 5 Sloukas 25.3 (3), 6 Teodosic 25.0
(8), 7 Mirotic 24.6 (6), 8 De Colo 24.3 (4), 9 Vesely 23.7 (5), 10 Diamantidis 23.1 (28), 11 Larkin 22.9 (18), 12 Melli
20.5 (20), 13 S. Rodriguez 20.2 (17), 14 Llull 20.0 (7), 15 Fernandez 19.7 (13), 16 Dunston 19.6 (22), 17 Micic 19.3
(19), 18 Vezenkov 18.2 (9), 19 Walkup 18.2 (26), 20 Spanoulis 18.0 (16), 21 Hines 17.6 (10), 22 Wilbekin 16.7 (23), 23
Hackett 16.0 (39), 24 Papanikolaou 15.9 (14), 25 Satoransky 15.8 (30), 26 Shengelia 15.4 (25), 27 Singleton 15.0 (29),
28 Tomic 15.0 (27), 29 Guduric 14.2 (21), 30 Clyburn 13.7 (24). Out of the top 30: Kalinic 15 -> 33.

## Limits

- Minutes reward a coach's trust as well as play.
- Defence rests on few box-score signals (blocks, steals, fouls, minutes), so D is less certain than O.
- Ratings of one season regress when used to predict the next (slope about 0.7).
