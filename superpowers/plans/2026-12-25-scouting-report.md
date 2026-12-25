# Scouting Report Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A page that shows, for any listed player and any current club, how he plays, where his role would sit, what usually lasts after a move and what happened to players who moved.

**Architecture:** `scouting.py` (pure) and `build_scouting.py` write `docs/data/scouting/` from box scores, shots and small committed per-season assist counts. The browser only looks up, places and words
(`scouting-core.js`, no DOM); `scouting.js` draws.

**Tech Stack:** Python/pandas/numpy, vanilla JS (UMD-style IIFE modules), inline SVG, pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-25-scouting-report-design.md`

## Global Constraints

- Static site, no build step, no new libraries; SVG, not Plotly. Shared helpers only for names, logos, links and cards (`PlayerNames`, `TeamLogos`, `PlayerLinks`, `ClubLinks`, `ClubUI`, `ErrorState`).
- Constants: `MIN_MINUTES = 150`, `MIN_BASKETS = 20`; lasting: `L_GAMES = 12`, `L_MINUTES = 240`, `L_BASKETS = 40`, `L_THREES = 50`; moves: `M_GAMES = 8`, `STAY_GAMES = 18`, `REGULAR = 20` minutes a game;
  `FIRST_CHECK = 2012`, a lasting row stays when 0.70 <= inside <= 0.90; `FEW_CASES = 30`.
- Lasting keys, in this order: `f3`, `reb36`, `ast36`, `asd`, `used`, `pts36`, `mpg`, `p3`.
- Copy: "would", never "will"; never fit, need, upgrade, good/bad signing, "can't create". The page says "A what-if for any player and club, not transfer news." Every share or median has its count beside it.
- No year hardcoded except `FIRST_CHECK` with its reason (`tests/test_no_hardcoded_season.py`). Spell "EuroLeague".
- Play-by-play in play order, never sorted by NUMBEROFPLAY (`tests/test_play_order.py`).
- Text at least 12px, tap targets 44px on phones, no sideways page scroll at 360px, light text style of the neighbouring pages. Escape everything put into HTML.
- Work only in `c:/Users/klalo/PycharmProjects/pythonProject-scouting` (branch `feat/scouting-report`). Python: `c:/Users/klalo/PycharmProjects/pythonProject/.venv/Scripts/python.exe`. Never push, merge or stash.
  The current season's `data_cache/player_games_2026.csv` and `data/shot_data_2026_2026.csv` are copied in and gitignored: never commit them.
- Commit messages end with `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.

## Review Focus

1. A second player is picked before the first one's file has arrived: the late answer must not overwrite the page (Task 3).
2. The player's own file fails to load: only part 1 shows the load error, the other parts stay (Task 3).
3. `?player=` with an unknown code, `?team=` with his own club or a club that is not current: ignored, the address is corrected (Task 3).
4. A player without a three-point try, free throw or birth date: no NaN in the files, a dash or nothing on the page (Tasks 2, 3).
5. The first weeks of a season, and the weeks after the rollover without games: last season's numbers with their label, or the finished season (Task 2).

---

### Task 1: Assisted baskets per season

**Files:**
- Create: `scouting.py`, `build_scouting.py` (only `--roles` part), `tests/test_scouting.py`, `data_cache/roles_{S}.json` (generated, every season)

**Interfaces:**
- Produces: `scouting.assisted(pbp) -> {code: [assisted, baskets]}` for one season's play-by-play in file order (codes without the leading `P`, stripped);
  `build_scouting.write_roles(season, cache_dir) -> bool` (changed?); `build_scouting.load_roles(season, cache_dir) -> dict`. CLI `build_scouting.py --all` rewrites every season's roles, the default run the current one.

- [ ] **Step 1: Failing tests in `tests/test_scouting.py`** on small frames (`Gamecode, CODETEAM, PLAYER_ID, PLAYTYPE`):
  - `test_an_assist_after_the_basket_counts`: `2FGM A`, `AS A` gives `[1, 1]`; also with one or two other rows in between; with three in between `[0, 1]`.
  - `test_not_assisted`: `AS` of the other team, `AS` after another basket (counts for that one), `AS` first row of the next game, `FTM` then `AS`: all leave the basket unassisted.
  - `test_an_assist_just_before_the_basket`: `AS A2`, `2FGM A1` gives `[1, 1]` for A1; not when the assist already belongs to the basket before it, is by the shooter, by the other team or two rows away.
  - `test_layups_and_dunks_are_baskets`: `LAYUPMD`, `DUNK`, `2FGM`, `3FGM` each count one; padded codes and play types (`'P009754   '`) are cleaned.
