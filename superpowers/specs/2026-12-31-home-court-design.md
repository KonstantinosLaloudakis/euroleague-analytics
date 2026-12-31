# Home Court

Status: approved by the owner on 2026-12-31, including the three choices; published the same day.

## Why
Everybody says that a loud arena wins games. The site has every result since 1991-92 and can now have the crowds, but it has no page on what playing at home is worth, and it shows no attendance at all.

**Success:** a visitor learns in two minutes that home is worth about four points, that this has hardly moved in 25 years, and that neither bigger crowds nor particular arenas show an effect that can be told from luck. Somebody looking for a crowd figure finds it.

**Not goals:** a ranking of the best home teams (it would be luck), saying why the home edge exists, naming referees, changing the home advantage in our forecasts (Elo, Oracle, win probability).

## Approaches
1. **Guided story, then attendance lists** (recommended). Findings with one chart each, like How the Game Changed and How Players Age. The strongest findings are surprises, and a story can say how sure each one is.
2. A home and away table for every club, sortable. What people would look for first, but it puts luck in order and calls it strength.
3. Home and crowd figures added to Clubs and Seasons. Least work, but the league's story has no place there. Worth doing later with the same file.

## What the check found
**The data.** 8,400 games outside the Final Four since 1991-92, with arena and crowd from the league's games list (since 2000-01) and FIBA's (before, and the SuproLeague). Scores and home clubs agree with our box scores in all 6,796 league games, once Ulker's old code is translated.

| Crowds | |
|---|---|
| Known | 7,639 of 8,400 games. Every season except the ones below has at least 91% |
| Mostly missing | 2004-05 (36 of 225) and 2005-06 (7 of 227) |
| 2020-21 | 77 of 324 games report a crowd, 1,944 on average; the others are taken as closed doors |
| A crowd of 0 | Unknown, or closed doors. The league does not say which |
| Precision | Until about 2009 more than half of the figures end in 00, so they are estimates. Some are above the arena's listed capacity (listed capacities differ by season) |

**What home is worth.** Group stages and regular seasons only, where everybody plays everybody home and away. Without the games played abroad.

| Seasons | Games | Home wins, % | Points a game |
|---|---|---|---|
| 1991-92 to 1999-2000 | 1,281 | 65.7 ±2.6 | 5.1 ±0.7 |
| 2000-01 to 2025-26, without 2020-21 | 5,757 | 63.0 ±1.3 | 3.9 ±0.3 |
| 2020-21, mostly without crowds | 306 | 55.2 ±5.6 | 2.9 ±1.5 |
| 2026-27 so far | 173 | 54.3 ±7.4 | 2.6 ±1.9 |

- The 1990s were worth 1.2 ±0.8 points more. Since then there is no trend (-0.1 points in ten years).
- The differences between single seasons are no larger than luck gives (2020-21 left out: chi-square 23 with 34 degrees of freedom).
- This season is low in wins, but in points it is within luck of recent seasons (-1.2 ±2.0).

**Where the points come from** (since 2000-01, without 2020-21): of the 3.9 points, 1.9 ±0.3 are twos, 1.0 ±0.3 threes and 1.1 ±0.2 free throws. Home teams lose the ball 0.9 times less, are called for 0.6 fewer fouls and shoot 53.5% on twos against 51.8%. Every quarter adds to it: 1.2, 1.0, 1.0 and 0.7 points.

