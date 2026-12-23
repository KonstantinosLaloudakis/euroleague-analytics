# Club and Team-Season Pages (Part 1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `clubs.html`: a list of the 66 clubs since 2007-08, a page per club (story and best seasons first) and a page per team-season.

**Architecture:** Pure Python helpers (`clubs.py`, `club_story.py`) turn the box-score CSVs, coach cache and official tables into small JSON files written by `build_clubs.py` in the nightly pipeline. `clubs.html` + `clubs-core.js` (pure) + `clubs.js` (DOM) render them, modelled on Coaches.

**Tech Stack:** Python 3 / pandas / numpy, vanilla JS, inline SVG, pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-23-club-season-pages-design.md`

## Global Constraints

- Work in this worktree only. Python: `/c/Users/klalo/PycharmProjects/pythonProject/.venv/Scripts/python.exe`.
- No hardcoded current season (`tests/test_no_hardcoded_season.py`); use `season_config`. Fixed historical seasons (2019, 2021, 2022) live only in named constants of `clubs.py` / `club_history.py`.
- Seasons are start years in data and URLs, shown as "2012-13".
- JSON is written with `build_onoff.write_if_changed` (rewritten only when bytes change).
- Voided games: `clubs.VOID = {2021: {'CSK', 'UNK', 'DYR'}}`: out of every team result, kept in player totals. Penalties: `clubs.PENALTIES = {(2022, 'PAN'): 2}`: a note, records stay as played.
- Never use `coach_pages.adjusted_margins`.
- Player names via `docs/names.js`, player links via `docs/player-links.js`, logos via `docs/team-logos.js`, team text colour via `teamInk()`. Text colours use the `--text-*` tokens. No text under 11px. Controls 44px high on phones; no sideways page scroll at 390px; wide tables sit in `.scroll-x` with `data-sticky-cols`.
- Plain wording; every number computed; "since 2007-08" wherever "first", "only", "most" or "all-time" is claimed.
- Do not touch `analysis/` or the `luck` worktree. Do not push. Commit messages end with `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- Slow commands: split test suites into parts that run at the same time (16 cores: 4 pytest groups).

## Review Focus

- A club with one season (e.g. ORL 2009): page shows header, records and table; no chart, best seasons or empty cards. (Task 6 tests)
- Current season in progress: never in best seasons, finish "playing", story's last sentence, no wrong "missed the playoffs". (Tasks 2, 3)
- CSK/UNK/DYR 2021-22: shown as expelled, no rating or rank, not a "0-0 season"; a club whose last season is that one. (Tasks 2, 3, 7)
- Start of a new season with no games: the build and the page still work, last season stays the latest. (Task 4)
- Bad address (`?team=XXX`, lower case, `season=2012-13` or a season not played): friendly message, no console error. (Task 6)

---

### Task 1: Correct the source data and store official tables

**Files:** Modify `data_cache/player_games_2017.csv` (via script); create `fetch_final_standings.py`, `data_cache/final_standings.json`, `tests/test_final_standings.py`.

**Produces:** `data_cache/final_standings.json` = `{"2011": {"RS": [{"group", "pos", "code", "w", "l"}...], "TS": [...]}}`, completed seasons only, `TS` only where played. `fetch_final_standings.parse(json) -> list[row]` sorted by group, pos.

- [ ] Run `fetch_player_games.py --season 2017 --refetch 14`; check KHI 85 - ZAL 77, players' points add up to both totals, and `git diff --stat` shows only that game changed.
- [ ] Test first: `parse` on a two-group sample; the committed file covers every season in `COMPLETED_SEASONS`; for each, wins and losses per team computed from the CSVs (RS, TS separately, `VOID` games out) equal the table, except PAN 2022 = 11-23 as played against 9 official wins; expelled clubs are absent or have 0 games.
- [ ] Write the fetcher: `https://api-live.euroleague.net/v3/competitions/E/seasons/E{S}/rounds/{r}/basicstandings`, r = last RS round and last TS round from the CSV; at most 4 requests at once; a season already in the file is skipped unless `--season S`; a failed request leaves the file as it was and exits 1. Run it.
- [ ] Rebuild what every nightly run rebuilds from box scores and commit only changes caused by game 14 (`build_player_pages.py`, `build_percentiles.py`, `build_twins.py`, `build_coaches.py`, `build_series.py`). The local current-season cache can be older than the committed data: revert every current-season difference. List in the report what lineup-based files (2017 lineups, on/off, rotations, impact) would still need; do not rebuild them.
- [ ] Commit: `fix: correct the Khimki-Zalgiris result (2017-18 game 14)` and `feat: official final standings of every season`.

### Task 2: Club numbers (`clubs.py`, `club_history.py`)

**Files:** Create `clubs.py`, `club_history.py`, `tests/test_clubs.py`.

**Consumes:** `coach_pages.team_games(pg)`, `add_coaches`, `STAGES`, `still_playing`; `final_standings.json`.

