# Lineup repairs: validation (2026-12-13)

Rebuild of every season's lineups, On/Off and impact ratings on branch `feat/lineup-repairs` (code at `f56a6845`):

- **Task 1** (`3aa77f4..5880a0d`, `lineup_rebuild.py`): the feed writes many substitution rows late, with their true
  clock stamp. The walk now places a same-period late IN/OUT run at its own stamp, under three checks (not a
  misclocked stretch, not straight after a full-length End of Period, OUT players on court and IN players off at the
  target). The build summary counts these as `late_subs_placed`. The spec's "infer from events" repair was dropped.
- **Task 2** (`f7ce59d`): every stint is kept with raw possessions (no `poss >= 1` filter, no floor at 1).
  `impact.fit_rapm` and `calculate_lineups` skip non-positive possessions where they form a rate.
- **Task 3 fix round 1** (`c89da607`, `f56a6845`, `lineup_utils.extract_stints_detailed`): a stint starts at the
  score before its first row (a row's points go to the stint whose lineup is on that row; a game that opens with a
  basket keeps those points), and the forward-filled score is a running maximum (a row with a stale, lower score
  no longer takes points back). The clock was already right and is unchanged. See "Fix round 1" below.

Commands: `build_lineups.py --all`, `calculate_lineups.py`, `build_onoff.py`, `build_impact.py --all` (all exit 0;
`build_impact.py --all` 116 s).

**Outcome:** 120 more games are valid all game (4,971 → 5,091 of 5,197 rebuilt), and none is lost. Lineup game
time goes from 94.9% to 98.1%, and points inside stints from 94.3% to 98.7% of box-score points. In every game valid
all game, the stints now add up to the play-by-play final score (before the fix round: 509 games fell short). The
impact constants don't move (alpha 3000, replacement −2.0, points per win 32.8, R² 0.87). The career top 20 keeps the
same 20 names; the largest career move is +2.13 wins (De Colo, #8 → #6), the largest single-season move is +1.70
RAPM (Wilbekin 2018-19).

## How "before" was measured

- **Lineup tables** (validity, game time, points, possessions): `main`'s `lineup_rebuild.py` and `lineup_utils.py`
  (`git show main:…` into a scratch folder) run in memory on the same local inputs as the rebuild
  (`data_cache/pbp_{S}.csv`, `data_cache/player_games_{S}.csv`, `games_{S}.csv`), against the branch's code on the same
  inputs. The rows go through a CSV round trip and `order_lineup_cols` + `extract_stints_detailed`, as `build_onoff.py`
  does. Nothing was written into the repo from `main`'s code. The branch's in-memory numbers match the
  `build_lineups.py --all` log line for line.
- **Impact** (constants, top 20, movers, current-season top 10): the committed `docs/data/impact/` at `f7ce59d6`
  (unchanged from `main`, built 2026-12-12). Those files predate one update of the local box-score cache: the current
  season's leading team then had 15 regular-season games, now 16. That alone moves `points_per_win` (32.798 →
  32.817) and `min_poss_current` (197 → 211). To separate it from the repair, `main`'s full chain (lineups → On/Off →
  `build_impact.py --all`) was also run on today's inputs into the scratch folder ("`main` today" below). Every
  constant except the measured replacement and the per-season CV picks matches the branch there, so the other
  constant changes are not the repair's.

Games: 5,199 box-score games; 1 has no play-by-play and 1 lacks five box-score starters, so 5,197 are rebuilt.

## Per season

"Late runs placed" counts same-period late substitution runs moved to their own stamp. "Gained / lost" are games
that became / stopped being valid all game. "Lineup game time" is Σ stint seconds ÷ Σ game length (40 min plus
5 per overtime). "Stint pts / box pts" is Σ points inside stints ÷ Σ box-score team points. "Possessions" is Σ stint
possessions, both teams (before: stints under 1 possession dropped, the rest floored at 1; after: raw).

