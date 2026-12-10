# UI/UX backlog

From the full-site review on 2026-11-18: all 19 pages at desktop (1440px) and phone (390px) widths, including
the states after picking a team, player or game. Ordered by impact within each section. Finished items move to
"Done" at the bottom with their merge commit.

## Make the site work like a reference site

*(Items 1–3 done — see "Done" below.)*

## Consistency and first impression

*(Items 4–6 done — see "Done" below.)*

## Color and readability

*(Items 7–10 done — see "Done" below.)*

## Mobile

*(Items 11–12 done — see "Done" below.)*

*(Item 13 done — see "Done" below.)*

## Small things

14. **Filters on Player Stats and Records** stack as full-width bars. Put them on one row.
15. **Series page** is a bare list of links ("Quarterfinal 1 — OLY vs MCO") with no header. Show each series
    as a card with logos and the series score.
16. **Spelling:** the brand says "Euroleague"; the competition's own spelling is "EuroLeague". Pick one.

*(Items 17–18 done — see "Done" below.)*

## Data gaps seen on the site (not UI, but visible)

- MVP Race timeline has no rounds 10–11: no rankings were saved while the refresh workflow was failing
  (fixed 2026-11-18). They can't be rebuilt exactly; leave the gap or reconstruct approximately.

## Done

- **Players with few games have no career page** (2026-12-09, merge `0e217e05`): players missing from the
  API's season stats now get pages built from official box scores (`build_player_pages.py`), marked † in the season
  table; 1,045 new players. Records and Compare include these seasons.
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
- **8. Team names in team colors** (logos merge, then measured 2026-12-10): neutral text next to logos on recap
  cards, H2H titles and team picker chips; all other team-colored text already passes 4.5:1 via `teamInk()`. The
  only failure was GCI History's unselected pills (browser-default black), fixed in merge `8b8fb5e9`.
- **5. Season Hub leads with what's new** (2026-12-09, merge `ef10795e`): latest-round results strip (logos, each
  score links to its recap) and a game-of-the-round card with a data-written headline (last-second winner,
  comeback or margin), win-probability sparkline, replay link and the round's top performer, from
  `highlights.json` (`latest_round`, `game_of_round.story`/`wp`). Vanity stat boxes left the Hub (About already
  had them). Spec: `superpowers/specs/2026-12-09-hub-whats-new-design.md`.
- **17. Replay deep links + 18. error states** (2026-12-09, merge `40d69496`): Replay waits for the game list
  however long it takes (no 5-second polling); a game not in Replay yet shows "This game isn't in Game Replay yet"
  over the chart; failed game loads show a message; stale responses can't replace the picked game. One shared
  error box (`docs/error-state.js`, `ErrorState.html` / `loadFailed()`, Reload and Search-players actions via
  `SiteNav.openSearch()`) on every page in place of bare text and raw browser errors; Series escapes the link text.
  `tests/test_error_states.py` enforces it. Spec: `superpowers/specs/2026-12-09-replay-links-and-error-states-design.md`.
- **11. Wide tables on phones + 12. Recap round picker** (2026-12-09, merge `af9a1f11`): shared `docs/scroll-hint.js`
  fades the edge of every `.scroll-x` / `.tab-bar` scroller that has more content that way; `data-sticky-cols="N"`
  pins the name column (standings, GCI leaderboard, Player Stats, Game Finder, career game log, Recap box score;
  Lineups fade only). Re-checks after re-renders, resizes and web-font loads. Recap round picker is one swipeable row
  at ≤640px, opening centered on the current round. `tests/test_scroll_hint.py`, `tests/js/scroll-hint.test.js`.
  Spec: `superpowers/specs/2026-12-09-mobile-tables-and-round-picker-design.md`. Only checked in Chromium.
- **13. Scatter-plot labels overlap** (2026-12-10, merge `d9628f3c`): solved with team logos instead of labels.
  On the Season Hub power ratings and Game Control's "Control vs Drama", each team is its 64px logo (`docs/logos/64/`)
  in a white circle (18px under 500px chart width, 24px otherwise), with no text labels; hover/tap shows the team,
  and a Game Control tap still opens the deep-dive. Shared `docs/chart-logos.js` sizes the logos, pads the axis
  ranges so the corner captions fit, and re-runs on resize; zoom is off on both charts. The Hub captions were in the
  wrong corners: now Elite (good at both), Defense-first (good D, weak O), Offense-first (good O, weak D) and
  Struggling (weak at both). GCI History has no team scatter. `tests/js/chart-logos.test.js`,
  `tests/test_scatter_logos.py`. Spec: `superpowers/specs/2026-12-10-scatter-logos-design.md`. Only checked in Chromium.
- **7. Standings odds + 9. traffic-light colors + 10. MVP lines, plus the muted grey** (2026-12-10, merge `8b8fb5e9`):
  one rule, one purple `#a855f7` that gets darker as the value rises, with neutral readable text, via shared
  `docs/heat-shade.js` (`HeatShade.style/scale`). Standings Top 4/6/10 cells and the Team page odds bars are one
  purple; standings cutoff rows are neutral. Shot Lab FG% (tables and paint-court picture) use the same shading,
  with no green/yellow/red. Playoff bracket series-win % and Recap PIR use neutral text; the Oracle accuracy dots
  are one color. The MVP Race uses straight lines. `--text-muted` is `#8b93a1` (was `#6b7280`, 3.3–3.9:1) and
  muted chart text follows; Title Race eliminated rows are dimmed. Team schedule-difficulty colors stay (they
  have Hard/Easy/Average text). `tests/test_color_batch.py`, `tests/js/heat-shade.test.js`. Spec:
  `superpowers/specs/2026-12-10-color-batch-design.md`. Only checked at desktop width in Chromium.
