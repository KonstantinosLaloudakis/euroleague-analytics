# Expected Standings and Steals Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Per-game shot battle (expected points per team) since 2007-08, a win-probability model on the expected margin, expected standings, steals, and their display on Shot Quality, Replay and Recap.

**Architecture:** Pure helpers in a new `shot_games.py`; `build_shot_quality.py` (which already gives every shot its xPTS) writes `docs/data/shots/games/{S}.json` and extends `index.json`. A small shared browser module `docs/shot-battle.js` (verdict text + lazy loader) serves Replay, Recap and the Shot Quality page's new Games tab.

**Tech Stack:** Python 3 (pandas, numpy, scipy), vanilla JS (UMD core modules, `node --test`), pytest.

**Spec:** `superpowers/specs/2026-12-13-expected-standings-design.md`

## Global Constraints

- Team expected points in a game = Σ xPTS of its field goals + its actual free throws made (box-score `ftm`).
- Expected margin is the home view: home expected points − away expected points.
- P(home wins) = 1 / (1 + e^(−b × expected margin)), one coefficient b, **no intercept**, fitted by maximum likelihood on every game with shot data since 2007-08 (all phases). Away = 1 − home. `--all` fits and stores b in `index.json` `constants.win_b`; the default run reads it.
- Expected standings: **regular season (phase `RS`) only**. Expected wins = Σ win probabilities.
- Steal = a game won by the team with the lower expected margin; ranked by the winner's expected margin, most negative first. Per season top 25 (all phases); all-time top 50.
- A game enters only when both teams have shot rows; skipped games are counted.
- Copy must say the model sees only where field goals were taken (no turnovers, offensive rebounds or free-throw trips).
- Phone (390 px): in the standings table, rank, team, W and xW visible without horizontal scrolling.
- Names via `docs/names.js`, logos via `docs/team-logos.js` (`TeamLogos.html`), team names from `docs/constants.js` `TEAM_NAMES` with the finder index `names` fallback (as `shotquality.js` already does).
- No hardcoded season years in scripts (`tests/test_no_hardcoded_season.py`).
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; never touch the untracked `analysis/` folder; stage named files only.

## Review Focus

1. Early current season (a few rounds): standings with 1–3 games per team and no steals → valid JSON, page shows an empty-state line, nothing throws. (Task 1 test `test_standings_and_steals_with_few_games`; Task 4 core test.)
2. A game where only one team has shot rows → excluded from games, counted as skipped. (Task 1 test `test_game_rows_needs_both_teams`.)
3. Default run with an `index.json` that has no `win_b` yet → exits 0, writes no games file, says so. (Task 2 test `test_default_run_without_win_b_skips_games`.)
4. Replay opened on a game with no row (missing file or missing game) → card stays hidden, no console error. (Task 5 core test `cardHtml(null)` returns `''`; browser check.)
5. Play-in (`PI`), playoff (`PO`) and Final Four (`FF`) games stay out of standings but appear in steals. (Task 1 test `test_standings_regular_season_only`.)

---

### Task 1: Pure per-game helpers

**Files:**
- Create: `shot_games.py`
- Test: `tests/test_shot_games.py`

**Interfaces:**
- Consumes: a shots frame with `Gamecode` (int), `team`, `pts`, `xpts` (as `build_shot_quality.season_xpts` returns); a player_games frame (`player_games.DTYPES`; columns `gamecode, team, opp, home, phase, round, team_pts, ftm`).
- Produces:
  - `team_games(box) -> DataFrame[gamecode, team, opp, home, phase, round, pts, ftm]` one row per team-game (`pts` = `team_pts`, `ftm` summed over players).
  - `game_rows(shots, tg) -> (DataFrame, int)`: one row per game with shot data for both teams, columns `gc, phase, round, home, away, hp, ap, hx, ax, hfga, afga, hq, aq, hm, am` (`hx/ax` = Σxpts + ftm; `hq` = Σxpts/fga; `hm` = (Σ shot pts − Σxpts)/fga), and the number of skipped games.
  - `win_prob(margin, b)` (scalar or array).
  - `fit_win_b(margins, home_won) -> float` (MLE, no intercept; `scipy.optimize.minimize_scalar` on the negative log-likelihood, bounded 0.001–2).
  - `fit_summary(games, b) -> {b, n, log_loss, shot_winner_won}` (`shot_winner_won` = share of games with |expected margin| > 0 won by the side with the higher expected margin).
  - `standings(games, b) -> list[dict]` RS only: `team, gp, w, xw, diff, margin, xmargin` (per-game margins), sorted by `diff` desc.
  - `steals(games, b, n, season=None) -> list[dict]`: `season, gc, phase, round, winner, loser, wp, lp, wx, lx, xmargin, p` (winner's expected margin, negative; winner's win probability), most negative first, at most n.

