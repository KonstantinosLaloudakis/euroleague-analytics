# Impact ratings: validation (2026-12-12)

Build of `docs/data/impact/` for all 20 seasons (2007-08 to 2026-27) with `build_impact.py --all`, branch
`feat/impact-ratings`. Season labels below follow `season_label()` (2026 = 2026-27, the current season; the leading team has played
15 regular-season games). Ratings are points per 100 possessions; wins added uses the constants below.

**Outcome:** shipped with no tuning. The anti-goal check fails on one name: Juan Carlos Navarro is #43 in career wins
added (17.6), 2.9 wins short of #30. Neither allowed tuning step fixes it (see Tuning log); the diagnosis is data
coverage, not the model. Every other check passes: 7 of the 8 greats are in the top 30, no top-30 career has fewer
than 19,000 possessions, and the default CI run takes 13 s.

## Constants (`index.json` → `constants`)

| Constant | Value |
|---|---|
| Replacement level used | **−2.0** per 100 (`replacement_source: "fallback"`) |
| Replacement level measured | +0.002 (outside [−5, −0.5], so the fallback applies) |
| Points per win | **32.798** (wins per point 0.03049) |
| Points-per-win fit | R² 0.8697, n = 412 team-seasons (regular season, no intercept) |
| Qualifying | season ≥ 500 poss (current season 197: 15 RS games of 38); 3-season ≥ 1,500; career ≥ 3 qualifying seasons |

Why the measured replacement is ≈ 0: every stint row is +1 × five and −1 × five, so adding a constant to every
player's rating does not change any prediction. The overall level of the ratings is therefore set only by the ridge
shrinkage toward the box prior, and the prior is nearly flat (prior-model R² 0.01–0.06 per season: `Ridge(alpha=10)`
on unscaled per-minute features shrinks its coefficients almost to zero, as in the old `calculate_rapm.py`). Bench
players and regulars both land near 0 on average, so the bench mean cannot measure replacement level. The spec's
fallback (−2.0) is what the site uses; About should say the replacement level is a fixed assumption.

Pass-2 RidgeCV picked alpha 5000 (the top of the grid) in 18 of 20 seasons and 1000 in 2008-09 and 2011-12.

## Career top 30 (wins added)

| # | Player | Code | Wins | RAPM | Qual. seasons | Seasons | Poss |
|---|---|---|---|---|---|---|---|
| 1 | JAMES, MIKE | 005985 | 36.0 | +1.26 | 13 | 2014-15–2026-27 | 36,162 |
| 2 | SLOUKAS, KOSTAS | 001926 | 35.5 | +1.24 | 16 | 2009-10–2026-27 | 35,882 |
| 3 | LLULL, SERGIO | TGB | 34.5 | +1.20 | 18 | 2007-08–2026-27 | 35,388 |
| 4 | TAVARES, WALTER | 005791 | 33.3 | +2.21 | 10 | 2017-18–2026-27 | 25,949 |
| 5 | VESELY, JAN | 000925 | 33.2 | +1.32 | 15 | 2008-09–2025-26 | 32,745 |
| 6 | MIROTIC, NIKOLA | 000796 | 32.8 | +2.16 | 12 | 2008-09–2026-27 | 25,905 |
| 7 | DE COLO, NANDO | 002100 | 30.8 | +1.39 | 13 | 2010-11–2025-26 | 29,809 |
| 8 | CALATHES, NICK | 001932 | 30.6 | +0.88 | 14 | 2009-10–2025-26 | 34,731 |
| 9 | TEODOSIC, MILOS | JDR | 29.6 | +1.74 | 13 | 2007-08–2024-25 | 25,878 |
| 10 | SPANOULIS, VASSILIS | JUO | 28.1 | +1.14 | 14 | 2007-08–2020-21 | 29,384 |
| 11 | HINES, KYLE | 002812 | 28.1 | +1.08 | 14 | 2010-11–2023-24 | 29,922 |
| 12 | VEZENKOV, SASHA | 003469 | 27.7 | +1.66 | 11 | 2015-16–2026-27 | 24,882 |
| 13 | RODRIGUEZ, SERGIO | CVM | 27.5 | +1.26 | 13 | 2010-11–2023-24 | 27,670 |
| 14 | LARKIN, SHANE | 007200 | 26.7 | +1.38 | 10 | 2016-17–2026-27 | 25,933 |
| 15 | PAPANIKOLAOU, KOSTAS | 001255 | 26.6 | +0.68 | 15 | 2009-10–2026-27 | 32,590 |
| 16 | FERNANDEZ, RUDY | BMT | 26.2 | +1.52 | 13 | 2011-12–2023-24 | 24,374 |
| 17 | KALINIC, NIKOLA | 004866 | 25.9 | +0.67 | 12 | 2014-15–2025-26 | 31,683 |
| 18 | CAMPAZZO, FACUNDO | 005928 | 25.5 | +1.98 | 9 | 2014-15–2026-27 | 21,052 |
| 19 | MELLI, NICOLO | 002849 | 25.0 | +0.77 | 13 | 2010-11–2026-27 | 29,608 |
| 20 | GUDURIC, MARKO | 004004 | 24.2 | +1.35 | 11 | 2015-16–2026-27 | 23,748 |
| 21 | MICIC, VASILIJE | 002580 | 24.2 | +1.08 | 9 | 2014-15–2026-27 | 25,762 |
| 22 | SHENGELIA, TORNIKE | 001133 | 23.8 | +0.76 | 14 | 2011-12–2026-27 | 28,213 |
| 23 | CLYBURN, WILL | 004888 | 23.6 | +0.79 | 10 | 2016-17–2026-27 | 27,682 |
| 24 | WALKUP, THOMAS | 008855 | 23.1 | +1.39 | 9 | 2018-19–2026-27 | 22,313 |
| 25 | WILBEKIN, SCOTTIE | 006661 | 22.9 | +1.31 | 9 | 2015-16–2026-27 | 22,640 |
| 26 | DIAMANTIDIS, DIMITRIS | JKO | 22.7 | +1.85 | 9 | 2007-08–2015-16 | 19,332 |
| 27 | DUNSTON, BRYANT | 003048 | 22.4 | +0.70 | 13 | 2013-14–2026-27 | 27,235 |
| 28 | PRINTEZIS, GEORGIOS | AMM | 21.5 | +0.71 | 15 | 2007-08–2021-22 | 26,052 |
| 29 | HACKETT, DANIEL | 001844 | 20.8 | +0.46 | 15 | 2012-13–2026-27 | 27,720 |
| 30 | JANKUNAS, PAULIUS | BWI | 20.5 | +0.88 | 15 | 2007-08–2021-22 | 23,356 |

