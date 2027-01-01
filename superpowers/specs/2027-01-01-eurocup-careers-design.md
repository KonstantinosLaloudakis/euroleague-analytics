# EuroCup on the Careers Page

Status: approved by the owner on 2027-01-01, including the three choices. Nothing is built.

## Why

A EuroLeague career often has holes that are not holes: the player was in the EuroCup that year. Sergey Monia has 243
EuroLeague games and eight seasons missing in between; for seven of them the player was registered in the EuroCup. Of the 884 players with missing
years, EuroCup fills at least one for 556. The Careers page should show those seasons, without touching a single
EuroLeague number.

## What the visitor sees

A card under the season table, on the page of a player who has played in both:

```
EuroCup
Europe's second competition. Not part of the career totals above or of any record on this site.

Season     Team                     GP   PPG  RPG  APG  SPG  BPG  TPG  PIR
2016-17    (club)                   ..   ..   ..   ..   ..   ..   ..   ..
2014-15    (club)                   ..   ..   ..   ..   ..   ..   ..   ..
EuroCup                             ..   ..   ..   ..   ..   ..   ..   ..

Called the ULEB Cup until 2007-08. Our data starts in 2002-03.
```

- Same columns as the season table. The tabs there (Scoring, Shooting, Rebounding, All Stats) switch both tables.
- Newest season first, this season marked as in the table above. No sorting by column: few players have more than a
  handful of rows.
- The club has the name it used that season (Triumph Lyubertsy, not Zenit, which has the same code today). Plain text:
  club pages have no EuroCup seasons and 103 of the 188 EuroCup clubs have no page at all.
- The ULEB Cup sentence appears only when the player has such a season.
- A shortcut "EuroCup" in the row under the hero, after "Seasons". Players without EuroCup games see no card and no
  shortcut.

## What does not change

- Career totals, averages, All-Time Records, Game Highs, Game Finder, percentiles, twins, projections, aging, milestones,
  honours: EuroLeague only. The SuproLeague and the 1990s count because they were the top competition; the EuroCup is
  the second.
- No page for the roughly 4,100 players who were only in the EuroCup, and no EuroCup seasons, clubs, records or games.
- The PIR trend chart, the game log, Compare and the saved image stay as they are.

## Approaches

1. **A table of its own (chosen).** One look tells which numbers count. Costs a second table on the page.
2. **Rows inside the season table, marked.** Shows the career in order, but the "Career" row would leave out rows printed
   right above it, and every reader of the season rows (records, chart, honours, image) would need an exception.
3. **A full second competition.** Seasons, clubs and records too: about twice the players, and a different site.

## Data

- Source: the league's own game stats, `v2/competitions/U/seasons/U{S}/games/{gc}/stats`, the same form as the EuroLeague's.
  100 sample games (4 a season, 2002-03 to 2026-27) had every total right.
- 4,999 games so far. At the sample's pace (100 games a minute, two at a time, a pause before each) about 50 minutes, once, by hand.
- Kept per season in `data_cache/eurocup/player_games_{S}.csv`, the columns of `player_games.COLUMNS`, with
  `data_cache/eurocup/clubs_{S}.json` for the clubs' names of that season. About 12 MB, in the repository like the
  EuroLeague's finished seasons. All players are kept, so somebody who reaches the EuroLeague next year has a history.
- A season row is made by `player_pages.box_season_row`, so averages and percentages follow the site's rules. Only games
  with playing time count. Games a club played before it was expelled (2021-22) count for its players, as in the EuroLeague.
- In the site: a key `eurocup` = `{seasons, career}` in `docs/data/careers/{code}.json`, written when that file is, and
  nowhere else. `player_career_stats.json`, from which the records are made, never sees it.

## Who is who

- EuroCup and EuroLeague share player codes: 1,988 of our 4,003 careers were registered in both.
- Players we know only from FIBA's seasons or the SuproLeague have our own `F…` code. 62 of them have the same name and
  birth date as a EuroCup player (an earlier count of 73 had 11 people twice), 17 more the same birth date and part of
  the name. A list in the repository joins the two codes: the 62, and of the 17 only those a second source, the clubs or
  another spelling of the same name confirm. The final review added ten with a second source (79 in all): six with a slip in the date, three of the 17 and one pair of league codes. Each is looked at once by hand; a doubtful one stays out.

## Every night

- A new step fetches this season's new EuroCup games and the recent ones again (the league corrects them), before the
  player pages are built. It writes only to `data_cache/eurocup/`, which the nightly job commits. The list of cached
  paths in the workflow stays as it is: changing it mid-season fetches the whole EuroLeague season again.
- If the step fails, last night's file is used and the EuroLeague part goes on. A failure never removes a player's table.
- If a finished season's file is missing, the builder keeps the EuroCup data already published and says so.

## Checks

- Every game: players' points equal the team's, minutes a multiple of a full game, the score equals the game list's.
  Games that fail are listed, not guessed.
- Before and after the build, every career file without its `eurocup` key, and `records.json`, the Finder and the player
  index, are the same byte for byte.
- No player has two EuroCup rows for one season; a player of two clubs has one row with both names.
- The card on a phone (360 px) and a desktop; a player with 11 seasons, one with one, one without any, one from the 1990s.

## Also to update

About (what the table is, where it comes from, that it does not count), `superpowers/reference/` (`sources.md`,
`players.md`, `frontend.md`, `season-rollover.md`), the idea list and the backlog.

## Left to the builder

File and function names beyond those above, the card's exact spacing, and how the two tables share the tabs.
