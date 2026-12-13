# Expected standings and steals: validation, 2026-12-13

Built with `build_shot_quality.py --all` (20 seasons, 2007-08 to 2026-27, 9 s wall), then the default run, which
reproduced `games/2026.json` and `index.json` byte for byte. The 20 season files and `players.json` did not change.
In `index.json` the only changes are the new keys `games_seasons`, `steals_all`, `constants.win_b` and
`constants.win_fit`. Every existing constant (k = 25, pooled rates, stability) is identical, and `built` was already
2026-12-13.

## Win model

- **b = 0.0742** per expected point, fitted by maximum likelihood on all 5,166 games with shot data (all phases).
- Meaning: an expected edge of +1 point gives a **51.9%** win probability, **+5 gives 59.2%**, +10 gives 67.7% and
  +15 gives 75.3%. Shot location explains part of a result but not most of it: the correlation between expected margin and actual
  margin is 0.35 (SD 9.1 vs 13.0 points).
- **Log loss 0.6406** vs 0.6931 for a coin flip (−7.6%); Brier 0.2249 vs 0.25.
- **The team that won the shot battle won the game 62.9%** of the time (5,143 games; 23 games with exactly 0 expected
  margin left out). Per season it ranges from 57.1% (2019-20) to 70.7% (2007-08). It drifts down over the years: b fitted on
  2007-08 to 2015-16 alone is 0.0868, on 2016-17 to 2026-27 0.0670.

### Calibration (home view, b = 0.0742, no intercept)

| Expected home margin | n | Predicted home win | Actual home win |
|---|---|---|---|
| ≤ −15 | 136 | 0.207 | 0.301 |
| −15 to −10 | 285 | 0.291 | 0.365 |
| −10 to −6 | 463 | 0.359 | 0.479 |
| −6 to −3 | 503 | 0.419 | 0.525 |
| −3 to 0 | 645 | 0.474 | 0.581 |
| 0 to 3 | 679 | 0.529 | 0.626 |
| 3 to 6 | 666 | 0.583 | 0.650 |
| 6 to 10 | 698 | 0.643 | 0.712 |
| 10 to 15 | 653 | 0.713 | 0.781 |
| > 15 | 438 | 0.806 | 0.813 |

The slope is about right, but the whole curve sits low: **home teams win 62.5% of games and the model says 54.4%
(+8.1 pp)**. The same expected margin is worth more at home than on the road:

| Shot-battle winner's edge | Winner at home: n, predicted, actual, gap | Winner away: n, predicted, actual, gap |
|---|---|---|
| 0–3 | 657, 0.528, 0.624, **+9.6 pp** | 622, 0.527, 0.415, **−11.2 pp** |
| 3–6 | 670, 0.581, 0.649, +6.8 pp | 503, 0.581, 0.475, −10.6 pp |
| 6–10 | 703, 0.642, 0.714, +7.2 pp | 463, 0.641, 0.521, −12.0 pp |
| 10–15 | 660, 0.712, 0.777, +6.5 pp | 285, 0.709, 0.635, −7.4 pp |
| 15+ | 444, 0.805, 0.813, +0.8 pp | 136, 0.793, 0.699, −9.5 pp |

A fit with an intercept, P = 1 / (1 + e^−(a + b·m)), gives **a = 0.380 (a 59.4% home win probability at an even
shot battle, worth about 5.9 expected points)** and b = 0.0650. Log loss drops to 0.6252, and the likelihood-ratio
statistic is 159 on one degree of freedom, so the difference is not noise. The intercept is calibrated in every bin (for example −3 to 3:
predicted 0.596, actual 0.604; ≤ −10: 0.371 vs 0.344). The gap holds in every phase: RS 62.4% actual vs 54.4%
predicted, PO 65.5% vs 55.9%. The Final Four, played at a neutral court, is the exception: 46.5% vs 46.8%. Why it
exists: home teams also make more of their shots than expected, and they win close games in ways location can't see.
Expected points capture none of that, so it stays in the residual. On average, home teams win the expected margin by
2.6 points and the real margin by 3.8.

**Effect on outputs.** Expected wins barely move. Every team plays about as many home games as away games, so the
bias mostly cancels: with the intercept, a team's xW changes by 0.14 on average and by at most 0.65 (2022-23 MCO).
Per-game win probabilities, which the Replay card and Recap verdicts may quote, are off by 7–12 pp: the model
under-rates home teams and over-rates away teams. The steals ranking (by expected margin) is unchanged, but the
printed `p` on a home team's steal is too low by a similar amount. Proposal (not applied): add the intercept as
`constants.win_a`, using P(home) = σ(a + b·m) and P(away) = 1 − P(home), with no intercept for Final Four games at a
neutral court. This is a change to the model definition, so it is for the controller and user to decide.

