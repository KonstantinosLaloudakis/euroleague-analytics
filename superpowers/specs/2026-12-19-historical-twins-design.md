# Historical twins — design

Date: 2026-12-19. The user asked for "historical twins" (Basketball Reference-style similarity), chose
**seasons** over careers, and handed over the rest ("just dive in"). Everything below past that is my call.

## Intent

A reference-site feature in the "BBRef for Euroleague" direction: for any season a player had, show the
seasons by *other* players since 2007-08 that looked most like it. A visitor on a Careers page learns
"this season played like those", and can click through to those players' careers.

## Goals

- Every player-season with 15+ GP and 10+ minutes a game gets its 5 closest seasons by other players.
- Era-fair: a 2009 three-point rate is judged against 2009's league, not today's.
- Shown on Careers pages as a "Historical twins" card with a season picker.
- Rebuilt by CI every run; past seasons' lists stay stable during a season.

## Non-goals / anti-goals

- No career-arc or same-age matching (needs ages; only 71% of career players have a birth date).
- No positions (the source has none). The profile is how a player played, which is the point.
- Not a projection or prediction. No "will become X".
- Anti-goal: lists dominated by one player (De Colo three times in Larkin's list). One season per twin player.

## The model (validated in a prototype on 3,326 eligible seasons, 2007-08 to 2026-27)

- Source: `data_cache/player_games_{S}.csv` (official per-game box scores, `player_games.DTYPES`), rows with
  minutes > 0, summed per (player_id, season) across teams and phases. Team shown = teams joined with `/`.
- Eligible season: GP >= 15 and minutes per game >= 10.
- Profile (16 features): per-40-minute pts, fg2a, fg3a, fta, oreb, dreb, ast, tov, stl, blk, pf (fouls
  committed), fd (fouls drawn); 2P%, 3P%, FT% shrunk toward that season's league rate with prior weights of
  50, 50 and 30 attempts; minutes per game.
- Each feature is z-scored within its season (mean and SD over that season's eligible rows). Equal weights.
- Distance: Euclidean on the z-scores. Score = round(100 × (1 − d / D)), floored at 0, where D is the median
  distance between two random eligible seasons (fixed sample, seed 0; about 5.3 today). 100 = identical
  profile, 0 = as different as two random seasons. Typical best twins score 55–75.
- Candidates: eligible seasons from **completed seasons only** (`season_config.COMPLETED_SEASONS`), never the
  same player. The current season is a query, not a candidate, so past lists do not change during a season;
  they change once at the annual rollover.
- Each list: the 5 closest distinct players, each represented by their closest season.

Prototype sanity checks: Larkin 2019-20 -> Keenan Evans, De Colo; Micic 2020-21 -> Spanoulis, Wanamaker;
Tavares 2021-22 -> Shawn James, Poirier; Navarro 2010-11 -> Popovic, Rakocevic.

## Approaches considered

1. **Per-season z-scored box profile, nearest neighbours (chosen).** Cheap, explainable, era-fair, uses the
   committed box scores for every season.
2. Add shot-quality and impact features. Richer, but impact and shot data have gaps and change with model
   refits; it would make lists shift for reasons visitors cannot see. Later, if wanted.
3. Learned embeddings / clustering. Opaque, hard to explain on the About page, no clear gain.

## Data out

- `docs/data/twins/{code}.json` per player with any eligible season:
  `{code, seasons: {"<S>": {team, gp, mpg, line: {ppg, rpg, apg}, twins: [{code, name, season, team, score,
  line: {ppg, rpg, apg}}]}}}`. Written if changed; files for codes with no eligible season are removed.
- `docs/data/twins/index.json`: constants (thresholds, prior weights, features, D) and the seasons covered.
- Built by `build_twins.py` (pure helpers in `twins.py`), pipeline Phase 2 after `build_big_moments.py`.

## Page

Careers page (`player.html`), a card after the existing lines: "Historical twins", a season picker
(defaults to the latest eligible season), 5 rows: twin name (career link), season label, team, score, and
the twin's PPG/RPG/APG; a one-line explainer. Hidden when the player has no eligible season.

## Docs

About page entry (what it compares, the score scale, thresholds, completed-seasons-only); CLAUDE.md data
file line; feature-ideas entry moved to Done after merge.

## Left to the builder

Card styling consistent with the other Careers cards; season-picker control (select or chips); exact
league-line formatting.
