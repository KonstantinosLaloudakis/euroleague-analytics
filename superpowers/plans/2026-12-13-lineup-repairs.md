# Lineup Data Repairs Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Repair lineups broken by dropped substitution rows, keep short stints with their real possessions, and rebuild every season's lineups, On/Off and impact ratings with a before/after report.

**Architecture:** A deterministic repair inside `lineup_rebuild._walk` (classify each player by his own next row after a run of substitution rows), a no-floor stint rule in `lineup_utils.extract_stints_detailed` plus `> 0` guards in every per-stint rate, then the existing rebuild recipe (CLAUDE.md rollover step 7) run for all seasons.

**Tech Stack:** Python 3 (pandas, numpy, scikit-learn Ridge), vanilla JS (`docs/onoff-core.js`, `node --test`), pytest.

**Spec:** `superpowers/specs/2026-12-13-lineup-repairs-design.md` (its "Settled after the builder check" section overrides earlier text)

## Global Constraints

> Superseded: the inference repair was replaced by late-row placement — see the spec's 'Settled after the Task 1 diagnosis' section.

- Substitution group = a run of consecutive IN/OUT rows in the walk's chronological order (never "same clock").
- Classification by a player's own next row after the group: event or OUT → **on**; IN → **off**; no further row → **unknown**. Unknown players are never moved.
- 5 + k players: remove the **off** players only if exactly k are off. 5 − k: add the team's off-court players classified **on** only if exactly k are. Otherwise break as today. Both sides checked independently.
- The minutes guard (`GUARD_SECONDS` = 120 against official minutes) runs unchanged after a repair; never relaxed.
- Every stint with at least one row is kept with raw possessions FGA + 0.44 × FTA + TO − OREB (no floor, no minimum; may be fractional, zero or negative). Aggregates sum raw possessions; any per-stint rate uses only stints with possessions > 0.
- No file-shape change (`poss` stays a number).
- `build_impact.py --all` is local-only and the only run that recomputes alpha, replacement and points per win.
- No hardcoded season years in scripts; commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; stage named files only; never touch `analysis/`.

## Review Focus

1. Points conservation: in a game valid all game, the stints' points add up to the final score (they don't today when a one-free-throw stint is dropped). (Task 2 test `test_stint_points_add_up_to_final_score`.)
2. A repair that would contradict official minutes is still blanked by the guard. (Task 1 test `test_repair_rejected_by_minutes_guard`.)
3. Minute-only clocks (2007–2010): the repair uses consecutive substitution rows, not equal clocks. (Task 1 test `test_repair_group_is_consecutive_sub_rows`.)
4. A lineup or On/Off unit whose summed possessions are 0 or negative → no division error, no NaN in JSON. (Task 2 tests `test_lineup_zero_poss_no_rating`, node test in `tests/js/onoff-core.test.js`.)
5. A stint with possessions ≤ 0 in the RAPM fit → excluded, no inf or NaN in ratings. (Task 2 test `test_fit_rapm_skips_nonpositive_poss`.)

---

### Task 1: Repair dropped substitution rows

> Superseded: the inference repair was replaced by late-row placement — see the spec's 'Settled after the Task 1 diagnosis' section.

**Files:**
- Modify: `lineup_rebuild.py` (`_walk`, `rebuild_game`, `rebuild_season` stats), `build_lineups.py` (summary line gains repairs)
- Test: `tests/test_lineup_rebuild.py`

**Interfaces:**
- Produces: `rebuild_game` stats gain `repairs` (int: substitution groups repaired); `rebuild_season` summary gains `repairs` (sum) and `repaired_games` (games with ≥ 1 repair that end valid all game).
- `_walk(rows, clocks, starters, names, cutoff, rosters)` where `rosters = {team: set(keys on that team's box score)}` (needed to add players).

- [ ] **Step 1: Failing tests** (game fixtures like the existing ones in the file):
  - `test_repair_missing_out` — team A: IN X with no OUT (side 6); starter S's next own row is an IN later → S removed at that group; game valid all game; `repairs == 1`.
  - `test_repair_missing_in` — OUT S with no IN (side 4); bench player Y has a shot later before any IN of his → Y added; valid all game.
  - `test_repair_ambiguous_breaks` — side 6, two players classified off → game breaks at that point as today (`valid_all_game` False, `repairs == 0`).
  - `test_repair_unknown_not_moved` — side 6, the only off-candidate has no further row → breaks.
  - `test_repair_rejected_by_minutes_guard` — repair succeeds but the repaired lineup gives a player > official minutes + 120 s → blanked by the guard.
  - `test_repair_group_is_consecutive_sub_rows` — minute-only clock (all rows MARKERTIME at minute precision): group = the consecutive IN/OUT run, repair applied there.
  - `test_valid_games_unchanged_by_repair` — an existing valid fixture produces identical output.
- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_lineup_rebuild.py -q` — FAIL.
- [ ] **Step 3: Implement** the repair at the end of each substitution group in `_walk`, per the Global Constraints; count repairs; keep `broken` semantics for unresolved groups.
- [ ] **Step 4: Run** the file and the full suite — PASS. Run `build_lineups.py --season <current>` into the normal cache and report the summary line before and after (games valid all game, repairs).
- [ ] **Step 5: Commit** `feat: repair dropped substitution rows in the lineup rebuild` (code and tests only; no data).

### Task 2: Keep short stints

**Files:**
- Modify: `lineup_utils.py` (`extract_stints_detailed`), `impact.py` (`fit_rapm`), `calculate_lineups.py`, `onoff.py` / `build_onoff.py` (if they filter or floor), `docs/onoff-core.js` (if needed), any other reader of stints found by `grep -rn "extract_stints\|'poss'\|\.poss" --include=*.py --include=*.js` outside `analysis/`
- Test: `tests/test_lineup_publish.py` (or a new `tests/test_short_stints.py`), `tests/test_impact.py`, `tests/js/onoff-core.test.js`

**Interfaces:**
- `extract_stints_detailed` keeps every stint with ≥ 1 row; `poss` = raw value (float). `extract_stints` unchanged apart from inheriting this.

- [ ] **Step 1: Failing tests:**
  - `test_short_stint_kept_with_fractional_poss` — substitution between two free throws → a stint with `poss == 0.44` and 1 point exists.
  - `test_stint_points_add_up_to_final_score` — a valid fixture game: Σ stint `pts_a`/`pts_b` == final score.
  - `test_nonpositive_poss_stint_kept` — a stint with only an offensive rebound row → kept with `poss == -1.0`, its seconds and events.
  - `test_fit_rapm_skips_nonpositive_poss` — `impact.fit_rapm` on stints including poss 0 and −1 → finite ratings equal to the fit without them.
  - `test_lineup_zero_poss_no_rating` — `calculate_lineups` aggregation where a unit's possessions sum ≤ 0 → no exception, no NaN/inf in output (unit filtered by the existing minimums).
  - node: On/Off aggregate with total possessions ≤ 0 → ratings null, no NaN.
- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Implement**: remove the `poss >= 1` filter and the `max(poss, 1)` floor; add `> 0` guards where a per-stint rate is formed; audit every consumer from the grep and list each in the report with what (if anything) changed.
- [ ] **Step 4: Run** full suites — PASS.
- [ ] **Step 5: Commit** `fix: keep short stints with their real possessions`.

### Task 3: Rebuild every season and report

**Files:**
- Create: `superpowers/reports/2026-12-13-lineup-repairs-validation.md`
- Modify: `docs/about.html` (`#impact` constants; the Limits line's lineup coverage "about 90–98%"; any other number the rebuild changes), `CLAUDE.md` only if a stated number changes
- Modify (data): `docs/data/lineups/*`, `docs/data/onoff/*`, `docs/data/impact/*`

- [ ] **Step 1: Before numbers.** From the committed `docs/data/` files and by running `main`'s code (`git worktree add` into a scratch folder outside the repo, or `git stash`-free equivalent) for: per season games valid all game, game time with a lineup, Σ stint points vs Σ box-score points, Σ possessions.
- [ ] **Step 2: Rebuild**: `build_lineups.py --all`, `calculate_lineups.py`, `build_onoff.py`, `build_impact.py --all`.
- [ ] **Step 3: Report** before/after: per-season table (valid all game %, repairs, repaired games, lineup game time %, points in stints / box points, possessions), impact constants (alpha, replacement measured, points per win and R²), all-time career top 20 before/after, the 10 biggest movers (career and single season), current-season RAPM top 10 before/after. Update About's numbers from the new files.
- [ ] **Step 4: Run** suites — PASS; browser check at 390 px: Greatest Players, one Careers Impact card, On/Off for a player, Lineups for the current season (own server, stop only your PID).
- [ ] **Step 5: Commit** `data: lineups, On/Off and impact rebuilt with repairs` (data + report + About).
