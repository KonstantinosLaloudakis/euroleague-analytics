# Lineup repairs: validation (2026-12-13)

Rebuild of every season's lineups, On/Off and impact ratings on branch `feat/lineup-repairs` (code at `f7ce59d6`):

- **Task 1** (`3aa77f4..5880a0d`, `lineup_rebuild.py`): the feed writes many substitution rows late, with their true
  clock stamp. The walk now places a same-period late IN/OUT run at its own stamp, under three checks (not a
  misclocked stretch, not straight after a full-length End of Period, OUT players on court and IN players off at the
  target). The build summary counts these as `late_subs_placed`. The spec's "infer from events" repair was dropped.
- **Task 2** (`f7ce59d`): every stint is kept with raw possessions (no `poss >= 1` filter, no floor at 1).
  `impact.fit_rapm` and `calculate_lineups` skip non-positive possessions where they form a rate.

Commands: `build_lineups.py --all`, `calculate_lineups.py`, `build_onoff.py`, `build_impact.py --all` (all exit 0;
`build_impact.py --all` 116 s).

**Outcome:** 120 more games are valid all game (4,971 → 5,091 of 5,197 rebuilt), and none is lost. Lineup game
time goes from 94.9% to 98.1%, and points inside stints from 94.3% to 98.3% of box-score points. The impact constants
don't move (alpha 3000, replacement −2.0, points per win 32.8, R² 0.87). The career top 20 keeps the same 20 names;
the largest career move is +1.91 wins (De Colo, #8 → #6), the largest single-season move is +1.59 RAPM.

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

| Season | Games | Valid all game before | after | Late runs placed | Games gained | lost | Lineup game time before | after | Stint pts / box pts before | after | Possessions before | after | Stints with poss ≤ 0 (after) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2007-08 | 231 | 222 (96.1%) | 222 (96.1%) | 1 | 0 | 0 | 93.4% | 94.8% | 94.8% | 96.9% | 32,010 | 32,396 | 1,998 of 8,709 |
| 2008-09 | 188 | 176 (93.6%) | 176 (93.6%) | 3 | 0 | 0 | 91.3% | 93.1% | 93.1% | 95.4% | 25,164 | 25,510 | 1,755 of 7,374 |
| 2009-10 | 188 | 173 (92.0%) | 175 (93.1%) | 4 | 2 | 0 | 89.0% | 92.0% | 90.8% | 94.4% | 24,486 | 25,147 | 1,864 of 7,480 |
| 2010-11 | 189 | 175 (92.6%) | 176 (93.1%) | 6 | 1 | 0 | 89.9% | 91.9% | 90.7% | 93.4% | 24,736 | 25,177 | 1,806 of 7,609 |
| 2011-12 | 188 | 180 (95.7%) | 183 (97.3%) | 58 | 3 | 0 | 94.5% | 97.5% | 92.7% | 96.8% | 25,535 | 26,318 | 1,874 of 7,772 |
| 2012-13 | 253 | 238 (94.1%) | 247 (97.6%) | 64 | 9 | 0 | 94.1% | 98.3% | 93.2% | 98.0% | 33,761 | 35,216 | 2,574 of 10,527 |
| 2013-14 | 253 | 244 (96.4%) | 248 (98.0%) | 62 | 4 | 0 | 95.5% | 98.3% | 95.2% | 98.7% | 34,254 | 35,168 | 2,728 of 10,663 |
| 2014-15 | 251 | 241 (96.0%) | 246 (98.0%) | 49 | 5 | 0 | 95.1% | 97.9% | 93.8% | 97.7% | 34,649 | 35,655 | 2,689 of 10,776 |
| 2015-16 | 250 | 244 (97.6%) | 247 (98.8%) | 33 | 3 | 0 | 96.8% | 99.2% | 95.9% | 99.1% | 34,774 | 35,579 | 2,568 of 10,687 |
| 2016-17 | 259 | 254 (98.1%) | 256 (98.8%) | 13 | 2 | 0 | 96.7% | 98.9% | 95.9% | 99.1% | 36,189 | 36,979 | 2,728 of 10,943 |
| 2017-18 | 260 | 252 (96.9%) | 253 (97.3%) | 6 | 1 | 0 | 96.6% | 98.4% | 95.5% | 98.2% | 35,756 | 36,415 | 4,633 of 12,994 |
| 2018-19 | 259 | 253 (97.7%) | 255 (98.5%) | 8 | 2 | 0 | 97.4% | 99.4% | 96.4% | 99.4% | 35,996 | 36,725 | 4,890 of 13,411 |
| 2019-20 | 252 | 245 (97.2%) | 251 (99.6%) | 13 | 6 | 0 | 96.6% | 99.8% | 95.5% | 99.9% | 35,131 | 36,307 | 5,134 of 13,555 |
| 2020-21 | 328 | 321 (97.9%) | 325 (99.1%) | 19 | 4 | 0 | 96.6% | 99.2% | 96.0% | 99.5% | 45,215 | 46,347 | 6,540 of 17,118 |
| 2021-22 | 299 | 291 (97.3%) | 299 (100.0%) | 13 | 8 | 0 | 96.7% | 99.8% | 95.6% | 99.9% | 40,498 | 41,783 | 5,805 of 15,599 |
| 2022-23 | 328 | 313 (95.4%) | 325 (99.1%) | 41 | 12 | 0 | 95.4% | 99.5% | 94.0% | 99.4% | 44,475 | 46,399 | 6,812 of 17,761 |
| 2023-24 | 331 | 323 (97.6%) | 328 (99.1%) | 24 | 5 | 0 | 96.9% | 99.2% | 95.9% | 99.1% | 46,200 | 47,279 | 6,735 of 17,401 |
| 2024-25 | 330 | 308 (93.3%) | 326 (98.8%) | 33 | 18 | 0 | 94.3% | 99.2% | 92.8% | 99.1% | 45,163 | 47,604 | 6,987 of 17,905 |
| 2025-26 | 402 | 374 (93.0%) | 396 (98.5%) | 62 | 22 | 0 | 93.9% | 98.8% | 92.6% | 98.4% | 56,071 | 59,020 | 9,170 of 23,112 |
| 2026-27 | 160 | 144 (90.0%) | 157 (98.1%) | 27 | 13 | 0 | 92.3% | 99.2% | 91.4% | 99.0% | 22,359 | 24,064 | 4,152 of 9,974 |
| **All** | 5,199 | 4,971 (95.6%) | 5,091 (97.9%) | 539 | 120 | 0 | 94.9% | 98.1% | 94.3% | 98.3% | 712,424 | 735,088 | 83,442 |

Median share of a player's official minutes covered by lineups (`median_coverage`, players with 100+ minutes),
before / after: 2007-08 96.1 / 96.1, 2008-09 94.8 / 94.8, 2009-10 91.4 / 92.8, 2010-11 92.3 / 92.7, 2011-12 99.3 / 99.5,
2012-13 97.2 / 99.4, 2013-14 99.4 / 99.5, 2014-15 97.8 / 99.4, 2015-16 99.3 / 99.4, 2016-17 99.5 / 99.7, 2017-18 99.5 /
99.5, 2018-19 99.8 / 99.8, 2019-20 99.5 / 99.8, 2020-21 99.4 / 99.7, 2021-22 99.6 / 99.8, 2022-23 98.3 / 99.8, 2023-24
99.5 / 99.7, 2024-25 95.7 / 99.8, 2025-26 95.8 / 99.5, 2026-27 94.9 / 99.8. Every season from 2011-12 on is above 99%.

Notes:

- The game-time and points gains have two sources: games that now resolve all game (Task 1) and short stints no
  longer dropped (Task 2). 2007-08 and 2008-09 gain no valid games but still gain about 2 points of game time and
  points: those are Task 2's short stints.
- About a third of the kept stints have possessions ≤ 0 (rebound-only, foul-only or substitution-only stretches).
  They carry seconds and box events; the RAPM fit skips them and `calculate_lineups` sums them into units, so the
  per-stint rate never divides by zero. Σ possessions rose 3.2%.
- In games valid both before and after whose lineups changed (310 games), the gap between on-court seconds and
  official minutes (Σ over players of |seconds − official seconds|) fell 29%, from 79,880 s to 56,924 s.
- The guard still has the last word: `guard_remaining` is 0 in every season, and no game was lost.

## Impact constants (`docs/data/impact/index.json`)

| Constant | Committed (2026-12-12) | `main` today | After |
|---|---|---|---|
| Ridge alpha | 3000 | 3000 | **3000** |
| Per-season CV picks | 3000 × 8, 2000 × 6, 5000 × 4, 1500 × 1, 7500 × 1 | 3000 × 8, 2000 × 6, 5000 × 4, 1500 × 1, 7500 × 1 | 3000 × 10, 2000 × 6, 5000 × 2, 1000 × 1, 7500 × 1 |
| Replacement used | −2.0 (fallback) | −2.0 (fallback) | **−2.0** (fallback) |
| Replacement measured | −0.108 | −0.115 | −0.147 |
| Points per win | 32.798 | 32.817 | **32.817** |
| Points-per-win R² (n) | 0.8697 (412) | 0.8693 (412) | **0.8693** (412) |
| `min_poss_current` | 197 | 211 | 211 |

The repair changes only the measured replacement (still inside the fallback band, so the −2.0 assumption stays) and
the per-season CV picks (the modal pick stays 3000). The points-per-win and `min_poss_current` changes come from the
box-score cache (one more round), not the repair. About's quoted constants (alpha 3000, 32.8, R² 0.87, −2.0, "near 0")
are all unchanged.

## All-time career top 20 (wins added), committed → after

| # | Before | Wins | RAPM | After | Wins | RAPM | Rank change |
|---|---|---|---|---|---|---|---|
| 1 | Tavares | 23.14 | +3.85 | Tavares | 24.45 | +4.03 | = |
| 2 | James | 22.48 | +2.08 | Sloukas | 23.64 | +2.15 | +2 (was #4) |
| 3 | Mirotic | 22.04 | +3.58 | James | 23.55 | +2.12 | −1 |
| 4 | Sloukas | 21.97 | +2.02 | Mirotic | 23.03 | +3.64 | −1 |
| 5 | Llull | 21.12 | +1.92 | Vesely | 22.34 | +2.38 | +1 |
| 6 | Vesely | 21.07 | +2.22 | De Colo | 21.56 | +2.53 | +2 (was #8) |
| 7 | Teodosic | 19.82 | +3.02 | Llull | 21.02 | +1.81 | −2 |
| 8 | De Colo | 19.65 | +2.32 | Teodosic | 20.37 | +3.02 | −1 |
| 9 | Calathes | 18.42 | +1.48 | Vezenkov | 19.24 | +2.90 | +1 |
| 10 | Vezenkov | 18.39 | +2.85 | Calathes | 18.38 | +1.40 | −1 |
| 11 | Campazzo | 17.36 | +3.40 | Campazzo | 17.90 | +3.43 | = |
| 12 | Larkin | 17.10 | +2.32 | Hines | 17.80 | +1.82 | +2 (was #14) |
| 13 | Fernandez | 17.07 | +2.59 | Fernandez | 17.50 | +2.60 | = |
| 14 | Hines | 16.95 | +1.72 | Larkin | 17.34 | +2.25 | −2 |
| 15 | Rodriguez | 16.71 | +1.97 | Spanoulis | 17.16 | +1.75 | +1 |
| 16 | Spanoulis | 16.29 | +1.63 | Papanikolaou | 16.87 | +1.31 | +1 |
| 17 | Papanikolaou | 15.79 | +1.18 | Rodriguez | 16.64 | +1.86 | −2 |
| 18 | Guduric | 15.37 | +2.25 | Guduric | 16.12 | +2.30 | = |
| 19 | Micic | 14.99 | +1.82 | Kalinic | 15.98 | +1.22 | +1 |
| 20 | Kalinic | 14.75 | +1.05 | Micic | 15.69 | +1.86 | −1 |

The same 20 players, reordered; nobody moves more than two places. Most
totals rise, because the repaired games and short stints add possessions, and wins added scale with possessions
above replacement. Against "`main` today" the table is the same to ±0.04 wins, so the moves are the repair's.
Navarro (the anti-goal miss in the impact report) moves from #45 (10.75 wins) to #40 (11.42).

## Biggest movers

Career wins added (committed → after; 2,251 players, mean |Δ| 0.071 wins):

| Player | Wins before | after | Δ | Rank before | after |
|---|---|---|---|---|---|
| De Colo | 19.65 | 21.56 | +1.91 | 8 | 6 |
| Sloukas | 21.97 | 23.64 | +1.67 | 4 | 2 |
| Tavares | 23.14 | 24.45 | +1.31 | 1 | 1 |
| Vesely | 21.07 | 22.34 | +1.27 | 6 | 5 |
| Kalinic | 14.75 | 15.98 | +1.23 | 20 | 19 |
| Dunston | 12.92 | 14.13 | +1.21 | 29 | 27 |
| Papanikolaou | 15.79 | 16.87 | +1.08 | 17 | 16 |
| James | 22.48 | 23.55 | +1.07 | 2 | 3 |
| Milutinov | 10.90 | 11.94 | +1.04 | 41 | 37 |
| Tomic | 13.20 | 14.23 | +1.03 | 27 | 26 |

Single-season RAPM (rows qualified before and after; 3,176 rows, mean |Δ| 0.20, 2 rows over 1.0):

| Player | Season | Team | RAPM before | after | Δ | Poss before | after |
|---|---|---|---|---|---|---|---|
| Badio | 2025-26 | PAM | +0.58 | +2.17 | +1.59 | 1,261 | 1,537 |
| Pradilla | 2022-23 | PAM | −1.12 | −2.28 | −1.16 | 640 | 705 |
| Costello | 2025-26 | PAM | +2.96 | +3.95 | +0.99 | 1,045 | 1,260 |
| Sanli | 2021-22 | BAR | +2.20 | +3.19 | +0.99 | 792 | 841 |
| C. Jones | 2022-23 | PAM | +2.31 | +1.34 | −0.97 | 1,037 | 1,153 |
| Mathews | 2022-23 | ASV | −0.64 | −1.59 | −0.95 | 1,110 | 1,195 |
| Fournier | 2026-27 | OLY | +3.06 | +4.01 | +0.95 | 590 | 658 |
| Sloukas | 2017-18 | ULK | +2.66 | +3.60 | +0.94 | 1,382 | 1,455 |
| Vildoza | 2019-20 | BAS | −0.79 | −1.73 | −0.94 | 619 | 663 |
| Davies | 2017-18 | ZAL | −0.37 | +0.55 | +0.92 | 1,040 | 1,060 |

Valencia (PAM) 2022-23 and 2025-26 hold four of the ten: their broken games now resolve (Badio gains 276
possessions, Costello 215).

## Current-season (2026-27) RAPM top 10, qualified, committed → after

| # | Before | Team | RAPM | Poss | After | Team | RAPM | Poss |
|---|---|---|---|---|---|---|---|---|
| 1 | Vezenkov | OLY | +3.90 | 643 | Hifi | PRS | +4.41 | 655 |
| 2 | Hifi | PRS | +3.80 | 594 | Maledon | MAD | +4.39 | 588 |
| 3 | Maledon | MAD | +3.61 | 540 | Vezenkov | OLY | +4.21 | 763 |
| 4 | Shorts | PAM | +3.37 | 564 | Fournier | OLY | +4.01 | 658 |
| 5 | Fournier | OLY | +3.06 | 590 | Shorts | PAM | +3.77 | 677 |
| 6 | Diarra | VIR | +2.98 | 585 | Nunn | PAN | +3.33 | 443 |
| 7 | Montero | OLY | +2.94 | 252 | Montero | OLY | +3.30 | 284 |
| 8 | Nunn | PAN | +2.87 | 392 | Brooks | PAM | +3.23 | 620 |
| 9 | Horton-Tucker | ULK | +2.85 | 544 | Diarra | VIR | +3.06 | 604 |
| 10 | Brooks | PAM | +2.67 | 519 | Leday | HTA | +2.76 | 627 |

Horton-Tucker leaves the top 10 and Leday enters. Possessions rise for every name (the season gained 13 valid
games, 92.3% → 99.2% of game time). "`main` today" has the same possessions as the committed column and RAPM up to
0.27 higher (Vezenkov +4.03, Hifi +3.93, Maledon +3.88): its box-score prior includes one more round. Its top 10 has
the same names as the committed one in a slightly different order, so the entries and exits are the repair's.

## Lineups and On/Off files

- `docs/data/onoff/`: every season rewritten. Stints per season equal the "after" stint counts above (2026-27: 9,974,
  159 games with lineups; before 155 games).
- `docs/data/lineups/`: every season rewritten; per-team possessions in units now include short stints.
- No other tracked file changed.

## About

- `#impact` Limits: "Lineups cover about 90–98% of game time per season" → "about 92–99%", plus two sentences: a
  substitution the feed writes late is placed at its own time; very short stretches, such as one between two free
  throws, keep their real possessions. The constants quoted there are unchanged (see above).
- On/Off Coverage line: "about 90–98% of a player's minutes … (about 89% of its games are fully resolved so far)" →
  "about 93% to over 99% … lowest from 2008-09 to 2010-11. From 2011-12 on it is above 99%."
- `CLAUDE.md` states none of these numbers; unchanged.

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
- 106 games (2.0%) are still not valid all game; they are blanked from the break on, as before.
- **Points in valid games don't always add up to the final score (pre-existing, not this branch).** Of the 5,091
  games valid all game, 509 have stint points below the play-by-play final score (the code involved is unchanged from
  `main`). 457 of them lose exactly the points of the game's first row: when the feed opens with a basket (no Begin
  Period row, mostly 2007-08 to 2014-15), `extract_stints_detailed` starts the first stint at the score after that
  row. The other 52 have larger, irregular gaps (e.g. 2007-08 g2, 42 of 156 points), likely score-column glitches in
  the feed; not examined one by one. A fix would start each stint at the score
  before its first row; that moves points between adjacent stints everywhere, so it needs its own change and
  rebuild. Task 2's test covers the short-stint loss only.

## Checks

- `.venv/Scripts/python.exe -m pytest tests/ -q`: 736 passed, 1 warning (pre-existing pandas concat FutureWarning).
- `node --test tests/js/*.test.js`: 220 passed.
- Browser at 390 px (own `http.server` in `docs/`, stopped after): Greatest Players (career list shows the new
  order, Tavares +24.4), Careers Impact card for Tavares (10 bars, "#1 all-time"), On/Off for Vezenkov 2026-27
  (411 of 411 minutes covered, 763 possessions on), Lineups 2026-27 (no NaN or Infinity). No page overflows the
  viewport; the only console errors are the Cloudflare analytics beacon refusing the local origin.
