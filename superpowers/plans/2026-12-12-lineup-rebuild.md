# Lineup Rebuild Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build 5-man lineups ourselves from play-by-play substitutions and box-score starters for every season since 2007-08. Then feed them to Lineups, RAPM and On/Off, and extend the Lineups and On/Off pages to all 20 seasons.

**Architecture:**
- A pure module, `lineup_rebuild.py`, and a script, `build_lineups.py`, write `data_cache/pbp_lineups_{S}.csv` in today's format.
- The consumers (`calculate_lineups.py`, `calculate_rapm.py`, `build_onoff.py`) keep reading those files.
- Published per-season outputs persist when a season's CSV is absent, as in CI.
- The Lineups page loads one season at a time.

**Tech Stack:** Python 3 (pandas), vanilla JS, pytest, node --test.

**Spec:** `superpowers/specs/2026-12-12-lineup-rebuild-design.md`. Read it, including "Calls made after the builder check".

## Global Constraints

**Inputs:**
- `data_cache/pbp_{S}.csv`: `PLAYER_ID` has a leading `P` (`P014102`).
- `data_cache/player_games_{S}.csv`: read with `player_games.DTYPES`. Columns `starter`, `minutes`, `player_id` (no `P`), `player_name`, `team`, `home`, `gamecode`.

**Rebuild rules:**
- Seasons: every season in `season_config.ALL_SEASONS` that has both input files (2007 to `CURRENT_SEASON`). Never hardcode a year in scripts (`tests/test_no_hardcoded_season.py`).
- Starters are the box-score `starter` rows. A game without exactly 5 starters for each of 2 teams is skipped.
- Walk rows in `NUMBEROFPLAY` order. `IN` adds and `OUT` removes by player id for `CODETEAM`.
- Side size is checked only at non-substitution rows. The first such row with a side ≠ 5 players breaks the game; it and all later rows get empty lineup cells.
- **Minutes guard:** no player-game in the output may have lineup seconds more than **120 s** above official minutes × 60. Offending games are blanked from the first row whose lineup contains that player onward, then re-checked.
- **Names:** one canonical name per player id per season, used both in `Lineup_{TEAM}` cells and in the `PLAYER` column. Take the box-score `player_name`, falling back to the most common PBP spelling.
- Lineup cells are Python-list strings (`"['A, X', 'B, Y', ...]"`), sorted alphabetically.

**Acceptance (per season, from the build log):**
- games valid all game ≥ **90%** of games with box scores;
- median coverage ≥ **90%**, where coverage is Σ min(lineup, official) ÷ official over player-team-seasons with ≥ **100** official minutes;
- **0** guard hits remaining.

If a season misses: try one repair rule within the guard. If it still misses, ship and report it. Never relax the guard.

**Storage:**
- Past-season CSVs are built locally and never committed.
- Untrack `data_cache/pbp_lineups_2024.csv` and `data_cache/pbp_lineups_2025.csv`.

**Frontend and process:**
- Season labels use `seasonLabel()` from `docs/constants.js`. Load failures use `ErrorState`.
- Phone breakpoint `max-width: 640px`. Text ≥ 11px (`tests/test_text_floor.py`).
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Never touch `analysis/`.

## Review Focus

1. **Overtime games:** period 5+ lasts 300 s. A player's rebuilt minutes in an OT game match official within the guard (Task 1 test).
2. **IN/OUT row with empty `PLAYER_ID` or a `CODETEAM` not among the game's two teams:** ignored without a crash. If the side size goes wrong, the normal break applies (Task 1 test).
3. **A player who enters by `IN` but has no box-score row:** tracked by id, named from PBP, and no crash (Task 1 test).
4. **CI-like run where only the current season's CSV exists:** past seasons' published files and index entries survive untouched (Task 2 test).
5. **Fast season switching on the Lineups page:** the table shows the last-selected season, never a slower earlier response (Task 3 test or guard in code, checked in the browser).

---

### Task 1: Rebuild module and builder script

**Files:**
- Create: `lineup_rebuild.py`, `build_lineups.py`, `tests/test_lineup_rebuild.py`
- Modify: `.gitignore` only if needed (`data_cache/pbp_lineups_*.csv` is already ignored)

