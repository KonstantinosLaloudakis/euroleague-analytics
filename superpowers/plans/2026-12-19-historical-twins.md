# Historical Twins Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** For every player-season with 15+ GP and 10+ MPG since 2007-08, find the 5 most similar seasons by other players (completed seasons only) and show them in a "Historical twins" card on Careers pages.

**Architecture:** `twins.py` holds pure pandas/numpy helpers (season profiles, within-season z-scores, distances, twin lists); `build_twins.py` reads `data_cache/player_games_*.csv`, writes one JSON per player plus an index under `docs/data/twins/`, and runs in Phase 2 of `refresh_all.py`. The Careers page loads `docs/data/twins/{code}.json` lazily and renders a card through pure helpers in `docs/twins-core.js`.

**Tech Stack:** Python 3.12 (pandas, numpy, pytest), vanilla JS (node:test), static HTML.

**Spec:** `superpowers/specs/2026-12-19-historical-twins-design.md`

## Global Constraints

- Eligible season: GP >= 15 and minutes per game >= 10 (GP = games with minutes > 0, summed over all teams and phases of that season).
- Profile features, in this order: per-40 `pts, fg2a, fg3a, fta, oreb, dreb, ast, tov, stl, blk, pf, fd`; shrunk `fg2_pct, fg3_pct, ft_pct`; `mpg`. 16 features, equal weights.
- Shrinkage: pct = (made + k × season league rate) / (att + k), k = 50 for 2P, 50 for 3P, 30 for FT; league rate = season's summed made / summed attempts over that season's eligible rows.
- Z-scores within each season over its eligible rows; a feature whose SD is 0 or undefined in a season gets z = 0 for every row of that season.
- Distance: Euclidean on z-scores. D = median distance over 20,000 random pairs (numpy `default_rng(0)`) of candidate seasons. Score = max(0, round(100 × (1 − d / D))).
- Candidates: eligible seasons whose season is in `season_config.COMPLETED_SEASONS`, never the queried player's own seasons. Queries: every eligible season (completed and current).
- Each list: the 5 closest distinct players, each represented by their closest season; ordered by distance ascending, ties by (season, code) ascending.
- Season keys in JSON are the start year as a string ("2022"); season labels use `season_config.season_label`-style "2022-23" on the page.
- No hardcoded season years in scripts (`tests/test_no_hardcoded_season.py`).
- Names: `player_career_stats.json` name for the code when present, else the latest `player_name` in the box scores.
- Plans/specs live in `superpowers/`, never `docs/`. Do not commit generated `docs/data/twins/` files from local runs (CI writes them; the local current-season CSV is missing or stale).

## Review Focus

- A player traded mid-season (rows for two teams) is one season profile; `team` is the teams in first-seen order joined with "/". (Task 1 test.)
- Early season: the current season has no eligible rows, or one: no crash, no NaN in output, that season simply absent. (Task 1 test.)
- A feature constant within a season (SD 0) must not produce NaN/inf distances. (Task 1 test.)
- A player with no eligible season gets no file, and a stale file for him is removed; the Careers card stays hidden. (Task 2 and Task 3 tests.)
- A twin whose code has no career page renders as plain text, not a broken link. (Task 3 test.)

---

### Task 1: Pure twin helpers (`twins.py`)

**Files:**
- Create: `twins.py`
- Test: `tests/test_twins.py`

**Interfaces:**
- Produces:
  - `FEATURES: list[str]` (16 names, order above), `MIN_GP = 15`, `MIN_MPG = 10`, `PRIORS = {'fg2': 50, 'fg3': 50, 'ft': 30}`, `TOP = 5`, `PAIR_SAMPLE = 20000`.
  - `season_profiles(games: pd.DataFrame) -> pd.DataFrame` — input has `player_games.COLUMNS`; output one row per eligible (player_id, season): columns `player_id, season, name, team, gp, mpg, ppg, rpg, apg` plus `FEATURES`.
  - `zscores(profiles: pd.DataFrame) -> np.ndarray` — shape (rows, 16), within-season z, SD-0 → 0.
  - `pair_scale(Z: np.ndarray, candidate_mask: np.ndarray) -> float` — the D above.
  - `find_twins(profiles, Z, candidate_mask, D) -> dict[tuple[str, int], list[dict]]` — key (player_id, season) for every row; value list of up to 5 `{code, season, team, score, distance}` sorted as in Global Constraints.

