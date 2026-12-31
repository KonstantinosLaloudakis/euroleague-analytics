# Best Team Games Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show the best single games of teams on club pages and in the Game Highs tab, each with All / Home / Away.

**Architecture:** `team_highs.py` (pure) reads the Game Finder's team files. `build_team_highs.py` writes the league-wide
lists to `docs/data/current/team_highs.json`; `build_clubs.py` puts each club's bests into its club file. The pages render them.

**Tech Stack:** Python 3 + pytest; vanilla JS + `node --test`. No new dependency.

**Spec:** `superpowers/specs/2026-12-31-team-game-highs-design.md`

## Global Constraints

- Work only in this worktree. Python is `../pythonProject/.venv/Scripts/python.exe`. Read `CLAUDE.md` first.
- Spell "EuroLeague". No year literal in a script (`tests/test_no_hardcoded_season.py`); seasons come from `season_config.py`.
- Stat order and names on pages: Points, Rebounds, Assists, Threes ("Three-pointers" on club pages), Steals, Blocks, PIR.
- Venues are `all`, `home`, `away`. A row with phase `FF` is in `all` only.
- Tests on real files must hold as new games come in: compare with the data, pin only finished seasons.
- Tap targets are at least 44px high on phones (`max-width: 640px` on records, the page's own phone query on clubs).
- Run focused tests while working. The controller runs the full suites. Give long commands a split that runs in parallel.
- Commit messages end with `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.

## Review Focus

1. A reader clicks Teams, then another tab before the file arrives: the page stays on the tab clicked last (Task 3).
2. `team_highs.json` fails to load: the switch stays usable and Players still shows (Task 3).
3. A club file from the browser cache without `team_games`: the card shows without the new part (Task 2).
4. A club whose only games of a venue are Final Four games, or with no figure for any stat: no empty rows (Tasks 1, 2).
5. A Finder link opens on the same top game as the card shows, for each venue (Tasks 2, 3).

---

### Task 1: The numbers

**Files:**
- Create: `team_highs.py`, `build_team_highs.py`, `docs/data/current/team_highs.json` (generated)
- Modify: `refresh_all.py` (step 'Team Highs' right after 'Game Highs'), `tests/test_pipeline_order.py`, `tests/test_no_hardcoded_season.py` (add `team_highs.py` to both lists)
- Test: `tests/test_team_highs.py`

**Interfaces:**
- Consumes: `pbp_games.rank_by`, `season_span`, `write_json_if_changed`; `page_data.replay_check`, `DATA_DIR`; `game_highs.STATS`; `suproleague.supro_rows` / `AFTER` / `SEASON` / `COMP`; `season_config.season_label`.
- Produces, in `team_highs.py`:
  - `VENUES = ('all', 'home', 'away')`
  - `load(data_dir) -> list[dict]`: one dict per team-game of every season in `finder/index.json` (`seasons`), keys = the file's `cols` plus `season`. A listed season without a readable file raises `ValueError`.
  - `at(rows, venue) -> list[dict]`
  - `build_output(rows, current_season, replay, generated=None) -> dict`: `generated`, `seasons`, `current_season`, `games_scanned`, then `all`, `home`, `away`, each `{stat: [25 rows]}` with the keys of `game_highs.STATS`. Row: `rank, tied, season, phase, round, gamecode, team, opp, home, won, final` ("own-opponent"), `ot` (number of overtimes), `line` (seven stats, None where missing), `value, season_label, has_replay`, and `comp: 'S'` for SuproLeague games only.
  - `club_bests(rows) -> dict`: `{team: {venue: {key: game}}}` with keys `pts, reb, ast, fg3m, stl, blk, pir`; game = `{v, n, season, gamecode, date, opp, home, score: [own, opp], ot}`; `n` = games of the club with that value. A stat without a figure above 0 is absent; a venue without any is `{}`.

- [ ] **Step 1: Failing tests** in `tests/test_team_highs.py`, on small made-up rows and `tmp_path` files:
  - `load` decodes column-major files, ignores a file whose season the index does not list, raises `ValueError` naming a missing season.
  - `at(rows, 'home')` and `'away'` leave out `ph == 'FF'`; `'all'` keeps it.
  - `build_output`: ties share a rank, newest first; None values are skipped; `ot` stays the number 3; `final == '134-124'`; `comp` only on a SuproLeague game; `games_scanned` counts games, not team rows.
  - `club_bests`: the earliest game on a tie and `n == 2`; a stat that is None or 0 in all games is absent; a club with only Final Four games has `home == {} and away == {}`.
  - Real data: for each stat and venue the first row's value equals the maximum over the Finder files; every row of a season in `COMPLETED_SEASONS` with `has_replay` has its file.
  - Pinned, finished seasons only: a row 41 assists, PAU v CTU, season 1993, is in `all.assists`; a row 134 points, BAR v BAS, season 2025, `ot == 3`, is in `all.points`.
- [ ] **Step 2:** Run them, see them fail on the missing module.
- [ ] **Step 3:** Implement both modules. `build_team_highs.py` has `main(argv=None) -> int` with `--data-dir` and `--out`, as `build_game_highs.py` has; on `ValueError` it prints `build_team_highs: ...; nothing written` to stderr and returns 1.
- [ ] **Step 4:** Add the pipeline step and `test_team_highs_are_built_after_the_finder_files`: `build_player_pages.py` < `build_team_highs.py`, and `build_team_highs.py` directly after `build_game_highs.py`.
- [ ] **Step 5:** Run `build_team_highs.py`; run the new tests, `test_pipeline_order.py`, `test_no_hardcoded_season.py`, `test_season_fences.py`, `test_repo_layout.py`. All pass.
- [ ] **Step 6:** Commit `feat: the best single games of teams, the numbers`.

### Task 2: Club pages

**Files:**
- Modify: `clubs.py` (`records`: drop `most_points`), `build_clubs.py`, `docs/clubs-core.js`, `docs/clubs.js`, `docs/clubs.html`, `docs/data/clubs/*.json` (generated)
- Test: `tests/test_clubs.py`, `tests/test_build_clubs.py` (or where `build_clubs` is tested), `tests/test_clubs_page.py`, `tests/js/clubs-core.test.js`, `tests/js/clubs-page.test.js`

**Interfaces:**
- Consumes: `team_highs.load`, `team_highs.club_bests` (Task 1).
- Produces: `records.team_games` in each club file = the club's `club_bests` value. `ClubsCore.teamGameRows(teamGames, venue)` -> `[{ key, label, value, more, game }]` in stat order, `more = n - 1`; `[]` for missing data. `ClubsCore.finderUrl(team, key, venue)` -> `finder.html?who=team&team=OLY&ha=home&sort=ast:desc` (no `ha` for `all`).

- [ ] **Step 1: Failing Python tests:** `build_clubs` puts `team_games` into the club file; without the Finder folder it warns, leaves `team_games` as `{}` and still exits 0. Real data: for every club and venue, each `team_games` value equals the maximum over the Finder rows. Extend `test_every_record_of_a_completed_season_has_a_replay` to `team_games` of every venue. Remove `most_points` from the tests of `clubs.records`.
- [ ] **Step 2: Failing JS tests:** `teamGameRows` (order, labels, `more`, missing data gives `[]`); `finderUrl` for all three venues, and `FinderCore.decodeSearch` + `filterRows` + `sortRows` on that URL gives the card's value first (real OLY files); the page shows "Best team games" after the two lists with All / Home / Away (`aria-pressed`), "Most points" is gone from the Team list, the Points row prints the score, "and 1 more" shows only when `more > 0`, overtime reads `OT` / `2 OT`; choosing Home changes the rows, the "All games" links and shows the Final Four sentence; a club file without `team_games` shows no new part and no `undefined`.
- [ ] **Step 3:** Run both, see them fail.
- [ ] **Step 4:** Implement. The new part spans the card's width below `.cl-two`, its rows in two columns on wide screens and one on phones, and uses `.cl-rec`. Only this part is redrawn when the choice changes; focus stays on the pressed button. Copy: heading `Best team games`; link `All games` with an `aria-label` that names the stat; Final Four sentence `Final Four games count only under All: they are played on neutral ground.`; for a club with seasons before 2000-01 `FIBA's games have no blocks and no PIR, and their team rebounds add up the players' figures, so they are slightly low.`; for a SuproLeague club the same about PIR and rebounds.
- [ ] **Step 5:** Run `build_clubs.py`. Check with `git diff --stat` that only `docs/data/clubs/{CODE}.json` files changed, and on two of them that only `records` differs.
- [ ] **Step 6:** Run the club tests and `tests/js/clubs*.test.js`, `fiba-teams.test.js`, `supro*.test.js`. All pass. Commit `feat: best team games on club pages`.

### Task 3: Teams in Game Highs

**Files:**
- Modify: `docs/records.js`, `docs/records.html` (load `club-links.js`, styles, meta description names teams)
- Test: `tests/js/records-highs.test.js`

**Interfaces:**
- Consumes: `docs/data/current/team_highs.json` (Task 1's shape); `ClubLinks.link(team, season, html)`.
- Produces: `renderTeamHighs(d, venue)` beside `renderHighs(d)`, whose signature and output for players stay as they are.

- [ ] **Step 1: Failing tests:** seven cards in order from made-up rows and the real file; a row shows the club link, season, stage, `vs`/`@` (always `vs` in the Final Four), result, `OT` / `3 OT`, value and stat line; the card foot links to `finder.html?who=team&ha=away&sort=reb:desc` for Away and Rebounds, without `ha` for All (`points` -> `pts`, `threes` -> `fg3m`); that URL run through `FinderCore` gives the card's top value; the legend has the count, the replay sentence, and the rebounds note; Home and Away add the Final Four sentence; the switch has `aria-pressed`; the file is fetched on the first click on Teams only; a failed load shows `ErrorState.loadFailed()` with the switch still there, and Players works; Teams then another tab before the file arrives stays on that tab; a missing list leaves out its card.
- [ ] **Step 2:** Run, see them fail.
- [ ] **Step 3:** Implement. Reuse `rankCell`, `metaParts`, `replayLink`, `seasonLink`, `lineSummary`, `cardShell`, and the look of the Finder's `.finder-switches`. Focus stays on the pressed button after a redraw. Rebounds note: `Team rebounds before 2000-01 and in the SuproLeague add up the players' figures, so they are slightly low.` (season label from the constants). Final Four sentence as in Task 2.
- [ ] **Step 4:** Run `tests/js/records-highs.test.js`, `season-links-pages.test.js`, `fiba.test.js`, `supro.test.js`. All pass.
- [ ] **Step 5:** Commit `feat: teams in Game Highs, all, home or away`.

### Task 4: About and notes

**Files:**
- Modify: `docs/about.html` (Clubs entry, Game Highs section), `superpowers/reference/players.md` (`team_highs.json`), `superpowers/reference/teams.md` (`team_games`), `superpowers/reference/frontend.md` if it describes the tab, `superpowers/feature-ideas.md` (Done entry), `CLAUDE.md` only if a rule there became wrong
- Test: `tests/test_about_early.py` or the file that checks the Game Highs text

- [ ] **Step 1:** Failing test: the Game Highs section of About names teams, home and away, neutral Final Four games and `team_highs.json`; its sentence about early steals speaks of players.
- [ ] **Step 2:** Write the texts: what is shown, where the figures come from (the official team totals, which count rebounds credited to no player), ties, overtime, annulled games left out, the limits of the spec.
- [ ] **Step 3:** Run the About tests and `tests/test_league_spelling.py`. Commit `docs: best team games in About and the notes`.
