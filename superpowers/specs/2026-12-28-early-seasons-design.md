# The 2000-01 to 2006-07 seasons

Status: approved by the owner on 2026-12-28, including the calls listed at the end. Nothing is built.

## Why

The site is meant to be the Basketball Reference for the EuroLeague, but it starts in 2007-08. Careers that began earlier are cut short (Navarro shows 2,326 points of his 4,150), and Bodiroga, the Maccabi teams of 2004 and 2005 and seven champions' seasons are missing. The league's API has box scores for all seven seasons since it took over the competition in 2000.

Success: a reader who opens Navarro, Maccabi or 2004-05 finds the whole story, and no two pages disagree.

## Decided by the owner (2026-12-28)

1. **Own list, page by page.** A second list of seasons, "seasons with box scores". Each history page is switched to it by name; everything else keeps starting in 2007-08.
2. **All history pages in one release.**
3. **Greatest Teams leaves 2000-01 out** and says why. The other six seasons join.

## Approaches considered

| Approach | For | Against |
|---|---|---|
| **A second list, switched on page by page (chosen)** | A page nobody switched behaves as before. Forecasts and ratings cannot move. | More wiring; scripts that read "every file in the folder" must be fenced (below). |
| Start everything in 2000-01 | One setting | About 20 builders need play-by-play and would stop; Elo history behind the win chances would shift. |
| A separate archive page | Cheapest | Careers and Records stay cut, which is the reason to do this. |

## What the data has

Checked on 2026-12-28 against the API: all seven game lists, season statistics of all players, and the box scores of 28 games spread over the seasons.

| Season | Clubs | Games | Format | Champion |
|---|---|---|---|---|
| 2000-01 | 24 | 158 | 4 groups; then best of 3 (round of 16, quarterfinals), best of 5 (semifinals, final). No Final Four | Virtus Bologna |
| 2001-02 | 32 | 275 | 4 groups, Top 16, group winners to the Final Four. No third-place game | Panathinaikos |
| 2002-03 | 24 | 220 | 3 groups, Top 16, group winners to the Final Four | Barcelona |
| 2003-04 | 24 | 220 | as 2002-03 | Maccabi |
| 2004-05 | 24 | 229 | 3 groups, Top 16, best-of-3 quarterfinals, Final Four | Maccabi |
| 2005-06 | 24 | 231 | as 2004-05 | CSKA |
| 2006-07 | 24 | 230 | as 2004-05 | Panathinaikos |

Together 1,563 games and 1,266 players. 367 of the players are on the site already and get longer careers; 899 are new (2,261 become 3,160).

- **There:** box scores with official team totals, schedules, official standings, coaches, birth dates.
- **Not there:** play-by-play and shots (the live endpoints answered empty in the three seasons tried).
- **Plus-minus is 0 for everybody.** It is missing, not zero.
- **Two games are forfeits without a box score:** 2001-02 game 264, Maccabi–Ulker 2-0, and 2003-04 game 200, Maccabi–Valencia 20-0.
- **Starters are missing** for some teams: 170 of about 6,500 starts in the first three seasons, none after.
- **Coaches are missing** in some games (seen in 2004-05 games 6 and 7). How many is known only after the download.
- **Points of the players miss the final scores** by 1 over the whole of 2000-01 and by 2 over the whole of 2003-04; the totals of the other five seasons agree. Single games can still differ and cancel out; check 1 finds them.
- **Birth country** is missing for a third of the 2000-01 players.

## What changes for readers

| Page | Change |
|---|---|
| Careers, Compare, search | Seven more seasons, game logs, highs, splits; 899 new players |
| All-Time Records | Career and season lists since 2000-01. Expected: Navarro enters the points top 10 (58th to 8th), Spanoulis goes from 7th to 5th, Papaloukas and Zisis enter the assists top 25 |
| Game Finder | Player and team games, and streaks, since 2000-01 |
| Clubs | 24 new clubs, longer histories, titles counted since 2000-01 |
| Seasons | Seven new season pages, with the game-by-game replay card |
| Playoff Series | Seven new playoffs |
| Coaches | Records since 2000-01 |
| Greatest Teams | 2001-02 on. Expected: Maccabi 2004-05 about 5th by score |
| Awards | Our numbers beside the winners of 2004-05 to 2006-07; player titles since 2000-01 |
| Head-to-Head, Next Round | Rivalry notes since 2000-01 |
| Season Hub | Milestones and On this day since 2000-01 |