| Season | Games | Valid all game before | after | Late runs placed | Games gained | lost | Lineup game time before | after | Stint pts / box pts before | after | Possessions before | after | Stints (after), of which poss ≤ 0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2007-08 | 231 | 222 (96.1%) | 222 (96.1%) | 1 | 0 | 0 | 93.4% | 94.8% | 94.8% | 97.4% | 32,010 | 32,396 | 296 of 7,007 |
| 2008-09 | 188 | 176 (93.6%) | 176 (93.6%) | 3 | 0 | 0 | 91.3% | 93.1% | 93.1% | 95.7% | 25,164 | 25,510 | 298 of 5,917 |
| 2009-10 | 188 | 173 (92.0%) | 175 (93.1%) | 4 | 2 | 0 | 89.0% | 92.0% | 90.8% | 94.8% | 24,486 | 25,147 | 346 of 5,962 |
| 2010-11 | 189 | 175 (92.6%) | 176 (93.1%) | 6 | 1 | 0 | 89.9% | 91.9% | 90.7% | 93.9% | 24,736 | 25,177 | 316 of 6,119 |
| 2011-12 | 188 | 180 (95.7%) | 183 (97.3%) | 58 | 3 | 0 | 94.5% | 97.5% | 92.7% | 98.3% | 25,535 | 26,318 | 338 of 6,236 |
| 2012-13 | 253 | 238 (94.1%) | 247 (97.6%) | 64 | 9 | 0 | 94.1% | 98.3% | 93.2% | 98.8% | 33,761 | 35,216 | 456 of 8,409 |
| 2013-14 | 253 | 244 (96.4%) | 248 (98.0%) | 62 | 4 | 0 | 95.5% | 98.3% | 95.2% | 99.3% | 34,254 | 35,168 | 505 of 8,440 |
| 2014-15 | 251 | 241 (96.0%) | 246 (98.0%) | 49 | 5 | 0 | 95.1% | 97.9% | 93.8% | 98.9% | 34,649 | 35,655 | 460 of 8,547 |
| 2015-16 | 250 | 244 (97.6%) | 247 (98.8%) | 33 | 3 | 0 | 96.8% | 99.2% | 95.9% | 99.2% | 34,774 | 35,579 | 447 of 8,566 |
| 2016-17 | 259 | 254 (98.1%) | 256 (98.8%) | 13 | 2 | 0 | 96.7% | 98.9% | 95.9% | 99.2% | 36,189 | 36,979 | 454 of 8,669 |
| 2017-18 | 260 | 252 (96.9%) | 253 (97.3%) | 6 | 1 | 0 | 96.6% | 98.4% | 95.5% | 98.6% | 35,756 | 36,415 | 487 of 8,848 |
| 2018-19 | 259 | 253 (97.7%) | 255 (98.5%) | 8 | 2 | 0 | 97.4% | 99.4% | 96.4% | 99.6% | 35,996 | 36,725 | 534 of 9,055 |
| 2019-20 | 252 | 245 (97.2%) | 251 (99.6%) | 13 | 6 | 0 | 96.6% | 99.8% | 95.5% | 99.9% | 35,131 | 36,307 | 474 of 8,895 |
| 2020-21 | 328 | 321 (97.9%) | 325 (99.1%) | 19 | 4 | 0 | 96.6% | 99.2% | 96.0% | 99.5% | 45,215 | 46,347 | 639 of 11,217 |
| 2021-22 | 299 | 291 (97.3%) | 299 (100.0%) | 13 | 8 | 0 | 96.7% | 99.8% | 95.6% | 100.0% | 40,498 | 41,783 | 567 of 10,361 |
| 2022-23 | 328 | 313 (95.4%) | 325 (99.1%) | 41 | 12 | 0 | 95.4% | 99.5% | 94.0% | 99.7% | 44,475 | 46,399 | 708 of 11,657 |
| 2023-24 | 331 | 323 (97.6%) | 328 (99.1%) | 24 | 5 | 0 | 96.9% | 99.2% | 95.9% | 99.4% | 46,200 | 47,279 | 656 of 11,322 |
| 2024-25 | 330 | 308 (93.3%) | 326 (98.8%) | 33 | 18 | 0 | 94.3% | 99.2% | 92.8% | 99.3% | 45,163 | 47,604 | 642 of 11,560 |
| 2025-26 | 402 | 374 (93.0%) | 396 (98.5%) | 62 | 22 | 0 | 93.9% | 98.8% | 92.6% | 99.0% | 56,071 | 59,020 | 731 of 14,673 |
| 2026-27 | 160 | 144 (90.0%) | 157 (98.1%) | 27 | 13 | 0 | 92.3% | 99.2% | 91.4% | 99.4% | 22,359 | 24,064 | 329 of 6,151 |
| **All** | 5,199 | 4,971 (95.6%) | 5,091 (97.9%) | 539 | 120 | 0 | 94.9% | 98.1% | 94.3% | 98.7% | 712,424 | 735,088 | 9,683 of 177,611 |

