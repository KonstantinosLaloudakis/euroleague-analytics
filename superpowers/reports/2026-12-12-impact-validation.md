# Impact ratings: validation (2026-12-12)

Build of `docs/data/impact/` for all 20 seasons (2007-08 to 2026-27) with `build_impact.py --all`, branch
`feat/impact-ratings`. This is the third build. It includes:

- 676180be: ratings are per 100 **team** possessions, and `poss` is team possessions.
- 9c242d4e: one ridge alpha for every season, and rapm = orapm + drapm from the O/D fit.
- Tuning step 2 from this round: a denser RidgeCV alpha grid.

Thresholds 500 / 1,500 / 150 apply to team possessions; 3,180 player-seasons qualify. Season labels follow
`season_label()` (2026 = 2026-27, the current season; the leading team has played 15 regular-season games).

**Outcome:** shipped with one tuning change (the alpha grid, below). The anti-goal check misses one name, Juan Carlos
Navarro (#45, 10.8 wins; #30 has 12.0). That's the same coverage diagnosis as before. 7 of the 8 greats are in the top
30, no top-30 career has fewer than 9,665 team possessions, and rapm = O + D holds on every row. The default CI run
takes 10 s.

## Constants (`index.json` → `constants`)

| Constant | Value |
|---|---|
| Ridge alpha (all seasons and windows) | **3000**: the modal per-season cross-validated pick (ties go to the larger) |
| Per-season CV picks | 2007-08 3000, 2008-09 1500, 2009-10 2000, 2010-11 3000, 2011-12 3000, 2012-13 2000, 2013-14 5000, 2014-15 2000, 2015-16 2000, 2016-17 2000, 2017-18 3000, 2018-19 2000, 2019-20 3000, 2020-21 3000, 2021-22 5000, 2022-23 3000, 2023-24 5000, 2024-25 3000, 2025-26 7500, 2026-27 5000 (3000 × 8, 2000 × 6, 5000 × 4, 1500 × 1, 7500 × 1) |
| Alpha grid | `[0.01, 0.1, 1, 10, 50, 100, 500, 1000, 1500, 2000, 3000, 5000, 7500, 10000]` (tuned, see Tuning log) |
| Replacement level used | **−2.0** per 100 team possessions (`replacement_source: "fallback"`) |
| Replacement level measured | −0.108 (outside [−5, −0.5], so the fallback applies) |
| Points per win | **32.798** (wins per point 0.03049) |
| Points-per-win fit | R² 0.8697, n = 412 team-seasons (regular season, no intercept) |
| Qualifying (team possessions) | season ≥ 500 (current season 197: 15 RS games of 38); 3-season ≥ 1,500; career ≥ 3 qualifying seasons |

Why the measured replacement is above −0.5: every stint row is +1 × five and −1 × five, so adding a constant to every
player's rating does not change any prediction. The overall level of the ratings is set by the shrinkage toward the
box prior, and the prior is nearly flat (prior-model R² 0.013–0.064 per season: `Ridge(alpha=10)` on unscaled
per-minute features, as in the old `calculate_rapm.py`). Bench players land near league average. The site uses the
spec's −2.0 (VORP-style on the per-team-possession scale). About should say it is a fixed assumption.

## Tuning log (this build)

The one-alpha build from 9c242d4e, untuned, picked 5000 as the modal alpha (CV picked 1000 in 3 seasons and 5000 in
17). The anti-goal check got worse, with two misses:
- Diamantidis #31 (11.48 wins vs Printezis 11.56 at #30)
- Navarro #45 (9.9)

The other numbers from that build: within-season team r 0.834, old-vs-new r 0.987, and O + D held on every row. Its
career top 10 was James 21.3, Sloukas 20.4, Mirotic 19.7, Tavares 19.5, Llull 19.5, Vesely 19.1, De Colo 18.5,
Teodosic 17.7, Vezenkov 17.0 and Calathes 16.8. Tuning in the global-constraints order:

| Step | Change | Reason | Effect | Kept |
|---|---|---|---|---|
| 1. Thresholds | Considered: career floor 3 → 8 qualifying seasons | Thresholds never change a player's wins. The only threshold that moves Diamantidis into the top 30 is an 8-season career floor. | It does so by removing Campazzo (7 seasons, #15) from the career list. Fixing one great by hiding another is the failure the anti-goal describes. | no |
| 2. RidgeCV alpha grid | Add 1500, 2000, 3000, 7500, 10000 | Only 1000 and 5000 existed between 500 and the top, so seasons snapped to one of two very different shrinkage levels | CV picks spread over 1500–7500 and the modal alpha becomes 3000. Diamantidis #31 → #26, Navarro #45 (only miss). Within-season team r 0.834 → 0.846; old-vs-new r 0.987 → 0.995; O + D still exact. | **yes** |
| 3. Prior model | Not needed | The check is back at one miss after step 2 | n/a | n/a |

`tests/test_impact.py`, `tests/test_build_impact.py` and `tests/test_calculate_rapm.py` pass with the new grid (27
tests). The full suite results are at the end of the task report.

## Career top 30 (wins added)

| # | Player | Code | Wins | RAPM | Qual. seasons | Seasons | Poss |
|---|---|---|---|---|---|---|---|
| 1 | TAVARES, WALTER | 005791 | 23.1 | +3.85 | 10 | 2017-18–2026-27 | 12,976 |
| 2 | JAMES, MIKE | 005985 | 22.5 | +2.08 | 12 | 2014-15–2026-27 | 18,082 |
| 3 | MIROTIC, NIKOLA | 000796 | 22.0 | +3.58 | 11 | 2008-09–2026-27 | 12,953 |
| 4 | SLOUKAS, KOSTAS | 001926 | 22.0 | +2.02 | 14 | 2009-10–2026-27 | 17,941 |
| 5 | LLULL, SERGIO | TGB | 21.1 | +1.92 | 17 | 2007-08–2026-27 | 17,693 |
| 6 | VESELY, JAN | 000925 | 21.1 | +2.22 | 15 | 2008-09–2025-26 | 16,373 |
| 7 | TEODOSIC, MILOS | JDR | 19.8 | +3.02 | 11 | 2007-08–2024-25 | 12,939 |
| 8 | DE COLO, NANDO | 002100 | 19.6 | +2.32 | 13 | 2010-11–2025-26 | 14,908 |
| 9 | CALATHES, NICK | 001932 | 18.4 | +1.48 | 12 | 2009-10–2025-26 | 17,365 |
| 10 | VEZENKOV, SASHA | 003469 | 18.4 | +2.85 | 9 | 2015-16–2026-27 | 12,439 |
| 11 | CAMPAZZO, FACUNDO | 005928 | 17.4 | +3.40 | 7 | 2014-15–2026-27 | 10,526 |
| 12 | LARKIN, SHANE | 007200 | 17.1 | +2.32 | 10 | 2016-17–2026-27 | 12,968 |
| 13 | FERNANDEZ, RUDY | BMT | 17.1 | +2.59 | 12 | 2011-12–2023-24 | 12,187 |
| 14 | HINES, KYLE | 002812 | 16.9 | +1.72 | 13 | 2010-11–2023-24 | 14,960 |
| 15 | RODRIGUEZ, SERGIO | CVM | 16.7 | +1.97 | 13 | 2010-11–2023-24 | 13,837 |
| 16 | SPANOULIS, VASSILIS | JUO | 16.3 | +1.63 | 14 | 2007-08–2020-21 | 14,693 |
| 17 | PAPANIKOLAOU, KOSTAS | 001255 | 15.8 | +1.18 | 14 | 2009-10–2026-27 | 16,296 |
| 18 | GUDURIC, MARKO | 004004 | 15.4 | +2.25 | 11 | 2015-16–2026-27 | 11,873 |
| 19 | MICIC, VASILIJE | 002580 | 15.0 | +1.82 | 9 | 2014-15–2026-27 | 12,882 |
| 20 | KALINIC, NIKOLA | 004866 | 14.8 | +1.05 | 12 | 2014-15–2025-26 | 15,841 |
| 21 | WALKUP, THOMAS | 008855 | 14.7 | +2.31 | 9 | 2018-19–2026-27 | 11,156 |
| 22 | MELLI, NICOLO | 002849 | 14.6 | +1.23 | 12 | 2010-11–2026-27 | 14,805 |
| 23 | WILBEKIN, SCOTTIE | 006661 | 14.3 | +2.15 | 9 | 2015-16–2026-27 | 11,320 |
| 24 | SHENGELIA, TORNIKE | 001133 | 14.0 | +1.26 | 12 | 2011-12–2026-27 | 14,107 |
| 25 | CLYBURN, WILL | 004888 | 14.0 | +1.31 | 10 | 2016-17–2026-27 | 13,840 |
| 26 | DIAMANTIDIS, DIMITRIS | JKO | 13.3 | +2.53 | 8 | 2007-08–2015-16 | 9,665 |
| 27 | TOMIC, ANTE | 002507 | 13.2 | +2.46 | 9 | 2009-10–2019-20 | 9,701 |
| 28 | SINGLETON, CHRIS | 006614 | 12.9 | +2.23 | 7 | 2015-16–2022-23 | 10,031 |
| 29 | DUNSTON, BRYANT | 003048 | 12.9 | +1.11 | 11 | 2013-14–2026-27 | 13,618 |
| 30 | BEAUBOIS, RODRIGUE | 006590 | 12.0 | +1.41 | 9 | 2015-16–2025-26 | 11,572 |

## Best single seasons top 20 (wins added)

| # | Player | Season | Team | RAPM | O | D | Poss | Wins |
|---|---|---|---|---|---|---|---|---|
| 1 | FRANCISCO, SYLVAIN | 2025-26 | ZAL | +6.00 | +4.47 | +1.53 | 2,084 | 5.1 |
| 2 | DELANEY, MALCOLM | 2015-16 | TIV | +6.05 | +3.58 | +2.47 | 1,754 | 4.3 |
| 3 | VEZENKOV, SASHA | 2024-25 | OLY | +4.76 | +4.90 | −0.14 | 2,046 | 4.2 |
| 4 | NUNN, KENDRICK | 2024-25 | PAN | +4.00 | +3.87 | +0.12 | 2,091 | 3.8 |
| 5 | TAVARES, WALTER | 2020-21 | MAD | +5.82 | +2.19 | +3.63 | 1,584 | 3.8 |
| 6 | VEZENKOV, SASHA | 2022-23 | OLY | +4.11 | +3.38 | +0.73 | 2,000 | 3.7 |
| 7 | CAMPAZZO, FACUNDO | 2023-24 | MAD | +5.26 | +3.40 | +1.85 | 1,684 | 3.7 |
| 8 | LARKIN, SHANE | 2021-22 | IST | +3.77 | +2.60 | +1.17 | 2,070 | 3.6 |
| 9 | BRYANT, ELIJAH | 2025-26 | HTA | +4.07 | +2.86 | +1.21 | 1,937 | 3.6 |
| 10 | TAVARES, WALTER | 2022-23 | MAD | +4.56 | +3.24 | +1.32 | 1,752 | 3.5 |
| 11 | FERNANDEZ, RUDY | 2013-14 | MAD | +6.10 | +3.70 | +2.39 | 1,381 | 3.4 |
| 12 | SIMON, KRUNOSLAV | 2018-19 | IST | +5.21 | +3.17 | +2.03 | 1,535 | 3.4 |
| 13 | HORTON TUCKER, TALEN | 2025-26 | ULK | +4.35 | +0.60 | +3.74 | 1,739 | 3.4 |
| 14 | MICIC, VASILIJE | 2021-22 | IST | +4.47 | +3.51 | +0.96 | 1,690 | 3.3 |
| 15 | CALATHES, NICK | 2020-21 | BAR | +4.17 | +2.67 | +1.50 | 1,771 | 3.3 |
| 16 | CAMPAZZO, FACUNDO | 2025-26 | MAD | +3.89 | +1.85 | +2.05 | 1,842 | 3.3 |
| 17 | TAVARES, WALTER | 2024-25 | MAD | +4.84 | +2.25 | +2.60 | 1,581 | 3.3 |
| 18 | DIALLO, ALPHA | 2025-26 | MCO | +3.22 | +2.04 | +1.19 | 2,036 | 3.2 |
| 19 | JANTUNEN, MIKAEL | 2024-25 | PRS | +4.17 | +0.54 | +3.63 | 1,721 | 3.2 |
| 20 | EVANS, KEENAN | 2023-24 | ZAL | +4.56 | +3.50 | +1.06 | 1,594 | 3.2 |

## Best 3-season peaks top 10 (3-season RAPM, one per player)

| # | Player | Window | RAPM3 | O | D | Poss | Wins (window) |
|---|---|---|---|---|---|---|---|
| 1 | TAVARES, WALTER | 2020-21–2022-23 | +8.64 | +3.81 | +4.84 | 4,736 | 9.4 |
| 2 | FRIDZON, VITALY | 2012-13–2014-15 | +7.72 | +5.16 | +2.56 | 2,655 | 4.9 |
| 3 | SISKAUSKAS, RAMUNAS | 2007-08–2009-10 | +7.71 | +5.18 | +2.53 | 2,753 | 5.1 |
| 4 | FRANCISCO, SYLVAIN | 2024-25–2026-27 | +7.45 | +4.72 | +2.73 | 4,119 | 8.0 |
| 5 | FERNANDEZ, RUDY | 2012-13–2014-15 | +7.43 | +4.08 | +3.35 | 3,854 | 7.8 |
| 6 | SIMON, KRUNOSLAV | 2018-19–2020-21 | +7.20 | +4.78 | +2.43 | 4,165 | 7.7 |
| 7 | TEODOSIC, MILOS | 2014-15–2016-17 | +7.16 | +6.53 | +0.63 | 4,080 | 8.0 |
| 8 | CAMPAZZO, FACUNDO | 2021-22–2023-24 | +7.15 | +4.57 | +2.58 | 2,140 | 4.5 |
| 9 | TOMIC, ANTE | 2012-13–2014-15 | +6.97 | +3.86 | +3.11 | 3,361 | 6.0 |
| 10 | MIROTIC, NIKOLA | 2020-21–2022-23 | +6.64 | +4.91 | +1.74 | 4,243 | 7.8 |

## Anti-goal check

The two NAVARRO name matches are Juan Carlos Navarro (ADI) and David Navarro (003298, one season); ADI is the one ranked.

| Player | Code matched | Career rank | Wins | Poss | In top 30 |
|---|---|---|---|---|---|
| SPANOULIS, VASSILIS | JUO | 16 | 16.3 | 14,693 | yes |
| DIAMANTIDIS, DIMITRIS | JKO | 26 | 13.3 | 9,665 | yes |
| NAVARRO, JUAN CARLOS | ADI (2 name matches; highest wins kept) | 45 | 10.8 | 7,807 | NO |
| LLULL, SERGIO | TGB | 5 | 21.1 | 17,693 | yes |
| JAMES, MIKE | 005985 | 2 | 22.5 | 18,082 | yes |
| DE COLO, NANDO | 002100 | 8 | 19.6 | 14,908 | yes |
| SLOUKAS, KOSTAS | 001926 | 4 | 22.0 | 17,941 | yes |
| VESELY, JAN | 000925 | 6 | 21.1 | 16,373 | yes |

Career top 30 under 3,000 possessions: 0 (min career poss in top 30: 9,665).

Greats missing from top 30: NAVARRO, JUAN CARLOS.


Season-best top 20 possessions: min 1,381, median 1,753.

Best-seasons top 20 by season: 2013-14 1, 2015-16 1, 2018-19 1, 2020-21 2, 2021-22 2, 2022-23 2, 2023-24 2, 2024-25 4,
2025-26 5 (17 of 20 from 2020-21 or later).

That skew comes from season length, not the ratings. The spread of single-season ratings among qualifiers is flat
across eras (std 1.22–1.74 per season). Playing time is not. The median possessions of each season's 40
heaviest-used players went from about 850 (2008-09 to 2011-12, short Top 16 formats) to 1,160–1,190 (2012-13 to
2015-16), about 1,400–1,500 (2016-17 to 2021-22) and 1,600–1,770 (2022-23 to 2025-26, 34–38 RS games plus
playoffs). Wins added counts volume by design, so recent long seasons dominate the single-season list. For the same
reason, careers from the short-season era (Navarro, Diamantidis, Spanoulis) rank lower than their ratings alone
would put them. The site's text should say so. The top 20 all have more than 1,380 team possessions (median 1,753),
so small samples are not the issue.

### Navarro: diagnosis

- **Coverage.** Our data starts in 2007-08, the season Navarro spent in the NBA. His Euroleague seasons from 1997-98
  to 2006-07, including his peak, are not in the data. We have 10 seasons, ages 28–37 (9 qualify).
- **Playing time and era.** He averaged 781 team possessions a season, in the short-season years. His rating is good
  (career +2.51 possession-weighted; +4.72 in 2008-09), but his total is 10.8 against 12.0 for #30.
- **Thresholds can't fix it.** Thresholds never change wins, and every player above him has ≥ 7 qualifying seasons.

## O + D identity

Every row has rapm = orapm + drapm within 2-decimal rounding. Single-season rows: 6,245, none off by more than 0.011,
largest difference 0.010. The 3-season rows (rapm3 = orapm3 + drapm3) are also all exact.

## Team check (regular season)

Team-seasons: 412. Correlation of Σ wins added (players split by minutes share, all phases) vs RS (wins − games/2): **0.659**.

Per season: 2007-08 0.88, 2008-09 0.87, 2009-10 0.91, 2010-11 0.85, 2011-12 0.92, 2012-13 0.90, 2013-14 0.91, 2014-15 0.92, 2015-16 0.84, 2016-17 0.95, 2017-18 0.91, 2018-19 0.96, 2019-20 0.94, 2020-21 0.92, 2021-22 0.79, 2022-23 0.89, 2023-24 0.93, 2024-25 0.94, 2025-26 0.91, 2026-27 0.85.

Within-season correlation (both sides minus their season mean): **0.846**.

The pooled value is lower than every single season (0.79–0.96) because Σ wins added includes the replacement credit,
5 × 2.0 × team possessions / 100 / 32.8. That credit grows with season length (see above) while RS wins − games/2
does not. Players who moved teams are split by their share of minutes.

## Current season: new vs old RAPM

Old: `rapm_ratings_R16.json` (239 players); matched by name: 239.
Correlation RAPM old vs new: **0.995** (ORAPM 0.995, DRAPM 0.996).

Biggest risers:

| Player | Team | Old | New | Δ | Poss (new) |
|---|---|---|---|---|---|
| VEZENKOV, SASHA | OLY | +2.34 | +3.90 | +1.56 | 643 |
| HIFI, NADIR | PRS | +2.42 | +3.80 | +1.38 | 594 |
| MALEDON, THEO | MAD | +2.33 | +3.61 | +1.28 | 540 |
| SHORTS, TJ | PAM | +2.10 | +3.37 | +1.27 | 564 |
| FOURNIER, EVAN | OLY | +1.90 | +3.06 | +1.16 | 590 |

Biggest fallers:

| Player | Team | Old | New | Δ | Poss (new) |
|---|---|---|---|---|---|
| STEWART, DJ | BAS | −1.61 | −3.00 | −1.39 | 698 |
| MASSA, BODIAN | ASV | −1.84 | −3.11 | −1.27 | 452 |
| FARIED, KENNETH | BAS | −1.37 | −2.40 | −1.03 | 445 |
| GACH, BOTH | ASV | −1.35 | −2.38 | −1.03 | 626 |
| LEAF, TJ | TEL | −1.37 | −2.39 | −1.02 | 232 |

The scales differ (the old file comes from the previous `calculate_rapm.py`, on its own possession scale, at R16), so
the correlation is what matters. The biggest moves (|Δ| up to 1.6) are mostly the scale change at the extremes.

## File sizes and wall times

Sizes in KiB, gzip -9.

| File | Raw (KiB) | gzip -9 (KiB) |
|---|---|---|
| `docs/data/impact/index.json` | 54.4 | 9.5 |
| `docs/data/impact/players.json` | 862.4 | 149.0 |
| Largest season file `docs/data/impact/2014.json` | 91.9 | 18.6 |

No season file comes close to 150 KiB gzip, so rows stay row-major (Step 4 not needed). `players.json` is loaded
lazily on the Careers page only.

| Run | Wall time |
|---|---|
| `build_impact.py --all` (20 CV fits, then 20 single-season + 19 window fits at alpha 3000) | 3 min 57 s |
| `build_impact.py` (default: current season + its window + index, alpha read from `index.json`) | 10 s (target < 2 min) |

The default run rewrote nothing after `--all`, and the `--all` output matches the step-2 scratch run byte for byte.

## Superseded

### Build 2 (per-team possessions, per-season alphas): "Rating spread follows the CV alpha"

**Superseded by 9c242d4e and this build.** In build 2 each season used its own CV alpha (1000 or 5000). Ratings in
the alpha-1000 seasons had about 2.7× the spread, and when the overall and O/D fits picked different alphas, overall
≠ O + D (7 seasons). Build 2 constants and results, for the record:
- Replacement measured −0.165, Navarro #35 (12.6), team r 0.656 pooled / 0.795 within season, old-vs-new r 0.987.
- Career top 10: Llull 25.1, Teodosic 23.4, Sloukas 22.4, Vesely 22.1, James 21.8, Mirotic 21.4, Fernandez 21.3,
  Tavares 21.0, Hines 19.5, De Colo 18.9.
- An informational denser-grid run there (per-season alphas) balanced the seasons but worsened the O + D mismatch.
  The one-alpha method removes that mismatch.

### Build 1 tuning log (superseded: run on the old units, before 676180be)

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

#### Follow-up (old units): standardized prior features (prior-model step, requested after the first report)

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

