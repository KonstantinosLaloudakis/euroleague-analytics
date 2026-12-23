# Season Pages (Part 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `seasons.html`: a list of the EuroLeague seasons since 2007-08 and a page per season (summary, final standings, playoffs, ratings, stat leaders, best games, league trends).

**Architecture:** Pure helpers (`seasons.py`, `season_story.py`) reuse `clubs.py` for everything the club pages already compute, so both pages always agree. `build_seasons.py` writes `docs/data/season_pages/`. `seasons.html` + `seasons-core.js` (pure) + `seasons.js` (DOM) render them, modelled on Clubs.

**Tech Stack:** Python 3 / pandas / numpy, vanilla JS, inline SVG, pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-23-club-season-pages-design.md` ("Rules shared by both parts", "Part 2: Seasons", "Quality bar").

## Global Constraints

- Work in the worktree only, branch `feat/season-pages`. Python: `/c/Users/klalo/PycharmProjects/pythonProject/.venv/Scripts/python.exe`. Don't push, don't touch `analysis/`, don't commit `data_cache/player_games_2026_fetched.json`.
- The competition is spelled "EuroLeague" (`tests/test_league_spelling.py`).
- No hardcoded current season (`tests/test_no_hardcoded_season.py`); fixed historical seasons only through the constants in `clubs.py`.
- Seasons are start years in data and URLs, shown as "2012-13". JSON through `build_onoff.write_if_changed`.
- Finish, rating, rank, W–L, penalties and voided games come from `clubs.py`, never computed a second time. Voided games are out of every team number; player numbers keep them, as on Careers, and the page says so.
- Player names via `docs/names.js`, player links via `docs/player-links.js`, team links via `docs/club-links.js`, logos via `docs/team-logos.js`. Text colours use the `--text-*` tokens. No text under 11px. Controls 44px high on phones; no sideways page scroll at 390px; text never runs into the next column; wide tables sit in `.scroll-x` with `data-sticky-cols`.
- Plain wording; every number computed; "since 2007-08" wherever "first", "only", "most" or "highest" is claimed across seasons.
- Tests don't pin current-season numbers and don't fail by themselves when games are played or a season changes.
- Commit messages end with `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.

## Review Focus

- 2019-20: no champion, no playoffs, nobody "missed the playoffs"; standings, leaders and ratings still show. (Tasks 1, 3)
- 2021-22: the three expelled clubs are outside the table with their note, their players' numbers are explained, W–L of the others equals the official table. (Tasks 1, 3)
- The current season in progress: "so far", no champion, no summary claims about the end; also with no games at all, with only the regular season over, and between the semifinals and the final. (Tasks 1, 2)
- Bad address (`?season=2012-13`, `1999`, a season without games): friendly message with a link back. (Task 3)
- The same fact on Seasons, Clubs, Series, Pace and Careers is the same number. (Tasks 1, 2)

---

### Task 1: Season numbers and summary (`seasons.py`, `season_story.py`)

**Files:** Create `seasons.py`, `season_story.py`, `tests/test_seasons.py`, `tests/test_season_story.py`. Move wording helpers that both stories need out of `club_story.py` into `story_text.py` only if they are used unchanged; club stories must stay byte-identical.

**Consumes:** `clubs.season_rows`, `ratings`, `team_stats`, `player_names`, `VOID`, `PENALTIES`, `STOPPED`; `final_standings.json` rows `{group, pos, code, w, l}`; series files `docs/data/series/{S}.json`; impact rows (`code, team, teams, rapm, wins, q`).

**Produces** (pure):
- `standings(season, tables, rows) -> {"RS": [{"group": str|None, "rows": [{code, pos, w, l, finish, rating, rank, penalty}]}], "TS": [...], "expelled": [{code, w, l}]}`: official places and wins; `w`/`l` official, `penalty` = wins taken (so the page can say "played 11–23"). One table without groups has `group` None.
- `format_facts(season, tables, series) -> {teams, groups, top16, playin, qf ("best_of_3"|"best_of_5"|None), final_four}`.
- `leaders(pg, tg, impact, season, n=10) -> {stat: [{code, name, team, teams, gp, v}]}` for `pts reb ast stl blk pir` per game and `impact`; qualified = games ≥ `min_gp(tg, season)`, half of the most games any club played that season, annulled games counted as played; ties: more games first, then code. `impact` uses rows that also have `q` true, value `rapm`.
- `best_games(pg, season, n=5) -> {stat: [{code, name, team, opp, home, v, gamecode, date, score: [own, opp]}]}` for `pts reb ast fg3m pir`.
- `trend(season, pace_league, pg) -> {pace, pts, fg3_rate}` each `{v, prev, diff}`; pace and points from `pace.json`'s `league` (the Pace page's numbers), three-point share = 3PA / FGA of the season's box scores; `prev` null for the first season.
- `index_row(...) -> {season, status, champion, runner_up, score, teams, games, scorer: {code, name, team, v}, top: {code, rating}}`; `status` in `done stopped playing`.
- `season_story.summary(data) -> [{kind, season, weight, text}]`, tokens as in club stories. Up to 5 sentences: the champion with the final's opponent and score, and its rating rank when 3rd or lower; the team with the best rating and how far it got, when it is not the champion; the surprise = the Final Four team with the lowest rating, only when it ranked 7th or lower; the final when decided by 3 points or fewer, or in overtime, or the most one-sided since 2007-08; the scoring leader. 2019-20: stopped, who led. 2021-22: the expulsion. Current season: only true "so far" sentences (leader by record, best rating, top scorer), none before 5 games per team.

