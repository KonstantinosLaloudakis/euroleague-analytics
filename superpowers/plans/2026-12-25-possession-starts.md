# How Possessions Start Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A page that shows what each kind of possession start is worth, for the league and every team since 2007-08, and where each team's margin comes from.

**Architecture:** `possessions.py` stays the one place that cuts a game into possessions and learns how each began; `shot_timing.py` uses it. `possession_starts.py` (pure) and
`build_possession_starts.py` write `docs/data/possession_starts/`. The browser only selects and draws (`possession-starts-core.js`, `possession-starts.js`).

**Tech Stack:** Python/pandas, vanilla JS (IIFE modules), inline SVG, pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-25-possession-starts-design.md`

## Global Constraints

- Static site, no build step, no new libraries; SVG, not Plotly. No new requests to the league.
- One definition: possessions only from `possessions.py`, garbage time only from `lineup_utils._garbage_rows` with `garbage_time.model_wp()`, xPTS only from `build_shot_quality.season_xpts`. Rows in file order (`pbp_order`); never sort by NUMBEROFPLAY.
- `docs/data/timeouts/` must not change by a byte.
- No year hardcoded (`tests/test_no_hardcoded_season.py`); `season_config` has the seasons.
- The words of the spec: no team ranking by points after a start, no claim that a start causes points. Spell "EuroLeague".
- Text at least 12px; tap targets 44px on phones; works at 360px width without sideways page scroll.
- Plain, short English in UI and comments, in the style of the neighbouring files. Escape everything put into HTML.
- Work only in the worktree `C:/Users/klalo/PycharmProjects/pythonProject-births`, branch `feat/possession-starts`. Python: `../pythonProject/.venv/Scripts/python.exe`. Never touch `../pythonProject` or `../pythonProject-scouting`. Do not push. Commit messages end with a `Co-Authored-By:` line for your model.
- Commands under a minute: work on seasons in parallel (at most 6 processes) where a script needs every season.

## Review Focus

1. A steal row written before its turnover row, or two rows away: still a steal (Task 1).
2. A possession after a missed last free throw and a defensive rebound, after a technical free throw by the same team, and after an and-one: the right `start` and `began` (Task 1).
3. The nightly run early in a season: few games, a team with no timeout starts yet, no shot file: valid files and a valid page with dashes (Tasks 2, 3).
4. `?season=1999&team=XXX`, `?season=2021&team=CSK` (all games annulled), a season without real clocks: valid page, no error, dashes for seconds (Task 3).
5. Between the rollover and the first game: the page shows the latest season with a file, without "so far" (Tasks 2, 3).

---

### Task 1: One definition of how a possession starts

**Files:**
- Modify: `possessions.py`, `shot_timing.py`, `tests/test_possessions.py`, `tests/test_shot_timing.py`, `docs/data/shots/clock.json` (generated), `docs/about.html` only if a figure quoted in `#shot-clock` moved

**Interfaces:**
- Produces: `possessions.game_possessions(g)` dicts with `team, pts, ato, kind, row` unchanged plus `start, began, missed, first_shot, second` as in the spec ("One definition"); `possessions.STARTS = ['steal', 'turnover', 'rebound', 'score', 'other']`. `counted_possessions` returns the same enriched dicts.

- [ ] **Step 1: Failing tests in `tests/test_possessions.py`** with its `game(rows)` helper, one per rule of the spec: each `start` with its `began` row; `ST` before and after `TO`; rebound of a missed three gives `missed` = the shot's row, of a missed free throw the free throw's row; and-one then the other team: `score`, `began` = the free throw; first possession of a period and an unrecorded change of team: `other`, `began` None; `second` = points after the offensive rebound, 0 when none scored, None without one, None for the team's rebound row between two free throws of a trip; `first_shot` None for a possession that ends in a turnover.
- [ ] **Step 2:** Write it. Existing tests stay green unchanged.
- [ ] **Step 3:** Compare with `shot_timing.game_situations`' own bookkeeping over two seasons (2013-14, 2025-26): list each kind of disagreement with counts and an example's rows, decide which is right, and fix the shared definition where it is wrong. The table goes into your report.
- [ ] **Step 4: Failing test in `tests/test_shot_timing.py`**: the possession's start and its clock come from `possessions.game_possessions` (a game where the old bookkeeping was wrong). Then change `game_situations`; the previous live event (`since_event`, own rebound) stays its own.
- [ ] **Step 5:** On real data, as tests over one completed season (fast): possessions' points equal the final score in every game. As a one-off for the report: the same for every season.
- [ ] **Step 6:** `build_timeouts.py --all`: no file under `docs/data/timeouts/` changes except what the unchanged code on this branch's base would change too (check by running it before your edit). `build_shot_quality.py --clock`: list how much the shares moved; check `about.html#shot-clock` and its test.
- [ ] **Step 7:** Commit `refactor: one definition of how a possession starts`.

### Task 2: Data

**Files:**
- Create: `possession_starts.py`, `build_possession_starts.py`, `tests/test_possession_starts.py`, `tests/test_build_possession_starts.py`, `docs/data/possession_starts/*.json` (generated)
- Modify: `refresh_all.py` (step 'Possession Starts' right after 'Timeouts', and the `--commit` folder list), `tests/test_pipeline_order.py`

