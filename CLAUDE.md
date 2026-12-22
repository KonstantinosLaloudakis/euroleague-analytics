# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Euroleague basketball analytics suite covering 20 seasons (2007–2026). Python backend computes advanced metrics from the Euroleague API, exports JSON, and a vanilla JS frontend (GitHub Pages) renders interactive dashboards.

## Commands

```bash
# Run the full pipeline (fetch data → compute metrics → visualize → export)
python refresh_all.py

# Common flags
python refresh_all.py --no-fetch       # Skip API fetch, recompute from cached data
python refresh_all.py --viz-only       # Only regenerate visualizations + export
python refresh_all.py --skip-wp-train  # Reuse existing WP model (saves ~5 min)
python refresh_all.py --with-animations # Include GIF generation (slow)
python refresh_all.py --commit         # Auto-stage and commit round-suffixed outputs

# Run a single script
.venv/Scripts/python.exe calculate_rapm.py   # Windows
python3 calculate_rapm.py                     # macOS/Linux
```

Tests: `.venv/Scripts/python.exe -m pytest tests/ -q`. No linter is configured. Ad-hoc validation scripts: `inspect_*.py`, `check_*.py`, `debug_*.py`.

## Architecture

### Data Pipeline (refresh_all.py orchestrates all phases)

```
Phase 1: Fetch     → fetch_schedule.py, fetch_mvp_data_v2.py, fetch_pbp.py, fetch_shot_data.py, fetch_lineups.py, fetch_player_games.py, fetch_coaches.py, build_player_pages.py, parse_mvp_data.py, generate_clutch_data.py
Phase 2: Compute   → build_lineups, train_wp_model, calculate_{adjusted_ratings,mvp_scores,tpm,wir,wpa,elo}, calculate_lineups, build_onoff, build_rotations, calculate_rapm, build_impact, build_shot_quality, simulate_monte_carlo, build_big_moments, build_twins, build_timeouts, build_coaches
Phase 3: Visualize → visualize_*.py, mvp_oracle.py, oracle_accuracy_tracker.py, build_round_hooks.py, build_rivalry_notes.py, export_dashboard_data.py, build_percentiles.py
Phase 4: Animate   → visualize_standings_race.py (optional)
Phase 5: Git       → auto-commit round-suffixed files (optional)
```

### Season

`season_config.py` holds `CURRENT_SEASON` (default 2026, override with env `EUROLEAGUE_SEASON`), plus `ALL_SEASONS`, `COMPLETED_SEASONS`, `season_label()`, `season_code()`. Scripts never hardcode a year (enforced by `tests/test_no_hardcoded_season.py`).

