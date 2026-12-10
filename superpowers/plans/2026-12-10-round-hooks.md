# Round-by-round extras Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Season Hub section with three cards (Milestones, Hot streaks, On this day) built from the box-score table.

**Architecture:** A pure-Python module (`round_hooks.py`) holds every rule; a pipeline script (`build_round_hooks.py`)
loads the box scores and this season's roster birth dates and writes two small JSON files; a browser module
(`docs/hub-hooks.js`) picks today's date and renders the cards on `index.html`.

**Tech Stack:** Python 3 + pandas + requests (pytest), vanilla JS (node:test), static HTML/CSS.

**Spec:** `superpowers/specs/2026-12-10-round-hooks-design.md`

## Global Constraints

- Career numbers come from `data_cache/player_games_{S}.csv`, every season since 2007-08, all phases; always labelled "since 2007-08". Read the CSVs with `dtype=player_games.DTYPES`.
- Milestone steps: points every 1,000; rebounds every 500; assists every 500; threes made every 100; games played every 100.
- Latest round: the (phase, round) of the latest game date in the current season's box scores; partly played rounds count as the games played so far.
- Played recently: the player appears in the box score of at least one of his team's last two games (his team = the team of his most recent game this season).
- Streak table (current season, games in date order, a game not played neither breaks nor extends): 20+ points PTS ≥ 20 min 3; Double figures PTS ≥ 10 min 8; A three made 3PM ≥ 1 min 8; 15+ PIR PIR ≥ 15 min 5; Double-double two of PTS/REB/AST ≥ 10 min 3.
- Each card shows at most 5 lines (On this day: up to 3 games plus one birthdays line); birthdays up to 5 names, oldest first, then "and N more".
- On this day: games from earlier calendar years only; ranked by PIR, ties by points; the page uses the visitor's own date.
- Birth dates from `GET https://api-live.euroleague.net/v2/competitions/E/seasons/E{S}/people?personType=J` (`person.code` = `player_id`, `person.birthDate`); fall back to the last cached file; with neither, birthdays are empty.
- Names via `PlayerNames`, links via `PlayerLinks.link(name, label, { code })`, Replay links `replay.html?season=S&game=GC`. Never format names ad hoc.
- No emoji in the section. Each card ends with the site name "Euroleague Analytics" in small muted text; Milestones carries "since 2007-08".
- Empty card → hidden; all empty or a data file fails → whole section hidden; the rest of the Hub unaffected.
- Output files rewritten only when their bytes change; a second run with the same inputs changes nothing.
- No hardcoded season year in scripts (`tests/test_no_hardcoded_season.py`); use `season_config.CURRENT_SEASON`.

## Review Focus