**Interfaces:**
- Consumes: Task 1's possession dicts.
- Produces: the file shapes in the spec, exactly; `possession_starts.STARTS` with `timeout` before `other`; `possession_starts.start_of(q) -> str` (`timeout` when `q['ato']`).

- [ ] **Step 1: Failing tests in `tests/test_possession_starts.py`** on small hand-made games: `timeout` overrides; counted against all possessions (worth leaves out garbage time and period ends, margin does not); a team's margin parts add up to its point difference; `def` of one team = `off` of the other; medians only from timed possessions; negative times out; misses by zone and `quick`; annulled games out; the index sums season files; stability on a constructed case with a known answer.
- [ ] **Step 2:** Write `possession_starts.py`.
- [ ] **Step 3: Failing tests in `tests/test_build_possession_starts.py`**: files and keys; second run changes no bytes; default run rebuilds only the current season and keeps `stability`, `gap` and the fixed parts of `all`; each failure rule of the spec. On the committed data: every season has a file; for every team-season outside the annulled ones margin parts add up to points for minus against in `player_games_{S}.csv`; after-timeout points and possessions equal `docs/data/timeouts/{S}.json`'s `ato` (2021-22 aside, whose annulled games that page keeps).
- [ ] **Step 4:** Write `build_possession_starts.py` after `build_timeouts.py`; refresh step and order test.
- [ ] **Step 5:** Run `--all` (seasons in parallel, under a minute), compare with the probe figures in the spec (the "counted" rule moves them by about 0.01) and look at the sizes (a season file should be about 10 KB).
- [ ] **Step 6:** Run the new tests with `tests/test_pipeline_order.py tests/test_no_hardcoded_season.py tests/test_play_order.py`. Commit `feat: what each possession start is worth`.

### Task 3: The page

**Files:**
- Create: `docs/possession-starts.html`, `docs/possession-starts.js`, `docs/possession-starts-core.js`, `docs/line-chart.js`, `tests/js/possession-starts-core.test.js`, `tests/js/possession-starts-page.test.js`, `tests/test_possession_starts_page.py`
- Modify: `docs/nav.js` (Teams, after Pace: "How Possessions Start"), `tests/js/nav.test.js` if it lists pages, `docs/pace.html` and `docs/timeouts.html`/`timeouts.js` (one link each), `docs/local-players.js` and `docs/local-players.html` (use `line-chart.js`)

**Interfaces:**
- Consumes: Task 2's files; `ClubUI`, `ClubsCore`, `ClubLinks`, `SeasonLinks`, `TeamLogos`.
- Produces: `PossessionStartsCore` = `{parseQuery(search, index), url(season, team, index), worthRows(league), lead(rows), marginRows(teams), teamRows(file, team), missText(misses), NAMES}`; `LineChart.draw(el, svg, options)`: `drawChart` of `local-players.js` moved out, with its number format, series classes and end labels as options. Local Players must look exactly as before.

- [ ] **Step 1:** Move `drawChart` to `docs/line-chart.js`; its existing tests stay green; Local Players' SVG is the same string before and after for three clubs.
- [ ] **Step 2: Failing core tests**: the wrong and missing addresses of Review Focus 4; rows, shares and dashes (under 20 possessions, no real clocks); margin rows in order with parts adding up to the total shown to 0.1; the sentences for plain, tied and early-season data.
- [ ] **Step 3:** Write the core. Sentences are made from the numbers: when a season's order differs (steals not first, long misses quicker) they still read right.
- [ ] **Step 4: Failing page tests** with `tests/js/page-harness.js`: every card of the spec, changing season and team, the address following, a failed season file, a season without clocks, no `open` season.
- [ ] **Step 5:** Write the page. Use the `dataviz` skill for the five line colours (dark background, colour-blind safe, run its validator) and for the marks in the table.
- [ ] **Step 6:** Look at it in a real browser at 1280 and 360 px wide (own headless Chrome through playwright-core, your own port, stop it afterwards): no sideways scroll, no overlaps, every season, no console errors. Save screenshots to the workspace.
- [ ] **Step 7:** Run the JS suite and the page tests (`tests/test_nav_pages.py`, `tests/test_league_spelling.py`, `tests/test_possession_starts_page.py`). Commit `feat: How Possessions Start page`.

### Task 4: About, CLAUDE.md and links

**Files:**
- Modify: `docs/about.html` (section and contents entry, `#pace-and-possessions` one sentence on estimate against count), `tests/test_possession_starts_page.py`, `CLAUDE.md`, `superpowers/feature-ideas.md` (done: page, merge date left for the merge)

- [ ] **Step 1: Failing test**: every figure quoted in `#possession-starts` equals the data, with the skip rule of the spec.
- [ ] **Step 2:** Write the section as the spec's "About, CLAUDE.md" says, in the style of `#local-players`.
- [ ] **Step 3:** CLAUDE.md as the spec lists.
- [ ] **Step 4:** Open points of the earlier reviews that the controller hands over.
- [ ] **Step 5:** Run the tests of every file touched. Commit `docs: How Possessions Start in About and CLAUDE.md`.
