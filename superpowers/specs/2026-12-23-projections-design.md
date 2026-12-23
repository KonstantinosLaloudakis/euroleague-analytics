# Player projections: design

Approved by the owner on 2026-12-23 (page, picks, merge when tests and reviews are clean).

## Why
The site shows what players did. Projections say what to expect, so a visitor can see who is surprising this season, who is
below par, and what the rest of the season (later: the next one) should look like. Visitors include LinkedIn readers, so every
number must be easy to read and honest about how often it is wrong.

## Goals
- A Projections page (`projections.html`, menu: Players, after Compare) and a card on each player's Careers page.
- Beat "same as last year" on past seasons, and show that test on the page, misses included.
- Every projection has a range that about 8 in 10 players who stay regulars land in.

## Not goals
- Newcomers without a EuroLeague season (no guess; they are listed as "no projection"). Other leagues' stats.
- Team projections, fantasy advice, contract advice. A projection for next season while this one is still being played (untested).
- Any use of projections in the Oracle or other ratings.

## Approaches considered
1. **New page plus Careers card (chosen).** A list to browse and share, and the player's own numbers where people look a player up.
2. Careers card only: quickest, but nothing to browse.
3. Extra columns on Player Stats: that page is already wide and is about what happened.

## Method (tested on 2012-13 to 2025-26, each season predicted from earlier ones only)
Stats: `impact` (single-season `rapm` of docs/data/impact/{S}.json), and per game `min`, `pts`, `reb`, `ast`, `pir`.

- A **regular season** = 10+ games and 10+ minutes a game. League average of a season and stat = plain mean over its regulars (for
  impact: weighted by total minutes).
- **Who gets a projection for season Y:** a regular season in Y-1, Y-2 or Y-3.
- **Form** m = weighted mean of (stat - league average of that season) over the seasons Y-1, Y-2, Y-3 the player had (regular or not),
  weights 5, 4, 3 times total minutes; `den` = the sum of weights / 1000; `mr` = m * den / (den + 8).
- **Age** on 1 October of Y; `dn` = min(age - 27.5, 0), `up` = max(age - 27.5, 0); unknown age = 27.5.
- Least squares with intercept on [m, mr, dn, up], target = stat - league average of Y, over all regulars of seasons before Y who
  qualify. Projection = fit + league average of the latest season before Y. Never below 0 except impact and PIR.
- **Range:** the size of the misses grows with the number itself, so scale = a + b * projection (least squares of the absolute
  out-of-sample misses on the projection, floor = a tenth of the mean miss); half-width = the 80% quantile of |miss| / scale, times
  the scale. Learned from out-of-sample misses of earlier seasons only. Lower end not below 0 except impact and PIR.
- **Rest of the season** (all but impact): (n * average so far + k * preseason projection) / (n + k), n = games played, with k per
  stat the whole number from 1 to 60 with the smallest squared error over completed seasons at cuts after 5, 10, 15, 20 and 25 of a player's
  games (8+ games left). Expect about min 5, pts 6, reb 8, ast 6, pir 8. Its range is built like the one above from those errors,
  which are measured with a k learned from earlier seasons only. Shown from 5 games,
  until the player's latest club has fewer than 8 fixtures left in the season's schedule (the range was only learned from cuts
  with 8+ games left, and holds too few players after that). Without a usable schedule nobody has one.
- Everything is refitted from completed seasons on each run (a few seconds, no randomness), so nothing is stored by hand.

