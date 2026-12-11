# Percentile Cards Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A percentile card on Careers and Compare, ranking a player's season against the same season or against all completed seasons since 2007-08, with a downloadable 1200×1350 image.

**Architecture:**
- **Pipeline:** `percentiles.py` holds the pure ranking logic. `build_percentiles.py` reads the box-score CSVs, the career data (for duplicate-ID aliases) and `dashboard.json` (impact metrics, positions), and writes `docs/data/percentiles/{S}.json`.
- **Front end:** `docs/percentile-card.js` turns a season file into a view model, HTML and a canvas image. `player.js` and `compare.js` load the file and mount the card.

**Tech Stack:** Python 3 + pandas + pytest; vanilla JS (no build step) + `node --test`; Canvas 2D API.

**Spec:** `superpowers/specs/2026-12-11-percentile-cards-design.md` (binding; read it alongside your task)

## Global Constraints

- **Stat keys, in this order:** `min, pts, reb, ast, stl, blk, tov, fg2_pct, fg3_pct, ft_pct, ts_pct, pir`. `tov` is lower-better.
- **Impact keys, in this order:** `rapm, wpa, tpm40, mvp`. These are for the current season only.
- **Labels:** Minutes, Points, Rebounds, Assists, Steals, Blocks, Turnovers, 2P%, 3P%, FT%, True shooting, PIR | RAPM, WPA, TPM per 40, MVP score.
- **True shooting:** pts / (2 × (fg2a + fg3a + 0.44 × fta)) × 100.
- **Games threshold:** gp ≥ max(5, ceil(season_max_gp / 3)), where season_max_gp is the most games any player played that season. Each season uses its own threshold.
- **Shooting limits per game:** 2P% needs fg2a ≥ 1.5, 3P% needs fg3a ≥ 1.0, FT% needs fta ≥ 1.0, true shooting needs fg2a + fg3a ≥ 2.0. Below a limit the value shows but the rank is null.
- **Percentile:**
  - Formula: pct = floor(100 × (below + 0.5 × (equal − 1)) / (n − 1) + 0.5).
  - *below* = peers with a worse value. *equal* = peers with the same value, himself included. n = peers including himself. n = 1 → 100.
  - A player ranked against a pool he isn't in is added to it (n = pool + 1).
  - Ranks use unrounded values. File values are rounded to 1 decimal, and percentiles are integers.
- **All-seasons pool:** qualifying player-seasons of the completed seasons only (`season_config.COMPLETED_SEASONS`). Current-season players are ranked against it as if added.
- **Season totals:** from `data_cache/player_games_{S}.csv` (read with `player_games.DTYPES`; strip `player_id`).
  - All phases count.
  - A traded player gets one row, with his team taken from his latest game (by date, then gamecode).
  - Box codes are mapped with `player_pages.find_aliases` against `player_career_stats.json` players.
- **File path:** `docs/data/percentiles/{S}.json`, one per season, using the JSON shape in the spec's Data section.
  - Written with `build_player_pages._dump` + `_write_if_changed`, so a second run changes nothing.
  - Only the current season's file has `impact`, `iv`, `is`, `ip`, `pos`, `p` and `peers.position`.
  - These are present only when `dashboard.json`'s `season` equals `CURRENT_SEASON`.
- **Impact:**
  - Sources: `rapm[].RAPM` and `tpm[].tpm_40`, matched by exact `player` name, then `fetch_player_career_stats.normalize_name`, then `normalize_name` with all whitespace removed (real case: `ALSTON JR., DERRICK` vs `ALSTON JR. , DERRICK`); `player_stats[].wpa` and `.mvp_score` by `code`.
  - Peers: games-qualified current-season players with a value.
  - A player who doesn't qualify gets null impact ranks.
- **Position:** `player_stats[].position` (Guard/Forward/Center), current season, This season mode only.
- **Colours:**
  - Bars use the one-hue purple ramp `HeatShade.scale` / `HeatShade.style` (`docs/heat-shade.js`). No red/blue.
  - On Compare, the paired bars use Compare's player colours (`lastTeamInk`).
- **Image:**
  - 1200×1350 PNG drawn with the Canvas 2D API, after `document.fonts.ready`. Outfit for titles, Inter for text.
  - Team logo from `logos/{CODE}.png`. No player photo.
  - Footer: "Euroleague Analytics · since 2007-08".
  - File name: `{surname}-{label}-percentiles.png`, or `{surnameA}-vs-{surnameB}-percentiles.png`, in lowercase ASCII.