**Interfaces:**
- Consumes: `lineup_utils` clock helpers (`_elapsed`, `_parse_clock`, `_period_length`) and `parse_lineup`; `player_games.DTYPES`; `season_config.ALL_SEASONS`, `CURRENT_SEASON`.
- Produces:
  - `lineup_rebuild.player_key(player_id) -> str | None`: strips whitespace and a leading `P`; returns None for blank or NaN.
  - `lineup_rebuild.canonical_names(pbp: pd.DataFrame, box: pd.DataFrame) -> dict[str, str]`: key → name.
  - `lineup_rebuild.rebuild_game(game_pbp: pd.DataFrame, game_box: pd.DataFrame, names: dict[str, str]) -> tuple[pd.DataFrame, dict]`:
    - Returns the rows with `Lineup_{TEAM}` columns for the game's two teams.
    - The stats dict has keys `skipped` (bool), `valid_all_game` (bool), `broken_at` (NUMBEROFPLAY or None), `guard_hits` (int, before blanking), `seconds` (dict key → seconds on court).
  - `lineup_rebuild.rebuild_season(pbp: pd.DataFrame, box: pd.DataFrame) -> tuple[pd.DataFrame, dict]`: the summary dict has keys `games`, `skipped`, `valid_all_game`, `broken`, `guard_hits`, `guard_remaining`, `median_coverage`.
  - `build_lineups.main(argv: list[str] | None = None) -> int`: the default is `CURRENT_SEASON`. Takes `--season S` and `--all`. Writes `data_cache/pbp_lineups_{S}.csv`. Prints one line per season: `{S}: games G, valid all game V (p%), broken B, guard hits H (remaining R), median coverage C%`. Returns 0, or 1 if any season has `guard_remaining > 0`.
- Output CSV columns: `Season, Gamecode, GameCode, NUMBEROFPLAY, PERIOD, MARKERTIME, CODETEAM, PLAYER_ID, PLAYER, PLAYTYPE, POINTS_A, POINTS_B`, plus `Lineup_{TEAM}` for every team in the season. Before dropping any other column, confirm the three consumers read nothing else.

- [ ] **Step 1: Write failing tests in `tests/test_lineup_rebuild.py`**

  Use small synthetic DataFrames built by a helper (`make_game(rows, starters)`).
  - `test_basic_sub`: after `IN Z` / `OUT A` for team T1, later rows show T1's lineup with Z and without A, and the cell is sorted.
  - `test_in_before_out_same_clock_not_a_break`: `valid_all_game` is True.
  - `test_break_blanks_tail`: an unmatched OUT leaves 4 on court. The next non-sub row and every later row have empty `Lineup_*` cells; earlier rows are intact; `broken_at` equals that row's NUMBEROFPLAY.
  - `test_canonical_names_merge_spellings`: PBP spells one id `ALSTON JR., DERRICK` and `ALSTON JR. , DERRICK`, and the box says `ALSTON JR., DERRICK`. Both lineup cells and the `PLAYER` column use the box name only.
  - `test_minutes_guard_blanks`: the box gives a player 1.0 official minutes, but he stays on court 10 minutes. `guard_hits == 1`; rows from his first lineup appearance onward are blank. After a re-check, his seconds are ≤ 60 + 120.
  - `test_missing_starters_skips_game`: a team with 4 starters gives `skipped` True and no rows.
  - `test_player_key`: `'P014102'` → `'014102'`; `' 014102 '` → `'014102'`; NaN → None.
  - `test_overtime_seconds`: a starter who plays all of periods 1–5 has `seconds == 2700`.
  - `test_bad_sub_rows_ignored`: an IN with an empty PLAYER_ID, and an IN for a third team code, raise nothing.
  - `test_in_player_without_box_row`: he is tracked and named from PBP.
  - `test_real_games_match_official` (skip if the caches are missing): for 2007 and 2025, the first game whose `valid_all_game` is True has every player's seconds within 120 of official × 60.

- [ ] **Step 2: Run them, expecting failures**

  Run: `.venv/Scripts/python.exe -m pytest tests/test_lineup_rebuild.py -q`. Expect import errors.