## Coverage (games with shot data; skipped = box-score game without shot rows for both teams)

| Season | Games | Skipped | RS | Other phases | Note |
|---|---|---|---|---|---|
| 2007-08 | 231 | 0 | 168 | TS 48, PO 11, FF 4 | |
| 2008-09 | 188 | 0 | 120 | TS 48, PO 16, FF 4 | |
| 2009-10 | 188 | 0 | 120 | TS 48, PO 16, FF 4 | |
| 2010-11 | 189 | 0 | 120 | TS 48, PO 17, FF 4 | |
| 2011-12 | 188 | 0 | 120 | TS 48, PO 16, FF 4 | |
| 2012-13 | 253 | 0 | 120 | TS 112, PO 17, FF 4 | |
| 2013-14 | 253 | 0 | 120 | TS 112, PO 17, FF 4 | |
| 2014-15 | 251 | 0 | 120 | TS 112, PO 15, FF 4 | |
| 2015-16 | 250 | 0 | 120 | TS 112, PO 14, FF 4 | |
| 2016-17 | 259 | 0 | 240 | PO 15, FF 4 | |
| 2017-18 | 260 | 0 | 240 | PO 16, FF 4 | |
| 2018-19 | 259 | 0 | 239 | PO 16, FF 4 | game 21 (KHI–IST, R3) is missing from box scores and shots alike, so `skipped` cannot count it; IST and KHI show 29 games |
| 2019-20 | 252 | 0 | 252 | — | cut short by COVID after Round 28 |
| 2020-21 | 328 | 0 | 306 | PO 18, FF 4 | |
| 2021-22 | 299 | 0 | 278 | PO 17, FF 4 | Russian teams' games annulled: 23–34 games per team |
| 2022-23 | 328 | 0 | 306 | PO 18, FF 4 | |
| 2023-24 | 331 | 0 | 306 | PI 3, PO 18, FF 4 | |
| 2024-25 | 330 | 0 | 306 | PI 3, PO 17, FF 4 | |
| 2025-26 | 402 | 0 | 380 | PI 3, PO 16, FF 3 | |
| 2026-27 | 127 | **23** | 127 | — | local shot file has 127 of 150 played games; CI rebuilds from its cache |

Every completed season's box-score games match the schedule's played games, except 2018-19 game 21. The spec's note
that 2007-08 and 2024-25 each miss one game no longer holds: both are complete.

**Top 16 (`TS`) is a fifth phase** that the plan does not mention. Up to 2015-16 the Top 16 was a second group stage
(6 games per team up to 2011-12, 14 from 2012-13). Expected standings count only `RS`, so for those seasons they cover
the first group stage only: 10 of 24 games from 2012-13 to 2015-16, and 14 games in 2007-08. TS games do appear in
steals (9 of the all-time top 50, including #1). Task 4 must place `TS` in the steals filter (with the regular season
seems right), and someone should decide whether standings should include it.

## Biggest over- and under-performers per season (W − xW, regular season)