**Do crowds matter?** The model gives every club a strength in every season and every season a home edge, all at once.
- **2020-21:** 8 ±6 percentage points fewer home wins than in 2016-17 to 2019-20 and 2022-23 to 2025-26, but only 0.8 ±1.6 points a game. Home was still worth 2.9 points without a crowd.
- **The same club with a bigger or smaller crowd than usual:** no difference. A crowd twice the usual: -0.6 ±1.4 points. Below 70% of the usual: +0.1 ±1.3. Above 130%: -1.0 ±1.3.
- **It looks like the opposite.** Home teams win 69% in front of small crowds and 47% in front of their biggest, because the best visitors fill the arena. The page shows this and explains it.
- **Clubs with bigger crowds** do not have a bigger edge: +0.11 ±0.15 points per 1,000 spectators.
- The gap in fouls was small in 2020-21 (0.2 against 0.8), but it was as small in 2021-22, with crowds back. So the page does not say that referees follow the crowd.
- So: **we find no sign that size matters.** An effect of about a point can still hide in the range; the page says so. It also says that a head count does not measure noise.

**Home games far from home.** 137 games, 10 clubs, in another country: Partizan, Cibona and Split in Spain in 1991-92 (Partizan became champion), Crvena zvezda and Buducnost in 1999-2000, Maccabi in 2003 and since 2023, Hapoel in Bulgaria, Dubai in Bosnia, single games of others. They won 82 (60%). The edge was the same as at home: -0.2 ±2.4 points. The range is wide.

**Fortresses.** 29 clubs with 80 home games or more. The edge above the league's in the same seasons runs from -2.3 (Pau) to +3.0 (Treviso), and two are beyond their range (Baskonia +2.4 ±1.7, CSKA Moscow -2.0 ±1.8; luck alone gives two or more among 29 about four times in ten). A club's edge in odd and in even seasons is unrelated (correlation 0.06). Two corrections to what the owner was told before: Cibona does not stand out, and neither does any other club for certain.

**Crowds have doubled.** 4,700 on average in 1991-92, 3,900 in 2000-01, 8,600 in 2019-20, 10,400 in 2023-24, 9,500 in 2025-26. The largest: 22,567, Partizan against Panathinaikos on 5 March 2009.

**My first model was wrong** and is not used: it rated a club from the same home games it then judged, which pulled clubs that played every home game abroad halfway to the average. The build uses the joint model, and a test pins this case.

## The page
`home-court.html`, last in the Teams menu (my call). Links from Seasons, Clubs and How the Game Changed.

**Top:** one sentence, then four numbers: home wins, points a game, average crowd in the last finished season, largest crowd.

1. **Home is worth about four points.** Points a game by season with luck ranges, the 1990s and later averages as lines; home wins in the tooltip and the table.
2. **Where the points come from.** Twos, threes and free throws as one bar; the four quarters beside it.
3. **A year without crowds.** 2020-21 against the seasons around it: wins and points, each with its range.
4. **Bigger crowds, no bigger edge.** Two charts with the same five groups of crowds: home wins as they are, then the edge after allowing for the opponent.
5. **Home games far from home.** The 137 games by club and season, with arena city and record.
6. **There are no fortresses we can prove.** Every club with 80 home games, its edge and its luck range, in alphabetical order, so that it is no ranking.
7. **Attendance.** Average crowd by season; this season's clubs by average crowd (last season's until every club has 3 home games); the 10 largest crowds, once per club, with links to the season and the game's replay where there is one.
8. **Table of all seasons,** newest first: games, home wins, points a game with range, average crowd, share of games with a known crowd. The SuproLeague has its own row, as elsewhere.

**Rules for the text**, as on How Players Age: numbers come from the data; every finding has a condition and a neutral sentence for when it stops holding; findings use finished seasons; the season being played is an open dot, "so far". "No sign of" and never "crowds do not matter". Moves abroad are told without politics: the club "could not play at home". Crowds are "reported by the clubs and the league".

