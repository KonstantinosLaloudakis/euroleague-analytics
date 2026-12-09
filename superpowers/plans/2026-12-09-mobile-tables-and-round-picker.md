# Mobile Tables and Round Picker Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Wide tables show that they scroll sideways (edge fade) and keep their name column in place on phones; the Recap round picker becomes one swipeable row on phones.

**Architecture:** A shared helper `docs/scroll-hint.js` (browser global `ScrollHint`, also exported for Node) attaches to every `.scroll-x` and `.tab-bar` element, now and after re-renders, and toggles `can-scroll-left` / `can-scroll-right` classes; CSS in `docs/style.css` turns those into a mask fade. Tables opt into pinned columns with `data-sticky-cols="N"`; the helper measures the first N column widths and sets sticky offsets. Pages add the class, the attribute and the script tag.

**Tech Stack:** Vanilla JS, CSS (`mask-image` with `-webkit-` prefix, `position: sticky`), `node --test`, pytest.

**Spec:** `superpowers/specs/2026-12-09-mobile-tables-and-round-picker-design.md`

## Global Constraints

- No build step, no new libraries. Python tests: `.venv/Scripts/python.exe -m pytest tests/ -q`; JS tests: `node --test tests/js/*.test.js`.
- Helper module shape matches `docs/error-state.js`: an IIFE that sets `window.ScrollHint` and `module.exports`.
- Scrolling elements selected by the helper: `.scroll-x, .tab-bar` (exactly this selector).
- Edge classes: `can-scroll-left`, `can-scroll-right` on the scrolling element; `has-sticky` on it when it contains a `table[data-sticky-cols]`.
- Pinned cells get class `sticky-col`; the last pinned column's cells also get `sticky-col-last`.
- No left fade on a scroller with `has-sticky`. No fade at all when content fits.
- A `.scroll-x` element has no border, background or padding of its own; a bordered card that scrolls moves the scrolling to a plain inner `<div class="scroll-x">`.
- Pinned counts: standings 2, GCI leaderboard 2, Player Stats `mvp-race-tbl` and both `leaderboard-tbl` 2, Finder games view 2, Finder players view 1, career game log 1, Recap box score 1. Lineups: no `data-sticky-cols`.
- Round picker change applies only at `max-width: 640px`; desktop keeps wrapping.
- No page may scroll sideways as a whole at 390px wide.
- Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **A table re-rendered by sorting, filtering or "Show all"** gets its pinned offsets and fade state reapplied; tests pin the pure parts, the browser check covers the rest.
2. **Highlighted, cutoff and totals rows:** pinned cells are opaque in the row's own color; no scrolled text shows through a pinned cell, header included.
3. **A rescan must not loop:** the helper's own class and style changes must not trigger another rescan (observe `childList` only, never `attributes`).
4. **Rows with `colspan` cells** (standings cutoff rows): only cells lying entirely within the first N columns are pinned; column offsets stay aligned with the header.
5. **The round picker opening at the current round must not scroll the page vertically** (no `scrollIntoView`; set `scrollLeft`).

---

### Task 1: Shared scroll helper

**Files:**
- Create: `docs/scroll-hint.js`
- Modify: `docs/style.css` (append a "Horizontal scroll hint" section)
- Test: `tests/js/scroll-hint.test.js`

**Interfaces:**
- Produces: `ScrollHint.edges(scrollLeft, clientWidth, scrollWidth) -> {left: boolean, right: boolean}`; `ScrollHint.stickyLefts(widths: number[], n: number) -> number[]`; `ScrollHint.refresh()` (rescan now); auto-start on `DOMContentLoaded` (or immediately if the document is already parsed).

- [ ] **Step 1: Write the failing tests** in `tests/js/scroll-hint.test.js` (require `../../docs/scroll-hint.js`):

