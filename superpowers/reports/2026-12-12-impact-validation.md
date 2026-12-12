# Impact ratings: validation (2026-12-12)

Build of `docs/data/impact/` for all 20 seasons (2007-08 to 2026-27) with `build_impact.py --all`, branch
`feat/impact-ratings`. This version uses per-team possessions (commit 676180be: a stint's `poss` counted both teams'
possessions, so the fit now uses `poss / 2`). Ratings are points per 100 **team** possessions (about 2× the first
build), and `poss` is team possessions (half the first build). Thresholds 500 / 1,500 / 150 are unchanged as numbers,
so fewer player-seasons qualify (3,180 instead of 4,428). Season labels follow `season_label()` (2026 = 2026-27, the
current season; the leading team has played 15 regular-season games).

**Outcome:** shipped with no tuning. The anti-goal check still misses one name, Juan Carlos Navarro, who is now #35 in
career wins added (12.6), 1.3 wins short of #30. Same diagnosis as before: data coverage. 7 of the 8 greats are in the
top 30, and no top-30 career has fewer than 8,700 team possessions. The default CI run takes 12 s. A new concern: the
cross-validated alpha controls each season's rating spread (see "Rating spread follows the CV alpha").

## Constants (`index.json` → `constants`)

| Constant | Value |
|---|---|
| Replacement level used | **−2.0** per 100 team possessions (`replacement_source: "fallback"`) |
| Replacement level measured | −0.165 (outside [−5, −0.5], so the fallback applies) |
| Points per win | **32.798** (wins per point 0.03049) |
| Points-per-win fit | R² 0.8697, n = 412 team-seasons (regular season, no intercept) |
| Qualifying (team possessions) | season ≥ 500 (current season 197: 15 RS games of 38); 3-season ≥ 1,500; career ≥ 3 qualifying seasons |

Why the measured replacement is still above −0.5: every stint row is +1 × five and −1 × five, so adding a constant to
every player's rating does not change any prediction. The overall level of the ratings is set only by the ridge
shrinkage toward the box prior, and the prior is nearly flat (prior-model R² 0.013–0.064 per season, median 0.036:
`Ridge(alpha=10)` on unscaled per-minute features, as in the old `calculate_rapm.py`). Bench players land close to
league average, so the bench mean cannot measure replacement level. The site uses the spec's −2.0, which now
has the intended VORP-style meaning on the per-team-possession scale. About should say it is a fixed assumption.

## Career top 30 (wins added)