## Best single seasons top 20 (wins added)

| # | Player | Season | Team | RAPM | O | D | Poss | Wins |
|---|---|---|---|---|---|---|---|---|
| 1 | FRANCISCO, SYLVAIN | 2025-26 | ZAL | +3.54 | +2.60 | +0.94 | 4,167 | 7.0 |
| 2 | DELANEY, MALCOLM | 2015-16 | TIV | +3.59 | +2.13 | +1.46 | 3,507 | 6.0 |
| 3 | VEZENKOV, SASHA | 2024-25 | OLY | +2.75 | +2.78 | −0.04 | 4,093 | 5.9 |
| 4 | NUNN, KENDRICK | 2024-25 | PAN | +2.35 | +2.22 | +0.13 | 4,182 | 5.5 |
| 5 | LARKIN, SHANE | 2021-22 | IST | +2.29 | +1.50 | +0.78 | 4,139 | 5.4 |
| 6 | TAVARES, WALTER | 2020-21 | MAD | +3.42 | +1.30 | +2.12 | 3,168 | 5.2 |
| 7 | BRYANT, ELIJAH | 2025-26 | HTA | +2.43 | +1.70 | +0.73 | 3,873 | 5.2 |
| 8 | VEZENKOV, SASHA | 2022-23 | OLY | +2.25 | +1.90 | +0.36 | 4,000 | 5.2 |
| 9 | CAMPAZZO, FACUNDO | 2023-24 | MAD | +2.96 | +1.90 | +1.07 | 3,368 | 5.1 |
| 10 | DIALLO, ALPHA | 2025-26 | MCO | +1.98 | +1.23 | +0.74 | 4,072 | 4.9 |
| 11 | HORTON TUCKER, TALEN | 2025-26 | ULK | +2.62 | +0.47 | +2.15 | 3,478 | 4.9 |
| 12 | TAVARES, WALTER | 2022-23 | MAD | +2.56 | +1.86 | +0.69 | 3,505 | 4.9 |
| 13 | CAMPAZZO, FACUNDO | 2025-26 | MAD | +2.33 | +1.11 | +1.22 | 3,683 | 4.9 |
| 14 | MICIC, VASILIJE | 2021-22 | IST | +2.67 | +2.01 | +0.65 | 3,379 | 4.8 |
| 15 | CALATHES, NICK | 2020-21 | BAR | +2.41 | +1.58 | +0.83 | 3,541 | 4.8 |
| 16 | JAMES, MIKE | 2023-24 | MCO | +1.92 | +1.05 | +0.86 | 3,984 | 4.8 |
| 17 | JAMES, MIKE | 2021-22 | MCO | +1.77 | +1.88 | −0.12 | 4,120 | 4.7 |
| 18 | JANTUNEN, MIKAEL | 2024-25 | PRS | +2.48 | +0.38 | +2.09 | 3,442 | 4.7 |
| 19 | TAVARES, WALTER | 2024-25 | MAD | +2.84 | +1.32 | +1.51 | 3,161 | 4.7 |
| 20 | SIMON, KRUNOSLAV | 2018-19 | IST | +2.94 | +1.78 | +1.16 | 3,069 | 4.6 |

