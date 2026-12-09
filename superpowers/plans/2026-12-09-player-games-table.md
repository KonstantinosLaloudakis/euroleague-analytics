# Player-Games Table Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One CSV per season (`data_cache/player_games_{S}.csv`, 2007–2026) with one row per player per game: the
official box-score line plus game context.

**Architecture:** A new fetch script calls the Euroleague API's per-game player box score, normalizes it to one row
per player who played, joins date/phase/round from that season's schedule feed, and appends to the season CSV through
the existing `incremental_fetch.fetch_missing_games` (only new games are requested; resumable). A validation script
compares the result with the 2024–26 box scores and the Records page's single-game highs.

**Tech Stack:** Python 3, pandas, `euroleague_api` (`BoxScoreData`), `requests` + `xmltodict` (schedule), pytest.

**Spec:** `superpowers/specs/2026-12-09-player-games-table-design.md`

## Global Constraints

- Columns, in this order: `season, gamecode, date, phase, round, team, opp, home, won, team_pts, opp_pts, player_id,
  player_name, starter, minutes, pts, fg2m, fg2a, fg3m, fg3a, ftm, fta, oreb, dreb, reb, ast, stl, tov, blk,
  blk_against, pf, fd, pir, plus_minus`.
- `player_id` strips one leading `P` (`PBFY` → `BFY`, `P003367` → `003367`); IDs without a leading `P` are unchanged.
- `minutes` is decimal minutes rounded to 2 places (`'32:03'` → `32.05`).
- `date` is ISO `YYYY-MM-DD`; `home`, `won`, `starter` are booleans.
- No hardcoded season years in scripts (`tests/test_no_hardcoded_season.py`); use `season_config`
  (`CURRENT_SEASON`, `ALL_SEASONS`).
- No site (`docs/`) changes in this plan.
- Run tests with `.venv/Scripts/python.exe -m pytest tests/ -q`. Work on branch `feat/player-games-table`.

## Review Focus

1. **DNP and zero-minute rows** (`Minutes` `'DNP'`, `''`, `None`/NaN, `'00:00'`): dropped, never a crash or a 0-minute
   row. Pinned in Task 1 (`test_drops_team_total_and_dnp_rows`).
2. **API returns an empty frame for a played game** (throttling): retried by `fetch_with_retry`, reported as failed,
   and the CSV never loses rows. Pinned in Task 2 (`test_empty_api_result_is_reported_not_written`).
3. **Box score for a gamecode missing from the schedule:** the row is still written with empty
   `date`/`phase`/`round`, and the validation report lists it. Pinned in Task 1
   (`test_missing_schedule_row_leaves_context_empty`) and Task 3 (`test_coverage_lists_games_without_dates`).
4. **Re-running a complete season** makes zero API calls (resumable backfill). Pinned in Task 2
   (`test_rerun_complete_season_makes_no_calls`).
5. **Overtime games:** minutes above 40 and team points in the 100s parse correctly. Pinned in Task 1
   (`test_parse_minutes`).

---

### Task 1: Box-score normalization

**Files:**
- Create: `player_games.py`
- Test: `tests/test_player_games.py`

**Interfaces:**
- Consumes: nothing from other tasks. Input frames have the columns of `BoxScoreData.get_players_boxscore_stats`:
  `Season, Gamecode, Home, Player_ID, IsStarter, IsPlaying, Team, Dorsal, Player, Minutes, Points, FieldGoalsMade2,
  FieldGoalsAttempted2, FieldGoalsMade3, FieldGoalsAttempted3, FreeThrowsMade, FreeThrowsAttempted,
  OffensiveRebounds, DefensiveRebounds, TotalRebounds, Assistances, Steals, Turnovers, BlocksFavour, BlocksAgainst,
  FoulsCommited, FoulsReceived, Valuation, Plusminus`. The `Team` and `Total` rows have `Player_ID` = `'Team'` /
  `'Total'`; `Home` is 1 for the home side, 0 for away.