| # | Player | Code | Wins | RAPM | Qual. seasons | Seasons | Poss |
|---|---|---|---|---|---|---|---|
| 1 | LLULL, SERGIO | TGB | 25.1 | +2.66 | 17 | 2007-08–2026-27 | 17,693 |
| 2 | TEODOSIC, MILOS | JDR | 23.4 | +3.93 | 11 | 2007-08–2024-25 | 12,939 |
| 3 | SLOUKAS, KOSTAS | 001926 | 22.4 | +2.08 | 14 | 2009-10–2026-27 | 17,941 |
| 4 | VESELY, JAN | 000925 | 22.1 | +2.43 | 15 | 2008-09–2025-26 | 16,373 |
| 5 | JAMES, MIKE | 005985 | 21.8 | +1.96 | 12 | 2014-15–2026-27 | 18,082 |
| 6 | MIROTIC, NIKOLA | 000796 | 21.4 | +3.41 | 11 | 2008-09–2026-27 | 12,953 |
| 7 | FERNANDEZ, RUDY | BMT | 21.3 | +3.72 | 12 | 2011-12–2023-24 | 12,187 |
| 8 | TAVARES, WALTER | 005791 | 21.0 | +3.32 | 10 | 2017-18–2026-27 | 12,976 |
| 9 | HINES, KYLE | 002812 | 19.5 | +2.27 | 13 | 2010-11–2023-24 | 14,960 |
| 10 | DE COLO, NANDO | 002100 | 18.9 | +2.16 | 13 | 2010-11–2025-26 | 14,908 |
| 11 | SPANOULIS, VASSILIS | JUO | 18.8 | +2.19 | 14 | 2007-08–2020-21 | 14,693 |
| 12 | CALATHES, NICK | 001932 | 18.7 | +1.54 | 12 | 2009-10–2025-26 | 17,365 |
| 13 | DIAMANTIDIS, DIMITRIS | JKO | 18.5 | +4.29 | 8 | 2007-08–2015-16 | 9,665 |
| 14 | PAPANIKOLAOU, KOSTAS | 001255 | 17.8 | +1.57 | 14 | 2009-10–2026-27 | 16,296 |
| 15 | RODRIGUEZ, SERGIO | CVM | 17.4 | +2.14 | 13 | 2010-11–2023-24 | 13,837 |
| 16 | CAMPAZZO, FACUNDO | 005928 | 17.2 | +3.36 | 7 | 2014-15–2026-27 | 10,526 |
| 17 | DUNSTON, BRYANT | 003048 | 16.8 | +2.04 | 11 | 2013-14–2026-27 | 13,618 |
| 18 | VEZENKOV, SASHA | 003469 | 16.4 | +2.33 | 9 | 2015-16–2026-27 | 12,439 |
| 19 | MELLI, NICOLO | 002849 | 16.1 | +1.56 | 12 | 2010-11–2026-27 | 14,805 |
| 20 | LARKIN, SHANE | 007200 | 15.8 | +2.00 | 10 | 2016-17–2026-27 | 12,968 |
| 21 | CLYBURN, WILL | 004888 | 15.4 | +1.66 | 10 | 2016-17–2026-27 | 13,840 |
| 22 | TOMIC, ANTE | 002507 | 15.3 | +3.18 | 9 | 2009-10–2019-20 | 9,701 |
| 23 | MICIC, VASILIJE | 002580 | 14.8 | +1.76 | 9 | 2014-15–2026-27 | 12,882 |
| 24 | KALINIC, NIKOLA | 004866 | 14.7 | +1.04 | 12 | 2014-15–2025-26 | 15,841 |
| 25 | GUDURIC, MARKO | 004004 | 14.5 | +2.00 | 11 | 2015-16–2026-27 | 11,873 |
| 26 | SINGLETON, CHRIS | 006614 | 14.3 | +2.66 | 7 | 2015-16–2022-23 | 10,031 |
| 27 | HACKETT, DANIEL | 001844 | 13.9 | +1.30 | 14 | 2012-13–2026-27 | 13,858 |
| 28 | SIMON, KRUNOSLAV | CPR | 13.9 | +2.42 | 9 | 2011-12–2021-22 | 10,354 |
| 29 | SHENGELIA, TORNIKE | 001133 | 13.9 | +1.23 | 12 | 2011-12–2026-27 | 14,107 |
| 30 | REYES, FELIPE | AAX | 13.8 | +3.18 | 10 | 2007-08–2020-21 | 8,771 |

## Best single seasons top 20 (wins added)

