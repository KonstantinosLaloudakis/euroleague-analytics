# The SuproLeague season, 2000-01

Status: approved by the owner on 2026-12-29, including the calls marked "my calls". Nothing is built.

## Why

In 2000-01 Europe's top clubs were split between two competitions, and the site has only one of them. Maccabi, Panathinaikos, CSKA, Efes and Partizan have no 2000-01 season, and Bodiroga's 427 points of that year are missing. FIBA's site has the other half, player by player.

Success: a reader who opens Maccabi, Bodiroga or 2000-01 finds both competitions, always knows which one he is looking at, and no page mixes them up.

It is also the trial for a later project, 1991-92 to 1999-2000 from the same source.

## Decided by the owner (2026-12-29)

1. **SuproLeague games count** in career totals, records and club titles, with a mark. Our totals can therefore be higher than official ones that start with the 2000-01 EuroLeague.
2. **Two entries** on Seasons and Playoff Series: "2000-01 EuroLeague" and "2000-01 SuproLeague", each with its own table, playoffs, leaders and champion, linked to each other.
3. **FIBA's data is used without asking.** The owner knows that FIBA's terms ask for permission. So: a visible credit, the data in files of its own, and a site that still builds without them.

## Approaches considered

| Approach | For | Against |
|---|---|---|
| **Same season, second competition (chosen)** | Careers, Records and the Finder need little: the games belong to 2000-01. A club played in only one of the two, so the club tells the competition. | Team pages that assume one champion a season must work per competition. |
| A season number of its own | Team rules stay as they are | A false year in every sort, age, span and "next season" on the site |
| One separate SuproLeague page | Cheapest | Careers and clubs stay incomplete, against decision 1 |

## What the data has

All 213 games and the logs of all 262 players were read on 2026-12-29.

- **Format:** 20 clubs in two groups of 10, 18 rounds each; best of 3 (round of 16, quarterfinals); Final Four in Paris with a third-place game. Maccabi beat Panathinaikos 81-67 in the final. No forfeits.
- **Source:** the players' game logs. Only about one game page in nine has a box score.
- **Points equal the final score in 413 of 426 team-games.** The other 13 are all Siena's: the log of Ron Rowan (16 games) is empty.
- **Minutes** are whole minutes, and wrong in three games (3243 ALBA–Wroclaw, 3252 Split–Ulker, 3392 Panathinaikos–Krka). Points are right there.
- **Not there:** PIR (no fouls drawn or blocks against), plus-minus, starters, coaches, and rebounds and turnovers credited to a team only.
- **Personal fouls are 0 for a whole team in 16 team-games:** missing, not zero.
- **Players:** 152 are on the site already, 10 of them with another birth date there (Fotsis, Besok, Pachulia and others). 109 are new. (Corrected after the final review: FIBA 125890, Arthur Long, is our `BTZ`, not a new player.) One played in both competitions: Haris Brkic, 4 games for Buducnost in the EuroLeague, then 1 for Partizan.
- **Clubs:** 15 are on the site. New: Split, Iraklis, Bayer Leverkusen, Maccabi Raanana and Plannja Lulea.

**Effect on the records is small.** The top 25 of career points does not change; Turkcan and Gonlum move up two places in rebounds. Single games: Papadopoulos and Besok with 21 rebounds, Miglinieks with 15 assists and a few others join the Game Highs lists; no record falls. The gain is in careers, clubs and the season itself.

## What changes for readers

| Page | Change |
|---|---|
| Careers, Compare, search | 109 new players; a marked 2000-01 row for the others, with game log and splits |
| All-Time Records, Game Highs | SuproLeague games and seasons count |
| Game Finder | Its games and streaks are found; a choice "EuroLeague / SuproLeague / both", both by default |
| Clubs | Five new clubs; a marked 2000-01 row for 15 others. Maccabi's 2001 title moves from "earlier titles" into the count |
| Seasons | New page `seasons.html?season=2000s`. `?season=2000` stays the EuroLeague |
| Playoff Series | A second 2000-01 entry with its own bracket |
| Awards | Player titles include Maccabi's 2001 champions |
| Head-to-Head, Next Round, Season Hub | All-time meetings, milestones and On this day include its games, named as SuproLeague where one game is told |

