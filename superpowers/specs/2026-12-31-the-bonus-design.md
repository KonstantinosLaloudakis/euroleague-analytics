# The Bonus

Status: built and published on 2026-12-31. Approved by the owner on 2026-12-31, including the three choices. Corrected while planning: annulled games left out, and offensive fouls listed after their turnover (older seasons) counted in time; figures moved slightly, no conclusion changed.

## Why
From a team's fifth foul of a quarter, fouls that used to cost nothing bring two free throws. Commentators talk about it every night, and nothing on the site says what it is worth, who gets into trouble with it, or whether it decides anything.

**Success:** a visitor learns in two minutes that the fourth team foul makes an attack worth more, that teams and coaches really differ in how often they get there, and that the whole thing is still worth less than half a point a game for nine teams in ten.

**Not goals:** saying that a team wins or loses because of it, advice on when to foul, judging referees, single players' fouls, changing any forecast.

## Approaches
1. **Guided story, then the teams** (recommended). Four findings with one chart each, like Home Court, then a table for each season. The story puts the small size of the effect before the ranking.
2. A table of teams only. Quicker to build, but a ranking without the story makes a small effect look like a big one.
3. A section on How Possessions Start or Timeouts. No new page, but the question is a different one and nobody would look for it there.

## What the test found
Play-by-play of all 20 seasons since 2007-08. Fixed figures come from the 19 finished seasons (4,970 games); the build recomputes everything. Scripts: `.superpowers/sdd/bonus/` (not in git).

**The rule shows in the data in every season.** Personal fouls that bring two or more free throws: about 24% of a team's first three in a quarter, 25% of the fourth, 86% of the fifth.

**An attack is worth more against a team at the limit** (four or more fouls when the attack starts).

| Fouls of the defence | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7+ |
|---|---|---|---|---|---|---|---|---|
| Points an attack | 1.079 | 1.107 | 1.105 | 1.108 | **1.167** | 1.139 | 1.121 | 1.118 |

| Comparison | Points an attack |
|---|---|
| At the limit against not, same season, quarter and minute | +0.052 ±0.008 |
| The same, and allowing for how good both teams are | +0.045 ±0.008 |
| The same, within one game | +0.041 ±0.009 |
| Four fouls against three | +0.062 ±0.012 |
| Three against two; two against one (the limit plays no part) | +0.008 ±0.011; −0.001 ±0.011 |

The step comes exactly where the rule changes, and there is none where it does not. That makes the limit itself the likely reason. Within a single quarter the difference is only +0.014 ±0.011. That comparison is biased downwards: the attacks before the limit are the ones in which the fouls were made, and fouls bring points. About says so. After the fifth foul an attack is worth a little less than after the fourth (−0.025 ±0.014). We do not know why, and the page gives no reason.

**How often.** 62% of quarters see a given team commit a fifth foul (46% of first quarters, 74% of fourth), typically with under three minutes left. A team defends about 21 attacks a game at the limit.

**Teams differ, beyond luck.** Balance = attacks a game against a team at the limit, less the attacks its opponents get against it at the limit.
- Two halves of a season agree (r 0.59 between the halves, 0.74 for a whole season), and one season says something about the next (r 0.48, 292 pairs).
- Nine team-seasons in ten lie between −7.7 and +6.4 attacks: at 0.05 points an attack, less than half a point a game.
- Extremes: Galatasaray 2014-15 +11.2, Ljubljana 2007-08 −15.0.
- This season after 20 games: Hapoel Tel Aviv +8.6 (luck ±4.7), Paris −10.0 (±3.6). Five of 20 teams are outside their own luck range; the site's "Beyond chance" mark, which allows for looking at 20 teams at once, goes to these two (seven in 2025-26).
- Better teams tend to have a better balance (r 0.41 with the point difference, finished seasons). That is no proof that it makes them better.
- Deliberate fouls of the last two minutes do not make the ranking: without them it is the same (r 0.99).

**Coaches carry the habit with them.** Attacks a game a team defends at the limit, less the league's average that season:

| | Seasons compared | r |
|---|---|---|
| Same club, next season, same coach | 169 | 0.62 |
| Same club, next season, new coach | 158 | 0.21 |
| Same coach at another club | 156 pairs, 47 coaches | 0.37 (0.10 to 0.53) |

Jasikevicius' teams were above the average at all three clubs (Zalgiris +4.7, Fenerbahce +4.2, Barcelona +3.9), and Ataman's below it at all three (Galatasaray −5.0, Efes −4.1, Panathinaikos −3.8). A club that keeps its coach also keeps more of its players, so the first two rows overstate the coach's part. The third is the fair test, and its range is wide.

## The page
`docs/the-bonus.html`, "The Bonus", in the Teams menu after How Possessions Start. Menu text: "What a team’s fifth foul changes". One paragraph on top explains the rule in plain words.

1. **The fifth foul changes the price.** Share of personal fouls that bring two free throws, by the team's foul number in the quarter. Columns.
2. **An attack becomes worth more.** Points an attack by the defence's fouls when it starts, with luck ranges. The sentence gives the four-against-three step and says that there is none between two and three.
3. **It decides little.** What the balance is worth for the middle nine in ten teams, in points a game, beside what a team scores at the line after these fouls (almost 7 a game): many of those attacks would have scored anyway.
4. **The habit partly moves with the coach.** One dot for each coach and club, as the difference from the league, in rows by coach. Seasons with at least 10 games at a club count; coaches with at least 100 such games at two or more clubs are listed: 25 today, in alphabetical order with luck ranges, without marks.

