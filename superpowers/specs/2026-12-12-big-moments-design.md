# Big Moments — design

Date: 2026-12-12. Branch: `feat/big-moments`. Origin: the user picked "Clutch and big moments history" from a
list of new analytics ideas. Their decisions (2026-12-12): go with all four of the controller's picks below, and
merge and push when the final review is clean.

## Why

The site is "Basketball-Reference for Euroleague", shared on LinkedIn and read mostly on phones. The page should
answer two questions for every season since 2007-08:
- Which shots swung games the most?
- Who delivers when it matters?

The source data already exists: play-by-play for all 20 seasons (`data_cache/pbp_{S}.csv`) and the
win-probability model used by the Replay charts (`preprocess_wp_data.win_probability` → `wp_model_utils.predict_wp`).

## Decisions (user-approved picks)

1. **Where:** a new page, `moments.html` ("Big Moments"), in the nav's History group after All-Time Records. Each
   Careers page also gets a one-line summary linking to it.
2. **What counts as a moment:** every scoring play. Free throws by the same player at the same clock time merge
   into one moment (a "trip"). An and-one (basket plus free throw) stays two moments.
3. **Clutch leaders:**
   - Scoring WPA totals for careers and for each season.
   - Plus a clutch-time view: only plays in the last 5:00 of the 4th quarter or any overtime, where the score
     margin before the play is within 5.
4. **Playoffs and Final Four included,** with a phase filter.

## The metric: Scoring WPA

- The model (margin, seconds remaining, pre-game Elo difference) has no possession state. So only scoring plays
  move win probability; misses, turnovers and stops do not.
- **A moment's swing** = WP_after − WP_before, both evaluated at the play's clock, from the scoring team's view
  (always ≥ 0 for the scorer). It is expressed in percentage points.
  - WP_before uses the margin just before the play; WP_after the margin just after.
  - Use the same functions as the Replay data (`preprocess_wp_data.win_probability`, `parse_marker_time`,
    `detect_team_a`, and the Elo difference via `wp_model_utils.get_elo_diff`), so a moment's numbers agree with
    the Replay chart's.
- **Scoring WPA** for a player = the sum of his moments' swings. Only the scorer is credited; assists are not.
- **Name:** the page and About call it **"Scoring WPA"**. That keeps it distinct from the MVP page's current-season
  "WPA" (`calculate_wpa.py`), which credits every event row with its WP delta. The MVP WPA is unchanged.
- **Overtime:** `parse_marker_time` gives OT seconds remaining in the OT period only. Check that the model gives
  sensible OT values (a tie with 0:05 left in OT ≈ 50%, a 3-point lead with 0:02 left > 90%). If it doesn't, the
  builder handles OT so it does, and records how.

## Pages

### `moments.html` (+ `moments.js`)

**Header:** page title "Big Moments", with the shared `page-head` and the updated stamp, like other pages.

**Two tabs** (`role="tablist"`, the existing chip or tab pattern): **Biggest shots** and **Clutch leaders**.

**Filters**, shared by both tabs:
- Season: All seasons, or one season, labelled with `seasonLabel()`.
- Phase: All, Regular season (RS + TS), Play-in (PI), Playoffs (PO), Final Four (FF).
- The filters live in the URL query string (`?tab=&season=&phase=`), so views can be shared.

**Biggest shots:**
- A ranked list of up to 25 moments for the current filter.
- Each row shows: rank, swing (`+71%`), player name (`PlayerNames`, linked via `PlayerLinks`), shot type (3PT,
  2PT, Dunk, Layup or Free throws ×N), team logo vs opponent logo (`TeamLogos`), season label, phase and round, the
  clock (`Q4 0:08`, `OT1 0:02`), and the score before → after.
- Rows link to `replay.html?season={S}&game={gc}`.
- On phones (≤ 640px) a row becomes a two-line card. No horizontal scroll for the main fields.

**Clutch leaders:**
- A table of the top 25 by Scoring WPA for the filter, with columns: player, team(s), seasons or games, Scoring
  WPA, clutch-time Scoring WPA, moments with a swing ≥ 20 points, and best moment (swing + link).
- A toggle sorts by "All plays" or "Clutch time".
- "All seasons" gives career totals; one season gives that season.
- **Minimum:** career ≥ 50 games; season ≥ 10 games.

### Careers line (`player.html` / `player.js`)

- One line, shown only when the player has data: "Scoring WPA {career total} · clutch {clutch total} · Biggest
  moment: +{swing}% {shot} vs {opp}, {season label}". It links to `moments.html` filtered to his best moment's
  season.
- It must not delay or break the page if the file fails to load: hide it silently.

### About

- A "Big Moments" section. What Scoring WPA is and isn't (no possession state, so stops aren't credited), how it
  differs from the MVP page's WPA, the clutch-time definition, and the minimum games.
- Add it to the About contents list.

## Data

`build_big_moments.py` (script) plus `big_moments.py` (pure helpers), run in `refresh_all.py` Phase 3. The
script must not hardcode a year.

**Moments are computed once per season:**
- Past seasons are computed when their output is missing (or with `--all`).
- The current season is recomputed every run, from the fresher of root `pbp_{S}.csv` and `data_cache/pbp_{S}.csv`;
  reuse `build_lineups.pbp_source` if suitable.
- Past seasons' outputs persist when their CSV is unchanged, the same pattern as on/off and lineups.