| # | Player | Season | Team | RAPM | O | D | Poss | Wins |
|---|---|---|---|---|---|---|---|---|
| 1 | DELANEY, MALCOLM | 2015-16 | TIV | +10.92 | +2.73 | +1.90 | 1,754 | 6.9 |
| 2 | SIMON, KRUNOSLAV | 2018-19 | IST | +9.41 | +5.57 | +3.84 | 1,535 | 5.3 |
| 3 | FERNANDEZ, RUDY | 2013-14 | MAD | +10.30 | +2.97 | +1.69 | 1,381 | 5.2 |
| 4 | PAPANIKOLAOU, KOSTAS | 2016-17 | OLY | +8.29 | +1.18 | +1.85 | 1,503 | 4.7 |
| 5 | TEODOSIC, MILOS | 2015-16 | CSK | +8.31 | +3.87 | +0.53 | 1,404 | 4.4 |
| 6 | CAMPAZZO, FACUNDO | 2018-19 | MAD | +7.94 | +2.50 | +5.44 | 1,438 | 4.4 |
| 7 | FRANCISCO, SYLVAIN | 2025-26 | ZAL | +4.79 | +3.63 | +1.16 | 2,084 | 4.3 |
| 8 | DIAMANTIDIS, DIMITRIS | 2014-15 | PAN | +9.05 | +1.78 | +0.99 | 1,281 | 4.3 |
| 9 | MCINTYRE, TERRELL | 2007-08 | SIE | +8.35 | +2.17 | +1.50 | 1,281 | 4.0 |
| 10 | TEODOSIC, MILOS | 2012-13 | CSK | +6.79 | +3.50 | +3.29 | 1,503 | 4.0 |
| 11 | LLULL, SERGIO | 2014-15 | MAD | +6.78 | +2.65 | +0.90 | 1,474 | 4.0 |
| 12 | DUNSTON, BRYANT | 2013-14 | OLY | +9.21 | +2.11 | +1.45 | 1,138 | 3.9 |
| 13 | VESELY, JAN | 2018-19 | ULK | +7.73 | +5.49 | +2.25 | 1,305 | 3.9 |
| 14 | LLULL, SERGIO | 2016-17 | MAD | +5.85 | +2.32 | +0.79 | 1,616 | 3.9 |
| 15 | LLULL, SERGIO | 2013-14 | MAD | +6.37 | +2.01 | +1.38 | 1,473 | 3.8 |
| 16 | JENKINS, CHARLES | 2016-17 | RED | +6.77 | −0.12 | +2.50 | 1,379 | 3.7 |
| 17 | VORONTSEVICH, ANDREY | 2014-15 | CSK | +7.25 | +1.99 | +1.10 | 1,306 | 3.7 |
| 18 | VEZENKOV, SASHA | 2024-25 | OLY | +3.73 | +3.87 | −0.13 | 2,046 | 3.6 |
| 19 | FERNANDEZ, RUDY | 2018-19 | MAD | +8.10 | +3.14 | +4.95 | 1,146 | 3.5 |
| 20 | SPANOULIS, VASSILIS | 2012-13 | OLY | +5.54 | +6.98 | −1.44 | 1,537 | 3.5 |

## Best 3-season peaks top 10 (3-season RAPM, one per player)

| # | Player | Window | RAPM3 | O | D | Poss | Wins (window) |
|---|---|---|---|---|---|---|---|
| 1 | FRIDZON, VITALY | 2012-13–2014-15 | +11.77 | +4.18 | +1.88 | 2,655 | 7.5 |
| 2 | SISKAUSKAS, RAMUNAS | 2007-08–2009-10 | +10.85 | +4.30 | +2.08 | 2,753 | 6.9 |
| 3 | DELANEY, MALCOLM | 2013-14–2015-16 | +10.35 | +4.07 | +0.94 | 2,936 | 8.7 |
| 4 | FERNANDEZ, RUDY | 2012-13–2014-15 | +10.09 | +3.70 | +2.51 | 3,854 | 11.0 |
| 5 | TOMIC, ANTE | 2012-13–2014-15 | +10.08 | +3.24 | +2.49 | 3,361 | 8.5 |
| 6 | DIAMANTIDIS, DIMITRIS | 2012-13–2014-15 | +9.90 | +1.84 | +2.34 | 4,026 | 8.3 |
| 7 | TEODOSIC, MILOS | 2014-15–2016-17 | +9.35 | +5.61 | +0.57 | 4,080 | 10.5 |
| 8 | LLULL, SERGIO | 2014-15–2016-17 | +9.12 | +3.80 | +1.51 | 4,283 | 10.0 |
| 9 | REYES, FELIPE | 2012-13–2014-15 | +9.01 | +3.36 | +1.80 | 2,698 | 6.8 |
| 10 | SMITH, DEVIN | 2012-13–2014-15 | +8.93 | +2.96 | +1.41 | 3,950 | 8.0 |

## Anti-goal check

The two NAVARRO name matches are Juan Carlos Navarro (ADI) and David Navarro (003298, one season, 106 stint poss); ADI is the one ranked.

| Player | Code matched | Career rank | Wins | Poss | In top 30 |
|---|---|---|---|---|---|
| SPANOULIS, VASSILIS | JUO | 11 | 18.8 | 14,693 | yes |
| DIAMANTIDIS, DIMITRIS | JKO | 13 | 18.5 | 9,665 | yes |
| NAVARRO, JUAN CARLOS | ADI (2 name matches; highest wins kept) | 35 | 12.6 | 7,807 | NO |
| LLULL, SERGIO | TGB | 1 | 25.1 | 17,693 | yes |
| JAMES, MIKE | 005985 | 5 | 21.8 | 18,082 | yes |
| DE COLO, NANDO | 002100 | 10 | 18.9 | 14,908 | yes |
| SLOUKAS, KOSTAS | 001926 | 3 | 22.4 | 17,941 | yes |
| VESELY, JAN | 000925 | 4 | 22.1 | 16,373 | yes |

