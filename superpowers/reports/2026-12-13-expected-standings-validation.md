# Expected standings and steals: validation, 2026-12-13

Built with `build_shot_quality.py --all` (20 seasons, 2007-08 to 2026-27, 9 s wall), then the default run, which
reproduced `games/2026.json` and `index.json` byte for byte. The 20 season files and `players.json` did not change.
`index.json` changed only in its new keys (`games_seasons`, `steals_all`, `constants.win_a`, `constants.win_b`,
`constants.win_fit`). Every shot-quality constant (k = 25, the pooled rates, stability) is identical, and `built` was already 2026-12-13.

Model rulings (2026-12-13), made after the first validation run (kept below as "first fit"):

- **Home-court term**: P(home wins) = σ(a + b·m), where m is the expected home margin and a and b are fitted jointly
  by maximum likelihood on all games. Final Four games are at a neutral court, so they get a = 0 both in the fit and
  in p.
- **Regular season = RS + TS**. The Top 16 (TS) was the second group stage from 2007-08 to 2015-16, so expected
  standings now include it. PI, PO and FF stay out of standings but appear in steals.
- One pooled a and b for all eras (no per-era fit).

## Win model

- **a = 0.3869, b = 0.0647**, fitted on all 5,166 games with shot data (all phases; 71 Final Four games are neutral).
- Meaning: an even shot battle gives the home team **59.6%** (a / b = 6.0 expected points of home edge). Each
  expected point is worth about 1.6 pp near even. Probabilities by expected edge:

  | Expected edge | Home team | Neutral court (FF) | Away team with that edge |
  |---|---|---|---|
  | 0 | 0.596 | 0.500 | 0.404 |
  | +1 | 0.611 | 0.516 | 0.420 |
  | +5 | 0.670 | 0.580 | 0.484 |
  | +10 | 0.738 | 0.656 | 0.565 |

- **Log loss 0.6250** vs 0.6931 for a coin flip (−9.8%); Brier 0.2176 vs 0.25. Predicted home win share 62.5% vs
  actual 62.5%.
- **The team that won the shot battle won the game 62.9%** of the time (5,143 games; the 23 with exactly 0 expected
  margin are left out). This share does not depend on the model. Per season it ranges from 57.1% (2019-20) to
  70.7% (2007-08) and falls over time: a no-intercept b fitted on 2007-15 alone is 0.087, and on 2016-26 0.067.
  The ruling keeps one pooled fit.
- The expected margin explains part of the result, not most of it. Its correlation with the actual margin is 0.35
  (SD 9.1 vs 13.0 points).

### Calibration, home view (a + b·m; Final Four without a)

| Expected home margin | n | Predicted home win | Actual home win |
|---|---|---|---|
| ≤ −15 | 136 | 0.310 | 0.301 |
| −15 to −10 | 285 | 0.402 | 0.365 |
| −10 to −6 | 463 | 0.468 | 0.479 |
| −6 to −3 | 503 | 0.524 | 0.525 |
| −3 to 0 | 645 | 0.571 | 0.581 |
| 0 to 3 | 679 | 0.619 | 0.626 |
| 3 to 6 | 666 | 0.662 | 0.650 |
| 6 to 10 | 698 | 0.710 | 0.712 |
| 10 to 15 | 653 | 0.765 | 0.781 |
| > 15 | 438 | 0.836 | 0.813 |

Largest gap: 3.7 pp (−15 to −10, n 285). All other bins are within 2.3 pp.

### Calibration, home and away separately (shot-battle winner's view; Final Four excluded)

| Winner's edge | Winner at home: n, predicted, actual, gap | Winner away: n, predicted, actual, gap |
|---|---|---|
| 0–3 | 648, 0.619, 0.623, +0.4 pp | 608, 0.427, 0.411, −1.6 pp |
| 3–6 | 663, 0.662, 0.650, −1.2 pp | 496, 0.474, 0.474, −0.1 pp |
| 6–10 | 695, 0.710, 0.715, +0.5 pp | 450, 0.529, 0.520, −0.9 pp |
| 10–15 | 658, 0.764, 0.778, +1.4 pp | 280, 0.597, 0.629, +3.2 pp |
| 15+ | 442, 0.836, 0.817, −1.9 pp | 132, 0.688, 0.705, +1.7 pp |

The largest home/away gap in any bin is **3.2 pp** (away winners with a 10–15 point edge, n 280), down from 7–12 pp in the
first fit. The 71 Final Four games are too few to bin: overall predicted 0.471 vs actual 0.465, log loss 0.694.

By phase (predicted vs actual home win share): RS 0.627 / 0.624, TS 0.624 / 0.631, PO 0.639 / 0.655,
PI 0.678 / 0.778 (n 9), FF 0.471 / 0.465.

