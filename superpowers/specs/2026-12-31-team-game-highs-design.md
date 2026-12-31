# Best team games: club pages and Game Highs

Approved 2026-12-31, with merge and push to the live site once tests and the final review are clean. The Home / Away
choice was asked for after the approval.

## Why

"How many are the most assists a team gave in a game, the most points, the most threes?" The data is in the Game Finder's
team files, but no page shows it: club records have only points among team figures, and Game Highs lists players only.

## Goals

**Club page, Club records card.** A new part "Best team games" under the two lists: Points, Rebounds, Assists,
Three-pointers, Steals, Blocks, PIR. Each row has the value, the game (opponent, date, overtimes, Replay link as in the
rest of the card) and a link "All games" to the Game Finder for that club, sorted by that stat.
- "Most points" moves there from the Team list, so that it is not shown twice.
- On a tie the earliest game is shown, as in the rest of the card, with "and 1 more" (the number of other games).
- A stat the club has no figure for is left out.

**All-Time Records, Game Highs tab.** A Players / Teams switch above the cards, Players first. Teams has the same seven
cards with the top 25 team games: team (link to its season page), season, stage, opponent, result, overtimes, Replay link,
the small stat line. Each card links to the full list in the Game Finder.

**Both** have All / Home / Away. It is carried into the Game Finder links. Final Four games count only under All (neutral
ground, `FinderCore.isNeutral`); otherwise the home team is the one the league lists. The pages say so when Home or Away
is chosen.

**Overtime** is marked with its length: "OT", "2 OT", "3 OT".

**Limits the pages state:** blocks and PIR start in 2000-01 (the SuproLeague has no PIR). Team rebounds before 2000-01 and
in the SuproLeague add up the players' figures, so they are slightly low.

## Not goals

Home / Away for player highs, fewest-of lists, new URL parameters on `records.html`, new fetching.

## Approaches

1. **Picked: lists worked out in the refresh from the Game Finder's team files** (`docs/data/finder/teams/{S}.json`).
   The numbers are the Finder's by construction, a page loads one small file.
2. In the browser from those files: always the same numbers too, but 36 files (1.5 MB) for each visit.
3. Links to the Finder only: nothing to build, but no page shows a record.

## Left to the builder

Styling within the site's existing patterns (the Finder's switch, the card's list), test layout.
