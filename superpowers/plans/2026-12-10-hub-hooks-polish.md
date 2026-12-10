# Hub hooks polish Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the three Season Hub cards read well at a glance and in a screenshot.

**Architecture:** Add three fields to the data the pipeline writes (`step` on milestones; `team_pts`, `opp_pts` on On-this-day games), then update `docs/hub-hooks.js` and the inline styles in `docs/index.html`.

**Tech Stack:** Python + pandas (pytest), vanilla JS (node:test).

**Spec:** `superpowers/specs/2026-12-10-hub-hooks-polish-design.md`

## Global Constraints

- Achievement text bold + `var(--accent-purple)`; names normal weight, primary colour. On-this-day stat line bold, primary colour.
- Logos via `TeamLogos.html(code, { size: 18 })` (passed in through `deps.logo`, like `hub-latest.js`); no grey team code in Milestones/Hot streaks.
- Progress bar: 4px, rounded, track `var(--border)`, fill `var(--accent-purple)`, width = `(step - gap) / step` as a percent; `role="progressbar"`, `aria-valuenow` (rounded percent), `aria-valuemin="0"`, `aria-valuemax="100"`, `aria-label` "3,988 of 4,000 points" (current total = value − gap, thousands separators, same stat words as the line).
- Player links in the cards: underline on `:hover` and `:focus-visible` only.
- Footer `.65rem`, `var(--text-secondary)`, no extra opacity.
- On-this-day line: year as a small muted tag, name, bold stats, then ` · ` + score with club names from `TEAM_NAMES` (`deps.names`), e.g. `Partizan 98–89 Anadolu Efes` (en dash U+2013, team's name and points first; code when a name is missing) linked to Replay; with `team_pts` or `opp_pts` missing, `Partizan vs Anadolu Efes`. (Owner decision mid-build: codes are cryptic.)
- Everything still escaped; names via `PlayerNames`/`PlayerLinks` as today.
- Output files still rewritten only when bytes change.

## Review Focus

1. An old game with missing `team_pts`/`opp_pts` in the box scores: the line falls back to `Partizan vs Anadolu Efes`, no "undefined" or "NaN".
2. An old club with no logo file: `TeamLogos.html` falls back to its badge; the line still reads.
3. Progress bar at the edges: gap equal to the step (just passed the previous milestone) → near 0%, never negative; never over 100%.
4. A `games` milestone ("1 from 200 games"): label reads "199 of 200 games".
5. Phone width: logo, name and bold achievement wrap cleanly inside the card; no horizontal scroll.

---

### Task 1: Data fields

**Files:**
- Modify: `round_hooks.py` (milestone dicts gain `'step': STEPS[stat]`; On-this-day game dicts gain `'team_pts'` and `'opp_pts'` as int or `None` when missing)
- Regenerate: `docs/data/current/round_hooks.json`, `docs/data/current/on_this_day.json` (run `.venv/Scripts/python.exe build_round_hooks.py`; it fetches the roster over the network; do not commit `data_cache/roster_*.json`)
- Test: `tests/test_round_hooks.py`

- [ ] **Step 1: Failing tests:** `test_milestone_has_step` (reached pts → `step == 1000`; upcoming fg3m → `step == 100`); `test_on_this_day_scores` (a game with team_pts 98, opp_pts 89 → those ints; a row with NA team_pts → `None`).
- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_round_hooks.py -q` — new tests fail.
- [ ] **Step 3: Implement**, then regenerate both JSON files; a second build run writes nothing.
- [ ] **Step 4: Run** `.venv/Scripts/python.exe -m pytest tests/ -q` — all pass.
- [ ] **Step 5: Commit** `feat: step and game scores in round hooks data`

### Task 2: The cards

**Files:**
- Modify: `docs/hub-hooks.js`, `docs/index.html` (inline styles), `tests/js/hub-hooks.test.js`

**Interfaces:**
- Consumes: Task 1's `step`, `team_pts`, `opp_pts`. `deps` gains `logo: (code, size) => html` (same as `hub-latest.js`'s bootstrap).

- [ ] **Step 1: Failing tests:** achievement wrapped in the bold accent element for a reached, an upcoming and a streak line; `deps.logo` called with the team code and 18 and no team-code text span rendered; progress bar for gap 12, value 4000, step 1000 → width `98.8%`, `aria-valuenow="99"`, `aria-label="3,988 of 4,000 points"`; games milestone gap 1, value 200 → `aria-label="199 of 200 games"`; gap 1000 with step 1000 → `0%`; score line `Partizan 98–89 Anadolu Efes` with an en dash; missing scores → `Partizan vs Anadolu Efes`; missing name → code; year rendered in its tag element.
- [ ] **Step 2: Run** `node --test tests/js/hub-hooks.test.js` — new tests fail.
- [ ] **Step 3: Implement** in `hub-hooks.js` and the styles in `index.html` (hover/focus underline, footer size, bar, year tag, logo spacing).
- [ ] **Step 4: Run** `node --test tests/js/*.test.js` and `.venv/Scripts/python.exe -m pytest tests/ -q` — all pass.
- [ ] **Step 5: Commit** `feat: clearer Hub milestone, streak and On this day cards`

## Owner decision after Task 2 (2026-12-10)

The progress bar is replaced by a muted count `3,988 / 4,000` after each Coming-up line (`hub-hook-count`,
`var(--text-secondary)`, smaller, `white-space: nowrap`): Coming up lists only players within about one game of a
milestone, so the bar was always 95–100% full. The On this day score (`Partizan 93–92 Anadolu Efes`) gets
`white-space: nowrap` on the score so it never breaks after the en dash. Tests: count `3,988 / 4,000` and
`199 / 200` for the games case; no `progressbar` anywhere; reached lines have no count.