### First fit (superseded): one coefficient, no intercept

b = 0.0742, log loss 0.6406. It predicted a 54.4% home win share against an actual 62.5% (+8.1 pp). At the same
expected edge, home shot-battle winners beat the prediction by 7–10 pp and away winners fell 7–12 pp short (for
example, edge 0–3: home +9.6 pp, away −11.2 pp). The only exception was the Final Four (46.5% actual vs 46.8%). Fitting
an intercept on all games (Final Four included) gave a = 0.380 and b = 0.065, with a likelihood-ratio statistic of
159 on 1 df. That result is what led to the ruling. With no home term, expected wins differed from the current model's
by only 0.14 per team on average and at most 0.65. Each team plays about as many home games as away games, so the
bias mostly cancelled in the season totals. Per-game probabilities, however, were off by 8–11 pp.

## Where the expected margin comes from

The expected margin splits exactly into three parts. Each part's share of the margin's variance (covariance with
m divided by its variance):

| Part | SD (points) | Share |
|---|---|---|
| More field-goal attempts (attempt difference × average xPTS per shot) | 8.4 | 54% |
| Free throws made difference | 6.8 | 28% |
| Better shots (xPTS-per-shot difference × average attempts) | 3.8 | 17% |

So the "shot battle" is mostly a battle of attempts. More attempts come from fewer turnovers and more offensive
rebounds. The model counts the extra attempts but not the possessions behind them. In the top 50 all-time steals,
the winner took on average **12.6 fewer field goals** (from 22 fewer to 1 more). 82% of those winners also took the
lower-quality shots (by 0.059 xPTS per shot on average), so volume is the main cause and quality adds to it. Copy
should not present "shot battle" as "shot quality". The About caveat could add that a team with more attempts builds
more expected points.

## Coverage (games with shot data; skipped = box-score game without shot rows for both teams)

| Season | Games | Skipped | In standings (RS + TS) | Other phases | Note |
|---|---|---|---|---|---|
| 2007-08 | 231 | 0 | 216 (RS 168, TS 48) | PO 11, FF 4 | complete |
| 2008-09 | 188 | 0 | 168 (120 + 48) | PO 16, FF 4 | |
| 2009-10 | 188 | 0 | 168 (120 + 48) | PO 16, FF 4 | |
| 2010-11 | 189 | 0 | 168 (120 + 48) | PO 17, FF 4 | |
| 2011-12 | 188 | 0 | 168 (120 + 48) | PO 16, FF 4 | |
| 2012-13 | 253 | 0 | 232 (120 + 112) | PO 17, FF 4 | |
| 2013-14 | 253 | 0 | 232 (120 + 112) | PO 17, FF 4 | |
| 2014-15 | 251 | 0 | 232 (120 + 112) | PO 15, FF 4 | |
| 2015-16 | 250 | 0 | 232 (120 + 112) | PO 14, FF 4 | |
| 2016-17 | 259 | 0 | 240 | PO 15, FF 4 | |
| 2017-18 | 260 | 0 | 240 | PO 16, FF 4 | |
| 2018-19 | 259 | 0 | 239 | PO 16, FF 4 | game 21 (KHI–IST, Round 3, 2018-10-19) is absent from the source data (box scores and shots), so `skipped` cannot count it; IST and KHI show 29 games |
| 2019-20 | 252 | 0 | 252 | — | cut short by COVID after Round 28 |
| 2020-21 | 328 | 0 | 306 | PO 18, FF 4 | |
| 2021-22 | 299 | 0 | 278 | PO 17, FF 4 | Russian teams' games annulled: 23–34 games per team |
| 2022-23 | 328 | 0 | 306 | PO 18, FF 4 | |
| 2023-24 | 331 | 0 | 306 | PI 3, PO 18, FF 4 | |
| 2024-25 | 330 | 0 | 306 | PI 3, PO 17, FF 4 | complete |
| 2025-26 | 402 | 0 | 380 | PI 3, PO 16, FF 3 | |
| 2026-27 | 127 | **23** | 127 | — | local shot file has 127 of 150 played games; CI rebuilds from its cache |

Every completed season's box-score games match the schedule's played games, except 2018-19 game 21. The spec's note
that 2007-08 and 2024-25 each miss one game is out of date: both are complete. The only gap in a completed season
is 2018-19 game 21, which is absent from the source data.

### Top 16 in the standings

Including TS makes the expected standings for 2007-08 to 2015-16 cover the whole regular season: 24 games (16 in
2008-09 to 2011-12, 20 in 2007-08) for the 16 teams that reached the Top 16, against 10 (14 in 2007-08) for the 8
teams that went out in the first group stage. The first version covered only the first group stage. Within a
season, teams now have different game counts (`gp` 10 and 24). That is real, but W − xW grows with games played, so
Top 16 teams fill the extremes of the table. Examples: 2012-13 BAR is +9.7 over 24 games (it was +3.2 over 10), and
2014-15 CSK is +9.5 (was +4.7). The Games tab should show GP.