Career top 30 under 3,000 possessions: 0 (min career poss in top 30: 8,771).

Greats missing from top 30: NAVARRO, JUAN CARLOS.


Season-best top 20 possessions: min 1,138, median 1,455.

The season-best list is not dominated by small samples: the top 20 all have more than 1,100 team possessions (median
1,455; the season floor is 500). It is dominated by seasons in which CV picked alpha 1000, though (next section).

### Navarro: diagnosis

- **Coverage.** Our data starts in 2007-08, the season Navarro spent in the NBA. His Euroleague seasons from 1997-98
  to 2006-07, including his peak, are not in the data. We have 10 seasons, ages 28–37 (9 of them qualify).
- **Playing time.** He averaged 781 team possessions a season. The top 30's median is 1,142 per qualifying season,
  and the lowest in the top 30 is 787. His rating is high (career +3.28 possession-weighted; +6.43 in 2008-09, +6.88
  in 2013-14), but wins added grows with possessions, so his total is 12.6 against 13.85 for #30.
- **Thresholds can't fix it.** Every player above him has ≥ 7 qualifying seasons, and thresholds never change a
  player's wins.

## Rating spread follows the CV alpha (new concern, not tuned)

Pass-2 RidgeCV now picks alpha 1000 in 10 seasons and 5000 in 10 (the first build picked 5000 in 18). The grid has
no point between them, so the choice changes each season's spread by about 2.7×. The overall fit and the O/D fit
also choose their alphas independently, so when they differ, a player's overall rating no longer equals O + D.

| Season | Pass-2 alpha (overall) | alpha (O/D) | Std rapm, qualifiers | Median abs(rapm − (O+D)) |
|---|---|---|---|---|
| 2007-08 | 1000 | 5000 | 2.68 | 1.12 |
| 2008-09 | 1000 | 1000 | 2.61 | 0.01 |
| 2009-10 | 1000 | 5000 | 2.63 | 1.31 |
| 2010-11 | 5000 | 5000 | 0.96 | 0.01 |
| 2011-12 | 1000 | 5000 | 2.69 | 1.26 |
| 2012-13 | 1000 | 1000 | 3.00 | 0.00 |
| 2013-14 | 1000 | 5000 | 3.03 | 1.46 |
| 2014-15 | 1000 | 5000 | 2.90 | 1.16 |
| 2015-16 | 1000 | 5000 | 2.87 | 1.26 |
| 2016-17 | 1000 | 5000 | 2.82 | 1.41 |
| 2017-18 | 5000 | 5000 | 1.09 | 0.01 |
| 2018-19 | 1000 | 1000 | 2.93 | 0.00 |
| 2019-20 | 5000 | 5000 | 0.98 | 0.01 |
| 2020-21 | 5000 | 5000 | 1.29 | 0.01 |
| 2021-22 | 5000 | 5000 | 1.14 | 0.01 |
| 2022-23 | 5000 | 5000 | 1.33 | 0.01 |
| 2023-24 | 5000 | 5000 | 1.24 | 0.01 |
| 2024-25 | 5000 | 5000 | 1.12 | 0.00 |
| 2025-26 | 5000 | 5000 | 1.36 | 0.00 |
| 2026-27 | 5000 | 5000 | 1.08 | 0.02 |

Effects on the site:
- 18 of the best-single-seasons top 20 come from alpha-1000 seasons (all from 2007-08 to 2018-19; only Francisco
  2025-26 and Vezenkov 2024-25 come from alpha-5000 seasons).
- In the 7 seasons where the two alphas differ, the O and D numbers shown next to a rating don't add up to it. For
  example, Delaney 2015-16 shows +10.92 overall with O +2.73 and D +1.90.

