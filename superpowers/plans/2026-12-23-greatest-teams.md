# Greatest Teams Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A page that ranks every finished team-season since 2007-08, lets visitors match any two of them, and shows the most surprising champions.

**Architecture:** `greatest_teams.py` (pure functions on the rows and ratings of `clubs.py`) and `build_greatest_teams.py` (one JSON file, same loading and
failure rules as `build_clubs.py`). `docs/greatest-teams.html` + `greatest-teams-core.js` (pure, Node-tested) + `greatest-teams.js` (DOM), built on
`club-ui.js`, `clubs-core.js` and `club-ui.css`. One line on the team-season pages links to it.

**Tech Stack:** Python 3, pandas, numpy, pytest; vanilla JS, `node --test`.

**Spec:** `superpowers/specs/2026-12-23-greatest-teams-design.md` (read it whole; its Method, page and data sections are binding).

## Global Constraints

- Work in this worktree only, branch `feat/greatest-teams`. Python: `C:/Users/klalo/PycharmProjects/pythonProject/.venv/Scripts/python.exe`. Don't push,
  don't touch `analysis/`, don't commit `data_cache/player_games_2026_fetched.json`.
- The competition is spelled "EuroLeague" (`tests/test_league_spelling.py`).
- No hardcoded current season (`tests/test_no_hardcoded_season.py`); fixed historical seasons only through constants (`clubs.LAST_TOP16` = 2015 is the
  end of the old era).
- Seasons are start years in data and addresses, shown as "2012-13". JSON through `page_data.write_files` / `build_onoff.write_if_changed`.
- Rating, rank, record and finish come from `clubs.py`, never computed a second time; they equal the club pages for every row.
- Bonus: title 4, lost final 2, `ff` 1, everything else 0. Order: score, strength, newer season; unrounded values decide.
- Team names from `TEAM_NAMES` (`docs/constants.js`), team links via `docs/club-links.js`, logos via `docs/team-logos.js`. Text colours use the `--text-*`
  tokens. No text under 11px. Controls 44px high on phones; no sideways page scroll at 390px; contrast 4.5:1.
- Plain wording; every number computed; "since 2007-08" wherever "best", "most" or "highest" is claimed across seasons; differences between seasons are
  never presented as fact ("fun estimate").