| Season | Over (W / xW, diff) | Under |
|---|---|---|
| 2007-08 | PAN 12/6.8 +5.2, TEL 11/6.2 +4.8, CSK 12/8.4 +3.6 | MIL 3/7.2 −4.2, LEM 2/6.1 −4.1, VIR 2/5.9 −3.9 |
| 2008-09 | BAR 9/5.3 +3.7, BAS 8/5.4 +2.6, MAL 8/5.4 +2.6 | LEM 2/4.9 −2.9, SOP 2/4.7 −2.7, LJU 2/4.6 −2.6 |
| 2009-10 | BAR 10/6.5 +3.5, CSK 8/4.8 +3.2, MAD 8/5.5 +2.5 | LJU 1/4.8 −3.8, OLD 1/4.0 −3.0, ORL 2/4.9 −2.9 |
| 2010-11 | TEL 9/6.0 +3.0, SIE 8/5.7 +2.3, ULK 7/5.4 +1.6 | CIB 0/3.8 −3.8, SOP 2/4.3 −2.3, CHA 3/4.9 −1.9 |
| 2011-12 | CSK 10/5.6 +4.4, BAR 9/5.8 +3.2, SIE 8/5.2 +2.8 | SOP 1/4.9 −3.9, LJU 1/4.4 −3.4, BAM 3/5.0 −2.0 |
| 2012-13 | CSK 9/5.5 +3.5, MAL 8/4.6 +3.4, BAR 9/5.8 +3.2 | PAR 2/5.2 −3.2, LIE 2/5.2 −3.2, SOP 2/4.5 −2.5 |
| 2013-14 | OLY 10/5.3 +4.7, TEL 8/3.9 +4.1, MAD 10/6.6 +3.4 | LIE 1/4.1 −3.1, BAM 3/5.3 −2.3, NIK 2/4.2 −2.2 |
| 2014-15 | CSK 10/5.3 +4.7, BAR 9/5.6 +3.4, OLY 8/5.3 +2.7 | SAS 1/5.3 −4.3, MUN 2/5.0 −3.0, LMG 2/4.9 −2.9 |
| 2015-16 | CSK 9/5.7 +3.3, TIV 8/5.6 +2.4, ULK 8/5.8 +2.2 | SAS 0/3.6 −3.6, GSS 2/4.4 −2.4, MIL 3/5.3 −2.3 |
| 2016-17 | MAD 23/16.5 +6.5, CSK 22/16.2 +5.8, ULK 18/14.8 +3.2 | UNK 8/14.1 −6.1, MIL 8/13.6 −5.6, BAM 10/12.6 −2.6 |
| 2017-18 | CSK 24/17.0 +7.0, ULK 21/14.8 +6.2, ZAL 19/12.9 +6.1 | IST 7/15.1 −8.1, MIL 10/15.0 −5.0, RED 11/15.6 −4.6 |
| 2018-19 | ULK 25/15.3 +9.7, CSK 24/17.8 +6.2, MAD 22/15.8 +6.2 | DAR 5/12.6 −7.6, BUD 6/12.5 −6.5, CAN 8/13.7 −5.7 |
| 2019-20 | IST 24/14.4 +9.6, BAR 22/15.2 +6.8, MAD 22/15.5 +6.5 | DYR 8/14.4 −6.4, BER 9/13.1 −4.1, PAM 12/15.9 −3.9 |
| 2020-21 | BAR 24/17.4 +6.6, ULK 20/15.0 +5.0, MIL 21/16.4 +4.6 | KHI 4/13.9 −9.9, RED 10/16.6 −6.6, PAN 11/17.5 −6.5 |
| 2021-22 | BAR 24/15.7 +8.3, MIL 21/15.2 +5.8, OLY 20/16.0 +4.0 | ZAL 8/13.7 −5.7, ASV 10/14.1 −4.1, RED 14/17.9 −3.9 |
| 2022-23 | BAR 23/16.1 +6.9, MAD 23/17.4 +5.6, OLY 24/18.6 +5.4 | MUN 11/17.9 −6.9, ASV 8/14.4 −6.4, PAN 11/17.1 −6.1 |
| 2023-24 | MAD 27/17.6 +9.4, PAN 23/17.1 +5.9, BAR 22/16.6 +5.4 | BER 5/15.4 −10.4, RED 11/18.6 −7.6, ASV 9/16.2 −7.2 |
| 2024-25 | ULK 23/16.5 +6.5, OLY 24/19.1 +4.9, PAN 22/17.5 +4.5 | BER 5/14.6 −9.6, VIR 9/16.4 −7.4, TEL 11/16.3 −5.3 |
| 2025-26 | ULK 24/16.7 +7.3, HTA 23/16.9 +6.1, OLY 26/21.4 +4.6 | ASV 8/17.6 −9.6, IST 12/18.3 −6.3, BAS 13/17.6 −4.6 |
| 2026-27 (partial) | PAN 9/6.6 +2.4, BAR 8/5.8 +2.2, DUB 9/6.9 +2.1 | BAS 1/6.0 −5.0, MIL 3/6.9 −3.9, TEL 3/6.0 −3.0 |

Σ xW equals Σ W within 0.3 in every season. Strong teams sit at the top almost every year (CSKA, Real Madrid,
Barcelona, Fenerbahçe, Olympiacos). Part of that is real: the model leaves out turnovers forced, offensive
rebounding beyond the extra attempts, and shot-making, which is persistent for elite teams (r 0.40). It should not
be read as luck alone. Weak teams sit at the bottom just as consistently. The About copy should say this.

## Steals

### Top 10 all-time

