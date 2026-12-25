# Better Shots for Teammates Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A career card on the On/Off page: do a player's teammates get better shots with him on court than without him?

**Architecture:** `teammate_shots.py` (numbers), `build_teammate_shots.py` (files): totals per season in `data_cache/teammate_shots_{S}.json`, one `docs/data/teammate_shots.json`; `docs/teammate-shots-core.js` (model and sentences), drawn by `onoff.js`.

**Tech Stack:** Python/pandas/numpy, vanilla JS, pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-25-teammate-shots-design.md` (binding; read it whole)

## Global Constraints

- No libraries, no requests to the league, no year hardcoded in Python (`tests/test_no_hardcoded_season.py`). No other published data file changes.
- The spec's words. Spell "EuroLeague". New text at least 12px; works at 360px without sideways page scroll; colours from the site's variables. Escape everything put into HTML. Names through `PlayerNames`/`PlayerLinks`.
- Play-by-play in file order through `pbp_order.in_play_order`, never sorted by NUMBEROFPLAY.
- Plain, short English in UI and comments, in the style of the neighbouring code. Reuse before writing: `FGA_TYPES`, `parse_lineup`, the garbage-time code, `build_shot_quality`'s loaders, `mark_beyond`, `write_if_changed`, `player_games.DTYPES`. `build_scoring_clock.py` / `scoring_clock.py` and its card are the pattern to follow.
- Work only in `C:/Users/klalo/PycharmProjects/pythonProject-clock`, branch `feat/teammate-shots`. Python: `../pythonProject/.venv/Scripts/python.exe`. Never change the other `pythonProject*` folders; the lineup files are read from `../pythonProject/data_cache` with `--lineups`. Do not push. Commit messages end with a `Co-Authored-By:` line for your model.

## Review Focus

1. A game or season where the lineups are missing or a name has no code: those shots are left out for everybody, never counted as "without him".
2. A player with two clubs in a season, or a career over many clubs: totals per club, one row; a renamed player keeps one row and his latest name.
3. A shooter seen only with him or only without him adds nothing; no division by zero, no NaN in the JSON.
4. CI has only the current season's lineup file: the default run must give the same bytes as `--all` when nothing changed, and never lose a past season.
5. On/Off page: quick changes of player leave the right card; a missing or old-shaped file, an unknown player or a failed season load leaves the page as it was, without console errors of ours.

### Task 1: Numbers, files, card, About

**Files:** Create `teammate_shots.py`, `build_teammate_shots.py`, `docs/teammate-shots-core.js`, `docs/data/teammate_shots.json`, `data_cache/teammate_shots_{S}.json`, `tests/test_teammate_shots.py`, `tests/test_build_teammate_shots.py`, `tests/test_teammate_shots_page.py`, `tests/js/teammate-shots-core.test.js`, and a page test of `onoff.js` with `tests/js/page-harness.js`. Modify `docs/onoff.html`, `docs/onoff.js`, `docs/about.html`, `refresh_all.py`, `.github/workflows/refresh_data.yml`, `tests/test_pipeline_order.py`, `tests/test_onoff_page.py`, `CLAUDE.md`, `superpowers/feature-ideas.md`.

**Interfaces:** `teammate_shots.club_seasons(shots)` (one season's matched shots -> totals), `teammate_shots.payload(totals, open_season)`; `TeammateShotsCore.model(file, code)`, `TeammateShotsCore.markedLists(file)`. Other names are yours.

- [ ] **Step 1:** Failing Python tests on small hand-made shots: lift, se and zones against numbers worked out by hand and against an ordinary least squares fit with a dummy per shooter; his own shots left out; games he did not play left out; the 150 and 2,000 rules at their edges; two clubs; marks through `mark_beyond`; `check` on constructed seasons and without the current one; row order does not matter.
- [ ] **Step 2:** Write the numbers and builder, `--all --lineups ../pythonProject/data_cache`. Compare with the spec's expected figures; explain any difference in the report. Say how many shots a season cannot be matched and why (a name without a code is worth fixing with the season's play-by-play names, as `build_onoff.py` does; a missing lineup is not).
- [ ] **Step 3:** Prove it: rebuild three players (Teodosic, Birch, one unmarked) with a separate least squares script straight from the CSV files; numbers equal to the printed decimals. Default run after `--all`: no byte changes. Time both runs (default well under a minute).
- [ ] **Step 4:** Failure rules with their tests; pipeline step, order test, workflow line, the phase 5 list.
- [ ] **Step 5:** Failing JS tests (model, sentences for marked / unmarked inside / unmarked outside / not listed, zones signs, lists, missing file, quick change of player, hash), then the card.
- [ ] **Step 6:** Look at it in a browser at 1280 and 360 px: Teodosic, Birch, an unmarked player outside his range, one inside, one not listed; console clean; the season and garbage switches leave the card alone. Save screenshots in the workspace.
- [ ] **Step 7:** About with its test, CLAUDE.md, feature list. Full suites. Commit `feat: do teammates get better shots with him, on the On/Off page`.
