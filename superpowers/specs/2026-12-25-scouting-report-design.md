# Scouting Report: design

Status: approved by the owner on 2026-12-25. The owner chose the approach (a page for any player and club) and agreed to
"no fit score", "no rumours" and "current clubs only" on 2026-12-25.

## Why

Jordan Loyd was reported to be close to joining Olympiacos, and the owner asked for "something like a scouting report: what will he bring?". A one-off
report was written by hand. This page gives the measurable part of it for any player and any club, ready to link when the next move is discussed.
Readers are fans who follow a link, often on a phone.

**Goals:** how a player plays, where his role would sit in a club, what of it usually lasts after a move, and what happened to players who moved before.

**Not goals:** a fit score, a grade or "good signing"; rumours, contracts or fees; a prediction for this player at this club; past seasons' pairings;
players outside the EuroLeague; the hand-written reports.

**It fails if** it reads as news that a move is happening, as a verdict, or as more certain than the numbers are.

## Approaches

1. **A page for any player and club. Chosen by the owner.** Linkable and always ready; its text is plainer than a written report.
2. A "fit" card on Careers: smallest, but little room and hard to share.
3. A library of written reports: reads best, but each is work and goes out of date.

## What was tested first (2026-12-25)

Consecutive seasons of the same player since 2007-08, 12+ games and 240+ minutes in both, one club in each: 439 pairs with a change of club, 944 without.

| | r, changed club | r, stayed |
|---|---|---|
| Threes, share of shots | 0.91 | 0.95 |
| Rebounds per 36 | 0.90 | 0.91 |
| Assists per 36 | 0.87 | 0.91 |
| Baskets assisted, share | 0.79 | 0.89 |
| Share of team's plays used | 0.64 | 0.83 |
| Points per 36 | 0.59 | 0.75 |
| Minutes a game | 0.38 | 0.69 |
| Three-point % (50+ tries) | 0.20 | 0.28 |

Part of the high values is that centres stay centres, so the page shows ranges, not r.

Points a game after a move, median change (20+ minutes before): moved during a season -4.1 (17 players, all scored less), stayed -0.4 (first half of
the season against the second); moved between seasons -2.2 (463), stayed -0.6 (850). Players under 15 minutes gained after moves of both kinds.

**Left out after the test on Loyd:** a club's attack with and without a certain player. It was telling in the written report, but it rests on about 200 minutes
and needs a caveat written for each case. The page links to On/Off instead.

## Page

`docs/scouting.html`, Players menu, nav text "Scouting Report". Address `?player=009754&team=OLY`; the address follows the choices, wrong values are ignored.

```
Scouting report      Player [ search ]   Club [ v ]
"A what-if for any player and club, not transfer news."
Loyd, 33, Anadolu Efes        10.9 pts  26 min  19 games
1 How he plays        shot map with season switch | share of baskets assisted, by season
2 Where he'd fit      role map: club's players named, him marked, the league pale
3 Beside the club     six club numbers, weakest place first, with his own
4 What usually lasts  eight numbers: now, and where 8 in 10 movers' numbers landed
5 After such moves    during a season / between seasons, movers beside stayers
Notes
```

- **Without a player** the page opens on the role map with every listed player; a click or tap picks one. No default pairing, because a default would read as a rumour.
  With a player and no club: parts 1, 4 and 5 and the role map without names (the view a Careers link opens). The club menu leaves out his own club.
- **1 How he plays.** Half court, made filled and missed open, any of his seasons with shot data. Bars of the assisted share by season, with that season's league share.
  Seasons with fewer than 20 baskets are shown as "too few".