Measured (squared-error improvement over "same as last year", per game): impact 14%, min 11%, pts 10%, reb 11%, ast 5% (11 of 14
seasons, the others all 14), pir 11%. Players back after one or two seasons away do as well. Limit: errors are only known for players
who were regulars in the projected season (about 6 in 10 of last season's regulars); a player who loses his role misses by more.

## What the page shows
State of the season decides the views. "Over" = the season has a champion (`clubs.open_season`).
- **While the current season is played:** one view, "This season". A line says next season's projections open after the final.
- **Once it is over:** tabs "Next season" (first) and "This season" (expected against what happened).
- **After the rollover, before the first game:** "Next season" is the current season; no other view.

Order of the page:
1. Intro, two sentences, link to `about.html#projections`.
2. Controls: stat (default PIR, in every view and state; Impact is last in the list), club, order. In the address (`?stat=pts&team=OLY&order=now&view=next`) for sharing.
3. **Beating expectations / Below expectations** (this season only): 8 players each by (now - expected) in the chosen stat, among
   those with 10+ games and 10+ minutes a game. For "Next season": **Expected to rise / decline** by (projection - last season). **Impact while the season is open** has no such lists, no difference and no
   order by difference (one sentence says why): the season's rating so far is pulled strongly towards average while few games
   are played, so good players would look "below" until late. Expected and Now stay. After the season it works like the others.
4. **All players:** player and club, age, expected with range, now, difference, rest of season with range (not for impact).
   First 25, then "Show all". Next season: age, last season, projection with range, change. Under the name, a short reason.
5. **How good are these?** Per stat: average miss (mean absolute error) of "same as last year" and of the projection, seasons won
   of 14, and share inside the range; the same for the rest of the season against the current average (10+ seasons);
   the share of right directions, overall and for the third with the largest predicted change; and the five largest misses (impact) of
   the last completed season, named.
6. **No projection:** the names of this season's players with 5+ games who have none, in one folded list.

Reasons, each stat its own (a reason taken from impact could contradict the change in points), at most two, the largest first, from the projection's own parts against the player's last season: age when `dn`/`up` moves
it by a set amount ("age 34", "still improving at 21"); an unusual last season ("last season was above the usual level" / "below"); "one season
to go on"; "back after a year away". No pronouns for players.

Careers card "Projection 2026-27": for each stat expected (range), now, rest of season; one sentence with the reasons of the impact projection (of PIR without one), saying so; link to the page.
Hidden for players without a projection.

## Settled after the design review (builder's calls)
- **Who is listed.** "This season": players with a projection and at least one game this season, under their latest club. "Next season":
  players with a regular season in the season just finished, under that season's club; the page says transfers are not known.
- **Careers card.** While the season is played: expected, now, rest of season. Once it is over: next season's projection with last season's
  numbers beside it. Never both.
- **A season that is over trains everything at once** (fit, k, ranges, the test, the misses), before the rollover too. "Done" seasons =
  the completed ones plus the current one once it has a champion.
- **"Last season" / "same as last year"** = the raw per-game numbers of the latest *regular* season within the three before. It is the
  baseline of the test, the "last season" column, the change and the directions.
- **Test:** target seasons from 2012-13, each fitted on all earlier target seasons (the first is 2008-09); ranges tested from 2015-16.
- **The page and About publish what the builder measures.** The formulas above rule. A builder result more than 2 points away
  from the improvements quoted here means a mistake to find first (assists least certain).

## Data
- `data_cache/birth_dates.json` (exists: `{code: {name, birthDate}}`, 1,649 players, no script writes it) gets a script,
  `fetch_birth_dates.py`: the league's per-season people list (one request a season). Default: current season, in Phase 1; `--all` once now
  (2,591 players). Only adds or corrects; a failure warns, keeps the file and exits 0. Committed by the refresh workflow.
- `docs/data/projections.json`, written by `build_projections.py` (Phase 2, after `build_greatest_teams.py`; numbers in
  `projections.py`). Rules as the other builders: rewritten only when bytes change; a completed season without box scores exits 1 with nothing
  written; trouble with the current season keeps the old file with a warning and exits 0; a missing impact file only leaves impact out
  for that season, with a warning.

## Left to the builder
Exact wording within these rules, the reason thresholds (tune so that most players with a change get one), table widths on phones.
