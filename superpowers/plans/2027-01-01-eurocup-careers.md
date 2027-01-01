# EuroCup on the Careers Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A player's Careers page shows that player's EuroCup seasons since 2002-03 in a table of its own, and no EuroLeague number changes.

**Architecture:** `fetch_eurocup.py` stores every EuroCup box score per season in `data_cache/eurocup/`. `eurocup.py` reads the folder, joins our own `F…` codes to the league's and makes the season rows with `player_pages.box_season_row`. `build_player_pages.py` adds them as the key `eurocup` while it writes `docs/data/careers/{code}.json`, after everything else is computed. `docs/player.js` draws the card.

**Tech Stack:** Python (pandas, requests), vanilla JS, pytest, node:test. No new dependency.

**Spec:** `superpowers/specs/2027-01-01-eurocup-careers-design.md`

## Global Constraints

- Work on the local branch `feat/eurocup-careers`. No merge, no push. Never stage `data/shot_data_2026_2026_fetched.json` or `data_cache/player_games_2026_fetched.json`.
- EuroCup never enters `player_career_stats.json`, `records.json`, `player_index.json`, `search_index.json`, `docs/data/finder/`, `docs/data/players/` or any other file than `docs/data/careers/{code}.json`, and there only under the key `eurocup`.
- No year typed in a script: `season_config` has the seasons. Add `FIRST_EUROCUP_SEASON = 2002` and `EUROCUP_SEASONS` there. No year typed in `player.js` either: take the first season and the ULEB Cup's last season from constants in `docs/constants.js`.
- Spelling: "EuroCup", "ULEB Cup", "EuroLeague".
- The path lists of the cache steps in `.github/workflows/refresh_data.yml` stay exactly as they are.
- Requests: header `User-Agent: stats-client/1.0`, a pause of 1 second before each, stop at once on 401 or 403. Nothing about the owner or the project in a request.
- Other sessions' rules hold: no bare `git stash`, stop only programs you started.

## Review Focus

- A EuroCup game with the same season and game number as a EuroLeague game in `player_games.NO_TIME`, `LINE_FIXES`, `SCORE_DIFFERENCES` or `FORFEITS`: the EuroLeague's fix must not touch it (Task 1).
- The nightly fetch fails, or a finished season's file is missing: the published EuroCup tables stay (Tasks 1 and 2).
- A player with two EuroCup clubs in one season: one row, both names (Task 2).
- A player with a EuroLeague career and a EuroCup registration but no minute there: no card, no shortcut (Tasks 2 and 3).
- A player whose EuroCup season is the one being played, with a null percentage (no attempts): a dash, not "null" or 0 (Task 3).

---

### Task 1: The box scores

**Files:**
- Create: `fetch_eurocup.py`, `tests/test_fetch_eurocup.py`
- Modify: `season_config.py`, `player_games.py` (`game_rows`), `refresh_all.py`, `.github/workflows/refresh_data.yml` (the `git add` line only), `tests/test_pipeline_order.py`

**Interfaces:**
- Consumes: `player_games.v2_box(payload)`, `player_games.game_rows(...)`, `player_games.COLUMNS/DTYPES`, `incremental_fetch.fetch_missing_games`, `fetch_game_info.fetch` as the model for reading a games list page by page.
- Produces:
  - `season_config.FIRST_EUROCUP_SEASON`, `season_config.EUROCUP_SEASONS` (list, first season to `CURRENT_SEASON`).
  - `player_games.game_rows(box, season, gamecode, context, fixes=True)`: with `fixes=False` neither `NO_TIME` nor `LINE_FIXES` applies. `CODE_FIXES` always applies: it joins two codes of one person, whatever the competition.
  - `data_cache/eurocup/player_games_{S}.csv` (`COLUMNS`), `clubs_{S}.json` (`{code: name that season}`) and, for the current season, `player_games_{S}_fetched.json`.
  - `fetch_eurocup.fetch_season(season, cache_dir='data_cache', get=None, sleep=time.sleep) -> list[int]` = the games that failed.
  - Command line: `python fetch_eurocup.py` (current season) and `--from S --to S` (by hand).