**Unchanged, still from 2007-08:** Replay, On/Off, Lineups, Playmaking, Shot Quality, Shot Lab, Greatest Players (impact), Big Moments, Pace, Timeouts, How Possessions Start, Game Control, the comeback, game-winner and Game Highs boards, twins, percentiles, projections, scouting, transfers, Local Players, Is It Real Yet?, and the Oracle, Elo and win probability.

## Season list and data

`season_config.py` gets `FIRST_BOX_SEASON = 2000`, `BOX_SEASONS` and `COMPLETED_BOX_SEASONS`. `FIRST_SEASON`, `ALL_SEASONS` and `COMPLETED_SEASONS` keep their meaning: seasons with play-by-play.

**Fetching** happens once, by hand, with the existing scripts: `fetch_player_games.py`, `fetch_coaches.py`, `fetch_birth_dates.py`, `fetch_final_standings.py`. For seasons before `FIRST_SEASON` the box-score script goes straight to the league's v2 game stats, because the live feed is empty. That is about 1,560 requests each for box scores and coaches. A trial of 30 requests, one a second, was not rate-limited; a burst was, with a wait of 97 seconds. Expect about an hour in total, unattended.

The files are committed (`git add -f` for `player_games_{S}.csv`) and CI never fetches them again. No CI cache path changes. Expect roughly 15 MB more in the repository (`docs/data` is 236 MB today).

**Rules on download**
- Plus-minus is stored empty for these seasons.
- The two forfeits go into a reviewed list, `player_games.FORFEITS`. They count in the official standings, in no record, rating or streak. The two season pages say so in a note.
- A game whose player points miss the final score is refused today. For these seasons each one is looked at and listed with its reason; the official score counts.
- A team without five starters keeps its rows; the game is left out of the bench share in coaching styles.
- Two new players share a name with a later one: Patrick Baldwin (`AFS`, born 1972) and Petar Popovic (`JMJ`). Both go into `NAMESAKES`, or their games would be added to the younger man's career.

**Ulker is not Fenerbahce.** The league uses the code `ULK` for Ulker (2001-02 to 2005-06) and for Fenerbahce (since 2006-07). Ulker closed its team in 2006 and became Fenerbahce's sponsor; our transfer data already treats it as a club of its own. So `ULK` becomes `UKS` ("Ulker") for seasons to 2005-06, in one reviewed table applied to box scores, totals, schedules and standings. Fenerbahce's page then starts in 2006-07. Other clubs that only changed sponsor keep one code.

## Rules by season

The code assumes one playoff format. A small table of formats by season, in one module used by `coach_pages.py`, `clubs.py` and `series_history.py`, replaces the assumption.

**2000-01.** All playoff games have phase `PO`; the round number tells the stage.

| Rounds | Stage | Best of | Finish shown for the loser |
|---|---|---|---|
| 11-13 | Round of 16 | 3 | Top 16 |
| 14-16 | Quarterfinals | 3 | Playoffs |
| 17-21 | Semifinals | 5 | Semifinals |
| 22-26 | Final | 5 | Lost the final |

- The champion is the winner of the final series, not of a game. The score shown is 3-2.
- A lost semifinal ranks with a Final Four and counts in the "Final Fours" column. A note under the table says there was no Final Four that season.
- These finals had home and away games, so they count in home and away records.
- Series ids: `r1` to `r8` for the round of 16; the others as today.

**2001-02 to 2003-04.** No quarterfinals: a completed season is valid without them. 2001-02 is also valid without a third-place game.

**2004-05 to 2006-07.** As 2007-08; no new rule.

Rules that name a season's format in text (Top 16 meetings, format line) read the same table.

## Fences

Six pipeline scripts read every `player_games_*.csv` in the folder and would take in the old seasons unasked. `build_twins.py`, `build_percentiles.py` and `fetch_transfers.py` (its `--all` run) get an explicit list, `ALL_SEASONS`. `build_player_pages.py`, `build_rivalry_notes.py` and `build_round_hooks.py`, which share one pattern, get `BOX_SEASONS`. (`check_birth_countries.py`, run by hand, also gets `ALL_SEASONS`.)

Switched to `BOX_SEASONS`: `build_player_pages`, `build_rivalry_notes`, `build_round_hooks`, `build_coaches`, `build_series`, `build_clubs`, `build_seasons`, `build_awards`, `build_greatest_teams` (from 2001-02), `build_starts` (season files only; the sample still starts in 2016-17), and the four fetch scripts above.

