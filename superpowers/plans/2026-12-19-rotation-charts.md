# Rotation Charts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Rotation card on the Replay page showing who was on court when, for every game since 2007-08.

**Architecture:** `extract_stints_detailed` gains a stint `start`; pure `rotation.py` turns one game's stints into
per-player on-court intervals; `build_rotations.py` writes one small JSON per game; `docs/rotation-core.js` (pure,
node-tested) lays the chart out and `app.js` draws it as inline SVG.

**Tech Stack:** Python 3 + pandas (pipeline), vanilla JS + inline SVG (site), pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-19-rotation-charts-design.md`

## Global Constraints

- Per-game file `docs/data/rotations/{S}/{gc}.json` (compact UTF-8 JSON, written only when bytes change):
  `{"gc": int, "ta": str, "tb": str, "len": int, "approx": bool, "gt": [start, end] | null, "players": [P...]}`
  where `ta` is home (lineup column A as ordered by `order_lineup_cols` with the home map), `len` = 2400 + 300 × (max
  PERIOD − 4 if > 4 else 0) seconds, `gt` = [first garbage-time second, len] or null.
- `P` = `{"code": str|null, "name": str, "t": "a"|"b", "st": 0|1, "sec": int, "pm": int, "iv": [[start, end, pm]...]}`:
  `st` 1 if in the team's first stint lineup; `iv` = maximal on-court runs (consecutive stints merged), seconds as
  ints, `pm` = player's team points minus opponent points over that run; top-level `sec`/`pm` are the sums.
  Players ordered: team a then b; within a team starters first, then by first `iv` start, then name.
- `docs/data/rotations/index.json` = `{"seasons": [sorted ints with at least one game file]}`.
- Skip a game (no file) when Σ stint `sec` < 0.9 × `len`, or it has no stints.
- `approx` = `big_moments._is_minute_only(game MARKERTIME values)`.
- No hardcoded season years in scripts (`tests/test_no_hardcoded_season.py`).
- Names via `PlayerNames`, links via `PlayerLinks`, logos via `TeamLogos`; never format names ad hoc.
- Phones at 390 px: no horizontal page scroll.
- Plans/specs live in `superpowers/`, never `docs/`.

## Review Focus

1. A player subbed out and back in at the same clock second: the two runs must merge into one bar, not leave a 0-s gap.
2. Overtime games: `len` 2700/3000, OT tick shown; bars past 2400 s drawn.
3. A player in a lineup on both sides by name collision: code resolution per game (as On/Off) keeps them separate.
4. A game with only part of its lineup rows: skipped, Replay shows no card (no error).
5. A Replay game with no rotation file (404): card stays hidden, the rest of Replay unaffected.

---

### Task 1: Stint start and `rotation.py`

**Files:**
- Modify: `lineup_utils.py` (`extract_stints_detailed`: add `'start': int(stint_start)` to each stint;
  `extract_stints`: also strip `start`)
- Create: `rotation.py`, `tests/test_rotation.py`

**Interfaces:**
- Produces: `game_rotation(stints, codes, length, approx) -> dict | None` — `stints` from `extract_stints_detailed`
  (each with `lineup_a`, `lineup_b`, `team_a`, `team_b`, `pts_a`, `pts_b`, `start`, `sec`, `gt`); `codes` maps
  lineup name → career code or None; returns the per-game dict of Global Constraints minus `gc` (caller adds it),
  or None under the skip rule. `game_length(periods) -> int` (max PERIOD → seconds).

- [ ] **Step 1: Failing tests** in `tests/test_rotation.py`: (a) `extract_stints` output has no `start` key and
  `extract_stints_detailed` stints have ints with `start[i+1] == start[i] + sec[i]` on a small synthetic game
  (reuse the `_game` style of `tests/test_garbage_time.py`); (b) two stints with the same player back to back merge
  into one `iv` with summed pm; (c) out and back in later gives two `iv`s; (d) `st` from the first stint only;
  (e) ordering (starters, first entry, name); (f) skip when coverage < 90% of `len`; (g) `gt` = [first gt stint start,
  len]; (h) `game_length([1,2,3,4,5])` == 2700, `[1,2,3,4]` == 2400; (i) team b's pm is from team b's side.
- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_rotation.py -q` — fails.
- [ ] **Step 3: Implement** the `start` field and `rotation.py`.
- [ ] **Step 4: Run** the new tests and `tests/test_garbage_time.py tests/test_lineup*.py tests/test_onoff*.py` — pass
  (existing On/Off / Lineups outputs unchanged).
- [ ] **Step 5: Commit.**

### Task 2: `build_rotations.py`, pipeline step, past seasons

