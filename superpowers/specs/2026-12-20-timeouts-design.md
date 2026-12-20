# Timeouts: do they stop runs? — design

Date: 2026-12-20. Status: the user chose "just dive in, go with the coach's decision story" (the Runs and timeout lab
from feature-ideas). Design calls below are mine unless marked as the user's.

## Intent

Answer the coach's question honestly: when the opponent goes on a run, does calling timeout stop it? And show which
coaches reach for a timeout, how quickly, and how their teams do afterwards. Every season since 2007-08 for the
league answer; coach names from 2015-16 (the league's game header has none before), team rows before that.

The honest comparison is the core of the feature: runs end on their own (the trailing team usually scores next
anyway), so a timeout is judged against the same situation without one, never against "did the run stop".

## Prototype result (all seasons, the rules below)

About 16,000 decision points. The trailing team scored next 60.1% after a timeout at an 8–9 run vs 58.7% without;
net points over the next 2 minutes +0.51 vs +0.43. Larger runs: no consistent edge either way. The page's headline
is that timeouts make little measurable difference.

## Definitions (exact)

- **Run:** consecutive points by one team with none by the other (free throws count). The **victim** is the other team.
- **Decision point:** the moment a runner's scoring play leaves the run at `RUN_MIN = 8` points or more. Every such
  scoring play is a decision point (8-0, then 10-0, …). The victim normally has the ball next.
- **Timeout group:** the victim calls a team timeout (PLAYTYPE `TOUT`, CODETEAM = victim; PLAYTYPE values are
  stripped of spaces) after the decision point and before the next scoring play by either team. TV timeouts
  (`TOUT_TV`) never count as the victim's timeout.
- **Outcomes,** measured from the decision point for both groups:
  - `stop`: the victim makes the next scoring play (no next score in the game = not stopped);
  - `net`: victim points minus runner points over the next `WINDOW = 120` seconds of game clock, same period only.
- **Excluded decision points:** under 120 s left in the period; the last 180 s of the 4th quarter; overtime; garbage
  time (the site's rule, `lineup_utils._garbage_rows` with `garbage_time.model_wp()`; if the model file is missing,
  the build fails, as elsewhere).
- **Run buckets:** `8-9`, `10-11`, `12-13`, `14+`, by run size at the decision point.
- **Clock:** `lineup_utils._clock_step`; 2007-08 to 2010-11 have minute-only clocks (`approx`), as on Big Moments.
- **Teams A/B:** A = home. Team codes come from the scoring rows (the team whose `POINTS_A` rises is A).

## Coaches

- `data_cache/coaches_{S}.json`: `{gamecode: {"a": home code, "b": away code, "ca": raw coach A, "cb": raw coach B}}`
  from `https://live.euroleague.net/api/Header?gamecode={gc}&seasoncode=E{S}` (fields `CodeTeamA`, `CodeTeamB`,
  `CoachA`, `CoachB`), seasons 2015 and later (`COACH_FIRST_SEASON = 2015`). Empty strings mean unknown.
- Name formats vary ("OBRADOVIC, ZELIMIR" / "OBRADOVIC, ZELJKO", "TRINCHIERI ANDREA", "PASCUAL VIVES XAVIER" /
  "PASCUAL, XAVI"). Identity key = (first surname token, first-name initial): with a comma, surname = text before
  it and first name = first token after; without, surname = first token and first name = last token. Display name =
  the most common comma-form spelling for that key, as "First Last" in title case (fallback: the most common
  spelling, title case). A name without a comma may be surname-first or first-name-first ("VELJKO MRSIC" next to
  "MRSIC, VELJKO"): it takes the first candidate key (first token, second token, last token as the surname) that is
  the key of a comma-form name in the cached data, else the first-token rule; one mapping is built over all seasons.
- A coach row is per (season, team, coach): mid-season changes split naturally because the coach is per game.

## Data

- `docs/data/timeouts/{S}.json`: `season`, `approx`, `league` (per bucket: `to` and `no`, each `[n, stop_sum,
  net_sum]`), `rows` (one per team-coach: `team`, `coach` key or null, `name` or null, `games`, `runs` = distinct
  runs that reached a counted decision point, `runs_to` = those with at least one victim timeout at a counted
  decision point, `trig_sum` = Σ run size at the first such timeout per run, `to_n` per bucket (list of 4),
  `to_stop`, `to_net` (sums over its timeout decision points), `no_n`, `no_stop`, `no_net` (its no-timeout ones)).
- `docs/data/timeouts/index.json`: `seasons` (newest first), `constants` (`run_min`, `window`, buckets, `prior_k`,
  `coach_first_season`), `league_all` (bucket sums over all seasons), `trend` (per season: decision points, timeout
  share, stop and net with and without timeout), `coaches` (all-time per coach key over seasons with names: name,
  teams, seasons, games, runs, runs_to, trig_sum, timeout count, stop and net sums, expected stop and net sums).
- **Expected** for a coach = Σ over buckets of (his timeout count in bucket × league all-seasons no-timeout mean in
  that bucket). The table shows **vs expected** = (observed − expected) / timeouts, shrunk by n / (n + `prior_k`),
  `prior_k = 30`.
- `build_timeouts.py`: default run rebuilds the current season file and the index (past season files are read from
  disk, like the heatmaps); `--all` rebuilds every season with play-by-play. Files are rewritten only when bytes change.
- `fetch_coaches.py`: incremental (fetch only games missing from the cache, gamecodes from the season's PBP),
  `--season S`, `--all` (2015 to current). Polite 0.15 s between requests, 3 tries. Runs in Phase 1 after
  `fetch_pbp.py`; `refresh_data.yml` commits `data_cache/coaches_*.json`.
- Phase 2: `build_timeouts.py` after `build_twins.py`.

## Page: `timeouts.html` ("Timeouts", nav group Teams, after Game Control)

1. **Verdict card** — "Do timeouts stop runs?" A season picker (All seasons default, then each season). One sentence
   built from the numbers ("After an opponent run of 8+, teams that called timeout scored next 59.7% of the time;
   teams that didn't, 58.6%."). Per bucket, two horizontal bars each for "Scored next" and "Net points, next 2 min":
   Timeout vs No timeout, values labelled, legend, n shown. Below: one line on why the comparison is to no timeout.
2. **Coaches card** — picker: "All seasons (2015-16 on)" default, then each season. Sortable table: Coach (team
   logos), Games, Runs faced, Called timeout %, Avg run when called, Scored next after timeout %, vs expected (net
   points per timeout, signed, one decimal). Minimum runs faced: 40 all-time, 8 in a season, with a "Show all" toggle.
   Seasons before 2015-16 list teams with "Coach not recorded".
3. Phones: 390 px with no sideways page scroll (the table scrolls inside its card).
- About page entry; CLAUDE.md data-file entry; nav entry (tests enforce the placeholder).

## Non-goals

- After-timeout play execution (points on the first possession after a timeout) — a possible follow-up.
- Per-game run logs on Replay/Recap (the game story the user did not pick).
- Any causal claim beyond the matched comparison by run size.

## Anti-goals

- Presenting "the run stopped after X% of timeouts" without the no-timeout comparison.
- Ranking coaches on raw small samples (always shrink, always show n).