- [ ] Tests first, on small made-up seasons for every rule and edge in Review Focus, plus invariants on the real data: for every completed season champion = `series/index.json`; every team's W–L in RS and TS equals official wins after `PENALTIES`; rating and rank equal `docs/data/clubs/{CODE}/{S}.json`; scoring leader's average equals the player's file in `docs/data/players` or the career row; summaries contain no leftover tokens and no claim the data contradicts (recompute each number in the test from the CSV).
- [ ] Implement; print all 20 summaries to `.superpowers/sdd/2026-12-23-season-pages/summaries.txt` with tokens filled in. Commit `feat: season numbers and summaries`.

### Task 2: Builder, data, pipeline (`build_seasons.py`)

**Files:** Create `build_seasons.py`, `tests/test_build_seasons.py`, `docs/data/season_pages/`. Modify `refresh_all.py`, `tests/test_pipeline_order.py`; share loading code with `build_clubs.py` by moving, not copying.

**Produces:** `docs/data/season_pages/index.json` = `{season (latest with games), current (CURRENT_SEASON when it has games, else null), seasons: [index rows, newest first]}`; `{S}.json` = `{season, status, prev, next, format, champion, runner_up, final: {score, date, gamecode, ot}|null, summary, standings, series: [{id, round, label, home side, away side, wins or score, winner}], ratings: [{code, rating, rank, w, l, finish}], leaders, best_games (each with replay flag), trend, notes}`. Series ids are the ones the Series page uses (`build_clubs.load_series`'s rule).

- [ ] Tests first: exit codes and "nothing written" as in `build_clubs` (a completed season without data: 1; current season trouble: warning, 0, old files kept; the 80% guard); season without games, without playoffs yet, between semifinals and final; stale files removed; second run changes nothing.
- [ ] `refresh_all.py`: run it after `calculate_game_records.py` (it reads `pace.json`) and after `build_clubs.py`; add `docs/data/season_pages` to the `--commit` list. Test both.
- [ ] Build all seasons; compare with the club files (W–L, rating, finish of every team-season: 0 differences) and `pace.json`. Runtime under 30 s. Commit `feat: season page files, built every night`.

### Task 3: Seasons page

**Files:** Create `docs/seasons.html`, `docs/seasons-core.js`, `docs/seasons.js`, `tests/js/seasons-core.test.js`, `tests/js/seasons-page.test.js`, `tests/test_seasons_page.py`. Modify `docs/nav.js` ("Seasons" first in History). Reuse from `clubs-core.js` / `clubs.js` (finish marks, story tokens, tables, tabs) by moving shared parts to one file loaded by both pages when more than a few lines are needed; the club pages must look and behave as before.

**Page:** list (season, champion, final with score, leading scorer, best rating; "In progress" for the current season, "Stopped, no champion" for 2019-20). One season, top to bottom: header (season, champion or status, final score, format in one line, previous/next); **The season in short** (summary); **Playoffs** (compact results, each linking to its series); **Final standings** ("Standings so far"; groups; Top 16 table; finish marks; penalty and expulsion notes); **Team ratings** (bars, all teams, link to team-season); **Stat leaders** (tabs, "at least N games: half of the most any club played", N = `seasons.min_gp`); **Best games** (tabs, Replay links); **The league that season** (pace, points, three-point share against the season before). The current season links to the Season Hub.

- [ ] Tests first: format line for 2007 (three groups, best-of-three), 2012, 2016, 2023 (play-in) and 2025; bad addresses; stopped, expelled, playing states; failed files; escaping; page tests that run the real scripts on the real files.
- [ ] Build; browser at 390 and 1280: list, 2007, 2012, 2019, 2021, 2022, current. Screenshots `seasons-list-1280.png`, `season-2012-1280.png`, `season-2012-390.png`, `season-now-390.png` in the workspace. Commit `feat: season pages`.

### Task 4: Links in, About, documentation

**Files:** Modify `docs/clubs.js` (team-season header -> season), `docs/series.js` (season heading), `docs/records.js` (season cells of the season lists), `docs/index.html` or its script (Season Hub: "The season so far"), `docs/about.html`, `CLAUDE.md`, `superpowers/feature-ideas.md`, tests.

- [ ] Links only to seasons in the index; pages work when the index fails.
- [ ] About: feature entry and a short Seasons method section (official places, rating as on Clubs, how leaders qualify, 2019-20, 2021-22 player numbers, trends as on Pace). CLAUDE.md: page, files, pipeline step, rollover (nothing new unless true). feature-ideas: Done entry, next idea "greatest teams ever".
- [ ] Full Python and JS suites; browser check of each link. Commit `feat: links to the season pages, About and docs`.
