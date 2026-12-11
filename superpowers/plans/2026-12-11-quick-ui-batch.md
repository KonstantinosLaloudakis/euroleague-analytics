# Quick UI Fix Batch Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix backlog items 14, 21, 23, 27, 28, 29, 32 (small UI issues, mostly on phones).

**Architecture:** Page-local edits in `docs/` (inline `<style>` in each page's HTML plus its JS file). Reuse
`PlayerNames` (`docs/names.js`), `PlayerLinks` (`docs/player-links.js`) and `TeamLogos` (`docs/team-logos.js`).

**Tech Stack:** Vanilla JS, CSS, Plotly (Replay). Static-check tests in pytest (`tests/`), JS unit tests with `node --test`.

**Spec:** `superpowers/specs/2026-12-11-quick-ui-batch-design.md`

## Global Constraints

- Phone breakpoint is `max-width: 640px` (matches `.pn-short` in `docs/style.css`), except where a page already uses another one for the same element.
- Desktop (1280px) appearance unchanged except items 27, 28, 32.
- Never format names ad hoc: `PlayerNames.short/surname`; links via `PlayerLinks.link(name, label)` (it escapes `label`).
- Team logos via `TeamLogos.html(code, {size: 18})`; a page using it must load `team-logos.js` before its own script.
- Text contrast ≥ 4.5:1 on its background.
- No horizontal overflow at 390px; no page errors.
- Tests: `.venv/Scripts/python.exe -m pytest tests/ -q` and `node --test tests/js/*.test.js` stay green.
- Never touch the untracked `analysis/` folder.

## Review Focus

- A team whose full name fits a slot (e.g. "Olympiacos" in a 110px slot) must keep its full name; only overflowing names become codes.
- A bracket slot with no team yet ("Waiting...") must not be turned into a code or break.
- Shot Lab with a team or player selected must still show coloured +/- diffs as today.
- Replay on desktop must still show the in-chart title.
- Lineups names must still be links where a career page exists.

---

### Task 1: Phone filters on one row (14) and Lineups surnames (23)

**Files:**
- Modify: `docs/players.html` (`.players-filters` CSS, the `@media (max-width: 480px)` rules around line 155)
- Modify: `docs/records.html` (`.filter-row` CSS, line 26) and `docs/records.js` (filter markup at line 102) only if markup must change
- Modify: `docs/lineups.js:122`, `docs/lineups.html` (inline CSS)
- Test: `tests/test_quick_ui_batch.py` (new)

- [ ] **Step 1: Write failing static tests** in `tests/test_quick_ui_batch.py`:
  - `test_lineups_uses_surname_on_phones`: `docs/lineups.js` contains `PlayerNames.surname(`; `docs/lineups.html` has a `@media (max-width: 640px)` rule.
  - `test_players_filters_selects_not_full_width_on_phones`: `docs/players.html` no longer contains `.players-filters select { min-width: 100%; }`.
- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_quick_ui_batch.py -q`; expected FAIL.
- [ ] **Step 3: Player Stats.** At ≤480px the search input stays full width; the two selects share one row (each `flex: 1 1 0; min-width: 0`); the position buttons stay one row. Applies to both `#lb-filters` and `#rapm-filters`.
- [ ] **Step 4: Records.** At 390px "Career minimum:" and its select sit on one row (the select is as wide as its content, not 343px); the legend wraps below. Find what makes the select full width (page CSS or `style.css`) and override it for `.filter-row select` only.
- [ ] **Step 5: Lineups.** Each player renders as `<span class="lu-name-short">${PlayerLinks.link(n, PlayerNames.short(n))}</span><span class="lu-name-sur">${PlayerLinks.link(n, PlayerNames.surname(n))}</span>`, comma-separated as now; `lineups.html` CSS hides `.lu-name-sur` by default and swaps at `max-width: 640px`.
- [ ] **Step 6: Run** both test suites; expected all pass.
- [ ] **Step 7: Browser check** at 390px and 1280px on `players.html`, `records.html`, `lineups.html` (server: `cd docs && python -m http.server 8765 --bind 127.0.0.1`): filters as described, no overflow, Lineups rows show surnames on phones.
- [ ] **Step 8: Commit** `fix: phone filters on one row, surnames in Lineups on phones`.

### Task 2: Replay chart on phones (21)

**Files:**
- Modify: `docs/app.js` (`_buildWPChart` ~line 270, `_buildMarginChart` ~line 365)
- Test: `tests/test_quick_ui_batch.py`

- [ ] **Step 1: Failing test** `test_replay_charts_phone_layout`: `docs/app.js` contains a phone check (`matchMedia('(max-width: 640px)')`) used by both chart builders.
- [ ] **Step 2: Run it**; expected FAIL.
- [ ] **Step 3: Implement.** One helper `_isPhone()` returning `window.matchMedia('(max-width: 640px)').matches`. On phones both layouts: no `title`, `margin.t` small (about 30), and the top team annotation (WP: `<b>${ta}</b>` at y 97; Margin: "▲ … leading" at y 0.96) moves above the plot area (`yref: 'paper'`, `y: 1`, `yanchor: 'bottom'`) so it cannot overlap "Q1". Desktop layout byte-for-byte as today.
- [ ] **Step 4: Run** both test suites; pass.
- [ ] **Step 5: Browser check** `replay.html` at 390px for both chart modes (WP and Score Margin buttons): no title, team label clear of "Q1"; at 1280px title still there. Screenshot both.
- [ ] **Step 6: Commit** `fix: Replay chart drops its title and moves team labels clear of Q1 on phones`.

### Task 3: Contrast leftovers (27) and Shot Lab vs Avg (29)

**Files:**
- Modify: `docs/playoffs.js:210` and/or `docs/style.css` (`.season-banner a`), `docs/records.html:31`
- Modify: `docs/shots.js` (~lines 300–326)
- Test: `tests/test_quick_ui_batch.py`

- [ ] **Step 1: Failing tests:**
  - `test_records_legend_not_hardcoded_slate`: `docs/records.html` does not contain `#334155`.
  - `test_season_banner_links_styled`: `docs/style.css` has a `.season-banner a` rule.
  - `test_shots_vs_avg_league_dash`: `docs/shots.js` sets the vs-Avg cell to `–` when the selection is League Average (assert the source references the league-selection check inside the zone-table builder; pick an assertion that fails today).
- [ ] **Step 2: Run them**; expected FAIL.
- [ ] **Step 3: Implement.** `.filter-legend` colour `var(--text-muted)`. `.season-banner a` uses the site's link accent (as `.player-link` does in `style.css`), underlined, readable (≥4.5:1). Shot Lab: in the zone table, when the selection is League Average every vs-Avg cell is `–` (neutral class); otherwise a diff that rounds to 0.0 prints `0.0` (never `-0.0`).
- [ ] **Step 4: Run** both suites; pass.
- [ ] **Step 5: Browser check:** `playoffs.html` banner link, `records.html` legend, `shots.html` with League Average selected and with a team selected (diffs still coloured), at 390px and 1280px.
- [ ] **Step 6: Commit** `fix: readable banner link and Records legend, Shot Lab vs Avg dash for league view`.

### Task 4: Team logos in the bracket (28) and Game Control (32)

**Files:**
- Modify: `docs/playoffs.html` (add `<script src="team-logos.js">` before `playoffs.js`; `.seed-color` CSS), `docs/playoffs.js` (seed render ~line 445)
- Modify: `docs/game-control.html` (script tag), `docs/game-control.js` (~lines 254 and 283)
- Test: `tests/test_quick_ui_batch.py`

- [ ] **Step 1: Failing tests:**
  - `test_playoffs_and_gc_load_team_logos`: both HTML files include `team-logos.js` before their page script.
  - `test_gc_no_colour_dots`: `docs/game-control.js` no longer contains `border-radius:50%;background:${color}`.
  - `test_bracket_seed_logo_and_fit`: `docs/playoffs.js` calls `TeamLogos.html(` in the seed renderer and defines `fitSeedNames`.
- [ ] **Step 2: Run them**; expected FAIL.
- [ ] **Step 3: Bracket.** Seed markup: logo (`TeamLogos.html(team.team, {size: 18})`) in place of the `.seed-color` bar; `.seed-name` carries `data-full`, `data-code` and `title` (full name). `fitSeedNames()` sets each `.seed-name` to its full name, then switches to the code where `scrollWidth > clientWidth`; skip elements without `data-code` ("Waiting..."). Call it after every bracket render and on `resize` (debounced ~150ms).
- [ ] **Step 4: Game Control.** Replace the dot spans in `renderLeaderboard` and `renderTeamGrid` with `TeamLogos.html(code, {size: 18})` plus a small gap; drop now-unused `color` variables.
- [ ] **Step 5: Run** both suites; pass.
- [ ] **Step 6: Browser check** at 1280px and 390px: `playoffs.html` no seed name has an ellipsis (codes appear only in narrow slots, e.g. play-in), logos show; `game-control.html` leaderboard and chips show logos. No overflow, no page errors.
- [ ] **Step 7: Commit** `fix: logos and fitted names in the bracket, logos on Game Control`.
