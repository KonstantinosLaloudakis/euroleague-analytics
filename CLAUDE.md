# CLAUDE.md

EuroLeague basketball statistics, every season since 1991-92 (play-by-play since 2007-08; 1991-92 to 1999-2000 from FIBA). Python scripts download data, compute metrics and write JSON; a vanilla JS site in `docs/` (GitHub Pages, no build step) reads it.

## Reference

Before changing a page, a builder or a data file, read its section in `superpowers/reference/` (grep the script's or file's name there). A section holds what the code does not say: file shapes, failure rules, what to rebuild after a change, and wording limits for the page.

| File | Read it for |
|---|---|
| `sources.md` | Fetch scripts, caches and refetching, box scores, play-by-play, player codes, coach codes, birth dates and countries, transfer sources |
| `models.md` | Oracle and Elo forecasts, win probability, garbage time, impact and RAPM, MVP race, Big Moments, shot quality, luck label, shot clock |
| `players.md` | Careers, records, Game Finder, On/Off, lineups, rotations, projections, scouting, assists, scoring clock, teammate shots, twins, percentiles |
| `teams.md` | Clubs, coaches and their decisions, playoff series and bracket, seasons, awards, greatest teams, starts, local players, transfers, timeouts, possession starts |
| `this-season.md` | Files in `docs/data/current/`: dashboard, next round, hooks, rivalry notes, search index; last season's archive |
| `frontend.md` | Every page with its URL parameters, navigation, shared JS helpers, About page |
| `season-rollover.md` | The yearly steps when a new season starts, and what to refit or update after a final |

A new feature gets its section there; this file takes only what every task needs.

## Commands

```bash
.venv/Scripts/python.exe refresh_all.py   # fetch, compute, draw, export (python3 on macOS/Linux)
#   --no-fetch         recompute from cached data
#   --viz-only         charts and export only
#   --with-animations  also the GIF (slow)
#   --commit           stage and commit the round's outputs
.venv/Scripts/python.exe -m pytest tests/ -q
node --test tests/js/*.test.js
```

`refresh_all.py` is the list of pipeline steps, in the order they depend on each other. By hand only: `check_birth_countries.py`, `check_player_games.py`, `check_early_seasons.py`, `backtest_monte_carlo.py`, the `fit_*.py` scripts and most builders' `--all`. No linter.

## Where files go

- Root: live scripts and the inputs the pipeline reads there. No chart, one-off script or result belongs in it (`tests/test_repo_layout.py`).
- `data/`: shots (`shot_data_{S}_{S}.csv`), one copy. `data_cache/`: play-by-play, box scores and the other fetched sources.
- `data_cache/fiba/`: FIBA's seasons 1991-92 to 1999-2000, fetched once by hand and read only through `fiba_seasons.py`; the site builds without the folder.
- `data_cache/suproleague/`: FIBA's SuproLeague of 2000-01, a second competition of that season (game codes above 1000, `comp: 'S'` in JSON), fetched once by hand and read only through `suproleague.py`.
- `data_cache/eurocup/`: the EuroCup (the ULEB Cup until 2007-08), for the Careers page's second table alone; written by `fetch_eurocup.py` every night and read only through `eurocup.py`; the site builds without the folder.
- `outputs/rounds/`: every output of a round, through `round_files.py` (`round_path` to read, `round_out` to write). The refresh workflow commits it.
- `docs/`: the published site. Notes go to `superpowers/` (`specs/`, `plans/`, `reports/`, `reference/`), never to `docs/`.
- `archive/{year}/`: past seasons' round outputs. `legacy/`: old experiments with their data and charts, used by nothing; never import or read from it.

## Rules for the pipeline

