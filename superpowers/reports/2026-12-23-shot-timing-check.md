# Shot quality with play-by-play timing: tested, not adopted (2026-12-23)

**Verdict: keep the current location-only model.** Knowing what happened just before a shot predicts makes and misses
better in every held-out season, but it does not predict the rest of a team's or player's season better. The rule in
`feature-ideas.md` needs both.

## What was tested

2011-12 to 2026-27 (542,270 field goals; earlier seasons have minute-only clocks). 99.6-100% of a season's shots match
their play-by-play row by game, NUM_ANOT = NUMBEROFPLAY, player and action. Only the previous live event and the clock
were used, never fouls, assists, blocks, dunk/layup labels or the shot file's FASTBREAK / SECOND_CHANCE flags, which
depend on the outcome.

- **Putbacks:** within 3 s of the team's own offensive rebound, split by rebounder shooting or a teammate.
- **Fast breaks:** within 4 s, or 5-8 s, of a steal or a defensive rebound.
- **Buzzer:** last 2 s of a period.
- **Late clock:** 21 s or more into the possession (23 after a made basket or free throw, 12 after an own offensive rebound).
- **Smooth location:** gradient boosting on x, y, distance and value in place of the 30 cm bins; also with the raw timings.

The named situations are a logistic model on top of the bin rate, one effect per zone (above-the-break three, corner
three, mid-range, rim).

## What the situations do

Make rate against the location-only expectation, in percentage points:

| Situation | Shots | All | Rim | Mid-range | Above-break 3 | Corner 3 |
|---|---|---|---|---|---|---|
| Within 4 s of a steal | 15,796 | +7.0 | +8.4 | +7.7 | +1.5 | +2.4 |
| Other fast break | 51,128 | +3.7 | +3.7 | +3.9 | +3.5 | +4.4 |
| Quick shot after a teammate's rebound | 7,540 | +3.5 | +6.5 | +6.1 | +2.6 | -2.0 |
| Putback by the rebounder | 29,100 | -0.3 | +0.3 | -1.1 | -0.9 | -6.8 |
| Late clock | 109,744 | -4.3 | -6.1 | -4.7 | -3.4 | -2.7 |
| Last 2 s of a period | 12,705 | -9.6 | -7.6 | -8.5 | -10.7 | -9.4 |
| Everything else | 316,257 | +0.9 | -0.4 | +1.4 | +1.3 | +0.6 |

## Test 1: held-out shots (each season scored from the others)

| Model | Log-loss gain over the bins (x 10,000) |
|---|---|
| Bins, recalibrated | 0.9 |
| + putbacks | 1.3 |
| + buzzer | 6.9 |
| + fast breaks | 9.5 |
| + late clock | 12.2 |
| + all four | 26.1 |
| Smooth location | 16.4 (mostly at the rim) |
| Smooth location + timing | 51.0 |

For scale, the bins gain about 436 over knowing only two or three. The models with all four situations, smooth location
and smooth location + timing beat the bins in 16 of 16 seasons.

## Test 2: first half of the season -> second half

Expected margin (field-goal xPTS + free throws made), 316 team-seasons, correlation with the second-half margin:

| Measure | r | Difference from current (95% interval) | Better in |
|---|---|---|---|
| Current bins | 0.459 | | |
| + putbacks | 0.458 | -0.001 (-0.002 to +0.001) | 8 of 16 |
| + fast breaks | 0.457 | -0.002 (-0.007 to +0.004) | 8 |
| + buzzer | 0.459 | -0.000 (-0.004 to +0.004) | 9 |
| + late clock | 0.459 | +0.000 (-0.007 to +0.009) | 7 |
| + all four | 0.457 | -0.002 (-0.012 to +0.010) | 6 |
| Smooth location | 0.458 | -0.001 (-0.007 to +0.005) | 8 |
| Smooth location + timing | 0.459 | +0.001 (-0.014 to +0.016) | 6 |

Points per shot, first half (shot quality plus shot-making) -> second half, share explained: players 17.6% with the bins and
17.4% with all four situations; team offence 19.8% and 19.7%; team defence 21.0% and 21.5% (difference +0.45, interval
+0.03 to +1.05). Team defence is the only gain, one of several comparisons, and small.

## Would it change the page?

Little. Career shot-making (1,000+ shots since 2011-12, 151 players) correlates 0.993 between the two versions; the
average change is 0.6 points per 100 shots, the largest 2.2 (Musa, from 23rd to 34th), and the median move is 3 places.

## Notes

- Timing effects were looked at on all seasons before the situations were defined, which favours the candidates; they
  still failed Test 2.
- Each model's expected points were scaled to the season's make rate per value, as production does in effect.
- "Late clock" is time since the possession started as recorded in the feed; the feed has no shot clock.
