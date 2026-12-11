# Phone pass: design

Date: 2026-12-11. Backlog items 19, 20, 22, 24 in `superpowers/ui-ux-backlog.md`.

## Why

Most visitors come from LinkedIn on phones. These four items are the biggest remaining phone annoyances: content
pushed two screens down, controls too small to tap, an unreadable chart, and a form two screens tall.

Every change is phone-only (`max-width: 640px`, the site's phone breakpoint). Desktop stays as it is.

## Goals

- **19. Team pickers** on Team Deep-Dive (`team.html`/`team.js`, `#team-selector-grid`) and Playmaking
  (`network.html`/`network.js`, `#team-grid`), plus Game Control (`game-control.html`, `#team-grid`, same grid,
  same problem). On phones the 20-chip grid becomes **one horizontal, swipeable row** (scroll-snap). Each chip
  keeps its logo and name on one line. The selected chip scrolls into view (centred) when a team is selected,
  including the default team on load. The row is about one chip tall (≤ 80px), so the team's data starts on
  the first screen. A cut-off chip at the right edge shows there is more to swipe. Click handlers unchanged.
- **20. Tap targets ≥ 44px tall on phones** (or a hit area of 44px via padding) for the items the backlog lists:
  Game Finder phase/milestone checkboxes (the whole label is tappable), "+ Add condition", condition fields and
  example chips; Records "Career minimum" select; Recap round pills; GCI History team pills; Playoffs "→" series
  link; tab buttons on Lineups, Pace, Replay, Records; Compare "View career" links; Hub "Full recap →".
  Visual size may grow slightly; layout must not overflow at 390px.
- **22. MVP Race timeline** (`mvp.js` `renderRaceChart`, `#race-chart`). On phones: draw the top 5 players (by
  latest score, the order already used) and a "Show all N" button under the chart that toggles to all players
  and back ("Show top 5"). The legend sits below the plot and never overlaps the "Round" axis title. Desktop:
  all players as now, no button.
- **24. Game Finder form** (`finder.html`/`finder.js`). On phones, after a search runs, the form collapses to a
  one-line summary of the search ("PTS ≥ 30 · 2026-27" style, built from the same values the search used) with
  an "Edit" button that reopens the form. Opening the page with a search in the URL also shows the summary.
  Before any search the form is open. Desktop: form always open.

## Non-goals

Item 25 (chord diagram), 26 (small text), any desktop change, any data change.

## Approaches

- Team pickers: a swipeable logo row (chosen) keeps the logos and the existing click handlers, and is CSS plus one
  `scrollIntoView` call. A `<select>` dropdown was the alternative: smaller, but loses the logos and adds a
  second control to keep in sync.
- MVP timeline: render only the top 5 traces (chosen) rather than hiding the rest as `legendonly`, which keeps
  a 20-name legend on screen.
- Game Finder: collapse after search (chosen, as the backlog asks) rather than moving results above the form.

## Calls I made

- Game Control's picker is included in 19: same grid, same problem, same fix.
- 44px is the height target; where an element can't grow (inline links), padding enlarges the hit area.

## Checks

Python and JS tests pass. Browser at 390px and 1280px on every touched page: the symptom gone, no horizontal page
overflow, no page errors; desktop screenshots unchanged in the touched areas.