- [ ] **Step 3: Implement `lineup_rebuild.py`** to the interfaces above.

  Seconds use the existing `lineup_utils` clock: 600 s periods and 300 s overtime. Ignore rows whose PERIOD is lower than the current period, and keep the clock monotonic (`max`), as `onoff`/`extract_stints_detailed` do.

- [ ] **Step 4: Implement `build_lineups.py`** to the interface above.

- [ ] **Step 5: Run the tests.** Expect all to pass.

- [ ] **Step 6: Build every season locally**

  Run: `.venv/Scripts/python.exe build_lineups.py --all`. Copy all summary lines into the report.

  If a season misses an acceptance threshold, add one repair rule with its own test, then rerun. If the season still misses, report it.

  Also report Alston Jr. (014005) 2025-26: covered and official minutes, and whether any game is over the guard.

- [ ] **Step 7: Untrack the old CSVs**

  Run: `git rm --cached data_cache/pbp_lineups_2024.csv data_cache/pbp_lineups_2025.csv`. The files stay on disk, rebuilt.

- [ ] **Step 8: Run the full suite**

  Run: `.venv/Scripts/python.exe -m pytest tests/ -q`. Expect all to pass, including the existing lineup and on/off tests on the rebuilt 2024–2026 CSVs. Fix only what the rebuilt files legitimately change, and say what in the report.

- [ ] **Step 9: Commit** `lineup_rebuild.py`, `build_lineups.py`, the tests and the untracking: `feat: rebuild lineups from play-by-play substitutions`.

### Task 2: Pipeline, consumers and published data for all seasons

**Files:**
- Modify: `refresh_all.py`, `fetch_lineups.py`, `calculate_lineups.py`, `build_onoff.py`, `onoff.py` (`build_index` only if needed)
- Create: `docs/data/lineups/{S}.json` and `docs/data/lineups/index.json`; `docs/data/onoff/{S}.json` for 2007 onward. Regenerated, not hand-written.
- Delete: `docs/data/current/lineups.json`
- Test: `tests/test_lineup_publish.py` (new); update `tests/test_onoff_build.py` and `tests/test_lineup_orientation.py` as needed

**Interfaces:**
- Consumes: Task 1's `build_lineups.py` and the CSVs it writes.
- Produces:
  - `docs/data/lineups/{S}.json`: `{"season": S, "fiveman": [...], "pairs": [...]}`, with the same record shapes as today's `lineups.json`.
  - `docs/data/lineups/index.json`: `{"seasons": [sorted ints]}`.
  - `docs/data/onoff/index.json`: the same shape as today, covering every published season.

- [ ] **Step 1: Write failing tests in `tests/test_lineup_publish.py`**

  Use `tmp_path`.
  - `test_onoff_index_keeps_unbuilt_seasons`: the output dir already holds `2010.json` (valid payload) and the cache holds only `pbp_lineups_2026.csv` (a tiny fixture). After `build_onoff.main(cache_dir=..., out_dir=...)`:
    - `2010.json` is byte-identical;
    - `index.json["seasons"] == [2010, 2026]`;
    - 2010's players remain in `index["players"]`.
  - `test_lineups_split_per_season_keeps_unbuilt`: the same scenario for `calculate_lineups`, so make its paths injectable: `main(cache_dir=..., out_dir=...)`. The result is `index.json == {"seasons": [2010, 2026]}`, and `2010.json` is untouched.
  - `test_pre2024_orientation`: for one real 2008 game (skip if the cache is missing), with no `games_2008.csv`, `order_lineup_cols` picks the team whose box `home` is true as side A.

- [ ] **Step 2: Run them, expecting failures.**

- [ ] **Step 3: Make `build_onoff.main` and `calculate_lineups.main` persist unbuilt seasons**

  - Rewrite a season's file only when its CSV exists.
  - Build `index.json` from every `{S}.json` on disk.
  - `calculate_lineups` writes per-season files to `docs/data/lineups/` and deletes `docs/data/current/lineups.json` if present.