- Tests don't pin current-season numbers and don't fail by themselves when games are played or a season changes.
- Commit messages end with `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.

## Review Focus

- The current season gets a champion: all its teams join at once and `now` becomes null; teams already out before that do NOT join early. (Task 1)
- Rollover: the current season has no games yet: `now` is null, the list is unchanged, nothing fails; before 5 games each a team is not in `now`. (Tasks 1, 2)
- 2019-20 has no bonus and says "Season stopped"; the expelled clubs of 2021-22 are nowhere, also not among "the seven best others". (Tasks 1, 2)
- Bad or half addresses (`?team=XXX`, `?a=OLY-1999`, `?a=OLY-2011` alone, `?a=x&b=x`, the same team-season twice) give a usable page. (Task 2)
- `greatest_teams.json` missing or slow: the team-season page reads as before; the page itself shows its load error. (Task 2)

---

### Task 1: Numbers and file

**Files:** Create `greatest_teams.py`, `build_greatest_teams.py`, `tests/test_greatest_teams.py`, `tests/test_build_greatest_teams.py`,
`docs/data/greatest_teams.json`. Modify `refresh_all.py` (Phase 2, right after `build_seasons.py`, like its neighbours).

**Interfaces:**
- Consumes: `clubs.ratings`, `clubs.season_rows(tg, standings, current, playing)` (rows with unrounded `rating`, `rank`, `teams`, `w`, `l`, `gp`, `finish`),
  `clubs.open_season(tg, current)`, `clubs.counted`, `clubs.RIDGE`, `page_data.load_games`, `page_data.load_standings`, `page_data.write_files`,
  `coach_pages.team_games/add_coaches/still_playing`.
- Produces, in `greatest_teams.py`:
  - `BONUS = {'title': 4, 'final': 2, 'ff': 1}`, `OTHERS = 7`, `MIN_GAMES = 5`
  - `strengths(rows) -> {(season, team): float}`: rating minus the mean of the `OTHERS` highest ratings of the other teams of that season (all others
    when there are fewer; a season with one rated team gives none); rows without a rating are left out everywhere
  - `margin_sd(tg, seasons) -> float`: root mean square of the leave-one-out residuals over those seasons, one row per game: expected margin from a
    ridge fit without that game (closed form `e / (1 - h)`; one row per game means ridge `clubs.RIDGE / 2`), home edge as in `clubs.ratings`
  - `ranked(rows, strength, without) -> [row]` and `now(rows, strength, ranked_rows, season) -> {season, teams} | None`, in the shape of the spec's Data section
- Produces: `docs/data/greatest_teams.json`, read by Task 2.

- [ ] **Step 1: Failing tests** in `tests/test_greatest_teams.py`, on small made-up rows, with these assertions:
  - strength of the best and of the ninth team against hand-computed means; an expelled/unrated row changes nobody's strength; 3-team season works
  - a title adds 4, a lost final 2, `ff` 1, `po`/`ts`/`rs`/`pi`/`stopped` 0
  - order: equal score -> higher strength first; equal both -> newer season first; two values equal at two decimals but not unrounded keep the unrounded order
  - `a` and `b` are 1..n without gaps, `b` follows strength alone
  - the season `without` is in no ranked row although some of its teams have a finish; with a champion it is ranked and `now` is None
  - `now`: only teams with `gp` >= 5; `b` = 1 + number of ranked rows with a higher strength; no games -> None; no team with 5 games -> None
  - `margin_sd` equals a brute-force refit without each game (via `clubs.ratings` on `tg` minus that game, home edge held fixed) on a small season to 1e-9
- [ ] **Step 2:** run them, see them fail on the missing module.
- [ ] **Step 3:** implement `greatest_teams.py`.
- [ ] **Step 4: Failing tests** in `tests/test_build_greatest_teams.py` (model: `tests/test_build_seasons.py`): keys and types as in the spec; every row's
  record, finish, rank and teams equal `docs/data/clubs/{T}/{S}.json`'s `row` and `st` agrees with its rounded ratings within 0.02 (real committed data,
  completed seasons); the ten places and values listed at the end of the spec's Method section, plus PAN 2008 = 24, OLY 2012 = 39, OLY 2011 = 56,
  IST 2019 = 23 AMONG SEASONS UP TO 2025; `sd` between 11 and 12.5; a completed season without box scores -> exit 1, file untouched; the current
  season's lost box scores -> exit 0, file untouched; a second run rewrites nothing; deterministic bytes; missing standings only warn.
- [ ] **Step 5:** implement `build_greatest_teams.py` (docstring in the style of `build_seasons.py`; prints one summary line), add it to `refresh_all.py`, run it.
  `sd` uses the completed seasons only. It writes ONE file into `docs/data/`: `write_files` removes stale files in its folder, so never point it at
  `docs/data`; use `write_if_changed`.
- [ ] **Step 6:** full suites green (pytest in 4 parallel groups, node beside them); commit `feat: strength and score of every team-season`.

### Task 2: The page, its links, About

**Files:** Create `docs/greatest-teams.html`, `docs/greatest-teams.js`, `docs/greatest-teams-core.js`, `tests/js/greatest-teams-core.test.js`,
`tests/js/greatest-teams-page.test.js`. Modify `docs/nav.js` (History, after "Greatest Players"), `docs/clubs.js` (line on team-season pages), `docs/about.html`
(section and contents), `CLAUDE.md` (pages list, Phase 2 list, data file entry), `superpowers/feature-ideas.md` (Later -> done), `README.md` only if it lists pages.

**Interfaces:**
- Consumes: `docs/data/greatest_teams.json` (Task 1), `ClubsCore` (`season`, `signed`, `ordinal`, `wl`, `finishText`), `ClubUI`, `ClubLinks`, `ErrorState`.
- Produces in `greatest-teams-core.js` (global `GreatestTeamsCore`, exported in Node):
  - `parseQuery(search, data) -> {by: 'score'|'strength', team: code|null, era: null|'old'|'new', a: 'OLY-2011', b: 'PAN-2023'}`: invalid values fall back
    to the default one by one; default pair OLY-2011 and PAN-2023
  - `query(state) -> string`: only what differs from the default, so the plain page has a clean address; `parseQuery(query(s))` gives `s` back
  - `list(data, state) -> rows` with `place` (all-time place for the chosen order), filtered
  - `odds(a, b, sd) -> [pa, pb]` whole percentages, sum 100, each 1..99, symmetric: `odds(a,b)` = reversed `odds(b,a)`
  - `surprises(data) -> 5 rows`, weakest champion first
  - `sentence(row, state, data) -> text` for the number one card; `matchText(a, b, sd) -> text`
  - `placeLine(data, team, season) -> {text, href} | null` for the team-season page

- [ ] **Step 1: Failing Node tests** for every function above, incl. all bad addresses of the Review Focus, equal strengths = 50-50, extreme gap = 99-1,
  `now: null`, a club with one season, an era filter with a club that has no season in it (friendly empty line, no number one card).
  Sentences: "the most since 2007-08" only for the row with the highest strength of all; correct forms for title, lost final, Final Four, earlier exit, stopped
  season and negative strength; club names that are singular or plural read right.
- [ ] **Step 2:** implement the core, tests green.
- [ ] **Step 3: Failing page tests** (model: `tests/js/seasons-page.test.js`): sections in the spec's order; 25 rows then "Show all N"; the switch hides the score
  column and renumbers; changing a control rewrites the address with `history.replaceState`; `now` card absent when null; the same team twice; load error;
  every team-season link goes through `ClubLinks`. For `clubs.js`: the line appears, and is absent when the file fails or the season is not ranked.
- [ ] **Step 4:** build the page. Labels for all controls (`<label>`/`aria-pressed`), result of "Who wins?" in an `aria-live="polite"` region, bar with text
  beside it. Changing a club in a picker keeps the season when that club has it, else takes its best season. The team-season line loads after the page and
  never delays it.
- [ ] **Step 5:** nav, About section `#greatest-teams` (strength with its reason, bonus as judgement, odds and how they were checked, what they assume, about 2 points
  of uncertainty, 2019-20 and 2021-22, why the order differs from "Best seasons" on the club pages), CLAUDE.md, feature-ideas.
- [ ] **Step 6:** browser check at 390, 768 and 1280px with screenshots: default, `?team=OLY`, `?by=strength&era=new`, `?a=OLY-2025&b=BAR-2009`, a bad address, one
  team-season page. No console errors, no sideways page scroll, no text under 11px, keyboard only through all controls.
- [ ] **Step 7:** full suites green; commit `feat: Greatest Teams page`.
