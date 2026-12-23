# Game Finder: Teams and Streaks Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The Game Finder also searches team games, and streaks of teams and of players, every search still a shareable link.

**Architecture:** `build_player_pages.py` writes one small team file per season next to the player files. The search model stays in `docs/finder-core.js`; run-finding is a new pure module `docs/finder-streaks.js`; table HTML moves from `finder.js` to `docs/finder-tables.js`; `finder.js` keeps form, loading, events.

**Tech Stack:** Python 3.12 + pandas, vanilla JS (IIFE modules also exported for Node), pytest, `node --test`. No new dependency.

**Spec:** `superpowers/specs/2026-12-24-finder-teams-streaks-design.md` (binding; read all of it, including "Calls made after the design check")

## Global Constraints
- Links shared before this change open the same search. Without `who`, `mode`, `one`, `active` everything means what it means today, except the Final Four (neither home nor away). Unknown values fall back.
- The team score is the official one (`team_pts`/`opp_pts`), never the sum of the players.
- Annulled games (`clubs.VOID`) are left out for teams (`clubs.counted`) and count for players.
- No literal season year in any `docs/finder*.js` file, except the existing `EXAMPLES_FROM`; no hardcoded season in Python.
- Spell "EuroLeague". Player names only through `PlayerNames`/`PlayerLinks`, logos through `TeamLogos`, team-season links through `ClubLinks`. No pronouns for players.
- All data put into HTML is escaped. Phones: 44px targets, no sideways page scroll at 360px, nothing scrolls a few pixels inside a table box.
- Python: `C:/Users/klalo/PycharmProjects/pythonProject/.venv/Scripts/python.exe`. Work only in this worktree; never `git stash`; never `cd` to the main checkout.
- Never commit `data_cache/player_games_2026.csv`, `data_cache/games_2026.csv`, `data_cache/player_games_2026_fetched.json`.
- Commit trailer: `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`

## Review Focus
1. A season file that fails to load in the middle of the range: no joined streaks, an error with Retry (Task 2, page).
2. Fast switching (Teams, Streaks, Players in a row) while seasons load: the last choice wins, form and results agree (Task 2, page).
3. Browser Back/Forward across Players/Teams and Games/Streaks: form, fields shown and results follow the link (Task 2, page).
4. An old link with `view=players`, `role`, `dd` or a `min` condition: same result as before; the same parameters with `who=team` are dropped, not an error (Task 1, `decodeSearch` tests).
5. A club that missed seasons, or a retired player, whose run reaches its own last game: not Active (Task 1, `findStreaks` tests).

---

### Task 1: Team season files, search model and streaks

**Files:**
- Modify: `player_pages.py` (after `finder_season`), `build_player_pages.py` (`_write_finder`), `docs/finder-core.js`
- Create: `docs/finder-streaks.js`, `docs/data/finder/teams/{S}.json` (generated)
- Test: `tests/test_player_pages.py`, `tests/test_build_player_pages.py`, `tests/js/finder-core.test.js`, create `tests/js/finder-streaks.test.js`

