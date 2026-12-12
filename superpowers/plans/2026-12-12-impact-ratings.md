# All-Time Impact Ratings Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Box-score-informed RAPM for every player-season since 2007-08 (single season and 3-season), wins added per season and career, a Greatest Players page, an Impact card on Careers pages, and the current-season RAPM rebuilt on the same pipeline.

**Architecture:** A pure module `impact.py` (design matrices, box features, two-pass informed ridge, replacement level, points per win, wins added) and an I/O script `build_impact.py` that reads `docs/data/onoff/{S}.json` stints and `data_cache/player_games_{S}.csv` box scores and writes `docs/data/impact/`. `calculate_rapm.py` becomes a thin current-season wrapper over `impact.py`. The front end is vanilla JS: `greatest.html` / `greatest.js` with pure helpers in `greatest-core.js` (also used by the Careers card).

**Tech Stack:** Python 3 (pandas, numpy, scipy.sparse, scikit-learn Ridge/RidgeCV), pytest; vanilla JS, inline SVG, node:test.

**Spec:** `superpowers/specs/2026-12-12-impact-ratings-design.md`

## Global Constraints

- Scripts never hardcode a year; use `season_config` (`CURRENT_SEASON`, `ALL_SEASONS`) — enforced by `tests/test_no_hardcoded_season.py`.
- Read `player_games_{S}.csv` with `player_games.DTYPES`. Player identity is the career code (`player_id` in box, `code` in on/off).
- Phases: `RS`, `TS`, `PI`, `PO`, `FF` all count; no logic may assume a phase exists in only one season.
- Method constants: pass-1 ridge alpha `100`; prior ridge alpha `10`; prior needs ≥ `50` box minutes; pass-2 `RidgeCV(alphas=[0.01, 0.1, 1, 10, 50, 100, 500, 1000, 5000], cv=5)`; `BOX_FEATURES = ['pts_per_min', 'ast_per_min', 'orb_per_min', 'drb_per_min', 'stl_per_min', 'blk_per_min', 'tov_per_min', 'fga_per_min', 'ts_pct']`; prior skipped (all 0) when fewer than 30 players match.
- Wins added = (rating − replacement) × poss / 100 / points_per_win. Career wins = Σ single-season wins. Negative seasons count.
- Replacement: measured value used if in [−5, −0.5], else `−2.0` with `replacement_source: "fallback"`.
- Qualifying: season ≥ `500` poss (current season: `max(150, round(500 * gp_max / 38))`, `gp_max` = most games played by any team this season); 3-season ≥ `1500` poss; career ≥ `3` qualifying seasons.
- 3-season window = seasons S−2..S that exist (2007-08 window size 1, 2008-09 size 2).
- Tuning order if the anti-goal check fails: thresholds, then the RidgeCV alpha grid, then the prior model; never per-player adjustments; record every change.
- `rapm_ratings{EUROLEAGUE_ROUND_SUFFIX}.json` keeps fields `player, team, RAPM, ORAPM, DRAPM, RAPM_basic, prior, est_minutes, possessions, RAPM_Rank` plus `code`; `MIN_MINUTES = 200` on official minutes.
- Front end: names via `PlayerNames`, links via `PlayerLinks`, logos via `TeamLogos`, nav only in `nav.js`; every page has the `site-nav` placeholder + `nav.js`; phone first (tables scroll inside their own wrapper).
- Signed numbers display with a real minus sign `−` and a `+` for positives.
- Never touch `analysis/`. Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Tests: `.venv/Scripts/python.exe -m pytest tests/ -q` and `node --test tests/js/*.test.js` both pass at the end of every task.

## Review Focus

1. Gamecodes repeat across seasons: pooling 3 seasons must key the home team by `(season, gamecode)`, or HCA signs go wrong silently. Test in Task 2.
2. A player in the stints with no box row (or under 50 box minutes) gets prior 0 and is still rated; no KeyError. Test in Task 1.
3. Current season with no on/off file yet (season start): `build_impact.py` and `calculate_rapm.py` exit 0, write nothing, keep old files. Tests in Tasks 2 and 4.
4. A player traded mid-season: `teams` lists every team (most minutes first) and `team` = most minutes. Test in Task 2.
5. Careers page for a player with no impact rows, or `players.json` failing to load: the Impact card stays hidden, no console error. Test in Task 6.

