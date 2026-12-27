# Shortcuts on Careers and About

Approved by the owner on 2026-12-27 ("go with your picks and merge when clean"): merge to main and push once tests and one independent review are clean.
Closes item 46 of `superpowers/ui-ux-backlog.md`.

**Why.** On a 360x760 phone a long career page is 12.6 screens ("When he scores" starts after 11; the opponents table takes about two), About is 121
(contents 2.2, Dashboard Pages 12.4). Readers do not reach the lower cards.

## Careers (`player.html`)
- A row of links under the hero, one per card the player has, in page order: Percentiles, Projection, Impact, Twins, PIR trend, Seasons, Moves,
  Career highs, Game log, Splits, When he scores. Plain `#id` links, so Back, copying and new tabs work, and `player.html?code=JUO#clock-card` can be shared.
- All visible (wraps to three rows at 360 px, one at 1280); 40 px high; not sticky, the menu bar already is.
- Cards load one by one. A link takes its place at once but stays invisible until its card is there; it goes when the card turns out not to exist.
  After a tap, or when opened with a `#id`, the card stays in view while others load above it, until the reader does
  anything else or the page has settled.
- "Back to shortcuts" at the foot of the last three cards (Game log, Splits, When he scores).
- Splits, Opponent: the first 10 rows of the current order (most games at first), then "Show all N"; no fold for 12 or fewer.

## About (`about.html`)
- Contents in six groups: About this site, Ratings and forecasts, Season, Teams, Players, History (the last four as in the menu). Folded up to 640 px, open above.
- Sections in the page in the same order, with the group's name above each group. Every id stays.
- Dashboard Pages: each page's text folded under its name. No text removed.

**Left out:** other long pages (Seasons, Shot Quality) until this has proved itself; a sticky row; sideways scrolling.

**Rejected:** one scrolling line (hides the last card, the one hardest to reach); drawing the row only when all cards are in (blank for 10 s on a slow phone).

## Build
1. `docs/career-jumps.js` (row, late cards, back link) + `player.js`, `player.html`; `tests/js/career-jumps.test.js`.
2. Opponent fold in `player.js`.
3. `about.html` regrouped by script; `tests/test_about_contents.py` checks groups, order and folds (that no text was lost was checked once, by script).
4. About's Player Career Pages entry, CLAUDE.md, backlog. Browser check at 360/820/1280, slow network, shared link. Full tests, one review.