- **Season:** a season is its starting year (2026 = 2026-27). Take it from `season_config.py` (`CURRENT_SEASON`, `season_label()`, `season_code()`, and three lists: `ALL_SEASONS`/`COMPLETED_SEASONS` = with play-by-play, from 2007-08; `BOX_SEASONS`/`COMPLETED_BOX_SEASONS` = with box scores, from 2000-01, only for the history pages that say so; `FIBA_SEASONS` = 1991-92 to 1999-2000, only for the history pages that take them by name); a year written in a script fails `tests/test_no_hardcoded_season.py`. `EUROLEAGUE_SEASON` overrides it for one run.
- **Round:** outputs carry the round (`adjusted_ratings_R34.json`), taken from `max(GP)` in `mvp_standings_derived.json` and passed as `EUROLEAGUE_ROUND_SUFFIX`.
- **Export:** `export_dashboard_data.py` writes `docs/data/current/dashboard.json`, which most pages read; a new current-season metric goes in there. Chart helpers are in `chart_utils.py`.
- **CI caches:** the path list of a cache step is part of the cache's identity. Changing it mid-season makes a run fetch the whole season again.
- **Foul codes** live in `play_codes.FOULS`, which every module takes them from (offensive fouls, `OF`, are left out on purpose; the league renames them: `CMT` and `CMU` became `CMT1`, `CMT2`, `CMU_FL` and `CMU_DI` in 2026-27); `tests/test_play_codes.py` fails when the current season has a code nobody knows yet.
- **Play-by-play** is processed in file order (the API's row order, which the caches keep): the league's corrections get a new, high NUMBEROFPLAY at their real place, so NUMBEROFPLAY is an id, never a sort key. The feed calls every overtime period 5; `in_play_order` also numbers them 5, 6, 7 (from `MINUTE` and the clock), so load `PERIOD`, `MINUTE`, `MARKERTIME` and `PLAYTYPE`. Order rows with `pbp_order.in_play_order(df)` (`tests/test_play_order.py` fails if a pipeline module orders by NUMBEROFPLAY).
- **Missing round files:** `chart_utils.ratings_path(base)` returns the current-round ratings file or None; scripts skip rather than read last season's unsuffixed files (export uses `load_with_fallback(..., strict=True)`).
- **Early season:** metrics with minimum-games thresholds (MVP ≥5 GP, TPM/WIR ≥10 GP, GCI needs WP replay data) skip gracefully and fill in as rounds accumulate.

## Rules for the site

- Each page is an HTML file with its own `<style>` and JS file, `docs/style.css` and `docs/constants.js` shared. Charts are Plotly (CDN) or inline SVG.
- Use the shared helpers: `names.js` for player names, `team-logos.js` for logos, `player-links.js`, `club-links.js` and `season-links.js` for links. A new page goes into `NAV_GROUPS` in `nav.js`.
- A new or changed feature also updates `docs/about.html`; tests compare many of the figures it quotes with the data.
- Spell the competition "EuroLeague" in all text (`tests/test_league_spelling.py`).

## Teams

20 teams in the current season. Team codes (3-letter, e.g. OLY, PAN, BAR) are used everywhere. `TEAM_NAMES` and `TEAM_COLORS` live only in `docs/constants.js` (every page loads it: the nav search takes club names from it; plus season helpers `dashboardSeason`, `seasonLabel`, `playoffsStarted`, `loadPlayoffDashboard`). Schedule team-name variants map to codes in `team_aliases.py` (`team_code()`); add new variants there when a club renames. Codes can be counter-intuitive: `PAN` is Panathinaikos, `PAM` is Valencia Basket; teams that leave (e.g., `MCO` Monaco after 2025-26, `BER` ALBA Berlin after 2024-25) only appear in older seasons' data.

## CI

- `watch_games.yml`: every hour (GitHub starts scheduled runs hours late), `watch_games.py`: a run that finds a game ending within 4 hours waits for it and then starts the two workflows below, so a game is on the site the same evening. The two below take turns (`concurrency: site-data`) and stay scheduled for corrections.
- `refresh_data.yml`: Wed–Sat 01:00 UTC, the full pipeline, commits the data, then runs the tests.
- `wp_replay_update.yml`: daily 03:00 UTC, fetches all-seasons PBP and this season's shots (`fetch_shot_data.py`, kept in its own `replay-shots-{S}` CI cache), preprocesses WP replay data. A Replay file keeps its published shots (`adv.s`, `q` = period from the shot's `MINUTE`) when the shot data lacks the game
