# Readability and Consistency Batch Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix backlog items 30 (one "last updated" line), 26 (11px text floor), 31 (About contents).

**Architecture:** The pipeline writes a tiny `docs/data/current/updated.json`; a shared `docs/updated-stamp.js` renders it
on every data page. Text sizes and About are page-local CSS/HTML edits.

**Tech Stack:** Python (pipeline export), vanilla JS/CSS, pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-11-readability-batch-design.md`

## Global Constraints

- Stamp copy, exactly: `Round 16 · Updated 11 Dec 2026, 16:14 UTC` (middle dot `·`, en-GB day-month-year, 24h UTC);
  without a round: `Updated 11 Dec 2026, 16:14 UTC`.
- `updated.json` shape: `{"updated": "2026-12-11T16:14:07Z", "round": 16, "season": 2026}`; same `updated` value as
  `dashboard.json` in the same run.
- Every page except `about.html` has `<p id="last-updated" class="last-updated" hidden></p>` inside `header.page-head`
  and loads `updated-stamp.js`.
- Text floor 11px (`0.6875rem`) for visible HTML text and the site's own SVG text; Plotly internals excluded.
- Phone breakpoint `max-width: 640px`; tap targets ≥ 44px on phones; no horizontal overflow at 390px; no page errors
  (Cloudflare insights CORS on localhost is expected).
- Scripts never hardcode a season year (`tests/test_no_hardcoded_season.py`).
- Tests: `.venv/Scripts/python.exe -m pytest tests/ -q` (461 pass now) and `node --test tests/js/*.test.js` (156 pass).
- Never touch the untracked `analysis/` folder.

## Review Focus

- `updated.json` missing or 404 (e.g. archived season views): the stamp stays hidden, no console error.
- Pages that previously showed a different time (recap, replay, shots) now show the same text as the Hub.
- Bigger header text in narrow table columns (Game Finder, Records) must not push tables into page overflow at 390px (tables may scroll inside their own wrapper as today).
- About jump links land with the heading visible below the sticky nav.
- The CLAUDE.md "Key Data Files" list mentions the new `updated.json`.

---

### Task 1: One "last updated" line (30)

**Files:** Create `docs/updated-stamp.js`, `tests/js/updated-stamp.test.js`, `tests/test_updated_stamp.py`, `docs/data/current/updated.json`. Modify `export_dashboard_data.py` (~line 1177 sets `'updated'`; also check ~line 3791 for a second `updated` and whether it feeds a page stamp), every `docs/*.html` except About, and the stamp code in `h2h.js`, `mvp.js`, `players.js`, `playoffs.js`, `recap.js`, `season.js`, `team.js`, the inline script in `replay.html`, plus any other found by grep. `CLAUDE.md` Key Data Files.

**Interfaces — Produces:** `UpdatedStamp.format({updated, round}) -> string` (pure; returns `''` for a missing/invalid `updated`); `UpdatedStamp.show()` (fetches `data/current/updated.json`, fills and unhides `#last-updated`, swallows errors).

- [ ] **Step 1: Failing node tests** in `tests/js/updated-stamp.test.js` (load the file the way other tests in `tests/js/` load browser globals): `format({updated:'2026-12-11T16:14:07Z', round:16})` → `'Round 16 · Updated 11 Dec 2026, 16:14 UTC'`; round `0`/missing → `'Updated 11 Dec 2026, 16:14 UTC'`; `updated` missing or `'garbage'` → `''`; a time near midnight UTC (`'2026-12-10T23:30:00Z'`) stays on 10 Dec regardless of the machine's timezone.
- [ ] **Step 2: Failing pytest** in `tests/test_updated_stamp.py`: every `docs/*.html` except `about.html` contains `id="last-updated"` inside its `page-head` header and `<script src="updated-stamp.js">`; no `docs/*.js` other than `updated-stamp.js` writes `last-updated` (grep for `'last-updated'` / `"last-updated"`); `export_dashboard_data.py` has a function `write_updated_json(path, updated, round_num, season)` and a test calls it on a tmp path and checks the JSON shape.
- [ ] **Step 3: Run both**; expected FAIL.
- [ ] **Step 4: Implement** `write_updated_json` and call it right after `dashboard.json` is written, with the same `updated` value. Generate the committed `docs/data/current/updated.json` from the current `dashboard.json` values (call the function; do not run the full pipeline). If the pipeline's `--commit` staging list needs it, add it.
- [ ] **Step 5: Implement** `docs/updated-stamp.js` (formats with `Intl`/`toLocaleDateString` using `timeZone: 'UTC'`), add the element + script to every page but About, remove the old stamp code, and run `UpdatedStamp.show()` on load from the shared script itself.
- [ ] **Step 6: Run** both suites; pass.
- [ ] **Step 7: Browser** at 390px and 1280px on all 20 non-About pages: same stamp text everywhere, placed in the header; rename `updated.json` temporarily and confirm the line hides with no console error (restore it). Screenshots `.playwright-mcp/read-t1-*.png`.
- [ ] **Step 8: Commit** `fix: one "last updated" line on every data page`.

### Task 2: 11px text floor (26)

**Files:** inline `<style>` of affected pages, `docs/style.css`, JS that builds markup or SVG with small font sizes (e.g. `playoffs.js`, `season.js` standings, `game-control.js`, `finder.js`, `records.js`); Test: `tests/test_text_floor.py`.

- [ ] **Step 1: Measure first.** With Playwright at 390px and 1280px on all 21 pages, list every visible element with own text (and every SVG `<text>` outside `.js-plotly-plot`) whose computed font-size < 11px: page, selector, size. Put the table in the report.
- [ ] **Step 2: Failing test** `tests/test_text_floor.py`: no `font-size` under 11px (`px` values < 11, `rem`/`em` values < 0.6875 where the root is 16px) in `docs/style.css` and `docs/*.html` inline styles, except an explicit allow-list for Plotly config objects in JS and any deliberate exception recorded in the test with a reason. Also scan JS template strings for `font-size:` < 11px.
- [ ] **Step 3: Run it**; FAIL.
- [ ] **Step 4: Implement:** raise each to 11px (`0.6875rem` in rem-based rules). Check layout at 390px after each page.
- [ ] **Step 5: Run** both suites; pass.
- [ ] **Step 6: Browser:** re-run the Step 1 scan; expect zero results; no page overflow at 390px. Screenshots of the pages with the most changes `.playwright-mcp/read-t2-*.png`.
- [ ] **Step 7: Commit** `fix: no page text under 11px`.

### Task 3: About contents (31)

**Files:** `docs/about.html`; Test: `tests/test_about_contents.py`.

- [ ] **Step 1: Failing test:** `about.html` has a `nav.about-toc` (or similar) whose links point to `#id`s that exist on the section headings, one per `<h3>` section; every section has a back link to the contents.
- [ ] **Step 2: Run it**; FAIL.
- [ ] **Step 3: Implement:** contents list after the header, two columns desktop / one column phones, links ≥ 44px tall on phones; stable kebab-case ids; `scroll-margin-top` so headings clear the sticky nav; "Back to contents ↑" per section. Keep the existing About copy unchanged.
- [ ] **Step 4: Run** both suites; pass.
- [ ] **Step 5: Browser** at 390px and 1280px: each link lands with its heading visible below the nav; back links return; no overflow. Screenshots `.playwright-mcp/read-t3-*.png`.
- [ ] **Step 6: Commit** `fix: contents list with jump links on About`.
