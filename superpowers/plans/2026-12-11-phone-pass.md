# Phone Pass Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix backlog items 19, 20, 22, 24 on phones.

**Architecture:** Page-local CSS (inline `<style>` in each page) and small JS changes in each page's script.
Shared rules go in `docs/style.css` only when they serve several pages.

**Tech Stack:** Vanilla JS, CSS, Plotly (MVP timeline). Static-check tests in pytest, JS unit tests with `node --test`.

**Spec:** `superpowers/specs/2026-12-11-phone-pass-design.md`

## Global Constraints

- Phone breakpoint: `max-width: 640px`. Detect in JS with `window.matchMedia('(max-width: 640px)').matches`.
- Desktop (1280px) unchanged in every touched area.
- Tap targets on phones: at least 44px tall (or a 44px hit area via padding).
- No horizontal page overflow at 390px; no page errors (Cloudflare insights CORS errors on localhost are expected).
- Logos via `TeamLogos.html`, names via `PlayerNames`; never format names ad hoc.
- Tests: `.venv/Scripts/python.exe -m pytest tests/ -q` (455 pass now) and `node --test tests/js/*.test.js` (148 pass) stay green.
- Browser checks against `http://127.0.0.1:8765` (start `cd docs && python -m http.server 8765 --bind 127.0.0.1` if down).
- Never touch the untracked `analysis/` folder.

## Review Focus

- Team picker row: selecting a team (tap, URL `?team=`, default leader) must bring the selected chip into view without scrolling the page vertically.
- MVP timeline: rotating a phone or resizing across 640px need not re-render, but the toggle must not break when pressed repeatedly.
- Game Finder: a search that returns zero results or an error must still allow Edit; Back/Forward through searches (history mode) keeps the summary in step with the results.
- Tap targets: enlarged controls must not wrap rows into overflow at 390px (Records filter row, Recap pills).
- Desktop: no visual change on any touched page.

---

### Task 1: Team pickers become a swipeable row on phones (19)

**Files:** `docs/team.html`, `docs/team.js`, `docs/network.html`, `docs/network.js`, `docs/game-control.html`, `docs/game-control.js`; Test: `tests/test_phone_pass.py` (new)

- [ ] **Step 1: Failing tests** in `tests/test_phone_pass.py`: `test_team_pickers_scroll_row_on_phones` — each of the three HTML files has a `@media (max-width: 640px)` rule for `.team-selector-grid` containing `overflow-x: auto` and `grid-auto-flow: column`; `test_selected_chip_scrolls_into_view` — each of the three JS files calls `scrollIntoView(` in its select-team path.
- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_phone_pass.py -q`; expected FAIL.
- [ ] **Step 3: CSS.** At ≤640px: one row (`grid-auto-flow: column; grid-auto-columns: max-content; grid-template-columns: none; overflow-x: auto; scroll-snap-type: x proximity`), chips nowrap, row ≤ 80px tall, the last visible chip cut off at the edge so the swipe is discoverable. Override the existing 600/700px two-column rules for phones.
- [ ] **Step 4: JS.** When a team becomes selected, call `chip.scrollIntoView({ behavior: 'smooth', inline: 'center', block: 'nearest' })` only on phones (matchMedia), so the page never jumps vertically.
- [ ] **Step 5: Run** both suites; pass.
- [ ] **Step 6: Browser** at 390px on all three pages: picker row height, the selected team's data visible on the first screen (report its top y), `team.html?team=PAN` centres PAN's chip; 1280px unchanged (screenshot). Screenshots to `.playwright-mcp/phone-t1-*.png`.
- [ ] **Step 7: Commit** `fix: team pickers become a swipeable row on phones`.

### Task 2: MVP Race timeline on phones (22)

**Files:** `docs/mvp.js` (`renderRaceChart`, ~line 289), `docs/mvp.html` (`#race-chart` ~line 240, CSS); Test: `tests/test_phone_pass.py`