---

### Task 1: `impact.py`, the pure core

**Files:**
- Create: `impact.py`
- Test: `tests/test_impact.py`

**Interfaces:**
- Produces (all in `impact.py`):
  - `BOX_FEATURES: list[str]`, `ALPHAS: list[float]` (the constants above).
  - A stint is `dict(a=list[str], b=list[str], pa=float, pb=float, poss=float, home=int)` where `a`/`b` are five player codes each and `home` is `+1` (side A home), `-1` (side B home) or `0` (unknown).
  - `box_features(box: pd.DataFrame, min_minutes: float = 50) -> dict[str, dict[str, float]]` — `box` has `player_id, minutes, pts, fg2m, fg2a, fg3m, fg3a, ftm, fta, oreb, dreb, ast, stl, tov, blk`; keyed by `player_id`; summed over all rows given (one season or a pooled window); TS% = pts / (2 × (fga + 0.44 fta)), 0 when no attempts.
  - `fit_rapm(stints: list[dict], feats: dict[str, dict[str, float]]) -> tuple[pd.DataFrame, dict]` — DataFrame columns `code, rapm, orapm, drapm, rapm_basic, prior, poss` (one row per code in the stints; `poss` = Σ stint poss on court; `drapm` positive = good defence); info dict keys `hca, alpha, alpha_od, prior_r2, n_stints, n_players`.
  - `points_per_win(team_seasons: pd.DataFrame) -> dict` — input columns `wins, games, diff` (total point differential); no-intercept fit of (wins − games/2) on diff; returns `wins_per_point, points_per_win, r2, n`.
  - `replacement_level(rows: pd.DataFrame, bench_rank: int = 10) -> float` — input columns `season, team, code, min, poss, rapm`; players ranked > `bench_rank` by `min` within (season, team); possession-weighted mean `rapm` of those.
  - `resolve_replacement(measured: float) -> tuple[float, str]` — `(measured, "measured")` if −5 ≤ measured ≤ −0.5 else `(-2.0, "fallback")`.
  - `wins_added(rapm: float, poss: float, replacement: float, points_per_win: float) -> float`.

- [ ] **Step 1: Write the failing tests** in `tests/test_impact.py`:

```python
def test_fit_rapm_recovers_synthetic_ratings():
    # 40 players on 8 teams, true ratings ~ N(0, 3), 6000 random stints (5 v 5 from two teams),
    # margin per 100 = sum(a) - sum(b) + 2.5*home + N(0, 8); pa/pb split around 100/100 per 100 poss; poss ~ U(3, 15); seed 0
    df, info = impact.fit_rapm(stints, feats={})
    assert np.corrcoef(df.set_index('code').loc[codes, 'rapm'], true)[0, 1] > 0.9
    assert set(df.columns) >= {'code', 'rapm', 'orapm', 'drapm', 'rapm_basic', 'prior', 'poss'}
    assert 1.0 < info['hca'] < 4.0

def test_fit_rapm_player_without_box_row_gets_zero_prior():
    # same synthetic stints, feats for 35 of the 40 players (synthetic per-minute values correlated with true rating)
    df, _ = impact.fit_rapm(stints, feats)
    assert (df.set_index('code').loc[missing_codes, 'prior'] == 0).all()

def test_box_features_skips_low_minutes_and_sums_rows():
    # player X: two rows of 30 min (pts 20, fg2a 10, fg3a 5, fta 4 ...), player Y: one row of 40 min total < 50
    f = impact.box_features(box)
    assert 'Y' not in f and abs(f['X']['pts_per_min'] - 40 / 60) < 1e-9
    assert abs(f['X']['ts_pct'] - 40 / (2 * (30 + 0.44 * 8))) < 1e-9

def test_points_per_win_exact():
    ts = pd.DataFrame({'wins': [20, 10, 17], 'games': [30, 30, 34], 'diff': [150, -150, 0]})
    r = impact.points_per_win(ts)
    assert abs(r['points_per_win'] - 30.0) < 1e-9 and r['n'] == 3

def test_replacement_level_uses_players_below_rank_10():
    # one team-season, 12 players, min 30..19 descending; ranks 11, 12 have rapm -3 (poss 100) and -1 (poss 300)
    assert abs(impact.replacement_level(rows) - (-1.5)) < 1e-9

def test_resolve_replacement_bounds():
    assert impact.resolve_replacement(-2.4) == (-2.4, 'measured')
    assert impact.resolve_replacement(-0.3) == (-2.0, 'fallback')
    assert impact.resolve_replacement(-5.5) == (-2.0, 'fallback')

def test_wins_added_formula():
    assert abs(impact.wins_added(2.0, 1000, -2.0, 30.0) - 40 / 30) < 1e-12
    assert impact.wins_added(-3.0, 500, -2.0, 30.0) < 0
```

- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_impact.py -q` — expected FAIL (no module `impact`).
- [ ] **Step 3: Implement `impact.py`.** Port the two-pass logic from `calculate_rapm.py` (`build_prior`, `run_informed_ridge`, the pass-1 `Ridge(alpha=100)`, the O/D matrix with two rows per stint and offensive columns `+1`, defensive columns `+1` for the opponents, `drapm = -coef`) using scipy `lil_matrix` → `csr_matrix`. Target margin per 100 = (pa − pb) / poss × 100, weight poss. Prior trained on pass-1 overall (and pass-1 O/D for the O/D priors), as today. Module docstring states the wins-added formula and units.
- [ ] **Step 4: Run** the tests — expected PASS; then the full suites.
- [ ] **Step 5: Commit** `feat: impact core (two-pass RAPM by code, wins added)`.

### Task 2: `build_impact.py`, data files

**Files:**
- Create: `build_impact.py`
- Test: `tests/test_build_impact.py`

**Interfaces:**
- Consumes: everything in Task 1.
- Produces:
  - `load_season(season: int, onoff_dir: str, cache_dir: str) -> tuple[list[dict], pd.DataFrame] | None` — stints (Task 1 shape, `home` from the box `home == True` row's team for that gamecode, matched against `ta`/`tb`) and the season's box DataFrame with a `season` column; `None` if either file is missing.
  - `home_by_game(box: pd.DataFrame) -> dict[tuple[int, int], str]` keyed `(season, gamecode)`.
  - `team_seasons(boxes: list[pd.DataFrame]) -> pd.DataFrame` — RS only, one row per (season, team): `wins, games, diff`.
  - `season_rows(season, single_df, window_df, window_seasons, box, constants) -> list[dict]` — row keys exactly `code, name, team, teams, gp, min, poss, rapm, orapm, drapm, basic, prior, wins, rapm3, orapm3, drapm3, poss3, wins3, q, q3` (`teams` = all teams most minutes first; `wins3` = Σ single-season `wins` over the window's seasons for that player; `q`/`q3` = qualifies; floats rounded to 2 decimals, `min`/`poss` to integers).
  - Files in `docs/data/impact/`: `{S}.json` = `{"season": S, "window": [first, last], "rows": [...]}`; `index.json` = `{"seasons": [ascending], "built": "YYYY-MM-DD", "constants": {"replacement", "replacement_measured", "replacement_source", "points_per_win", "wins_per_point", "ppw_r2", "ppw_n", "min_poss_season": 500, "min_poss_current", "min_poss_3": 1500, "min_seasons_career": 3, "current_season"}, "career": [...], "seasons_best": [...], "peaks": [...], "windows_all": [...]}`, each list top 100: `career` rows `code, name, wins, rapm (poss-weighted single-season mean), peak3, peak3_season, seasons (qualifying count), first, last, poss`; `seasons_best` rows `code, name, season, team, rapm, orapm, drapm, poss, wins` (qualifying only); `peaks` (one per player, his best qualifying window) and `windows_all` (any windows) rows `code, name, season (window end), start, rapm3, orapm3, drapm3, poss3, wins3`; `players.json` = `{code: {"name", "series": [{"s", "team", "poss", "rapm", "orapm", "drapm", "rapm3", "wins", "q"}], "wins", "rank" (career rank among qualifiers or null), "peak3": {"rapm3", "s", "start"} or null}}`.
  - CLI `main(argv=None) -> int`: default = rebuild the current season file and its window, read constants from the existing `index.json` (if absent, compute them as `--all` does), rebuild `index.json` and `players.json` from all season files on disk; `--all` = every season in `ALL_SEASONS`, recomputes constants (replacement from all single-season rows, points per win from all seasons' RS team results). Writes with `build_onoff.write_if_changed`. Prints a timing line.

- [ ] **Step 1: Write the failing tests** with tiny fixture seasons built in `tmp_path` (two seasons whose gamecodes both start at 1, different home teams for gamecode 1):

```python
def test_home_keyed_by_season_and_gamecode(tmp_path): ...  # pooled window gives each stint the home sign of its own season
def test_traded_player_lists_both_teams_most_minutes_first(tmp_path): ...  # row['team'] == 'AAA', row['teams'] == ['AAA', 'BBB']
def test_missing_current_season_exits_zero_and_writes_nothing(tmp_path): ...  # main([...]) == 0, impact dir unchanged
def test_window_sizes_at_start_of_history(): ...  # window for ALL_SEASONS[0] is [s, s]; for ALL_SEASONS[1] is [s0, s1]
def test_wins3_is_sum_of_single_season_wins(tmp_path): ...
def test_current_season_threshold(): ...  # min_poss_current(gp_max=10) == 150; (gp_max=38) == 500; (gp_max=19) == 250
def test_index_lists_are_top_100_and_qualifying_only(tmp_path): ...
```

  `build_impact.main` takes `onoff_dir`, `cache_dir`, `out_dir` keyword arguments (defaults to the real paths) so tests run on fixtures. Expose `min_poss_current(gp_max: int) -> int`.
- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_build_impact.py -q` — expected FAIL.
- [ ] **Step 3: Implement `build_impact.py`** to the interfaces above.
- [ ] **Step 4: Run** the tests and full suites — PASS.
- [ ] **Step 5: Commit** `feat: build_impact writes per-season, index and player impact files`.

