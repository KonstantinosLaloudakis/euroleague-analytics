# Career-Page Game Logs, Highs and Splits Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every career page gets a game log, career highs and splits, and every player in the player-games table gets a career page.

**Architecture:** A pure Python module (`player_pages.py`) turns player-games rows into per-player game files and box-score season rows; a pipeline script (`build_player_pages.py`) runs it after the career and player-games fetches, writes `docs/data/players/{code}.json`, fills gaps in `player_career_stats.json` and rebuilds the link and search indexes. A pure JS module (`docs/career-games.js`) computes highs and splits in the browser; `docs/player.js` renders three cards from it.

**Tech Stack:** Python 3 + pandas, pytest; vanilla JS, `node --test`.

**Spec:** `superpowers/specs/2026-12-09-career-game-logs-design.md`

**Starting point:** `feat/player-games-table` must be merged into `main` first (it provides `player_games.py`, `player_games.DTYPES` and `data_cache/player_games_{S}.csv`). Rebase `feat/career-game-logs` on that `main` before Task 1.

## Global Constraints

- API season rows are never changed: a (player, season) pair counts as present if the career data has any row for that season; present pairs are never touched.
- Box-score season rows carry `"source": "box"` and the same fields as API rows: `season`, `season_code`, `team_code`, `team_name`, `gp`, `ppg`, `rpg`, `oreb`, `dreb`, `apg`, `spg`, `bpg`, `tpg`, `fg2_pct`, `fg3_pct`, `ft_pct`, `pir` (1 decimal), `fg2_made`, `fg2_att`, `fg3_made`, `fg3_att`, `ft_made`, `ft_att` (2 decimals).
- Traded players: one row per (player, season); team codes joined with `;` in order of first appearance, team names joined with ` / `.
- Phase buckets: Regular season = `RS` + `TS`; Playoffs = `PI` + `PO`; Final Four = `FF`. Other codes appear only under "All" and are reported by the build.
- Alias rule: a box-only code whose `normalize_name` matches an existing career player under a different code is remapped to that code everywhere (games file and gap rows); no new page; listed in the build report.
- The merge is idempotent: running the build twice yields byte-identical outputs.
- Replay links are unconditional: `replay.html?season={S}&game={gc}`.
- Never hardcode a season (`tests/test_no_hardcoded_season.py`). Player names through `PlayerNames`, team logos through `TeamLogos`.
- Per-player file: `{"code", "cols", "seasons": {"<S>": [[...], ...]}}` with `cols` exactly `["gc","date","ph","rd","team","opp","home","won","tp","op","st","min","pts","fg2m","fg2a","fg3m","fg3a","ftm","fta","oreb","dreb","reb","ast","stl","tov","blk","pf","pir","pm"]`; booleans as 1/0; `min` rounded to 2 decimals; rows sorted by date then gamecode.
- The career page's hero and season table must not wait for the game file; if it fails to load, the new cards are absent and nothing else changes.

## Review Focus

1. A player with a page whose API rows skip one season (low GP that year) — expected: only that season is added, marked †, career averages recomputed; other rows byte-identical. (Task 1 test `test_fill_gaps_adds_only_missing_season`.)
2. A traded player missing from the API — expected: one combined row `A;B`, GP = all games, averages over all games. (Task 1 `test_box_season_row_traded`.)
3. A season with zero 3-point attempts — expected: `fg3_pct` is null, not 0 and not a crash; splits show "—". (Task 1 `test_box_season_row_zero_attempts`, Task 3 `splits handles zero attempts`.)
4. Ties for a career high — expected: the most recent game is shown. (Task 3 `careerHighs prefers most recent on tie`.)
5. Game file 404 or old career data without the file — expected: page renders as today, no console error beyond the failed fetch. (Task 4 browser check.)

---

### Task 1: Pure builders — box-score season rows, aliases, gap fill, game files

**Files:**
- Create: `player_pages.py`
- Modify: `fetch_player_career_stats.py` (extract helpers; behaviour unchanged)
- Test: `tests/test_player_pages.py`