```js
test('no overflow: no fades', () => assert.deepEqual(SH.edges(0, 300, 300), {left: false, right: false}));
test('at start: right only', () => assert.deepEqual(SH.edges(0, 300, 900), {left: false, right: true}));
test('middle: both', () => assert.deepEqual(SH.edges(200, 300, 900), {left: true, right: true}));
test('at end: left only', () => assert.deepEqual(SH.edges(600, 300, 900), {left: true, right: false}));
test('sub-pixel end counts as end', () => assert.deepEqual(SH.edges(599.4, 300, 900), {left: true, right: false}));
test('1px overflow is ignored', () => assert.deepEqual(SH.edges(0, 300, 301), {left: false, right: false}));
test('sticky offsets accumulate', () => assert.deepEqual(SH.stickyLefts([34, 150, 60], 2), [0, 34]));
test('sticky n beyond widths clamps', () => assert.deepEqual(SH.stickyLefts([34], 3), [0]));
test('sticky n of 0', () => assert.deepEqual(SH.stickyLefts([34, 150], 0), []));
```

- [ ] **Step 2: Run** `node --test tests/js/scroll-hint.test.js` — Expected: FAIL (module not found).

- [ ] **Step 3: Implement `docs/scroll-hint.js`.** Tolerance for `edges` is 2px on both ends. Browser part (skipped when `document` is undefined):
  - Track attached scrollers in a `WeakSet`. For each new `.scroll-x, .tab-bar`: a passive `scroll` listener and a `ResizeObserver` on the element and on its first `table` (if any), both calling an update that sets the two edge classes from `edges(...)`.
  - For each `table[data-sticky-cols]` inside a scroller: add `has-sticky` to the scroller; read the first row's cell widths (`getBoundingClientRect().width`, walking `colSpan`); for every row in `thead`, `tbody`, `tfoot`, pin each cell that lies entirely within the first N columns (`sticky-col`, inline `left` from `stickyLefts`), and add `sticky-col-last` to cells ending at column N. Remeasure on resize.
  - A single `MutationObserver` on `document.body` with `{childList: true, subtree: true}` schedules one rescan per animation frame. Never observe attributes.
  - Export `{edges, stickyLefts, refresh}`.

- [ ] **Step 4: Add CSS** to `docs/style.css`:
  - `.scroll-x { overflow-x: auto; -webkit-overflow-scrolling: touch; }`
  - Mask fades (~28px) for `.can-scroll-right`, `.can-scroll-left`, and both, each with `-webkit-mask-image` too; `.has-sticky.can-scroll-left` without `can-scroll-right` gets no mask, and `.has-sticky` with both gets the right fade only.
  - `.sticky-col { position: sticky; z-index: 1; background: var(--sticky-bg, var(--bg-card)); }` and `th.sticky-col { z-index: 2; }`; `.sticky-col-last { box-shadow: inset -1px 0 0 var(--border); }`.

- [ ] **Step 5: Run** `node --test tests/js/*.test.js` — Expected: all pass.

- [ ] **Step 6: Commit** `feat: shared scroll hint and pinned-column helper`.

### Task 2: Apply it to every sideways-scrolling table

**Files:**
- Modify: `docs/index.html`, `docs/season.js` (standings, Hub results strip), `docs/game-control.html` + `docs/game-control.js`, `docs/lineups.html` + `docs/lineups.js`, `docs/players.html` + `docs/players.js`, `docs/finder.html` + `docs/finder.js`, `docs/player.html` + `docs/player.js`, `docs/recap.html` + `docs/recap.js`, `docs/replay.html`, `docs/compare.html` + `docs/compare.js`, `docs/mvp.html`, `docs/network.html`, `docs/pace.html` + `docs/pace.js`, `docs/shots.html`, `docs/title-race.html` + `docs/title-race.js`, `docs/playoffs.html`, `docs/style.css`
- Test: `tests/test_scroll_hint.py`

**Interfaces:**
- Consumes: Task 1's classes and `data-sticky-cols`.