- Produces:
  - `COLUMNS: list[str]` (the Global Constraints order)
  - `parse_minutes(value) -> float | None`
  - `normalize_player_id(value) -> str`
  - `schedule_context(schedule_rows: list[dict]) -> dict[int, dict]` — gamecode → `{'date': 'YYYY-MM-DD', 'phase':
    str, 'round': int}` from rows shaped like `schedule_{S}.json` (`gamecode` `'E2007_8'`, `date` `'Oct 25, 2007'`,
    `round` = phase code, `gameday` = round number as string)
  - `game_rows(box: pd.DataFrame, season: int, gamecode: int, context: dict | None) -> pd.DataFrame` — one row per
    player who played, columns exactly `COLUMNS`

- [ ] **Step 1: Create the branch**

Run: `git checkout -b feat/player-games-table`

- [ ] **Step 2: Write the failing tests** in `tests/test_player_games.py` (same `sys.path.insert` header as
  `tests/test_fetch_lineups.py`). Build a small box frame helper `_box()` with two home players, one away player, a
  home DNP player, an away `00:00` player, and `Team`/`Total` rows for both sides (home total 88, away total 81).

```python
def test_parse_minutes():
    assert parse_minutes('32:03') == 32.05
    assert parse_minutes('45:30') == 45.5      # overtime
    assert parse_minutes('01:23') == 1.38
    for v in ('DNP', '', None, float('nan'), '00:00'):
        assert parse_minutes(v) is None

def test_normalize_player_id():
    assert normalize_player_id('PBFY') == 'BFY'
    assert normalize_player_id('P003367') == '003367'
    assert normalize_player_id(' PTFV ') == 'TFV'
    assert normalize_player_id('014163') == '014163'

def test_schedule_context():
    ctx = schedule_context([{'gamecode': 'E2007_8', 'date': 'Oct 25, 2007', 'round': 'RS', 'gameday': '1',
                             'played': 'true'}])
    assert ctx == {8: {'date': '2007-10-25', 'phase': 'RS', 'round': 1}}

def test_drops_team_total_and_dnp_rows():
    out = game_rows(_box(), 2007, 1, {'date': '2007-10-25', 'phase': 'RS', 'round': 1})
    assert list(out.columns) == COLUMNS
    assert len(out) == 3                                   # 2 home + 1 away who played
    assert not out['player_id'].isin(['Team', 'Total']).any()
    assert out['minutes'].gt(0).all()

def test_game_context_and_result():
    out = game_rows(_box(), 2007, 1, {'date': '2007-10-25', 'phase': 'RS', 'round': 1})
    home = out[out['home']].iloc[0]
    assert (home['team_pts'], home['opp_pts'], home['won']) == (88, 81, True)
    assert home['opp'] == <away team code in _box()>
    away = out[~out['home']].iloc[0]
    assert (away['team_pts'], away['opp_pts'], away['won']) == (81, 88, False)
    assert (home['season'], home['gamecode'], home['date'], home['phase'], home['round']) == (2007, 1, '2007-10-25', 'RS', 1)

def test_stat_mapping():
    # one player row with every stat distinct; assert each output column maps from its source:
    # pts<-Points, fg2m/fg2a<-FieldGoalsMade2/Attempted2, fg3m/fg3a, ftm/fta, oreb<-OffensiveRebounds,
    # dreb<-DefensiveRebounds, reb<-TotalRebounds, ast<-Assistances, stl<-Steals, tov<-Turnovers,
    # blk<-BlocksFavour, blk_against<-BlocksAgainst, pf<-FoulsCommited, fd<-FoulsReceived, pir<-Valuation,
    # plus_minus<-Plusminus, starter<-IsStarter==1, player_name<-Player
    ...

def test_missing_schedule_row_leaves_context_empty():
    out = game_rows(_box(), 2007, 1, None)
    assert out['date'].isna().all() and out['phase'].isna().all() and out['round'].isna().all()
    assert len(out) == 3
```