- [ ] **Step 1: Failing tests** in `tests/test_fetch_eurocup.py`, with a fake `get` (no network):
  - `test_rows_of_a_game`: a payload of two players a side gives `COLUMNS`, `team`/`opp`/`home`/`won` right, date, phase (`phaseType.code`) and round from the games list, and no row for a player without minutes.
  - `test_a_wrong_total_is_refused`: players' points that miss the team's total, or a score other than the games list's: the game is in the returned list and has no rows.
  - `test_the_euroleagues_fixes_stay_out`: season 2007, game 32, player `LGQ` with 00:00 gets no row (`NO_TIME` would give one); every key of `LINE_FIXES` likewise leaves the player's code alone.
  - `test_a_failed_list_keeps_the_file`: the games list fails or is short of its own `total`: files unchanged, `main()` returns without an error exit.
  - `test_no_file_shrinks`: a list with fewer played games than the stored file changes nothing.
  - `test_club_names_are_the_seasons`: `DYR` is "BC Triumph Lyubertsy" in one season's file and "Zenit St Petersburg" in another's.
  - `test_refused_stops`: a 403 ends the run with no further request.
- [ ] **Step 2:** `.venv/Scripts/python.exe -m pytest tests/test_fetch_eurocup.py -q` fails (no module).
- [ ] **Step 3:** Implement. Trouble never gives a non-zero exit in the nightly form (`fetch_game_info.py` is the model); with `--from` it exits 1 and lists the failed games.
- [ ] **Step 4:** Pipeline: step "Fetch EuroCup" right after "Fetch Game Info"; `data_cache/eurocup/` in both `git add` lists (phase 5 of `refresh_all.py` and the workflow). Test `test_eurocup_is_fetched_before_the_player_pages_and_committed` in `tests/test_pipeline_order.py`, which also pins that neither cache step's `path` names `eurocup`.
- [ ] **Step 5:** The tests pass, also `tests/test_player_games.py`, `tests/test_fetch_player_games.py`, `tests/test_no_hardcoded_season.py`.
- [ ] **Step 6:** Try one real season: `python fetch_eurocup.py --from 2012 --to 2012`; 157 games, none failed. Then commit the code. **Do not fetch the other seasons: the controller runs them in the background, in two parts.**

**Controller, after the review of Task 1:** fetch all seasons in two processes, about 50 minutes. Then check every season: games = played games of the list, points and score equal, minutes a whole game, games of 2021-22 with Lokomotiv Kuban kept. Failed games: ask again once, then look at each and write the reason in the ledger. Commit the data.

---

### Task 2: The season rows in the career files

**Files:**
- Create: `eurocup.py`, `data_cache/eurocup/same_person.json`, `tests/test_eurocup.py`
- Modify: `build_player_pages.py` (`build`, `_write_careers`), `docs/data/careers/*.json` (rebuilt)

**Interfaces:**
- Consumes: Task 1's files; `player_pages.box_season_row(games, season, team_names)`; `fetch_player_career_stats.career_summary(seasons)`.
- Produces:
  - `eurocup.careers(cache_dir, aliases=None) -> dict | None`: our code -> `{'seasons': [rows, newest first], 'career': {...}}`; None when the folder or the file of a finished season is missing (a message names it).
  - `same_person.json`: `{our F code: {"code": league code, "name": ..., "born": "YYYY-MM-DD", "why": "name and birth date" | the second source}}`.
  - In `docs/data/careers/{code}.json`: `eurocup: {seasons, career}`, absent without a EuroCup game.

- [ ] **Step 1: Save what is published now**, for Step 6: a copy of `docs/data/careers`, `players`, `finder`, `current/records.json`, `player_index.json`, `current/search_index.json` and `current/player_career_stats.json` outside the repository, from a build on this commit's own inputs.
- [ ] **Step 2: Failing tests** in `tests/test_eurocup.py`:
  - On made-up files in `tmp_path`: two clubs in one season give one row, `team_code` "AAA;BBB", names joined with " / "; a season row's averages are sums over games with playing time; a joined `F` code gets the other code's games; an alias of `build` is followed; a missing finished season gives None; a missing current season does not.
  - On `build()` with such a folder: a player with EuroLeague games has `eurocup`; one with EuroCup games only gets no file; `records.json`, the index and the Finder are the same bytes as from a build without the folder; with the folder gone, a career file that had `eurocup` keeps it.
  - On the published data: every career without `eurocup` equals the player's object in `player_career_stats.json`; no player has two rows for one season; each `career.gp` is the sum of its rows; every code of `same_person.json` is a career file and is not used twice.