A test compares the outputs of the unchanged pages before and after: they must be byte for byte the same.

## Pages

- **Replay links:** the Finder, game logs, On this day and Series link every game to Replay. A shared `hasReplay(season)` in `constants.js` drops the link before 2007-08; the date or score stays as text.
- **Careers:** the dagger marks seasons that are "not in the official season stats". That would be wrong here, so these rows carry no dagger. Cards that need play-by-play show only their seasons, as now; the percentile card lists seasons from 2007-08.
- **Plus-minus** shows a dash. A Finder search on plus-minus says it covers games since 2007-08.
- **Seasons:** points per game and share of threes come from the box scores; pace is left out. Impact leaders are left out.
- **Records:** career and season lists start in 2000-01, but the Game Highs, Comebacks and other tabs from play-by-play stay at 2007-08. Each tab says its own first season, because the page subtitle can no longer speak for all.
- **Series:** a "Round of 16" group for 2000-01.
- **Greatest Teams note:** "2000-01 is left out: Maccabi, Panathinaikos, CSKA and Efes played in a rival competition, the SuproLeague, so its teams did not face Europe's full field."
- **2000-01 season page note:** the same fact, in one sentence.
- **Club titles:** the seven champions' titles move from "earlier titles" (`club_history.py`) into the count. Maccabi's 2001 SuproLeague title stays separate and marked. The wording "before our data starts" changes for it.
- **Names and logos:** 24 clubs need a name in `constants.js` and search words in `nav.js`, without the sponsor of one year ("Fortitudo Bologna", not "Climamio Bologna"). Logos exist for 23; Ulker has none and shows its code.
- **"Since 2007-08":** the switched pages say "since 2000-01"; the others keep their text. `story_text.SINCE` and `rivalry_notes.SINCE` follow `FIRST_BOX_SEASON`. A test lists the switched pages and fails on a leftover "2007-08" there that is not on a short reviewed list.
- **About:** a short section on the early seasons (what they have, what they lack, forfeits, 2000-01, Ulker), and every quoted figure that moves: coaches, the new-coach effect, Greatest Teams odds, Finder and Records counts.

Regenerated text on existing pages will change too, for example a "best since 2007-08" that is no longer the best. That is intended.

## Not in this project

Attendance, referees, EuroCup, injury reports, seasons before 2000-01, the SuproLeague, awards before 2004-05, impact or shot figures for the old seasons.

## Must not happen

- A forecast, Elo rating or impact figure changes.
- A missing value is shown as zero.
- Two people or two clubs are merged into one.
- A gap is filled by guessing: an unknown coach or starter stays unknown.

## Checks before publishing

1. Every played game of each schedule has a box score whose player points equal the final score, or is on a reviewed list (forfeit, or a known difference).
2. Wins and losses from our games equal the official group tables, forfeits aside.
3. Season totals per player equal the league's own season statistics.
4. Champions equal the `EARLIER_TITLES` list, which came from another endpoint.
5. Every new player with the same name as an existing one is compared by birth date.
6. Twenty careers, five clubs and all seven seasons read by eye, on a phone width too.
7. Python and JS tests pass; the unchanged pages are byte for byte the same.

Results go into `superpowers/reports/`. The reference files (`sources.md`, `players.md`, `teams.md`, `frontend.md`) get the new rules.

## Order of work

1. Season lists, fences and the before/after test, with no new data: nothing on the site may change.
2. Download, reviewed lists, checks 1 to 5. **Stop here if more than 2% of the games have no usable box score,** and go back to the owner.
3. Format table: stages, clubs, series.
4. Players: Careers, Records, Finder, search, hooks, rivalry notes.
5. Teams: Coaches, Series, Clubs, Seasons, Awards, Greatest Teams.
6. Names, texts, About, reference, checks 6 and 7.

All on one branch, published together.

## Calls made while writing

The owner approved these with the design.

- Ulker gets its own code, against the league's own record.
- Forfeits count in standings only.
- 2000-01 semifinalists count in the "Final Fours" column.
- Percentiles and twins stay from 2007-08, although box scores would allow more.
- The game-by-game replay card is included for the old seasons.

## Open

The league's terms for reusing its data were not found. This adds more of what the site already publishes; it does not change the question, but it does not settle it either.
