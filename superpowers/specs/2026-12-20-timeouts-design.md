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

The first prototype judged every scoring play, including a basket whose and-one free throw was still to come and the
first of two free throws. Those mid-trip points (about 700) almost never had a timeout (the timeout row comes after
the free throws) and their "next score" was the runner's own free throw, so they dragged the no-timeout group down
(scored next 0.0%, net −0.60). Judged only at the end of the scoring trip (final review ruling):

13,885 decision points (2007-08 to 2026-27 so far). A later review ruling (below, Timeout group) also closed the
timeout window at the first live-ball row after the trip: a timeout called after the victim has used a possession
had scored next only about 34%, which had pulled the timeout group down (61.1% vs 64.9% before that ruling).
Trailing team scored next / net points over the next 2 minutes:

| Run | Timeout (n) | No timeout (n) |
|---|---|---|
| 8-9 | 64.6%, +0.62 (1,765) | 64.4%, +0.51 (6,718) |
| 10-11 | 62.3%, +0.52 (665) | 63.2%, +0.54 (2,626) |
| 12-13 | 62.3%, +0.55 (231) | 63.4%, +0.68 (1,079) |
| 14+ | 71.8%, +0.87 (103) | 64.6%, +0.63 (698) |
| All | 64.1%, +0.60 (2,764) | 64.0%, +0.54 (11,121) |

Calling timeout makes no measurable difference: scored next 64.1% vs 64.0%, net +0.60 vs +0.54; the season-by-season
net gap ranges from −0.3 to +0.6. The page's headline is that timeouts make little measurable difference.

## Definitions (exact)

- **Run:** consecutive points by one team with none by the other (free throws count). The **victim** is the other team.
- **Scoring trip:** a scoring play and the runner's free throws of the same dead ball (an and-one, the rest of a
  free-throw trip). A scoring play is mid-trip when the runner's next scoring row is its own free throw (PLAYTYPE
  `FTM`, CODETEAM = runner) reached across only dead-ball rows (`TRIP_GAP`: fouls, foul drawn, substitutions,
  timeouts, assists, coach's challenges, the runner's rebound of its own missed free throw, and the runner's `FTM`/
  `FTA` rows) at the same clock. Minute-only clocks (2007-08 to 2011-12) skip the clock test and rely on the play
  sequence alone. The trip's last row is its last runner free-throw row (made or missed), or the scoring play.
- **Decision point:** the end of a runner's scoring trip that leaves the run at `RUN_MIN = 8` points or more, judged
  from the trip's last row with the run size after the whole trip. Every such trip is a decision point (8-0, then
  10-0, …). Mid-trip scoring plays are never decision points. The victim normally has the ball next.
- **Timeout group:** the victim calls a team timeout (PLAYTYPE `TOUT`, CODETEAM = victim; PLAYTYPE values are
  stripped of spaces) from the trip's first scoring row until the first live-ball row after the trip (`LIVE_BALL`,
  either team: `2FGA`, `2FGM`, `3FGA`, `3FGM`, `2FGAB`, `3FGAB`, `LAYUPATT`, `LAYUPMD`, `DUNK`, `TO`, `ST`, `O`, `D`;
  or a victim `FTA`/`FTM`) and before the next scoring play by either team. Dead-ball rows (fouls, substitutions, TV
  timeouts) do not close the window. A victim timeout after that point leaves the decision point in the no-timeout
  group: it is judged as it stood when the run reached 8+. TV timeouts (`TOUT_TV`) never count as the victim's
  timeout.
- **Outcomes,** measured from the decision point for both groups:
  - `stop`: the victim makes the next scoring play (no next score in the game = not stopped);
  - `net`: victim points minus runner points over the next `WINDOW = 120` seconds of game clock, same period only.
- **Excluded decision points:** under 120 s left in the period; the last 180 s of the 4th quarter; overtime; garbage
  time (the site's rule, `lineup_utils._garbage_rows` with `garbage_time.model_wp()`; if the model file is missing,
  the build fails, as elsewhere).
- **Run buckets:** `8-9`, `10-11`, `12-13`, `14+`, by run size at the decision point.
- **Clock:** `lineup_utils._clock_step`; 2007-08 to 2011-12 have minute-only clocks (`approx`), as on Big Moments.
- **Teams A/B:** A = home. Team codes come from the scoring rows (the team whose `POINTS_A` rises is A).

## Coaches

- `data_cache/coaches_{S}.json`: `{gamecode: {"a": home code, "b": away code, "ca": raw coach A, "cb": raw coach B}}`
  from `https://live.euroleague.net/api/Header?gamecode={gc}&seasoncode=E{S}` (fields `CodeTeamA`, `CodeTeamB`,
  `CoachA`, `CoachB`), seasons 2015 and later (`COACH_FIRST_SEASON = 2015`). Empty strings mean unknown.
- Name formats vary ("OBRADOVIC, ZELIMIR" / "OBRADOVIC, ZELJKO", "TRINCHIERI ANDREA", "PASCUAL VIVES XAVIER" /
  "PASCUAL, XAVI"). Identity key = (first surname token, first-name initial): with a comma, surname = text before
  it and first name = first token after; without, surname = first token and first name = last token. Display name =
  the most common comma-form spelling for that key, as "First Last" in title case (fallback: the most common
  spelling, title case, with a leading surname moved last; `coaches.DISPLAY_NAMES` overrides both). A name without a comma may be surname-first or first-name-first ("VELJKO MRSIC" next to
  "MRSIC, VELJKO"): it takes the first candidate key (surname = first token with the last or the second token as
  first name, then surname = second or last token with the first token as first name) that is the key of a
  comma-form name in the cached data, else the first-token rule; one mapping is built over all seasons.