**Published files, phone-sized:**
- `docs/data/moments/index.json`: seasons present, plus the all-seasons lists. The top 25 moments per phase and
  "All", and the top 25 leaders per phase × {all, clutch} for careers.
- `docs/data/moments/{S}.json`: per season, the top 25 moments per phase and "All", and the top 25 leaders per
  phase × {all, clutch}.
- `docs/data/moments/players.json`: per career code `{wpa, clutch, games, best: {swing, season, gamecode, shot,
  opp, ...}}`, for the Careers line. Include only players with ≥ 1 moment.
  - Target ≤ 150 KB gzip; if larger, round to 1 decimal and drop zero fields.

**Player identity:** PBP `PLAYER_ID` (leading `P` stripped; same as `lineup_rebuild.player_key`) maps to the
career code used by `docs/data/players/{code}.json` and `PlayerLinks`. Names come from box-score `player_name` or
`PlayerNames` formatting, never raw PBP spelling.

**Data hygiene:**
- Rows whose scores don't change are ignored.
- A score change with no `PLAYER_ID` or team (a rare feed glitch) is skipped and counted in the build log.
- Late-inserted correction rows (high NUMBEROFPLAY, earlier PERIOD, as handled in `lineup_rebuild`) must not
  create phantom swings. Order by period and clock, or skip them, and log the count.

## Acceptance

1. Sanity, from the build log:
   - Every swing lies in [0, 100].
   - A go-ahead basket from a tie in the last 5 seconds of regulation has a swing ≥ 40.
   - No season has more than 0.5% of scoring rows skipped.
   - There is no sum-over-game invariant: swings are measured at a single clock and exclude time drift, by design.
2. Spot checks, reported:
   - The top 5 all-time moments (each a late go-ahead or tying shot).
   - The top 5 career Scoring WPA leaders.
   - A known clutch shot: a 2026-27 game-winner listed in `docs/data/current/game_winners.json` with
     `buzzer: true` appears with a large swing.
3. The page works at 1280 and 390 widths. Filters and tabs update the URL. Replay links open the right game. No
   console errors except the Cloudflare noise on localhost.
4. pytest and node suites pass. `tests/test_nav_pages.py` covers the new page.

## Non-goals

- Changing the MVP page's WPA or the MVP formula.
- Possession-aware win probability (a model change).
- Assist credit.
- Video.
- A per-game WP chart on this page (Replay has one).

## Anti-goals

- Numbers that disagree with the Replay chart for the same play.
- A phone downloading every season's moments to show one season's list.
- Raw PBP name spellings on the page.

## Approaches considered

- **A. Read the replay files** (`docs/data/{S}/{gc}.json` timelines). Cheap, but the replay events carry only a
  name-and-team string, not a player ID. Rejected.
- **B. Play-by-play with the replay's WP functions (chosen).** It has player IDs and numbers identical to Replay,
  and all 20 seasons are local.
- **C. Extend `calculate_wpa.py` to all seasons.** It credits every row's WP drift (time passing) to whoever
  appears on the row, which is noise without a possession model. Rejected for this page. It stays as is for the MVP
  page.

## Calls made after the builder check (controller's, 2026-12-12)

1. **No game-level sum check** (see Acceptance 1). The swing stays clock-fixed: it is the value of the basket
   itself, without the time drift since the previous score.
2. **Ordering and scores mirror the Replay builder.**
   - Walk a game's rows in `NUMBEROFPLAY` order, as `preprocess_wp_data.process_game` does. A moment is a row
     where the feed's `POINTS_A`/`POINTS_B` change.
   - The score before is the previous accepted score; the score after is the row's feed score.
   - Skip rows whose `PERIOD` is below the highest period already seen (late-inserted corrections). Log the
     count, and treat the next accepted row's feed score as the new running score.
   - A score change that isn't +1, +2 or +3 for one side (a feed correction) is skipped and logged, never
     credited.
3. **Phase** comes from the PBP `Phase` column (RS, TS, PI, PO, FF), which `data_cache/pbp_{S}.csv` has.
   - Root `pbp_{S}.csv` lacks Phase and Round. If it is the chosen source, add them from `schedule_{S}.json` with
     `fetch_all_seasons.schedule_lookup` / `with_phase_round`.
   - A game with no phase counts as RS.
4. **Elo:** same as Replay. `wp_model_utils.get_elo_diff(season, gamecode)`, which is 0.0 when missing.
   `data_cache/game_elos.json` covers 2007–2025, so the current season uses 0.0, just as its Replay data does.
5. **Players:** every PBP `PLAYER_ID` is a career code (leading `P` stripped). Players are kept even when no
   career page exists. `PlayerLinks` links only when one does, and the name comes from box-score `player_name`.
6. **Games for minimums** = games the player appeared in (box-score row with minutes > 0), within the filter's
   season(s) and phase. With phase "All": career ≥ 50, season ≥ 10. With a specific phase: career ≥ 10, season
   ≥ 3, because playoff samples are small.
7. **Clutch time** is judged by the margin before the play; a free-throw trip is judged at its first shot. It
   covers the last 5:00 of Q4 and every overtime period in full.

## Left to the builder

- Module boundaries.
- Exact JSON shapes, within the size targets.
- Tie-breaks: by swing, then later clock, then season.
- Markup details within the existing design system (`style.css`, chip-row, page-head).