## Best 3-season peaks top 10 (3-season RAPM, one per player)

| # | Player | Window | RAPM3 | O | D | Poss | Wins (window) |
|---|---|---|---|---|---|---|---|
| 1 | TAVARES, WALTER | 2020-21–2022-23 | +4.86 | +2.17 | +2.69 | 9,473 | 13.3 |
| 2 | SISKAUSKAS, RAMUNAS | 2007-08–2009-10 | +4.33 | +2.89 | +1.43 | 5,506 | 8.4 |
| 3 | FRIDZON, VITALY | 2012-13–2014-15 | +4.31 | +2.92 | +1.39 | 5,310 | 7.1 |
| 4 | FRANCISCO, SYLVAIN | 2024-25–2026-27 | +4.26 | +2.69 | +1.58 | 8,237 | 11.6 |
| 5 | CAMPAZZO, FACUNDO | 2021-22–2023-24 | +4.14 | +2.61 | +1.53 | 4,281 | 6.2 |
| 6 | FERNANDEZ, RUDY | 2012-13–2014-15 | +4.08 | +2.26 | +1.83 | 7,708 | 11.0 |
| 7 | TEODOSIC, MILOS | 2014-15–2016-17 | +4.01 | +3.61 | +0.40 | 8,161 | 11.3 |
| 8 | SIMON, KRUNOSLAV | 2018-19–2020-21 | +3.97 | +2.62 | +1.35 | 8,330 | 10.9 |
| 9 | TOMIC, ANTE | 2012-13–2014-15 | +3.85 | +2.18 | +1.67 | 6,722 | 8.7 |
| 10 | ANDERSEN, DAVID | 2007-08–2008-09 | +3.77 | +2.58 | +1.19 | 3,468 | 5.2 |

## Anti-goal check

The two NAVARRO name matches are Juan Carlos Navarro (ADI) and David Navarro (003298, one season, 106 poss); ADI is the one ranked.

| Player | Code matched | Career rank | Wins | Poss | In top 30 |
|---|---|---|---|---|---|
| SPANOULIS, VASSILIS | JUO | 10 | 28.1 | 29,384 | yes |
| DIAMANTIDIS, DIMITRIS | JKO | 26 | 22.7 | 19,332 | yes |
| NAVARRO, JUAN CARLOS | ADI (2 name matches; highest wins kept) | 43 | 17.6 | 15,611 | NO |
| LLULL, SERGIO | TGB | 3 | 34.5 | 35,388 | yes |
| JAMES, MIKE | 005985 | 1 | 36.0 | 36,162 | yes |
| DE COLO, NANDO | 002100 | 7 | 30.8 | 29,809 | yes |
| SLOUKAS, KOSTAS | 001926 | 2 | 35.5 | 35,882 | yes |
| VESELY, JAN | 000925 | 5 | 33.2 | 32,745 | yes |

Career top 30 under 3,000 possessions: 0 (min career poss in top 30: 19,332).

Greats missing from top 30: NAVARRO, JUAN CARLOS.


Season-best top 20 possessions: min 3,069, median 3,612.

The season-best list is not dominated by small samples: the top 20 all have more than 3,000 possessions (median 3,612).

### Navarro: diagnosis

- **Coverage.** Our data starts in 2007-08, the season Navarro spent in the NBA. His Euroleague seasons from 1997-98
  to 2006-07, including his peak, are not in the data. We have 10 seasons, ages 28–37.
- **Playing time.** In those seasons he averaged 1,561 on-court possessions (Barcelona's deep rotation, injuries late
  in his career). The top 30's median is 2,171 per qualifying season. The one top-30 player with as few per season
  (Llull, 1,557) has 18 qualifying seasons. Wins added is (rating + 2.0) × poss / 100 / 32.8, so even with a positive
  rating (+3.76 in 2008-09, career +1.71 possession-weighted) his total stops at 17.6.
- **Not a model artefact.** His single-season rating is positive in 9 of 10 seasons and above +0.9 in 7, and his peak
  3-season rating is +3.46 (2007-08 to 2009-10, which actually covers only 2008-09 and 2009-10). The miss comes from
  counting playing time in a window that leaves out his prime.

## Tuning log

Each step was tested on its own with a full `--all` into a scratch directory, starting from the shipped baseline.
None was adopted, and `impact.py` / `build_impact.py` are unchanged (the follow-up below included).