- [ ] **Step 2:** `python -m pytest tests/test_scouting.py -q` fails (no module).
- [ ] **Step 3:** Write `scouting.assisted` (one pass over arrays, as the rule in the spec) and the roles part of `build_scouting.py`. Read the same play-by-play file for the current season as `build_lineups.py` does, `data_cache/pbp_{S}.csv` for past ones,
  with only the four columns. Files with sorted keys through `build_onoff.write_if_changed`.
- [ ] **Step 4:** Tests pass. Run `build_scouting.py --all`; split the seasons over processes if it takes over a minute.
- [ ] **Step 5: Test on the committed data**, `test_roles_of_loyd`: 2021 `assisted / baskets` rounds to 0.20 with 105 baskets, 2025 to 0.58 with 118. Each season's assisted share of the league lies between 0.44 and 0.60, and 88% or more of its assists are matched.
- [ ] **Step 6:** Commit `feat: assisted baskets per season` with the roles files (`git add -f` only if ignored).

### Task 2: The page's data

**Files:**
- Modify: `scouting.py`, `build_scouting.py`, `refresh_all.py` (step 'Scouting Report' after 'Transfers'), `tests/test_pipeline_order.py`, `.github/workflows/refresh_data.yml` (`data_cache/roles_*.json` in `git add`)
- Create: `tests/test_build_scouting.py`, `docs/data/scouting/*.json` (generated)

**Interfaces:**
- Consumes: Task 1; `page_data.load_games/write_files`, `team_totals.frame`, `coach_pages.team_games`, `clubs.team_stats`, `clubs.open_season`, `fetch_birth_dates.load`, `projections.whole_age`, `shot_quality.prepare` (for which shot rows count).
- Produces, in `scouting.py`: `season_table(pg, roles) -> DataFrame` (one row per season and player: `season, player, team` (latest), `clubs` (number), `gp, min, made, mpg, pts, f3, reb36, ast36, asd, used, pts36, p3, efg, ftr, tov, oreb, dreb`);
  `listed(table, season) -> DataFrame` with `s` = the season of the numbers; `movers(table, last) -> DataFrame` of consecutive-season pairs; `lasting(pairs) -> [row]`; `after(pg, table, last) -> [row]`.
- `docs/data/scouting/index.json`:
  `{season, over, players: [{c, n, t, age, s, gp, mpg, pts, v: {asd, used, f3, efg, ftr}, p: {tov, oreb, dreb}, l: {s, v: {key: value}} | null}], clubs: {CODE: {fg3_rate|efg|tov_rate|oreb_rate|dreb_rate|fta_rate: [v, rank, teams]}},
  sd: {asd, used}, lasting: [{k, a, b, lo, hi, n, inside}], after: [{when: 'during'|'between', group: 'low'|'high', kind: 'moved'|'stayed', n, less, min: [median, lo, hi], pts: [median, lo, hi]}]}`.
  `p` = share of the other listed players he does better than (fewer turnovers per play used; higher rebound rates). `less` = how many scored less. `lasting` value next season = `a + b * now`, range from adding `lo`, `hi` (10th, 90th percentile of the misses).
  Shares with 3 decimals, others 1. Missing values are null.
- `docs/data/scouting/{code}.json`: `{c, seasons: [{s, t: [clubs], gp, mpg, asd: [assisted, baskets], lg: league share, shots: [[x, y, made]]}]}`, oldest first.

Definitions: `used` and the rebound rates use the team's totals of each game times `minutes / (team minutes / 5)`; offensive rebound rate = his / (team's offensive + opponents' defensive) while on court, defensive the mirror; `tov` = turnovers per play used;
`ftr` = free throws tried per shot tried, as the club's `fta_rate`.

