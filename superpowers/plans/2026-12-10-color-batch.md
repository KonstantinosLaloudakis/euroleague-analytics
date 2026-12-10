# Color Batch Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One color rule across the site (one hue, darker = higher; neutral readable text), closing UI/UX backlog items 7–10 and lightening the muted grey.

**Architecture:** A tiny shared helper `docs/heat-shade.js` shades value cells; the standings odds cells and Shot Lab FG% cells use it. Everything else is small, local edits (CSS variable, chart options, one pill style).

**Tech Stack:** Static site in `docs/`, vanilla JS, Plotly 2.27 via CDN. Tests: `node --test tests/js/*.test.js`, `.venv/Scripts/python.exe -m pytest tests/ -q`.

**Spec:** `superpowers/specs/2026-12-10-color-batch-design.md`

## Global Constraints

- `--text-muted` in `docs/style.css` = `#8b93a1`.
- Hard-coded `#6b7280` used as text color in JS (Plotly `tickfont`/axis-title/annotation `font.color`, inline `style="color:#6b7280"` spans, SVG `<text fill>`) becomes `#8b93a1`. `#6b7280` as a fill, bar, line, marker or fallback team color stays (`getTeamColor`, `teamColor` fallbacks, `pace.js GREY`, `shots.js` colorscale stop, bars, `.paint-split-center`).
- Shading hue `#a855f7` = `rgb(168,85,247)`; `HeatShade.style(t)` → `{ background: 'rgba(168,85,247,' + (t*0.6).toFixed(3) + ')', color: t*0.6 > 0.3 ? '#fff' : 'var(--text-primary)' }`, `t` clamped to [0,1]; `HeatShade.scale(v, lo, hi)` → clamped `(v-lo)/(hi-lo)`, `null`/`undefined`/NaN → 0.
- `docs/heat-shade.js` module shape: IIFE that sets `window.HeatShade` and `module.exports` when defined (same as `docs/error-state.js`). Loaded with a `<script>` tag before the page script in `docs/index.html` and `docs/shots.html`.
- Odds cells: all three columns use the shared purple; same value → same shade as today's opacity rule (`min(val/100,1)*0.6`, i.e. `t = val/100`). Clinched/eliminated titles and `fmtOdds` text unchanged.
- Cutoff divider rows: no per-column hue; label `color: var(--text-secondary)` at full opacity; line a neutral grey (builder's choice, e.g. `var(--border-hover)`). Label texts unchanged.
- Shot Lab `fgpCell(val)`: number keeps its `%` text and weight; neutral text color via `HeatShade`; shade `t = HeatShade.scale(val, 35, 75)`; `null` still renders `–`. No green/lime/yellow/red hexes left in `fgpCell`.
- Hub Oracle accuracy-by-round chart: marker color is the single `#6366f1` (no per-value array).
- MVP Race timeline traces: `line.shape: 'linear'` (no `'spline'` anywhere in `docs/mvp.js`).
- GCI History inactive `.team-pill`: `color: var(--text-secondary)`; active pills keep `teamInk` via JS.
- Do not touch team colors, logos, green/red signed values, or other chart color scales.

## Review Focus

1. Odds cells at 0%, 50%, 100% and "clinched"/"eliminated" still read correctly (white text only on dark shade).
2. FG% exactly 35, 75, below 35, above 75, and missing values.
3. Muted grey change doesn't make any muted text collide with secondary text where hierarchy matters (headers vs values).
4. The helper loads before `season.js`/`shots.js` so `HeatShade` exists at render.
5. No remaining per-column hue in the standings (cutoff rows included).

---

### Task 1: Shared shading helper, odds columns, cutoff rows, muted grey, GCI pills

**Files:**
- Create: `docs/heat-shade.js`, `tests/js/heat-shade.test.js`, `tests/test_color_batch.py`
- Modify: `docs/style.css` (`--text-muted`, `.cutoff-label` opacity if needed), `docs/season.js` (`pctCell`, cutoff divider), `docs/index.html` (script tag), `docs/gci-history.html` (`.team-pill` color), JS files with `#6b7280` as text (per Global Constraints: `app.js`, `game-control.js:180`, `network.js:122`, `season.js` caption subline + tick fonts, `shots.js:401-402,600`, `team.js` tick fonts/axis titles)

**Interfaces:**
- Produces: `HeatShade.style(t: number) -> {background: string, color: string}`, `HeatShade.scale(v: number|null, lo: number, hi: number) -> number` (Task 2 uses both).

- [ ] **Step 1: Write failing JS tests** in `tests/js/heat-shade.test.js`: `style(0)` → background `rgba(168,85,247,0.000)`, color `var(--text-primary)`; `style(1)` → `rgba(168,85,247,0.600)`, `#fff`; `style(0.5)` → `0.300` and `var(--text-primary)` (boundary: not > 0.3); `style(0.51)` → `#fff`; `style(-1)` equals `style(0)`, `style(2)` equals `style(1)`; `scale(35,35,75)` = 0, `scale(75,35,75)` = 1, `scale(55,35,75)` = 0.5, `scale(10,35,75)` = 0, `scale(90,35,75)` = 1, `scale(null,35,75)` = 0, `scale(NaN,35,75)` = 0.
- [ ] **Step 2: Run** `node --test tests/js/heat-shade.test.js` → FAIL (module missing).
- [ ] **Step 3: Implement `docs/heat-shade.js`.**
- [ ] **Step 4: Run** the test → PASS.
- [ ] **Step 5: Write `tests/test_color_batch.py`** (source checks): `--text-muted: #8b93a1` in style.css; `heat-shade.js` script tag precedes `season.js` in index.html; `season.js` has no `'#22c55e'`/`'#3b82f6'` in the cutoff `colorMap` and `pctCell` uses `HeatShade`; `.team-pill` rule in gci-history.html contains `color:var(--text-secondary)` (whitespace-tolerant); no `color: '#6b7280'` inside `tickfont`/`font:` objects and no `color:#6b7280"` spans in `docs/*.js`.
- [ ] **Step 6: Make the edits** in the files listed above until the pytest file passes.
- [ ] **Step 7: Run** `node --test tests/js/*.test.js` and `.venv/Scripts/python.exe -m pytest tests/ -q` → all pass.
- [ ] **Step 8: Commit** `fix: one-hue standings odds, neutral cutoff rows, readable muted grey, GCI pill text`.

### Task 2: Shot Lab FG% shading, Oracle accuracy dots, straight MVP lines

**Files:**
- Modify: `docs/shots.js` (`fgpCell`), `docs/shots.html` (script tag before `shots.js`), `docs/season.js` (accuracy chart marker), `docs/mvp.js` (line shape), `tests/test_color_batch.py` (extend)

**Interfaces:**
- Consumes: `HeatShade.style`, `HeatShade.scale` from Task 1.

- [ ] **Step 1: Extend `tests/test_color_batch.py`** (failing): `fgpCell` body contains `HeatShade` and none of `#22c55e`, `#a3e635`, `#fbbf24`, `#f87171`; `heat-shade.js` script tag precedes `shots.js` in shots.html; the accuracy trace's marker in season.js has no `accByRound.map(` color array; `'spline'` not in mvp.js and `shape: 'linear'` is.
- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_color_batch.py -q` → FAIL.
- [ ] **Step 3: Edit** `fgpCell` (render `<span class="pct-cell" style="background:…;color:…">${val}%</span>`, reusing the `.pct-cell` look), the script tag, the accuracy marker (`color: '#6366f1'`), and the MVP `line.shape`.
- [ ] **Step 4: Run** both suites → all pass.
- [ ] **Step 5: Commit** `fix: one-hue Shot Lab FG% cells, single-color accuracy dots, straight MVP lines`.