| Step | Change tried | Reason | Effect | Kept |
|---|---|---|---|---|
| 1. Thresholds | None feasible (analysed, not run) | Thresholds change who qualifies but never a player's wins, and all 42 players above Navarro have ≥ 7 qualifying seasons. Getting him to #30 would need a career floor of 10 seasons. That floor would drop 11 players, including Diamantidis (9 seasons, a named great), and still leave Navarro at #31. | n/a | no |
| 2. RidgeCV alpha grid | Add 10000, 20000, 50000 to the grid | CV picked the grid ceiling (5000) in 18/20 seasons | 10000 picked in 4 seasons; replacement measured 0.019 (still the fallback); Navarro #42 (17.6); top 30 nearly the same; team r 0.541; old-vs-new r 0.997 | no (negligible, check still fails) |
| 3. Prior model | Prior ridge alpha 10 → 0.1 | Prior R² 0.01–0.06 (coefficients over-shrunk) | Prior R² 0.07–0.26; replacement measured −0.377 (still the fallback); ratings spread out (Sloukas 52.6, James 51.4 wins); Navarro **falls to #56** (18.6); Heurtel, Baldwin, Satoransky enter the top 30; old-vs-new r drops to 0.860 | no (check gets worse, and the current-season RAPM breaks from the old one) |

Per the spec, tuning stops after the prior-model step and the baseline ships with this diagnosis.

### Follow-up: standardized prior features (prior-model step, requested after the first report)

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

## Team check (regular season)

Team-seasons: 412. Correlation of Σ wins added (players split by minutes share, all phases) vs RS (wins − games/2): **0.554**.

Per season: 2007-08 0.87, 2008-09 0.87, 2009-10 0.89, 2010-11 0.84, 2011-12 0.91, 2012-13 0.91, 2013-14 0.90, 2014-15 0.92, 2015-16 0.83, 2016-17 0.95, 2017-18 0.92, 2018-19 0.96, 2019-20 0.93, 2020-21 0.91, 2021-22 0.71, 2022-23 0.91, 2023-24 0.92, 2024-25 0.93, 2025-26 0.91, 2026-27 0.76.

Within-season correlation (both sides minus their season mean): **0.796**.

The pooled 0.554 is lower than every single season (0.71–0.96) because Σ wins added includes the replacement credit,
5 × 2.0 × team possessions / 100 / 32.8. That credit varies between seasons with the number of games (a 16-team
round robin, Top 16 seasons, 18–20-team leagues, playoffs, the current partial season) while RS wins − games/2 does
not. Within a season the check is strong. Players who moved teams are split by their share of minutes.

## Current season: new vs old RAPM

Old: `rapm_ratings_R16.json` (239 players); matched by name: 239.
Correlation RAPM old vs new: **0.997** (ORAPM 0.995, DRAPM 0.999).

Biggest risers:

| Player | Team | Old | New | Δ | Poss (new) |
|---|---|---|---|---|---|
| ALSTON JR., DERRICK | VIR | +0.15 | +0.62 | +0.47 | 1,227 |
| POWELL, DWIGHT | ULK | +0.06 | +0.23 | +0.17 | 467 |
| GERMAN, EUGENE | HTA | −0.30 | −0.14 | +0.16 | 412 |
| SEDEKERSKIS, TADAS | BAS | +0.14 | +0.29 | +0.15 | 586 |
| GIBSON, UMOJA | BAR | +0.75 | +0.86 | +0.11 | 499 |

Biggest fallers:

| Player | Team | Old | New | Δ | Poss (new) |
|---|---|---|---|---|---|
| JEFFRIES, DAQUAN | BES | −0.11 | −0.32 | −0.21 | 401 |
| DIOP, OUSMANE | MIL | +0.90 | +0.72 | −0.18 | 423 |
| PROCIDA, GABRIELE | MAD | +1.10 | +0.93 | −0.17 | 636 |
| MUSA, DZANAN | DUB | +0.15 | +0.00 | −0.15 | 610 |
| MOORE, WENDELL | VIR | +0.29 | +0.15 | −0.14 | 1,290 |

The two methods agree almost exactly (most |Δ| < 0.2). The small differences come from the new source of stints
(on/off) and box features (official `player_games`).

## File sizes and wall times

| File | Raw | Gzip |
|---|---|---|
| `docs/data/impact/index.json` | 55 KB | 9 KB |
| `docs/data/impact/players.json` | 873 KB | 149 KB |
| Largest season file `docs/data/impact/2014.json` | 92 KB | 18 KB |

No season file comes close to 150 KB gzip, so rows stay row-major (Step 4 not needed). `players.json` is loaded
lazily on the Careers page only.

| Run | Wall time |
|---|---|
| `build_impact.py --all` (20 single-season fits + 19 window fits) | 3 min 57 s |
| `build_impact.py` (default: current season + its window + index) | 13 s (target < 2 min) |

The default run rewrote nothing after `--all`: the fits are deterministic and the two paths agree.