- [ ] **Step 1: Failing tests in `tests/test_scouting.py`** on hand-made frames:
  - `test_used_and_rebound_rates_follow_minutes`: a player with a fifth of the team's minutes on court for all 40 and a fifth of its plays has `used == 0.2`; 20 minutes and the same count gives `0.4`.
  - `test_listed_uses_last_season_until_the_bar`: 149 minutes now and 400 last season → `s` = last season, club = this season's; 150 minutes and 20 baskets → this season; no game this season → not listed.
  - `test_pairs_need_consecutive_seasons_and_one_club`: a gap year, two clubs in a season, or 11 games leave no pair; same club → stayer, other → mover.
  - `test_lasting_recovers_a_line`: movers built as `next = 0.1 + 0.8 * now + noise` give `b` within 0.05; `p3` uses only pairs with 50 tries in both.
  - `test_a_row_that_misses_too_often_is_left_out`: with noise that doubles in the checked seasons `inside < 0.70`, no row.
  - `test_moves_during_a_season`: 8 games then 8 for another club counts; 7 does not; overlapping stints do not; stayers with 18 games are cut into halves (odd: the middle game in the second).
  - `test_no_nan`: a player without threes, free throws or birth date → `json.dumps(index, allow_nan=False)` passes, `p3` and `age` null.
- [ ] **Step 2:** They fail; **Step 3:** write the functions; **Step 4:** they pass.
- [ ] **Step 5: Failing tests in `tests/test_build_scouting.py`**, fixture as in `tests/test_build_projections.py`: keys as above; a second run changes no bytes; a player no longer listed loses his file; a completed season without box scores or roles exits 1 with nothing written;
  trouble with the current season keeps the old files and exits 0; without games of the current season `season` is the finished one and `over` true. On the committed files (skip where the season has moved on): 2026-27 Loyd (`009754`) has `v.asd` 0.68 and `v.f3` 0.61 to two decimals once 19 games are in;
  `after` for `during/high/moved` has at least 17 rows' worth (`n >= 17`) and, while the last completed season is 2025, `n == less == 17`; every listed player has a file; all lasting rows have 0.70 <= inside <= 0.90.
- [ ] **Step 6:** Write `build_scouting.py` (arguments `--cache-dir --data-dir --out --all`, exit rules of `build_projections.py`; shots from `data/shot_data_{S}_{S}.csv`, a season without that file only warns and leaves `shots` empty). Add the refresh step, the order test (after `fetch_shot_data.py`, `build_clubs.py`, `build_transfers.py`) and the workflow path.
- [ ] **Step 7:** Run on the real data. Report run time (target under 30 s for the default run), file sizes (index under 200 KB), which lasting rows stayed with `inside`, and the `after` rows. If the local box scores lack the latest game, say so rather than change a test's meaning.
- [ ] **Step 8:** Commit `feat: data for the Scouting Report page` with the generated files.

### Task 3: The page

**Files:**
- Create: `docs/scouting.html`, `docs/scouting.js`, `docs/scouting-core.js`, `tests/js/scouting-core.test.js`, `tests/js/scouting-page.test.js`, `tests/test_scouting_page.py`
- Modify: `docs/nav.js` (Players menu, "Scouting Report" after Compare)

**Interfaces:**
- Consumes: the two file shapes of Task 2.
- Produces: `ScoutingCore = { parse(search, index) -> {player, team}, url({player, team}), clubsFor(index, player), nearest(index, player, team, n = 2), beside(index, player, team), lasting(index, player), after(index, player), court(season), seasonLabel }`.
  - `nearest`: the club's other listed players by distance on `asd` and `used`, each divided by `sd`; ties by name.
  - `beside`: six rows `{key, label, club, rank, teams, own | place}`, worst club rank first; `own` for threes, eFG and free throws, `place` text for the rest ("more than 8 in 10 listed players"; under 1 in 10: "fewer than 1 in 10").
  - `lasting`: rows `{key, label, now, lo, hi}` in the fixed order, shares cut to 0-100%, others at 0; `null` without `l`.
  - `after`: the four rows (both kinds of move, moved and stayed) of his minutes group, `few` = n under 30.
  - `court`: the three-point line's radius and corner distance for the season (values as `shot_quality.line_cm`).