- [ ] **Step 4: Pipeline changes**

  - `refresh_all.py` runs `build_lineups.py` after `fetch_player_games.py` and `build_player_pages.py`, and before the compute phase's `calculate_rapm.py`, `calculate_lineups.py` and `build_onoff.py`.
  - It stages `docs/data/lineups` where it stages `docs/data/onoff`.
  - `fetch_lineups.py` stops calling `get_game_pbp_data_lineups`. It keeps `games_{S}.csv`, and its docstring says lineups now come from `build_lineups.py`.
  - Update `tests/test_nav_pages.py` or other tests only if they reference the removed file.

- [ ] **Step 5: Run the tests.** Expect them to pass.

- [ ] **Step 6: Regenerate the published data**

  Run `.venv/Scripts/python.exe calculate_lineups.py`, then `.venv/Scripts/python.exe build_onoff.py`, with all season CSVs from Task 1 present.

  Report:
  - per-season on/off file sizes, raw and gzip;
  - per-season lineup file sizes;
  - the on/off players-without-code count per season;
  - for 2025-26, Vezenkov's on and off minutes, and Alston Jr.'s on/off possessions, before vs after.

- [ ] **Step 7: Run current-season RAPM**

  Run: `.venv/Scripts/python.exe calculate_rapm.py`. Report the top-5 change against the committed ratings, in one line.

  Do not commit RAPM outputs; CI regenerates them.

- [ ] **Step 8: Run the full pytest and node suites.** Expect them to pass.

- [ ] **Step 9: Commit**

  Commit the code, tests and regenerated `docs/data/lineups/` and `docs/data/onoff/` files, with the removal of `docs/data/current/lineups.json`: `feat: publish lineups and on/off for every season since 2007-08`.

### Task 3: Lineups page per season, docs and browser check

**Files:**
- Modify: `docs/lineups.js`, `docs/about.html`, `CLAUDE.md`
- Test: `tests/js/` only if logic is extracted. Otherwise do a browser check.

**Interfaces:**
- Consumes: Task 2's `docs/data/lineups/index.json` and `{S}.json`, and `docs/data/onoff/index.json`.

- [ ] **Step 1: Make `docs/lineups.js` load one season at a time**

  - Load `data/lineups/index.json`, then `data/lineups/{S}.json` for the default season (the latest), and again on each season change.
  - Cache seasons already loaded.
  - Guard against fast switching: render only if the response is still the selected season.
  - Option labels use `seasonLabel(s)`.
  - On a load failure, show `ErrorState.loadFailed()` in the table container.
  - The current season stays the default.

- [ ] **Step 2: Browser check**

  Serve with `cd docs && python -m http.server 8765 --bind 127.0.0.1`. At widths 1280 and 390, check:
  - Lineups offers 2007-08 to 2026-27. Switching to 2010-11 fetches only `lineups/2010.json` (network panel), and the table fills.
  - On/Off offers 2007-08 onward. An old-season player, for example a 2012-13 Panathinaikos regular, shows ratings and a coverage line.
  - A Careers page for a player active only before 2024 shows the On/off link.
  - No console errors, other than the Cloudflare insights CORS noise on localhost.

- [ ] **Step 3: Update `docs/about.html`**

  - Lineups and On/Off cover every season since 2007-08.
  - Lineups are built from play-by-play substitutions and box-score starters.
  - Replace the old coverage sentence with the rebuilt per-season median range from Task 1's log, for example "about 9x% of a player's minutes in most seasons".
  - RAPM's data-source line reflects the rebuild.
  - Keep the On/Off section's wording style. `tests/test_text_floor.py` must still pass.

- [ ] **Step 4: Update `CLAUDE.md`**

  - Phase lists: add `build_lineups.py`.
  - Key Data Files: the `pbp_lineups` origin, now built by `build_lineups.py` from `pbp_{S}.csv` and `player_games_{S}.csv`; `docs/data/lineups/{S}.json` plus `index.json`; the on/off season range.
  - Rollover step 6: drop `pbp_lineups_{prev}.csv` from the force-add list.
  - One line on regenerating every season: `build_lineups.py --all`, then `calculate_lineups.py`, then `build_onoff.py`.

- [ ] **Step 5: Run the full pytest and node suites.** Expect them to pass.

- [ ] **Step 6: Commit:** `feat: Lineups page loads one season at a time; docs for rebuilt lineups`.
