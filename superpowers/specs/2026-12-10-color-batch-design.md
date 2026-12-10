# Color batch (UI/UX backlog items 7–10, plus the muted grey) — design

Short design for a small change. Agreed with the owner on 2026-12-10.

## Why

The site is shared on LinkedIn and read mostly on phones. Several colors either encode the same thing three
different ways (standings odds), carry meaning by color alone (Shot Lab traffic lights), draw values that never
happened (smoothed MVP lines), or are too faint to read (the muted grey). One pass with one rule fixes them:
**one hue, darker = higher; text stays neutral and readable.**

## What was measured (2026-12-10, every page, 1280px)

- Team-colored text already passes 4.5:1 everywhere: `teamInk()` in `docs/constants.js` lightens dark brand
  colors. Backlog item 8 needs no change except one real bug: inactive team pills on GCI History have no text
  color, so they render browser-default black on the dark background (1.2:1).
- The muted grey `--text-muted: #6b7280` measures 3.9:1 on the page background, 3.4:1 on cards and 2.9:1 on
  raised cards. It is used for table headers, labels, subtitles, nav links and chart captions on every page.

## Decisions

1. **Muted grey** (owner's call): `--text-muted` becomes `#8b93a1` (6.1 / 5.2 / 4.5:1 on page / card / raised
   card). Hard-coded `#6b7280` used as *text* in JS (Plotly tick fonts, axis titles, annotations, the Hub caption
   sublines, inline spans, SVG text) becomes `#8b93a1` too. `#6b7280` used as a fill, bar, line or fallback team
   color stays.
2. **Standings odds columns (item 7):** Top 4 / Top 6 / Top 10 cells all use the site purple `#a855f7`, shaded by
   value as today (opacity rises with the odds; white text once dark). Clinched / eliminated tooltips unchanged.
   The cutoff divider rows ("Top 4 cutoff", "Playoff cutoff (Top 6)", "Play-in cutoff (Top 10)") lose their
   per-column hues: line and label in neutral grey (`var(--text-secondary)` label at full opacity, a
   `var(--border-hover)`-like line), labels unchanged.
3. **Team names in team colors (item 8):** close it. Fix the GCI History inactive pills to
   `color: var(--text-secondary)`; active pills keep `teamInk`.
4. **Traffic-light percentages (item 9):**
   - Shot Lab `fgpCell()` (paint profiles: FG%, left FG%, right FG% in three tables): the number in normal
     text color, with the same purple shading behind it as the odds cells, darker = higher FG%. Scale: 35% or
     less = no shade, 75% or more = full shade, linear between.
   - Season Hub Oracle accuracy-by-round chart: the dots become one color (the line's `#6366f1`); the
     y-axis already shows the value.
   - Shared helper so both tables shade the same way: `docs/heat-shade.js`, IIFE + `module.exports` like
     `docs/error-state.js`, exposing `HeatShade.style(t)` → `{ background, color }` for `t` in 0..1
     (clamped), where `background = rgba(168,85,247, t*0.6)` and `color` is `#fff` when `t*0.6 > 0.3`, else
     `var(--text-primary)`; plus `HeatShade.scale(v, lo, hi)` → `t` (clamped, `null`/NaN → 0). The odds
     cells and `fgpCell` both use it.
5. **MVP Race timeline (item 10):** straight segments (`shape: 'linear'`).

## Non-goals

No new colors, no light theme, no change to team colors, logos, positive/negative (green/red with a sign)
values, or chart color scales other than those named above.

## Approaches considered

- One-hue shading with a shared helper (chosen): consistent rule, testable, small.
- Per-page tweaks without a helper: less code now, but the two tables drift apart again.
- Icons/arrows instead of shading for FG%: adds clutter in dense phone tables.

## Left to the builder

Exact line/border color for the neutral cutoff rows; where to place the script tag (before the page script).