- [ ] **Step 3:** They fail. **Step 4:** Implement; `_write_careers` is the only place that adds the key.
- [ ] **Step 5: `same_person.json`.** Birth dates: `data_cache/fiba/people.json` and `data_cache/suproleague/people.json` (`born`) against the EuroCup lists saved in `.superpowers/sdd/league_extra/raw/U*_people.json`. Full name (any order, no accents) and the same date: expected 62 (an earlier count of 73 had 11 people twice). Same date and part of the name: 17; enter one only when its clubs or a second source in the repository prove it, and write the proof in `why`. Different people share birth dates and family names (Jonathan and Corey Crowder, John and Chandler Thompson): a doubtful one stays out and is named in the report. (The final review added ten with a second source: 79 in all.)
- [ ] **Step 6:** Run `build_player_pages.py` and compare with Step 1: every file is the same bytes, the career files too once `eurocup` is taken out. Report how many careers have the key (at most 2,067), the longest, and five of them checked by hand against the box scores.
- [ ] **Step 7:** `tests/test_eurocup.py`, `test_build_player_pages.py`, `test_early_careers.py`, `test_fiba_players.py`, `test_supro_players.py` pass. Commit code and data.

---

### Task 3: The card, About and the notes

**Files:**
- Modify: `docs/player.js`, `docs/player.html` (style only), `docs/career-jumps.js`, `docs/constants.js`, `docs/about.html`, `superpowers/reference/sources.md`, `players.md`, `frontend.md`, `season-rollover.md`, `superpowers/feature-ideas.md`, `superpowers/ui-ux-backlog.md`
- Create: `tests/js/player-eurocup.test.js`, `tests/test_about_eurocup.py`

**Interfaces:**
- Consumes: `player.eurocup` from Task 2.
- Produces: `<div class="card" id="eurocup-card">` right after `#seasons-card`; `CARDS` gets `['eurocup-card', 'EuroCup']` after Seasons.

Exact words:
- Heading: `EuroCup`
- Under it: `Europe’s second competition. Not part of the career totals above or of any record on this site.`
- Last row: `EuroCup` in the first column, a dash under Team.
- Note, when a season is from the ULEB Cup's years: `Called the ULEB Cup until 2007-08. Our data starts in 2002-03.` Otherwise only when the first season shown is the first of our data: the second sentence. Both years from the constants.

- [ ] **Step 1: Failing tests** in `tests/js/player-eurocup.test.js` (page-harness.js): the card with rows newest first and the total row; the tabs change the columns of both tables and a sort of the season table leaves the EuroCup rows alone; the club is text without a link and its name is escaped; a null figure is a dash; the season being played is marked; without `eurocup` no card and the shortcut goes; the career row, the hero and the saved image give the same figures with and without `eurocup`; the ULEB Cup note only where it belongs.
- [ ] **Step 2:** They fail. **Step 3:** Implement. Share the row and cell code of `buildTable`; no second copy of it. The table has a caption or label for screen readers and scrolls inside its card (`scroll-x`).
- [ ] **Step 4:** About: a short part "EuroCup seasons" beside the other Careers text: what the table is, since when, that it counts nowhere else, that the SuproLeague and the 1990s count because they were the top competition, where the data is from. `tests/test_about_eurocup.py` pins those five facts and the first season against `season_config`.
- [ ] **Step 5:** Notes: `sources.md` (the folder, how to fetch it again, the failure rules, `same_person.json`), `players.md` (the key and that nothing else has it), `frontend.md` (the card), `season-rollover.md` (nothing to do by hand; the last season's file stays), idea list and backlog ("built 2027-01-01 on `feat/eurocup-careers`, not published").
- [ ] **Step 6:** Look at the page at 360 px and 1280 px for four players: the most EuroCup seasons, one season, none, and one joined `F` code. No sideways scroll of the page, no console error.
- [ ] **Step 7:** All Python and JavaScript tests pass. Commit.

---

## After the tasks

One review of the whole branch, one round of fixes, one re-check. Then a report to the owner with every ruling; merge and push only when the owner says so.
