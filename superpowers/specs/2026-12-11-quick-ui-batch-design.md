# Quick UI fix batch: design

Date: 2026-12-11. Backlog items 14, 21, 23, 27, 28, 29, 32 in `superpowers/ui-ux-backlog.md`.

## Why

Small, visible rough edges, most of them on phones, where most LinkedIn visitors read the site. Each fix is
local to one page. Nothing changes in the Python pipeline or the data.

## Goals (one per item)

- **14. Filters on one row (phones).** Player Stats (`#lb-filters`, `#rapm-filters`) and Records (`.filter-row`)
  stack every control as a full-width bar at 390px. On phones: the search box keeps its own full-width row, and
  the selects sit side by side on one row (Team + Min GP). Position buttons stay one row. On Records, the
  "Career minimum:" label and its select share one row; the legend text wraps below. Desktop unchanged.
- **21. Replay chart on phones (≤640px).** Both charts (Win Probability, Score Margin) in `docs/app.js` drop the
  in-chart title on phones (the game picker already names the game) and shrink the top margin. The top team label
  (`ta` on the WP chart, "▲ … leading" on the margin chart) must not overlap the "Q1" label: on phones move it
  into the freed space above the plot (paper coordinates). Desktop unchanged. The layout is decided when the chart
  is built; no live resize handling (the user reloads or reselects).
- **23. Lineups on phones.** Each 5-man row shows surnames on phones (`PlayerNames.surname`), "S. Vezenkov" form
  on desktop as now. Names stay links to career pages.
- **27. Two low-contrast leftovers.** The Playoff Simulator banner link (`playoffs.js` "Top 4 / 6 / 10 odds on the
  Season Hub") uses the site's link style, not browser blue. Records `.filter-legend` uses `var(--text-muted)`
  instead of `#334155`. Both must reach at least 4.5:1 on their background.
- **28. Bracket names.** In `docs/playoffs.js` `.seed-name` slots, a name that does not fit shows the 3-letter code
  instead, with the full name in a `title` attribute. The colour bar `.seed-color` becomes a team logo
  (`TeamLogos.html(code, {size: 18})`). Checked after each render and on window resize, so wide slots keep full names.
- **29. Shot Lab "vs Avg".** When the selection is League Average, the column shows "–" (the dash the table
  already uses for "not applicable") in every row, never "0.0%" or "-0.0%". Also no "-0.0%" anywhere else: a diff
  that rounds to zero prints "0.0%".
- **32. Game Control leaderboard.** The GCI leaderboard (`renderLeaderboard`) and team chips (`renderTeamGrid`) in
  `docs/game-control.js` show `TeamLogos.html(code, {size: 18})` in place of the 8px colour dot.

## Non-goals

Other backlog items (19, 20, 22, 24–26, 30, 31). No new shared helpers beyond what a fix needs. No pipeline change.

## Approaches

Small changes, one sensible way each: CSS media rules for layout, existing helpers (`PlayerNames`, `TeamLogos`)
for names and logos. For item 28 a CSS-only cut-off (container queries) was considered and dropped: slot width
alone can't tell whether "Panathinaikos" or "Anadolu Efes Istanbul" fits, so a measure-and-swap after render is used.

## Calls I made

- Bracket: code fallback only where the name overflows, rather than codes everywhere.
- Shot Lab: show "–" in the column rather than hiding it, so the table keeps one shape.
- Replay: no resize re-layout; matches how the rest of the page builds charts.

## Checks

Python and JS tests still pass. Browser at 390px and 1280px on each touched page: no horizontal overflow, no page
errors, the specific symptom gone.
