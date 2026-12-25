# Local Players Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A page that shows how much of the EuroLeague is played by players born in their club's country, for every club and season since 2007-08.

**Architecture:** `fetch_birth_dates.py` keeps the countries from the player list it already downloads (`data_cache/origins.json`). `origins.py` holds the country tables, `local_players.py` (pure) and `build_local_players.py` write `docs/data/local_players/`. The browser only selects and draws (`local-players-core.js`, `local-players.js`).

**Tech Stack:** Python/pandas, vanilla JS (IIFE modules), inline SVG, pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-24-local-players-design.md`

## Global Constraints

- Static site, no build step, no new libraries; SVG, not Plotly. No new requests to the league.
- Reuse `clubs.season_rows`, `clubs.open_season`, `coach_pages.still_playing`, `page_data.load_games/write_files`, `ClubsCore`, `ClubUI`, `ClubLinks`, `SeasonLinks`, `PlayerLinks`, `PlayerNames`, `TeamLogos`. No second definition of finishes or names.
- Read `player_games_{S}.csv` with `player_games.DTYPES` (codes like `000126` are text).
- Share = local minutes / minutes of players with a known country, 3 decimals. The current season needs 95% of its minutes known.
- No year hardcoded (`tests/test_no_hardcoded_season.py`).
- Spell "EuroLeague". Words: "local players", "born elsewhere"; never "foreigners", never "homegrown"; no claim that a share is good, bad or explains results.
- Text at least 12px; tap targets 44px on phones; works at 360px width without sideways page scroll.
- Plain, short English in UI and comments, in the style of the neighbouring files. Escape everything put into HTML.
- Python: `.venv/Scripts/python.exe`. Work on branch `feat/local-players` in the main checkout. Leave `analysis/` alone. Commit messages end with a `Co-Authored-By:` line for your model.

## Review Focus

1. A traded player with two clubs in one season: his minutes count for each club separately (Task 1).
2. The refresh runs before the league lists a new player: his minutes are unknown, not "born elsewhere"; far too many unknown keeps the old files (Task 1).
3. A blank country in a later answer must not wipe a known one (Task 1).
4. `?season=1999&team=XXX`, and a club that did not play the chosen season: valid page, no error (Task 2).
5. Between the rollover and the first game: no open season; the page shows the latest finished one, without "so far" (Tasks 1, 2).

---

### Task 1: Countries and data builder

**Files:**
- Modify: `fetch_birth_dates.py`, `tests/test_fetch_birth_dates.py`, `refresh_all.py` (step 'Local Players' after 'Starts', and the `--commit` folder list), `.github/workflows/refresh_data.yml` (`git add` of `data_cache/origins.json`), `tests/test_pipeline_order.py`
- Create: `origins.py`, `local_players.py`, `build_local_players.py`, `tests/test_origins.py`, `tests/test_local_players.py`, `tests/test_build_local_players.py`, `data_cache/origins.json`, `docs/data/local_players/*.json` (generated)

**Interfaces:**
- Consumes: `clubs.season_rows(tg, {}, CURRENT_SEASON, playing)` for finishes, as in `build_starts.py`.
- Produces: `origins.load(path=PATH) -> {code: (birth | None, nat | None)}` normalised codes; `origins.clean(code) -> str | None`; `origins.COUNTRIES {code: name}`; `origins.CLUBS {club: set of country codes}`;
  `local_players.tag(pg, people) -> DataFrame` (rows with minutes, columns `birth`, `nat`, `local`, `local_nat`); `local_players.index(...)`, `local_players.season_file(tagged, season) -> dict`; the file shapes in the spec.

- [ ] **Step 1: Failing fetch tests**: one request a season still; `origins.json` gets `{name, birth, nat}` for every person with a code, also without a usable birth date; a changed country is corrected; a blank one keeps the known; a second run rewrites nothing; a failed request leaves both files; trouble with one file does not stop the other; existing birth-date tests stay green unchanged where possible (the origins path is an argument, so tests never write into `data_cache/`).
- [ ] **Step 2:** Write it in `fetch_birth_dates.py`; update its docstring.
- [ ] **Step 3:** Run `fetch_birth_dates.py --all` once (rate limits: it waits patiently). `birth_dates.json` should change little or not at all; look at the diff.
- [ ] **Step 4: Failing tests in `tests/test_origins.py`**: merges of the spec, `YUG` and blanks -> None, `'UK '` with its space; on the committed data: every code in `origins.json` after cleaning has a name in `COUNTRIES`, every club in the box scores of every season has an entry in `CLUBS`, birth known for at least 98.5% of the minutes of every completed season.
- [ ] **Step 5:** Write `origins.py`. Check odd or rare codes against the names the league gives (`birthCountry.name`) before naming them. Short names as on the site: "USA", "Türkiye", "Great Britain", "DR Congo", "North Macedonia", "Czechia".
- [ ] **Step 6: Failing tests in `tests/test_local_players.py`** on small hand-made frames: shares by minutes and points; unknown birth out of the denominator but in `unknown`; a player with two clubs; Monaco with a French-born player is local; league share weights by minutes; steady clubs (all seasons but one yes, two missing no); places with a tie (1, 2, 2, 4); origins add up to 1; a player local by nationality only is in the season file with both countries; order by minutes, then code.
- [ ] **Step 7:** Write `local_players.py`.
- [ ] **Step 8: Failing tests in `tests/test_build_local_players.py`**, fixture as in `tests/test_build_starts.py`: files and keys; second run changes no bytes; the failure rules of the spec, one test each; `open` null once the current season has a champion or has no games. On the committed data: every season in `season_pages/index.json` has a file; 2010-11 Zalgiris over 60%, Dubai 0; the trend equals a direct sum over the CSVs for two seasons.
- [ ] **Step 9:** Write `build_local_players.py` after `build_starts.py`; refresh step, workflow line, order tests.
- [ ] **Step 10:** Run on the real data (seconds, not minutes), look at the numbers and sizes, run the new tests with `tests/test_pipeline_order.py tests/test_no_hardcoded_season.py tests/test_fetch_birth_dates.py`.
- [ ] **Step 11:** Commit `feat: birth countries and local players' share of minutes`.

### Task 2: The page

**Files:**
- Create: `docs/local-players.html`, `docs/local-players-core.js`, `docs/local-players.js`, `tests/js/local-players-core.test.js`, `tests/js/local-players-page.test.js`, `tests/test_local_players_page.py`
- Modify: `docs/nav.js` (History, after "Greatest Teams"), `tests/js/nav.test.js` if it lists the menu

**Interfaces:**
- Consumes: the two file shapes in the spec.
- Produces: global `LocalPlayersCore` with `parseQuery(search, index)`, `url(season, team)`, `clubRows(index, season)`, `clubLine(index, team)`, `originRows(index, season)`, `mostLocal(index, n)`, `champions(index)`, `trendText(index)`, `placeText(row)` = "53% of minutes, 1st of 20" (Task 3 uses `url` and `placeText`).

- [ ] **Step 1: Failing core tests** for each function: wrong query values fall back; `clubRows` in place order; `originRows` gives ten and "N other countries", with the first season's share (0 when absent); `mostLocal` without the open season; `champions` newest first, 2019-20 absent; `trendText` true for a rising trend too (no fixed "fell"), "so far" only for an open season.
- [ ] **Step 2:** Write `local-players-core.js`.
- [ ] **Step 3: Failing page tests** with `tests/js/page-harness.js`, as in `starts-page.test.js`: cards in the spec's order; season and club menus change table, players, bars and address; a club absent in the chosen season says so and lists none; a season file that fails leaves the rest of the page; markup is escaped; the player born elsewhere shows "born in Cyprus"; the unknown list is folded.
- [ ] **Step 4:** Write the page after `starts.html`/`starts.js` (prefix `lp-`, chart drawn at the box's width, `role="img"` with a label, names at the line ends, the clubs' and players' names through the shared helpers). One season menu for cards 2 to 4, repeated state in the address.
- [ ] **Step 5:** `tests/test_local_players_page.py` after `tests/test_starts_page.py` (head, nav, script order).
- [ ] **Step 6:** Look at it at 360, 768 and 1280 px in a browser: default, `?season=2010&team=ZAL`, `?season=2026&team=DUB`, `?season=2023&team=MCO`, a wrong address. Screenshots in the workspace.
- [ ] **Step 7:** Commit `feat: Local Players page`.

### Task 3: Clubs line, About and notes

**Files:**
- Modify: `docs/clubs.js`, `docs/clubs.html`, `tests/js/clubs-page.test.js`, `docs/about.html` (`#local-players`, in the style of `#starts`), `CLAUDE.md` (phase 1 note on `origins.json`, phase 2 line, Pages, Key Data Files, rollover step 4: a new club needs a country in `origins.py`; quoted About figures), `superpowers/feature-ideas.md` (Homegrown index moves to Done), `tests/test_local_players_page.py` (About figures against the data)

- [ ] **Step 1: Failing test**: a team-season shows "Local players: 53% of minutes, 1st of 20" linking to the page with season and team; without the file, or without the club's row, no line and no error.
- [ ] **Step 2:** Fill it in after the page is drawn, as `fillPlace` does.
- [ ] **Step 3:** About: what local means, both numbers, Monaco, one nationality per player, unknown players, the trend with the seasons it names, the steady clubs. Figures come from finished seasons, each with its season named, and a test recomputes them from `index.json`.
- [ ] **Step 4:** CLAUDE.md and feature-ideas.md.
- [ ] **Step 5:** Commit `docs: Local Players in About and CLAUDE.md` (the clubs line may be its own commit).
