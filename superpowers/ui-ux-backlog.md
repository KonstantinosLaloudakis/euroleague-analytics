# UI/UX backlog

From the full-site review on 2026-11-18 (items 1–18) and the second review on 2026-12-10 (items 19–34): all 19 pages at desktop (1440px) and phone (390px) widths, including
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

*(Item 15 done — see "Done" below.)*

*(Item 16 done — see "Done" below.)*

*(Items 17–18 done — see "Done" below.)*

## Second review (2026-12-10)

All 21 pages at phone (390px) and desktop (1280/1440px): automated checks (contrast, sideways scroll, tap
targets, text size, console errors, failed requests, alt text, page weight) plus a visual pass. Clean: no
console errors, no failed requests, no page scrolls sideways, one h1 per page, no images without alt text.
Ordered by impact.

*(Items 25, 35, 37 and 38 done — see "Done" below.)*

## Fourth review (2026-12-26)

All 38 pages at 360, 820 and 1024px, five everyday tasks on a phone, and names, units and links across pages. No page
scrolls sideways, no script errors. Items 39-47 are done, see "Done".

## Data gaps seen on the site (not UI, but visible)

*(MVP Race rounds 10–11 gap done — see "Done" below.)*

## Done

- **EuroCup on Careers** (built 2027-01-01 on `feat/eurocup-careers`, not published): the seasons a EuroLeague career
  seems to miss are often there. Spec: `superpowers/specs/2027-01-01-eurocup-careers-design.md`.
- **Preview pictures** (published 2026-12-31): shared links to the four story
  pages show pictures of their own instead of the site's one. Spec:
  `superpowers/specs/2026-12-31-preview-pictures-design.md`.
  Fouls Drawn has one too (published 2026-12-31).
- **Fouls Drawn** (published 2026-12-31): a new page in the Players menu, linked from The Bonus and the top
  of Careers, with a section on About. Spec: `superpowers/specs/2026-12-31-fouls-drawn-design.md`.
- **The Bonus** (published 2026-12-31): a new page in the Teams menu, linked from How
  Possessions Start, Timeouts and Coaches, with a section on About. Spec: `superpowers/specs/2026-12-31-the-bonus-design.md`.
- **Exact career totals** (2026-12-31, published): points, rebounds, assists and steals of a career are the sums of the
  box scores, as in the game log, no longer average x games (up to 24 points off). About says how many early steals have no player.
  Nine lines of the box scores since 2007-08 corrected too (`player_games.NO_TIME`, `LINE_FIXES`).
- **Images to share** (2026-12-31, published): a "Download image" button on every finding of the three story
  pages and at the top of Careers; logos on the images sit on a light tile. Spec:
  `superpowers/specs/2026-12-31-share-cards-design.md`.
- **Home Court** (2026-12-31, published): a new page in the Teams menu, linked from Seasons, Clubs and How the
  Game Changed, with a section on About. Spec: `superpowers/specs/2026-12-31-home-court-design.md`.
- **Comebacks on small phones, item 47** (2026-12-31): its tables take the narrower cell padding of Game Highs, so they fit their
  cards from 320px up (they were up to 41px too wide below 361px), and "trailed 18-46" no longer breaks inside the score. Guarded in `tests/js/records-highs.test.js`.
- **How Players Age** (2026-12-30, published): a new page in the Players menu, linked from
  How the Game Changed, Projections and All-Time Records, with a section on About.
  Spec: `superpowers/specs/2026-12-30-how-players-age-design.md`.
- **The 1990s** (2026-12-30, published): 1991-92 to 1999-2000 on
  every history page that has them, "since 1991-92" in the texts, footers and preview image, a section on About.
  Spec: `superpowers/specs/2026-12-30-nineties-design.md`.
- **Shortcuts on long pages, item 46** (2026-12-27, `feat/page-shortcuts`): Careers has a row of links to its cards (`career-jumps.js`), "Back to
  shortcuts" under the last three and ten opponents before "Show all"; About's contents are in six groups, folded on phones, with the
  sections in the same order and each entry of Dashboard Pages folded under its name. Seasons and Shot Quality are as long and have no row yet.
- **Fourth review, items 39-45** (2026-12-27): links to "this season's odds" go to the Season Hub instead of Title Race, whose banner now says so (39); the search finds pages and club nicknames and names clubs in full (40); Shot Lab uses Shot Quality's rim (41); WPA has one unit, 1.0 = 100 percentage points (42); every menu link has a description and the Season Hub lists all pages (43); page titles are the menu's names, guarded by `tests/test_nav_pages.py` (44); small controls on phones, missing labels, a message for the same club twice on Head-to-Head, club names on MVP Race and Lineups (45).
- **Spelling, item 16** (2026-12-23): "EuroLeague" everywhere a visitor reads it, guarded by `tests/test_league_spelling.py`; the link-preview image is redrawn (`make_og_image.py`) without its outdated numbers.

- **Playoff Series page, item 15** (2026-12-22, `feat/series-page`): the bare list of links is now every playoffs since
  2007-08 with a season picker, the champion and a card per series (logos, series score, game scores). Each series has
  its page: games with dates and replays, best five players per team, earlier meetings. In the History menu. Also fixed:
  the live bracket did not know the league's round names (PO, FF), recaps were sorted by date text, and quarterfinal
  recap cards had no link to their series.