- [ ] **Step 3: Run the tests to verify they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_player_games.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'player_games'`

- [ ] **Step 4: Implement `player_games.py`** with the interfaces above. Module docstring says what the table is
  and where it is written. Team points come from each side's `Total` row `Points`; `opp` is the other side's `Team`
  code. Date parsing: `datetime.strptime(s, '%b %d, %Y')`.

- [ ] **Step 5: Run the tests to verify they pass**

Run: `.venv/Scripts/python.exe -m pytest tests/test_player_games.py -q`
Expected: all pass

- [ ] **Step 6: Commit**

```bash
git add player_games.py tests/test_player_games.py superpowers/feature-ideas.md superpowers/specs/2026-12-09-player-games-table-design.md superpowers/plans/2026-12-09-player-games-table.md
git commit -m "feat: normalize official box scores into player-game rows"
```

---

### Task 2: Fetch script, schedules and pipeline wiring

**Files:**
- Create: `fetch_player_games.py`
- Modify: `fetch_schedule.py` (`fetch_and_cache_schedule` gets an `out_dir` parameter)
- Modify: `refresh_all.py` (Phase 1 step after `fetch_schedule.py`)
- Modify: `.github/workflows/refresh_data.yml` (restore + save cache paths)
- Modify: `.gitignore`, `CLAUDE.md`
- Test: `tests/test_fetch_player_games.py`, `tests/test_pipeline_order.py`

**Interfaces:**
- Consumes: Task 1's `game_rows`, `schedule_context`, `COLUMNS`; `incremental_fetch.played_gamecodes(path)`,
  `incremental_fetch.fetch_missing_games(cache_path, gamecodes, fetch_one, gamecode_col=..., sleep=...)`.
- Produces:
  - `fetch_and_cache_schedule(season=CURRENT_SEASON, out_dir='.')` — writes `{out_dir}/schedule_{S}.json` and
    `{out_dir}/official_schedule_{S}.xml`; default behavior unchanged.
  - `fetch_player_games.schedule_path(season: int) -> str` — `schedule_{S}.json` (repo root) for `CURRENT_SEASON`,
    `data_cache/schedule_{S}.json` for every other season.
  - `fetch_player_games.fetch_season(season: int, box=None, sleep=None) -> tuple[pd.DataFrame, list[int]]` — ensures
    the season's schedule exists (fetching past seasons once into `data_cache/`), then fetches missing games into
    `data_cache/player_games_{S}.csv` with `gamecode_col='gamecode'`. `box` defaults to `BoxScoreData('E')`; tests
    pass a fake with `get_players_boxscore_stats(season, gamecode)`.
  - CLI: `python fetch_player_games.py [--season S] [--all]`; `--all` loops over `ALL_SEASONS` and prints a per-season
    summary (rows, games, failed gamecodes).

- [ ] **Step 1: Write the failing tests** in `tests/test_fetch_player_games.py`. Use `tmp_path` +
  `monkeypatch.chdir(tmp_path)` with a `data_cache/` folder and a two-game schedule JSON written at
  `schedule_path(season)`; a fake box object that counts calls and returns a `_box()`-style frame (reuse the helper
  from `tests/test_player_games.py` by importing it); `sleep=lambda s: None`.

```python
def test_schedule_path_current_vs_past():
    assert schedule_path(CURRENT_SEASON) == f'schedule_{CURRENT_SEASON}.json'
    past = ALL_SEASONS[0]
    assert schedule_path(past) == os.path.join('data_cache', f'schedule_{past}.json')

def test_fetch_season_writes_normalized_csv(...):
    df, failed = fetch_season(past, box=fake, sleep=no_sleep)
    assert failed == []
    on_disk = pd.read_csv(os.path.join('data_cache', f'player_games_{past}.csv'))
    assert list(on_disk.columns) == COLUMNS
    assert set(on_disk['gamecode']) == {1, 2}

def test_rerun_complete_season_makes_no_calls(...):
    fetch_season(past, box=fake, sleep=no_sleep)
    calls = fake.calls
    fetch_season(past, box=fake, sleep=no_sleep)
    assert fake.calls == calls

def test_empty_api_result_is_reported_not_written(...):
    # fake returns an empty DataFrame for gamecode 2, a full box for gamecode 1
    df, failed = fetch_season(past, box=fake, sleep=no_sleep)
    assert failed == [2]
    assert set(pd.read_csv(csv_path)['gamecode']) == {1}