- After that mapping, keys that coach the same team in the same season merge (union-find) when their surnames share a
  token of 4+ letters or are within Levenshtein distance 2 (1 when either surname is under 6 letters): "ATAMAN,
  HALIL ERGIN" with "ATAMAN, ERGIN", "TINCHIERI"/"TRINCHERIE"/"TRINCHERI" with "TRINCHIERI", "IVANOV" with
  "IVANOVIC". The key with the most games names the group. Two coaches of one team in one season with unrelated
  surnames stay apart (interim coaches). `coaches.NO_MERGE` (reviewed key pairs, e.g. Vladimir Jovanovic and Dusko
  Ivanovic at RED 2022-23) is never joined, directly or through a third key. `coaches.resolve` applies all of this.
- `coaches.ALIASES` (raw name or key → canonical key, reviewed) joins what the rules cannot see ("ZELIMIR,
  OBRADOVIC", "PHILIPPE HERVE"); `coaches.DISPLAY_NAMES` (key → name) sets the name a coach is known by ("Ergin
  Ataman", "David Blatt", "Xavi Pascual", "Zeljko Obradovic").
- `build_timeouts.py --coach-report` prints every merge, the aliases, keys with under 3 games that share a
  team-season with another key, and similar surnames with the same initial that never share one; run it after new
  coach seasons are seeded and extend the two dicts.
- A coach row is per (season, team, coach): mid-season changes split naturally because the coach is per game.

## Data

- `docs/data/timeouts/{S}.json`: `season`, `approx`, `league` (per bucket: `to` and `no`, each `[n, stop_sum,
  net_sum]`), `rows` (one per team-coach: `team`, `coach` key or null, `name` or null, `games`, `runs` = distinct
  runs that reached a counted decision point, `runs_to` = those with at least one victim timeout at a counted
  decision point, `trig_sum` = Σ run size at the first such timeout per run, `to_n` per bucket (list of 4),
  `to_stop`, `to_net` (sums over its timeout decision points), `no_n`, `no_stop`, `no_net` (its no-timeout ones),
  `no_b` (its no-timeout ones per bucket, list of 4 `[n, stop_sum, net_sum]`)).
- `docs/data/timeouts/index.json`: `seasons` (newest first), `constants` (`run_min`, `window`, buckets, `prior_k`,
  `no_prior_k`, `coach_first_season`), `league_all` (bucket sums over all seasons), `trend` (per season: decision
  points, timeout share, stop and net with and without timeout), `coaches` (all-time per coach key over seasons with
  names, with the season-row fields summed: name, teams, seasons, games, runs, runs_to, trig_sum, `to_n`, stop and net
  sums, `no_b`).
- **Timeout edge** (final review ruling; replaces "vs expected", which compared a coach with the league and so mostly
  measured team strength): expected per bucket = (row `no_b` net sum + `NO_PRIOR_K` × league all-seasons no-timeout
  mean in that bucket) / (row `no_b` count + `NO_PRIOR_K`), `NO_PRIOR_K = 20`; edge = (to_net − Σ_b to_n[b] ×
  expected_b) / n, shrunk by n / (n + `prior_k`), `prior_k = 30`. Net points per timeout against the same coach's
  own results without one, computed in the browser for season rows and the all-time coaches alike.
- `build_timeouts.py`: default run rebuilds every season from `COACH_FIRST_SEASON` to the current one and the index
  (so one coach key map holds across those files; earlier season files are read from disk); `--all` rebuilds every
  season with play-by-play; `--coach-report` prints the coach merges and keys to check, then exits. Files are
  rewritten only when bytes change.
- `fetch_coaches.py`: incremental (fetch only games missing from the cache, gamecodes from the season's PBP; for the
  current season, also games whose cached names are both blank),
  `--season S`, `--all` (2015 to current). Polite 0.15 s between requests, 3 tries. Runs in Phase 1 after
  `fetch_pbp.py`; `refresh_data.yml` commits `data_cache/coaches_*.json`.
- Phase 2: `build_timeouts.py` after `build_twins.py`.

## Page: `timeouts.html` ("Timeouts", nav group Teams, after Game Control)

1. **Verdict card** — "Do timeouts stop runs?" A season picker (All seasons default, then each season). One sentence
   built from the numbers ("After an opponent run of 8+, teams that called timeout scored next 59.7% of the time;
   teams that didn't, 58.6%."). Per bucket, two horizontal bars each for "Scored next" and "Net points, next 2 min":
   Timeout vs No timeout, values labelled, legend, n shown. Below: one line on why the comparison is to no timeout.
   Current all-seasons sentence: "After an opponent run of 8+, teams that called timeout scored next 64.1% of the
   time; teams that didn't, 64.0%."
2. **Coaches card** — picker: "All seasons (2015-16 on)" default, then each season. Sortable table: Coach (team
   logos), Games, Runs faced, Called timeout %, Avg run when called, Scored next after timeout %, Timeout edge (net
   points per timeout vs the same coach's own results without one, signed, two decimals). Minimum runs faced: 40 all-time, 8 in a season, with a "Show all" toggle.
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
