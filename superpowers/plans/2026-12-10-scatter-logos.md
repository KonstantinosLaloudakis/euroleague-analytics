# Scatter Logos Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The Season Hub power-ratings and Game Control "Control vs Drama" scatter plots draw each team as its logo (no text labels), and their corner captions are correct and never cover a team.

**Architecture:** A shared helper `docs/chart-logos.js` (browser global `ChartLogos`, also `module.exports`) builds Plotly `layout.images` entries (one logo per point, sized in pixels converted to data units) and re-applies them on resize. The two pages call it after `Plotly.newPlot`, keep a white circle marker as backing and hover/tap target, and anchor their corner captions just outside the band the teams occupy. The earlier text-label helper `docs/chart-labels.js` is removed.

**Tech Stack:** Vanilla JS, Plotly 2.27 (CDN), `node --test`, pytest.

**Spec:** `superpowers/specs/2026-12-10-scatter-logos-design.md`

## Global Constraints

- No build step, no new libraries. Tests: `node --test tests/js/*.test.js`, `.venv/Scripts/python.exe -m pytest tests/ -q`.
- Module shape matches `docs/error-state.js` (IIFE; `window.ChartLogos` and `module.exports`).
- Logo source: `logos/64/{CODE}.png`. Logo size: 24px, or 18px when the chart div is narrower than 500px.
- Backing: the trace marker is a white circle (`#ffffff`) of diameter logo size + 4px with a 1px `#1a1b26` outline; it stays the hover/tap target. No marker color scale and no team-color markers on these two charts.
- No text labels on these two charts (`mode: 'markers'`, no label annotations).
- Hover keeps the full team name and the numbers; Game Control `plotly_click` → `selectTeam` keeps working.
- Hub corner captions, two lines each (title line, then a smaller second line): top-right **Elite** / good at both; top-left **Defense-first** / good D, weak O; bottom-right **Offense-first** / good O, weak D; bottom-left **Struggling** / weak at both. The Hub y-axis is reversed (better defense at the top).
- Game Control captions, one line each: "High control · High drama" (top-right), "Low control · High drama" (top-left), "High control · Low drama" (bottom-right), "Low control · Low drama" (bottom-left).
- Captions are anchored in data coordinates outside the teams' band: top-of-screen captions at the top-most team's y with `yanchor: 'bottom'`, `yshift: logoRadius + 4`; bottom-of-screen captions at the bottom-most team's y with `yanchor: 'top'`, `yshift: -(logoRadius + 4)`; left captions at the left-most team's x with `xanchor: 'left'`; right captions at the right-most team's x with `xanchor: 'right'`. `logoRadius` = (logo size + 4) / 2 for the size in use at render time.
- Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Reversed y-axis (Hub):** logo sizes stay positive and logos sit centered on their points; "top of screen" captions use the best-defense (lowest) value.
2. **Resize:** logos re-size on width changes without stacking duplicate images and without a relayout loop.
3. **Hover/tap through logos:** images must not block hover or the Game Control click on the marker underneath.
4. **A missing logo file** leaves the white circle visible (no broken-image glyph inside the plot).
5. **Captions never clipped:** autorange expands to include the outward-shifted captions at both widths.

---

### Task 1: Logos on both team scatter plots

**Files:**
- Create: `docs/chart-logos.js`, `tests/js/chart-logos.test.js`, `tests/test_scatter_logos.py`
- Modify: `docs/season.js` (power scatter + captions), `docs/game-control.js` (`renderScatter` + captions), `docs/index.html`, `docs/game-control.html` (script tags)
- Delete: `docs/chart-labels.js`, `tests/js/chart-labels.test.js`, `tests/test_scatter_labels.py`

**Interfaces:**
- Produces:
  - `ChartLogos.dataSize(px: number, range: [number, number], lengthPx: number) -> number` — `px * |range[1] - range[0]| / lengthPx`; 0 when `lengthPx` is 0.
  - `ChartLogos.images(codes: string[], xs: number[], ys: number[], px: number, xaxis: {range, _length}, yaxis: {range, _length}) -> object[]` — one Plotly image per point: `{source: 'logos/64/' + code + '.png', xref: 'x', yref: 'y', x, y, sizex: dataSize(px, xaxis.range, xaxis._length), sizey: dataSize(px, yaxis.range, yaxis._length), xanchor: 'center', yanchor: 'middle', sizing: 'contain', layer: 'above'}`.
  - `ChartLogos.logoPx(widthPx: number) -> number` — 18 when `widthPx < 500`, else 24.
  - `ChartLogos.apply(gd, {codes})` — browser only: sets `layout.images` from the plot's `_fullLayout` axes and trace x/y, re-runs on size change (ResizeObserver, debounced ~150ms, attached once), replaces (never appends to) its own images each run, and never triggers itself.

- [ ] **Step 1: Write the failing tests.**
  - `tests/js/chart-logos.test.js`: `dataSize(24, [0, 10], 240) === 1`; reversed range `dataSize(24, [99, 75], 240) === 2.4`; `dataSize(24, [0, 10], 0) === 0`; `logoPx(390) === 18`, `logoPx(500) === 24`; `images(['OLY'], [5], [80], 24, {range: [0, 10], _length: 240}, {range: [99, 75], _length: 240})` deep-equals one object with `source: 'logos/64/OLY.png'`, `sizex: 1`, `sizey: 2.4`, anchors center/middle, `layer: 'above'`, `xref: 'x'`, `yref: 'y'`, `sizing: 'contain'`.
  - `tests/test_scatter_logos.py`: both pages load `chart-logos.js` before their page script and do not load `chart-labels.js`; `docs/chart-labels.js` does not exist; `ChartLogos.apply(` appears in `season.js` and `game-control.js`; `season.js` contains `Defense-first`, `Offense-first`, `Struggling`, `Elite` and no longer contains the quadrant texts `'Offensive'` / `'Defensive'`; `game-control.js` contains `High control · High drama`; `markers+text` absent from both; `scatter-label-btn` absent from `index.html`.
- [ ] **Step 2: Run them** — Expected: FAIL.
- [ ] **Step 3: Implement `docs/chart-logos.js`.** `apply`: if `gd._fullLayout` is missing, do nothing; px = `logoPx(gd.offsetWidth)`; `Plotly.relayout(gd, {images: images(...)})` with a re-entry guard; a synchronous error must not leave the guard set.
- [ ] **Step 4: Hub (`season.js`).** Trace `mode: 'markers'`, marker per Global Constraints sized from `logoPx` of the div width at render, hover unchanged. Captions per Global Constraints (second line smaller via `<br><span style="font-size:10px">…</span>`), keep today's caption color/font. Then `ChartLogos.apply(gd, {codes})` after `newPlot` resolves.
- [ ] **Step 5: Game Control (`renderScatter`).** Same marker treatment, `mode: 'markers'`, keep `text` (full names) for hover and `customdata` for the click handler; captions per Global Constraints replacing today's four; `ChartLogos.apply` after `newPlot`.
- [ ] **Step 6: Remove** `docs/chart-labels.js`, its tests and `tests/test_scatter_labels.py`; script tags switch to `chart-logos.js`.
- [ ] **Step 7: Run both suites** — Expected: all pass.
- [ ] **Step 8: Commit** `fix: team logos on the team scatter plots; correct Hub corner captions`.

### After the task (controller)

Browser check at 390×844 and 1280×800 on both charts: logos centered on points at the right size; captions correct, outside the logos, not clipped; hover on a logo shows the team; Game Control tap opens the deep-dive; resize re-sizes without duplicates. Then mark backlog item 13 done after the merge.