1. Early season (Round 1–2): no streak reaches its minimum and few milestones exist; the cards hide cleanly instead of showing empty boxes or errors.
2. A player traded mid-season: "played recently" must use his current team's last two games, not his old team's.
3. A double-round week: only milestones crossed in the later round show as "Reached"; streaks still count both games.
4. A player who reaches one milestone and is close to the next one (or close to two): one line for him per section, his biggest.
5. Untrusted text (names with apostrophes such as O'Neale, team names) reaching `innerHTML`: everything is escaped.

---

## File Structure

- Create `round_hooks.py`: pure functions (no file or network I/O except `fetch_birthdays`).
- Create `build_round_hooks.py`: CLI script, loads inputs, writes outputs.
- Create `docs/hub-hooks.js`: render functions + DOM bootstrap.
- Modify `docs/index.html`: section placeholder, inline styles, script tag.
- Modify `refresh_all.py`, `.github/workflows/refresh_data.yml`, `docs/about.html`, `CLAUDE.md`, `superpowers/feature-ideas.md`.
- Tests: `tests/test_round_hooks.py`, `tests/test_build_round_hooks.py`, `tests/js/hub-hooks.test.js`, `tests/test_hub_page.py` (extend).

### Task 1: Milestone and streak rules

**Files:**
- Create: `round_hooks.py`
- Test: `tests/test_round_hooks.py`

**Interfaces:**
- Produces (all take a DataFrame with the `player_games` columns):
  - `STEPS = {'pts': 1000, 'reb': 500, 'ast': 500, 'fg3m': 100, 'gp': 100}`
  - `STREAKS = [('pts20', 3), ('pts10', 8), ('three', 8), ('pir15', 5), ('dd', 3)]` (type key, minimum)
  - `latest_round(cur) -> tuple[str, int]` (phase, round)
  - `played_recently(cur, player_id) -> bool`
  - `milestones(games, season, limit=5) -> list[dict]`: dicts `{'kind': 'reached'|'upcoming', 'player_id', 'name', 'team', 'stat', 'value', 'gap'}` (`value` = the step reached or aimed at, e.g. 4000; `gap` 0 for reached).
  - `streaks(cur, limit=5) -> list[dict]`: dicts `{'player_id', 'name', 'team', 'type', 'length', 'all_season': bool}`.
  - `build_round_hooks(games, season) -> dict`: `{'season', 'phase', 'round', 'milestones': [...], 'streaks': [...]}`.

- [ ] **Step 1: Write the failing tests** with a small hand-built DataFrame helper `make_games(rows)` (fills unspecified stat columns with 0). Tests and assertions:
  - `test_latest_round_uses_latest_date`: games in RS round 14 (date D1) and RS round 15 (date D2 > D1) → `('RS', 15)`; a double-round week (round 15 on Tue, 16 on Thu) → `('RS', 16)`.
  - `test_reached_only_in_latest_round`: player at 990 career points scores 15 in the latest round → one `reached` entry, `stat 'pts'`, `value 1000`, `gap 0`; a player who crossed 1,000 in the previous round → no entry.
  - `test_upcoming_needs_gap_within_average`: career 3,988 pts, season average 14.0 → `upcoming`, `value 4000`, `gap 12`; career 3,950, average 14.0 (gap 50) → absent; games played 199 → upcoming `gp` with `gap 1`; 198 → absent.
  - `test_upcoming_needs_played_recently`: same player as above but absent from both of his team's last two games → absent; absent from the last game but present in the one before → present.
  - `test_traded_player_uses_current_team`: player's last game was for team B; team B's last two games include him → recent, even though team A played twice since.
  - `test_one_line_per_player_and_ordering`: a player who reached 500 assists and is 3 threes from 500 → only the `reached` line; reached entries come before upcoming; upcoming ranked by `gap / average` ascending; total capped at `limit`.
  - `test_streak_counts_played_games_only`: PIR 16,17,DNP,18,15,20 (5 played, all ≥15) → `type 'pir15'`, `length 5`; then a game with PIR 10 at the end → no pir15 streak.
  - `test_streak_minimums_and_ratio`: 3PM ≥1 in 7 straight → absent (min 8); 8 straight → present; a player with 10 straight double figures (ratio 1.25) and 4 straight 20+ (ratio 1.33) → one line, `pts20`.
  - `test_streak_requires_latest_round_game`: a streak whose last game is before the latest round → absent.
  - `test_all_season_flag`: a three in every one of his 15 games this season → `all_season True`; a 15-game streak after a miss in game 1 → `False`.
  - `test_double_double`: PTS 12, REB 10, AST 3 counts; PTS 25, REB 9, AST 9 does not.

- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_round_hooks.py -q` — expect failures (module missing).

- [ ] **Step 3: Implement** the functions in `round_hooks.py`. Career totals and `gp` (row count) are summed over all seasons; season averages over games played this season; `name` and `team` from the player's latest game. When more than `limit` milestones were reached, keep the larger ones (`value / STEPS[stat]` descending, then name).

- [ ] **Step 4: Run** the same command — all pass.

- [ ] **Step 5: Commit** `git add round_hooks.py tests/test_round_hooks.py && git commit -m "feat: milestone and streak rules for the Hub"`

### Task 2: On this day, birth dates and the pipeline script

**Files:**
- Modify: `round_hooks.py`
- Create: `build_round_hooks.py`
- Modify: `refresh_all.py` (new step right after "Build Player Pages", inside the same fetch block), `.github/workflows/refresh_data.yml` (add `data_cache/roster_${{ steps.season.outputs.season }}.json` to both the restore and save cache path lists)
- Test: `tests/test_round_hooks.py` (extend), `tests/test_build_round_hooks.py`

**Interfaces:**
- Consumes: Task 1's `build_round_hooks`.
- Produces:
  - `on_this_day(games, birthdays, per_day=6) -> dict`: keys `'MM-DD'` for all 366 days including `'02-29'`; each `{'games': [...], 'birthdays': [...]}`. Game dicts `{'year', 'season', 'gamecode', 'player_id', 'name', 'team', 'opp', 'pts', 'reb', 'ast', 'pir'}`, ranked PIR desc then PTS desc, top `per_day` (the page drops current-year games and shows 3, so 6 leaves room). Birthday dicts `{'player_id', 'name', 'year'}` ordered by `year` ascending (oldest first).
  - `fetch_birthdays(season, cache_path, get=requests.get) -> list[dict]`: `{'player_id', 'name', 'birth_date': 'YYYY-MM-DD'}`; on success writes `cache_path`; on any request/parse error returns the cached list, or `[]` with no cache.
  - `build_round_hooks.py`: `main(csv_glob=..., out_dir='docs/data/current', roster_cache=f'data_cache/roster_{CURRENT_SEASON}.json', get=requests.get) -> int`. Writes `round_hooks.json` and `on_this_day.json` with `json.dumps(..., ensure_ascii=False, sort_keys=True, separators=(',', ':'))`, through `build_player_pages._write_if_changed`. Birthdays limited to players with a game this season. Exits 0 and writes nothing when there are no current-season games.

- [ ] **Step 1: Write the failing tests**
  - `test_on_this_day_keys_and_ranking`: 366 keys incl. `'02-29'`; two games on 10 Dec (PIR 49 and 39) → order 49, 39; a PIR tie broken by points.
  - `test_on_this_day_birthdays`: two players born 10 Dec 1986 and 1992 → `'12-10'` birthdays in that order with `year` 1986, 1992.
  - `test_fetch_birthdays_parses_and_caches`: fake `get` returning `{'data': [{'person': {'code': '006590', 'name': 'BEAUBOIS, RODRIGUE', 'birthDate': '1988-02-24T00:00:00'}}]}` → `[{'player_id': '006590', 'name': 'BEAUBOIS, RODRIGUE', 'birth_date': '1988-02-24'}]`, cache file written.
  - `test_fetch_birthdays_falls_back`: fake `get` raising → returns cached list; no cache → `[]`.
  - `test_build_script_writes_once` (in `tests/test_build_round_hooks.py`, `tmp_path` only, never the real `docs/`): fixture CSVs for two seasons → both files written; second `main()` call → files byte-identical and not rewritten (mtime unchanged).
  - `test_build_script_no_current_games`: only past-season CSVs → returns 0, no files written.

- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_round_hooks.py tests/test_build_round_hooks.py -q` — expect failures.

- [ ] **Step 3: Implement** `on_this_day`, `fetch_birthdays` (10s timeout; the request needs no headers), `build_round_hooks.py`, the `refresh_all.py` step (`('Build Round Hooks', run_step('Building Hub milestones, streaks and On this day', 'build_round_hooks.py'))`) and the workflow cache paths.

- [ ] **Step 4: Run** the full suite `.venv/Scripts/python.exe -m pytest tests/ -q` — all pass.

- [ ] **Step 5: Commit** `git commit -m "feat: build Hub round hooks and On this day data"`

### Task 3: The Hub cards

**Files:**
- Create: `docs/hub-hooks.js`
- Modify: `docs/index.html` (`<section id="hub-hooks" class="hub-hooks" aria-label="Milestones, streaks and history"></section>` directly after `#hub-latest`; inline styles next to `.hub-latest`; `<script src="hub-hooks.js"></script>` after `hub-latest.js`)
- Test: `tests/js/hub-hooks.test.js`, `tests/test_hub_page.py` (extend)

**Interfaces:**
- Consumes: the two JSON files from Task 2.
- Produces (exported for Node, same module shape as `hub-latest.js`): `pickDay(otd, date) -> {games, birthdays}`, `milestoneText(m)`, `streakText(s)`, `renderHubHooks(hooks, day, deps) -> string` (`''` when every card is empty). `deps` = `{ short, surname, playerLink, names }`, built like `hub-latest.js`.

Copy (exact):
- Section heading: `Round 15 · Milestones, streaks and history` for phase `RS`; for other phases use the phase name (`Play-in`, `Playoffs`, `Final Four`, `Top 16`) followed by ` · Milestones, streaks and history`.
- Stat words: `pts` points, `reb` rebounds, `ast` assists, `fg3m` threes, `gp` games. Numbers with thousands separators (`4,000`).
- Reached: `500 assists`, `1,000 points`. Upcoming: `12 from 4,000 points`, `1 from 500 threes`, `1 from 200 games`.
- Streaks, straight: `3 straight 20-point games`, `12 straight double-digit games`, `9 straight games with a three`, `11 straight 15+ PIR games`, `4 straight double-doubles`. All season: `20+ points in all 3 games`, `double figures in all 12 games`, `a three in all 15 games`, `15+ PIR in all 11 games`, `a double-double in all 3 games`.
- Card titles: `Milestones` (subheads `Reached`, `Coming up`), `Hot streaks`, `On this day · 10 Dec` (day and short English month name). Footers: `Euroleague Analytics · since 2007-08` (Milestones), `Euroleague Analytics` (others).
- On-this-day game line: `2009 ` + `PlayerNames.short(name)` + ` 34 pts 16 reb 1 ast · PAR vs IST`, linked to Replay. Birthdays line: `Birthdays: ` + surnames (`PlayerNames.surname`) with ages, e.g. `Birthdays: Novi (38), Ney (34)`, plus `and N more`.

- [ ] **Step 1: Write the failing tests** (`tests/js/hub-hooks.test.js`):
  - `pickDay` for 10 Dec 2026 drops games from 2026, keeps 3 earliest-ranked from earlier years, computes ages (born 1988 → 38).
  - `pickDay` for 29 Feb 2028 reads `'02-29'`; a missing key → empty lists.
  - `milestoneText` and `streakText` produce every exact string in the copy list above.
  - `renderHubHooks` with no milestones and no streaks but a day with games → only the On this day card; all empty → `''`.
  - A name `O'NEALE, ROYCE` and a team code `<b>` are escaped in the output (no raw `<b>`).
  - Birthdays: 7 names → 5 shown plus `and 2 more`, oldest first.
  - Extend `tests/test_hub_page.py`: `id="hub-hooks"` comes after `id="hub-latest"`; `hub-hooks.js` loads after `player-links.js` and `hub-latest.js`; `hub-hooks.js` fetches only `round_hooks.json` and `on_this_day.json`.

- [ ] **Step 2: Run** `node --test tests/js/*.test.js` and `.venv/Scripts/python.exe -m pytest tests/test_hub_page.py -q` — new tests fail.

- [ ] **Step 3: Implement** `docs/hub-hooks.js` (fetch both files in parallel after `PlayerLinks.ready`; on any failure set `hidden` on the section) and the `index.html` changes. Cards in a CSS grid of three columns, one column under 700px; each card uses the existing `.card` look.

- [ ] **Step 4: Run** both suites — all pass. Then serve `docs/` (`python -m http.server 8765 --bind 127.0.0.1`) and check the Hub at 390px and 1280px: three cards (stacked on phone), names link, Replay links open, no page errors.

- [ ] **Step 5: Commit** `git commit -m "feat: milestones, streaks and On this day on the Season Hub"`

### Task 4: Real data, docs

**Files:**
- Generated: `docs/data/current/round_hooks.json`, `docs/data/current/on_this_day.json`
- Modify: `docs/about.html` (Season Hub description: the three cards and "since 2007-08"), `CLAUDE.md` (Key Data Files: the two JSON files, written by `build_round_hooks.py`; `data_cache/roster_{S}.json` birth-date cache), `superpowers/feature-ideas.md` (item 3 marked done in the Done section, branch name until merged)

- [ ] **Step 1: Run** `.venv/Scripts/python.exe build_round_hooks.py` on the real data, then run it again: the second run writes nothing.
- [ ] **Step 2: Check** the outputs against the data as of Round 15: Clyburn `reached` 500 assists and Moses Wright `reached` 1,000 points; Mike James absent (last played Round 3); Vezenkov's 15+ PIR streak at 11; `on_this_day.json` under 100KB raw; `'12-10'` lists Marić (2009, PIR 49) first.
- [ ] **Step 3: Update** About, CLAUDE.md and feature-ideas.
- [ ] **Step 4: Run** both full suites — all pass.
- [ ] **Step 5: Commit** `git commit -m "data+docs: round hooks on real data, About, CLAUDE.md, feature list"`