- `fetch_schedule.py` runs first and writes `schedule_{S}.json` / `official_schedule_{S}.xml`; `fetch_pbp.py`, `fetch_shot_data.py`, `fetch_lineups.py` use `incremental_fetch.py` to fetch only played games not yet cached (`--rebuild` deletes a cache to refetch). Play-by-play (`fetch_pbp.py` for root `pbp_{S}.csv`, `fetch_all_seasons.py` for `data_cache/pbp_{S}.csv`) also refetches, every run, the games played in the last 7 days plus the 20 fetched longest ago, because the league corrects play-by-play for weeks; fetch dates live in `pbp_{S}_fetched.json` next to each cache (the root one is in the CI cache and also committed by the refresh workflow's `git add -f *.json`; committed for `data_cache/`). The current season's box scores (`fetch_mvp_data_v2.py` → `mvp_all_game_stats_{S}.json`, log committed at the root; `fetch_player_games.py` → `data_cache/player_games_{S}.csv`) and shot data (`fetch_shot_data.py` → `data/shot_data_{S}_{S}.csv`) are refreshed the same way, with their `_fetched.json` logs next to each file (the two CSV logs live in the CI cache). `fetch_player_games.py` (writes `data_cache/player_games_{S}.csv`; read it with `player_games.DTYPES`) also takes `--rebuild` (delete the season CSV) and `--refetch GC [GC ...]` (drop just those games, then refetch). `fetch_lineups.py` writes `data_cache/games_{S}.csv`; `build_lineups.py` writes `data_cache/pbp_lineups_{S}.csv`. To regenerate every season: `build_lineups.py --all`, then `calculate_lineups.py`, then `build_onoff.py`, then `build_impact.py --all`.
- Play-by-play is processed in file order (the API's row order, which the caches keep): the league's corrections get a new, high NUMBEROFPLAY at their real place, so NUMBEROFPLAY is an id, never a sort key. Order rows with `pbp_order.in_play_order(df)` (`tests/test_play_order.py` fails if a pipeline module orders by NUMBEROFPLAY).
- `chart_utils.ratings_path(base)` returns the current-round ratings file or None; scripts skip rather than read last season's unsuffixed files (export uses `load_with_fallback(..., strict=True)`).
- Early season: metrics with minimum-games thresholds (MVP ≥5 GP, TPM/WIR ≥10 GP, GCI needs WP replay data) skip gracefully and fill in as rounds accumulate.
- Oracle: game win probabilities and margins come from `oracle_model.game_forecast` (logistic model of the adjusted net gap and the Elo gap; coefficients in `oracle_model_coefs.json`, fitted by `fit_oracle_model.py`). `mvp_oracle.py` and the accuracy backtest in `oracle_accuracy_tracker.py` (each round rated only from games before it) share it.
- MVP race: each round's ladder is a committed snapshot, `mvp_rankings_{S}_R{N}.json`. After changing the MVP formula (`compute_mvp_rankings` in `calculate_mvp_scores.py`), run `rebuild_mvp_race.py` to recompute every earlier round from the season as it stood after that round (box scores, standings, clutch and WPA from `data_cache/pbp_{S}.csv`).
- `archive/{year}/` holds that season's round outputs; `docs/data/archive/{year}/dashboard.json` is its final dashboard, shown (with a banner) on series/title-race pages until the new playoffs start.

**Annual season rollover:**
1. Bump `CURRENT_SEASON` in `season_config.py`. The previous season's `data_cache/player_games_{prev}.csv` (step 6) must be committed in the same change: once it is in `COMPLETED_SEASONS`, `build_player_pages.py` refuses to run (exit 1, nothing written) when its CSV is missing.
2. Move root `*_R[0-9]*.*` and `oracle_forecast_round_*` files to `archive/{prev}/`, plus last season's unsuffixed outputs (`adjusted_ratings.json`, `elo_ratings.json`, `monte_carlo_results.json`, `wpa_ratings.json`, `tpm_ratings.json`, `wir_ratings.json`, `rapm_ratings.json`, `oracle_accuracy_ml.json`, `team_advanced_stats.json`), `player_forecast_*` and `manual_round_*`. (The MVP race timeline is rebuilt from the round-suffixed `mvp_rankings_{S}_R{N}.json` files, so archiving those resets it.)
   Also copy `schedule_{prev}.json` to `data_cache/schedule_{prev}.json` (past seasons' schedules live in data_cache).
3. Copy `docs/data/current/dashboard.json` to `docs/data/archive/{prev}/dashboard.json`.
4. Check new teams in `team_aliases.py`, `docs/constants.js`, and the Python color dicts. After adding a logo to `docs/logos/`, run `make_logo_thumbs.py`.
5. Switch the `refresh_data.yml` cron back to Wed–Sat (`'0 1 * * 3,4,5,6'`).
6. Commit last season's final fetch caches, which are gitignored and live only in the CI cache during the season: `git add -f data_cache/games_{prev}.csv data_cache/player_games_{prev}.csv` (download them from the last CI cache or rebuild with `fetch_lineups.py` and `fetch_player_games.py --season {prev}`). Also refresh and commit last season's shot CSVs, `shot_data_{prev}_{prev}.csv` and `data/shot_data_{prev}_{prev}.csv`, with `fetch_shot_data.py --season {prev}` after the final game: the tracked file can stop mid-season (2025-26 had stopped at round 33).
7. Rebuild last season's lineups locally after its final game (CI no longer touches it once `CURRENT_SEASON` is bumped): `build_lineups.py --season {prev}`, then `calculate_lineups.py`, then `build_onoff.py`, then `build_rotations.py`, then `build_impact.py --all`, then update the constants quoted in `about.html#impact` (alpha, points per win, replacement); then `build_shot_quality.py --all` (also refits `win_a`/`win_b`) and update the numbers quoted in `about.html#shot-quality` (stability correlations and pairs, thresholds, `win_a`, `win_b`, games fitted, log loss, shot-winner share); commit the changed `docs/data/lineups/`, `docs/data/onoff/`, `docs/data/rotations/`, `docs/data/impact/` and `docs/data/shots/` files.
8. Refit the Oracle's pre-game model on the last five completed seasons with `fit_oracle_model.py` (needs step 6's `player_games_{prev}.csv`), commit `oracle_model_coefs.json`, and update the home edge quoted in the Oracle entry of `about.html` if it moved.
9. Last season joins the twins candidate pool once it is in `COMPLETED_SEASONS`, so most `docs/data/twins/` files change once on the next CI run (expected; no action needed).

### Round Suffixing

Outputs are tagged with the current round (e.g., `adjusted_ratings_R34.json`, `gravity_map_OLY_R34.png`). The suffix is derived from `max(GP)` in `mvp_standings_derived.json` and passed via `EUROLEAGUE_ROUND_SUFFIX` env var.

### Frontend (docs/)

Static site deployed via GitHub Pages from the `docs/` folder.

- Python scripts export to `docs/data/current/dashboard.json` (main data source for all pages)
- Per-game WP replay data lives in `docs/data/{season}/{gamecode}.json`
- Each page is a standalone HTML file with inline `<style>` and a dedicated JS file
- Charts use Plotly.js (loaded via CDN on pages that need it) or inline SVG
- Shared styles in `docs/style.css`, no build step or bundler
- Nav and search live only in `docs/nav.js`; each page has just `<nav class="site-nav" id="site-nav" aria-label="Main"></nav>` + `<script src="nav.js"></script>`. Add new pages to `NAV_GROUPS` there (`tests/test_nav_pages.py` enforces the placeholder and that targets exist)
- Player links go through `docs/player-links.js` (`PlayerLinks.link/url`; `bindChartClicks` for Plotly charts); links only when a career page exists
- Player names go through `docs/names.js` (`PlayerNames.full/short/surname/responsiveHtml/chartLabels/matches`); never format names ad hoc
- Team logos go through `docs/team-logos.js` (`TeamLogos.html(code, {size})`), 64px thumbnails in `docs/logos/64/`
- JS unit tests: `node --test tests/js/*.test.js`

**Pages:** index.html (Season Hub), team.html, players.html, h2h.html, recap.html, shots.html, network.html (Playmaking), replay.html, playoffs.html, mvp.html, pace.html (Pace), finder.html (Game Finder), onoff.html (On/Off), moments.html (Big Moments), shotquality.html (Shot Quality, with a Games tab: expected standings and steals), greatest.html (Greatest Players), timeouts.html (Timeouts), coaches.html (Coaches; `?code=` for one coach), about.html

### Key Data Files

- `mvp_standings_derived.json` — Current season standings, source of truth for round number
- `mvp_all_game_stats_{season}.json` — Per-player per-game box scores
- `data_cache/games_{season}.csv` — Game results with scores
- `data_cache/player_games_{season}.csv` — Official per-player per-game box scores, all seasons since 2007-08 (written by fetch_player_games.py)
- `docs/data/players/{code}.json` — Per-player game log (all seasons), written by `build_player_pages.py`, which also fills career-data gaps with `source: "box"` season rows
- `docs/data/careers/{code}.json` — Per-player career object (season rows and career totals, the player's entry in `player_career_stats.json`), written by `build_player_pages.py`; Careers and Compare load these one at a time via `docs/career-data.js`, with the search list from `search_index.json`
- `docs/data/current/records.json` — All-Time Records top-25 lists (career totals and averages for each career minimum 0/50/100/200 GP, best seasons with 15+ GP), precomputed from the career data by `build_player_pages.py` (`player_pages.records_rankings`); no page loads `player_career_stats.json` whole any more
- `data_cache/pbp_lineups_{season}.csv` — Play-by-play with 5-man lineup arrays, built by `build_lineups.py` from `pbp_{S}.csv` and `player_games_{S}.csv` (substitutions plus box-score starters)
- `docs/data/lineups/{S}.json` — Per-season 5-man lineups and pairs for the Lineups page, plus `index.json` (seasons); written by `calculate_lineups.py`, one season loaded at a time by `docs/lineups.js`
- `docs/data/current/search_index.json` — Nav search index (players since 2007-08 + current teams), written by `fetch_player_career_stats.py`, then rewritten by `build_player_pages.py` (box-score players added); the same script also rewrites `player_career_stats.json` and `player_index.json` (box-score season rows and box-only players) after `fetch_player_career_stats.py`
- `docs/data/finder/{S}.json` — Per-season player-games for the Game Finder (column-major), plus `players.json` and `index.json`; written by `build_player_pages.py`
- `docs/data/onoff/{S}.json` — Per-season stints (players, teams, 10-man lineups, points, possessions, seconds, garbage-time flag `gt` 0/1, box events) for the On/Off page, plus `index.json` (seasons and each player's seasons; every season since 2007-08); written by `build_onoff.py`; computed in the browser by `docs/onoff-core.js`
- `docs/data/rotations/{S}/{gc}.json` — Per-game rotation (who was on court when) for the Replay rotation card: `gc`, `ta` (home) / `tb`, `len` (2400 + 300 per overtime), `approx` (minute-only clocks, seconds interpolated), `gt` ([start, len] or null) and `players` (team a then b, starters first; `code`, `name`, `t`, `st`, `sec`, `pm`, `iv` = merged on-court runs `[start, end, pm]`); games whose stints cover under 90% of `len` get no file. Plus `index.json` (`seasons` with at least one file) and `teams/{S}.json` (per-team season summary for the Team page rotation heatmap: `season`, `approx` (any game file approximate) and `teams`: `{CODE: {games, players: [{code, name, gp, gs, mpg, heat}]}}`, `heat` = 40 ints 0–100, the share of the team's charted games each player is on court at second 60·m+30 of regulation minute m; ordered by mpg, gp, name; built by `rotation.team_heat` from the game files on disk for every season directory, so past seasons need no lineup CSV; `teams/index.json` = `{CODE: [seasons]}` feeds the card's season picker; `--teams-only` rewrites only these). Written by `build_rotations.py` (Phase 2, after `build_onoff.py`; pure helpers in `rotation.py`; `--cache-dir` defaults to `data_cache`); like On/Off, only seasons whose lineup CSV exists are rebuilt and past seasons are committed
- `docs/data/impact/` — All-time impact ratings (box-score-informed RAPM per 100 team possessions, plus wins added): `{S}.json` (per season, single-season and 3-season ratings), `players.json` (career lists), `index.json` (seasons and `constants`: alpha, replacement, points per win); written by `build_impact.py` (Phase 2, after `calculate_rapm`); rendered by `greatest.html` and the Impact card on Careers pages. CI's default run reads the constants from `index.json`; `--all` is local-only (like lineups) and is the only run that recomputes them (alpha, replacement level, points per win)
- `garbage_time.py` — Garbage time: from the first row where the trailing side's ML win probability is under `GT_WP` (0.005) and it trails by `GT_MARGIN` (15) or more, to the end of the game. `lineup_utils.extract_stints(_detailed)` flag each stint (`gt`); `calculate_lineups.py` and `build_impact.load_season` (so impact and current RAPM) drop flagged stints; `build_onoff.py` writes `gt` and the On/Off page has an "Include garbage time" switch (off by default). Box stats, team ratings, Big Moments, Shot Quality and Replay are unfiltered. `model_wp()` raises when `data_cache/wp_model.pkl` is missing (no analytic fallback)
- `docs/data/moments/` — Big Moments: `{S}.json` (per season: top 25 scoring plays by swing and top 25 Scoring WPA leaders, per phase), `index.json` (seasons plus all-seasons lists), `players.json` (per career code: Scoring WPA and clutch as Σ swing / 100, games, best moment, for the Careers line); written by `build_big_moments.py` (pure helpers in `big_moments.py`; Phase 2, after `build_onoff.py`); rendered by `moments.html`/`moments.js`/`moments-core.js`. Big Moments and every season's Replay files use the current ML win-probability model (all seasons rebuilt in December 2026): retraining the WP model (`train_wp_model.py`) needs a Replay rebuild (`preprocess_wp_data.py --seasons ...`, then `calculate_gci_historical.py`, which no workflow runs: it writes `docs/gci_historical.json` for the GCI History page from the completed seasons' Replay files) to keep Replay and Big Moments consistent. Retraining the WP model also changes the garbage-time flags (`garbage_time.py`) of any season rebuilt afterwards, so Lineups, On/Off and impact shift for those seasons only. Seasons 2007–2010 have minute-only PBP clocks, so their seconds are interpolated (`approx: true`)
- `data_cache/coaches_{S}.json` — Head coaches per game, every season (`{gamecode: {ka, kb, ca, cb}}`: the league's person code and "SURNAME, FIRST" name of the home (A) and away (B) coach; '' = unknown), and `data_cache/coach_people.json` (`{code: {name, country, born}}`), from the league's v2 game stats and people endpoints; written by `fetch_coaches.py` (Phase 1, after `fetch_pbp.py`, incremental; current-season games with an unknown coach are refetched each run; `--all` every season, slow: the API rate-limits); both committed by the refresh workflow. Read through `coaches.py`: a coach is a code, with the reviewed `ALIASES` (two codes, one person), `CORRECTIONS` (wrong game records) and `DISPLAY_NAMES`; after changing any of them run `build_timeouts.py --all` and `build_coaches.py`
- `docs/data/coaches/` — Coach pages: `{code}.json` (career, seasons with `finish`/`took_over`/`left`, splits, rivals, `style` or null, `changes`) and `index.json` (`season`, `seasons`, `min_rank` 100, `min_style` 30, `coaches` rows for the list and the nav search (`l` = last season, `l_` = losses), `current` = team -> coach of its latest game, `bounce` = the "does changing coach help?" numbers); written by `build_coaches.py` (Phase 2, after `build_timeouts.py`; pure helpers in `coach_pages.py`) from `player_games_{S}.csv` and the coach cache. Every season is rebuilt on each run, files are rewritten only when their bytes change, and nothing is written (exit 1) when a season with games has no coach codes; it prints unknown coaches, a coach listed for both teams and shared names to check. `took_over`/`left` are literal: another coach had the team's first/last game (so far). Home/away splits leave out the Final Four. Rendered by `coaches.html`/`coaches.js`/`coaches-core.js` (list, or one coach with `?code=`); `team.js` reads `current`, `nav.js` the rows
- `docs/data/timeouts/` — Do timeouts stop runs? Decision points = the end of a scoring trip (a basket with its and-one, or a trip of free throws, merged into one scoring play judged after its last row) leaving a run at 8+ points (excluded: under 120 s left in the period, last 180 s of the 4th quarter, overtime, garbage time); each is judged with vs without a victim `TOUT` from the trip's first row until the first live-ball row after the trip (`timeouts.LIVE_BALL` by either team, or a victim free throw) or the next score; a later victim timeout counts as no timeout (`stop` = victim scores next, `net` = victim minus runner points in the next 120 s, same period). `{S}.json` (`season`, `approx`, `league` per run bucket 8-9/10-11/12-13/14+ as `to`/`no` = `[n, stop_sum, net_sum]`, `rows` per team-coach: `coach` = league code or null, `name`, `games`, `runs`, `runs_to`, `trig_sum`, `to_n` per bucket, `to_stop`, `to_net`, `no_n`, `no_stop`, `no_net`, `no_b` per bucket `[n, stop_sum, net_sum]`, plus `ato_n`/`ato_pts`/`dead_n`/`dead_pts`: the team's counted after-timeout and other dead-ball possessions and their points) and `index.json` (`seasons`, `constants` incl. `prior_k` 30, `no_prior_k` 20, `ft_prior` 20, `ato_prior_k` 100 and `dead_prior` 50, `league_all`, `ato_all`, `ice_all`, `trend` (each season also carries its `ato` and `ice`), `coaches` all-time, with summed `ato_*`/`dead_*`). Each season file also has `ato` = `{ato, dead, live: [n, pts]}` and `ice` = `{all, late: {iced, not: [n, made, expected sum]}}`, from `possessions.py` (`game_possessions`, `ft_trips`; `counted_possessions`/`counted_trips` apply the exclusions): a possession counts when it is not in garbage time, has more than 24 s left in the period (in minute-only seasons, more than 60 s: the last minute of a period is excluded), is not in the last 120 s of period 4 and not in overtime; `ato` = any counted possession after its own team's timeout, `dead` = other counted possessions after a made basket, made last free throw or turnover without a steal, `live` = other counted ones after a defensive rebound or turnover with a steal (period starts in none). Icing: first free throw of each counted trip (not garbage time), `late` = last 120 s of period 4 or overtime; expected make rate = shooter's other first free throws shrunk with `ft_prior` toward the season's league rate (`timeouts.ice_summary`). The browser computes the Timeout edge: per bucket, expected = the row's own no-timeout mean shrunk toward `league_all` with weight `no_prior_k`, then (to_net − expected) per timeout shrunk by n/(n+`prior_k`). Coach identity: league codes through `coaches.py`. Written by `build_timeouts.py` (Phase 2, after `build_twins.py`; helpers in `timeouts.py`; default run rebuilds the current season and the index, the other season files are read from disk; `--all` every season); minute-only clocks (2007-08 to 2011-12) are `approx`.
- `docs/data/twins/` — Historical twins (the 5 most similar seasons by other players): `{code}.json` (per eligible season: team, gp, mpg, ppg/rpg/apg line, and `twins` with code, name, season, team, score 0–100, line) and `index.json` (min_gp 15, min_mpg 10, shrinkage priors, the 16 features, `scale_d` = median random-pair distance of candidate seasons, seasons and candidate_seasons); written by `build_twins.py` (Phase 2, after `build_big_moments.py`; helpers in `twins.py`) from `data_cache/player_games_*.csv`. Candidates are completed seasons only; every eligible season (including the current one) is queried. Files are rewritten only when their bytes change and a player with no eligible season loses his file
- `docs/data/shots/` — Shot Quality (expected points from shot location, per shot): `{S}.json` (per season: players, teams offence and defence, league), `index.json` (seasons, league trend, all ranked careers plus top-100 best-season and best-quality lists, `constants`: prior weight k 25, season lines 625/675 cm, rim 150 cm, thresholds, pooled all-seasons rates, shot-making and shot-quality stability), `players.json` (players with 100+ career FGA: career totals, rank, per-season series; rank needs 1,000 FGA over 3+ seasons played, used by the Careers line); written by `build_shot_quality.py` (Phase 2, after `build_impact.py`; helpers in `shot_quality.py`) from `shot_data_{S}_{S}.csv` and `player_games_{S}.csv`; rendered by `shotquality.html`/`shotquality.js`/`shotquality-core.js`. The default run keeps the stored constants and stability and rebuilds the current season, the league trend and the all-time lists; `--all` is local-only and recomputes everything. Rim and mid-range shares are not comparable across eras.
- `docs/data/shots/games/` — Shot battle per game: `{S}.json` (`games`: every game with shot rows for both teams: gc, phase, round, home, away, points, expected points `hx`/`ax` = Σ xPTS + actual free throws, FGA, xPTS per shot, shot-making per shot, home win probability `p`; plus `standings`, the expected standings with regular season = phases RS and TS, `steals` (top 25) and `skipped`), written by `build_shot_quality.py` alongside `docs/data/shots/index.json`, whose `constants` gain `win_a`/`win_b` (logistic home win probability, `a` = 0 for Final Four) and `win_fit` (n, log loss, shot-winner share), and which gains `games_seasons` and `steals_all` (all-time top 50 steals). Shown on the Shot Quality Games tab (expected standings and steals), as a card on Replay and as a verdict line on Recap (via `docs/shot-battle.js`). `--all` refits `win_a`/`win_b`; the default run reads them and skips games when they are missing.
- `docs/data/current/round_hooks.json` — Season Hub milestones (reached last round, coming up) and active streaks; `docs/data/current/on_this_day.json` — per calendar day, best past performances and birthdays. Both written by `build_round_hooks.py`
- `docs/data/current/rivalry_notes.json` — Rivalry Notes for every pair of current teams, written by `build_rivalry_notes.py`; rules in `rivalry_notes.py`
- `data_cache/roster_{S}.json` — Roster birth-date cache for On this day birthdays (from the people endpoint; gitignored, lives in the CI cache)
- `docs/data/percentiles/{S}.json` — Per-season player percentile ranks (this season, all seasons since 2007-08, plus position and impact for the current season), written by `build_percentiles.py`; ranking logic in `percentiles.py`
- `docs/data/current/pace.json` — League/team pace by season, written by `calculate_game_records.py`
- `docs/data/current/highlights.json` — Topical picks for page defaults (headline matchup, game of the round, standings leader, MVP top 2, top performers), written by `export_dashboard_data.py`
- `docs/data/current/updated.json` — `{updated, round, season}` for the shared "last updated" line (`docs/updated-stamp.js`, every page but About); written by `export_dashboard_data.py` with the same `updated` as `dashboard.json`
- `docs/data/current/dashboard.json` — Aggregated export consumed by the frontend

### Team Code Conventions

20 teams in the current season. Team codes (3-letter, e.g. OLY, PAN, BAR) are used everywhere. `TEAM_NAMES` and `TEAM_COLORS` live only in `docs/constants.js` (plus season helpers `dashboardSeason`, `seasonLabel`, `playoffsStarted`, `loadPlayoffDashboard`). Schedule team-name variants map to codes in `team_aliases.py` (`team_code()`); add new variants there when a club renames. Codes can be counter-intuitive: `PAN` is Panathinaikos, `PAM` is Valencia Basket; teams that leave (e.g., `MCO` Monaco after 2025-26, `BER` ALBA Berlin after 2024-25) only appear in older seasons' data.

## Key Patterns

- **chart_utils.py** provides shared plotting helpers (logo overlays, diverging bar charts, color themes). Import from here when creating new visualizations.
- **export_dashboard_data.py** is the bridge between Python and the frontend. Any new metric must be added here to appear on the dashboard.
- **euroleague_api** package is the sole data source. It provides game stats, play-by-play, and shot data endpoints.
- **Sparse matrix approach** in calculate_rapm.py: lil_matrix → csr_matrix with +1/-1 player indicators for ridge regression.
- **Two-pass informed prior** in RAPM: Pass 1 (low alpha=100) generates noisy targets, box-score model predicts RAPM, Pass 2 uses predictions as regularization center.
- **Windows development**: The venv Python is at `.venv/Scripts/python.exe`. Use forward slashes and Unix shell syntax (bash on Windows).

## CI/CD

Two GitHub Actions workflows:
- `refresh_data.yml` — Runs Wed–Sat 01:00 UTC: full pipeline + auto-commit
- `wp_replay_update.yml` — Daily 03:00 UTC: fetches all-seasons PBP, preprocesses WP replay data
