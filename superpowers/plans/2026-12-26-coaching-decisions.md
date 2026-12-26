# Coaching Decisions Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A card on the Coaches page: early foul trouble per coach, two-for-one and fouling when up three for the league.

**Architecture:** `coach_decisions.py` (numbers), `build_coach_decisions.py` (files): totals per season in `data_cache/coach_decisions_{S}.json`, one `docs/data/coach_decisions.json`; `docs/coach-decisions-core.js` (model and sentences), drawn by `coaches.js`.

**Tech Stack:** Python/pandas/numpy, vanilla JS, pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-26-coaching-decisions-design.md` (binding; read it whole)

## Global Constraints

- No libraries, no requests to the league, no year hardcoded in Python outside a named constant (`tests/test_no_hardcoded_season.py`). No other published data file changes.
- The spec's words. Spell "EuroLeague". New text at least 12px, touch targets as on the page (44px); works at 360px without sideways page scroll; colours from the site's variables, no green or red. Escape everything put into HTML.
- Play-by-play in file order (`timeouts.prepare_game`), never sorted by NUMBEROFPLAY.
- Plain, short English in UI and comments, in the style of the neighbouring code. Reuse before writing: `prepare_game`, `row_clock`, `game_possessions`, `play_codes`, `game_edge`, `coaches.py`, `mark_beyond`, `write_if_changed`, `player_games.DTYPES`. `build_teammate_shots.py` / `teammate_shots.py` and `docs/teammate-shots-core.js` are the pattern.
- Work only in `C:/Users/klalo/PycharmProjects/pythonProject-clock`, branch `feat/coaching-decisions`. Python: `../pythonProject/.venv/Scripts/python.exe`. Never change the other `pythonProject*` folders. Do not push. Commit messages end with a `Co-Authored-By:` line for your model.

## Review Focus

1. Sides: home and away, trailing and leading, the sign of `net` and of the edge. One game worked out by hand for each of the three questions.
2. A starter who leaves in the same second as his foul, who fouls in the last minute of the quarter, or who comes back within the minute; a foul row without a count; two fouls in the same second.
3. A coach with a corrected or second code, two coaches of one club in a season, an unknown coach, a coach in the file who is not in the page's index.
4. The current season missing, just started (0-3 cases) or broken; no division by zero and no NaN in the JSON; the default run gives the same bytes as `--all`.
5. The list page without the file, with a coach toggle that leaves 0, 1 or 10 rows, with a hash, and with quick clicks; a coach page with 0, 1, 24 and 25 cases.

### Task 1: Numbers, files, card, About

**Files:** Create `coach_decisions.py`, `build_coach_decisions.py`, `docs/coach-decisions-core.js`, `docs/data/coach_decisions.json`, `data_cache/coach_decisions_{S}.json`, `tests/test_coach_decisions.py`, `tests/test_build_coach_decisions.py`, `tests/test_coach_decisions_page.py`, `tests/js/coach-decisions-core.test.js`, and a page test of `coaches.js` with `tests/js/page-harness.js`. Modify `docs/coaches.html`, `docs/coaches.js`, `docs/about.html`, `refresh_all.py`, `.github/workflows/refresh_data.yml`, `tests/test_pipeline_order.py`, `CLAUDE.md`, `superpowers/feature-ideas.md`.

**Interfaces:** `coach_decisions.game_totals(...)` (one game -> its cases and sums), `coach_decisions.payload(totals, coach_of, edge_of, open_season)`; `CoachDecisionsCore.list(file, rows, options)`, `CoachDecisionsCore.sentences(file)`, `CoachDecisionsCore.coach(file, code)`. Other names are yours.

- [ ] **Step 1:** Failing Python tests on small hand-made games for each rule at its edges (60 and 61 s; 32, 43 and 44 s; 28 and 27 s; 4, 24 and 25 s; three free throws; 24 and 25 cases), home and away, the two-for-one gain and its error against a direct calculation on single possessions, marks through `mark_beyond`, `check` without the current season.
- [ ] **Step 2:** Write the numbers and the builder, run `--all`. Compare with the spec's expected figures; explain every difference larger than 1% in the report.
- [ ] **Step 3:** Prove it: a separate short script straight from the play-by-play, rotation and coach files for two coaches (Ataman, Bartzokas) and the up-three cases; equal counts. Default run after `--all`: no byte changes. Time both (default within 20 s, `--all` about a minute).
- [ ] **Step 4:** Failure rules with their tests; pipeline step and order test, workflow line, the phase 5 list.
- [ ] **Step 5:** Failing JS tests (sentences for each case the spec names, lists, toggle, coach card at 0, 1, 24 and 25 cases, missing file, hash), then the card and the coach line.
- [ ] **Step 6:** Look at it in a browser at 1280 and 360 px: the list card (closed, all, this season), Bartzokas, Ataman, a coach with under 25 cases, one without; console clean. Save screenshots in the workspace.
- [ ] **Step 7:** About with its test, CLAUDE.md, feature list. Full suites. Commit `feat: coaching decisions on the Coaches page`.
