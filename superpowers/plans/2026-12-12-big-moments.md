# Big Moments Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Big Moments page (biggest shots by win-probability swing, Scoring WPA leaders, clutch time) for every season since 2007-08, plus a Careers summary line.

**Architecture:**
- `big_moments.py` (pure) turns each game's play-by-play into scoring "moments" valued with the Replay chart's win-probability functions.
- `build_big_moments.py` writes small per-season and all-seasons JSON under `docs/data/moments/`.
- `moments.html`/`moments.js` render them. `player.js` adds the Careers line.

**Tech Stack:** Python 3 (pandas, the existing WP model), vanilla JS, pytest, node --test.

**Spec:** `superpowers/specs/2026-12-12-big-moments-design.md`. Read it, including "Calls made after the builder check".

## Global Constraints

**The metric:**
- **Swing** = WP_after − WP_before, both at the play's clock, from the scoring team's view, in percentage points (0–100), rounded to 1 decimal.
- WP comes from `preprocess_wp_data.win_probability(margin, secs, elo_diff)`, with secs from `preprocess_wp_data.parse_marker_time(MARKERTIME, PERIOD)` and Elo from `wp_model_utils.get_elo_diff(season, gc)` (0.0 when missing). This is identical to the Replay data.
- Team A comes from `preprocess_wp_data.detect_team_a`.

**Building moments:**
- Rows walk in `NUMBEROFPLAY` order. A moment is a row where the feed's `POINTS_A`/`POINTS_B` change by +1, +2 or +3 for exactly one side.
- Skip and count separately: rows with `PERIOD` below the highest period seen; other score changes; scoring rows with no `PLAYER_ID`.
- Free throws by the same player at the same `PERIOD` + `MARKERTIME` merge into one moment (`shot: "FT"`, `ft: N`), with the swing from before the first to after the last.
- An and-one (basket, then a free throw) stays two moments.
- Shot labels: `3FGM`→`3PT`, `2FGM`→`2PT`, `DUNK`→`Dunk`, `LAYUPMD`→`Layup`, `FTM`→`FT`.

**Clutch time and phases:**
- **Clutch time:** (`PERIOD == 4` and seconds left in the period ≤ 300, or `PERIOD ≥ 5`), and |margin before the play| ≤ 5, from the scorer's view. A free-throw trip is judged at its first shot.
- **Phases:** `ALL`; `RS` (PBP Phase RS or TS, or missing); `PI`; `PO`; `FF`.
  - The source is the PBP `Phase` column. If the root `pbp_{S}.csv` (no Phase) is the source, fill it from `schedule_{S}.json` via `fetch_all_seasons.schedule_lookup`/`with_phase_round`.

