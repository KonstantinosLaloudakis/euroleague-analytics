# Is it real yet? and Season replay

Approved by Kostas on 2026-12-24 ("go with your picks and merge when clean"). Ideas 3 and 5 of the December idea list.

## Why

Fans and posts judge teams after a few weeks. We have 20 seasons, so we can show what such starts turned into, and how a
season unfolded. Inspired by GN Basketball Intelligence (when ratings settle, animated team map) and a Brazilian student
study of NBA starts; every number is computed from our data.

## Goals

- **Is it real yet?** (`docs/starts.html`, Season menu, nav text "Is It Real Yet?"): what teams with a similar start did next.
- **Season replay**: a card on every season page (`seasons.html?season=`), offence against defence, game by game.

Not goals: forecasts or odds (Title Race has them), home/away or last-five views, a Studies page.

## Approaches

1. Own page for the starts, card on Seasons for the replay. **Chosen**: the starts compare seasons and deserve a link of
   their own; the replay belongs to one season.
2. Both on Seasons: the starts would be buried. 3. One page for both: hides the replay from the season pages.

Numbers come from Python (one definition of the ratings), not from box scores in the browser. The map is plain SVG, not Plotly.

## Rules

- **Games**: phases RS and TS, without annulled games (`clubs.counted`), in order of date, then game code. Step n = a team's
  n-th game, never the round number.
- **Ratings**: `ortg`/`drtg` of `coach_pages.team_games(pg, team_totals.frame(...))`; "after n games" = mean of the first n
  games, as on the club pages. Not adjusted for opponents.
- **Sample of the starts**: finished seasons from 2016-17 on (before that, the teams were split into several first groups, so
  the teams of a season did not have the same opponents). The current season joins when it has a champion. Expelled clubs are not in it. 2019-20 (stopped) counts for later wins, not for playoffs.
- **Similar start**: same number of games n, wins within one. For later wins a team needs at least 8 games after its n-th.
- **Picker**: n from 3 to `last` = the largest n at which at least 80 team-seasons have 8 games left.
- **Shown for a start**: number of similar teams; mean win percentage of their remaining games and the range of the middle 8 in
  10 (10th to 90th percentile, linear); how many reached the playoffs (quarterfinals or further; the play-in is not enough),
  the Final Four and the title, always "k of m". Under 5 similar teams: no percentage and no range, only the list.
- **This season's table**: every team of the open season with 3+ games, by win percentage, then wins, then code; record after
  its first min(games, `last`) games. No open season: no table. An open season where no team has 3 games: a sentence.
- **How much lasts**: for n = 1..20 (8 games left for every team-season of the sample), the slope of the later value on the
  value so far: win percentage minus .500, and net rating. The range is the 10th to 90th percentile of 1,000 bootstrap draws
  of team-seasons, fixed seed 0. In words: "after 10 games, about 50% of a team's edge over .500 lasts".
- **Replay**: x = offence, y = defence with the better (lower) end on top. Axes are fixed for the season: they fit every
  position from game 5 on (every position in a season shorter than 5 games); earlier points outside sit at the edge. Before
  game 5 the logos are faded and a line says why. In a finished season a team with fewer than n games stays at its last
  position, faded (eliminated after the first group stage); in the open season it just stays. Opens on the last game;
  play from there starts at game 1. One followed club with a trail from game 5 on (from
  game 1 in a shorter season; before that no trail) and a sentence: the champion, else the best net rating.
  `prefers-reduced-motion`: jumps, no gliding.

## Files

`docs/data/starts/{S}.json`, every season with games: `{season, teams: [{t, w: "WLW…", o: [..], d: [..]}]}`; `o`/`d` = ratings after
each game, 1 decimal; teams by code. `docs/data/starts/index.json`:
`{first, last, min_left, min_similar, stopped, seasons, teams: [{s, t, r, f}], now: {season, teams: [{t, r}]} | null,
curve: [{n, rec: [share, lo, hi], net: [share, lo, hi]}]}`, `r` = results as "WLW…", `f` = `finish` (`clubs.season_rows`), shares with
3 decimals. Rewritten only when bytes change. Failure rules as `build_greatest_teams.py`.

## Words

"Similar starts", "then won 53% of the rest", never "chance", "probability" or "will". The page says that these are past teams, not a
forecast, and links to Title Race. About gets a section; so do CLAUDE.md and the ideas list.