### Task 3: Build every season, validate, tune

**Files:**
- Create: `docs/data/impact/*.json` (generated), `superpowers/reports/2026-12-12-impact-validation.md`
- Modify (only if tuning): `impact.py`, `build_impact.py` constants

**Interfaces:**
- Consumes: Task 2's CLI.
- Produces: committed `docs/data/impact/` for all 20 seasons; the validation report (later tasks and the About section quote its constants).

- [ ] **Step 1: Run** `.venv/Scripts/python.exe build_impact.py --all` — expected: 20 season files + `index.json` + `players.json`; note wall time. Then the default run (`build_impact.py`) and note its wall time (target < 2 minutes).
- [ ] **Step 2: Write the validation report** with: constants (replacement measured/used/source, points per win, R², n); career top 30 (name, wins, rapm, seasons, poss); best single seasons top 20; best 3-season peaks top 10; anti-goal check — are Spanoulis, Diamantidis, Navarro, Llull, Mike James, De Colo, Sloukas, Vesely in the career top 30, and does any career top-30 player have under 3,000 career possessions; team check (correlation of Σ team wins added vs wins − games/2 across team-seasons, RS); current season new vs old RAPM (old = newest `rapm_ratings_R*.json` at repo root, matched by name): correlation and the 5 biggest movers each way; file sizes (raw and gzip) of `index.json`, `players.json`, the largest season file; both wall times.
- [ ] **Step 3: If the anti-goal check fails**, tune in the Global Constraints order, one change at a time, rerunning `--all` and adding each change, its reason and its effect to the report. Stop after the prior-model step; if it still fails, ship and say so in the report with a diagnosis. Keep `tests/test_impact.py` passing.
- [ ] **Step 4: If a season file exceeds ~150 KB gzip**, replace `rows` with column-major `"cols": {key: [values, ...]}` (same keys), update the Task 2 tests, and record it in the report.
- [ ] **Step 5: Run** full suites — PASS. **Commit** `data: impact ratings for every season since 2007-08` (data + report + any tuning).

### Task 4: Current-season RAPM on the new pipeline

**Files:**
- Modify: `calculate_rapm.py` (rewrite as a thin wrapper), `refresh_all.py`, `percentiles.py`
- Test: `tests/test_calculate_rapm.py` (create), `tests/test_percentiles.py` (extend)

