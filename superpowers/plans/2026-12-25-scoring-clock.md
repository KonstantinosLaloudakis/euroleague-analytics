# Scoring Clock Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A card on Careers pages that shows in which part of the game a player has scored, per minute on court, with an honest test of the last five minutes.

**Architecture:** `scoring_clock.py` (numbers), `build_scoring_clock.py` (files), one `docs/data/scoring_clock.json`; `docs/scoring-clock-core.js` (model and sentences), drawn by `player.js`.

**Tech Stack:** Python/pandas, vanilla JS, pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-25-scoring-clock-design.md` (binding; read it whole)

## Global Constraints

- No libraries, no requests to the league, no year hardcoded in Python (`tests/test_no_hardcoded_season.py`). No other published data file changes.
- The spec's words. Spell "EuroLeague". New text at least 12px; works at 360px without sideways page scroll; colours from the site's variables. Escape everything put into HTML. Names through `PlayerNames`/`PlayerLinks`.
- Play-by-play in file order through `pbp_order.in_play_order`, never sorted by NUMBEROFPLAY; source `build_lineups.pbp_source`.
- Plain, short English in UI and comments, in the style of the neighbouring code. Reuse before writing: made-shot types, `mark_beyond`, `write_if_changed`, `player_games.DTYPES`.
- Work only in `C:/Users/klalo/PycharmProjects/pythonProject-clock`, branch `feat/scoring-clock`. Python: `../pythonProject/.venv/Scripts/python.exe`. Never touch the other `pythonProject*` folders. Do not push. Commit messages end with a `Co-Authored-By:` line for your model.

## Review Focus

1. A basket at a period's last second or with the next period's MINUTE lands in its own block; second overtimes land in the ninth.
2. A game with a rotation file but no play-by-play (or the reverse) counts for nobody, instead of adding minutes without points.
3. A listed player with no free throws, no overtime, or few last-block minutes: no NaN, no division by zero, card still right.
4. Current season missing, half-fetched or broken: old file kept, exit 0. Two-club players and players with a changed name: one row.
5. A player who is not listed, a missing or old-shaped file: Careers page unchanged, no error in the console beyond the browser's own.

### Task 1: Numbers, file, card, About

**Files:** Create `scoring_clock.py`, `build_scoring_clock.py`, `docs/scoring-clock-core.js`, `docs/data/scoring_clock.json`, `tests/test_scoring_clock.py`, `tests/test_build_scoring_clock.py`, `tests/test_scoring_clock_page.py`, `tests/js/scoring-clock-core.test.js`. Modify `docs/player.html`, `docs/player.js`, `docs/about.html`, `refresh_all.py`, `tests/test_pipeline_order.py`, `CLAUDE.md`, `superpowers/feature-ideas.md`, and page tests as needed (`tests/js/player-scouting-link.test.js` shows how a Careers page is opened).

**Interfaces:** `scoring_clock.blocks(iv)`, `scoring_clock.points(pbp)`, `scoring_clock.payload(games, box)`; `ScoringClockCore.model(file, code, view)` (`view` = `'all'|'field'`, null when not listed), `ScoringClockCore.lastSentence(p)`, `ScoringClockCore.markedLists(file)`. Other names are yours.

- [ ] **Step 1:** Failing Python tests on small hand-made games: blocks of runs across borders and into overtime; points at 0:00 and in a second overtime; games in only one source; league line of a player with two seasons; the test's d, expected and se against numbers worked out by hand; list rule; marks through `mark_beyond`; `check` on constructed seasons and without the current one; file order does not matter.
- [ ] **Step 2:** Write the numbers and builder. Run it. Compare with the spec's expected figures and with these from the probe (all seasons): 217 listed, 12 marked: up Heurtel, Diamantidis, Campazzo, Spanoulis, James, Sloukas; down Motiejunas, Blu, Carroll, Jenkins, Tomic, Booker; Spanoulis per 40: 16.9 21.1 16.2 20.2 14.9 20.4 14.7 27.0, league 15.3 16.0 14.6 16.2 14.3 15.8 13.9 18.3. Explain any difference in the report (this season may have newer games).
- [ ] **Step 3:** Prove points: for every season, a player's points in used games equal his box score there; list the exceptions. Time the run; it must be well under a minute.
- [ ] **Step 4:** Failure rules with their tests; pipeline step and order test.
- [ ] **Step 5:** Failing JS tests (model in both views, sentence, marked lists, overtime line, not listed, missing file), then the card.
- [ ] **Step 6:** Look at it in a browser at 1280 and 360 px: Spanoulis, Tomic, a listed unmarked player, one with `early`, one not listed; both views; console clean. Save screenshots in the workspace.
- [ ] **Step 7:** About with its test, CLAUDE.md, feature list. Full suites. Commit `feat: when a player scores, on the Careers pages`.