## Numbers
- **Home edge:** regular season and Top 16 or second group stage. No playoffs (the better team has more home games), Final Four, or forfeited games (two). Games abroad only in part 5.
- **The model:** margin = strength of the home club that season - strength of the visitor + the season's home edge + the effect in question, least squares, all games together. Range: 95%.
- **Crowds in averages:** games with a crowd above 0, all phases but the Final Four, games abroad included. A season with fewer than half known shows "not known"; 2020-21 shows its figure with a note.
- **Games abroad:** a list kept by hand (club, season, arena), because the league's neutral-venue mark is almost never set. A new arena of a club that is in no list prints a warning in the nightly update and changes nothing. Six arena slips in the league's data are known and ignored: Avellino in Le Mans in 2008, CSKA in Istanbul twice in 2003 ([CSKA's own page](https://cskabasket.com/en/game/80/) says Moscow for one of them), Roma in Ljubljana in 2003, Panathinaikos and Malaga swapped in 2005-06. Maccabi's move to Thessaloniki in 2003 is [confirmed by the club](https://maccabi.co.il/a-home-blowout-in-thessalonkii/), the three clubs in Spain by [several sources](https://en.wikipedia.org/wiki/Polideportivo_Fernando_Mart%C3%ADn). For Vienna, Budapest and Sarajevo in 1999 I found only FIBA's own data; the builder looks for a second source for these and for Maccabi's game in Treviso, and the page names FIBA or the league as the source where there is none.

## Parts
- `fetch_game_info.py`: the league's games list, one request a night for the current season, into `data_cache/game_info_{S}.csv` (game, arena, capacity, crowd, points by quarter: part 2 needs them). Finished seasons are stored once, from the lists already saved; FIBA's go into its own two folders (`crowds.csv`), so FIBA's data stays removable. A failed request keeps the old file and never stops the update.
- `home_court.py`: pure functions for season rows, the model, crowd groups, clubs, lists and findings.
- `build_home_court.py`: writes `docs/data/home_court.json`; in `refresh_all.py` after the box scores. Results, scores and home clubs come from the box scores, joined by game. Failure rules as in `build_aging.py`. Without FIBA's folders it starts in 2000-01.
- The page, its script and a core script without DOM. No sideways scroll on a phone. About and `superpowers/reference/teams.md`, `sources.md` and `season-rollover.md` get their sections.
- The CI cache paths do not change (the new files are committed, not cached).

## Tests
- A made-up league with a known home edge and one club abroad all season gives both back; a crowd effect put in is found, and none is found when there is none.
- Two forfeits, a crowd of 0, a season without crowds, Ulker's code, an unknown arena.
- Real files: every season has a row; the figures above come out again; figures on About equal the data; no other page's figures change.
- Each finding: condition true, false, and with an empty current season.

## Left to the builder
Chart sizes, colours from the site's palette, exact wording within the rules.

## Changed while building
- New wording, so that it reads plainly: the lede, `worth`, the note of `sources`, `crowds`, `abroad`, `clubs` and the captions of the ± ranges. The range is "how far luck could have moved the figure", never "the range that luck alone gives".
- Shares of games won are whole numbers everywhere (a second decimal place would be rounded twice).
- The nightly update warns about every arena new to a club, checked ones being listed in `home_court.AT_HOME`: the planned rule missed most real moves.
- A finished season without its games list stops the build of this file with exit 1. The current season, once it has a champion, keeps the old file with a warning (exit 0): exit 1 would drop that night's update of the whole site.
- The `clubs` sentence names the clubs beyond luck, up to three, with the side each is on, so that nobody hunts for them in the list.
- Each club is compared with the league of its own seasons: the mean effect of all home games of a season, a club that is not listed counting as 0, the seasons weighted by the club's home games. Before, the figures stood against the clubs that are not listed. Now Baskonia and CSKA Moscow are beyond their range. Since 2000-01 alone, Cibona and CSKA are further out than luck usually gives, but in the 1990s Cibona's edge was smaller than the average, so there is still no fortress to name.
- The 2020-21 sentence says what each fall carries: the fall in wins is more than luck explains, the fall in points is not.
- Clubs abroad "mostly" could not play at home: for some games of the 1990s the reason is not documented.
- A games list that lags behind the box scores is a warning for the season being played, keeps the old file for the season just finished, and stops the build for an older one, like a missing list.