**Produces** (all pure; `tg` = team-games, one row per team per game, playing order):
- `VOID`, `PENALTIES`, `STOPPED = 2019`; `is_void(season, team, opp)`; `counted(tg)`.
- `ratings(tg) -> {(season, team): {"rating": float, "rank": int, "teams": int}}`, formula exactly as in the spec.
- `season_rows(tg, standings, current, playing) -> {team: [row]}` newest first; row = `{season, gp, w, l, margin, home: [w,l], away: [w,l], po: [w,l], finish, rating, rank, teams, place, group, coaches: [{code, gp, w}], penalty}`. `finish` in `title final ff po pi ts rs stopped expelled playing`. Expelled: `rating`/`rank`/`place` null, gp/w/l = results before the annulment. `po` = PO and FF. Home/away leave out the Final Four.
- `best(rows, limit=5) -> [season]`: finish then unrounded rating; no `playing` or `expelled`; `stopped` ranks as `rs`; [] under 3 ranked seasons.
- `totals(rows)`: seasons, gp, w, l, po, ff, finals, titles (expelled seasons count as a season, not in W-L).
- `leaders(pg, team, n=10)`: top players in `gp pts reb ast pir`, each `{code, name, gp, v, f, l}`; all games including voided.
- `records(pg, tg, team)`: biggest win, biggest loss, most points, fewest allowed, longest winning and losing run (counted games, across seasons, a run ends only with a result), player bests in pts, reb, ast, 3PM, PIR (minutes > 0); each with season, gamecode, date, opponent, home, score.
- `coaches_at(tg, team)`: `{code, seasons, gp, w, l, finish}`, most games first.
- `club_history.EARLIER_TITLES` (spec list, start years) and `earlier(code) -> [{"year": start+1, "note": "SuproLeague"|None}]`.

- [ ] Tests first, on small made-up frames for each rule, plus real data: titles since 2007 equal the champions in `docs/data/series/index.json`; 66 clubs, 412 team-seasons; `best('OLY')` starts 2025, then 2011 and 2012 in some order by rating; OLY 604 counted games in seasons up to the current cache (compute, do not pin the current season); 2021 CSK expelled; BAR 2021 RS 21-7; IST 2019 `stopped`, 24-4, rank 1; PAN 2022 11-23 with penalty 2; sum of season rows = totals; ratings of one season average about 0 and a synthetic all-equal league with a home edge gives 0 for everyone.
- [ ] Implement, run the file's tests and the coach-page tests, commit `feat: club numbers (season rows, ratings, leaders, records)`.

### Task 3: The story (`club_story.py`)

**Files:** Create `club_story.py`, `tests/test_club_story.py`.

**Consumes:** Task 2's season rows, totals, leaders; finals `{season: {winner, loser, score}}` from the series files.

**Produces:** `story(club) -> [{"kind", "season", "text"}]` with `club = {code, rows, leaders, finals, current, active, names: {coach code: name}}`. Tokens `{t:CODE}`, `{p:code}`, `{c:code}`, `{s:2012}`; the 11 rules, the cap of 7, the selection by weight then time order, the current season always last, and [] under 2 facts, all as in the spec.

- [ ] Tests first: one per rule, both when it fires and when it must not (rank 2 champion: no rank mentioned; back-to-back titles: one sentence; run across 2019-20 counted without it and said so; expelled club; absence and return; one-season club; in-progress season never called a failure; a season in at most two sentences; singular and plural; no `None`, `nan` or double spaces in any of the 66 real stories).
- [ ] Implement. Print all 66 stories to `<report dir>/stories.txt` and read every one as a fan would: true, plain, not repetitive. Fix and repeat. Commit `feat: club stories written from the data`.

### Task 4: `build_clubs.py`, data files, pipeline

**Files:** Create `build_clubs.py`, `tests/test_build_clubs.py`, `docs/data/clubs/**`; modify `refresh_all.py` (after `build_series.py`), `tests/test_pipeline_order.py` if it lists steps.

**Produces:**
- `index.json`: `{season, seasons, current: [codes], clubs: [{c, f, l, n (seasons), gp, w, l_, ff, fi, ti, et (earlier titles count), a}]}` ordered titles, finals, Final Fours, wins.
- `{CODE}.json`: `{code, active, first, last, totals, earlier, story, best, seasons (Task 2 rows plus "top": best player by total PIR {code, name, pts, pir per game}), leaders, records, coaches (with name), players: {code: name} for story tokens}`.
- `{CODE}/{S}.json`: `{code, season, row, prev, next, series: [ids], roster: [{code, name, gp, gs, min, pts, reb, ast, stl, tov, blk, fg2, fg3, ft (pct or null), pir, impact, wins, shared}], stats: {key: {v, rank, teams}} for ortg drtg pace fg3_rate efg opp_efg tov_rate opp_tov_rate oreb_rate dreb_rate fta_rate opp_fta_rate, games: [{gc, date, phase, round, opp, home, pf, pa, won, ot, void, replay}]}`. `impact`/`wins` from `docs/data/impact/{S}.json`; `shared` = the player had two teams that season. `replay` = `docs/data/{S}/{gc}.json` exists.

