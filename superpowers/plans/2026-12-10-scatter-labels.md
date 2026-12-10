# Scatter Labels Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The Game Control "Control vs Drama" and Season Hub power-ratings scatter plots label as many dots as fit, most notable first, with no overlaps, at any width.

**Architecture:** A shared helper `docs/chart-labels.js` (browser global `ChartLabels`, also `module.exports`) holds a pure greedy placement function and a Plotly adapter that converts dots to pixels, measures text, treats the page's own annotations as obstacles and draws the chosen labels as extra annotations, re-running on resize. `game-control.js` and `season.js` call the adapter after `Plotly.newPlot`.

**Tech Stack:** Vanilla JS, Plotly 2.27 (CDN), `node --test`, pytest.

**Spec:** `superpowers/specs/2026-12-10-scatter-labels-design.md`

## Global Constraints

- No build step, no new libraries. Tests: `node --test tests/js/*.test.js`, `.venv/Scripts/python.exe -m pytest tests/ -q`.
- Module shape matches `docs/error-state.js` (IIFE; `window.ChartLabels` and `module.exports`).
- Placed labels never overlap each other, any other dot (its marker circle), any obstacle rect, or fall outside the plot area.
- Notability = distance from the data's middle with each axis scaled by its range: `sqrt(((x-cx)/(xmax-xmin))^2 + ((y-cy)/(ymax-ymin))^2)`, where `cx`, `cy` are the midpoints of the data range. Higher goes first.
- Game Control: three-letter codes when the plot is narrower than 500px; full club names (`TEAM_NAMES`) otherwise. Hover text keeps the full name.
- Game Control's click-to-select (`plotly_click` → `selectTeam`) keeps working.
- Season Hub: no `scatter-label-btn` button and no `toggleScatterLabels` function remain.
- Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Re-labeling must not loop:** the adapter's own `Plotly.relayout` of annotations must not retrigger it (it reacts to size changes only).
2. **Re-running must not stack labels:** each run replaces the previous labels and keeps the page's own annotations exactly once.
3. **Dots near the plot edge:** their label must try other sides before being dropped, never be drawn cut off.
4. **A dot whose label is dropped** still shows its name on tap/hover.
5. **Axes with `autorange: 'reversed'`** (Hub y-axis) still map to the right pixels.

---

### Task 1: Shared label placement helper

**Files:**
- Create: `docs/chart-labels.js`
- Test: `tests/js/chart-labels.test.js`

**Interfaces:**
- Produces:
  - `ChartLabels.place(dots, box, opts) -> Array<{i: number, x: number, y: number, pos: 'top'|'bottom'|'right'|'left'}>` — pure. `dots`: `[{px, py, w, h, priority}]` (pixel center of the dot; `w`, `h` label size). `box`: `{x0, y0, x1, y1}` plot area in pixels. `opts`: `{r: dotRadius, gap: px between dot and label, obstacles: [{x0,y0,x1,y1}]}`. Returns one entry per placed label, in placement order (highest priority first): `i` = dot index, `x`/`y` = the label box center, `pos` = side used. Tries positions in the order top, bottom, right, left.
  - `ChartLabels.notability(xs, ys) -> number[]` — pure, per the Global Constraints formula (0 when a range is 0).
  - `ChartLabels.apply(gd, {texts: string[], font: {size, family, color}})` — browser only; see Task 2.

- [ ] **Step 1: Write the failing tests** for `place` and `notability`:

```js
const box = {x0: 0, y0: 0, x1: 300, y1: 300};
test('spread-out dots all get labels', () => {
  const dots = [{px: 50, py: 50, w: 30, h: 12, priority: 1}, {px: 250, py: 250, w: 30, h: 12, priority: 2}];
  assert.equal(CL.place(dots, box, {r: 6, gap: 2, obstacles: []}).length, 2);
});
test('higher priority wins a collision', () => {
  const dots = [{px: 150, py: 150, w: 60, h: 12, priority: 1}, {px: 152, py: 150, w: 60, h: 12, priority: 5}];
  const out = CL.place(dots, box, {r: 6, gap: 2, obstacles: []});
  assert.equal(out[0].i, 1);
});
test('falls back to another side at the top edge', () => {
  const out = CL.place([{px: 150, py: 5, w: 30, h: 12, priority: 1}], box, {r: 6, gap: 2, obstacles: []});
  assert.equal(out.length, 1); assert.notEqual(out[0].pos, 'top');
});
test('a label that fits nowhere is dropped', () => {
  const out = CL.place([{px: 150, py: 150, w: 400, h: 12, priority: 1}], box, {r: 6, gap: 2, obstacles: []});
  assert.equal(out.length, 0);
});
test('obstacles are avoided', () => {
  const ob = [{x0: 100, y0: 100, x1: 200, y1: 149}];
  const out = CL.place([{px: 150, py: 160, w: 30, h: 12, priority: 1}], box, {r: 6, gap: 2, obstacles: ob});
  assert.notEqual(out[0].pos, 'top');
});
test('labels never cover another dot', () => {
  const dots = [{px: 150, py: 150, w: 30, h: 12, priority: 2}, {px: 150, py: 132, w: 30, h: 12, priority: 1}];
  const out = CL.place(dots, box, {r: 6, gap: 2, obstacles: []});
  const first = out.find(o => o.i === 0);
  assert.notEqual(first.pos, 'top');
});
test('no two placed labels overlap', () => { /* 40 random dots, seeded; assert pairwise no rect overlap and all inside box */ });
test('notability: farthest from the middle is highest', () => {
  const n = CL.notability([0, 5, 10], [0, 5, 10]);
  assert.ok(n[0] > n[1] && n[2] > n[1]);
});
test('notability: zero range gives zeros on that axis', () => {
  assert.deepEqual(CL.notability([1, 1], [1, 1]), [0, 0]);
});
```

  The random test uses a small inline seeded PRNG (e.g. mulberry32) so it is deterministic.

