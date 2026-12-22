# Playoff Series page: every playoffs since 2007-08 (design and plan)

Approved by the user on 2026-12-22: "yes, build every playoffs since 2007-08" (option B over A, latest playoffs only).

## Why
The Series page (`docs/series.html` without `?id=`) is seven text links with no logos, scores or winners, and shows
only one season. The site is a historical reference ("Basketball Reference for Euroleague"), so it should hold every
playoffs since 2007-08.

## What a visitor gets
1. **List** (`series.html`, `series.html?season=2013`): a season picker (option text "2012-13 · Olympiacos", i.e. the
   champion; "2019-20 · no playoffs" is disabled), one champion line ("Olympiacos beat Real Madrid 100-88 in the
   final"), then cards grouped Final, Semifinals, (Third place), Quarterfinals. A card is one link: per team logo,
   name and series wins (single game: points), winner bold with a check mark, loser muted; a best-of card also has a line of game scores,
   from the first team's side. Unplayed: win chances; unknown team: "TBD".
2. **One series** (`series.html?season=2013&id=qf2`; `series.html?id=qf2` keeps meaning the season the page shows by
   default): hero with the final score, games with dates and replay links, top 5 players per team, earlier meetings
   that season. Seasons with a dashboard (2025-26 on) keep tale of the tape, momentum, simulate and recaps.
3. Older series have no seeds and no pre-series win chances: say nothing rather than guess. The team that hosted
   game 1 is labelled "Home court".

## Facts (checked against data_cache/player_games_*.csv)
- 2007-08 quarterfinals are best of 3 (home pattern H A H); every later one best of 5 (H H A A H). 8 teams, 4 QF.
- Every season has 4 FF games incl. a third-place game, except 2025-26 (3 games). 2019-20 has no PO/FF rows.
- 2007-08..2015-16 have a Top 16 phase (`TS`); earlier meetings = phases RS and TS.
- All dates are present (ISO), every playoff game has docs/data/{S}/{gc}.json.
- The final = `coach_pages.final_game(ff)`; reuse it.
- TEAM_COLORS lacks BIL and TIV: add them to docs/constants.js (Bilbao Basket #C8102E is taken by Milan's red: use
  #1B1B1B-like club black only if `teamInk` makes it readable on the dark card; Lokomotiv Kuban green #006847).

## Global constraints
- No hardcoded season years in pipeline scripts (tests/test_no_hardcoded_season.py). 2007-08's best of 3 is derived:
  the winner has 2 wins.
- Pure helpers separate from I/O; files rewritten only when bytes change (`build_onoff.write_if_changed`).
- Frontend: TeamLogos.html, PlayerNames, PlayerLinks, ErrorState, seasonLabel, fetchJSON; escape every string from
  data or URL; no emoji in new text; plain words, no developer wording; tap targets 44 px on phones; no sideways
  scroll at 390 px. No new `<h1>` in series.js. Keep existing `series.html?id=` links working.
- Files may be CRLF: keep each file's line endings.

## Task 1: bracket survives the league's real round names (bug, breaks in April 2027)
`export_dashboard_data.build_playoff_results` expects schedule rounds QF/SF/F. The league's schedule says `PO` and
`FF` (see data_cache/schedule_2025.json). Last season worked only because the cached XML was stale and the code
guessed from game codes; the schedule is now refetched every run.
- Create `playoff_bracket.py`: move `build_playoff_results` and `_format_game` out of the nested function, as
  `build_playoff_results(game_results, seeded_teams, gc_info)` with `gc_info = {gc: {'round': str, 'date': str}}`, and
  `schedule_info(xml_path)` returning it ({} when unreadable). export_dashboard_data.py calls them.
- Rounds: PO = QF. FF: a game between the winners of the two decided QF pairs of a semi is that semi (first such game);
  the final is the FF game between the two semi winners; any other FF game (third place) is ignored. QF/SF/F and the
  game-code fallback (missing round) keep working. A third-place game must never become the final, whatever its code.
- Tests `tests/test_playoff_bracket.py`: with real 2025-26 results (from data_cache/player_games_2025.csv) and
  rounds/dates from data_cache/schedule_2025.json, the result equals `playoff_results` in
  docs/data/archive/2025/dashboard.json apart from `date`, and every date is filled; same with gc_info = {} (dates '');
  a season with a third-place game played before the final; semis played and final not; partial QFs; stale gc_info
  that only knows RS games.
- Check everything downstream in the export that reads `date` of these games (recaps sort, compute_series_data) and
  mixed date formats ("Apr 21, 2026"): recaps are sorted by the date STRING, which is wrong across months; sort by the
  parsed date then game code, newest first.

## Task 2: data
- `series_history.py` (pure) and `build_series.py` (Phase 2 in refresh_all.py after build_coaches, plus its test if
  the step list is tested). Reads player_games_{S}.csv for ALL_SEASONS. A completed season without a CSV: exit 1,
  nothing written. Current season: missing file or no PO/FF rows = no file, and never blocks (exit 0 with a warning on
  any problem limited to it).
- `docs/data/series/{S}.json`: `{season, series: {<id>: entry}}`, ids qf1..qf4, sf1, sf2, final, third. `entry` has the
  same shape as dashboard `series` entries (so the existing renderers work): id, round (qf/sf/final/third), label,
  format (best_of_5/best_of_3/single_game), high_seed/low_seed `{team, seed: null}`, wins, status, winner,
  games `[{game_num, status, date (ISO), home, away, home_score, away_score, winner, gamecode}]` (played games only),
  rs_h2h (as in the dashboard plus gamecode, date), plus
  `players: {TEAM: [{code, name, gp, min, pts, reb, ast, pir}]}` = per-game averages, 1 decimal, top 5 by PIR among
  players in at least half of the team's games of that series (ties: pts, then code).
- high = host of game 1 (single games: listed home team). sf1 = the earlier semi (date, gamecode); qf1 = the series
  won by sf1's home team, qf4 = by its away team, qf2 = by sf2's home team, qf3 = by its away team. For 2025-26 this
  must give the dashboard's ids (test it).
- Current season in progress: before both semis are played, QFs get keys in game-code order; the page matches by round
  and team pair, never by key, for the dashboard season.
- `docs/data/series/index.json`: `{seasons: [{season, champion, runner_up, score: [w, l], dash}]}` newest first;
  champion null while undecided; a completed season without playoffs `{season, played: false}`; `dash` = whether
  docs/data/archive/{S}/dashboard.json exists.
- Tests with real data: all 18 finals match a hand-checkable list generated from docs/data/coaches titles or the CSV
  final_game; 2007 format best_of_3; 2025 ids and scores equal the archived dashboard's; every winner has the needed
  wins; idempotent second run writes 0 files; missing completed CSV exits 1.

## Task 3: page
- `docs/series-core.js` (pure, Node-testable; same IIFE style as coaches-core.js) and `docs/series.js`, `series.html`,
  `style.css`: URL state, card models from either source, grouping and order, champion line, picker options, merging
  the season file into dashboard entries by round and team pair (fills blank `date`, adds `players`, adds the third-place entry).
- Dates: `new Date('2026-04-28')` is UTC midnight and shows the previous day in America; format ISO dates from their
  parts. Also show the year on older series ("Apr 25, 2013").
- Hero: completed shows the score in place of "VS" (3-0, or 92-85 for one game). Replace the format text for best of 3
  ("Best-of-3 · 1-1-1 home pattern").
- Picker changes update the URL (pushState; back button works). Unknown season or id: ErrorState with a link to the list.
- Data source: dashboard for the default season (`loadPlayoffDashboard`) and for seasons whose index row has `dash`;
  otherwise the season file. If the series index fails to load, the default season still works without a picker.
- The "Showing the 2025-26 playoffs (final)…" banner only on the default view without `?season`.
- Nav: add `{ href: 'series.html', text: 'Playoff Series' }` to History after All-Time Records; `currentPage` stops
  mapping series.html to playoffs.html; update tests/js/nav.test.js. playoffs.html: a visible link "Every playoff
  series since 2007-08". Title "Playoff Series — Euroleague Analytics"; replace "Series Hub" wording on the site
  (page title, tooltip) and in the About entry, which also explains the older seasons, "Home court" and the top-5 rule.
- Remove the unused `.series-index` CSS.
- Tests: tests/js/series-core.test.js for every pure function, including a live season (mix of completed, in progress,
  not started, awaiting teams), XSS in URL values, missing dates.
- CLAUDE.md: pages list, pipeline phase list, key data files entry for docs/data/series/, playoff_bracket.py; the
  rollover list needs nothing new (say so only if true). superpowers/ui-ux-backlog.md item 15 done.

## Review focus
1. April 2027 live state: schedule rounds PO/FF, third-place game, series in progress, games not yet played.
2. Old `?id=` links from the bracket and recap cards.
3. Dates in negative-UTC timezones.
4. 2019-20 and unknown seasons in the URL.
5. Two teams that met in two rounds never get each other's data (match by round and pair).