- [ ] **Step 1: Write the failing tests** in `tests/test_scroll_hint.py`:
  - `test_pages_using_scrollers_load_helper`: every `docs/*.html` whose own markup, or whose page script, contains `scroll-x` or `tab-bar` includes `<script src="scroll-hint.js"></script>`.
  - `test_sticky_counts`: these substrings exist: `season.js` → `class="standings-tbl" data-sticky-cols="2"`; `game-control.html` → `data-sticky-cols="2"` on `#leaderboard`; `players.js` → `class="mvp-race-tbl" data-sticky-cols="2"` and two occurrences of `class="leaderboard-tbl" data-sticky-cols="2"`; `finder.js` → both `data-sticky-cols="2"` (games) and `data-sticky-cols="1"` (players); `player.js` → `data-sticky-cols="1"` in the game log; `recap.js` → `data-sticky-cols="1"` on the box score.
  - `test_lineups_not_pinned`: `lineups.js` has no `data-sticky-cols`.
  - `test_recap_old_fade_removed`: `has-scroll` appears in neither `recap.js` nor `recap.html`.
  - `test_cards_do_not_scroll`: no `overflow-x` inside the `.lineups-card`, `.chase-table-card` (title-race) and Pace `.table-wrap` rules.
  - `test_no_inline_overflow_divs`: no `<div style="overflow-x:auto">` (any spacing) left in `docs/*.html` or `docs/*.js`.

- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_scroll_hint.py -q` — Expected: FAIL.

- [ ] **Step 3: Convert the containers.** Add `scroll-x` to each and delete its own `overflow-x` rule: standings wrap, Hub results strip, GCI leaderboard div, Game Control storylines, Player Stats three table divs, Finder `.table-scroll`, career `.gc-scroll`, Recap `.box-score-table-wrap` (delete the `has-scroll` CSS and JS), Replay `.box-score-wrap`, Compare, MVP, Playmaking league tables, Shot Lab zone/paint wraps, Playoffs `.bracket-wrap` and its two table divs. For Lineups, Title Race and Pace, the card keeps its border with no overflow and wraps its table in `<div class="scroll-x">`. Leave `docs/about.html`'s code block alone. Add `data-sticky-cols` per Global Constraints. Where a pinned row has its own background (standings cutoff rows, GCI highlight row, Recap totals row, sort-active cells), set `--sticky-bg` on that row or cell to an opaque equivalent.

- [ ] **Step 4: Add** `<script src="scroll-hint.js"></script>` right after `nav.js` on each page the test lists.

- [ ] **Step 5: Run both suites** — Expected: all pass.

- [ ] **Step 6: Commit** `fix: wide tables show they scroll and keep their name column on phones`.

### Task 3: Recap round picker on phones

**Files:**
- Modify: `docs/recap.html`, `docs/recap.js`
- Test: `tests/test_scroll_hint.py` (add)

- [ ] **Step 1: Add the failing test** `test_recap_round_row_on_phones`: `recap.html` has `id="round-jump"` with class `scroll-x`, and a `@media (max-width: 640px)` block that sets `.round-jump` to `flex-wrap: nowrap` and `justify-content: flex-start`; `recap.js` has no `scrollIntoView`.

- [ ] **Step 2: Run it** — Expected: FAIL.

- [ ] **Step 3: Implement.** CSS as tested, plus `.round-pill { flex-shrink: 0; }` in that media block. In `buildRoundPills()`, after rendering, center the active pill: `wrap.scrollLeft = pill.offsetLeft - (wrap.clientWidth - pill.offsetWidth) / 2` (measure relative to `wrap`; make `wrap` `position: relative` if needed). This runs on every round change, so Prev/Next keep it centered.

- [ ] **Step 4: Run both suites** — Expected: all pass.

- [ ] **Step 5: Commit** `fix: Recap round picker is one swipeable row on phones`.

### After the tasks (controller)

Browser check at 390×844 and 1280×800: standings, GCI, Player Stats (all three tables + tab bar), Lineups, Finder (both views), a career game log, Recap (box score + round row), one fade-only page. Scroll to each end, sort a pinned table, press "Show all", and check that no page scrolls sideways as a whole. Then update `docs/about.html` only if it describes table behavior, and mark backlog items 11 and 12 done after the merge.
