# Seasons 2000-01 to 2006-07 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every history page covers 2000-01 on, from box scores, while everything built on play-by-play stays byte for byte the same.

**Architecture:** `season_config.py` gets a second list, `BOX_SEASONS`; each history builder is switched to it by name. `season_formats.py` says how each season was played and replaces the assumption of one playoff format. The data is fetched once by hand with the existing scripts and committed.

**Tech Stack:** Python/pandas, vanilla JS, pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-28-early-seasons-design.md` (binding; read it whole)

## Global Constraints

- `FIRST_SEASON`, `ALL_SEASONS`, `COMPLETED_SEASONS` keep their meaning: seasons with play-by-play (2007 on).
- No forecast, Elo rating or impact figure changes. A missing value is never shown as zero. Two people or two clubs are never merged. Unknown coaches and starters stay unknown.
- CI never fetches the old seasons; no cache path in a workflow changes.
- A year in Python stands in a named constant, in `season_config.py`, `season_formats.py` or a reviewed table.
- Text: plain, short English; "EuroLeague"; club names without the sponsor of one year. New text at least 12px, works at 360px without sideways page scroll, everything put into HTML escaped.
- Before changing a builder, page or data file, read its section in `superpowers/reference/`.
- Requests to the league: at most one a second, nothing personal in a header.
- Work in a worktree on branch `feat/early-seasons`, made from `chore/shorter-claude-md` (main plus the reference files, not merged yet). Do not push or merge: the owner decides. Commit messages end with a `Co-Authored-By:` line for your model.
- Subagents: `sonnet` for building, fixing and task reviews; `opus` for the one final review.

**UNCHANGED** (used in Tasks 1, 4, 5, 6, 7, 9), below `docs/data/`: `twins percentiles projections.json scouting transfers local_players impact shots moments onoff rotations lineups assists possession_starts timeouts coach_decisions.json scoring_clock.json teammate_shots.json`, every folder named after a year, and in `current/` all but `player_career_stats.json player_index.json search_index.json records.json rivalry_notes.json round_hooks.json on_this_day.json`; also `data_cache/team_strength.json data_cache/elo_season_snapshots.json outputs/rounds`.

## Review Focus

1. **A retired namesake of a current player.** A name link, the search box and box-score aliases must still lead to the current player. `build_name_index` lets the last one win, and new players are appended last. (Task 5)
2. **A search on a missing value.** In JavaScript `null <= 5` is true, so "plus-minus at most 5" would list every old game. The same for unknown starters under "bench". (Task 5)
3. **A second fetch of shared files.** Old people lists must not overwrite today's birth dates, countries or coach names; projections and Local Players read them. (Task 2)
4. **A page opened on an old season by address:** `series.html?season=2000&id=r3`, `clubs.html?team=ULK&season=2004` (Fenerbahce did not play), `replay.html?season=2004&game=1`. A page or a plain "not found", never an endless spinner. (Tasks 7 and 9)
5. **The nightly refresh after the merge,** where the current season's box scores come from the CI cache and `player_career_stats.json` is fetched anew without the old seasons: the old rows must come back. (Task 9)

---

### Task 1: Season lists, fences and the baseline

**Files:** Modify `season_config.py`, `player_games.py`, `build_twins.py`, `build_percentiles.py`, `fetch_transfers.py`, `check_birth_countries.py`, `build_player_pages.py`, `build_rivalry_notes.py`, `build_round_hooks.py`. Create `tests/test_season_fences.py`. Modify `tests/test_season_config.py`.

**Interfaces, produces:**
- `season_config.FIRST_BOX_SEASON = 2000`, `BOX_SEASONS`, `COMPLETED_BOX_SEASONS`
- `player_games.of_seasons(paths, seasons) -> list[str]`: the paths named `player_games_{S}.csv` with `S` in `seasons`, order kept

- [ ] **Step 1: Worktree and baseline.** Make the worktree. Copy the git-ignored inputs of the main folder into it (`data/shot_data_2026_2026.csv`, `data_cache/` files that `git status --ignored` lists). Run `refresh_all.py --no-fetch`, then `build_player_pages.py`, `build_transfers.py`. Commit whatever changed as `chore: rebuild before the early seasons`. Run it all a second time and write down files that change again (time stamps): only those may differ later. Commit the spec and this plan.
- [ ] **Step 2: Failing tests.**

```python
def test_box_seasons_start_earlier():
    assert cfg.BOX_SEASONS[:2] == [2000, 2001] and cfg.BOX_SEASONS[-1] == cfg.CURRENT_SEASON
    assert cfg.COMPLETED_BOX_SEASONS == cfg.BOX_SEASONS[:-1] and cfg.ALL_SEASONS[0] == 2007