- **Copy:**
  - "Percentiles"
  - "This season" / "All seasons since 2007-08"
  - "vs 241 players with 5+ games"
  - "vs 98 forwards with 5+ games"
  - "vs 5,148 seasons, 2007-08 to 2025-26"
  - "Too few games to rank: 3 of 5 needed"
  - "Too few attempts to rank"
  - "Impact · this season only"
  - "Download image"

## Review Focus

1. **Name-only impact rows:** a name in `rapm` or `tpm` with no box-score match, or a name shared by two current players, gets no impact value and no crash. It is listed in the step output. Test in Task 1.
2. **Odd seasons:** a season with very few games, like an early-season current year or a short 2019-20, uses its own threshold. When every player is below the shooting limits, the stat's ranks are all null, never a division by zero. Tests in Task 1.
3. **Phone width:** values like `785.8` and `+2.1` plus a bar and a number fit 390px. The image looks the same whether drawn from a 390px or a 1280px window. This is checked in the Task 4 browser step.
4. **Players missing from a season file:** a player with career seasons the box scores lack (a season file without his code) gets a hidden card on Careers and a short note on Compare, never an error. Tests in Task 3.
5. **Older dashboard:** with `dashboard.json` missing or holding last season, the current file has no impact or position keys, and the card hides those parts. Tests in Task 2 (file) and Task 3 (model).

---

### Task 1: Ranking logic

**Files:**
- Create: `percentiles.py`
- Test: `tests/test_percentiles.py`