- **Third review, contrast** (2026-12-21, `6a5f90ca`, `9917c733`): all 26 pages at 390 and 1280 px: no sideways
  scroll, failed requests or console errors (Cloudflare beacon aside), one h1, alt text everywhere. Fixed: links with
  no colour (browser default blue, 1.7:1) now `--text-blue`; accent colours used as text switched to `--text-red`
  `#f87171`, `--text-blue` `#60a5fa`, `--text-purple` `#c084fc` (fills and charts keep the accents); white-on-accent
  active buttons on `#2563eb` / `#9333ea`; Title Race eliminated rows and bracket series losers faded to 75% (3.1-3.7:1).
  Left then: small tap targets. Done 2026-12-22 (`fix/small-fixes`): logo, footer and back links and the On/Off checkbox
  are 44px on phones; player and date links in tables and lists get an invisible larger tap area (30-45 px, less where rows
  are tighter). Not on Season Hub sentences or line-up lists, where areas would overlap; bracket arrows already had one.

- **Phone and layout polish, items 25, 35, 37, 38** (2026-12-20, `b8cc3724`):
  - #25 Playmaking chord diagram: on phones a smaller circle with horizontal names, viewBox fitted to the drawing;
    names render at 11–14px (was ~6.6px), checked for all 20 teams (no overlaps or clipping). Desktop unchanged.
  - #35 Playoff bracket: on desktop the check mark overlays the box corner and padding/gaps are tighter; the
    name box grew ~52px -> ~102px, so full names and "W-L · Elo" fit on one line.
  - #37 Team picker: thin dark scrollbar when the chip row scrolls (Team, Playmaking, Game Control).
  - #38 Game Finder on phones: the form folds as soon as a search starts.
- **Season Hub load time** (2026-12-19, `d8b54a76`): the full Plotly build (1.09 MB compressed) blocked the
  page head; the hub now loads the basic build (335 KB) async, renders tables first and charts once Plotly is ready,
  and fetches `dashboard.json` once. On throttled 4G: first paint 6.1 s -> 0.65 s, all charts 8.6 s -> 4.3 s.
- **Careers and Compare load per-player career files** (2026-12-19, `f60e7f65`): `docs/data/careers/{code}.json`
  (1–4 KB each, written by `build_player_pages.py`) instead of the whole 3 MB `player_career_stats.json`; search
  lists come from `search_index.json`.
- **Records loads precomputed top-25 lists** (2026-12-19, `7ce06a04`): `docs/data/current/records.json` (~9 KB
  compressed, from `player_pages.records_rankings`) instead of the whole 3 MB `player_career_stats.json`, which no
  page loads any more. Closes #34.
- **MVP Race timeline line colours** (2026-12-19, `117d46b7`): the current top 8 take a fixed, validated
  8-hue palette by ladder position (teammates no longer match, colours kept in the phone top-5 view); the rest
  fold into a grey "Others" legend group, named on hover.
- **MVP Race rounds 10–11 gap** (2026-12-18, `c0ecb1ed`): `rebuild_mvp_race.py` recomputes every past round from
  the season as it stood after that round, with the current formula, so rounds 10 and 11 exist again and the whole
  timeline uses one formula.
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
- **Quick UI fix batch** (2026-12-11, merge `8dee2819`): (14) Player Stats and Records filters share rows on phones;
  (21) Replay chart drops its title on phones and the top team label moves clear of "Q1"; (23) Lineups shows surnames
  on phones; (27) Playoff Simulator banner link and Records legend readable (6.1:1); (28) bracket shows team logos
  and switches a name that does not fit to its code (full name on hover), tablet columns widened; (29) Shot Lab
  "vs Avg" shows "–" for League Average; (32) Game Control leaderboard and team chips use logos. Also: playoff
  recaps no longer print "-0.0". Spec: `superpowers/specs/2026-12-11-quick-ui-batch-design.md`.
- **Phone pass** (2026-12-11, merge `fcc4b6d0`): (19) team pickers on Team, Playmaking and Game Control become one
  swipeable 66px row on phones, selected chip centred (`docs/chip-row.js`), a swipe wins over auto-centring;
  (20) 44px tap targets on phones for the listed controls (Game Finder, Records, Recap, GCI History, Playoffs "→",
  tabs on Lineups/Pace/Replay/Records, Compare "View career", Hub "Full recap →"); (22) MVP Race timeline shows the
  top 5 on phones with a "Show all" toggle, legend below; (24) Game Finder form folds into a one-line summary with
  Edit after a search on phones. Spec: `superpowers/specs/2026-12-11-phone-pass-design.md`.
- **Readability batch** (2026-12-12, merge `741522a8`): (30) one "last updated" line, "Round 16 · Updated 11 Dec
  2026, 16:14 UTC", in the header of every page but About, from `docs/data/current/updated.json` via
  `docs/updated-stamp.js`; (26) no page text under 11px (`tests/test_text_floor.py`), Career PIR chart re-spaced;
  (31) About has a contents list with jump links and back links. Also: the Season Hub no longer scrolls sideways on
  phones after opening the Oracle Forecast tab. Spec: `superpowers/specs/2026-12-11-readability-batch-design.md`.
- **Rivalry Notes on Head-to-Head** (2026-12-12, merge `aabdb40c`): a card under the VS header with the all-time
  Euroleague series since 2007-08 and up to 8 ranked facts for the two teams (streaks, records, Final Four meetings,
  player records against the opponent), each with a Copy button that copies the sentence plus a link back to the
  matchup. Written for all 190 pairs of current teams by `build_rivalry_notes.py` (rules in `rivalry_notes.py`) into
  `docs/data/current/rivalry_notes.json`. Spec: `superpowers/specs/2026-12-12-rivalry-notes-design.md`.