## Biggest over- and under-performers per season (W − xW, RS + TS)

| Season | Over (W / xW, diff) | Under |
|---|---|---|
| 2007-08 | TEL 15/8.8 +6.2, PAN 15/9.6 +5.4, CSK 16/11.4 +4.6 | MIL 3/7.2 −4.2, LEM 2/6.2 −4.2, VIR 2/6.1 −4.1 |
| 2008-09 | BAR 14/8.7 +5.3, BAS 12/8.2 +3.8, CSK 12/8.2 +3.8 | SOP 3/7.8 −4.8, LEM 2/4.9 −2.9, LJU 2/4.7 −2.7 |
| 2009-10 | BAR 15/9.6 +5.4, CSK 13/7.7 +5.3, OLY 13/9.2 +3.8 | CIB 4/8.1 −4.1, LJU 1/4.8 −3.8, OLD 1/4.2 −3.2 |
| 2010-11 | BAR 13/8.8 +4.2, SIE 12/8.9 +3.1, TEL 12/9.1 +2.9 | CIB 0/4.0 −4.0, PAR 6/8.7 −2.7, SOP 2/4.4 −2.4 |
| 2011-12 | CSK 15/8.7 +6.3, BAR 15/9.1 +5.9, SIE 12/8.2 +3.8 | SOP 1/4.9 −3.9, MAL 4/7.9 −3.9, ZAL 4/7.7 −3.7 |
| 2012-13 | BAR 22/12.3 +9.7, CSK 20/12.3 +7.7, MAL 15/11.1 +3.9 | BAM 3/11.1 −8.1, ULK 7/11.3 −4.3, BES 7/10.7 −3.7 |
| 2013-14 | BAR 19/12.4 +6.6, CSK 19/12.6 +6.4, MAD 21/14.9 +6.1 | IST 6/10.3 −4.3, PAR 7/10.5 −3.5, ZAL 7/10.4 −3.4 |
| 2014-15 | CSK 22/12.5 +9.5, BAR 20/13.4 +6.6, ULK 19/12.9 +6.1 | GAL 6/11.6 −5.6, MAL 8/12.6 −4.6, RED 10/14.4 −4.4 |
| 2015-16 | ULK 19/12.2 +6.8, CSK 19/13.0 +6.0, TIV 17/13.9 +3.1 | SAS 0/3.8 −3.8, ZAL 7/10.6 −3.6, CED 8/11.3 −3.3 |
| 2016-17 | MAD 23/16.3 +6.7, CSK 22/16.0 +6.0, OLY 19/15.7 +3.3 | UNK 8/14.3 −6.3, MIL 8/13.9 −5.9, BAM 10/12.9 −2.9 |
| 2017-18 | CSK 24/16.7 +7.3, ULK 21/14.8 +6.2, ZAL 19/13.3 +5.7 | IST 7/15.1 −8.1, MIL 10/15.0 −5.0, RED 11/15.5 −4.5 |
| 2018-19 | ULK 25/15.2 +9.8, CSK 24/17.3 +6.7, MAD 22/15.7 +6.3 | DAR 5/13.0 −8.0, BUD 6/12.9 −6.9, CAN 8/13.9 −5.9 |
| 2019-20 | IST 24/14.1 +9.9, BAR 22/14.8 +7.2, MAD 22/15.3 +6.7 | DYR 8/14.5 −6.5, BER 9/13.1 −4.1, RED 11/14.8 −3.8 |
| 2020-21 | BAR 24/17.3 +6.7, ULK 20/15.3 +4.7, CSK 24/19.5 +4.5 | KHI 4/14.5 −10.5, RED 10/16.6 −6.6, PAN 11/17.5 −6.5 |
| 2021-22 | BAR 24/15.9 +8.1, MIL 21/15.1 +5.9, OLY 20/15.7 +4.3 | ZAL 8/14.1 −6.1, ASV 10/14.7 −4.7, PAN 10/14.1 −4.1 |
| 2022-23 | BAR 23/16.2 +6.8, MAD 23/17.3 +5.7, OLY 24/18.3 +5.7 | MUN 11/17.8 −6.8, ASV 8/14.8 −6.8, PAN 11/17.1 −6.1 |
| 2023-24 | MAD 27/17.6 +9.4, PAN 23/17.1 +5.9, BAR 22/16.7 +5.3 | BER 5/15.6 −10.6, RED 11/18.5 −7.5, ASV 9/16.4 −7.4 |
| 2024-25 | ULK 23/16.5 +6.5, OLY 24/18.7 +5.3, PAN 22/17.4 +4.6 | BER 5/15.0 −10.0, VIR 9/16.5 −7.5, TEL 11/16.3 −5.3 |
| 2025-26 | ULK 24/17.0 +7.0, HTA 23/17.3 +5.7, OLY 26/21.0 +5.0 | ASV 8/17.8 −9.8, IST 12/18.4 −6.4, BAS 13/17.9 −4.9 |
| 2026-27 (partial) | OLY 9/6.6 +2.4, BAR 8/5.8 +2.2, PAM 10/7.8 +2.2 | BAS 1/6.0 −5.0, MIL 3/7.1 −4.1, TEL 3/6.2 −3.2 |