- [ ] **Step 1: Failing test** `test_mvp_timeline_top5_toggle`: `docs/mvp.js` contains a phone check and a toggle whose labels include `Show all` and `Show top 5`.
- [ ] **Step 2: Run it**; FAIL.
- [ ] **Step 3: Implement.** On phones draw the first 5 of the already-sorted players; a button below the chart toggles all/top 5 and re-renders. Legend below the plot (`orientation: 'h'`, bottom margin large enough) and clear of the "Round" axis title; chart height may grow on phones to fit the legend. Desktop: all players, no button, layout as today.
- [ ] **Step 4: Run** both suites; pass.
- [ ] **Step 5: Browser** at 390px: 5 lines, legend readable and not overlapping "Round", toggle works 3 times in a row; 1280px unchanged. Screenshots `.playwright-mcp/phone-t2-*.png`.
- [ ] **Step 6: Commit** `fix: MVP Race timeline shows the top 5 on phones with a show-all toggle`.

### Task 3: Game Finder on phones (24, and item 20's Game Finder controls)

**Files:** `docs/finder.html`, `docs/finder.js` (`onSubmit` ~line 250, `runSearch` ~line 235, result bar ~line 346); Test: `tests/test_phone_pass.py`

- [ ] **Step 1: Failing tests** `test_finder_collapses_after_search` (finder.js toggles a collapsed state on the form and renders an Edit button) and `test_finder_tap_targets` (finder.html phone rule sets `min-height: 44px` for the form's controls).
- [ ] **Step 2: Run**; FAIL.
- [ ] **Step 3: Collapse.** On phones, after `runSearch` renders (any outcome, including zero results or an error), hide the form fields and show one line: a summary of the search (reuse the text the result bar already builds if it describes the search; otherwise build it from `readForm()` values: conditions, seasons, player) plus an "Edit" button that reopens the form and focuses its first field. Loading with a search in the URL shows the summary; history navigation keeps it in step. Desktop never collapses.
- [ ] **Step 4: Tap targets** (phones): phase/milestone checkboxes with their labels, "+ Add condition", condition fields, example chips, Edit button ≥ 44px tall.
- [ ] **Step 5: Run** both suites; pass.
- [ ] **Step 6: Browser** at 390px: before search the form is open; run an example search, the first result is on the first screen; Edit reopens; a zero-result search still offers Edit; 1280px unchanged. Screenshots `.playwright-mcp/phone-t3-*.png`.
- [ ] **Step 7: Commit** `fix: Game Finder form folds into a summary after a search on phones`.

### Task 4: Tap targets on other pages (rest of 20)

**Files:** `docs/records.html`, `docs/recap.html`, the GCI History page (find the team pills), `docs/playoffs.html` ("→" series link), tab buttons in `docs/lineups.html`, `docs/pace.html`, `docs/replay.html`, `docs/records.html`, `docs/compare.html` ("View career"), `docs/index.html` ("Full recap →"); shared rule in `docs/style.css` if several pages share a class; Test: `tests/test_phone_pass.py`

- [ ] **Step 1: Measure first** at 390px with Playwright: each listed element's height (record the before numbers in the report).
- [ ] **Step 2: Failing test** `test_phone_tap_targets`: each touched page (or `style.css` for shared classes) has a `max-width: 640px` rule with `min-height: 44px` for the listed selectors.
- [ ] **Step 3: Run it**; FAIL.
- [ ] **Step 4: Implement** phone-only rules: `min-height: 44px` with centred content for buttons, pills and selects; padding to a 44px hit area for inline links. No desktop change.
- [ ] **Step 5: Run** both suites; pass.
- [ ] **Step 6: Browser** at 390px: re-measure every element (≥ 44px), no page overflow, pill rows wrap cleanly; 1280px spot-check unchanged. Screenshots `.playwright-mcp/phone-t4-*.png`.
- [ ] **Step 7: Commit** `fix: 44px tap targets on phones`.