**Interfaces:**
- Produces, in `fetch_player_career_stats.py`: `career_summary(seasons: list[dict]) -> dict` (the existing inline career block: GP total, `total_pts/ast/reb/stl`, GP-weighted averages, attempt-weighted percentages), and `build_name_index(players: dict) -> tuple[dict, set]` (normalized name → code, collisions). `fetch_career_stats()` must call both, so its output is unchanged.
- Produces, in `player_pages.py`:
  - `GAME_COLS: list[str]` (the cols list from Global Constraints)
  - `box_season_row(games: pd.DataFrame, season: int, team_names: dict[str, str]) -> dict` — one player's games in one season → a season row with `source: "box"`.
  - `find_aliases(box_codes_names: dict[str, str], career_players: dict) -> dict[str, str]` — box code → existing career code for codes absent from career data whose normalized name matches a career player.
  - `fill_gaps(career_players: dict, games: pd.DataFrame, team_names_by_season: dict[int, dict[str, str]]) -> tuple[dict, list[dict]]` — returns a new players dict (input not mutated) and a report list of added `(code, season)` entries. Adds missing seasons to existing players and full records (`name`, `image: None`, `position: ''`, `nationality: ''`, `seasons` newest first, `career` via `career_summary`) for new players. Recomputes `career` only for touched players.
  - `game_file(code: str, games: pd.DataFrame) -> dict` — the per-player file dict.

- [ ] **Step 1: Write failing tests** in `tests/test_player_pages.py`, with small hand-built DataFrames in `player_games.COLUMNS` shape:
  - `test_career_summary_matches_previous_inline_result`: a two-season fixture gives the same `career` dict as the pre-refactor code (copy the expected values by running the old code once on the fixture).
  - `test_box_season_row_basic`: 2 games, 10 and 20 pts, 3/4 and 1/2 on 2PT → `gp == 2`, `ppg == 15.0`, `fg2_made == 2.0`, `fg2_att == 3.0`, `fg2_pct == 66.7`, `season == '2008-09'`, `season_code == 'E2008'`, `source == 'box'`.
  - `test_box_season_row_traded`: games for `IST` then `LIE` → `team_code == 'IST;LIE'`, `team_name == '<IST name> / <LIE name>'`, `gp` counts both.
  - `test_box_season_row_zero_attempts`: no 3PA → `fg3_pct is None`, `fg3_att == 0.0`.
  - `test_fill_gaps_adds_only_missing_season`: player with API row for 2009 only and games in 2008 and 2009 → 2009 row unchanged (`==` the input row), 2008 row added with `source == 'box'`, seasons ordered `E2009, E2008`, `career['gp']` = API gp + box gp.
  - `test_fill_gaps_new_player`: code absent → record with `image is None`, `position == ''`, one season.
  - `test_fill_gaps_does_not_mutate_input` and `test_fill_gaps_idempotent` (filling the filled output adds nothing; report empty).
  - `test_find_aliases`: box code `TGY` named `MILOŠEVIĆ, STRAHINJA` with career `THY` named `MILOSEVIC, STRAHINJA` → `{'TGY': 'THY'}`; a code already in career data is never aliased.
  - `test_game_file_shape`: `cols == GAME_COLS`, season keys are strings, booleans encoded 1/0, rows sorted by date then gamecode, `min` rounded to 2.

- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_player_pages.py -q` — expected: FAIL (module missing).

- [ ] **Step 3: Extract `career_summary` and `build_name_index`** in `fetch_player_career_stats.py`; then implement `player_pages.py`. Per-game averages: sum / gp. Percentages: made / attempted × 100, 1 decimal, `None` when attempted is 0. Reuse `season_label` and `normalize_name` from `fetch_player_career_stats.py`.

- [ ] **Step 4: Run** `.venv/Scripts/python.exe -m pytest tests/ -q` — expected: all pass, including `tests/test_search_index.py` and `tests/test_no_hardcoded_season.py`.

- [ ] **Step 5: Commit** — `feat: build box-score season rows and per-player game files`.

### Task 2: Pipeline script, indexes, wiring

**Files:**
- Create: `build_player_pages.py`
- Modify: `refresh_all.py` (new step right after "Fetch Player Games"), `CLAUDE.md` (Key Data Files: `docs/data/players/{code}.json`; Phase 1 list)
- Test: `tests/test_build_player_pages.py`

**Interfaces:**
- Consumes: Task 1's functions; `player_games.DTYPES`; `fetch_player_games.schedule_path(season)`; `fetch_player_career_stats.build_name_index`, `build_search_index`/`write_search_index`, `OUT_FULL`, `OUT_INDEX`.
- Produces: `build(players_dir: str, career_path: str, index_path: str, csv_glob: str, schedule_loader) -> dict` returning a report `{'files_written': int, 'files_unchanged': int, 'gap_rows': int, 'new_players': int, 'aliases': dict, 'unknown_phases': list}`; CLI `python build_player_pages.py` uses the real paths and prints the report.

- [ ] **Step 1: Write failing tests** using `tmp_path` and two tiny CSVs:
  - `test_build_writes_game_files_and_fills_gaps`: files exist for every player code; career JSON gains the gap rows; `player_index.json` maps the new player's normalized name to its code; the search index written by the build lists the new player.
  - `test_build_is_idempotent`: second run → `files_written == 0`, career/index files byte-identical.
  - `test_build_skips_unchanged_files`: modification time of an unchanged player's file doesn't change on rerun.
  - `test_build_reports_unknown_phase`: a row with phase `XX` → `'XX' in report['unknown_phases']`.
  - `test_build_applies_alias`: aliased code's games land in the existing code's file; no file for the alias code.
- [ ] **Step 2: Run** the new tests — expected: FAIL.
- [ ] **Step 3: Implement** `build_player_pages.py`. Team names per season from the schedule (`hometeam`/`awayteam` by code), title-cased (builder's call how). Keep the career JSON's `index` list in sync for new players (same fields as existing entries). Write JSON with `ensure_ascii=False, separators=(',', ':')`, the same as the career script. Wire into `refresh_all.py` after "Fetch Player Games".
- [ ] **Step 4: Run** `.venv/Scripts/python.exe -m pytest tests/ -q` — expected: all pass.
- [ ] **Step 5: Commit** — `feat: build per-player game files and fill career gaps in the pipeline`.

### Task 3: Browser module for highs, counters and splits

**Files:**
- Create: `docs/career-games.js`
- Test: `tests/js/career-games.test.js`

**Interfaces:**
- Produces (browser global `CareerGames`, Node `module.exports`, same pattern as `docs/team-logos.js`):
  - `decode(file, season?) -> Game[]` — objects keyed by `file.cols` plus `season` (number); all seasons when `season` is omitted.
  - `phaseBucket(ph) -> 'rs' | 'po' | 'ff' | null`
  - `averages(games) -> {gp, min, pts, reb, ast, stl, blk, tov, pir, fg2_pct, fg3_pct, ft_pct}` — per-game means; percentages from totals, `null` when no attempts.
  - `careerHighs(games) -> {pts, reb, ast, stl, blk, fg3m, pir, min}` each `{value, game}`; tie → latest date.
  - `counters(games) -> {pts20, doubleDoubles}` (double-double: at least two of pts/reb/ast/stl/blk ≥ 10).
  - `splits(games) -> [{group, rows: [{label, key, ...averages}]}]` — groups in this order: `Location` (Home, Away), `Result` (Wins, Losses), `Role` (Starter, Bench), `Phase` (Regular season, Playoffs, Final Four; empty buckets omitted), `Month` (season order Sep→Jun, labels `Oct`…), `Opponent` (one row per code, `key` = code, sorted by GP desc).

- [ ] **Step 1: Write failing tests**: `decode maps cols to objects`, `phaseBucket maps RS TS PI PO FF`, `averages computes per-game means`, `splits handles zero attempts` (fg3_pct null), `careerHighs prefers most recent on tie`, `counters counts double-doubles with stl and blk`, `splits month order runs Sep to Jun`, `splits omits empty phase buckets`.
- [ ] **Step 2: Run** `node --test tests/js/career-games.test.js` — expected: FAIL.
- [ ] **Step 3: Implement** `docs/career-games.js`.
- [ ] **Step 4: Run** `node --test tests/js/*.test.js` — expected: all pass.
- [ ] **Step 5: Commit** — `feat: career-games module for highs, counters and splits`.

### Task 4: Career page cards

**Files:**
- Modify: `docs/player.js`, `docs/player.html` (load `career-games.js` and `team-logos.js` if not already loaded; card styles in the page's style block)
- Test: `tests/test_player_page_cards.py` (static checks)

**Interfaces:**
- Consumes: `CareerGames` (Task 3), `TeamLogos.html(code, {size})`, `PlayerNames`, existing `stat-table`/`card`/`tab-bar` styles.

- [ ] **Step 1: Write failing tests**: `player.html` loads `career-games.js` before `player.js`; `player.js` fetches `data/players/` and contains no hardcoded season year; the season table renders a `†` marker and footnote text "From box scores; not in the official season stats" for `source === 'box'` rows.
- [ ] **Step 2: Run** them — expected: FAIL.
- [ ] **Step 3: Implement** the three cards below the season table, loaded after the main render:
  - **Career highs**: grid of PTS, REB, AST, STL, BLK, 3PM, PIR, MIN with value, "vs"/"@" + opponent logo, date, linked to Replay; counters "20+ point games" and "Double-doubles".
  - **Game log**: season select (newest first, default newest), phase filter buttons Regular season / Playoffs / Final Four / All (hide buttons for empty buckets), sortable columns Date (Replay link), Rd, Opp (logo, "@" when away), Res (`W 95-91`), GS (✓), MIN (`mm:ss`), PTS, 2P (`m-a`), 3P, FT, REB, AST, STL, TOV, BLK, PF, PIR, +/-.
  - **Splits**: scope select Career + each season; one table per group from `CareerGames.splits`, columns GP, MIN, PTS, REB, AST, PIR, 2P%, 3P%, FT%; null → "—"; opponent rows with logos.
  - Tables scroll sideways inside their card; the page must not.
- [ ] **Step 4: Run** `pytest tests/ -q` and `node --test tests/js/*.test.js` — expected: all pass.
- [ ] **Step 5: Commit** — `feat: game log, career highs and splits on career pages`.
- [ ] **Step 6 (controller, browser):** serve `docs/`; check a long career (e.g. the player with the most games), a box-only player, a traded season, at 1440 and 390 widths; no page-level horizontal scroll; 404 on the game file leaves the page as today.

### Task 5: Real data, About, backlog

**Files:**
- Generated: `docs/data/players/*.json`, `docs/data/current/player_career_stats.json`, `player_index.json`, `search_index.json`
- Modify: `docs/about.html`, `superpowers/ui-ux-backlog.md`, `superpowers/feature-ideas.md`

- [ ] **Step 1:** Run `.venv/Scripts/python.exe build_player_pages.py` on the full table; record the report (files, gap rows, new players, aliases, unknown phases) in the task report.
- [ ] **Step 2:** Run a consistency check over players present in both sources: box-score GP and PPG/RPG/APG vs API per season (±0.1). Report the mismatch count and the 10 largest; do not fail on them.
- [ ] **Step 3:** Run both test suites — expected: all pass.
- [ ] **Step 4:** About: add game logs, career highs, splits and the box-score pages (with the † note) to the Careers description. Backlog: move "Players with few games have no career page" to Done. Feature ideas: mark the game logs item built.
- [ ] **Step 5: Commit** generated data and docs — `feat: game files for every player; career pages for players missing from the API`.