Median share of a player's official minutes covered by lineups (`median_coverage`, players with 100+ minutes),
before / after: 2007-08 96.1 / 96.1, 2008-09 94.8 / 94.8, 2009-10 91.4 / 92.8, 2010-11 92.3 / 92.7, 2011-12 99.3 / 99.5,
2012-13 97.2 / 99.4, 2013-14 99.4 / 99.5, 2014-15 97.8 / 99.4, 2015-16 99.3 / 99.4, 2016-17 99.5 / 99.7, 2017-18 99.5 /
99.5, 2018-19 99.8 / 99.8, 2019-20 99.5 / 99.8, 2020-21 99.4 / 99.7, 2021-22 99.6 / 99.8, 2022-23 98.3 / 99.8, 2023-24
99.5 / 99.7, 2024-25 95.7 / 99.8, 2025-26 95.8 / 99.5, 2026-27 94.9 / 99.8. Every season from 2011-12 on is above 99%.

Notes:

- The game-time and points gains have three sources: games that now resolve all game (Task 1), short stints no
  longer dropped (Task 2), and the stint-score fix (fix round 1). 2007-08 and 2008-09 gain no valid games but still
  gain about 2.6 points of points share and 1.4–1.8 of game time: those are the short stints and the score fix.
- Empty substitution stints are not kept. A double substitution written IN, OUT, IN, OUT passes through a lineup that
  never played (0 s, 0 possessions, 0 points, only IN/OUT rows); `extract_stints_detailed` drops it (about 37% of
  the stints before, 177,611 kept after; the files shrank by 10–25%). Every other stint stays, however short.
  Σ possessions is unchanged. 9,683 stints (5.5%) still have possessions ≤ 0: stretches with a rebound, foul or
  turnover that cancels the possession. They carry seconds and box events; the RAPM fit skips them and
  `calculate_lineups` sums them into units, so the per-stint rate never divides by zero. Σ possessions rose 3.2%.
- In games valid both before and after whose lineups changed (310 games), the gap between on-court seconds and
  official minutes (Σ over players of |seconds − official seconds|) fell 29%, from 79,880 s to 56,924 s.
- The guard still has the last word: `guard_remaining` is 0 in every season, and no game was lost.
- **Points add up.** In all 5,091 games valid all game, Σ stint points equals the play-by-play final score
  (before fix round 1: 509 fell short). One game, 2017-18 g14, differs from the box score: the play-by-play ends
  85–77, the box score says KHI 66, ZAL 77. That is a feed disagreement, not a stint loss.

## Impact constants (`docs/data/impact/index.json`)

| Constant | Committed (2026-12-12) | `main` today | After |
|---|---|---|---|
| Ridge alpha | 3000 | 3000 | **3000** |
| Per-season CV picks | 3000 × 8, 2000 × 6, 5000 × 4, 1500 × 1, 7500 × 1 | 3000 × 8, 2000 × 6, 5000 × 4, 1500 × 1, 7500 × 1 | 3000 × 8, 2000 × 7, 5000 × 3, 1000 × 1, 1500 × 1 |
| Replacement used | −2.0 (fallback) | −2.0 (fallback) | **−2.0** (fallback) |
| Replacement measured | −0.108 | −0.115 | −0.142 |
| Points per win | 32.798 | 32.817 | **32.817** |
| Points-per-win R² (n) | 0.8697 (412) | 0.8693 (412) | **0.8693** (412) |
| `min_poss_current` | 197 | 211 | 211 |

After, per season: 2007-08 2000, 2008-09 1000, 2009-10 2000, 2010-11 3000, 2011-12 1500, 2012-13 2000, 2013-14 3000,
2014-15 2000, 2015-16 2000, 2016-17 2000, 2017-18 3000, 2018-19 2000, 2019-20 3000, 2020-21 3000, 2021-22 5000,
2022-23 3000, 2023-24 5000, 2024-25 3000, 2025-26 5000, 2026-27 3000.

