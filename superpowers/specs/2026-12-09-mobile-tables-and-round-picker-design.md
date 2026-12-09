# Mobile tables and the Recap round picker — design (backlog items 11 and 12)

Short design for a small change. Approved by the owner on 2026-12-09.

## Why

Most visitors arrive from LinkedIn on phones. At 390px wide:

- **Standings** (Season Hub) shows about a third of the table (322px of 962px). It ends at the form dots, and the
  playoff-odds columns are off-screen with nothing to say they exist.
- **GCI leaderboard** shows 322px of 670px, **Player Stats** 318px of 747px, **Lineups** 337px of 411px.
- The **Player Stats tab bar** is cut off too (351px of 461px), and its scrollbar is hidden.
- The **Recap round picker** wraps: rounds 1–10, then 11–14 on a second line. By round 38 it is four lines.

## Goals

- Every table that scrolls sideways shows that it does: a soft fade on whichever edge has more content, gone once
  you reach that edge.
- On the tables people read row by row, the name column stays in place while the numbers scroll under it.
- On phones the Recap round picker is one swipeable row that opens at the current round.

## Non-goals

- Redesigning any table's columns or hiding columns on phones.
- Scatter-plot label overlap (backlog item 13).
- The desktop layout: on a screen wide enough for a table, nothing changes.

## Approaches

- **A. Shared helper plus an opt-in class (chosen).** `docs/scroll-hint.js` watches every `.scroll-x` element
  (and `.tab-bar`) and sets edge classes as you scroll; CSS fades the edges with a mask. Tables opt into pinned
  columns with `data-sticky-cols="N"`. One behavior site-wide, testable, and no work for tables that fit.
- **B. Pure-CSS scroll shadows** (`background-attachment: local`). No script, but cell and row backgrounds cover
  the shadows, and they can't tell which edge has content once columns are pinned. Ruled out.
- **C. Per-page fixes**, like Recap's existing box-score fade. That is how the site got one fade on one table;
  it doesn't scale to ~20 scrollers. Ruled out, and Recap's version is replaced.

For item 12, a swipeable row was chosen over a dropdown: every round stays one tap away, and it matches the
Season Hub's results strip.

## Design

- **The fade:** a CSS mask on the scrolling element itself, so it works over any background and needs no wrapper.
  Right fade while there is more to the right; left fade while there is more to the left, except on tables with
  pinned columns (the pinned column is the left edge). No overflow, no fade.
- **Scrolling elements must be plain:** a mask also fades an element's own border and background, so a bordered
  card that scrolls (Lineups, Title Race, Pace) moves the scrolling to a plain inner element.
- **Pinned columns:** the first N columns stay put (`position: sticky`), with an opaque background that matches
  the row (highlighted, cutoff and totals rows included) and a thin divider after the last pinned column.
  Offsets are measured from the rendered cells and reapplied whenever a page re-renders or resizes a table
  (sorting, filtering, "show all").
- **Which tables pin what:**
  - Standings: rank + team (2)
  - GCI leaderboard: # + team (2)
  - Player Stats leaderboards: rank + player (2)
  - Game Finder: games view date + player (2); players view player (1)
  - Career game log: date (1)
  - Recap box scores: player (1)
  - Lineups: none. Its first column lists five names and would cover most of a phone screen; it gets the fade.
- **Everything else that scrolls sideways** (Compare, MVP, Playmaking, Pace, Shot Lab, Title Race, Playoffs,
  Replay box score, the Hub results strip, Game Control storylines, tab bars) gets the fade only.
- **Recap round picker, phones only (≤640px):** one row with no wrapping, scrolled so the current round is
  centered, without moving the page up or down. Prev/Next and the pills keep it centered. Desktop keeps wrapping.

## Left to the builder

- Fade width and exact mask gradient (about 24–32px).
- How the helper batches DOM-change rescans, as long as it never loops on its own style changes.
