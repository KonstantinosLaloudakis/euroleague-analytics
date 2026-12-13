# Garbage-time Filter Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Flag every lineup stint played after a game is decided and leave those stints out of impact ratings, this season's RAPM and Lineups, with an "Include garbage time" switch on On/Off.

**Architecture:** A small pure module `garbage_time.py` decides, per play-by-play row, whether the game has entered garbage time (sticky), using the existing ML win-probability model batched per game. `lineup_utils.extract_stints_detailed` takes the decision as an injected function, splits the stint at the moment garbage time starts, and returns `gt` per stint. Writers (`onoff.py`) persist `gt`; readers (`calculate_lineups.py`, `build_impact.load_season`, `docs/onoff-core.js`) drop or switch on it.

**Tech Stack:** Python 3 (pandas, numpy, the joblib WP model via `wp_model_utils`), vanilla JS (node:test), static site in `docs/`.

**Spec:** `superpowers/specs/2026-12-13-garbage-time-design.md` (its "Settled after the builder check" section is binding).

## Global Constraints

- Garbage time starts at the first row where the trailing side's win probability `min(wp, 1 − wp)` is under `GT_WP = 0.005` **and** `abs(margin) >= GT_MARGIN = 15`, with seconds left > 0; it lasts to the end of the game (sticky).
- Win probability: the model's for team A (home, `POINTS_A`) with `is_home = 1`, Elo difference 0, via `big_moments.wp_batch` (seconds left in regulation; in overtime the period's seconds left, as Big Moments passes them).
- If the ML model file is missing, building flags raises (no analytic fallback).
- Score alone: no bench or starter check.
- On/Off season files gain one stint column `gt` (0/1); readers treat a missing `gt` as 0. Lineups and impact files keep their shapes.
- Box-score prior, games and minutes from box scores stay full-game; qualification thresholds keep their numbers.
- No NaN/inf in any JSON.
- `build_impact.py --all` is local-only and the only run that recomputes alpha, replacement and points per win.
- No hardcoded season years in scripts (`tests/test_no_hardcoded_season.py`); commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; stage named files only; never touch `analysis/`, `.superpowers/` or `data_cache/`.

## Review Focus

1. A close game decided in its last seconds (down 3, 5 s left: WP under 0.5%, margin under 15) → never flagged. (Task 1 `test_close_finish_not_flagged`.)
2. A blowout that is flagged and later comes back under 15 → still flagged to the end (sticky). (Task 1 `test_flag_is_sticky`.)
3. A player or lineup whose possessions are all garbage time → no rating, no NaN, no crash, in Lineups, impact and On/Off. (Task 2 `test_all_garbage_unit_absent`, Task 3 node test.)
4. Old On/Off files without `gt` → the page works and treats every stint as non-garbage. (Task 3 node test `missing gt column counts as 0`.)
5. Switch on reproduces today's numbers exactly: `computeSplits` with garbage included equals the unfiltered sums. (Task 3 node test.)

---

### Task 1: Garbage-time decision and stint split

**Files:**
- Create: `garbage_time.py`
- Modify: `lineup_utils.py` (`extract_stints_detailed`, `extract_stints`)
- Test: `tests/test_garbage_time.py`

**Interfaces:**
- Produces:
  - `garbage_time.GT_WP = 0.005`, `garbage_time.GT_MARGIN = 15`
  - `garbage_time.flags(margins, secs_left, wp_fn) -> np.ndarray[bool]`: per row, True from the first qualifying row to the end. `margins`: team-A margin after each row; `secs_left`: seconds left as the model expects; `wp_fn(margins, secs_left) -> np.ndarray` team-A win probability.
  - `garbage_time.model_wp() -> callable`: returns `lambda m, s: big_moments.wp_batch(m, s, zeros)`; raises `RuntimeError` when `wp_model_utils._load_model()` returns None.
  - `extract_stints_detailed(game_df, lineup_col_a, lineup_col_b, wp=None)` and `extract_stints(..., wp=None)`: every stint dict gains `'gt': 0|1`. `wp=None` → no flagging (all 0). The row at which garbage time starts is a stint boundary (the open stint is flushed; a new stint with the same lineups starts flagged).