**Players and lists:**
- Player code = `lineup_rebuild.player_key(PLAYER_ID)`. Names come from the box-score `player_name`, formatted on the page by `PlayerNames`. Links go through `PlayerLinks`.
- **Leader minimums** (games = box-score rows with minutes > 0, within the filter's seasons and phase):
  - phase `ALL`: career ≥ 50, season ≥ 10;
  - a specific phase: career ≥ 10, season ≥ 3.
- Lists hold the top 25. Ties break by swing, then less time left, then the later season.

**Size and process:**
- Sizes: no single JSON file over 150 KB gzip.
- The page is named "Big Moments" and the metric "Scoring WPA". The MVP page's WPA is untouched.
- Scripts never hardcode a year. Phone breakpoint `max-width: 640px`; text ≥ 11px (`tests/test_text_floor.py`).
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Never touch `analysis/` or the untracked rivalry-notes spec and plan.

## Review Focus

1. **Overtime moments:** a go-ahead basket in OT with 0:02 left gets a large swing, and the clock reads `OT1 0:02` (Task 1 test on the WP values; Task 2 display).
2. **A feed score jump of +4 or more, or a score that goes down:** skipped, never credited (Task 1 test).
3. **A season or phase with fewer than 25 moments or qualifying leaders,** e.g. Play-in in a season before it existed: the page shows what exists, or a plain empty state, never an error (Task 1 data, Task 2 render test or browser check).
4. **A Careers page for a player with no moments, or a failed `players.json` load:** the line stays hidden and the page is unaffected (Task 3).
5. **A shared URL with an unknown season or phase** (`?season=1999&phase=XX`): falls back to All / All without errors (Task 2).

---

### Task 1: Moments engine, builder and published data

**Files:**
- Create: `big_moments.py`, `build_big_moments.py`, `tests/test_big_moments.py`
- Create (generated): `docs/data/moments/index.json`, `docs/data/moments/{S}.json` for 2007–2026, `docs/data/moments/players.json`
- Modify: `refresh_all.py` (run `build_big_moments.py` in Phase 3 after `build_onoff.py`'s phase; stage `docs/data/moments`)

**Interfaces:**
- Consumes: `preprocess_wp_data.win_probability`, `parse_marker_time`, `detect_team_a`; `wp_model_utils.get_elo_diff`; `lineup_rebuild.player_key`; `build_lineups.pbp_source(season)` (the path of the fresher PBP for the current season); `player_games.DTYPES`; `season_config.ALL_SEASONS`, `CURRENT_SEASON`, `season_label`.
- Produces:
  - `big_moments.game_moments(game_df: pd.DataFrame, season: int, elo_diff: float) -> tuple[list[dict], dict]`. Moments, plus a counts dict with keys `scoring_rows`, `skipped_late`, `skipped_bad_delta`, `skipped_no_player`.
    - Moment keys: `season, gamecode, phase, round, period, clock` ("MM:SS" left in period), `secs_left` (left in period), `player, team, opp, shot, ft, swing, before, after` ("scorer-opp" score strings, e.g. "66-64"), `clutch` (bool).
  - `big_moments.season_moments(pbp: pd.DataFrame, season: int) -> tuple[pd.DataFrame, dict]`. The summed counts dict also has `games`.
  - `big_moments.top_moments(df: pd.DataFrame, phase: str, n: int = 25) -> list[dict]`
  - `big_moments.leaders(df: pd.DataFrame, games: pd.DataFrame, phase: str, scope: str, n: int = 25) -> list[dict]`
    - `games` holds the columns `player, season, phase, gamecode`; `scope` is "career" or "season".
    - Leader keys: `player, name, teams` (list), `games, wpa, clutch, big` (moments with swing ≥ 20), `best` (a moment dict).
  - `build_big_moments.main(argv: list[str] | None = None) -> int`. It recomputes every season each run.
- JSON shapes (fixed for Tasks 2 and 3):
  - `{S}.json`: `{"season": S, "moments": {PHASE: [moment…]}, "leaders": {PHASE: {"all": [leader…], "clutch": [leader…]}}}`. The `clutch` list is sorted by clutch WPA.
  - `index.json`: `{"seasons": [...], "moments": {PHASE: [...]}, "leaders": {PHASE: {"all": [...], "clutch": [...]}}}`, with career scope across all seasons.
  - `players.json`: `{code: {"wpa": x, "clutch": y, "games": g, "best": moment}}`, for players with ≥ 1 moment.
  - Each moment also carries `name` (the box-score name).

- [ ] **Step 1: Write failing tests in `tests/test_big_moments.py`**

  Use synthetic game DataFrames built by a helper.
  - `test_swing_matches_replay_wp`: for a 2FGM at Q4 0:05 that turns 70-70 into 72-70 for team A, the swing equals `(win_probability(2, secs, e) − win_probability(0, secs, e)) * 100`, rounded to 1 decimal.
  - `test_swing_from_scorer_view_for_team_b`: team B scoring gives a positive swing.
  - `test_ft_trip_merged`: two FTM by one player at the same clock give one moment, with `shot == "FT"`, `ft == 2`, and the swing from before the first to after the second.
  - `test_and_one_two_moments`: a 2FGM and an FTM at the same clock by the same player give two moments.
  - `test_bad_delta_skipped`: a +4 jump and a decrease are both skipped and counted in `skipped_bad_delta`, and no moment is created.
  - `test_late_row_skipped`: a row with PERIOD 2 after PERIOD 4 rows is skipped and counted in `skipped_late`.
  - `test_clutch_flag`: Q4 4:59 at margin −5 → True; Q4 5:01 → False; OT1 4:00 at +6 → False; OT2 0:30 at 0 → True.
  - `test_overtime_go_ahead_large_swing`: OT1 0:02, 80-80 → 82-80 gives a swing > 30.
  - `test_shot_labels`: each mapped code gives its label.
  - `test_phase_mapping`: TS → RS, NaN → RS; PI, PO and FF are kept.
  - `test_leaders_minimum_games`: a player with 49 career games is excluded from career ALL leaders, and one with 50 is included. For phase PO, the minimum is 10.
  - `test_top_moments_order_and_cap`: 30 moments give 25, sorted by swing, then less time left, then the later season.
  - `test_real_season_sanity` (skip if caches are missing): `season_moments` on 2015 has every swing in [0, 100], `skipped_* / scoring_rows ≤ 0.005`, and at least one moment ≥ 40.

- [ ] **Step 2: Run them, expecting failures**

  Run: `.venv/Scripts/python.exe -m pytest tests/test_big_moments.py -q`.

- [ ] **Step 3: Implement `big_moments.py`** to the interfaces.

  For speed, `win_probability` may be batched through `wp_model_utils.predict_wp_batch`, but only if a test shows equality with the scalar path to 1e-9 on a few hundred random rows. Otherwise stay scalar.

- [ ] **Step 4: Implement `build_big_moments.py`**

  - Loop over seasons that have both inputs: PBP via `build_lineups.pbp_source(S)`, and `data_cache/player_games_{S}.csv`.
  - Build the season files, then the index and `players.json` across all seasons.
  - Write with the unchanged-skip helper used by `build_onoff` (`write_if_changed`).
  - Print per season: `{S}: games G, moments M, skipped late L / bad delta D / no player P, top swing X [Ns]`. Then print the total runtime.

- [ ] **Step 5: Run the tests.** Expect all to pass.

- [ ] **Step 6: Run the builder**

  Run: `.venv/Scripts/python.exe build_big_moments.py`. Report in the report file:
  - all the per-season lines and the total runtime;
  - the file sizes (raw and gzip);
  - the top 5 all-time moments: player, game, clock, score, swing;
  - the top 5 career Scoring WPA leaders;
  - whether a 2026-27 `buzzer: true` game-winner from `docs/data/current/game_winners.json` appears with a swing ≥ 40.

  If the total runtime exceeds 120 s, report it as a concern.

- [ ] **Step 7: Wire it into `refresh_all.py`** (Phase 3, after the compute phase; stage `docs/data/moments`).

  `tests/test_no_hardcoded_season.py` must pass, since it scans scripts that refresh_all names.

- [ ] **Step 8: Run the full suites**

  Run `.venv/Scripts/python.exe -m pytest tests/ -q` and `node --test tests/js/*.test.js`. Expect them to pass.

- [ ] **Step 9: Commit:** `feat: Big Moments data — scoring WPA and biggest shots for every season`.

### Task 2: The Big Moments page

**Files:**
- Create: `docs/moments.html`, `docs/moments.js`, `docs/moments-core.js` (pure helpers), `tests/js/moments-core.test.js`
- Modify: `docs/nav.js` (History group, after All-Time Records: `{ href: 'moments.html', text: 'Big Moments' }`), `tests/js/nav.test.js` (link count +1), and other nav tests as needed

**Interfaces:**
- Consumes: Task 1's JSON shapes; `seasonLabel`, `TEAM_NAMES` from `constants.js`; `PlayerNames`, `PlayerLinks`, `TeamLogos`, `ErrorState`; the shared `page-head` and `updated-stamp.js`.
- Produces: `MomentsCore.parseState(search: string, seasons: number[]) -> {tab, season, phase, sort}` and `MomentsCore.stateQuery(state) -> string`.
  - Defaults: `tab: "shots"`, `season: "all"`, `phase: "ALL"`, `sort: "all"`.
  - Unknown values fall back to the defaults.
  - `MomentsCore.clockLabel(period, clock) -> "Q4 0:08" | "OT1 0:02"`. Strip the leading zero from minutes.
  - `MomentsCore.swingLabel(x) -> "+71%"`. Round to an integer, with a minimum of "+1%"; never "+0%".

- [ ] **Step 1: Write failing tests in `tests/js/moments-core.test.js`**
  - `parseState` covers the defaults, valid values, and unknown season/phase/tab/sort falling back to the defaults.
  - Round trip: `stateQuery(parseState(q)) === q` for a valid query.
  - `clockLabel(4, "00:08") === "Q4 0:08"`; `clockLabel(5, "00:02") === "OT1 0:02"`; `clockLabel(6, "03:10") === "OT2 3:10"`.
  - `swingLabel(70.6) === "+71%"`; `swingLabel(0.3) === "+1%"`.
  - Extend the nav tests for the new link.

- [ ] **Step 2: Run them, expecting failures**

  Run: `node --test tests/js/moments-core.test.js tests/js/nav.test.js`.

- [ ] **Step 3: Implement `moments-core.js`, `moments.html` and `moments.js`** per the spec's "Pages" section.

  - Load `data/moments/index.json` for "All seasons". Load `data/moments/{S}.json` only when a season is chosen, cache what's loaded, and render only if the response still matches the selection.
  - Two tabs. The filters write the URL with `history.replaceState`.
  - Biggest shots rows link to `replay.html?season={S}&game={gc}`, and become two-line cards at ≤ 640px.
  - The Clutch leaders table has an All plays / Clutch time toggle, which sorts by the `all` or `clutch` list.
  - An empty list shows "No moments for this filter yet."
  - A load failure shows `ErrorState.loadFailed()`.

- [ ] **Step 4: Run the tests**

  Run: `node --test tests/js/*.test.js` and `.venv/Scripts/python.exe -m pytest tests/ -q` (nav placeholder test, text floor). Expect them to pass.

- [ ] **Step 5: Browser check**

  Serve with `cd docs && python -m http.server 8765 --bind 127.0.0.1`. At 1280 and 390, check:
  - Both tabs.
  - Season 2012-13 + Final Four. Each fetch loads only `moments/2012.json`.
  - A replay link opens the right game.
  - `?season=1999&phase=XX` falls back.
  - No horizontal page overflow at 390.
  - No console errors except the Cloudflare noise.

  Save screenshots under `.playwright-mcp/`, which is untracked.

- [ ] **Step 6: Commit:** `feat: Big Moments page`.

### Task 3: Careers line, About and docs

**Files:**
- Modify: `docs/player.js`, `docs/player.html` (a hidden `<a class="hero-moments" id="hero-moments" hidden>` near `#hero-onoff`, with `.hero-moments[hidden]{display:none}`), `docs/about.html`, `CLAUDE.md`
- Test: `tests/test_moments_docs.py`, or extend an existing page test

**Interfaces:**
- Consumes: Task 1's `docs/data/moments/players.json` and Task 2's `moments.html` query format (`?tab=shots&season={S}`).

- [ ] **Step 1: Write a failing pytest**
  - `docs/player.html` contains `id="hero-moments"` with `hidden`.
  - `docs/about.html` contains an `id="big-moments"` section that is listed in the contents list.
  - It mentions "Scoring WPA" and the clutch-time definition "last 5 minutes".

- [ ] **Step 2: Run it, expecting failure.**

- [ ] **Step 3: Implement the Careers line in `player.js`**

  - Fetch `data/moments/players.json` without blocking the rest of the page.
  - Text: `Scoring WPA {wpa} · clutch {clutch} · Biggest moment: {swingLabel} {shot} vs {opp}, {seasonLabel}`. Format the numbers with 1 decimal and a sign.
  - It links to `moments.html?tab=shots&season={best.season}`.
  - It stays hidden when the player has no entry or the fetch fails.
  - If `MomentsCore` is needed, include `moments-core.js`.

- [ ] **Step 4: Write the About "Big Moments" section**

  Cover:
  - what a moment and the swing are;
  - Scoring WPA, with no possession state, so stops and misses aren't credited;
  - how it differs from the MVP page's WPA;
  - clutch time (last 5 minutes of the 4th quarter or any overtime, margin within 5);
  - the minimum games;
  - the seasons covered (2007-08 onward).

  Add it to the contents list, with a back link, as in the other sections.

- [ ] **Step 5: Update `CLAUDE.md`**
  - Pages list: `moments.html` (Big Moments).
  - Phase 3 list: `build_big_moments.py`.
  - Key Data Files: `docs/data/moments/` (`{S}.json`, `index.json`, `players.json`), and who writes them.

- [ ] **Step 6: Browser check**

  Check two Careers pages: one with moments (e.g. Vassilis Spanoulis, if present; otherwise a top-5 leader from Task 1's report), and one active only in 2026-27 with few minutes. Check at 1280 and 390.

- [ ] **Step 7: Run the full suites.** Expect them to pass.

- [ ] **Step 8: Commit:** `feat: Big Moments on Careers pages, About and docs`.
