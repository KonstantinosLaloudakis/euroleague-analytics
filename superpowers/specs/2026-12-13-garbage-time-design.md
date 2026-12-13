# Garbage-time filter — design

Date: 2026-12-13. Build-order item 6 in `superpowers/feature-ideas.md`.

## Intent

Player ratings built from lineups (impact ratings, this season's RAPM, Lineups, On/Off) count every minute the same.
Minutes played after a game is decided (bench units in a 25-point blowout, starters coasting) are noise: the result
is settled and neither side plays to win the possession the way it does in a live game. Leaving them out makes the
ratings measure basketball that mattered. Cleaning the Glass made this the standard for NBA analytics; the site's
audience (shared on LinkedIn, mostly on phones) knows the idea.

## Decisions (user, 2026-12-13)

- **Cutoff: strict.** Garbage time starts at the first moment the trailing team's win probability is under 0.5%
  **and** it trails by 15 or more, and lasts to the end of the game (including overtime, which it cannot reach in
  practice). Measured with the current ML win-probability model on 2024-25 and 2014-15: about 9–11% of all game time,
  in about 30% of games. A win-probability cutoff alone does not work: every close game's final seconds fall under 1%
  (87% of games), so the 15-point floor is required.
- **Score alone.** No bench check: once the game is decided, every later minute is cut, whoever plays.
- **Where:** impact ratings (Greatest Players, Careers Impact card, `docs/data/impact/`), this season's RAPM
  (`calculate_rapm.py`) and Lineups (`docs/data/lineups/`) leave garbage time out. On/Off gets an
  "Include garbage time" switch, off by default (garbage time excluded). Box-score stats, team ratings, Big Moments,
  Shot Quality and Replay are unchanged.
- **Merge and push when the final review is clean** (pre-approved).

## Approaches considered

1. **Win probability plus a margin floor** (picked). Uses the model the site already uses for Replay, WPA and Big
   Moments; the floor removes the end-of-close-game false positives. Model tails are a bit overconfident (2024-25: the
   side under 0.5% and down 10+ still won 4 of 185 such games), hence strict.
2. **Score-and-clock table** (Cleaning the Glass style: fixed margins by minutes left). Easy to explain but ignores
   the model; rejected by the user.
3. **Bench check on top** (≤ 2 starters per team on court). Closer to Cleaning the Glass but harder to explain and
   keeps stars' coasting minutes; rejected by the user.

## Goals

- Every stint carries a garbage-time flag, computed once in Python from the play-by-play score and clock.
- Impact, current RAPM and Lineups are computed from non-garbage stints only.
- On/Off computes both ways in the browser; the switch changes the splits without a reload.
- A validation report: share of game time and games flagged per season, how often a flagged game was won by the side
  that trailed (and came back within 5), impact constants and career top 20 before/after, biggest movers, current-season
  RAPM top 10 before/after.
- About gains a `#garbage-time` section (rule, share flagged, what it touches) and the impact/On/Off sections mention it.

## Non-goals

- Shading garbage time on Replay or Recap.
- Filtering box-score stats, team ratings, Big Moments or Shot Quality.
- Retraining or recalibrating the win-probability model.

## Anti-goals

- A close game flagged as garbage (any flag while the margin is under 15).
- A rating page that silently mixes filtered and unfiltered data.
- NaN/inf in any JSON (a player whose minutes are all garbage time gets no rating, not a broken one).

## Constraints and how

- **Model call:** the same batched ML model as Big Moments (`big_moments.wp_batch` → `wp_model_utils.predict_wp_batch`),
  with **Elo difference 0** (the decision depends on score and clock only, not on who is favoured) and seconds left in
  regulation as the model expects (overtime as the model's own convention). If the ML model file is missing, the
  build fails loudly rather than falling back to the analytic formula (CI has the model; Big Moments uses it).
- **Where it is decided:** in `lineup_utils.extract_stints_detailed` (and `extract_stints`, which `calculate_lineups.py`
  uses), from the same running score and clock it already tracks. The check runs on every row, not only scoring rows
  (time running out also lowers the trailing side's chance). The moment a game enters garbage time is a **stint
  boundary**: the stint in progress is closed there and a new one starts flagged, so no stint is part garbage.
- **Clock:** the stint code's elapsed-seconds clock. Seasons 2007–2010 have minute-only clocks; use the same seconds the
  stint code uses (document the approximation in the report).
- **File shape:** On/Off season files gain one stint column, `gt` (0/1), next to `poss`/`sec`. Readers treat a missing
  `gt` as 0. Lineups and impact files keep their shapes.
- **Impact constants:** `build_impact.py --all` (local only) recomputes alpha, replacement and points per win on the
  filtered stints; CI's default run reads them from `index.json`, as today. About's quoted constants are updated from
  the new `index.json`.
- **Rebuild:** every season, local: `build_onoff.py`, `calculate_lineups.py`, `build_impact.py --all`, `calculate_rapm.py`.
- Project rules: no hardcoded season years in scripts; commits end with
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; never touch `analysis/`; About updated; phone-first copy.

## Left to the builder

- The exact name and place of the garbage-time helper (a small pure function, unit-tested, with the two thresholds
  as named constants `GT_WP = 0.005`, `GT_MARGIN = 15`).
- Switch markup and wording on On/Off (a checkbox in the existing controls, in the URL state if the page keeps one).
- One short line on Lineups and Greatest Players saying garbage time is excluded, linking to About.

## Settled after the builder check (my calls)

1. **Perspective.** Team A is the home side (`POINTS_A`; `order_lineup_cols` already puts the home lineup first).
   Win probability is the model's for team A with `is_home = 1`, exactly as Big Moments calls it, and the trailing
   side's chance is `min(wp, 1 − wp)`. This is how the 9–11% / 30% figures were measured.
2. **Box data stays full-game.** The box-score prior (`impact.box_features`), games and minutes shown from the box
   score are unchanged (box stats are out of scope). Possessions in impact, RAPM, Lineups and On/Off are the filtered
   possessions. Qualification thresholds (`MIN_POSS_*`, `min_poss_current`) keep their numbers, so a few fringe players
   drop out; wins added is over rated (non-garbage) possessions, and points per win is refitted by `--all`. The
   validation report lists who drops out of the qualified sets.
3. **Rows.** The garbage-time check runs on every row that has a score and a clock, whether or not its lineup parses
   (it is decided before the lineup skip). The flag is sticky to the end of the game; the running score is already a
   running maximum, so it cannot be undone by a score correction. A row without a usable clock carries the last clock,
   as the stint code does. The cut may land a few seconds after the true moment; acceptable.
4. **Plumbing.** `extract_stints` and `extract_stints_detailed` both return a `gt` field per stint; callers decide.
   `calculate_lineups.py` drops `gt` stints (GP counts games with non-garbage time). `build_impact.load_season` (used
   by `calculate_rapm.py` too) drops `gt` stints. On/Off writes `gt`; with the switch off every view (splits, team
   totals, games, minutes, coverage) is computed on non-garbage stints in `onoff-core.js`; the switch on reproduces
   today's numbers. `docs/data/onoff/index.json` is unchanged. No other reader computes from On/Off stints.
5. **Games without usable score data** are never flagged (`gt` 0); the report counts them per season.
6. **Validation bar.** Informational, with one stop rule: if any season flags under 4% or over 16% of game time, or any
   stint is flagged while the margin at its start is under 15, stop and investigate before committing data.
7. **Shipping.** One branch; code first, then a single data commit after every season is rebuilt; merge and push only
   after the final review is clean.
