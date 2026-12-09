# Player-games table (all seasons) — design

Approved 2026-12-09. Step 0 of `superpowers/feature-ideas.md`.

## Why

Game logs, career highs and splits, the Game Finder, milestones, streaks and On This Day all need one row per player
per game for every season since 2007-08. Today full per-game box scores exist only for 2024–2026
(`mvp_all_game_stats_{S}.json`); `game_highs.py` rebuilds a partial line (points, rebounds, assists, threes, PIR)
from play-by-play for every season but keeps only the top lines.

## Goals

- `data_cache/player_games_{S}.csv` for every season in `ALL_SEASONS` (2007–2026): one row per player who appeared
  in a game, official box-score stats plus game context.
- Past seasons fetched once and committed; the current season updated each pipeline run, fetching only new games.
- Player IDs that match the career pages (`docs/data/current/player_career_stats.json`), so rows can link.

## Non-goals

- No site change. Career-page game logs are the next step, with their own design.
- No change to existing consumers of `mvp_all_game_stats_{S}.json` or `game_highs.py`.
- No frontend export format yet; that is decided with the first page that reads the table.

## Approaches

- **Official API box scores (chosen).** `BoxScoreData('E').get_players_boxscore_stats(season, gamecode)` was
  checked on 2026-12-09 for 2007 and 2015 games: it returns the official line with minutes, 2PT/3PT/FT made and
  attempted, OREB/DREB/REB, AST, STL, TOV, blocks for/against, fouls committed/drawn, PIR (`Valuation`), plus/minus
  and `IsStarter`. One call per game, ~5,500 games total.
- **Rebuild from play-by-play.** No API calls, but minutes from IN/OUT events are approximate, truncated logs are
  dropped (`pbp_games.clean_game` rejects them), and numbers would disagree with official stats. Rejected.
- **Hybrid** (API for missing seasons only, keep `mvp_all_game_stats` for 2024–26). Two sources with different
  columns for one table. Rejected.

## Design

**Columns** (snake_case): `season, gamecode, date, phase, round, team, opp, home, won, team_pts, opp_pts,
player_id, player_name, starter, minutes` (decimal minutes), `pts, fg2m, fg2a, fg3m, fg3a, ftm, fta, oreb, dreb,
reb, ast, stl, tov, blk, blk_against, pf, fd, pir, plus_minus`.

- Box-score rows for `Team` and `Total` are dropped. Players with no minutes (`Minutes` empty, `DNP` or `00:00`) are
  dropped. `IsPlaying` is not a played flag: it is 0 for bench players with minutes.
- `player_id` strips the leading `P` (`PBFY` → `BFY`, `P003367` → `003367`), the form used by
  `player_career_stats.json`, `mvp_all_game_stats_{S}.json` and `pbp_games._pid`.
- **Game context from the schedule feed.** `fetch_schedule.py`'s XML feed serves old seasons (checked for 2007):
  date, phase (`round` = RS/TS/PO/FF/PI), round number (`gameday`), home/away codes, `played`. Team points and
  `won` come from the box-score `Total` rows.

**Fetching.** A new `fetch_player_games.py --season S` (default `CURRENT_SEASON`) uses `incremental_fetch`
(`played_gamecodes` + `fetch_missing_games`) so a run only requests games not yet in the CSV and can resume after a
failure or throttling. A `--all` flag loops over `ALL_SEASONS` for the one-time backfill, run locally (estimate: one
to two hours).

**Pipeline.** Added to Phase 1 of `refresh_all.py` after `fetch_schedule.py`. The current season's
`player_games_{S}.csv` joins the CI fetch cache in `refresh_data.yml` (restore and save steps) and is gitignored like
`games_{S}.csv`; past seasons are committed with `git add -f`. The CLAUDE.md season-rollover checklist gets the new
file in step 6.

**Checks.**
- Unit tests (no network) for row normalization: minutes parsing, Team/Total/DNP filtering, ID form, context join.
- A validation script (`check_player_games.py`) that compares 2024–26 rows with `mvp_all_game_stats_{S}.json` and the
  top lines in `docs/data/current/game_highs.json` with the table, and reports per-season row/game counts against
  the schedule's played games.
- `tests/test_no_hardcoded_season.py` must still pass.

## Left to the builder

- Exact old-season schedule file naming (reuse `schedule_{S}.json` or write elsewhere so the root isn't cluttered
  with 18 more files) — keep it consistent with `played_gamecodes`.
- Request pacing for the backfill (reuse `fetch_with_retry` defaults unless the API throttles).
- How to handle games the schedule marks played but the API returns empty for: log and skip, listed in the
  validation report.