**Interfaces:**
- Consumes: `impact.fit_rapm`, `impact.box_features`, `build_impact.load_season`.
- Produces: `calculate_rapm.rapm_rows(df: pd.DataFrame, box: pd.DataFrame, min_minutes: float = 200) -> list[dict]` (fields per Global Constraints; `player` = box `player_name`, `team` = most minutes, `est_minutes` = official minutes rounded, `possessions` rounded, `RAPM_Rank` 1..n by RAPM desc, `RAPM_basic` = `rapm_basic`); `calculate_rapm.main(onoff_dir=..., cache_dir=..., out_dir='.') -> int` writes `rapm_ratings{EUROLEAGUE_ROUND_SUFFIX}.json`.

- [ ] **Step 1: Write the failing tests:**

```python
def test_rapm_rows_fields_and_filter(): ...  # exact key set; a 150-minute player is dropped; ranks are 1..n by RAPM desc
def test_rapm_rows_uses_box_name_and_most_minutes_team(): ...
def test_missing_onoff_file_exits_zero_and_writes_nothing(tmp_path): ...
def test_percentiles_match_rapm_by_code_when_present(): ...  # a dashboard rapm row with code 'X1' and a name that matches no one still lands on X1
```

- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Implement.** In `refresh_all.py` Phase 2, move the `calculate_rapm.py` step to right after `build_onoff.py`, add `build_impact.py` ("Computing all-time impact ratings") right after it, and add `'docs/data/impact'` to the auto-commit directory list. In `percentiles.py`, use `r.get('code')` when present before the name lookup.
- [ ] **Step 4: Run** the tests, full suites, then `EUROLEAGUE_ROUND_SUFFIX=_R16 .venv/Scripts/python.exe calculate_rapm.py` into a temp `out_dir` and confirm the row count is within ±20% of `rapm_ratings_R16.json` (239 rows). Do not overwrite the committed round files.
- [ ] **Step 5: Commit** `feat: current-season RAPM from the impact pipeline`.

### Task 5: Greatest Players page

**Files:**
- Create: `docs/greatest.html`, `docs/greatest.js`, `docs/greatest-core.js`
- Modify: `docs/nav.js` (History group, after Big Moments: `{ href: 'greatest.html', text: 'Greatest Players' }`)
- Test: `tests/js/greatest-core.test.js`, `tests/test_greatest_page.py`

**Interfaces:**
- Consumes: Task 2 file shapes (and column-major variant if Task 3 switched).
- Produces (`greatest-core.js`, same UMD/export pattern as `docs/moments-core.js`, global `GreatestCore`):
  - `fmtSigned(v: number, digits: number) -> string` (`+2.40`, `−1.10`, `0.00`; `—` for null).
  - `sortRows(rows: object[], key: string, dir: 'asc'|'desc') -> object[]` (nulls last, stable).
  - `seasonView(file: object, view: 'single'|'3') -> object[]` — qualifying rows only (`q` or `q3`), mapped to `{code, name, team, teams, rapm, orapm, drapm, poss, wins}` from the single or `*3` fields, sorted by rapm desc.
  - `bestList(index: object, view: 'single'|'3') -> object[]` — `seasons_best` or `peaks`.
  - `parseParams(search: string) -> {tab: 'career'|'best'|'season', view: 'single'|'3', season: number|null}` with defaults `career`, `single`, `null` (invalid values fall back to defaults).
  - `impactBars(series: object[], view: 'single'|'3') -> {bars: [{s, v, low}], min, max} | null` — `null` when `series` is empty or every value is null; `low` = not qualifying (`!q`) for single.