- [ ] **Step 1: Failing tests in `tests/js/scouting-core.test.js`** for each function above on a small index, with: unknown player → `{player: null}`; his own club or a club not in `clubs` → `team: null`; a club with one listed player → one name; `p3` null → its lasting row left out; a value of 0 is shown as 0, not a dash.
- [ ] **Step 2:** Fail; **Step 3:** write the core; **Step 4:** pass (`node --test tests/js/scouting-core.test.js`).
- [ ] **Step 5: Failing tests in `tests/js/scouting-page.test.js`** with `page-harness.js`:
  - no parameters: the league role map, no pairing, no player file asked for;
  - player only: parts 1, 4, 5 and the map without club names; player and club: all five parts, club players named, "closest to" sentence with two names;
  - `?team=` his own club: ignored and the address corrected; index fails: `ErrorState.loadFailed`; player file fails: parts 2 to 5 still there;
  - two quick picks: the page shows the second player when the first file arrives last;
  - numbers from last season: the label "2025-26 numbers" (from the data, not typed) is shown; a player without `l`: numbers without ranges and "needs 12 games, 240 minutes and 40 baskets".
- [ ] **Step 6: `tests/test_scouting_page.py`**: shell and script order as `tests/test_transfers_page.py`; nav entry; the "not transfer news" sentence; a word test over the three files: no `\bwill\b`, `upgrade`, `good signing`, `bad signing`, `perfect fit`, `\bneeds? (him|a)\b`, `can't create`.
- [ ] **Step 7:** Write the page from `projections.html`'s shell. Search field as on the On/Off or Compare page (`PlayerNames.matches`), club menu styled as the other pages' menus. Role map: SVG, circles 24px tap area at least on phones for named players, names placed without overlaps, league dots pale,
  the player in the accent colour with his logo's club named in text; every dot has a `<title>`; without a player a click or tap picks one, and the search field is the keyboard way. Shot map: made filled, missed open, season buttons (select on phones). Bars as HTML rows. Part 4 as a small range bar per row with the numbers in text.
- [ ] **Step 8:** All JS tests and the page tests pass. Open the page with a local server in headless Chrome at 1280 and 375 wide (iframe for 375) for Loyd/Olympiacos, a centre, and no parameters; look at the pictures and fix overlaps.
- [ ] **Step 9:** Commit `feat: Scouting Report page`.

### Task 4: Links and documentation

**Files:**
- Modify: `docs/player.js` (and its test), `docs/about.html`, `CLAUDE.md`, `superpowers/feature-ideas.md`, `superpowers/specs/2026-12-25-scouting-report-design.md` (roles file holds two numbers), `tests/test_scouting_page.py`

**Interfaces:**
- Consumes: `docs/data/scouting/index.json` `players[].c`; `about.html#scouting` as anchor for the page's "How it works" link.

- [ ] **Step 1: Failing tests:** on Careers a listed player gets one link "What would he bring to another club?" to `scouting.html?player={code}`, others none, and the page reads the same when the index fails; About has the entry in its contents and links to the page;
  About's quoted figures equal the committed index (`inside` per row, `during/high` moved and stayed, `n`), checked only while About's stated last season is the last completed one (as `tests/test_about_projections.py`).
- [ ] **Step 2:** Fail; **Step 3:** write: the link asks for the index only on Careers and after the page is drawn. About: what the page is and isn't, the five parts, listed players, the assisted rule and its limits, the range method with its check, the move figures, why there is no score.
  CLAUDE.md: pipeline line, page list, a Key Data Files entry for `docs/data/scouting/` and `data_cache/roles_{S}.json`, rollover step (after the final: `build_scouting.py --all`, commit `roles_{prev}.json`, update About). `feature-ideas.md`: Done entry.
- [ ] **Step 4:** Pass, then the full suites: `python -m pytest tests/ -q` and `node --test tests/js/*.test.js` (run at the same time).
- [ ] **Step 5:** Commit `docs: Scouting Report in About, Careers and CLAUDE.md`.

## After the tasks (the lead)

Final whole-branch review; ten random pairings on phone and desktop plus a centre, a two-club player and one with last season's numbers; compare Loyd with Olympiacos against the written report; show the owner pictures. No merge or push without the owner's word.
