# Replay deep links and error states — design (backlog items 17 and 18)

Date: 2026-12-09. Status: approved by the owner in conversation (short design, small change).

## Why

- **17.** `replay.html?season=S&game=GC` polls every 50 ms for the game list and gives up after 5 s
  (`docs/app.js` init). On a slow phone the page stays on "Select a game" with no message. Career game logs
  and the Game Finder now link every game date to Replay, so thousands of links depend on this. Also, this
  season's Replay files come from a separate daily workflow (03:00 UTC) while box scores refresh at 01:00, so for
  a couple of hours a freshly played game is linked but not yet in Replay — today that fails silently too.
- **18.** Error states are bare: Careers shows only "Player not found: P003469"; nine pages print the raw
  exception in red ("Failed to load data: TypeError…"); some pages only log to the console and leave a spinner.

## Goals

- Replay opens a linked game however long the game list takes; no timeout.
- A season or game that isn't in Replay, or a game file that fails to load, shows a clear message where the
  chart goes; the pickers stay usable.
- Every page shows one shared error box: short title, one sentence, a next step. Raw errors go to the console only.

## Non-goals

- Changing when the Replay workflow runs. Changing page layouts beyond the error box.

## Approaches

- **Chosen: one small shared helper** (`docs/error-state.js`, `ErrorState`) plus one CSS block in `style.css`, used
  by every page. Consistent wording and look, testable in Node.
- *Rejected:* per-page markup strings — the copy and markup would drift across ~19 files.

## Design

- `ErrorState.html({title, text, actions})` returns escaped HTML for a `.error-state` box; `actions` are
  `{label, href}` links or `{label, action: 'reload' | 'search'}` buttons. `ErrorState.loadFailed()` is the
  standard data-load box: title "Couldn't load the data", text "Try reloading. If it keeps happening, the site may
  be mid-update.", a Reload button. Buttons are wired by a delegated click handler in the helper (reload →
  `location.reload()`, search → `SiteNav.openSearch()`).
- `nav.js` exposes `window.SiteNav = { openSearch() }` (reveals the compact search panel on phones and focuses the input).
- **Careers, unknown player:** "We don't have a page for this player" / "The link may be old, or the player has no
  Euroleague games since 2007-08." / [Search players] [Player Stats].
- **Series, unknown series:** same box, link back to Playoffs.
- **Replay:** init awaits `loadSeason()` and then selects the game (no polling). Unknown season or game: "This game
  isn't in Game Replay yet" / "New games are added each morning after they're played." shown in the chart area.
  Game file fetch checks `resp.ok`; failure shows `loadFailed()` in the chart area.
- **All other pages:** every load-failure path uses `ErrorState.loadFailed()` instead of raw `${err}` text or a
  console-only failure.

## Tests

- Node: `ErrorState.html` escapes title/text/labels/hrefs; `loadFailed()` has the reload action.
- Python: no `docs/*.js` interpolates an error object into HTML (`${err` outside `console.*` lines); every page that
  uses `ErrorState` loads `error-state.js` before its own script.
- Browser (controller): a Replay deep link on a throttled connection opens the game; an unknown game shows the
  message; a stubbed failed load on a few pages shows the box; Careers with a bad code shows the box and its search
  button opens search.