- [ ] **Step 2: Run** `node --test tests/js/chart-labels.test.js` — Expected: FAIL (module not found).

- [ ] **Step 3: Implement `place` and `notability`** in `docs/chart-labels.js`. Sort dot indices by priority descending (stable by index); for each, try the four positions; a candidate rect is rejected if it leaves `box`, intersects any placed label rect, any obstacle, or any other dot's circle bounding square (`px±r`, `py±r`). Leave `apply` as a stub that is filled in Task 2 (export it now so the interface exists).

- [ ] **Step 4: Run** `node --test tests/js/*.test.js` — Expected: all pass.

- [ ] **Step 5: Commit** `feat: shared scatter label placement helper`.

### Task 2: Plotly adapter and the two charts

**Files:**
- Modify: `docs/chart-labels.js` (`apply`), `docs/game-control.js` (`renderScatter`), `docs/game-control.html` (script tag), `docs/season.js` (power scatter; remove toggle), `docs/index.html` (script tag; remove the button)
- Test: `tests/test_scatter_labels.py`

**Interfaces:**
- Consumes: `ChartLabels.place`, `ChartLabels.notability` from Task 1.

- [ ] **Step 1: Write the failing tests** in `tests/test_scatter_labels.py`:
  - `test_pages_load_helper`: `game-control.html` and `index.html` include `<script src="chart-labels.js"></script>` before their page script (`game-control.js` / `season.js`).
  - `test_charts_use_helper`: `ChartLabels.apply(` appears in `game-control.js` and in `season.js`.
  - `test_no_all_or_nothing_toggle`: `scatter-label-btn` is in neither `index.html` nor `season.js`; `toggleScatterLabels` is in neither.
  - `test_no_trace_text_labels`: the two scatter traces no longer use `mode: 'markers+text'` (assert the string is absent from `game-control.js` and from `season.js`'s power scatter function).

- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_scatter_labels.py -q` — Expected: FAIL.

- [ ] **Step 3: Implement `ChartLabels.apply(gd, {texts, font})`:**
  - On first call, remember the page's own annotations (`gd.layout.annotations || []`) on the element (e.g. `gd._clBase`); every run sets `annotations = base.concat(labels)` so labels never stack.
  - Dots in pixels from `gd._fullLayout.xaxis` / `.yaxis`: `px = xa._offset + xa.l2p(x)`, `py = ya._offset + ya.l2p(y)` (works for reversed axes); data from `gd.data[0].x/.y`; marker radius from `gd.data[0].marker.size / 2`.
  - Plot box: `{x0: xa._offset, y0: ya._offset, x1: xa._offset + xa._length, y1: ya._offset + ya._length}`.
  - Label size: measure `texts[i]` with a canvas 2D context using `font`; height = `font.size * 1.25`.
  - Obstacles: the bounding rects of the rendered base annotations (`gd.querySelectorAll('.annotation')` whose `data-index` < base length), relative to `gd.getBoundingClientRect()`.
  - Priority from `notability(x, y)`.
  - Draw each placed label as an annotation at the dot's data coordinates with `showarrow: false`, `xanchor`/`yanchor` and `xshift`/`yshift` matching `pos` (`r + gap` away), `font`, `captureevents: false`.
  - Re-run on size change only: a `ResizeObserver` on `gd` (debounced ~150ms) that calls the same routine; attach once per element. If `ResizeObserver` is missing, label once.
- [ ] **Step 4: Game Control** (`renderScatter`): trace `mode: 'markers'` (keep `text`/hover); after `newPlot`, `ChartLabels.apply(gd, {texts, font: {size: 10, family: 'Inter', color: '#9ca3af'}})` where `texts` are codes when `gd.offsetWidth < 500`, else full names (compute inside a small function the resize path also uses — `apply` may accept `texts` as a function of the plot width: `texts: w => [...]`; support both an array and a function). Anchor the four corner captions to the plot corners using `xref: 'paper', yref: 'paper'` at 0/1 with matching `xanchor`/`yanchor`.
- [ ] **Step 5: Season Hub:** power-scatter trace `mode: 'markers'`; after `newPlot`, `ChartLabels.apply(gd, {texts: codes, font: {size: 10, family: 'Inter', color: '#f0f0f5'}})`; remove the button from `index.html` and `toggleScatterLabels` / `_scatterLabelsOn` from `season.js`.
- [ ] **Step 6: Script tags** for `chart-labels.js` on both pages, before the page script.
- [ ] **Step 7: Run both suites** — Expected: all pass.
- [ ] **Step 8: Commit** `fix: scatter labels never overlap on phones`.

### After the tasks (controller)

Browser check at 390×844 and 1280×800 on Game Control and the Season Hub: no overlapping or clipped labels; corner captions clear of dots; tap a dot without a label → its name shows; Game Control tap still opens the deep-dive; rotate (resize) → labels re-picked, no duplicates. Then mark backlog item 13 done after the merge.