```

Add to `tests/test_pipeline_order.py`:

```python
def test_player_games_fetched_after_schedule():
    order = _step_order()
    assert order.index('fetch_schedule.py') < order.index('fetch_player_games.py')
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_fetch_player_games.py tests/test_pipeline_order.py -q`
Expected: FAIL (`No module named 'fetch_player_games'`; `'fetch_player_games.py' is not in list`)

- [ ] **Step 3: Add `out_dir` to `fetch_and_cache_schedule`** in `fetch_schedule.py`; both output paths join
  `out_dir`. The `--force` / caching behavior is unchanged.

- [ ] **Step 4: Implement `fetch_player_games.py`.** `fetch_one(gc)` calls
  `box.get_players_boxscore_stats(season, gc)`, returns an empty frame if the API returned nothing, otherwise
  `game_rows(raw, season, gc, context.get(gc))`. Past-season schedules are fetched with
  `fetch_and_cache_schedule(season, out_dir='data_cache')` only when the file is missing (no `--force`: a finished
  season's schedule does not change).

- [ ] **Step 5: Wire it into the pipeline and CI**
  - `refresh_all.py`: add `('Fetch Player Games', run_step('Fetching per-game player box scores',
    'fetch_player_games.py'))` directly after the Fetch Schedule step.
  - `refresh_data.yml`: add `data_cache/player_games_${{ steps.season.outputs.season }}.csv` to the path lists of both
    "Restore fetch caches" and "Save fetch caches".
  - `.gitignore`: under the current-season fetch caches block add `data_cache/player_games_*.csv` and
    `data_cache/official_schedule_*.xml`.
  - `CLAUDE.md`: in "Annual season rollover" step 6 add `data_cache/player_games_{prev}.csv` to the `git add -f`
    list; in "Key Data Files" add `data_cache/player_games_{season}.csv — Official per-player per-game box scores,
    all seasons since 2007-08 (written by fetch_player_games.py)`; in the Phase 1 line of the pipeline diagram add
    `fetch_player_games.py`.

- [ ] **Step 6: Run the full suite**

Run: `.venv/Scripts/python.exe -m pytest tests/ -q`
Expected: all pass, including `test_no_hardcoded_season.py`

- [ ] **Step 7: Commit**

```bash
git add fetch_player_games.py fetch_schedule.py refresh_all.py .github/workflows/refresh_data.yml .gitignore CLAUDE.md tests/test_fetch_player_games.py tests/test_pipeline_order.py
git commit -m "feat: fetch per-game player box scores for any season"
```

---

### Task 3: Validation script

**Files:**
- Create: `check_player_games.py`
- Test: `tests/test_check_player_games.py`

**Interfaces:**
- Consumes: Task 2's CSVs (`data_cache/player_games_{S}.csv`) and `schedule_path(season)`;
  `mvp_all_game_stats_{S}.json` (list of games; each has `Gamecode`, `local.players` / `road.players` lists of
  `{'player': {'person': {'code': str}}, 'stats': {'points': float, 'timePlayed': float seconds, ...}}`);
  `docs/data/current/game_highs.json` (keys `points`, `rebounds`, `assists`, `threes`, `pir`; each a list of
  `{'season', 'gamecode', 'player', 'line': {stat: value}}`).
- Produces:
  - `compare_with_mvp_stats(table: pd.DataFrame, mvp_games: list[dict]) -> list[str]` — one message per player-game
    whose `pts`, `reb` (`totalRebounds`), `ast` (`assistances`) or `pir` (`valuation`) differ, or that is in one
    source and not the other (players with `timePlayed` 0 count as absent).
  - `compare_with_game_highs(tables: dict[int, pd.DataFrame], highs: dict) -> list[str]` — one message per high line
    whose stat differs from the table. Map `points→pts, rebounds→reb, assists→ast, threes→fg3m, pir→pir`.
    Play-by-play highs are approximate, so the report lists differences rather than failing.
  - `coverage(table: pd.DataFrame, played: list[int]) -> dict` — `{'games': int, 'rows': int, 'missing':
    [gamecodes played but absent], 'no_date': [gamecodes with empty date]}`.
  - CLI: `python check_player_games.py` prints, per season in `ALL_SEASONS`, rows / games / missing / no_date; then
    the mismatch counts and the first 20 messages of each comparison. Exit code 0 always (it is a report).

- [ ] **Step 1: Write the failing tests**

```python
def test_compare_with_mvp_stats_flags_only_differences():
    # table: player '014163' game 5 pts 11; player 'AAA' game 5 pts 7
    # mvp: game 5, '014163' points 11, 'AAA' points 9, 'BBB' timePlayed 0
    msgs = compare_with_mvp_stats(table, mvp)
    assert len(msgs) == 1 and 'AAA' in msgs[0] and 'pts' in msgs[0]

