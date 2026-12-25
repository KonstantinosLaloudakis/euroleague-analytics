# Where Assists Land Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show on the Playmaking page, for every season since 2007-08, where each player's and club's assists land and what those spots are worth.

**Architecture:** `assists.py` holds the matching rule and the numbers, `build_assists.py` writes one file per season and an index, `docs/assists-core.js` turns a file into rows and sentences (no DOM), `docs/network.js` draws. The old export in `export_dashboard_data.py` goes.

**Tech Stack:** Python/pandas, vanilla JS, pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-25-assist-value-design.md`

## Global Constraints

- Matching rule, zones, thresholds and words exactly as in the spec. `data_cache/roles_*.json` and `docs/data/scouting/` unchanged. Shot Quality's constants and files unchanged.
- No year hardcoded (`tests/test_no_hardcoded_season.py`). No requests to the league. Spell "EuroLeague".
- Rows in file order; NUMBEROFPLAY is an id (it joins to the shots' NUM_ANOT), never a sort key.
- Player names through `docs/names.js`, links through `player-links.js`, logos through `team-logos.js`. Escape everything put into HTML.
- New text at least 12px; tap targets 44px; no sideways page scroll at 360px. Plain, short English in UI and comments, in the style of the neighbouring code.
- Work only in `C:/Users/klalo/PycharmProjects/pythonProject-assists`, branch `feat/assist-value`. Python: `../pythonProject/.venv/Scripts/python.exe`. Never touch the other `pythonProject*` folders. Do not push. Commit messages end with a `Co-Authored-By:` line for your model.

## Review Focus

1. The shot file is some games behind the play-by-play: shares and expected points come from the baskets with a spot only, counts from all.
2. A player with two clubs in a season: his pairs stay with the right club, his line counts both.
3. First nights of a season and the rollover before the first game: a file with few or no listed players, no file for the new season.
4. `?season=` or `?team=` that does not exist; a club that did not play that season; quick changes of season with answers arriving out of order.
5. Seasons where the assist row stands before the basket (until 2015-16).

### Task 1: Numbers and files

**Files:** Create `assists.py`, `build_assists.py`, `docs/data/assists/*`, `tests/test_assists.py`, `tests/test_build_assists.py`. Modify `scouting.py`, `refresh_all.py`, `tests/test_pipeline_order.py`, `CLAUDE.md`.

**Interfaces:** Produces `docs/data/assists/{S}.json`, `index.json` (`season` = the latest with a file, `open`, `seasons`, `lasting`), documented field by field in `build_assists.py`'s docstring.

- [ ] **Step 1:** Failing tests: the pairs on hand-made rows (after, before, 3 rows, another basket between, two games, the assist used once, self-pair, layup/dunk codes); `scouting.assisted` gives the stored roles for one old and one new season; zones and expected points with a missing shot row; two clubs; threshold; league numbers; lasting on constructed seasons; failure rules; a second run changes no bytes.
- [ ] **Step 2:** Write it. `--all` within about a minute (processes, at most 6). Prove: `build_scouting.py`'s role files byte-identical for all seasons; 2026-27 pair counts equal today's `assist_network.json` (same source rows) or every difference explained; 2025-26 figures equal the spec's.
- [ ] **Step 3:** Pipeline step after `build_possession_starts.py`, order test, CLAUDE.md data entry. Full suite. Commit `feat: where assists land, numbers for every season`.

### Task 2: The page

**Files:** Create `docs/assists-core.js`, `tests/js/assists-core.test.js`, `tests/js/network-page.test.js`, `tests/test_assists_page.py`. Modify `docs/network.html`, `docs/network.js`, `docs/about.html`, `export_dashboard_data.py`, `tests/test_play_order_consumers.py`, `CLAUDE.md`, `superpowers/feature-ideas.md`. Delete `docs/data/current/assist_network.json`.

**Interfaces:** Consumes Task 1's files.

- [ ] **Step 1:** Failing tests for rows, sentence, sorting, combos and playmakers tables (equal to the last `assist_network.json` for 2026-27), then the page through `page-harness.js`: season change, unknown season/club, late answers, a season with nobody listed.
- [ ] **Step 2:** The core, the season menu, the card, the detail. Remove the old export with its tests moved to the shared rule.
- [ ] **Step 3:** Browser at 1280 and 360 px: 2026-27, 2025-26, 2007-08; Players and Teams tabs; a pinned player; keyboard on the new controls.
- [ ] **Step 4:** About with its test, CLAUDE.md (page line, rollover), feature list. Full suite. Commit `feat: where assists land on the Playmaking page`.