- [ ] **Step 1: Failing tests** in `tests/test_garbage_time.py`, using a fake `wp_fn` (e.g. a logistic in margin/sqrt(secs)) so no model file is needed:
  - `test_flags_from_first_qualifying_row` — margins `[0, 10, 16, 18, 20]`, wp_fn returning trailing chance `[.5, .1, .004, .003, .001]` → `[F, F, T, T, T]`.
  - `test_close_finish_not_flagged` — margin 3 with 5 s left, wp 0.001 → all False.
  - `test_flag_is_sticky` — after flagging, margin back to 8 and wp 0.2 → still True.
  - `test_secs_left_zero_never_starts_flag` — a qualifying row at 0 s left does not start the flag.
  - `test_trailing_side_is_either_team` — margin −20 with wp 0.999 (team B leads big) → flagged.
  - `test_model_wp_raises_without_model` — monkeypatch `wp_model_utils._load_model` to return None → `RuntimeError`.
  - `test_stint_split_at_garbage_start` — a game fixture with one unchanged lineup where garbage starts mid-stint → two stints, same lineups, `gt` 0 then 1, points and possessions summing to the unsplit stint's.
  - `test_no_wp_means_no_flags` — `extract_stints_detailed(df, a, b)` → every stint has `gt == 0`, and stints are identical to today's apart from the `gt` key.
- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_garbage_time.py -q` — FAIL.
- [ ] **Step 3: Implement.** In `extract_stints_detailed`, before the walk, compute per row (all rows with a score, not only rows whose lineup parses) the running team-A margin (same running-max score the walk uses) and seconds left (regulation: `2400 − elapsed`; overtime: period seconds left), call `flags(...)` once per game, then in the walk treat the flag as part of the stint key. Seasons with minute-only clocks use the walk's own clock.
- [ ] **Step 4: Run** the new file plus `tests/test_short_stints.py tests/test_lineup_publish.py tests/test_onoff_build.py` — PASS; then the full suite.
- [ ] **Step 5: Commit** `feat: garbage-time flag on lineup stints`.

### Task 2: Python consumers write and drop `gt`

**Files:**
- Modify: `onoff.py` (`season_payload`: `gt` column), `build_onoff.py` (pass `wp=garbage_time.model_wp()`), `calculate_lineups.py` (pass `wp`, drop `gt` stints), `build_impact.py` (`load_season` drops stints with `gt == 1`; `calculate_rapm.py` uses it unchanged)
- Test: `tests/test_onoff_build.py`, `tests/test_build_impact.py`, `tests/test_short_stints.py` or `tests/test_garbage_time.py`

**Interfaces:**
- Consumes: Task 1 `model_wp()`, `wp=` parameter, `gt` field.
- Produces: `docs/data/onoff/{S}.json` `stints.gt` list of 0/1 aligned with the other stint columns.

- [ ] **Step 1: Failing tests:**
  - `test_season_payload_writes_gt` — stints with `gt` 0 and 1 → payload `stints['gt'] == [0, 1]`; a stint dict without `gt` writes 0.
  - `test_load_season_drops_garbage` — an On/Off payload with one `gt: 1` stint → `load_season` returns only the non-garbage stints; a payload without `gt` keeps all.
  - `test_lineups_skip_garbage` — `calculate_lineups` aggregation on stints where one lineup appears only in `gt` stints → that unit is absent; GP counts only games with non-garbage stints.
  - `test_all_garbage_unit_absent` — no NaN/inf in the records when every stint of a unit is garbage.
- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Implement**; `build_onoff.py` and `calculate_lineups.py` call `garbage_time.model_wp()` once per run (so a missing model fails the run before writing).
- [ ] **Step 4: Run** full pytest — PASS.
- [ ] **Step 5: Commit** `feat: garbage time left out of lineups and impact`.

### Task 3: On/Off switch

**Files:**
- Modify: `docs/onoff-core.js` (`computeSplits` option `garbage: false` default; `parseState`/`stateQuery` carry `gt=1` when included), `docs/onoff.js` and `docs/onoff.html` (a checkbox "Include garbage time" in the existing controls, with a link to `about.html#garbage-time`)
- Test: `tests/js/onoff-core.test.js`