def test_of_seasons_picks_by_the_year_in_the_name():
    paths = ['c/player_games_2000.csv', 'c/player_games_2007.csv', 'c/player_games_2007_fetched.json']
    assert player_games.of_seasons(paths, [2007, 2008]) == ['c/player_games_2007.csv']

def test_nobody_reads_every_box_score_file_unasked():
    """A root script that globs player_games_*.csv passes the result through of_seasons."""
    # every root *.py containing 'player_games_*.csv' (or importing CSV_GLOB) must contain 'of_seasons('
```

- [ ] **Step 3:** Implement. All seven scripts get `of_seasons(sorted(glob...), ALL_SEASONS)`; the three history builders move to `BOX_SEASONS` in Tasks 5 and 8.
- [ ] **Step 4:** Test with teeth: a temporary folder with a 2000 and a 2007 file; `build_twins` and `build_percentiles` give the same output as without the 2000 file.
- [ ] **Step 5:** Both suites pass. Rebuild twins, percentiles, player pages, hooks and notes: `git status` shows no data change. Commit `feat: a list of seasons with box scores, and fences`.

### Task 2: Rules for the download

**Files:** Modify `player_games.py`, `fetch_player_games.py`, `fetch_schedule.py`, `fetch_coaches.py`, `fetch_birth_dates.py`, `fetch_final_standings.py`, `coach_pages.py` (bench share). Tests in the matching test files.

**Interfaces, produces:**
- `player_games.fix_team(season, code) -> str`, from the reviewed table `TEAM_FIXES = {'ULK': (2005, 'UKS')}` (code, last season, new code)
- `player_games.FORFEITS = {(2001, 264), (2003, 200)}`
- `player_games.SCORE_DIFFERENCES = {}`: `(season, gamecode) -> reason`, filled in Task 3
- `player_games.v2_box(payload, check=True)`; `check=False` accepts players whose points miss the total
- `player_games.unknown_starters(games) -> pd.Series[bool]`: rows not marked as starter in a team-game that has fewer than five
- `fetch_birth_dates.fetch(..., add_only=False)` and `fetch_coaches.fetch_people(..., add_only=False)`: with `add_only`, a code already in the file is left exactly as it is
- `--early` on the four fetch scripts: every season of `BOX_SEASONS` before `FIRST_SEASON`, `add_only` for people

- [ ] **Step 1: Failing tests** (fake box/API objects as in the existing tests):
  - `fetch_season(2004, ...)` never calls the live box score and uses the v2 stats; 2007 still tries live first.
  - `game_rows` for 2004: `plus_minus` is all `<NA>`; for 2007 unchanged, a real 0 stays 0.
  - `fix_team(2005, 'ULK') == 'UKS'`, `fix_team(2006, 'ULK') == 'ULK'`, `fix_team(2005, 'TEL') == 'TEL'`; rows (`team` and `opp`), team totals, `schedule_2005.json` (`homecode`, `awaycode`) and `final_standings.json` all carry `UKS`.
  - A forfeit is not requested and not reported as failed. A game in `SCORE_DIFFERENCES` is stored, `team_pts` = the official total; the same game outside the list is refused.
  - `add_only`: an existing birth date, country and coach name survive a different value from an old list; a new code is added.
  - Bench share: a team-game with four starters has `bench` = NaN and does not move the coach's average; with five it is as before.
  - `NAMESAKES` has `AFS` (Patrick Baldwin, born 1972; 014728 is the one born 2002) and `JMJ` (Petar Popovic; 007398 is the one born 1996): `find_aliases` leaves both alone.
- [ ] **Step 2:** Implement. Early seasons pause a second between games (`fetch_missing_games(..., delay=1.0)`; `fetch_coaches` likewise). `UKS` also stands in `schedule_{S}.json` as written, so no reader has to know.
- [ ] **Step 3:** Both suites pass; rebuild coaches: no byte changes. Commit `feat: fetch rules for the seasons before 2007-08`.

### Task 3: Download and checks (gate)

**Files:** Create `check_early_seasons.py` (by hand, needs the API: check 3), `tests/test_early_seasons.py` (checks 1, 2, 4, 5 on the committed files), `superpowers/reports/2026-12-28-early-seasons.md`. Data: `data_cache/{player_games,team_totals,schedule,coaches}_{2000..2006}.*`, `birth_dates.json`, `origins.json`, `coach_people.json`, `final_standings.json`.

- [ ] **Step 1:** Run in the background, one after the other: `fetch_player_games.py --early`, `fetch_coaches.py --early`, `fetch_birth_dates.py --early`, `fetch_final_standings.py --early`. About an hour. A run that stops goes on where it was.
- [ ] **Step 2: Write the checks as tests**, parametrized over 2000 to 2006:

```python
GAMES = {2000: 158, 2001: 275, 2002: 220, 2003: 220, 2004: 229, 2005: 231, 2006: 230}
CHAMPIONS = {2000: 'VIR', 2001: 'PAN', 2002: 'BAR', 2003: 'TEL', 2004: 'TEL', 2005: 'CSK', 2006: 'PAN'}
# 1 every played game in the schedule has rows, or is in FORFEITS; players' points == team_pts == the schedule's score,
#   or the game is in SCORE_DIFFERENCES; no entry of that table is unneeded
# 2 wins and losses from our RS and TS games == final_standings, plus the forfeit's win and loss
# 4 the winner of the last FF game (2000: of most games in rounds 22-26) == CHAMPIONS
# 5 every new player with the normalized name of a player since 2007 and another code has another birth date,
#   and his code is in NAMESAKES; an unknown birth date fails the test
```

- [ ] **Step 3: Gate.** Count the games without a usable box score (forfeits included). **More than 2% of 1,563 (32 or more): stop, commit nothing, report to the owner.**
- [ ] **Step 4:** Settle each failure by looking at the game, not by loosening the test: `SCORE_DIFFERENCES` with a reason, `CODE_FIXES` (`tests/test_player_codes.py` now sees these seasons), `NAMESAKES`, `coaches.CORRECTIONS` and `coaches.ALIASES` for duplicates that `build_coaches.py` reports.
- [ ] **Step 5:** `check_early_seasons.py`: games and total points, rebounds and assists per player and season against `/v3/competitions/E/statistics/players/traditional`; prints every difference. Each one gets a line in the report.
- [ ] **Step 6:** Tests that read every file (`test_origins`, `test_coaches_page`) keep covering what they covered: take `ALL_SEASONS` where the page stays at 2007-08. `git diff` on the shared people files shows only added codes.
- [ ] **Step 7:** Report: games, missing starters, unknown coaches (count per season), differences. Both suites pass. Commit with `git add -f data_cache/player_games_200[0-6].csv`: `data: box scores, coaches and standings of 2000-01 to 2006-07`.

### Task 4: How each season was played

**Files:** Create `season_formats.py`, `tests/test_season_formats.py`. Modify `coach_pages.py` (`USECOLS`, `team_games`, `_stages`), `clubs.py`, `series_history.py`, `seasons.py`, `build_clubs.py`, `build_seasons.py`, `docs/constants.js`.

**Interfaces, produces:**
- `season_formats.SERIES_FINAL = 2000`: the one season with a final series and no Final Four
- `season_formats.playoff_round(season, phase, rnd) -> 'r16' | 'qf' | 'sf' | 'final' | None`: for `SERIES_FINAL` by round (11-13, 14-16, 17-21, 22-26); else `'qf'` for `PO`; `None` for all else (the Final Four has its own rule, `final_game`)
- `season_formats.wins_needed(season, round) -> int | None`: 2, 2, 3, 3 for 2000-01; `None` = work it out as today
- `season_formats.has_quarterfinals(season)` (False 2001-2003), `has_third_place(season)` (False 2000, 2001), `has_final_four(season)` (False 2000), `has_top16(season)` (True 2001-2015)
- `clubs.LAST_TOP16` stays, used by `has_top16`
- `coach_pages.USECOLS` includes `'round'`; `team_games` needs it only for `SERIES_FINAL`
- `seasons.final(...)` for 2000-01: `{winner: 'VIR', loser: 'BAS', score: [3, 2], date: '2001-05-10', gamecode: 169, ot: 0, best_of: 5}`; other seasons have no `best_of`
- `series_history.season_series` for 2000-01: slots `r1`-`r8`, `qf1`-`qf4`, `sf1`, `sf2`, `final`; `r(2i-1)` and `r(2i)` lead to `qf i`, `qf1` and `qf4` to `sf1`, as today; the host of game 1 comes first; label `Round of 16`, round `r16`
- `series_history.index_row`: `score` = wins for a final of several games, plus `best_of: 5`
- `docs/constants.js`: `FIRST_BOX_SEASON = 2000`, `FIRST_PBP_SEASON = 2007`, `hasReplay(season)`, `hasFinalFour(season)`

- [ ] **Step 1: Failing tests** on small hand-made seasons and on the committed files:
  - Stages 2000-01: loser in round 12 `ts`, in round 15 `po`, in the semifinals `ff`, BAS `final`, VIR `title` in every game of the final; an unfinished final (2-2) leaves both at `ff`. A round outside the table raises `ValueError` with `seasons == [2000]`.
  - Final Fours that season: VIR, BAS, FOR, AEK, nobody else. Home and away records include the final.
  - `season_series` on the real files: 2000 has 15 series, final `best_of_5`, wins 3-2, semifinals 3-0 and 3-0, `high_seed` of the final VIR. 2001: `sf1, sf2, final` only. 2002 and 2003: those and `third`. 2004 to 2006: 8 series, `best_of_3`.
  - A completed 2007-or-later season with a missing quarterfinal still raises; so does 2002 without a third-place game.
  - `format_facts`: 2000 `top16` False, `qf` `best_of_3`, `final_four` False, new key `r16` = `best_of_3` only there; 2001 `top16` True, `qf` None, `final_four` True.
  - `playoffs` puts `r16` before `qf`.
- [ ] **Step 2:** Implement. The phase stays `PO` in every file; only the stage changes.
- [ ] **Step 3:** Rebuild coaches, series, clubs, seasons (still on `ALL_SEASONS`) and starts: no byte changes. Commit `feat: a table of how each season was played`.

### Task 5: Careers, Records, Finder, search

**Files:** Modify `build_player_pages.py`, `player_pages.py`, `fetch_player_career_stats.py` (`build_name_index`), `story_text.py`; `docs/player.js`, `player.html`, `career-games.js`, `compare.js`, `finder-core.js`, `finder-tables.js`, `finder.js`, `finder.html`, `records.js`, `records.html`. Data they write.

**Interfaces:** consumes `BOX_SEASONS`, `COMPLETED_BOX_SEASONS`, `of_seasons`, `unknown_starters`, `hasReplay`. Produces: `st` is `null` in game and finder files where the starter is unknown; `pm` is `null` before 2007-08.

- [ ] **Step 1: Failing Python tests.**
  - `build_name_index`: a player whose last season is before `FIRST_SEASON` never takes a name from one with a later season, in either order. Two old namesakes: the later career wins.
  - `player_pages._cell('st', ...)`: `None` for a row in `unknown_starters`, else 0 or 1.
  - Built files: Navarro has 4,150 career points; `player_index.json` has the same code as before for every name it had before. (Look once, not a test, because ranks move with the season: Navarro about 8th in career points, Spanoulis about 5th.)
- [ ] **Step 2: Failing JS tests.**
  - `matchRow`: a condition on a `null` value never matches, with `ge` or `le`, also for negative values. `role: 'bench'` and `'starter'` both skip `st: null`.
  - `sortRows` on `pm`: rows without a value come last in both directions. `groupBySubject` ignores missing values for `best`.
  - `dateLink`: a link from 2007 on, plain text before. The same for the game log and the career highs in `player.js`.
  - `career-games.js` splits: `st: null` counts neither as starter nor as bench.
- [ ] **Step 3:** Implement and switch `build_player_pages.py` to `BOX_SEASONS`. The dagger and its note only for box rows from 2007-08 on. Finder with a plus-minus condition or sort and a range that starts earlier: "Plus-minus covers games since 2007-08." Missing starter in a table: `–`, with the title "Starters unknown".
- [ ] **Step 4:** Records: the subtitle says "EuroLeague only"; each tab says its own first season (career and season lists 2000-01; Game Highs, Comebacks, Game-Winners from their own files). Player count line: `N players · N seasons · 2000–YYYY` from the index, no year in the code.
- [ ] **Step 5:** Rebuild. `git diff --stat` on UNCHANGED is empty. Open Navarro, Papaloukas, Bodiroga, a player with a missing starter, both Baldwins, the Finder on 2004 and a plus-minus search, at 1280 and 360px; console clean. Commit `feat: Careers, Records and Game Finder since 2000-01`.

### Task 6: Coaches, Series, Clubs, Seasons: builders and sentences

**Files:** Modify `build_coaches.py`, `build_series.py`, `build_clubs.py`, `build_seasons.py`, `build_starts.py`, `seasons.py`, `club_story.py`, `season_story.py`, `club_history.py`, `page_data.py`. Data they write. In the tests, `monkeypatch.setattr(module, 'ALL_SEASONS', ...)` becomes `'BOX_SEASONS'` for these builders.

**Interfaces, produces:** season page `notes` may hold `{'key': 'forfeit', 'games': [{gamecode, home, away, score}]}` (scores from the schedule) and `{'key': 'split_europe'}` (2000-01). `trend.pts` comes from `pace.json` where it has the season, else from the box scores; `trend.pace` is all `None` before 2007.

- [ ] **Step 1: Failing tests.**
  - `EARLIER_TITLES` ends before 2000 except Maccabi's `2000` (SuproLeague, note kept): VIR `[1997]`, PAN `[1995, 1999]`, CSK without 2005, BAR gone. Titles counted since 2000-01 plus earlier ones equal the old totals for every club.
  - Standings show the official records with the forfeits; `clubs.season_rows`, streaks and ratings do not contain them.
  - Points per game: 2006 has a value, 2007 has `prev` = the 2006 value. `leaders['impact'] == []` for old seasons and no warning about a missing impact file.
  - `build_starts`: files `2000.json` to `2006.json` exist; `index.json` is byte for byte the same.
  - Sentences for 2000-01: "won the title, beating {t:BAS} 3-2 in the final series" (never "edging"); a series final is left out of "closest" and "most one-sided" final; a team out in round 11-13 "lost in the round of 16"; no sentence of that season says "Final Four".
  - Club sentences: when 2000-01 is among a club's Final Fours, "has been among the last four six times since 2000-01" instead of "reached six Final Fours"; when it is the only one, "reached the semifinals in {s:2000}" (AEK). The number equals the column. A club out in the 2000-01 quarterfinals gets no "one win short of the Final Four": its playoff record that season also holds the round of 16.
- [ ] **Step 2:** Implement; switch the five builders; `story_text.SINCE` takes `FIRST_BOX_SEASON`.
- [ ] **Step 3:** Rebuild in the order of `refresh_all.py`. Titles in `clubs/index.json`, `series/index.json`, `season_pages/index.json` and the coach files agree for all 25 champions. UNCHANGED is unchanged (`coach_decisions.json` and `timeouts` read coach names: check).
- [ ] **Step 4:** Read the generated sentences of all seven seasons and of the 24 new clubs; fix rules, not output. Commit `feat: coaches, series, clubs and seasons since 2000-01`.

### Task 7: The team pages

**Files:** Modify `docs/series-core.js`, `series.js`, `series.html`, `clubs-core.js`, `clubs.js`, `clubs.html`, `coaches-core.js`, `coaches.js`, `coaches.html`, `seasons-core.js`, `seasons.js`, `seasons.html`, `season-replay.js`, `nav.js`, `constants.js`, their JS tests.

- [ ] **Step 1: Failing JS tests.**
  - `parseState` takes `r1` to `r8`, not `r0` or `r9`. `groups` has "Round of 16" last, only when there are cards. `champion` for 2000-01: "Virtus Bologna beat Baskonia 3-2 in the final". `formatTxt` of a series in the final or semifinals never says "Final Four". `meetingsTitle(2000)` is "Regular-season meetings", 2001 names the Top 16.
  - `finishText` / `finishTxt` for 2000-01: `ff` is "Semifinals"; tiles for that season do not say "Final Four included".
  - `seriesRows` for a 2000-01 club: every series has its own opponent and wins (VIR: EST 2-0, LJU 2-0, FOR 3-0, BAS 3-2); needs the round in `games`, which the file has.
  - `formatLine`: 2000-01 "24 teams, 4 groups, round of 16, best-of-three quarterfinals, best-of-five semifinals and final"; 2001-02 "32 teams, 4 groups, Top 16, Final Four".
  - Trend rows without a value are left out. Links to Replay only with `hasReplay`: club records, series games, earlier meetings. A series game without one says "Final".
- [ ] **Step 2:** Implement. The spec's texts: the 2000-01 note ("Maccabi, Panathinaikos, CSKA and Efes played in a rival competition, the SuproLeague."), the forfeit note, and under the tables of Clubs and Coaches "2000-01 had no Final Four: its two losing semifinalists are counted in that column." `earlierText`: "(before 2000-01)", and for the SuproLeague title its note.
- [ ] **Step 3:** Names in `TEAM_NAMES`, a colour in `TEAM_COLORS` and search words in `nav.js`: AEK AEK Athens, COL Cologne, DYN Dynamo Moscow, EST Estudiantes, FOR Fortitudo Bologna, FRA Skyliners Frankfurt, JER Hapoel Jerusalem, LON London Towers, LUG Lugano, MES Krka Novo Mesto, NAP Napoli, OOS Oostende, OVA Ovarense, PAO PAOK, PAU Pau-Orthez, PEM Ural Great Perm, PER Peristeri, PES Pesaro, PET St. Petersburg Lions, TRE Treviso, UKS Ulker, VER Verona, WRO Slask Wroclaw, ZAD Zadar. Test: every team code in `clubs/index.json` has a name; every one but `UKS` has a logo and a thumbnail, and `UKS` shows its code.
- [ ] **Step 4:** Browser, 1280 and 360px, console clean: Series 2000 (list, `r3`, final), 2001, 2004; Clubs list, Virtus, Maccabi, Fenerbahce, Ulker, AEK, `team=ULK&season=2004`; Seasons 2000, 2001, 2003; coach Messina, Obradovic. Commit `feat: team pages since 2000-01`.

### Task 8: Greatest Teams, Awards, Rivalry Notes, Season Hub

**Files:** Modify `greatest_teams.py`, `build_greatest_teams.py`, `build_awards.py`, `awards_history.py`, `rivalry_notes.py`, `build_rivalry_notes.py`, `build_round_hooks.py`, `docs/greatest-teams.js`, `docs/greatest-teams.html`, `docs/awards.js`, `docs/hub-hooks.js`. Data they write.

- [ ] **Step 1: Failing tests.**
  - `greatest_teams.LEFT_OUT = {2000}`: no 2000-01 row, `seasons == [2001, last finished]`, and the spread `sd` is worked out without it. Maccabi 2004-05 is in the top 10.
  - Awards: `numbers_from == 2000`; winners of 2004 to 2006 have PIR numbers and no impact ones; every winner's code has a game for his club; Anthony Parker has a code; `titles` starts with Virtus 2000-01.
  - `rivalry_notes.SINCE == '2000-01'`; `_may_predate_data` uses `FIRST_BOX_SEASON`; no note uses plus-minus.
  - `dayCard`: no Replay link before 2007-08, the score stays; the Milestones card says "since 2000-01".
- [ ] **Step 2:** Implement, switch the builders to `BOX_SEASONS` and add the Greatest Teams note in the spec's words. Rebuild, UNCHANGED is unchanged.
- [ ] **Step 3:** Read the notes of ten pairs of current clubs and all milestones. Browser check of the four pages. Commit `feat: Greatest Teams, Awards, notes and hooks since 2000-01`.

### Task 9: Texts, About, reference and the last checks

**Files:** Modify every switched page's subtitle and meta text, `docs/nav.js`, `docs/about.html`, `CLAUDE.md` (the season rule: two lists), `superpowers/reference/{sources,players,teams,frontend,season-rollover}.md`, `superpowers/feature-ideas.md`. Create `tests/test_since_texts.py`.

- [ ] **Step 1: Failing test.** `SWITCHED` = the files of Careers, Finder, Clubs, Seasons, Series, Coaches, Greatest Teams, Records, Hub hooks. No `2007-08` or `2007–08` there except lines on a reviewed list with a reason each (percentile card, scoring clock card, plus-minus, the dagger). The pages that stay keep their text.
- [ ] **Step 2:** About: a section "The seasons before 2007-08" (what they have and lack, forfeits, 2000-01, Ulker, missing starters and coaches with the counts of the report), listed in the contents; every entry and figure that moved: coaches, the new-coach effect, Greatest Teams odds, Finder and Records counts, titles before the data. The tests that compare figures with the data must pass without being loosened.
- [ ] **Step 3: The night after.** In a copy of the worktree without `data_cache/player_games_2026*`, and with a `player_career_stats.json` stripped of its box rows (`strip_box_rows`), run `build_player_pages.py` with the current season's file put back: the old seasons are there again and the result equals the committed file. No workflow file changed.
- [ ] **Step 4: Full rebuild.** `refresh_all.py --no-fetch` plus the scripts of Task 1, Step 1; a second run changes nothing but the files noted there; UNCHANGED equals the baseline commit byte for byte (`git diff --stat <baseline> -- ...` is empty). Both suites.
- [ ] **Step 5: Check 6.** By eye, at 1280 and 360px: twenty careers (ten that cross 2007, ten that ended before), five clubs, all seven seasons, and the addresses in Review Focus 4. Findings and fixes go into the report. Commit `docs: the early seasons in About and the reference`.
- [ ] **Step 6:** Final review of the whole branch by one `opus` subagent, spec and Review Focus in hand; fix what it finds.
- [ ] **Step 7:** Bring in `origin/main`: take main's data files of the current season, rebuild the switched pages, both suites again. Then stop: the owner decides on merge and push.

## Calls made in this plan

- People lists of the old seasons only add; they never correct a value the site has today.
- A club whose Final Fours include 2000-01 "has been among the last four" that many times.
- Unknown starters are blank in game logs and match neither "starter" nor "bench".
- A name shared by an old and a newer player links to the newer one.