**Interfaces:**
- Produces (Python): `player_pages.FINDER_TEAM_COLS = ['gc','date','ph','rd','team','opp','home','won','tp','op','ot','fg2m','fg2a','fg3m','fg3a','ftm','fta','oreb','dreb','reb','ast','stl','tov','blk','pf','pir']`; `player_pages.finder_team_season(season, sg) -> {'season','cols','data'}` for one season's player rows, annulled games left out, rows ordered by date, gamecode, home team first.
- Produces (`FinderCore`): every search object gains `who: 'player'|'team'`, `mode: 'games'|'streaks'`, `one: bool`, `active: bool`; `view` is `'games'|'players'|'teams'`.
  - `STATS` unchanged; `TEAM_STATS` (same shape `{label, get}`) in this order: pts PTS, op "Opp PTS", mar "Margin", reb, oreb, dreb, ast, stl, blk, tov, pf, pir, fg3m, fg3a, fg2m, fg2a, ftm, fta; `statsFor(who)`.
  - `decodeTeamSeason(file) -> rows` with fixed-shape literals, `p` = team code (so sorting and grouping code can use one subject key), `pts` = `tp`, `mar` = `tp - op`, `ot`.
  - `isNeutral(row)` = `row.ph === 'FF'`.
  - `defaultSearch(seasons, current, who = 'player', mode = 'games')`; `isDefault(s, seasons, current)` (true also for the default's `fallbackSearch`; ignores sort and view).
  - `switchSearch(s, who, mode, seasons, current) -> search`.
  - `groupBySubject(rows, s)`; keep the name `groupByPlayer` exported as an alias.
  - `encodeSearch`, `decodeSearch`, `hasSearchParams`, `summarizeSearch` handle the new fields.
- Produces (`FinderStreaks`, browser global and Node export): `hasKeep(s) -> bool`; `findStreaks(rows, s, latestSeason) -> [{p, team, teams, len, from, to, active, games}]`; `describe(s, names) -> string`.

- [ ] **Step 1: Failing Python tests**, in the style and with the fixtures of the existing finder tests:
  - `test_finder_team_season_sums_players_and_keeps_the_official_score`: two teams, two players each, one team's players sum to fewer points than `team_pts`; `tp`/`op` are the official score, `reb`, `ast`, `fg3m` the sums, one row per team, home first, `cols == FINDER_TEAM_COLS`.
  - `test_finder_team_season_counts_overtimes`: 200 player minutes a team gives `ot` 0, 225 gives 1; when the two teams differ (225 and 215) the shorter counts, as in `coach_pages.team_games`.
  - `test_finder_team_season_leaves_out_annulled_games`: season 2021, a game with `CSK` is absent, another game present.
  - `test_finder_team_overtimes_match_coach_pages`: on the committed `data_cache/player_games_2025.csv`-style file of `season_config.COMPLETED_SEASONS[-1]`, `ot` per (gamecode, team) equals `coach_pages.team_games`.
  - In `test_build_player_pages.py`: `teams/{S}.json` is written, a second run writes nothing, and the existing counts (`finder_written`) include the team files (3 becomes 4 for one season). `iterdir` in the byte test must also cover the subfolder.
- [ ] **Step 2: Run them, see them fail.**
- [ ] **Step 3: Implement.** Reuse one rule for overtimes: move it out of `coach_pages.team_games` into a small function there (`overtimes(minutes, o_minutes)`) and call it from both. Do not import `coach_pages` into a cycle; check first. `player_pages` must get the same alias-remapped frame as the player files.
- [ ] **Step 4: Failing JS tests for the search model** (`finder-core.test.js`), at least:
  - an old query round-trips unchanged: `encodeSearch(decodeSearch(q)) === q` for five old-style links including `view=players`, `sort`, `role`, `dd`, two `c`;
  - `who=team&mode=streaks&one=1&active=1` round-trips; `who=x`, `mode=y`, `one=2` fall back; `one`/`active` are dropped without `mode=streaks`;
  - `who=team` drops role, dd, td, p and `min`/`pm` conditions; players drop `op`/`mar` conditions; sort keys are checked against the chosen subject;
  - `hasSearchParams('who=team')` and `('mode=streaks')` are true;
  - `matchRow`: a Final Four row matches neither `home` nor `away`, a regular one as before;
  - defaults: Teams+Games `pts >= 110` in the current season; Teams+Streaks all seasons, `res: 'W'`, no condition; Players+Streaks all seasons, `pts >= 20`; Players+Games as today;
  - `switchSearch`: from an untouched default (or its fallback) gives the other default; from a changed search keeps seasons, phases, team, opponent, home/away, result and the conditions that exist for the new subject, resets view to `games` and sort to null, drops `one`/`active` when leaving streaks;
  - `summarizeSearch` starts with "Team games", "Team streaks" or "Player streaks" (nothing extra for player games, as today) and names "within one season" and "active only".
- [ ] **Step 5: Failing JS tests for streaks** (`finder-streaks.test.js`). Rows are built by a small helper. Rules:
  - what must hold: conditions, dd, td, result. What only chooses the games that count: from/to, phases, team, opp, ha, role, player. `hasKeep` is false with only choosers.
  - a losing game between two wins cuts; an away game between two home wins does not cut with `ha: 'home'`; a missed game (no row) does not cut;
  - a run crosses a season border; with `one` it is cut there;
  - runs of 1 are left out; order: longest, then later `to`, then subject code;
  - same-date rows order by game code; input order does not matter;
  - a player's run across two clubs lists `teams` in order of appearance, `team` = the last one;
  - `active` is true when the run's last game is the subject's last counting game, `s.to >= latestSeason`, and the subject has any row in `latestSeason` before the other filters; false for a retired player, for a club that missed the latest season, for `s.to < latestSeason`, with `one` for a run that ends in an earlier season, and with `team` set for a player whose latest game overall was for another club; true with `phases: ['PO']` for a club whose last playoff games were wins and that plays in the latest season;
  - `s.active` keeps only active runs;
  - `games` holds the rows of the run, oldest first.
  - `describe`: "Longest runs of games with PTS ≥ 20"; "Longest winning runs"; "Longest losing runs"; with choosers added after it in words ("Longest winning runs, away games, Playoffs"); one season / active wording. The words are yours inside these examples.
- [ ] **Step 6: Run, see them fail, implement, run green.** All 111,000 player rows must be searched in well under a second in Node.
- [ ] **Step 7: Rebuild the data** with `build_player_pages.py` (the worktree already has fresh box scores, 186 games of the current season). Commit only `docs/data/finder/teams/*.json` and any other file whose content really changed because of this feature; list in the report what else changed and why, and restore unrelated changes with `git checkout -- <file>`.
- [ ] **Step 8: Check against the spec's "First results"** with a scratch Node script on the real files (not committed): every number and date in that section, `ge 1` threes for 53/47/44. The box scores now go one day further, so active runs may be one longer; explain any other difference.
- [ ] **Step 9: Full test suites, commit.**

### Task 2: The page, the Hub link and the documentation

**Files:**
- Modify: `docs/finder.html`, `docs/finder.js`, `docs/hub-hooks.js`, `docs/about.html`, `CLAUDE.md`, `superpowers/feature-ideas.md`
- Create: `docs/finder-tables.js`
- Test: `tests/test_finder_page.py`, `tests/test_phone_pass.py`, `tests/test_scroll_hint.py` (keep passing), `tests/js/hub-hooks.test.js` (or the existing test file of that module), create `tests/js/finder-tables.test.js`

**Interfaces:**
- Consumes: everything Task 1 produces.
- Produces: `FinderTables` (browser global and Node export): pure functions from state plus injected helpers (`playerLink`, `teamLogo`, `teamLink`, `teamText`, `seasonLabel`, names) to HTML strings: games table (players or teams), grouped table, streaks table, the opened games of one streak.

- [ ] **Step 1: Failing tests.** `test_finder_page.py`: script order `finder-core.js`, `finder-streaks.js`, `finder-tables.js`, `finder.js`, and `club-links.js` before them; both switches exist with `aria-pressed` buttons and sit before the form; no literal years in any `docs/finder*.js` but `EXAMPLES_FROM`. `finder-tables.test.js`: a Final Four row has no "@"; an overtime game shows "OT", two "2OT"; team rows show the official score and the margin with a sign; a streak row has a button with `aria-expanded` and the "Active" mark only when active; names are escaped. Hub test: the Hot streaks card contains the link `finder.html?mode=streaks&amp;active=1&amp;c=pts:ge:10`, and no card appears when there are no streaks.
- [ ] **Step 2: Move the table code** out of `finder.js` into `finder-tables.js` with no change in output for player games, then extend it. Team games: Date, Team, Opp, Result with overtime, Margin, PTS, REB, AST, STL, BLK, TOV, 3PM, PIR, then stats searched for. Team names link to the team-season through `ClubLinks`. Grouped views: "Games | Players" or "Games | Teams"; picking a name searches its games as today.
- [ ] **Step 3: Switches and form.** `[Players | Teams]` and `[Games | Streaks]` above the form, outside the part that folds on phones. Fields that do not apply are hidden and not read (Role, Milestones, Player for teams; Within one season and Active only for games). The stat list of the conditions follows the subject. A switch reads the form as it stands, applies `FinderCore.switchSearch`, writes the form, searches, and pushes a history entry. In player streaks, "Team" and "Role" keep their place and only choose games.
- [ ] **Step 4: Loading.** Team files from `data/finder/teams/`, cached separately from the player files; the run id guard also covers the switches.
- [ ] **Step 5: Streak results.** Heading from `FinderStreaks.describe`, count of streaks, then the table: length, who, from, to, Active mark, a button that opens the games of that streak in a row below (date with Replay link, opponent, result, the stats of the conditions; milestones show PTS, REB, AST; result only shows PTS). 100 rows, then "Show more". The rows of a run open lazily. Under it: "Streaks are counted inside the chosen seasons; the data starts in 2007-08." (first season from the index, not written in JS). Nothing to keep: "Choose what the streak must keep: a stat condition, a milestone or a result." without searching. No streaks: say so, and with "Active only" on suggest turning it off. A failed season: no streaks, the seasons that failed, a Retry button that searches again.
- [ ] **Step 6: The note on team totals**, under every team result that shows REB, OREB, DREB, TOV or PIR: "Team rebounds, turnovers and PIR add up the players. Official team totals also count a few credited to no player."
- [ ] **Step 7: Example buttons**, rebuilt on every switch, about six per combination, each checked on the real data to have at least 3 results:
  - Players + Games: today's six, unchanged.
  - Teams + Games: Biggest road wins (away, win, margin ≥ 30, by margin); 110+ points in a loss; 20+ threes; 30+ assists; Opponent held to 45 or fewer; Biggest Final Four wins (or another one if it reads badly).
  - Players + Streaks: 20+ points; 10+ points, still going; Games with a three; Double-doubles in a row; Longest winning runs; 5+ assists.
  - Teams + Streaks: Longest winning runs; Home wins in a row; Road wins in a row; 90+ points; Longest losing runs; Winning runs still going (2 or more).
- [ ] **Step 8: Hub link** in the foot of the Hot streaks card: "All active 10+ point streaks".
- [ ] **Step 9: Texts.** Page subtitle: "Every player and team box score since 2007-08". About `#game-finder` and the feature entry near the top: teams, streaks, what a streak must keep and what only chooses games, missed games, Active, Final Four, annulled games, both known limits of the spec (without calling the box score wrong), the new team files. `CLAUDE.md`: `docs/data/finder/` entry, the page list, the modules. `feature-ideas.md`: item 2 no longer says team search is missing, plus a "Done" line for this feature (2026-12-24, `feat/finder-streaks`).
- [ ] **Step 10: Look at it** in headless Chrome at 1280px, 390px and 360px, all four combinations, one streak opened, the "nothing to keep" and "no active" messages, an old link, Back after two switches. Save the screenshots in the plan's workspace. No console errors, no sideways page scroll, no table box that scrolls by a few pixels.
- [ ] **Step 11: Full test suites, commit.**