- **2 Where he'd fit.** Across: share of baskets assisted. Up: share of the team's plays he uses while on court. One sentence by rule: the two club players whose role is nearest to his
  (distance on both axes and on the share of threes, each divided by the league's standard deviation; without the threes a shooting guard came out beside a centre). Nothing about whether that is good.
- **3 Beside the club.** Threes (share of shots), effective field goal %, turnovers, offensive rebounds, defensive rebounds, free throws: the club's value and place as on its club page. For the
  player: threes, effective field goal % and free throws have the same definition for a player and a club, so his value stands beside the club's. Turnovers and rebounds don't (a player's rebound rate is
  about a fifth of a club's), so there only his place is shown: "more than 8 in 10 listed players", from his rate while on court (turnovers: per play used). No sentence says he would change
  the club's number.
- **4 What usually lasts.** For each of the eight numbers in the test, the 8-in-10 range one season after changing clubs: a straight-line fit on the movers, with the 10th and
  90th percentile of its misses. For assists and rebounds per 36 the misses are first divided by the square root of the fitted value (floored at 0.1) and multiplied back when a range is drawn, so the
  range is wider for a higher number: with one width only 54% of the top quarter of passers landed inside "8 in 10". The other six keep one width (their coverage by quarter does not improve). It starts from his latest season, this one or the last, that reaches the bar the fit was built on (12 games, 240 minutes, 40 baskets), and names that season; the
  three-point % row also needs 50 tries. Without such a season the numbers stand without ranges and the page says what is missing. Ordered as in the table. Heading: how he plays lasts better than how much he plays and how well he shoots.
- **5 After such moves.** Players in his minutes group (under 20, 20 or more): number of players, median and 8-in-10 range of the change in minutes and points, movers beside stayers. Both kinds of
  move are always shown, since the page does not know when he would move. Under 30 cases the text says "few cases".
- **Notes** say: domestic leagues are not included; a player who left the EuroLeague is not in parts 4 and 5; assists that can't be matched to a basket make the assisted share slightly low;
  who a player defends is not in public data. Links to his Careers page, the club's page, On/Off, Projections and Transfers.

## Rules

- **Listed players:** 150+ minutes and 20+ baskets in the latest season with games (202 players after round 19, about 250 with the next rule). Until a player reaches that, his numbers of the season before are used if they
  reach it, marked "2025-26 numbers". His club is always the club of his latest game this season. Not yet played this season = not listed.
- **Clubs:** those with a game this season. Between seasons the page stays on the finished one and says so.
- **Assisted basket:** a teammate's assist follows the basket in the play order, before another basket and within three rows; or, where none does, it is the row just before, by another player and not
  already counted (the feed often wrote it first until 2015-16). Each assist counts once. So 90-96% of the assists find a basket in every season; the early seasons' lower shares are real, fewer assists were given then. `LAYUPMD` and `DUNK` count as baskets. File order, never NUMBEROFPLAY.
- **Plays used:** (field goal attempts + 0.44 x free throw attempts + turnovers) over the same sum of his team while he played, estimated from minutes.
- **Two clubs in a season:** numbers cover both; for parts 4 and 5 such a season is only used for moves during a season.
- **Move during a season:** two clubs, all games for the first before all for the second, 8+ games for each. Stayers: 18+ games for one club, first half against second.
- **Move between seasons:** 8+ games in both, one club in each. Part 4 needs 12+ games, 240+ minutes and 40+ baskets in both.
- Completed seasons only for parts 4 and 5; recomputed on every run, never typed in.
- **Check of the ranges:** each season from 2012-13 on, ranges from earlier seasons only, by the same width rule; the share of movers inside is published in About. If a number's share is outside 70-90%,
  its row is left out. Each row in `index.json` also carries `scaled` (only on the two scaled rows), `checked` (the movers the share is measured on), `quarters` (the share inside in each quarter of
  those by the number before the move, low to high), `r` (the correlation of the number with itself a season later, movers and stayers) and `stayed` (pairs of stayers).

## Files

- `data_cache/roles_{S}.json`: `{code: [baskets matched to an assist, baskets]}`, one per season. Reading 20 seasons of play-by-play is too slow for
  every run, so past seasons are committed; the default run rewrites the current season, `--all` (local) every one. Added to the refresh workflow's `git add`.
- `docs/data/scouting/index.json`: season, listed players (code, name, club, age, season of the numbers, the numbers for parts 2 to 4), clubs (six values and places), league standard deviations,
  the fits for part 4 with their check, the groups for part 5.
- `docs/data/scouting/{code}.json`: per listed player his seasons (club, games, minutes, assisted share, league share) and shots `[x, y, made]`. Loaded when he is picked. Files of
  players no longer listed are removed.
- Written by `build_scouting.py` (Phase 2, after `build_transfers.py`), rules in `scouting.py`. Failure rules and "only when bytes change" as `build_projections.py`.
- Page: `scouting.html`, `scouting.js`, `scouting-core.js` (no DOM, unit-tested), sharing the site's name, logo, club-link and player-link scripts.

## Also

- A link "What would he bring to another club?" on the Careers page of listed players.
- About entry (method, tested table, range check), nav, search, CLAUDE.md, `feature-ideas.md`.
- Annual rollover: after the final, `build_scouting.py --all`, commit `roles_{prev}.json`, update the figures in About.

## Words

"Would", never "will". Never fit, need, upgrade, good or bad signing. "Assisted", not "can't create". Sample sizes stand beside the numbers.

## Done when

- Loyd with Olympiacos gives the written report's numbers as of round 19: 68% assisted (20% in 2021-22), 61% threes, 17 mid-season movers with 20+ minutes, all scoring less.
- Ten random pairings read correctly on a phone (375 px) and desktop, light and dark; also a centre, a player with two clubs this season and one with last season's numbers.
- Python and JS tests pass; the nightly run adds under 30 seconds.

## Settled after the builder check (the author's calls)

Places instead of values for turnovers and rebounds in part 3; no range in part 4 below the fit's bar; part 5 also without a club.

## Left to the builder

Chart drawing, colours within the site's style, layout on phones, wording of notes within the rules above, key names in the files.
