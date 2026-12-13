# xPTS scoring check and expected free throws: design (short)

Date: 2026-12-13. Builds on Shot Quality (`2026-12-13-shot-quality-design.md`) and Expected standings
(`2026-12-13-expected-standings-design.md`, merge `f9b5b73a`).

## Intent

Improve the expected-points algorithm only where a measurement says it helps. First a reusable scoring check, then
the first candidate change: expected free throws. Later candidates (putbacks and transition derived from the
play-by-play, a smooth model) must pass the same check. The shot file's FASTBREAK / SECOND_CHANCE /
POINTS_OFF_TURNOVER flags are set only on made shots (100% make rate when flagged, 2025-26) and exist only from
2016-17, so they are never used.

## Goals

- **Scoring check** (`xpts_eval.py`, pure and tested; `evaluate_xpts.py`, local script writing a report):
  1. Per shot, leave-one-season-out: for each season, bin rates from every other season (same bins, no shrinkage to
     the held-out season); log loss and Brier score of make/miss against two baselines (league make rate by value;
     4-zone model: rim, mid-range, corner three, other three). Per season and pooled.
  2. Per game, predictive: within each team-season (regular season = RS + TS), games ordered by date and split into
     first and second half; correlate a team's first-half mean of a margin measure with its second-half actual margin
     per game and win share. Measures: actual margin, expected margin (current: actual free throws), expected margin
     with expected free throws. Pooled over every team-season since 2007-08, plus the number of seasons in which
     each measure wins.
- **Expected free throws** (candidate): team expected points = Σ field-goal xPTS + FTA × the league's free-throw
  percentage that season (all phases; user decision 2026-12-13: league %, not the team's own).

## Decision rule

Adopt expected free throws if its pooled first-half → second-half correlation (margin) is at least the current
measure's and it wins in at least half the seasons. Otherwise keep the check and its report, drop the change, and
say so. The in-game win-probability fit is not the test: actual free throws decide actual games, so the current
measure fits same-game results better by construction.

## If adopted

- `shot_games.team_games` gains `fta`; `game_rows` takes the season's league free-throw percentage; each games file
  stores `ft_pct`. `--all` refits a and b; the default run computes the current season's free-throw percentage from
  its own box scores. Expected standings, steals and the Replay/Recap verdicts follow.
- About `#shot-quality` and the validation report describe the new formula and the check's result; the copy split
  (shots / free throws / location shares of the margin) is recomputed.

## Non-goals

Putbacks, transition, heaves, smooth models, shooter-specific expectations (later, through the same check).

## Approaches

Score first, then change (chosen): every change is measured. Changing first and validating after was rejected:
it can't tell whether the new numbers are better or only different.

User decisions: league free-throw percentage; merge and push when the final review is clean.
