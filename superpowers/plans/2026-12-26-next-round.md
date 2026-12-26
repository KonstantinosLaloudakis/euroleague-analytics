# Next Round Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A page with a short preview of every game of the next round: forecast, what is at stake, what to expect, who missed the last game, history.

**Architecture:** `next_round.py` (numbers) and `build_next_round.py` (file) write `docs/data/current/next_round.json`; `docs/next-round-core.js` (no DOM) and `docs/next-round.js` draw `docs/next-round.html`. The season simulation is reused through a small refactor of `simulate_monte_carlo.py`.

**Tech Stack:** Python/pandas/numpy, vanilla JS, pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-26-next-round-design.md` (binding; read it whole)

## Global Constraints

- No libraries, no requests to the league, no year hardcoded in Python outside a named constant (`tests/test_no_hardcoded_season.py`). No other published data file changes.
- The spec's words. Spell "EuroLeague". Never "will" about a player or a result; no injury claims; no claim that an absence costs points. Text at least 12px, stand-alone links 44px; works at 360px without sideways page scroll; colours from the site's variables. Escape everything put into HTML.
- Plain, short English in UI and comments, in the style of the neighbouring code. Reuse before writing: `simulate_monte_carlo`, `coach_pages`, `player_games.DTYPES`, `write_if_changed`, `RivalryText`, `PlayerLinks`, `PlayerNames`, `ClubLinks`, `TeamLogos`, `club-ui.css`, `error-state.js`.
- Work only in `C:/Users/klalo/PycharmProjects/pythonProject-clock`, branch `feat/next-round`. Python: `../pythonProject/.venv/Scripts/python.exe`. Never change the other `pythonProject*` folders. Do not push. Do not commit `data_cache/player_games_2026_fetched.json`. Commit messages end with a `Co-Authored-By:` line for your model.

## Review Focus

1. Sides: home and away in the stakes split, the margin's sign, scores of played games, `h2h.html?a=&b=`.
2. The same chance "now" as Title Race; the simulation's own output unchanged byte for byte.
3. Edges of the season: before the first game, round 1, fewer than 8 games, the last round, a finished regular season, the days after the rollover, a round half played, a postponed game.
4. A very one-sided game (few simulated seasons on one side, or none): no NaN, no invented stakes.
5. A player who changed clubs, whose club's latest game is missing from the box scores, or who missed 1, 5 and 6 games.

### Task 1: Numbers and file

**Files:** Create `next_round.py`, `build_next_round.py`, `docs/data/current/next_round.json`, `tests/test_next_round.py`, `tests/test_build_next_round.py`. Modify `simulate_monte_carlo.py`, `tests/test_monte_carlo.py`, `refresh_all.py`, `tests/test_pipeline_order.py`, `CLAUDE.md` (pipeline list, Key Data Files entry).

**Interfaces (produces):** the JSON of the spec, documented in the docstring of `build_next_round.py`; `simulate_monte_carlo.load_season()` (teams, played, remaining with their game codes, prior) and `simulate_season(..., margins=None)`: a list that receives each remaining game's simulated margins in order.

- [ ] **Step 1:** Before touching it, run `simulate_monte_carlo.py` with `EUROLEAGUE_ROUND_SUFFIX=_R19` from a scratch copy of its inputs and keep the output. Refactor with a failing test for `margins`. Same bytes after.
- [ ] **Step 2:** Failing tests on hand-made data: stakes (the line chosen, a tie, 2.9 and 3.0 points, three standard errors, 0 seasons on one side, home and away), expectation (7 and 8 games, a clear and an unclear case, both directions, a game on the same date does not count), absences (1, 5 and 6 games, 4 and 5 played, 19.9 and 20 minutes, a player now at another club), order, each status.
- [ ] **Step 3:** Write the numbers and the builder. Compare with the spec's trial figures and explain every difference larger than 1 point (or 0.02 for r and b) in the report. For round 20: `now` equal to `teams[].top4_pct/top6_pct/top10_pct` of `dashboard.json` for every club shown.
- [ ] **Step 4:** Prove the stakes with a separate short script: rebuild one game's split from raw simulation arrays with its own few lines, and rerun the replay of rounds 6 to 18 (mean difference and average miss against the next round's chance).
- [ ] **Step 5:** Failure rules with tests; pipeline step and order test; CLAUDE.md. A run takes under about 15 s. A second run changes no bytes. Commit `feat: next round data`.

### Task 2: Page, links, About

**Files:** Create `docs/next-round.html`, `docs/next-round.js`, `docs/next-round-core.js`, `tests/test_next_round_page.py`, `tests/js/next-round-core.test.js`, `tests/js/next-round-page.test.js`. Modify `docs/nav.js`, `docs/season.js` (and its styles), `docs/h2h.js`, `docs/about.html`, `CLAUDE.md` (Pages), `superpowers/feature-ideas.md`.

**Interfaces (consumes):** `next_round.json` as in the docstring of `build_next_round.py`; `rivalry_notes.json` through `RivalryText`.

- [ ] **Step 1:** Failing core tests: every sentence and percentage rule of the spec, one shared and two different stake lines, null stakes for one and both, played game, each status, escaping.
- [ ] **Step 2:** Failing page tests (`page-harness.js`): the real file, file missing, notes missing, each status, a hash to an existing and an unknown game, old dates.
- [ ] **Step 3:** The page, then the links on the forecast cards and Head-to-Head with tests, the menu entry.
- [ ] **Step 4:** Look at it in a browser at 1280 and 360 px: the page, a card reached by hash, the forecast tab, Head-to-Head for a pair of the round and another; console clean. Screenshots in the workspace.
- [ ] **Step 5:** About with a test that its figures equal `check` (as the other About tests, skipped once a later season is finished), CLAUDE.md, the rollover note, feature list. Full suites. Commit `feat: Next Round page`.