**Interfaces:**
- Consumes: `stints.gt` from Task 2 (may be missing → all 0).

- [ ] **Step 1: Failing node tests:**
  - `computeSplits excludes gt stints by default` — a fixture with one `gt: 1` stint → splits, totals, minutes, games and coverage ignore it.
  - `computeSplits with garbage: true equals the unfiltered sums`.
  - `missing gt column counts as 0`.
  - `all-garbage player gives null ratings, no NaN`.
  - `stateQuery/parseState round-trip gt=1`; default state omits it.
- [ ] **Step 2: Run** `node --test tests/js/*.test.js` — FAIL.
- [ ] **Step 3: Implement**; the switch re-renders without reloading data.
- [ ] **Step 4: Run** node and pytest suites — PASS.
- [ ] **Step 5: Commit** `feat: On/Off garbage-time switch`.

### Task 4: Rebuild, validate, document

**Files:**
- Create: `superpowers/reports/2026-12-13-garbage-time-validation.md`
- Modify: `docs/about.html` (new `#garbage-time` section; impact and On/Off sections mention it; every quoted impact constant from the new `index.json`), one short line on `docs/lineups.html`/`docs/lineups.js` and `docs/greatest.html` ("Garbage time excluded" linking to `about.html#garbage-time`), `CLAUDE.md` (On/Off file description gains `gt`; a line for `garbage_time.py`)
- Modify (data): `docs/data/onoff/*`, `docs/data/lineups/*`, `docs/data/impact/*`

- [ ] **Step 1: Before numbers.** Copy the committed `docs/data/impact/`, `docs/data/lineups/` and the current-season RAPM output to the scratchpad.
- [ ] **Step 2: Rebuild** every season locally: `build_onoff.py` (all seasons), `calculate_lineups.py`, `build_impact.py --all`, `calculate_rapm.py`.
- [ ] **Step 3: Stop rule.** Per season, the share of game time flagged (Σ `sec` of `gt` stints / Σ `sec`) must lie in 4–16%, and no stint may be flagged while the margin at its start is under 15. If either fails, stop and report (status BLOCKED with the numbers).
- [ ] **Step 4: Report:** per season share of game time and of games flagged, games never flaggable for lack of score data, flagged games won by the side trailing at the flag and flagged games that came back within 5; impact constants before/after (alpha, replacement measured, points per win, R²); career top 20 before/after; 10 biggest movers (career and single season); current-season RAPM top 10 before/after; players who drop out of the qualified sets; the minute-only-clock note for 2007–2010.
- [ ] **Step 5: About** `#garbage-time`: the rule in plain words ("once the trailing team's chance is under 0.5% and it is down 15 or more, the rest of the game is left out"), the share of game time it removes, what it touches (impact, this season's ratings, Lineups; On/Off switch) and what it does not (box stats, team ratings). Short sentences for phones.
- [ ] **Step 6: Run** pytest and node suites — PASS. Browser check at 390 px (own static server, stop only your PID): On/Off switch on and off for one player, Lineups line, Greatest Players line, one Careers Impact card; no console errors besides the known Cloudflare beacon.
- [ ] **Step 7: Commit** `data: garbage time left out of lineups, On/Off and impact` (data + report + About + page lines + CLAUDE.md).
