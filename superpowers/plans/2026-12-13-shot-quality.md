# Shot Quality Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Expected points (xPTS) for every field-goal attempt since 2007-08 from shot location, with player shot quality / shot-making, team offence and defence, league trends, a Shot Quality page and a Careers line.

**Architecture:** A pure module `shot_quality.py` (classification, binning, shrunk per-season rates, aggregation, stability) and an I/O script `build_shot_quality.py` writing `docs/data/shots/` (default run = current season + index/players from files; `--all` local-only recomputes constants). Front end: `shotquality.html` / `shotquality.js` with pure helpers in `shotquality-core.js`, and a hero line in `player.js`.

**Tech Stack:** Python 3 (pandas, numpy), pytest; vanilla JS, inline SVG, node:test.

**Spec:** `superpowers/specs/2026-12-13-shot-quality-design.md` (read its "Settled after the builder check" section: it overrides earlier text).

## Global Constraints

- Scripts never hardcode a year; use `season_config` (`CURRENT_SEASON`, `ALL_SEASONS`) — `tests/test_no_hardcoded_season.py`.
- Player code = `ID_PLAYER` without the leading `P`; read `player_games_{S}.csv` with `player_games.DTYPES`.
- Field goals only. Made = `2FGM, 3FGM, LAYUPMD, DUNK`; missed = `2FGA, 3FGA, 2FGAB, 3FGAB, LAYUPATT`; value 3 for `3FG*`, else 2; reuse `lineup_utils.FGA_TYPES`. All phases count.
- Zones by distance only: rim = twos with d ≤ 150 cm; mid = other twos; three = threes. d = hypot(COORD_X, COORD_Y) cm.
- Unreliable location: line = 625 cm (season ≤ 2009) or 675 cm (≥ 2010); a three with d < line − 50, a two with d > line + 75, or a three at (0, 0) → use the season's make rate for its value, not a bin.
- Rates per (value, sector, distance bin) per season, shrunk toward the all-seasons bin rate with prior weight k (builder's choice, suggested 100); xPTS = rate × value.
- Shot quality = Σ xPTS / FGA; shot-making = (Σ pts − Σ xPTS) / FGA; points above expected = Σ pts − Σ xPTS.
- Qualifying: player-season ≥ 150 FGA (current season `max(50, round(150 * gp_max / 38))`, gp_max = most RS games by a team); career ≥ 1,000 FGA and ≥ 3 seasons. Ranks ("#N since 2007-08") by points above expected among qualifiers.
- `players.json` holds players with ≥ 100 career FGA; rank only for qualifiers.
- Default CI run keeps stored constants and stability numbers; rebuilds current season, league trend and all-time lists from season files. Missing current-season shot file → exit 0, write nothing.
- Copy: "shot-location quality"; never "shot difficulty" or "contest". Signed numbers with a real minus `−` and `+`.
- Phone first: at 390 px the rank, the name and the ranked-by number are visible without horizontal scrolling; other columns may scroll in `.scroll-x` or hide behind a toggle.
- Front end: `PlayerNames`, `PlayerLinks`, `TeamLogos`, nav only in `nav.js`, `seasonLabel`; escape JSON strings inserted into HTML (`PlayerNames.escape`).
- Never touch `analysis/`. Commit every new file (check `git status --short` shows only `?? analysis/` before reporting). Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Tests: `.venv/Scripts/python.exe -m pytest tests/ -q` and `node --test tests/js/*.test.js` pass at the end of every task.

## Review Focus

1. Era differences: 2007–2009 short three-point line and action types (LAYUP/DUNK/AB only in some seasons) — the classifier and the unreliable rule must be season-aware. Test in Task 1.
2. Gamecodes repeat across seasons: opponent lookup keyed by (season, gamecode). Test in Task 2.
3. Traded player: one row, `teams` most attempts first. Test in Task 2.
4. Current season early or missing shot file: exit 0, nothing written. Test in Task 2.
5. Phone layout: ranked-by number visible at 390 px on every view. Browser check in Task 4.

---

### Task 1: `shot_quality.py`, the pure core

**Files:** Create `shot_quality.py`; Test `tests/test_shot_quality.py`.

**Interfaces (produces):**
- `MADE: frozenset[str]`, `MISSED: frozenset[str]`, `RIM_CM = 150`, `line_cm(season: int) -> int` (625 / 675).
- `prepare(shots: pd.DataFrame, season: int) -> pd.DataFrame` — keeps field goals; adds `code` (no `P`), `value` (2/3), `made` (bool), `pts` (value if made else 0), `d` (cm), `sector`, `dbin`, `zone` (`rim`/`mid`/`three`), `reliable` (bool).
- `bin_rates(prepared: pd.DataFrame) -> pd.DataFrame` — columns `value, sector, dbin, att, made` (counts).
- `shrunk_rates(season_counts: pd.DataFrame, pooled_counts: pd.DataFrame, k: float) -> pd.DataFrame` — adds `rate` = (made + k × pooled_rate) / (att + k).
- `add_xpts(prepared, rates, season_value_rates: dict[int, float]) -> pd.DataFrame` — adds `xpts`; unreliable shots use `season_value_rates[value] × value`.
- `summarize(df: pd.DataFrame, by: list[str]) -> pd.DataFrame` — `fga, pts, xpts, quality, making, pae` (points above expected), plus `three_share, rim_share, mid_share`.
- `stability(season_tables: dict[int, pd.DataFrame], col: str, min_fga: int = 150) -> dict` — `{r, n}` correlation of `col` between consecutive seasons for players qualifying in both.

- [ ] **Step 1: Failing tests** — `test_prepare_classifies_all_action_types` (each of the nine codes → right value/made), `test_unreliable_uses_season_line` (a 3 at 600 cm reliable in 2008 (line 625: 600 ≥ 575) and unreliable in 2015 (600 < 625); a 2 at 760 cm unreliable in 2015 (> 750); a 3 at (0,0) unreliable), `test_zone_by_distance` (2 at 150 → rim, 151 → mid), `test_shrunk_rate_formula` (att 10 made 5, pooled 0.4, k 100 → (5 + 40)/110), `test_xpts_sums_match_league_when_rates_are_season_rates` (k = 0 → Σ xpts == Σ pts within 1e-9 for reliable shots), `test_summarize_measures` (exact hand values), `test_stability_pairs_consecutive_qualifying_seasons`.
- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_shot_quality.py -q` — FAIL.
- [ ] **Step 3: Implement.** Bin edges and sectors are the builder's (documented in the module docstring; suggested 30 cm distance bins to 900 cm, one beyond; threes: corner if |x| ≥ 600 and y ≤ 300, else above the break; twos: left / middle / right by angle).
- [ ] **Step 4: Run** tests + full suites — PASS.
- [ ] **Step 5: Commit** `feat: shot quality core (xPTS by location)`.

### Task 2: `build_shot_quality.py`, data files and pipeline

**Files:** Create `build_shot_quality.py`; Modify `refresh_all.py` (Phase 2 step after `build_impact.py`; add `docs/data/shots` to the auto-commit dir list); Test `tests/test_build_shot_quality.py`.

**Interfaces:**
- Consumes Task 1.
- `load_season(season, root='.', cache_dir='data_cache') -> pd.DataFrame | None` (prepared shots with `team`, `opp` from player_games keyed by (season, gamecode), `name`).
- `main(argv=None, root='.', cache_dir='data_cache', out_dir='docs/data/shots') -> int`; `--all`.
- Files: `{S}.json` = `{"season", "players": [{code, name, team, teams, fga, pts, xpts, quality, making, pae, three_share, rim_share, mid_share, q}], "teams": [{code, off: {fga, pts, xpts, quality, making, pae}, def: {...}}], "league": {fga, pts_per_shot, xpts_per_shot, three_share, rim_share, mid_share}}`; `index.json` = `{"seasons", "built", "constants": {k, bin_edges, sectors, rim_cm, lines, min_fga_season: 150, min_fga_current, min_fga_career: 1000, min_seasons_career: 3, pooled_rates, stability: {making: {r, n}, quality: {r, n}}, current_season}, "league": [one row per season], "career": top 100 by pae among qualifiers [{code, name, fga, pts, xpts, quality, making, pae, seasons, first, last}], "seasons_best": top 100 player-seasons by pae (q only), "quality_best": top 100 player-seasons by quality (q only)}`; `players.json` = `{code: {name, fga, quality, making, pae, rank|null, series: [{s, fga, quality, making, q}]}}` for ≥ 100 career FGA.
- `min_fga_current(gp_max: int) -> int`.

- [ ] **Step 1: Failing tests** with tmp fixtures (two seasons, gamecode 1 in both with different teams): `test_opponent_keyed_by_season_and_gamecode`, `test_traded_player_one_row_teams_by_attempts`, `test_missing_current_season_exits_zero_writes_nothing`, `test_default_run_keeps_stored_constants` (spy/monkeypatch the rate computation), `test_players_json_threshold_and_rank_only_for_qualifiers`, `test_lists_top_100_ranked_by_pae`, `test_team_defence_mirrors_opponent_offence` (Σ def.pts of all teams == Σ off.pts), `test_min_fga_current` (10 → 50, 38 → 150, 19 → 75).
- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Implement** (write with `build_onoff.write_if_changed`; UTF-8 JSON; print timing).
- [ ] **Step 4: Run** tests + full suites — PASS. Smoke-run one real season into a temp dir; report time. Do NOT run `--all` on real data or commit `docs/data/shots/`.
- [ ] **Step 5: Commit** `feat: build_shot_quality writes per-season, index and player shot files`.

### Task 3: Build every season and validate

**Files:** Create `docs/data/shots/*.json`, `superpowers/reports/2026-12-13-shot-quality-validation.md`.

- [ ] **Step 1:** `build_shot_quality.py --all`, then the default run; note wall times.
- [ ] **Step 2: Report**: constants (k, edges); unreliable-shot counts per season; calibration per season (Σ xPTS vs Σ pts) and held-out bin calibration (fit pooled rates leaving one season out, compare predicted vs actual make rate per zone for that season, for 3 seasons); stability numbers; career top 20 and bottom 10 by points above expected (with per-shot making and FGA); best-quality and best-making seasons top 10; top 5 offences and defences for the two most recent complete seasons; league trend table; file sizes (KiB, gzip -9).
- [ ] **Step 3:** If any season file > 150 KiB gzip, switch that file's player rows to column-major `{"cols": {key: [values]}}`, update Task 2 tests, record it.
- [ ] **Step 4:** Full suites — PASS. **Commit** `data: shot quality for every season since 2007-08`.

### Task 4: Shot Quality page

**Files:** Create `docs/shotquality.html`, `docs/shotquality.js`, `docs/shotquality-core.js`; Modify `docs/nav.js` (Players group, after Shot Lab: `{ href: 'shotquality.html', text: 'Shot Quality' }`), `docs/shots.html` or `docs/shots.js` (one link "Expected points and shot-making since 2007-08: Shot Quality →"), `tests/js/nav.test.js` count; Test `tests/js/shotquality-core.test.js`, `tests/test_shotquality_page.py`.

**Interfaces (`shotquality-core.js`, global `ShotQualityCore`, UMD like `moments-core.js`):** `fmtSigned(v, d)`, `fmtFixed(v, d)`, `sortRows(rows, key, dir)` (nulls last, stable), `parseParams(search) -> {tab: 'players'|'teams'|'league', season: number|'career'|null, sort: string|null}`, `playerRows(file, sort)` (qualifiers only), `teamRows(file, side: 'off'|'def')`, `trendSeries(index, key) -> [{s, v}]`.

- [ ] **Step 1: Failing tests** for each helper; page test: nav placeholder + `nav.js`, scripts order (`constants.js`, `names.js`, `player-links.js`, `team-logos.js`, `shotquality-core.js`, `shotquality.js`, `updated-stamp.js`, plus `scroll-hint.js` if `.scroll-x` is used), nav lists the page, Shot Lab links it.
- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Implement.** Tabs Players / Teams / League mirrored in the URL. Players: season select (newest first, plus "Career" from `index.career`), columns in this order: rank, player (team logo), shot-making (pts/shot, default sort), points above expected, shot quality, FGA, then shares behind "More columns". Teams: Offence / Defence toggle; defence text "Opponents scored X more/fewer points per shot than their locations predicted". League: inline SVG lines (xPTS vs points per shot; three / rim / mid shares) with season ticks legible at 390 px. Explainer: shot-location quality, no defender data, link `about.html#shot-quality`. Lazy-load `{S}.json` per season.
- [ ] **Step 4: Run** tests + suites — PASS. Browser at 390 px and 1280 px (own server, stop by PID only): every tab and season renders; rank, name and ranked-by number visible without scrolling; no console errors except Cloudflare CORS.
- [ ] **Step 5: Commit** `feat: Shot Quality page`.

### Task 5: Careers line, About, docs

**Files:** Modify `docs/player.js` (hero line `#hero-shots`, lazy `loadShotsLine(code)` like `loadMomentsLine`), `docs/about.html` (`#shot-quality` section + TOC), `CLAUDE.md` (Phase 2 list, Pages list, Key Data Files `docs/data/shots/`, rollover step 7 gains `build_shot_quality.py --all` and the About constants), `tests/test_shotquality_page.py`.

- [ ] **Step 1: Failing tests**: player.js contains `hero-shots` and fetches `data/shots/players.json`; about.html has `id="shot-quality"`, the TOC link, the stability numbers as in `index.json` (2 decimals), and none of the words "difficulty" or "contested".
- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Implement.** Hero line: "Shot-making +0.06 pts/shot · +180 points above expected (#N since 2007-08) · shot quality 1.04 xPTS/shot" (rank part only when non-null; hidden under 100 FGA; silent on failure), linking `shotquality.html?season=career`. About: what xPTS is, location only with a per-season baseline, no defender data, how unreliable locations are handled, thresholds, the stability numbers in plain words, link to the page.
- [ ] **Step 4: Run** suites — PASS; browser check of three Careers pages at 390 px (a shooter, a centre, a player with < 100 FGA).
- [ ] **Step 5: Commit** `feat: shot quality on Careers and About`.
