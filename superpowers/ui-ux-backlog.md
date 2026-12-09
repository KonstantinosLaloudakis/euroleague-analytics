# UI/UX backlog

From the full-site review on 2026-11-18: all 19 pages at desktop (1440px) and phone (390px) widths, including
the states after picking a team, player or game. Ordered by impact within each section. Finished items move to
"Done" at the bottom with their merge commit.

## Make the site work like a reference site

*(Items 1–3 done — see "Done" below.)*

## Consistency and first impression

*(Items 4–6 done — see "Done" below.)*

## Color and readability

7. **Standings odds columns:** Top 4 / Top 6 / Top 10 use three different hues (purple, green, blue) for the
   same kind of number. Use one hue that gets darker as the odds rise.
8. **Team names written in team colors** are hard to read for dark brand colors (Fenerbahce navy, Bayern
   blue, Real Madrid purple-grey) on the dark background. Use neutral text with a small team-color chip or the
   logo beside it.
9. **Traffic-light text colors** in Shot Lab paint profiles and elsewhere (green/yellow/red percentages) are
   hard to read and rely on color alone. Use neutral text, with color as a secondary cue.
10. **MVP Race timeline uses smoothed curves**, which overshoot between rounds (lines bulge above values that
    never happened). Use straight segments.

## Mobile

11. **Wide tables are cut off with no sign they scroll sideways** (standings, GCI leaderboard, Lineups,
    Player Stats). Add a sticky first column and an edge fade so it's clear there's more.
12. **Game Recap round picker** wraps with round 12 alone on a second line. Make it a single scrollable row
    or a dropdown on phones.
13. **Small scatter-plot labels overlap** on GCI History / Game Control ("Control vs Drama") and the Season
    Hub power ratings. Label only the notable teams on phones and show the rest on tap.

## Small things

14. **Filters on Player Stats and Records** stack as full-width bars. Put them on one row.
15. **Series page** is a bare list of links ("Quarterfinal 1 — OLY vs MCO") with no header. Show each series
    as a card with logos and the series score.
16. **Spelling:** the brand says "Euroleague"; the competition's own spelling is "EuroLeague". Pick one.
17. **Game Replay deep links** (`replay.html?season=…&game=…`) give up after 5 seconds of waiting for the game
    list and fail silently. Couldn't confirm in a real browser (seen only in headless Chrome), but a slow phone
    connection would hit the same limit. Wait for the list to load instead of polling with a timeout, and show
    a message if the game isn't available yet.
18. **Bare error states:** e.g. Careers shows only "Player not found: P003469" on an empty page. Say what
    happened and link to search.

## Data gaps seen on the site (not UI, but visible)

- **Players with few games have no career page.** `fetch_player_career_stats.py` uses the API's per-game season
  stats, which omit low-game players (this season's rows start at 7 GP). On 2026-11-18, 13 of 255 current players
  (5–6 GP, e.g. Antonio Reeves, Nikola Djurisic) and ~4% of Lineups names had no page, so their names can't link.
  Fix in the pipeline (fetch without the minimum, or build those players' rows from box scores).

- MVP Race timeline has no rounds 10–11: no rankings were saved while the refresh workflow was failing
  (fixed 2026-11-18). They can't be rebuilt exactly; leave the gap or reconstruct approximately.

## Done

- **Bug batch** (2026-11-18, `30cccf5a`): MVP scoring order (WPA before MVP), MVP race timeline, game counts,
  About copy, Game Control auto-scroll, mobile chart fixes.
- **Grouped navigation + player/team search** (2026-11-18, merge `0ef745ef`): four menus, search box with `/`
  shortcut, nav in one file (`docs/nav.js`). Spec: `superpowers/specs/2026-11-18-nav-and-search-design.md`.
- **1. Player names link to career pages** (2026-11-18, merge `6625c1d7`): tables on H2H, Shot Lab, Playmaking,
  Lineups, Compare, MVP, Recap; Season Hub MVP bars and MVP timeline clicks (two taps on phones); shared
  `.player-link` style. Players without a career page stay plain text (see Data gaps).
  Spec: `superpowers/specs/2026-11-18-player-links-design.md`.
- **2. Topical defaults for pages that open empty** (2026-11-18, merge `8be674e7`): H2H headline matchup, Replay
  game of the round, Careers top performers, Compare MVP #1 vs #2, Team/Playmaking standings leader — from
  `highlights.json`. Spec: `superpowers/specs/2026-11-18-topical-defaults-design.md`.
- **3. One name format everywhere** (2026-11-19, branch `feat/name-format`): "Sasha Vezenkov" where there's room,
  "S. Vezenkov" when narrow or on phones, surnames inside charts (short on collision), nickname initials kept whole
  (TJ Shorts, KC Rivers), camel-case overrides (LeDay, DeShaun Thomas…); searches accept either form; one shared
  formatter `docs/names.js`. Follow-ups: Replay's per-game box score / impact quadrant / lineups show surnames from
  the pipeline data (`adv.b/i/l`) — would need a pipeline change to show first names.
  Spec: `superpowers/specs/2026-11-18-name-format-design.md`.
- **Quick wins** (2026-11-19, branch `fix/quick-wins`): (11b) Recap, Compare and career pages no longer scroll
  sideways on phones (grid items without `min-width: 0`; the career header's phone rule targeted the wrong element);
  (19) Pace: team dots open Team Deep-Dive on desktop, full club names under each extremes score, shorter phone
  axis title; (20) site favicon on every page. Still open from 19: whether Pace belongs under Teams, Season or
  History in the menu (owner's call).
- **4. One compact page header** (2026-12-09, merge `df8a2903`): left-aligned `header.page-head` as the first element of
  `<main>` on all 20 pages (68px on desktop, was ~230px); no emoji in titles (the gradient text fill painted them as
  purple blocks); Compare, Careers and Series got headers; Season Hub intro and stats moved below it for now.
  `tests/test_page_header.py` enforces it. Spec: `superpowers/specs/2026-12-09-compact-header-design.md`.
- **6. Team logos** (2026-12-09, merge `3c63c8c3`): `docs/team-logos.js` (`TeamLogos.html(code, {size})`) with 64px
  thumbnails in `docs/logos/64/` (`make_logo_thumbs.py`), white circle backing so dark logos (EA7 Milan, ASVEL) stay
  visible; standings, Oracle forecast, team pickers (Team, Playmaking), recap cards, H2H, Player Stats, MVP. Falls back
  to the colored code badge when a logo is missing. Spec: `superpowers/specs/2026-12-09-team-logos-design.md`.
- **8. (partial) Team names in team colors**: neutral text next to logos on recap cards, H2H titles and team picker
  chips (same merge). Other team-colored text remains.
- **5. Season Hub leads with what's new** (2026-12-09, merge `ef10795e`): latest-round results strip (logos, each
  score links to its recap) and a game-of-the-round card with a data-written headline (last-second winner,
  comeback or margin), win-probability sparkline, replay link and the round's top performer, from
  `highlights.json` (`latest_round`, `game_of_round.story`/`wp`). Vanity stat boxes left the Hub (About already
  had them). Spec: `superpowers/specs/2026-12-09-hub-whats-new-design.md`.