**Files:**
- Create: `build_rotations.py`, `tests/test_build_rotations.py`
- Modify: `refresh_all.py` (step right after `build_onoff.py`, same shape as its neighbours), `CLAUDE.md` (Phase 2
  list, a Key Data Files bullet for `docs/data/rotations/`, rollover step 7 gains `build_rotations.py` after
  `build_onoff.py`)

**Interfaces:**
- Consumes: Task 1; `build_onoff.load_name_fallback`, `build_onoff._season_name_codes`, `build_onoff.load_home_map`,
  `onoff.resolve_codes`, `lineup_utils.order_lineup_cols`, `big_moments._is_minute_only`,
  `garbage_time.model_wp()` (as `build_onoff.main` does; flags `gt`).
- Produces: `build(cache_dir, out_dir, player_index, wp) -> report dict` (`seasons`, `games_written`,
  `games_unchanged`, `games_skipped`, `removed`) and a `__main__` printing one line per season.

- [ ] **Step 1: Failing tests** (tmp_path, a tiny synthetic `pbp_lineups_2020.csv` + `games_2020.csv`, `wp=None`):
  writes `{S}/{gc}.json` with the Global Constraints shape and `gc`; second run writes nothing; a stale
  `{S}/999.json` is removed; a skipped (low-coverage) game gets no file and an old file for it is removed;
  `index.json` lists the season.
- [ ] **Step 2: Run** — fails. **Step 3: Implement** (per season: for each CSV present in `cache_dir`, mirror
  `build_onoff.build_season`'s grouping; prune only inside seasons rebuilt this run; index from directories on disk).
- [ ] **Step 4: Run** the full pytest suite. Then run `build_rotations.py` on the real `data_cache` (all 20 seasons
  are present locally) and record per-season games written/skipped in the report; spot-check one 2025 game and one
  2008 game file by hand (starters, minutes summing to ≈ 5 × len per team).
- [ ] **Step 5: Commit** code, tests, `refresh_all.py`, `CLAUDE.md`, then a separate commit with the generated
  `docs/data/rotations/` (past seasons must be committed; CI only rebuilds the current one).

### Task 3: Replay card (`docs/rotation-core.js`, `app.js`, About)

**Files:**
- Create: `docs/rotation-core.js`, `tests/js/rotation-core.test.js`
- Modify: `docs/replay.html` (card markup `<div class="stat-card full-width" id="rotation-card" hidden>` right after
  the win-probability chart card; scripts `constants.js`, `team-logos.js`, `player-links.js`, `rotation-core.js`
  before `app.js` if not already loaded), `docs/app.js` (`renderRotation(season, gc, seq)` called next to
  `renderShotBattle`, not awaited; hidden on 404/error and in `resetDownstream`), `docs/about.html` (Replay entry:
  what the bars show, +/- per run, garbage-time shading, approximate for 2007-08 to 2010-11, games with incomplete
  lineup data have no chart)

**Interfaces:**
- Consumes: Task 2 file shape.
- Produces (UMD like `docs/career-data.js`: `window.RotationCore` + `module.exports`):
  - `clock(sec, len) -> {period: int, label: str}` — period 1–4 then OT1…; label `"Q2 7:15"` / `"OT1 3:02"` as
    time **remaining** in the period (e.g. sec 0 → `"Q1 10:00"`, 600 → `"Q2 10:00"`, 2399 → `"Q4 0:01"`).
  - `ticks(len) -> [{sec, label}]` — period starts: Q1…Q4, then OT1… (0, 600, 1200, 1800, 2400, 2700…).
  - `groups(file) -> [{team: 'a'|'b', code, players: [P...]}]` in file order.
  - `fmtMin(sec) -> "34:12"`; `fmtPm(n) -> "+5" | "0" | "−3"`.
  - `runText(iv, len) -> "Q1 10:00 – Q2 6:45 · +4"`.

- [ ] **Step 1: Failing node tests** for each function above, including OT and the sec-0 / period-boundary labels.
- [ ] **Step 2: Run** `node --test tests/js/rotation-core.test.js` — fails.
- [ ] **Step 3: Implement** `rotation-core.js`, then the card: header with an explainer line ("Bars show when each
  player was on court; hover a bar for the run's +/-."), an "Approximate times" note when `approx`, one SVG per team
  (team logo + name header, rows: name via `PlayerLinks.link`, bars in `teamInk(code)` with `<title>` =
  `runText`, row-end minutes and +/-), quarter grid lines from `ticks`, garbage-time band when `gt`. 390 px: names
  short, no horizontal scroll.
- [ ] **Step 4: Run** `node --test tests/js/*.test.js` and the full pytest suite. Browser check over `docs/` (local
  server): a 2025 regular game, an OT game, a 2008 game (approx note), a game without a rotation file (card hidden),
  390 px width, switching games (old card replaced, no stale chart).
- [ ] **Step 5: Commit** JS, test, HTML, About.
