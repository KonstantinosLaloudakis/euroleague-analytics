# Expected standings and steals: design

Date: 2026-12-13. Builds on Shot Quality (`superpowers/specs/2026-12-13-shot-quality-design.md`, merge `2da9c397`).

## Intent

Analytics first: for every game since 2007-08, **did the result match the shots?** Football's expected-goals tables
made this question familiar. Here it is grounded in the shot-quality model just shipped: each field goal already has
location-based expected points (xPTS). Shot-making is mostly noise year to year (season-to-season r 0.40), so a team
that wins while taking worse shots partly got lucky. Audience: the site's public readers, mostly on phones.

## Goals

- Per game, per team: actual points, expected points, shot quality, shot-making, and the expected margin.
- **Expected standings** per season (regular season): each team's real wins next to its expected wins, where each
  game gives a share of a win from its expected margin.
- **Steals**: wins by the team that lost the shot battle by the most, per season and all-time, with phase.
- A Shot quality card on every Replay game, and a one-line verdict on each Recap game card.

## Non-goals

- Per-player per-game xPTS.
- Modelling possessions (turnovers, offensive rebounds, free-throw trips). Free throws enter at their actual value.
- Feeding Elo or Monte Carlo (the "does expected margin predict better than actual margin" test is a later idea).

## Anti-goals

- Presenting expected wins as "who deserved to win" without saying the model sees only where field goals were taken.
- A phone table where the team, real wins and expected wins aren't all visible without scrolling.

## Definitions

- Team expected points in a game = Σ xPTS of its field goals + its actual free throws made.
- Expected margin (home view) = home expected points − away expected points. Actual margin likewise.
- Checked 2026-12-13: shot-file field goals (rows not starting `FT`) match box-score field-goal points exactly per
  team-game (2008, 2016, 2025), so expected and actual points share one scale.
- **Win probability**: P(home wins) = 1 / (1 + e^(−b × expected margin)), one coefficient b, no intercept (the
  expected margin already reflects where each side shot), fitted by maximum likelihood on every game with shot data
  since 2007-08 (all phases). Away probability = 1 − home. `--all` fits b and stores it; the default run reads it.
- **Expected wins** = Σ of a team's win probabilities over regular-season games with shot data.
- **Steal**: a game won by the team with the lower expected margin. Ranked by the winner's expected margin (most
  negative first), e.g. "won despite −14.3 on the shot battle".
- Games with no shot data are left out and counted (2007-08 and 2024-25 miss one game each).

## Approaches

1. **Inside the shot-quality build (chosen).** `build_shot_quality.py` already gives each shot its xPTS. Add pure
   per-game helpers in a new `shot_games.py` (aggregate, fit b, standings, steals) and write a per-season games file
   from the same run. One pipeline step, one set of constants.
2. Separate script reading the shot CSVs again: duplicates the xPTS step and the stored rates. Rejected.
3. Write into the Replay game files (`docs/data/{S}/{gc}.json`): those come from a different workflow
   (`preprocess_wp_data.py`, daily), so two writers would fight. Rejected.

User decisions (2026-12-13): win probability rather than winner-takes-all; card on Replay and Recap; standings from
the regular season only; merge and push when the final review is clean.

## Outputs

`docs/data/shots/games/{S}.json` (row-shaped):

- `games`: one row per game: gamecode, phase, round, home, away, actual points (both), expected points (both),
  FGA, shot quality, shot-making (both), home win probability.
- `standings`: regular season, per team: games, wins, expected wins, wins − expected wins, actual and expected margin
  per game.
- `steals`: the season's steals (all phases), top 25.

`docs/data/shots/index.json` gains `games_seasons`, `steals_all` (top 50 all-time) and `constants.win_b`, plus the
fit's validation numbers (log loss, and how often the team that won the shot battle won the game).

## Pipeline

- `shot_games.py` pure and unit-tested; `build_shot_quality.py` writes the games files: the default run writes the
  current season's, `--all` writes every season and refits b. No new `refresh_all.py` step.
- Validation report: `superpowers/reports/2026-12-13-expected-standings-validation.md` (b, calibration of win
  probability by bins, share of games won by the shot-battle winner, biggest over- and under-performers, steals
  spot-checked against Replay).

## Site

- **Shot Quality page, new Games tab**: season select (newest first). Expected standings table: rank, team (logo),
  W, xW, W − xW (default sort), then margins behind "More columns". Below it, Steals: All / Regular season / Playoffs
  filter, each row linking to `replay.html?season=S&game=GC`. An "All seasons" option shows `steals_all`.
- **Replay**: a "Shot quality" card next to the existing shot chart: per team points, expected points, shot quality,
  shot-making, and one verdict line; link to the Games tab. Loads `data/shots/games/{S}.json` lazily; hidden if
  the game has no row.
- **Recap**: one verdict line per game card, from the current season's games file; silent if missing.
- **About**: `#shot-quality` gains expected standings and steals (the formula, b, the field-goals-only caveat).
- Verdict wording is the builder's call within: say who won the shot battle and by how much, and say when the other
  side won the game anyway; call it even under a small threshold.

## Left to the builder

Exact verdict threshold and wording, file field names, the Games tab layout details, and the Replay card's position.

## Settled after validation (controller's calls, 2026-12-13; override the text above)

- **Home-court term.** P(home wins) = 1 / (1 + e^(−(a + b × expected margin))), a and b fitted jointly by maximum
  likelihood on every game with shot data; **a = 0 for Final Four games** (neutral court). Stored as
  `constants.win_a` / `constants.win_b`. Validation: a 0.387 (an even shot battle gives the home team 59.6%),
  b 0.065, log loss 0.625 vs 0.693 for a coin flip; every calibration bin within 3.7 pp. Without the term home
  teams won 8 pp more often than predicted.
- **Regular season = phases RS and TS** (TS = Top 16, the second group stage of 2007-08 to 2015-16). Standings use
  both; the steals filter's "Regular season" is RS + TS and "Playoffs" is PI, PO, FF. Games played differ within those
  seasons (10 vs 24), so the standings table shows games played.
- **Steal** stays defined by the shot battle (the winner had the lower expected margin), not by win probability; copy
  reads "won despite losing the shot battle by X". A home team that lost the shot battle narrowly may still have been
  the model's favourite; the list is ranked by margin, so its top is unaffected.
- **What the expected margin measures.** Its variance is 54% field-goal attempts, 28% free throws made, 17% shot
  quality. Copy says expected points come from how many shots a team took, where it took them, and its free throws;
  never "shot quality" alone. Cards show FGA.
- Coverage: 2007-08 and 2024-25 are complete; 2018-19 game 21 is missing from the source data.
