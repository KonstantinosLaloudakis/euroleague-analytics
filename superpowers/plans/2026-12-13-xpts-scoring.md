# xPTS Scoring Check and Expected Free Throws Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A reusable scoring check for the xPTS model, and expected free throws in the game expected margin if the check says it predicts better.

**Architecture:** Pure evaluation helpers in `xpts_eval.py`, a local `evaluate_xpts.py` that writes a report; then (conditional) a small change in `shot_games.py` / `build_shot_quality.py` and a rebuild.

**Tech Stack:** Python 3 (pandas, numpy), pytest; vanilla JS only for copy on About.

**Spec:** `superpowers/specs/2026-12-13-xpts-scoring-design.md`

## Global Constraints

- Never use the shot file's FASTBREAK, SECOND_CHANCE or POINTS_OFF_TURNOVER flags (set only on made shots).
- Leave-one-season-out: the held-out season contributes nothing to its own rates.
- Regular season = phases RS and TS.
- Expected free throws = FTA × league free-throw percentage that season (Σ ftm / Σ fta over all that season's games, all phases).
- Decision rule (verbatim from the spec): adopt expected free throws if its pooled first-half → second-half correlation (margin) is at least the current measure's and it wins in at least half the seasons.
- No hardcoded season years in scripts (`tests/test_no_hardcoded_season.py`).
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; stage named files only; never touch `analysis/`.

## Review Focus

1. A season with too few regular-season games per team to split (current season early) → skipped by the predictive check, not an error. (Task 1 test `test_half_split_skips_short_team_seasons`.)
2. A bin with no attempts in the other seasons → falls back to the value's make rate, never NaN in log loss. (Task 1 test `test_loso_rates_fall_back_for_unseen_bins`.)
3. A season with zero free-throw attempts in the box file (corrupt) → league % falls back, no division by zero. (Task 2 test `test_league_ft_pct_zero_attempts`.)
4. The CI default run still writes the current season's games file with expected free throws. (Task 2 builder test.)

---

### Task 1: Scoring check

**Files:**
- Create: `xpts_eval.py`, `evaluate_xpts.py`, `tests/test_xpts_eval.py`
- Create (report): `superpowers/reports/2026-12-13-xpts-scoring-check.md`

**Interfaces:**
- Consumes: `build_shot_quality.load_season`, `season_xpts`, `pooled_counts`, `load_team_games`; `shot_games.game_rows`, `team_games`; prepared shot columns `value, sector, dbin, zone, made, reliable, d`.
- Produces (`xpts_eval.py`):
  - `loso_rates(counts_by_season, season) -> DataFrame[value, sector, dbin, rate]` (rates from every other season).
  - `shot_scores(made, prob) -> {log_loss, brier, n}` (probabilities clipped to [1e-6, 1 − 1e-6]).
  - `half_split(team_games, measure) -> DataFrame[season, team, first, second_margin, second_win]` (games ordered by date then gamecode within each team-season, RS + TS only; team-seasons with fewer than 6 games skipped).
  - `league_ft_pct(box) -> float` (Σ ftm / Σ fta; 0.75 if fta is 0).

- [ ] **Step 1: Failing tests** in `tests/test_xpts_eval.py`: `test_loso_rates_exclude_held_out_season`, `test_loso_rates_fall_back_for_unseen_bins`, `test_shot_scores_perfect_and_coin` (coin flip at 0.5 gives log loss ln 2 and Brier 0.25), `test_half_split_orders_by_date`, `test_half_split_skips_short_team_seasons`, `test_league_ft_pct`.
- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Implement** `xpts_eval.py`, then `evaluate_xpts.py` (local, reads every season like `build_shot_quality.py --all`, writes the report): part 1 per-shot held-out scores for the current bins vs the two baselines, per season and pooled; part 2 the predictive table (pooled r for actual margin, current expected margin, expected margin with expected free throws, both vs second-half margin and win share; seasons won by each). Apply the decision rule and state the verdict in the report's first lines.
- [ ] **Step 4: Run** tests and full suites — PASS; run `evaluate_xpts.py`.
- [ ] **Step 5: Commit** `feat: xPTS scoring check` (code, tests, report).

### Task 2: Expected free throws (only if Task 1's verdict adopts it)

**Files:**
- Modify: `shot_games.py`, `build_shot_quality.py`, `tests/test_shot_games.py`, `tests/test_build_shot_quality.py`, `docs/about.html`, `superpowers/reports/2026-12-13-expected-standings-validation.md`, `CLAUDE.md` (if it states the formula)
- Modify (data): `docs/data/shots/games/*.json`, `docs/data/shots/index.json`

**Interfaces:**
- `team_games(box)` gains column `fta`. `game_rows(shots, tg, ft_pct)`: `hx/ax` = Σ xPTS + fta × ft_pct. Games files gain `ft_pct` (3 decimals).

- [ ] **Step 1: Failing tests:** `test_game_rows_expected_free_throws` (home fta 10, ft_pct 0.8 → adds 8.0, not ftm), `test_league_ft_pct_zero_attempts`, a builder test that the default run writes `ft_pct` in the current season's games file.
- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Implement**; run `build_shot_quality.py --all` (season files and `players.json` must not change; a, b and `win_fit` change); update About's formula and plain-words numbers (even battle, +5 edge at home / neutral, shot-battle winner share, the shots / free throws / location split) from the new `index.json`, and the validation report.
- [ ] **Step 4: Run** suites — PASS; browser check About `#shot-quality` and one Replay card at 390 px (own server, stop only your PID).
- [ ] **Step 5: Commit** `feat: expected free throws in the shot battle` (code, tests, docs) and `data: shot battle with expected free throws`.