def test_compare_with_mvp_stats_reports_missing_player():
    # mvp has 'CCC' with timePlayed 600, table does not
    assert any('CCC' in m for m in compare_with_mvp_stats(table, mvp))

def test_compare_with_game_highs():
    highs = {'points': [{'season': 2023, 'gamecode': 286, 'player': '008962', 'line': {'points': 50}}],
             'rebounds': [], 'assists': [], 'threes': [], 'pir': []}
    ok = {2023: <table with that player-game pts 50>}
    assert compare_with_game_highs(ok, highs) == []
    off = {2023: <same with pts 48>}
    assert len(compare_with_game_highs(off, highs)) == 1

def test_coverage_lists_games_without_dates():
    # table has gamecodes 1 (dated) and 2 (date empty); played = [1, 2, 3]
    assert coverage(table, [1, 2, 3]) == {'games': 2, 'rows': len(table), 'missing': [3], 'no_date': [2]}
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_check_player_games.py -q`
Expected: FAIL with `No module named 'check_player_games'`

- [ ] **Step 3: Implement `check_player_games.py`** with the interfaces above. Seasons whose CSV is missing are
  printed as "not fetched" and skipped.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/Scripts/python.exe -m pytest tests/test_check_player_games.py -q`
Expected: all pass

- [ ] **Step 5: Commit**

```bash
git add check_player_games.py tests/test_check_player_games.py
git commit -m "feat: validation report for the player-games table"
```

---

### Task 4: Backfill all seasons and verify

Operational task: run by the session that owns the branch (not a code subagent), because it makes ~5,500 API calls
and takes one to two hours.

**Files:**
- Create (data): `data_cache/player_games_{S}.csv` and `data_cache/schedule_{S}.json` for every past season
- Modify: `superpowers/feature-ideas.md` (move step 0 to Done, after merge)

- [ ] **Step 1: Run the backfill in the background**

Run: `.venv/Scripts/python.exe fetch_player_games.py --all`
Expected: a summary line per season; failed gamecodes listed. Re-run the same command until no season reports
failures (each re-run requests only the missing games).

- [ ] **Step 2: Run the validation report**

Run: `.venv/Scripts/python.exe check_player_games.py`
Expected: `missing` empty for every season; 0 mismatches against `mvp_all_game_stats` for 2024–26 (anything else is
investigated before committing); game-highs differences listed and spot-checked against one game on the official
site. Games the API cannot serve are recorded in the commit message.

- [ ] **Step 3: Run the full test suite**

Run: `.venv/Scripts/python.exe -m pytest tests/ -q`
Expected: all pass

- [ ] **Step 4: Commit the data**

Past seasons only (the current season stays in the CI cache):

```bash
git add -f data_cache/player_games_*.csv   # then unstage the current season's file
git restore --staged data_cache/player_games_$(.venv/Scripts/python.exe -c "import season_config as s; print(s.CURRENT_SEASON)").csv
git add data_cache/schedule_*.json
git commit -m "data: player-games table for all past seasons"
```

- [ ] **Step 5: Mark step 0 done** in `superpowers/feature-ideas.md` under "Done" with the merge commit, once
  merged.