The repair changes only the measured replacement (still inside the fallback band, so the −2.0 assumption stays) and
the per-season CV picks. The modal pick stays 3000, but narrowly: 8 seasons against 7 for 2000. One more season
flipping from 3000 to 2000 would change the site-wide alpha at the next `--all`. The points-per-win and
`min_poss_current` changes come from the box-score cache (one more round), not the repair. About's quoted constants
(alpha 3000, 32.8, R² 0.87, −2.0, "near 0") are all unchanged.

## All-time career top 20 (wins added), committed → after

| # | Before | Wins | RAPM | After | Wins | RAPM | Rank change |
|---|---|---|---|---|---|---|---|
| 1 | Tavares | 23.14 | +3.85 | Tavares | 24.45 | +4.03 | = |
| 2 | James | 22.48 | +2.08 | James | 23.51 | +2.11 | = |
| 3 | Mirotic | 22.04 | +3.58 | Sloukas | 23.17 | +2.06 | +1 |
| 4 | Sloukas | 21.97 | +2.02 | Mirotic | 22.99 | +3.64 | −1 |
| 5 | Llull | 21.12 | +1.92 | Vesely | 22.20 | +2.35 | +1 |
| 6 | Vesely | 21.07 | +2.22 | De Colo | 21.78 | +2.58 | +2 (was #8) |
| 7 | Teodosic | 19.82 | +3.02 | Llull | 21.16 | +1.83 | −2 |
| 8 | De Colo | 19.65 | +2.32 | Teodosic | 20.37 | +3.02 | −1 |
| 9 | Calathes | 18.42 | +1.48 | Vezenkov | 19.25 | +2.90 | +1 |
| 10 | Vezenkov | 18.39 | +2.85 | Calathes | 18.58 | +1.44 | −1 |
| 11 | Campazzo | 17.36 | +3.40 | Hines | 17.89 | +1.84 | +3 (was #14) |
| 12 | Larkin | 17.10 | +2.32 | Campazzo | 17.86 | +3.41 | −1 |
| 13 | Fernandez | 17.07 | +2.59 | Fernandez | 17.44 | +2.59 | = |
| 14 | Hines | 16.95 | +1.72 | Larkin | 17.34 | +2.25 | −2 |
| 15 | Rodriguez | 16.71 | +1.97 | Spanoulis | 17.07 | +1.73 | +1 |
| 16 | Spanoulis | 16.29 | +1.63 | Papanikolaou | 16.84 | +1.30 | +1 |
| 17 | Papanikolaou | 15.79 | +1.18 | Rodriguez | 16.76 | +1.90 | −2 |
| 18 | Guduric | 15.37 | +2.25 | Micic | 15.75 | +1.87 | +1 |
| 19 | Micic | 14.99 | +1.82 | Kalinic | 15.73 | +1.17 | +1 |
| 20 | Kalinic | 14.75 | +1.05 | Guduric | 15.56 | +2.15 | −2 (was #18) |

The same 20 players, reordered; nobody moves more than three places (Hines #14 → #11). Most totals rise, because the
repaired games and short stints add possessions, and wins added scale with possessions above replacement. Against
"`main` today" the before column is the same to ±0.04 wins, so the moves are the repair's. Navarro (the anti-goal
miss in the impact report) moves from #45 (10.75 wins) to #40 (11.51).

## Biggest movers

Career wins added (committed → after; 2,251 players, mean |Δ| 0.074 wins):

| Player | Wins before | after | Δ | Rank before | after |
|---|---|---|---|---|---|
| De Colo | 19.65 | 21.78 | +2.13 | 8 | 6 |
| Tavares | 23.14 | 24.45 | +1.31 | 1 | 1 |
| Dunston | 12.92 | 14.17 | +1.25 | 29 | 28 |
| Sloukas | 21.97 | 23.17 | +1.20 | 4 | 3 |
| Tomic | 13.20 | 14.34 | +1.14 | 27 | 26 |
| Vesely | 21.07 | 22.20 | +1.13 | 6 | 5 |
| Papanikolaou | 15.79 | 16.84 | +1.05 | 17 | 16 |
| James | 22.48 | 23.51 | +1.03 | 2 | 2 |
| Milutinov | 10.90 | 11.93 | +1.03 | 41 | 37 |
| Badio | 1.31 | 2.33 | +1.02 | — | — |

Single-season RAPM (rows qualified before and after; 3,176 rows, mean |Δ| 0.22, 10 rows over 1.0):

| Player | Season | Team | RAPM before | after | Δ | Poss before | after |
|---|---|---|---|---|---|---|---|
| Wilbekin | 2018-19 | TEL | +0.89 | +2.59 | +1.70 | 1,191 | 1,226 |
| Badio | 2025-26 | PAM | +0.58 | +2.23 | +1.65 | 1,261 | 1,537 |
| Black | 2018-19 | TEL | +0.73 | +2.24 | +1.51 | 930 | 972 |
| Vesely | 2017-18 | ULK | +1.25 | +2.61 | +1.36 | 1,473 | 1,496 |
| Pradilla | 2022-23 | PAM | −1.12 | −2.37 | −1.25 | 640 | 705 |
| Hifi | 2025-26 | PRS | +4.40 | +3.33 | −1.07 | 1,493 | 1,602 |
| Zizic | 2026-27 | BES | −0.46 | −1.50 | −1.04 | 362 | 442 |
| Guduric | 2018-19 | ULK | +3.20 | +2.17 | −1.03 | 1,345 | 1,366 |
| Costello | 2025-26 | PAM | +2.96 | +3.99 | +1.03 | 1,045 | 1,260 |
| Navarro | 2014-15 | BAR | +2.01 | +3.02 | +1.01 | 627 | 655 |

Two kinds of move. Badio, Costello, Pradilla and Zizic gain many possessions: their broken games now resolve (Badio
+276, Costello +215). Wilbekin, Black, Vesely, Guduric and Navarro gain only 20–40 possessions: the score fix moves
points between neighbouring stints inside games, so a rating can move with almost no new possessions. Compared with
the first rebuild of this task (before fix round 1), the mean |Δ| rose from 0.20 to 0.22 and rows over 1.0 from 2 to 10.

## Current-season (2026-27) RAPM top 10, qualified, committed → after

| # | Before | Team | RAPM | Poss | After | Team | RAPM | Poss |
|---|---|---|---|---|---|---|---|---|
| 1 | Vezenkov | OLY | +3.90 | 643 | Hifi | PRS | +4.44 | 655 |
| 2 | Hifi | PRS | +3.80 | 594 | Maledon | MAD | +4.39 | 588 |
| 3 | Maledon | MAD | +3.61 | 540 | Vezenkov | OLY | +4.12 | 763 |
| 4 | Shorts | PAM | +3.37 | 564 | Fournier | OLY | +4.00 | 658 |
| 5 | Fournier | OLY | +3.06 | 590 | Shorts | PAM | +3.80 | 677 |
| 6 | Diarra | VIR | +2.98 | 585 | Nunn | PAN | +3.30 | 443 |
| 7 | Montero | OLY | +2.94 | 252 | Montero | OLY | +3.16 | 284 |
| 8 | Nunn | PAN | +2.87 | 392 | Brooks | PAM | +3.08 | 620 |
| 9 | Horton-Tucker | ULK | +2.85 | 544 | Diarra | VIR | +3.08 | 604 |
| 10 | Brooks | PAM | +2.67 | 519 | Taylor | PAM | +2.81 | 678 |

Horton-Tucker leaves the top 10 and Kameron Taylor (PAM) enters. Possessions rise for every name (the season gained
13 valid games, 92.3% → 99.2% of game time). "`main` today" has the same possessions as the committed column and RAPM
up to 0.27 higher (Vezenkov +4.03, Hifi +3.93, Maledon +3.88): its box-score prior includes one more round. Its top 10
has the same names as the committed one in a slightly different order, so the entries and exits are the repair's.

## Lineups and On/Off files

- `docs/data/onoff/`: every season rewritten. Stints per season equal the "after" stint counts above (2026-27: 6,151,
  159 games with lineups; before 155 games).
- `docs/data/lineups/`: every season rewritten; per-team possessions in units now include short stints, and points
  sit in the stint whose lineup scored them.
- No other tracked file changed.

## About

- `#impact` Limits: "Lineups cover about 90–98% of game time per season" → "92% to almost 100%", plus two sentences: a
  substitution the feed writes late is placed at its own time; very short stretches, such as one between two free
  throws, keep their real possessions. The constants quoted there are unchanged (see above).
- On/Off Coverage line: "about 90–98% of a player's minutes … (about 89% of its games are fully resolved so far)" →
  "about 93% to over 99% … lowest from 2008-09 to 2010-11. From 2011-12 on it is above 99%."
- Fix round 1 moves none of these numbers (coverage and constants quoted are the same). `CLAUDE.md` states none of
  them; unchanged.

## Known limits

- **Seven games got worse by more than 60 s** (Σ |on-court − official| seconds, before → after). In each, one placed
  run is stamped about a minute off, so the player is moved too early or too late. All stay under the 120 s guard per
  player, so they are still valid all game:

  | Game | Gap before (s) | after (s) |
  |---|---|---|
  | 2025-26 g116 | 15 | 243 |
  | 2020-21 g169 | 54 | 250 |
  | 2021-22 g130 | 10 | 130 |
  | 2019-20 g247 | 141 | 245 |
  | 2022-23 g166 | 194 | 274 |
  | 2011-12 g80 | 270 | 350 |
  | 2016-17 g242 | 122 | 198 |

  Against them, the 310 changed already-valid games lost 29% of their total gap.
- **Follow-up idea:** distrust round-minute stamps (e.g. "05:00") and End of Period rows not at full period length
  as placement targets; either may be what put these seven runs a minute off. Not done here.
- 2007-08 to 2010-11 keep the lowest coverage (minute-only clocks; few late runs qualify there).
- **A placed run's new lineup starts at the next play, not at the run's stamp.** Moved rows are blanked, so On/Off and
  impact see the change on the first non-moved row after the stamp; the guard and coverage use the chronological
  seconds. About 0.2% of those games' player-seconds (about 45 s per game against 1.2 s elsewhere in 2026-27), so the
  "−29% gap" above is slightly smaller for consumers.
- 106 games (2.0%) are still not valid all game; they are blanked from the break on, as before.
- The running-maximum score trusts the play-by-play's highest score. A score that spikes too high and comes back
  would be kept; no valid game shows one (stints match the box score in all but 2017-18 g14, above).

## Fix round 1: stint scores

The first rebuild of this task found 509 of the 5,091 valid games with stint points below the play-by-play final
score. Two causes, both in `lineup_utils.extract_stints_detailed`:

1. **The stint boundary used the score after the current row** (`c89da607`). A scoring row that opened a stint gave
   its points to the previous stint, and a game whose first row is a basket (no Begin Period row, mostly 2007-08 to
   2014-15) lost them: 457 games. The score now updates after the boundary, so a stint starts at the score before
   its first row. The clock had no such problem: a row's clock is when it happened, so the old stint ends and the
   new one starts at it. It is unchanged.
2. **Stale scores** (`f56a6845`). The other 52 games had a row with an old, lower score: either a late row (blanked
   by the rebuild, but its score was forward-filled onto the next rows, e.g. 2007-08 g2 ended at 19–23 instead of
   81–75: 18 games), or a lower score inside play order on a row that keeps its lineup (34 games). The score difference then
   took points back from one stint and handed them to the next, and a stale last row cut the total. The
   forward-filled score is now a running maximum. With both fixes, 0 valid games fall short.

Tests added in `tests/test_short_stints.py`: `test_first_row_basket_counts`,
`test_scoring_row_points_go_to_its_own_lineup`, `test_stale_score_row_takes_no_points_back`. Each failed on the code
before its fix and passes after.

## Checks

- `.venv/Scripts/python.exe -m pytest tests/ -q`: 739 passed, 1 warning (pre-existing pandas concat FutureWarning).
- `node --test tests/js/*.test.js`: 220 passed.
- Browser at 390 px (own `http.server` in `docs/`, stopped after): Greatest Players, the Careers Impact card for
  Tavares, On/Off for Vezenkov 2026-27 and Lineups 2026-27. No page overflows the viewport and none shows NaN or
  Infinity. The only console errors are the Cloudflare analytics beacon refusing the local origin.