- [ ] Tests first (small temp dirs, as in `tests/test_build_coaches.py`): files written and unchanged on a second run; a completed season without its CSV or coach codes exits 1 with nothing written; the current season without games or with an unknown phase warns and exits 0; missing standings leave `place` null; stale club and season files removed; every `best`, `prev`, `next` season has a file; roster points of a season add up to the team's points in all its games.
- [ ] Implement, wire the pipeline step "Building the club pages (story, seasons, records)", run it, record run time and total size (target: under 60 s, no file over 60 KB), commit code and data separately.

### Task 5: Shared rotation heatmap

**Files:** Create `docs/rotation-heat.js`; modify `docs/team.js`, `docs/team.html`, `tests/test_rotation*`/page tests as needed.

**Produces:** browser global `RotationHeatCard.mount(root, {team, season, picker: bool, note})` that builds the card inside `root` and returns after the first draw (root stays hidden when the club has no rotation data). Uses `RotationHeat` (`rotation-heat-core.js`).

- [ ] Take before screenshots of the Team page card (OLY, 390 and 1280 px), move the drawing, the season picker and the stale-result guards, take after screenshots: same look and behaviour (hover, tap, show all, season change, team change while loading). Commit `refactor: rotation heatmap shared by pages`.

### Task 6: `clubs.html`: list and club page

**Files:** Create `docs/clubs.html`, `docs/clubs-core.js`, `docs/clubs.js`, `tests/js/clubs-core.test.js`, `tests/test_clubs_page.py`; modify `docs/nav.js` ("Clubs", second in Teams).

**Produces:** `ClubsCore` (pure, Node-tested): `parseQuery(search) -> {team, season}` (upper-cases the team, only 4-digit seasons), `url(team, season)`, `listRows/sortRows/filterRows`, `finishText(finish)`, `storyHtml(text, deps)`, `chart(seasons) -> {bars, ticks}` with null gaps for missed seasons, `earlierText(list)`, `penaltyText(row, name)`.

- [ ] JS and page tests first: Review Focus lines 1 and 5; token filling escapes text; wording of finishes ("Champions", "Lost the final", "Final Four", "Playoffs", "Play-in", "Top 16", "Regular season", "Season stopped", "Expelled, results annulled", "In progress"); earlier titles ("Also champions in 1996, 2000, 2002 and 2007 (before our data starts)", SuproLeague marked).
- [ ] Build list and club page in the spec's order: header, tiles, story, best seasons, chart and table, greatest players, records, coaches. Best-season cards link to the team-season. Chart: inline SVG, finish marked by shape and label as well as colour, text alternative = the table. Load `frontend-design:frontend-design` for the look; it must still read as this site.
- [ ] Check in a browser at 390 and 1280 px: list, OLY, CSK, PRS, ORL, `?team=xxx`, `?team=oly`, `?team=OLY&season=2012-13`. Commit `feat: club pages`.

### Task 7: Team-season view

**Files:** Modify `docs/clubs.html`, `docs/clubs.js`, `docs/clubs-core.js` and their tests.

**Produces:** the page for `?team=&season=`: header, roster, team stats with league ranks, rotation (Task 5), best lineups (from `data/lineups/{S}.json`, up to 5 by possessions), games, as in the spec; `ClubsCore.statRows(stats)`, `gameRows(games)`, `lineupRows(file, team)`.

- [ ] Tests first: stat order and direction (defensive rating: lower is better, rank text "3rd of 24"), voided games labelled and struck through, annulled note on every 2021-22 page, "season total" mark for `shared` players, penalty note, no lineups -> no card.
- [ ] Build; check in a browser: OLY 2012, CSK 2021, BAR 2021, IST 2019, PAN 2022, OLY current season, ORL 2009, at both widths. Commit `feat: team-season pages`.

### Task 8: Links in, search, documentation

**Files:** Modify `docs/team.html/.js`, `docs/player.js`, `docs/coaches.js`, `docs/series.js`, `docs/nav.js`, `docs/about.html`, `CLAUDE.md`, `superpowers/feature-ideas.md`, tests.

- [ ] Team page header "Club history" link; Careers and Coaches season tables link the team to its team-season; Series page team names link to the team-season; nav search finds the clubs not in the current season (detail "Club · 2007–2013", -> club page; still works when the club index fails to load); current teams still go to team.html.
- [ ] About: feature entry and a Clubs method section (rating, best-season order, voided 2021-22 games and why Coaches differs, penalty, earlier titles with their sources, player totals), in the contents list. CLAUDE.md: page, files, pipeline step, `fetch_final_standings.py` in the rollover steps, `clubs.VOID` / `PENALTIES`. feature-ideas: Done entry; follow-ups: 2017 lineup-based files for game 14.
- [ ] Tests for each link and for About's section; full Python and JS suites. Commit `feat: links to the club pages, About and docs`.
