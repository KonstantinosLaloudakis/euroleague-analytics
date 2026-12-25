# How Possessions Start

Approved by the owner on 2026-12-25 ("go with your picks and merge when clean"). Idea 1 of the owner's list of nine; inspired by GN Basketball
Intelligence's timing of possessions. Only the question is taken from there, no design and no numbers.

## The question

What is a steal, a rebound or a timeout worth? Where does a team's margin come from? Do long rebounds start fast breaks?

What the probe over all 5,228 games found (2026-12-25; the build recomputes everything):

- Points of possessions add up to the final score in every game.
- Points per possession as built, all seasons / 2025-26: steal 1.27 / 1.35, other turnover 1.09 / 1.14, defensive rebound 1.13 / 1.19, opponent's score
  1.09 / 1.14, own timeout 1.07 / 1.10. Median seconds to the first shot since 2011-12: 6, 17, 13, 19, 19. (The probe had 1.22 for a steal and 1.14 for other
  turnovers: it gave a turnover the steal of the next one, and so found more steal starts than there are steals. In 2013-14 3,056 steals are recorded: 3,291 starts then, 2,980 now.)
- After a missed three 27% of first shots come within 8 s, after a miss from mid-range 33%, after a miss at the rim 40%; points are 1.13 to 1.14 after each.
- A team's points after one kind of start, less its own average, hardly repeat from half a season to the other (r 0.11 or less). How often it gets each
  start does (r 0.47 to 0.74).

## One definition

`possessions.game_possessions` stays the only place that cuts a game into possessions. Each possession also gets:

- `start`: `steal` (turnover of the other team with a steal), `turnover` (without one), `rebound` (defensive rebound, also of a missed free throw),
  `score` (the other team's basket or last free throw), `other` (start of a period, or the play-by-play does not show it).
- `began`: the row of the event that started it (the steal, turnover, rebound, basket or free throw), None for `other`.
- `missed`: for `rebound`, the row of the missed shot or free throw, None when not found.
- `first_shot`: the row of the possession's first field-goal attempt, or None.
- `second`: points after the team's first offensive rebound in the possession, None without one. The team's "rebound" row between two free throws
  of one trip is no offensive rebound.

`team`, `pts`, `ato`, `kind`, `row` keep their meaning and values: the Timeouts files must not change by a byte. `shot_timing.game_situations` takes
how and when the possession started from there instead of its own bookkeeping. The two agreed on 99.3% (2013-14) and 99.5% (2025-26) of shots; for each kind of
disagreement decide from the play-by-play rows which is right, and put that into the one definition. `docs/data/shots/clock.json` is rebuilt
(`build_shot_quality.py --clock`) and moves very slightly; the numbers quoted in `about.html#shot-clock` are checked.

A possession after its own team's timeout (`ato`) is a `timeout` start on this page, whatever came before it, as on the Timeouts page.

## What counts

- **Worth** (points, seconds, shot value, how often; league and team): `possessions.counted_possessions` (no garbage time, not the last 24 s of a period, not the
  last 2 minutes of the 4th quarter, no overtime), as on the Timeouts page. Its after-timeout number here must equal the Timeouts page's.
- **Margin** (points for and against by start): every possession, so that a team's parts add up to its real point difference.
- All games of a season, playoffs included. Annulled games (`clubs.VOID`) are left out everywhere on this page.
- An offensive rebound continues the possession. Second chances get a line of their own.
- Seconds: from `began` to the first shot, whole seconds of game clock; median. Not for games with minute-only clocks (2007-08 to 2010-11 and a few
  later games), and not for `other`. A negative time (corrected clock) is left out.
- Shot value: mean xPTS of the possession's first shot (`build_shot_quality.season_xpts` with the constants stored in `docs/data/shots/index.json`), over
  possessions whose first shot is in the shot file.
- Misses: rebound starts by where the missed shot was taken (`rim`, `mid`, `three` from the shot file's zone; `ft`). `quick` = share of timed first shots
  taken within 8 s (`shot_timing.BREAK_S`) of the rebound.

## Data: `docs/data/possession_starts/`

`STARTS = ['steal', 'turnover', 'rebound', 'score', 'timeout', 'other']`

`{S}.json`: `season`, `games`, `timed` (false when the season has no real clocks: seconds and `quick` null),
`league` `{start: {n, pts, sec, x}}` (`n` possessions, `pts` points in all, `sec` median, `x` mean shot value, 3 decimals),
`second` `{n, pts}`, `misses` `{zone: {n, pts, quick, timed}}` (`timed` = rebound starts with a timed first shot, `quick` = the share of them within 8 s, six decimals), and `teams`
`{CODE: {g, off: {start: [n, pts]}, def: {start: [n, pts]}, margin: {start: [for, against]}}}`; `def` = the opponents' possessions; `g` = the games in `margin`.

`index.json`: `starts`, `season` (latest with a file), `open` (`season` is still being played), `seasons` newest last
`[{s, league: {start: [n, pts]}, misses: {zone: [n, pts, quick, timed]}}]` (`quick` = how many of the `timed` first shots came within 8 s, null when the season has no clocks), `all` (`league` as in a season file, `second`, `misses`, `games`, over all files; medians over
the timed seasons), `stability` `{often: {start: r}, worth: {start: r}}` (first and second half of each finished team-season's games: share of possessions with that start, and points per
possession after it less the team's average; team-seasons with 20 possessions of that start in each half) and `gap` (counted against estimated possessions: mean of
all possessions of a game over the formula's, finished seasons, from the official team totals).

`all.league.sec`, `stability` and `gap` need every season's possessions, so only `--all` computes them, from finished seasons; the default run keeps them from the index on disk and
rebuilds the current season's file, its row in `seasons` and the sums, `all.misses.quick` among them. `all` therefore says how far its fixed numbers reach: `all.through` = the last finished season in them.

`build_possession_starts.py` (Phase 2, right after `build_timeouts.py`, so after `build_shot_quality.py`) with numbers in `possession_starts.py` (pure). Default: current season and index; `--all`
every season, under a minute. Files are rewritten only when their bytes change. No play-by-play for the current season, or none of its games usable: message, old files kept, exit 0. A completed
season without play-by-play under `--all`: exit 1, nothing written. No shot file or no shot constants: `x` and the zones of misses are null / left out, with a warning. A game whose
possessions do not add up to its final score is named in the log and left out of `margin` only.

## The page: `possession-starts.html`

"How Possessions Start", Teams menu, right after Pace; a link on the Pace page and one on Timeouts' after-timeout card. Shared look of the `cl-` pages (`club-ui.css`), SVG, no Plotly.

1. **What a start is worth**: season picker (all seasons, or one; opens on the latest). Table: start, how often, points per possession, seconds to the first shot, shot value of the first shot, possessions.
   One sentence above it with the largest gap. A line under it for second chances and one for `other`.
2. **Through the years**: points per possession after each start since 2007-08, one line each, season title on hover; legend with the same colours as the table's marks.
3. **Where the margin comes from**: the chosen season's teams, best margin first: points a game for minus against per start, and the total. `other` included, so rows add up. One sentence
   for the top team. A note: a good defence shows up here too, because the misses it forces and rebounds start its own possessions. For "all seasons" the card shows the latest season and says so.
4. **One team** (team picker; opens on the top team): for the chosen season, per start: how often and points per possession, for the team and for its opponents, with the
   number of possessions and the league's value beside them. Under 20 possessions the rate is a dash.
5. **Do long rebounds start fast breaks?**: rim, mid-range, three: share of first shots within 8 s, points per possession, possessions; all seasons with real clocks. The answer in one sentence, made from the numbers.
6. Notes: what counts, that teams differ in how often and not in how well, link to About.

Address: `?season=2025&team=OLY` (starting year; `season=all`); wrong values fall back to the defaults. A team that did not play the chosen season falls back to the top team.

## Words

- "Starts with a steal", "after a defensive rebound", "after the opponent scores", "after its own timeout". "Points per possession".
- No ranking of teams by points after a start, no "best after steals", and no claim that a kind of start causes the points (a steal often comes with an open floor; a
  timeout is called at bad moments).
- "The play-by-play counts" against "the Pace page estimates": the two differ a little, and About says by how much.

## About, CLAUDE.md

About `#possession-starts`: definitions, what counts, numbers of all seasons and of the latest finished one, the misses, what repeats, the gap to the formula, credit to GN Basketball
Intelligence for the question. A test compares every quoted figure with the data and skips the ones of the "latest finished season" kind once a later season is finished, as for Local Players.
CLAUDE.md: pipeline list, page list, Key Data Files, the rollover steps (`--all` after the final; About figures) and the list of what to rebuild after a win-probability refit.

## Left out

Players; lineups; a start's effect on the opponent's next possession; adjusting for opponents; forecasts.