**The teams** (`#teams`): a season picker, this season first. Columns: team, balance with its luck range, about how many points a game that is, attacks against a team at the limit, attacks defended at the limit, fouls a game, games. Sorted by balance, "Beyond chance" marked as elsewhere on the site. `?season=2014` links to a season. Below it, the five highest and five lowest balances of any finished season.

Each finding has the "Download image" button, with its note at most 185 characters. Club and coach names link to their pages. Links to the page: How Possessions Start, Timeouts, and Coaches.

**Wording limits**
- "Attack" for possession, explained once. "At the limit" = four or more fouls when the attack starts.
- Never "costs games", "wins", "undisciplined" or "smart". A balance is a habit, not a mistake: fouling can stop baskets, and the page does not measure that.
- Coaches: write "teams coached by ...", never "his teams". Always with the luck range.
- Points a game are "about", to one decimal, and are the balance times the league's average effect, not something measured for the team.

## Definitions
- **Team fouls:** personal, technical and unsportsmanlike fouls of players, and offensive fouls, which `play_codes.FOULS` leaves out on purpose. Fouls of the coach and the bench do not count. The builder keeps a list of its own on top of `play_codes`, and a new unknown code fails the existing test.
- A foul counts from the next attack on, so the attack that opens a quarter starts at 0. The free throws of a foul run up to the next shot, turnover, defensive rebound, steal or foul on the court: the feed can list an offensive rebound or a bench foul in between. An offensive foul counts before the attack it gives the other team, also where the feed lists it after the turnover (2007-08 to the early 2010s).
- The count starts again each quarter. Overtime goes on with the fourth quarter's fouls under the rules; it is left out everywhere, so that games compare.
- **Attack:** `possessions.game_possessions`, the only place that cuts a game into possessions, in file order (`in_play_order`).
- **Worth** (finding 2) leaves out one-sided endings, the last two minutes of the fourth quarter, and attacks that start with 15 seconds or less left in a quarter. **Counts** (finding 4, the teams) use every attack of the four quarters.
- Luck ranges are 95%, by game. All games of a season with play-by-play, playoffs included; annulled games are left out.
- A coach belongs to a game through `coaches.load_season` and `coaches.game_codes`, with the corrections there.

## Data and pipeline
- `team_fouls.py` (rules, no files) and `build_team_fouls.py`. Default: the current season and the index; `--all`: every season. About 20 seconds for all 20 with six workers.
- `docs/data/team_fouls/{S}.json`: the league and each team's sums and luck range. `index.json`: seasons, the fixed figures of the finished seasons, the findings' texts, the coaches and the highest and lowest balances.
- A step in `refresh_all.py` after the play-by-play and coach fetches. If this season's play-by-play is missing or damaged, the old files stay and the step says so; the rest of the update goes on.
- Finding texts are written from the figures, and a sentence that the figures no longer support is not written.
- Early in a season: no "Beyond chance" before 10 games; before the first game the page opens on the last season.

## Checks
- Every season's fifth foul brings two free throws far more often than its fourth. A season where it does not stops the build: the fouls would be miscounted.
- The figures above are reproduced within rounding by a separate count.
- A team's attacks at the limit add up to its opponents' in each game.
- Tests for: an offensive fifth foul, a bench technical, a foul entered late in the file, a quarter without fouls, a game without a coach.
- Phone and wide screen, keyboard, and a missing data file.
- About gets a section with the method, the biased comparison and what we do not know. Notes go to `superpowers/reference/teams.md`, `frontend.md` and `season-rollover.md`.

## Choices for the owner
1. **Story first, then the teams** (recommended), or only the table.
2. **Coaches by name, in alphabetical order with luck ranges** (recommended), or only the general finding without names. The habit is real, but a ranking would read as a judgement.
3. **Teams sorted by balance, with "about" points beside it** (recommended), or sorted by fouls. The balance answers the question; the points keep it in proportion.

## Left for later
Players who commit the fifth foul, fouling on purpose at the end of games, and the bonus in Replay and the live win chances.

## Added later the same day: who is fouled
Approved by the owner on 2026-12-31 as a further finding.
- **Tested first:** which players draw the fifth team foul. It does not repeat beyond how many fouls a player draws (correlation 0.04 from one season to the next, the third foul as control 0.03), so there is no list of players.
- **Finding:** from three fouls to four, the fouls move from guards (45.3% to 41.5%) to centers (25.5% to 28.6%). Against the usual shares of the five on court, in the same minute: -4.6 and +3.5 points, the only step of that size. Set against who is on court it holds in all 19 seasons; the plain shares do not show it in 2007-08 and only half in 2012-13.
- **Approach:** a card on this page after what an attack is worth, from fixed figures of the finished seasons (`foul_targets.py`, `--all` only). Positions before this season are not listed, so all are estimated from the box scores (`fit_positions.py`, `position_model.json`). A page or a player list was dropped, because the finding is about groups.