- [ ] **Step 1: Write failing tests in `tests/test_twins.py`** with a small synthetic games frame (helper `_games(rows)` building `player_games.COLUMNS` rows; minutes 30 per game unless set):
  - `test_profile_eligibility`: a player with 14 games is dropped; one with 15 games at 9.9 MPG is dropped; one with 15 at 10.0 is kept.
  - `test_profile_sums_teams_and_joins_names`: 10 games for 'AAA' then 10 for 'BBB' in one season → one row, `gp == 20`, `team == 'AAA/BBB'`.
  - `test_per40_and_shrinkage`: 20 games, 30 min, 10 pts each → `pts == 40/30*10` (≈13.33); 2P 5/10 with league rate 0.5 gives `fg2_pct == 0.5`; a player 1/1 on 3P with league 0.35 gives `(1 + 50*0.35)/(1+50)`.
  - `test_zscores_within_season_and_constant_feature`: two seasons with different means → each season's column means are 0; a feature identical for all rows of a season → all zeros, no NaN.
  - `test_single_row_season_no_nan`: a season with one eligible row → its z row is all zeros.
  - `test_find_twins_excludes_self_and_current_and_dedupes`: player P has seasons in two completed seasons; Q has two completed seasons, one nearly identical to P's; R is only in the current season → P's list never contains P or R; Q appears once, with its closer season; R's own query still gets twins from completed seasons.
  - `test_score_formula`: with a hand-built Z and D = 4.0, a twin at distance 1.0 scores 75 and one at 5.0 scores 0.

- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_twins.py -q` — expected: fails (module missing).

- [ ] **Step 3: Implement `twins.py`** (no file I/O; `COMPLETED_SEASONS` is passed in through `candidate_mask`, not imported here). Use numpy vectorised distances per query row (3–4k rows: a full (n × n) matrix is fine). `pair_scale` samples indices from the candidate rows only.

- [ ] **Step 4: Run** the tests — expected: all pass.

- [ ] **Step 5: Commit** `git add twins.py tests/test_twins.py && git commit -m "feat: season profile and twin helpers"` (with the Co-Authored-By trailer).

### Task 2: Build script and pipeline (`build_twins.py`)

**Files:**
- Create: `build_twins.py`
- Modify: `refresh_all.py` (Phase 2 list, right after the `build_big_moments.py` entry, same shape as its neighbours), `CLAUDE.md` (Phase 2 line; a Key Data Files bullet for `docs/data/twins/`; one line in the annual rollover noting that last season joins the candidate pool, so most twin files change once)
- Test: `tests/test_build_twins.py`

**Interfaces:**
- Consumes: Task 1 (`season_profiles`, `zscores`, `pair_scale`, `find_twins`, constants).
- Produces: `build(csv_glob='data_cache/player_games_*.csv', career_path=<OUT_FULL from fetch_player_career_stats>, out_dir='docs/data/twins', completed=COMPLETED_SEASONS) -> dict` report `{'players': int, 'written': int, 'unchanged': int, 'removed': int, 'seasons': list[int]}`. Files:
  - `{out_dir}/{code}.json`: `{"code": code, "seasons": {"<S>": {"team", "gp", "mpg", "line": {"ppg","rpg","apg"}, "twins": [{"code","name","season","team","score","line": {"ppg","rpg","apg"}}]}}}` — numbers rounded to 1 decimal, `score` int, `season` int.
  - `{out_dir}/index.json`: `{"min_gp", "min_mpg", "priors", "features", "top", "scale_d" (2 decimals), "seasons": [all seasons with eligible rows], "candidate_seasons": [...]}`.
  - Compact JSON (`separators=(',', ':')`, `ensure_ascii=False`), written only when bytes change; `*.json` files other than `index.json` whose code has no eligible season are deleted.

- [ ] **Step 1: Write failing tests** in `tests/test_build_twins.py` using `tmp_path` CSVs (two completed seasons + one current season, 4–5 players) and a tiny career JSON:
  - `test_build_writes_player_files_and_index`: files exist for every player with an eligible season; index lists seasons and `scale_d > 0`; a twin's `name` comes from the career JSON when present, else the CSV.
  - `test_build_prunes_and_is_idempotent`: a pre-existing `ZZZ.json` is removed, `index.json` kept; a second run reports `written == 0`.
  - `test_build_no_current_season_rows`: with the current-season CSV absent, build still succeeds and current-season keys are absent.
- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_build_twins.py -q` — expected: fails.
- [ ] **Step 3: Implement `build_twins.py`** with a `__main__` that calls `build()` and prints the report in one line, exit 0. Read CSVs with `dtype=player_games.DTYPES`.
- [ ] **Step 4: Run** the new tests plus `tests/test_no_hardcoded_season.py` — expected: pass. Then run `.venv/Scripts/python.exe build_twins.py --help`-free: just `.venv/Scripts/python.exe build_twins.py` locally to confirm it runs on real data (copy `data_cache/player_games_2026.csv` from the main checkout if missing); check a known pair, e.g. Larkin 2019 lists De Colo or Keenan Evans. Do **not** commit `docs/data/twins/`.
- [ ] **Step 5: Commit** script, test, `refresh_all.py`, `CLAUDE.md`.