- [ ] **Step 1: Write the failing tests:** `greatest-core.test.js` covers each function above (signs and minus character; null ordering; season view filtering per view; params defaults and invalid input; `impactBars` null cases). `test_greatest_page.py`: page has the nav placeholder + `nav.js`, loads `greatest-core.js` before `greatest.js`, `updated-stamp.js`, `names.js`, `player-links.js`, `team-logos.js`; `nav.js` lists `greatest.html` in History.
- [ ] **Step 2: Run** `node --test tests/js/greatest-core.test.js` and the pytest file — FAIL.
- [ ] **Step 3: Implement the page.** A short explainer (impact = net points per 100 possessions vs an average player, adjusted for teammates and opponents; wins added over a replacement-level player; link `about.html#impact`). A three-way segmented control Career / Best seasons / By season, mirrored in the URL (`?tab=&view=&season=`). Career: rank, player, seasons (first–last), wins added, impact, peak 3-season, possessions; sortable headers; default wins added desc. Best seasons: single/3-season toggle, list from `bestList`. By season: season select (newest first, `seasonLabel`), single/3-season toggle, full qualifying table with O/D, team logo; fetches `data/impact/{S}.json` only when this tab opens. Tables live in a `.scroll-x` wrapper; on narrow screens hide possessions and O/D columns behind a "More columns" toggle. Loading and error states as on `moments.html`.
- [ ] **Step 4: Run** tests and full suites — PASS. Check in a browser at 390 px and 1280 px (`cd docs && python -m http.server 8765 --bind 127.0.0.1`): every tab renders, links go to Careers, no console errors except Cloudflare CORS noise.
- [ ] **Step 5: Commit** `feat: Greatest Players page`.

### Task 6: Impact card on Careers, link on Players

**Files:**
- Modify: `docs/player.js`, `docs/player.html` (load `greatest-core.js`), `docs/players.js` or `docs/players.html` (RAPM tab link)
- Test: `tests/js/greatest-core.test.js` (extend), `tests/test_greatest_page.py` (extend)

**Interfaces:**
- Consumes: `GreatestCore.impactBars`, `fmtSigned`; `docs/data/impact/players.json`.
- Produces: `loadImpactCard(code)` in `player.js`, host `<div id="impact-card" hidden></div>` placed right after `#pct-card` in the `player-content` render.

- [ ] **Step 1: Write the failing tests:** `impactBars` on a one-season series with `q: false` marks it `low`; `test_greatest_page.py` asserts `player.html` loads `greatest-core.js` and `player.js` contains `impact-card`; the Players page RAPM tab contains a link to `greatest.html`.
- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Implement.** The card: title "Impact", line "Wins added +X.X (#N all-time) · peak 3-season +Y.YY (S1–S2)" (rank part only when `rank` is non-null; peak part only when `peak3` is non-null), an inline SVG bar chart (one bar per season, zero line, positive/negative colours from the site palette, `low` bars faded with a footnote "Faded: under 500 possessions"), and a Single / 3-season toggle. Lazy fetch after the page renders, like `loadMomentsLine`; on fetch failure or no entry the card stays hidden and nothing is logged. Under the Players RAPM tab: "Other seasons and all-time leaders: Greatest Players →" linking `greatest.html`.
- [ ] **Step 4: Run** tests and suites — PASS. Browser check at 390 px: Spanoulis (find his code with the nav search), a current player, and a player with no impact rows (card hidden).
- [ ] **Step 5: Commit** `feat: Impact card on Careers pages`.

### Task 7: About and docs

**Files:**
- Modify: `docs/about.html`, `CLAUDE.md`
- Test: `tests/test_greatest_page.py` (extend)

- [ ] **Step 1: Write the failing test:** `about.html` contains `id="impact"` and the replacement level and points-per-win values as they appear in `docs/data/impact/index.json` (formatted to 1 decimal).
- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Write** the About `#impact` section per the spec's About paragraph, in plain words, with the constants from `index.json`, the note that the current-season RAPM changed method on 2026-12-12, and the limits (no garbage-time filter; lineup coverage about 90–98% of game time per season; playoff possessions priced at the regular-season points-per-win rate). Add it to About's table of contents if it has one. In `CLAUDE.md`: Phase 2 list (`calculate_rapm` after `build_onoff`, then `build_impact`), Pages list (`greatest.html (Greatest Players)`), a Key Data Files entry for `docs/data/impact/` (files, writer, `--all` local-only like lineups, constants recomputed only by `--all`), and rollover step 7 gains `build_impact.py --all` after `build_onoff.py`.
- [ ] **Step 4: Run** the full suites — PASS.
- [ ] **Step 5: Commit** `docs: impact ratings on About and in CLAUDE.md`.