Σ xW equals Σ W within 0.3 in every season. Strong teams sit at the top almost every year (CSKA, Barcelona, Real
Madrid, Fenerbahçe, Olympiacos), and weak teams sit at the bottom. Part of that is real skill the model doesn't
see: turnovers forced, possessions behind the extra attempts, and shot-making, which persists for elite players
(r 0.40). The About copy should not call W − xW pure luck.

## Steals

### Top 10 all-time (order unchanged by the home term; p is now the winner's probability with it)

| # | Season | Phase, round | Winner | Loser | Score | Expected | Shot battle | p |
|---|---|---|---|---|---|---|---|---|
| 1 | 2014-15 | TS R16 | ZAL | RED | 70–68 | 69.9–100.6 | −30.7 | 0.085 |
| 2 | 2021-22 | RS R2 | ASV | BER | 71–67 | 67.0–93.8 | −26.8 | 0.107 |
| 3 | 2017-18 | RS R7 | ZAL | MAL | 85–83 | 70.7–96.6 | −25.9 | 0.113 |
| 4 | 2025-26 | RS R27 | MIL | ASV | 77–76 | 73.4–98.3 | −24.9 | 0.119 |
| 5 | 2025-26 | RS R18 | PAN | ZAL | 92–85 | 78.2–103.0 | −24.8 | 0.120 |
| 6 | 2015-16 | TS R20 | BAM | OLY | 72–71 | 69.2–93.0 | −23.8 | 0.240 |
| 7 | 2010-11 | PO | BAS | TEL | 76–70 | 68.2–91.7 | −23.5 | 0.244 |
| 8 | 2024-25 | RS R5 | IST | MIL | 96–84 | 76.2–99.5 | −23.3 | 0.131 |
| 9 | 2018-19 | RS R1 | MIL | BUD | 82–71 | 61.5–84.3 | −22.8 | 0.134 |
| 10 | 2023-24 | RS R7 | BAR | RED | 86–81 | 76.8–99.6 | −22.8 | 0.252 |

Home winners (#6, #7, #10) now show about twice the p of away winners at the same shot battle. Phases in the top 50:
RS 39, TS 9, PO 1, FF 1. Winners were at home in 36% of the top 50 and in 52% of all 1,908 steals.

**Steals the model favoured.** A steal is still defined by the expected margin (the shot battle), not by p.
A home team that loses the shot battle by less than 6.0 points is still the model's favourite. Of all 1,908
steals, 626 have a winner's p ≥ 0.5. The season top-25 lists contain only 9 of them, with p from 0.500 to 0.529:
four in 2010-11 and one in 2011-12 (short seasons, where the 25th steal is only −4 to −5), and four in the partial
2026-27. The all-time top 50 has p from 0.085 to 0.311.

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

## File sizes

| File | KiB | KiB gzip -9 |
|---|---|---|
| games/2007.json | 43.8 | 9.1 |
| games/2008.json | 36.5 | 7.8 |
| games/2009.json | 36.6 | 7.7 |
| games/2010.json | 36.7 | 7.7 |
| games/2011.json | 36.5 | 7.7 |
| games/2012.json | 47.4 | 9.7 |
| games/2013.json | 47.4 | 9.6 |
| games/2014.json | 47.1 | 9.7 |
| games/2015.json | 47.0 | 9.6 |
| games/2016.json | 47.9 | 9.8 |
| games/2017.json | 48.1 | 9.7 |
| games/2018.json | 47.9 | 9.8 |
| games/2019.json | 46.9 | 9.6 |
| games/2020.json | 59.6 | 11.9 |
| games/2021.json | 54.8 | 11.1 |
| games/2022.json | 59.6 | 11.9 |
| games/2023.json | 60.1 | 12.0 |
| games/2024.json | 60.0 | 11.9 |
| games/2025.json | 72.3 | 14.4 |
| games/2026.json | 26.1 | 5.6 |
| index.json | 67.2 (was 50.3 before games) | 16.2 (was 12.2) |

Largest games file 14.4 KiB gzip, so a lazy load from Replay and Recap is cheap.