### Task 3: Careers card (`docs/twins-core.js`, `player.js`, About)

**Files:**
- Create: `docs/twins-core.js`, `tests/js/twins-core.test.js`
- Modify: `docs/player.js` (a `loadTwinsCard(code)` call next to `loadImpactCard(code)`, not awaited, plus a `<div id="twins-card" hidden></div>` placeholder after the impact card in the content HTML), `docs/player.html` (script tag before `player.js`), `docs/about.html` (an entry in the Careers / player section: what is compared, the 0–100 scale meaning "100 = identical profile, 0 = as different as two random seasons", 15 GP / 10 MPG, completed seasons only, one season per twin player)
- Test: `tests/js/twins-core.test.js`

**Interfaces:**
- Consumes: Task 2's file shape. `PlayerNames.full`, `PlayerLinks.url(null, {code})`, `TeamLogos` are available on the page.
- Produces (UMD like `docs/career-data.js`: `window.TwinsCore` and `module.exports`):
  - `seasonsWithTwins(file) -> number[]` — season start years that have ≥1 twin, newest first.
  - `defaultSeason(file) -> number|null` — the newest of those.
  - `seasonLabel(y) -> string` — `2022` → `"2022-23"`, `2009` → `"2009-10"`.
  - `rows(file, season) -> [{code, name, label, team, score, line}]` in file order.

- [ ] **Step 1: Write failing node tests**: default season is the newest with twins (a newer season with an empty list is skipped); `null` for a file with no seasons; labels as above; `rows` preserves order and labels each twin season.
- [ ] **Step 2: Run** `node --test tests/js/twins-core.test.js` — expected: fails.
- [ ] **Step 3: Implement `twins-core.js`, then the card in `player.js`**: fetch `data/twins/{code}.json` (404 or error → leave hidden); a season `<select>` (newest first, default `defaultSeason`); 5 rows: linked name when `PlayerLinks.url(null, {code})` is truthy else plain text, season label, team, score, "PPG / RPG / APG" line; one explainer line under the title. Match the existing Careers cards' markup and classes; phones at 390 px must not scroll horizontally.
- [ ] **Step 4: Run** `node --test tests/js/*.test.js` and the full pytest suite — expected: all pass. Check in a browser (local server over `docs/`, with twins data generated locally by Task 2's command, not committed): a long career (e.g. code `003469`), a player with no eligible season (card hidden), the season switch, and 390 px width.
- [ ] **Step 5: Commit** JS, test, HTML, About.