- [ ] **Step 1: Write the failing tests** in `tests/test_shot_games.py`, with small hand-built frames:
  - `test_team_games_sums_ftm` — two players of one team (ftm 3 and 4) → one row with `ftm == 7`, `pts == team_pts`.
  - `test_game_rows_expected_points_include_free_throws` — home 2 shots xpts 1.0 and 0.5, pts 2 and 0, ftm 5 → `hx == 6.5`, `hfga == 2`, `hq == 0.75`, `hm == 0.25`.
  - `test_game_rows_needs_both_teams` — a game with shots for home only → not in rows; skipped == 1.
  - `test_win_prob_symmetric` — `win_prob(0, 0.1) == 0.5`; `win_prob(5, 0.1) + win_prob(-5, 0.1) == 1`.
  - `test_fit_win_b_recovers_slope` — 4,000 synthetic games, margins ~ N(0, 10), outcomes drawn with b = 0.12 (seeded) → fitted within 0.02.
  - `test_standings_regular_season_only` — RS, PI, PO games → only RS counted in `gp`; `w` from actual points; `xw` = Σ win_prob.
  - `test_steals_ranked_by_winner_expected_margin` — three games where the winner had expected margins −8, −2, +4 → steals are the −8 then −2 games; `xmargin == -8` first; the +4 game absent; a PO steal included with its phase.
  - `test_standings_and_steals_with_few_games` — one game, no steal → standings two rows with `gp == 1`, steals `[]`.
- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_shot_games.py -q` — FAIL (module missing).
- [ ] **Step 3: Implement** `shot_games.py` with the signatures above. Round floats in the helpers' dict outputs: points 1 decimal, per-shot values 3 decimals, probabilities 3 decimals, `xw` 1 decimal. JSON-safe (no NaN).
- [ ] **Step 4: Run** the test file — PASS; full `pytest tests/ -q` — PASS.
- [ ] **Step 5: Commit** `feat: shot_games per-game shot battle helpers`.

### Task 2: Build the games files

**Files:**
- Modify: `build_shot_quality.py`
- Test: `tests/test_build_shot_quality.py`

**Interfaces:**
- Consumes: Task 1 functions; existing `load_season`, `season_xpts`, `build_all`, `build_current`, `build_index`, `stored_constants`, `write_if_changed`.
- Produces:
  - `docs/data/shots/games/{S}.json` = `{season, skipped, games: [game rows as dicts, plus p = home win prob], standings: [...], steals: [top 25]}`.
  - `index.json`: `games_seasons` (seasons with a games file), `steals_all` (top 50 over every games file on disk, each row with `season`), `constants.win_b` and `constants.win_fit` (`fit_summary`).
  - `GAMES_DIR = os.path.join(OUT_DIR, 'games')`-style path derived from `out_dir` (tests pass a tmp `out_dir`).

- [ ] **Step 1: Failing tests** (fixtures like the existing builder tests):
  - `test_all_writes_games_files_and_win_b` — `--all` on two fixture seasons → `games/{S}.json` for each, `constants.win_b > 0`, `win_fit.n == number of games`, `index.games_seasons` lists both.
  - `test_default_run_reuses_stored_win_b` — default run after `--all` leaves `constants.win_b` unchanged and rewrites the current season's games file.
  - `test_default_run_without_win_b_skips_games` — index without `win_b` → exit 0, no `games/` file written, a printed note.
  - `test_steals_all_spans_seasons` — a steal in each fixture season → `steals_all` has both, ordered by `xmargin`.
- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Implement.** Read player_games once more per season for `team_games` (a small `load_team_games(season, root, cache_dir)` next to `load_season`). `build_all`: after computing each season's xPTS frame, collect `game_rows`; fit b over all seasons' rows (home won = `hp > ap`); write each games file; add `win_b`/`win_fit` to constants. `build_current`: use stored `win_b`; skip the games file when absent. `build_index`: read `games/*.json` for `games_seasons` and `steals_all` (recompute from the stored game rows with `steals(..., 50)`).
- [ ] **Step 4: Run** the builder tests and the full suite — PASS.
- [ ] **Step 5: Commit** `feat: build_shot_quality writes per-game shot battle files`.

### Task 3: Build every season and validate

**Files:**
- Create: `superpowers/reports/2026-12-13-expected-standings-validation.md`
- Modify (data): `docs/data/shots/games/*.json`, `docs/data/shots/index.json`

- [ ] **Step 1: Run** `.venv/Scripts/python.exe build_shot_quality.py --all`. Existing season files and `players.json` must not change except `built`; if anything else changes, stop and report why.
- [ ] **Step 2: Validate** in the report: b and its meaning (win probability at +1, +5, +10); calibration table (expected margin bins → predicted vs actual win share, n); `shot_winner_won`; log loss vs the 0.693 coin flip; skipped games per season; each season's three biggest over- and under-performers (W − xW); top 10 all-time steals, three spot-checked against the shot CSV and box score; file sizes (gzip).
- [ ] **Step 3: Run** the full suites — PASS.
- [ ] **Step 4: Commit** `data: expected standings and steals for every season` (data + report).

### Task 4: Shared module and the Games tab

**Files:**
- Create: `docs/shot-battle.js` (UMD, global `ShotBattle`), `tests/js/shot-battle.test.js`
- Modify: `docs/shotquality.html`, `docs/shotquality.js`, `docs/shotquality-core.js`, `tests/js/shotquality-core.test.js`, `tests/test_shotquality_page.py`

**Interfaces:**
- Produces (`ShotBattle`): `verdict(row, nameOf) -> string`; `cardHtml(row, nameOf) -> string` (`''` for null); `load(season) -> Promise<{games by gc} | null>` (fetches `data/shots/games/{S}.json` once per season, resolves null on any failure); `EVEN = 2` (expected points).
- Verdict copy: |hx − ax| < 2 → "Even shot battle"; otherwise "{Leader} won the shot battle by {X} expected points", plus " · {Winner} won anyway" when the actual winner differs. X to 1 decimal.
- Produces (`ShotQualityCore`): `standingsRows(file, sort)`, `stealRows(list, phase: 'all'|'RS'|'playoffs')` (`playoffs` = PI, PO, FF).

- [ ] **Step 1: Failing tests:** verdict cases (even, leader won, leader lost), `cardHtml(null) === ''`, `stealRows` phase filter, `standingsRows` default sort `diff` desc; page test: `shot-battle.js` script present on `shotquality.html`, a Games tab, the field-goals-only caveat sentence.
- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Implement** the Games tab (tab order Players / Teams / Games / League; URL `tab=games`): season select (newest first, plus "All seasons" showing `steals_all` only); standings table columns rank, team (logo), W, xW, W − xW, then actual and expected margin per game behind "More columns"; steals list with phase filter, each row linking to `replay.html?season=S&game=GC`; caveat line; empty states for no steals / no file.
- [ ] **Step 4: Run** suites — PASS; browser at 390 and 1280 px (own server, stop only your PID): Games tab for 2007, 2019 (shortened season), 2025, current, All seasons.
- [ ] **Step 5: Commit** `feat: Games tab with expected standings and steals`.

### Task 5: Replay card, Recap line, About, docs

**Files:**
- Modify: `docs/replay.html`, `docs/app.js`, `docs/recap.html`, `docs/recap.js`, `docs/about.html`, `CLAUDE.md`, `tests/test_shotquality_page.py` (or a new `tests/test_shot_battle_pages.py`)

- [ ] **Step 1: Failing tests:** `replay.html` and `recap.html` load `shot-battle.js` before their page script; about.html `#shot-quality` mentions expected standings, steals and the `win_b` value from `index.json` (3 decimals); CLAUDE.md mentions `docs/data/shots/games/`.
- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Implement.** Replay: a "Shot quality" card next to the existing shot chart (`#shot-chart-card`) with per-team points, expected points, shot quality, shot-making, the verdict and a link to `shotquality.html?tab=games&season=S`; hidden when `ShotBattle.load` gives no row. Recap: the verdict line under each game card's score for the current season (`index.json` `constants.current_season`); silent when missing. About: formula, b and what it means at +5, the field-goals-only caveat, steals definition. CLAUDE.md: Key Data Files gains `docs/data/shots/games/`; rollover step 7's `build_shot_quality.py --all` also refits `win_b`.
- [ ] **Step 4: Run** suites — PASS; browser at 390 px: Replay for a 2007-08 game, a steal from the list, a current-season game; Recap current round; About anchor. No console errors except Cloudflare CORS.
- [ ] **Step 5: Commit** `feat: shot battle on Replay, Recap and About`.