Informational experiment (not adopted, since the anti-goal check didn't get worse): a denser grid
`[0.01, 0.1, 1, 10, 50, 100, 500, 1000, 1500, 2000, 3000, 5000, 7500, 10000]`, full `--all` into a scratch directory.
- Picks spread out: 1000 × 3, 1500 × 6, 2000 × 5, 3000 × 3, 5000 × 3.
- Per-season std ranges 1.14–2.82 (shipped 0.96–3.03).
- The best-seasons top 20 becomes balanced, with 10 seasons from 2022-23 onward.
- Within-season team r rises from 0.795 to 0.824.
- Anti-goal unchanged (Navarro #36, smallest top-30 career 9,665); old-vs-new r 0.984.
- Career top 10: Llull 23.9, Tavares 23.2, Mirotic 23.0, Sloukas 22.7, Teodosic 22.2, James 22.0, Vesely 21.6,
  De Colo 20.1, Fernandez 19.4, Hines 19.1.
- But overall ≠ O + D in 14 seasons instead of 7: with a denser grid the two fits disagree more often.

Fixing both problems needs the O/D fit to use the overall fit's alpha (or one alpha for every season). That is a
method change, so it's left for the coordinator to decide.

## Team check (regular season)

Team-seasons: 412. Correlation of Σ wins added (players split by minutes share, all phases) vs RS (wins − games/2): **0.656**.

Per season: 2007-08 0.88, 2008-09 0.87, 2009-10 0.92, 2010-11 0.84, 2011-12 0.92, 2012-13 0.90, 2013-14 0.91, 2014-15 0.93, 2015-16 0.84, 2016-17 0.96, 2017-18 0.91, 2018-19 0.96, 2019-20 0.94, 2020-21 0.91, 2021-22 0.76, 2022-23 0.89, 2023-24 0.92, 2024-25 0.94, 2025-26 0.91, 2026-27 0.81.

Within-season correlation (both sides minus their season mean): **0.795**.

The pooled value is lower than every single season (0.76–0.96) because Σ wins added includes the replacement credit,
5 × 2.0 × team possessions / 100 / 32.8. That credit varies between seasons with the number of games (16-team round
robins, Top 16 seasons, 18–20-team leagues, playoffs, the current partial season) while RS wins − games/2 does not.
Players who moved teams are split by their share of minutes.

## Current season: new vs old RAPM

Old: `rapm_ratings_R16.json` (239 players); matched by name: 239.
Correlation RAPM old vs new: **0.987** (ORAPM 0.981, DRAPM 0.993).

Biggest risers:

| Player | Team | Old | New | Δ | Poss (new) |
|---|---|---|---|---|---|
| NUNN, KENDRICK | PAN | +1.71 | +2.60 | +0.89 | 392 |
| VEZENKOV, SASHA | OLY | +2.34 | +3.20 | +0.86 | 643 |
| HIFI, NADIR | PRS | +2.42 | +3.22 | +0.80 | 594 |
| SHORTS, TJ | PAM | +2.10 | +2.89 | +0.79 | 564 |
| MALEDON, THEO | MAD | +2.33 | +3.10 | +0.77 | 540 |

Biggest fallers:

| Player | Team | Old | New | Δ | Poss (new) |
|---|---|---|---|---|---|
| MASSA, BODIAN | ASV | −1.84 | −2.39 | −0.55 | 452 |
| MORGAN, JEREMY | PRS | −1.35 | −1.84 | −0.49 | 308 |
| WEILER-BABB, NICK | RED | −0.61 | −1.09 | −0.48 | 499 |
| EDWARDS, KESSLER | VIR | −1.22 | −1.65 | −0.43 | 647 |
| UGURLU, BERK | BES | −0.92 | −1.34 | −0.42 | 184 |

The scales differ (the old file comes from the previous `calculate_rapm.py`, on its own possession scale), so the
correlation is what matters. The largest moves (|Δ| up to 0.9) are mostly the scale change at the extremes.

## File sizes and wall times

Sizes in KiB, gzip -9.

| File | Raw (KiB) | gzip -9 (KiB) |
|---|---|---|
| `docs/data/impact/index.json` | 54.2 | 9.4 |
| `docs/data/impact/players.json` | 862.7 | 149.8 |
| Largest season file `docs/data/impact/2014.json` | 92.0 | 18.8 |

No season file comes close to 150 KiB gzip, so rows stay row-major (Step 4 not needed). `players.json` is loaded
lazily on the Careers page only.

| Run | Wall time |
|---|---|
| `build_impact.py --all` (20 single-season fits + 19 window fits) | 3 min 42 s |
| `build_impact.py` (default: current season + its window + index) | 12 s (target < 2 min) |

The default run rewrote nothing after `--all`: the fits are deterministic and the two paths agree.

## Earlier tuning log (run on the old units, before 676180be)

These experiments ran on the first build, which counted both teams' possessions. Their numbers are on that scale and
are kept for the record. None was adopted.

Each step was tested on its own with a full `--all` into a scratch directory, starting from the shipped baseline.
None was adopted, and `impact.py` / `build_impact.py` are unchanged (the follow-up below included).

| Step | Change tried | Reason | Effect | Kept |
|---|---|---|---|---|
| 1. Thresholds | None feasible (analysed, not run) | Thresholds change who qualifies but never a player's wins, and all 42 players above Navarro have ≥ 7 qualifying seasons. Getting him to #30 would need a career floor of 10 seasons. That floor would drop 11 players, including Diamantidis (9 seasons, a named great), and still leave Navarro at #31. | n/a | no |
| 2. RidgeCV alpha grid | Add 10000, 20000, 50000 to the grid | CV picked the grid ceiling (5000) in 18/20 seasons | 10000 picked in 4 seasons; replacement measured 0.019 (still the fallback); Navarro #42 (17.6); top 30 nearly the same; team r 0.541; old-vs-new r 0.997 | no (negligible, check still fails) |
| 3. Prior model | Prior ridge alpha 10 → 0.1 | Prior R² 0.01–0.06 (coefficients over-shrunk) | Prior R² 0.07–0.26; replacement measured −0.377 (still the fallback); ratings spread out (Sloukas 52.6, James 51.4 wins); Navarro **falls to #56** (18.6); Heurtel, Baldwin, Satoransky enter the top 30; old-vs-new r drops to 0.860 | no (check gets worse, and the current-season RAPM breaks from the old one) |

Per the spec, tuning stops after the prior-model step and the baseline ships with this diagnosis.

### Follow-up (old units): standardized prior features (prior-model step, requested after the first report)

Change tried: inside the prior, z-score each box feature over the training players and apply the same scaling at
prediction. Ridge alpha stays 10 and the feature list is unchanged. Full `--all` into a scratch directory. Adoption
rule (set by the coordinator): prior R² rises clearly, AND the anti-goal check has at most one miss (Navarro), AND
current-season old-vs-new r stays ≥ 0.85.

| Metric | Shipped | Standardized prior |
|---|---|---|
| Prior R² per season (range, median) | 0.013–0.062 (0.030) | 0.086–0.296 (0.148) |
| Pass-2 alpha | 5000 × 18, 1000 × 2 | 5000 × 20 |
| Std of single-season rapm, qualifiers (n 4,428) | 1.021 (−4.69 to +5.93) | 1.697 (−5.79 to +6.72) |
| Replacement measured (used) | +0.002 (−2.0 fallback) | −0.453 (−2.0 fallback) |
| Anti-goal: greats in top 30 | 7/8 (Navarro #43) | 7/8 (Navarro #67; Spanoulis drops 10 → 24) |
| Min top-30 career poss | 19,332 | 18,213 |
| Team check r pooled / within season | 0.554 / 0.796 | 0.570 / 0.799 |
| Current-season old-vs-new r (O / D) | 0.997 (0.995 / 0.999) | **0.813** (0.896 / 0.679) |
| Career top 10 | James 36.0, Sloukas 35.5, Llull 34.5, Tavares 33.3, Vesely 33.2, Mirotic 32.8, De Colo 30.8, Calathes 30.6, Teodosic 29.6, Spanoulis 28.1 | James 54.0, Sloukas 52.0, Calathes 51.3, De Colo 45.2, S. Rodriguez 44.3, Llull 41.8, Teodosic 41.5, Campazzo 40.4, Vesely 39.8, Larkin 39.3 |

**Decision: not adopted.** Prior R² rises clearly and the check stays at one miss, but old-vs-new r falls to 0.813,
below the 0.85 floor. The DRAPM correlation drops most, to 0.679. `impact.py` was reverted and the shipped build is
kept.