**Interfaces:**
- Produces:
  - `STATS: list[str]`, `IMPACT: list[str]`, `LOWER_BETTER = {'tov'}`
  - `season_totals(games: pd.DataFrame) -> pd.DataFrame`
    - Index: (`season`, `player_id`).
    - Columns: `name`, `team`, `gp`, each key in `STATS` (per game; percentages ×100; NaN when attempts are 0), plus `fg2a_pg`, `fg3a_pg`, `fta_pg`, `fga_pg`.
  - `min_gp(gp: pd.Series) -> int`
  - `percentile(x: float, peers: list[float], lower_better: bool = False, includes_self: bool = True) -> int`
  - `qualified(tot_season: pd.DataFrame) -> pd.DataFrame`: a boolean frame with column `games` plus one column per key in `STATS` (games-qualified and over that stat's shooting limit; non-shooting stats equal `games`; NaN values are False).
  - `all_pool(totals: pd.DataFrame, seasons: list[int]) -> dict[str, list[float]]`: qualifying values per stat across those seasons, each season with its own threshold.
  - `match_impact(dashboard: dict, names_by_code: dict[str, str]) -> tuple[dict[str, dict[str, float]], list[str]]`: code → {impact key: value}, plus the unmatched names.
  - `season_payload(season: int, tot_season: pd.DataFrame, pool: dict, pool_info: dict, in_pool: bool, impact: dict | None, positions: dict | None) -> dict`
    - Returns the file JSON from the spec.
    - `pool_info` = `{'all': int, 'all_range': str}`.
    - `in_pool` is True for completed seasons (the player is already in the all-seasons pool) and False for the current season.

- [ ] **Step 1: Failing tests** in `tests/test_percentiles.py`:
  - `test_percentile_formula`:
    - `percentile(5, [1,2,3,4,5]) == 100`
    - `percentile(1, [1,2,3,4,5]) == 0`
    - `percentile(3, [1,2,3,4,5]) == 50`
    - `percentile(2, [1,2,2,3]) == 50` (tie)
    - `percentile(7, [7]) == 100`
    - `percentile(1, [1,2,3], lower_better=True) == 100`
    - `percentile(4, [1,2,3], includes_self=False) == 100`
    - `percentile(0, [1,2,3], includes_self=False) == 0`
  - `test_season_totals_traded_and_phases`: a player with 2 RS games for AAA, then 1 PO game for BBB dated later → one row, gp 3, team `BBB`. pts is the mean over all 3 games. `ts_pct` = pts / (2 × (fga + 0.44 × fta)) × 100 on the totals. A player with 0 three-point attempts has a NaN `fg3_pct`.
  - `test_min_gp`: max gp 9 → 5; max gp 39 → 13; max gp 40 → 14.
  - `test_qualified_shooting_limits`: a player with fg3a_pg 0.9 is games-qualified but not `fg3_pct`-qualified; his `pts` is qualified.
  - `test_all_pool_own_thresholds`:
    - Two seasons, one with max gp 30 (threshold 10) and one with max gp 9 (threshold 5).
    - A 7-game player counts only in the short season.
  - `test_all_stats_unqualified_gives_null`: a season where nobody reaches fg3a 1.0 → every `fg3_pct` rank is None in `season_payload`, and nothing raises.
  - `test_payload_shape_current_vs_past`:
    - The past payload has no `impact`/`iv`/`pos`/`p`/`peers.position`.
    - The current payload with impact and positions has them.
    - `ok: False` for a player under the games threshold, with `s`/`a`/`p` all None but `v` filled.
    - Values are rounded to 1 decimal.
  - `test_current_season_ranked_as_added_to_pool`: with pool `{'pts': [10, 20]}`, a current player with pts 30 gets `a[pts] == 100` (n = 3).
  - `test_match_impact_names`:
    - An exact name matches.
    - The impact name `"ALSTON JR., DERRICK"` matches the box name `"ALSTON JR. , DERRICK"` (the third, whitespace-free step).
    - A name matching two current codes is unmatched.
    - `wpa`/`mvp` come from `player_stats` by code.
    - A missing `mvp_score` gives no `mvp` key.
- [ ] **Step 2:** Run `.venv/Scripts/python.exe -m pytest tests/test_percentiles.py -q`. Expected: FAIL (module missing).
- [ ] **Step 3: Implement `percentiles.py`.**
  - Ranks for a stat go only to players qualified for it, against the qualified peers.
  - Position ranks use qualified players of the same position.
  - Impact ranks use games-qualified players with a value.
  - `peers.season` = count of games-qualified players.
  - `peers.position` = games-qualified counts per position.
  - `min_gp` is stored as `min_gp`.
  - `players` keys are sorted.
- [ ] **Step 4:** Run the same command. Expected: PASS. Then the full suite `.venv/Scripts/python.exe -m pytest tests/ -q`, which must be all green.
- [ ] **Step 5: Commit** `feat: percentile ranking logic`.

### Task 2: Pipeline step

**Files:**
- Create: `build_percentiles.py`
- Modify: `refresh_all.py` (in `viz_scripts`, add `('Build Percentiles', 'build_percentiles.py')` directly after `('Dashboard Export', 'export_dashboard_data.py')`), `CLAUDE.md` (Phase 3 list; Key Data Files: `docs/data/percentiles/{S}.json`)
- Test: `tests/test_build_percentiles.py`

**Interfaces:**
- Consumes: everything Task 1 produces; `build_player_pages._dump`, `_write_if_changed`; `player_pages.find_aliases`; `season_config.CURRENT_SEASON`, `COMPLETED_SEASONS`, `season_label`.
- Produces: `main(csv_glob='data_cache/player_games_*.csv', career_path='docs/data/current/player_career_stats.json', dashboard_path='docs/data/current/dashboard.json', out_dir='docs/data/percentiles') -> dict`
  - Returns a report: `{'written': int, 'unchanged': int, 'unmatched_impact': list[str], 'impact': bool}`.
  - It prints the report, and `__main__` exits 0.
  - `all_range` = `f"{season_label(min(COMPLETED_SEASONS))} to {season_label(max(COMPLETED_SEASONS))}"`, limited to completed seasons that have a CSV.

- [ ] **Step 1: Failing tests** (fixture CSVs in `tmp_path`, built as in `tests/test_build_round_hooks.py` with `player_games.COLUMNS`):
  - `test_writes_one_file_per_season`: CSVs for 2019 and `CURRENT_SEASON` → `2019.json` and `{CURRENT_SEASON}.json` exist. The past file's `peers.all` counts only completed-season player-seasons.
  - `test_second_run_unchanged`: run twice → the second report has `written == 0`, and the file bytes are identical.
  - `test_alias_maps_box_code`: a box code absent from career data whose name matches one career player is keyed by the career code.
  - `test_dashboard_missing_or_other_season`: no dashboard file, or a dashboard with `season` ≠ `CURRENT_SEASON` → the current file has no `impact` key and no `pos`, and `report['impact'] is False`.
  - `test_dashboard_current_adds_impact`: a dashboard with `season == CURRENT_SEASON`, `player_stats` (code, position, wpa, mvp_score), `rapm` and `tpm` rows → the current file has `impact`, `iv`, `is`, `pos`, `p`, `peers.position`. An unknown rapm name appears in `report['unmatched_impact']`.
- [ ] **Step 2:** Run `.venv/Scripts/python.exe -m pytest tests/test_build_percentiles.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement `build_percentiles.py`.**
  - Read all CSVs at once.
  - Totals come from `season_totals`.
  - The pool comes from `all_pool(totals, completed seasons present)`.
  - Each season uses `season_payload` with `in_pool = season != CURRENT_SEASON`.
  - Edit `refresh_all.py` and `CLAUDE.md` as listed.
- [ ] **Step 4:** Run the task tests, then the full suite. Expected: all PASS.
- [ ] **Step 5: Commit** `feat: build_percentiles pipeline step`.

### Task 3: Card module

**Files:**
- Create: `docs/percentile-card.js` (browser global `PercentileCard`, plus `module.exports` for Node, like `docs/heat-shade.js`)
- Test: `tests/js/percentile-card.test.js`

**Interfaces:**
- Consumes: a season file (Task 2 shape); at runtime `HeatShade`, `PlayerNames`, `TeamLogos`, `TEAM_NAMES`, passed in as `deps` for testability.
- Produces:
  - `model(file, code, opts) -> Model | null`
    - `opts = {mode: 'season'|'all', byPosition: boolean}`.
    - Null when `file.players[code]` is missing.
    - `Model = {code, name, team, label, gp, ok, minGp, position, peerText, rows: Row[], impact: Row[] | null, canPosition: boolean}`.
    - `Row = {key, label, value: string, pct: number | null, note: string | null}`.
    - `impact` is null unless `mode === 'season'` and the file has `impact`.
    - `canPosition` is true only when the file has `peers.position` and the player has `pos` (mode season).
  - `formatValue(key, v) -> string`: 1 decimal. `rapm` is signed (`+2.1`, `-0.4`). null gives `–`.
  - `fileName(surnames: string[], label: string) -> string`
  - `cardHtml(m: Model, deps) -> string`
  - `compareHtml(a: Model | null, b: Model | null, colors: [string, string], deps) -> string`
  - `drawImage(canvas: HTMLCanvasElement, models: Model[], opts: {colors?: string[], logo?: (code) => Promise<HTMLImageElement|null>}) -> Promise<void>`
  - `download(canvas, name)`: triggers the PNG download via `canvas.toBlob`.

- [ ] **Step 1: Failing tests:**
  - `model returns rows in stat order with labels`: 12 rows. `rows[0].label === 'Minutes'`, `rows[10].label === 'True shooting'`.
  - `season mode uses s, all mode uses a, byPosition uses p`: pct values are taken from the right array.
  - `peerText`:
    - `vs 241 players with 5+ games`
    - byPosition Forward with 98 → `vs 98 forwards with 5+ games`
    - all mode → `vs 5,148 seasons, 2007-08 to 2025-26`
  - `null rank row`: pct null and note `Too few attempts to rank` when the value exists but the rank is null and ok is true.
  - `not qualified`: `ok` false → every pct null, no notes. `cardHtml` contains `Too few games to rank: 3 of 5 needed` and no bar elements.
  - `impact only in season mode of a current file`: `impact` has 4 rows labelled RAPM/WPA/TPM per 40/MVP score. It is null in all mode and null for a past file.
  - `missing player returns null` and `compareHtml(null, m, …)` contains a short note, not a throw.
  - `formatValue`: `('rapm', 2.1) === '+2.1'`, `('rapm', -0.4) === '-0.4'`, `('pts', 19.8) === '19.8'`, `('pts', null) === '–'`.
  - `fileName`:
    - `(['Vezenkov'], '2026-27') === 'vezenkov-2026-27-percentiles.png'`
    - `(['Mirotić', 'Vezenkov'], '2026-27') === 'mirotic-vs-vezenkov-percentiles.png'`
  - `cardHtml escapes names` (a name with `<` is escaped) and includes `Download image` and `Euroleague Analytics · since 2007-08`.
- [ ] **Step 2:** Run `node --test tests/js/percentile-card.test.js`. Expected: FAIL.
- [ ] **Step 3: Implement.**
  - **Bars:** width = pct%, fill from `HeatShade.style(HeatShade.scale(pct, 0, 100)).background`.
  - **`drawImage`:**
    - Draws on a 1200×1350 canvas using literal colours (the dark site background, the same rgba purple ramp), never CSS variables.
    - It waits for `document.fonts.ready` when present.
    - One player gets single bars; two players get paired bars in `opts.colors`.
    - A logo that fails to load is skipped.
- [ ] **Step 4:** Run the test file, then `node --test tests/js/*.test.js`. Expected: all PASS.
- [ ] **Step 5: Commit** `feat: percentile card module`.

### Task 4: Careers and Compare

**Files:**
- Modify: `docs/player.js`, `docs/player.html`, `docs/compare.js`, `docs/compare.html` (styles inline in each page's `<style>`, following each page's existing pattern)
- Test: extend `tests/js/percentile-card.test.js` only if new pure helpers appear. Script-tag presence goes in a new `tests/test_percentile_pages.py` (`heat-shade.js` and `percentile-card.js` load before `player.js` / `compare.js`).

**Interfaces:**
- Consumes: Task 3's `PercentileCard` API; `ErrorState.loadFailed()`; `lastTeamInk` in `compare.js`.

- [ ] **Step 1: Failing test** `tests/test_percentile_pages.py`: both pages include `heat-shade.js` and `percentile-card.js` before their page script. `player.js` and `compare.js` reference `PercentileCard`.
- [ ] **Step 2:** Run it. Expected: FAIL.
- [ ] **Step 3: Careers.**
  - **Mounting:** a `<div id="pct-card"></div>` right after `renderHero(player)`. A not-awaited loader (like `loadGameCards`) fetches `data/percentiles/{S}.json`, where S comes from the selected season's `season_code` (`E2026` → 2026). It defaults to the player's latest season (`player.seasons[0]`).
  - **Header controls:**
    - The season picker lists his seasons, latest first.
    - The mode switch toggles This season / All seasons since 2007-08.
    - The position switch [All | {Forwards}] shows only when `canPosition`.
  - **Behaviour:**
    - Files are cached per season.
    - If the player is missing from the file, the card is hidden.
    - A failed fetch shows `ErrorState.loadFailed()` inside the card.
    - "Download image" calls `drawImage` + `download` with `fileName([surname], label)`.
- [ ] **Step 4: Compare.**
  - **Mounting:** a `Percentiles` section after the tale of the tape (`#compare-tot`), in its own container.
  - **Controls:** each player has his own season picker, defaulting to his latest season, plus one shared mode switch.
  - **Rendering:** `compareHtml(a, b, [lastTeamInk(_slotA), lastTeamInk(_slotB)], deps)`. It re-renders when a slot changes.
  - **Download:** the two-player image.
- [ ] **Step 5:** Run `node --test tests/js/*.test.js` and `.venv/Scripts/python.exe -m pytest tests/ -q`. Expected: all PASS.
- [ ] **Step 6: Commit** `feat: percentile cards on Careers and Compare`.
- [ ] **Step 7: Browser check (controller).**
  - **Pages:** Careers for Vezenkov (`003469`) and an old player's 2010-11 season, plus Compare with two current players, at 390px and 1280px.
  - **Checks:**
    - no page errors
    - no horizontal overflow
    - the switches work
    - an old season shows no impact or position
    - the downloaded PNG is 1200×1350 and identical from both widths

### Task 5: Real data and docs

**Files:**
- Generated: `docs/data/percentiles/2007.json` … `{CURRENT_SEASON}.json`
- Modify: `docs/about.html` (a short "Percentile cards" section near the career-page section), `superpowers/feature-ideas.md` (item 4 done, branch noted; the merge hash is added at merge)

- [ ] **Step 1:** Run `.venv/Scripts/python.exe build_percentiles.py`. Expected: 20 files written, `impact: True`, and the unmatched impact names printed. Record them in the report.
- [ ] **Step 2:** Run it again. Expected: `written: 0`.
- [ ] **Step 3: Sanity checks** (print them in the report):
  - Vezenkov 2026 has `ok: true`, and his `pts`/`pir` season percentiles are ≥ 90.
  - `peers.all` is the same in every file.
  - Current file size: under 150KB raw.
  - Total size of the folder.
- [ ] **Step 4:** Update About and the feature list, and run both suites.
- [ ] **Step 5: Commit** `feat: percentile data for all seasons; docs`.