| # | Season | Phase, round | Winner | Loser | Score | Expected | Shot battle | p |
|---|---|---|---|---|---|---|---|---|
| 1 | 2014-15 | TS R16 | ZAL | RED | 70–68 | 69.9–100.6 | −30.7 | 0.093 |
| 2 | 2021-22 | RS R2 | ASV | BER | 71–67 | 67.0–93.8 | −26.8 | 0.120 |
| 3 | 2017-18 | RS R7 | ZAL | MAL | 85–83 | 70.7–96.6 | −25.9 | 0.128 |
| 4 | 2025-26 | RS R27 | MIL | ASV | 77–76 | 73.4–98.3 | −24.9 | 0.136 |
| 5 | 2025-26 | RS R18 | PAN | ZAL | 92–85 | 78.2–103.0 | −24.8 | 0.137 |
| 6 | 2015-16 | TS R20 | BAM | OLY | 72–71 | 69.2–93.0 | −23.8 | 0.146 |
| 7 | 2010-11 | PO | BAS | TEL | 76–70 | 68.2–91.7 | −23.5 | 0.149 |
| 8 | 2024-25 | RS R5 | IST | MIL | 96–84 | 76.2–99.5 | −23.3 | 0.151 |
| 9 | 2018-19 | RS R1 | MIL | BUD | 82–71 | 61.5–84.3 | −22.8 | 0.156 |
| 10 | 2023-24 | RS R7 | BAR | RED | 86–81 | 76.8–99.6 | −22.8 | 0.156 |

Phases in the top 50: RS 39, TS 9, PO 1, FF 1. Winners were at home in 36% of the top 50 and in 52% of all
1,908 steals.

### Spot checks (raw shot CSV and box score, recomputed from scratch)

| Game | Team | Shot-file FGA / FG pts | Box FGA / FG pts | FG xPTS + FTM = stored | Box TOV, OREB |
|---|---|---|---|---|---|
| 2014-15 gc 161 (#1) | RED (home) | 73 / 54 | 73 / 54 (0/19 from three) | 86.6 + 14 = 100.6 ✓ | 8, 14 |
| | ZAL | 53 / 57 | 53 / 57 | 56.9 + 13 = 69.9 ✓ | 15, 7 |
| 2021-22 gc 16 (#2) | BER (home) | 70 / 54 | 70 / 54 (6/33 from three) | 80.8 + 13 = 93.8 ✓ | 12, 19 |
| | ASV | 49 / 60 | 49 / 60 | 56.0 + 11 = 67.0 ✓ | 20, 6 |
| 2025-26 gc 269 (#4) | ASV (home) | 71 / 58 | 71 / 58 | 80.3 + 18 = 98.3 ✓ | 3, 12 |
| | MIL | 49 / 61 | 49 / 61 | 57.4 + 16 = 73.4 ✓ | 17, 5 |

Shot files, box scores and stored rows agree exactly. Each of these steals has the same shape: the loser took 20–24
more shots (fewer turnovers, more offensive rebounds) and missed them. In #4, MIL actually took the better shots
(1.172 xPTS/shot vs 1.132).

**The expected margin is mostly a shot-volume margin.** Splitting it into parts (share of its variance): the
difference in attempts 54%, free throws made 28%, shot quality (xPTS per shot) 17%. In the top 50 steals the winner
took on average 12.6 fewer field goals (from 22 fewer to 1 more). 82% of them also took the lower-quality shots (by
0.059 xPTS per shot on average), so volume is the bigger part and quality adds to it. So the model does see the attempts that turnovers and offensive rebounds take away or add. What it does not
see is the possessions behind them. "Won despite losing the shot battle" usually means "was out-attempted by 20 and
made more of its shots". Copy for Task 4/5 should not equate "shot battle" with "shot quality", and the About caveat
could add that a team with more attempts builds more expected points.

## File sizes

| File | KiB | KiB gzip -9 |
|---|---|---|
| games/2007.json | 43.8 | 9.1 |
| games/2008.json | 36.5 | 7.7 |
| games/2009.json | 36.6 | 7.7 |
| games/2010.json | 36.7 | 7.6 |
| games/2011.json | 36.5 | 7.7 |
| games/2012.json | 47.4 | 9.6 |
| games/2013.json | 47.4 | 9.6 |
| games/2014.json | 47.1 | 9.6 |
| games/2015.json | 47.0 | 9.6 |
| games/2016.json | 47.9 | 9.8 |
| games/2017.json | 48.1 | 9.7 |
| games/2018.json | 47.9 | 9.8 |
| games/2019.json | 46.9 | 9.6 |
| games/2020.json | 59.6 | 12.0 |
| games/2021.json | 54.8 | 11.1 |
| games/2022.json | 59.6 | 12.0 |
| games/2023.json | 60.1 | 12.0 |
| games/2024.json | 60.0 | 11.9 |
| games/2025.json | 72.3 | 14.4 |
| games/2026.json | 26.1 | 5.6 |
| index.json | 67.2 (was 50.3) | 16.1 (was 12.2) |

Largest games file 14.4 KiB gzip, so a lazy load from Replay and Recap is cheap.