**Unchanged (my calls):**
- **Coaches:** the source names none, so the page keeps EuroLeague games only and says so.
- **Greatest Teams** still leaves 2000-01 out: neither competition had Europe's full field.
- **How the Game Changed** and the league averages stay EuroLeague only. The SuproLeague has no official team totals: its rebounds would look 6 a game too low.
- Everything that needs play-by-play, and Oracle, Elo, projections, percentiles and twins.

## Rules for the data

- **Fetching:** one script, `fetch_suproleague.py`, by hand, once: the game list and 262 player pages, one request every 1.5 seconds. CI never runs it.
- **Files of its own** in `data_cache/suproleague/`: games, box-score rows, and people (FIBA number, name, birth date, our code). Nothing from FIBA is written into the league's files.
- **Without those files the site builds as today.** A test builds with and without them; without them every page must be byte for byte what it is now.
- **Game numbers** are 1001 to 1213 in season 2000, so they never meet the league's (up to 169).
- **Players:** the same birth date and a common name word give a suggestion; every pair is reviewed by hand and stored. The 10 with different dates are listed with the reason, and our date stays. A new player gets the code `F` + FIBA number.
- **Clubs:** FIBA's clubs map to our codes in one reviewed table. Ulker is `UKS`, not Fenerbahce.
- **Missing is not zero:** PIR, plus-minus, starters, a whole team's 0 fouls and the minutes of the three broken games are stored empty.
- **Siena:** the official score counts. The 13 games stay, without team shooting figures; Rowan gets a player entry only if his games turn up. The season page says it in a note.

## Rules for the pages

- **PIR shows a dash.** PIR averages use only games that have one. FIBA's own "efficiency" is a different formula and is not shown.
- Where a page ranks by PIR (best games, a series' best players), the SuproLeague ranks by points and says so.
- A Finder search on PIR, plus-minus or starters finds no SuproLeague games and says why.
- **The mark** is the word "SuproLeague" beside the season where there is room, and "S" with an explanation in narrow tables. Never colour alone.
- **Totals** that include such games carry one line: "Includes the SuproLeague, 2000-01."
- **Spelling:** "SuproLeague". The site stays "EuroLeague" everywhere else.
- **Credit:** "SuproLeague statistics: FIBA" with a link, on the SuproLeague's season and series pages and in About.
- **About:** the section on the early seasons explains the split, what is missing, Siena, and why our totals can differ from official ones. Every quoted figure that moves is updated.
- The old note that Europe's other clubs "played in another competition" now links to it.

## Must not happen

- A forecast, rating or league average changes.
- A missing value is shown as zero.
- Two people are merged, or one is split in two.
- 2000-01 shows a single champion anywhere.
- An existing link stops working.

## Checks before publishing

1. Player points equal the final score in every team-game except the 13 of Siena, which are on a reviewed list.
2. Group tables worked out from the games are complete: 18 games a club, wins equal losses.
3. Each player's log adds up to FIBA's own season line.
4. The final matches an outside report: Bodiroga 27 points, 8 rebounds.
5. Every player match reviewed; no code used twice.
6. Built without the files: byte for byte as today. With them: the unchanged pages are byte for byte the same.
7. Ten careers, five clubs and both season pages read by eye, on a phone width too. Python and JS tests pass.

## Order of work

1. Fetch, player and club tables, checks 1 to 5, with nothing on the site changed. **Stop and ask if a check fails in a way this design does not cover.**
2. Two competitions in one season: stages, champion, series, tables.
3. Players: Careers, Records, Game Highs, Finder, search.
4. Teams: Clubs, Seasons, Series, Awards, Head-to-Head, Season Hub.
5. Texts, credit, About, reference files, checks 6 and 7.

One branch, published together.

## Not in this project

1991-92 to 1999-2000, coaches of the SuproLeague, attendance, and the other sources of the browser report.
