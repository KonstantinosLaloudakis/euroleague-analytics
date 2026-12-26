# Next Round

Approved by the owner on 2026-12-26 ("ok" to the design), with the merge and push once tests and reviews are clean.

## Why

Readers get a forecast for each game of the next round (Season Hub) and all-time notes for any two clubs (Head-to-Head), but nothing says what a game is worth, and the two are not linked. The page is a reason to come back every round.

## The page: `next-round.html`, second in the Season menu, "Next Round"

Heading "Next Round", the shared "last updated" line, subtitle "What each game of round 20 is worth, and what to expect." Then one card per game, most at stake first, each with the id `PAR-ZAL` (home-away):

```
Tue 29 Dec · 20:00                                  [logo] Partizan – [logo] Žalgiris
Forecast             Partizan 64% · by about 3.8 points
What's at stake      Top 10 (at least the play-in)     now   after a win   after a loss
  Partizan                                             62%        71%          48%
  Žalgiris                                             53%        68%          44%
What to expect       Fewer threes than usual: about 36% of shots (league 42%). Slower than usual: about 74 possessions a team (league 75).
Missed the last game Arnas Butkevičius (Žalgiris): last 2 games
History              up to three rivalry notes
Compare the teams →
```
(The numbers are from a trial run; dates and times are examples.)

- **Forecast**: the Oracle's prediction as on the Season Hub (`dashboard.json` `oracle.predictions`), never the simulation's own win chance. Date and time as on the forecast card.
- **What's at stake**: per club one line: the chance now, after a win and after a loss of finishing in the top 4 ("Top 4 (home advantage in the playoffs)"), the top 6 ("Top 6 (straight to the playoffs)") or the top 10 ("Top 10 (at least the play-in)"), whichever differs most between a win and a loss. When both clubs have the same line it is named once; else each row names its own. A difference counts when it is at least 3 points and at least three standard errors of the simulation. A club without one: "no clear change in the chance of the top 4, 6 or 10"; when neither has one: "The result changes neither club's chance of the top 4, 6 or 10 by much." Only what was measured: places inside those groups (first place, 8th against 9th) are not counted, and the fold and About say so.
- Percentages are whole numbers. Under 0.5 shows "<1%", 99.5 and more ">99%"; "0%" and "100%" only when the chance now, after a win or after a loss is exactly none or all of the simulated seasons.
- **Order**: the two differences added up, largest first; then date, time, game code. Games already played come last.
- **What to expect**: share of threes and pace only, only for a clear case, only when both clubs have 8 games. No clear case: the row is left out.
- **Missed the last game**: players averaging 20+ minutes in the games they played for the club this season (at least 5) who missed the club's latest game and 1 to 5 in a row, and have not played for another club since. "last game" / "last 3 games", the same names as elsewhere on the site. Linked with `PlayerLinks`. Nobody: the row is left out.
- **History**: the first three facts of `rivalry_notes.json` for the pair, drawn like the Rivalry Notes card (`RivalryText.fill`). None: left out.
- **Played games of the round**: the score, a link to Game Recap (`recap.html?round=20&game=...`), no stakes, no expectation, no absences.
- One "How to read this" fold at the end (closed): what the chances are (10,000 simulated seasons, split by the result of this game; a win also says something about how good a club is); the forecast and the simulation are different models and can disagree on a close game; the page does not know why a player was out or who will play; link to About.
- After the regular season: "The regular season is over." with a link to Playoffs. No forecast yet: "The next round's games will show here once there is a forecast for them." File missing: the site's error state.
- When every unplayed game's date has passed (yesterday or earlier: an update failed; a game moved far from the others does not silence this): a line at the top, "These games are being played or over; the next update brings the results."
- Works at 360px without sideways page scroll; text 12px or more; links 44px where they stand alone.

**Links to it**: each forecast card on the Season Hub ("Preview" → `next-round.html#PAR-ZAL`; not for a played game, and none once the regular season is over: the Oracle then forecasts play-in games under a round number of their own), Head-to-Head's prediction box ("Preview of this game"), the menu. With a hash the page scrolls to that card once drawn. From it: `h2h.html?a=PAR&b=ZAL`, club names through `ClubLinks` when known.

## Numbers: `next_round.py`, built by `build_next_round.py`

Writes `docs/data/current/next_round.json`, one file, rewritten only when its bytes change:
`{season, round, status: 'open'|'over'|'waiting', games: [...], league: {threes, pace}, check: {...}}`. A game: `h`, `a`, `date` (ISO), `time`, `gc`, and either `score: [h, a]` or `p` (home win chance in %), `m` (home margin), `stakes: {h: {k, now, win, loss} | null, a: ...}`, `style: {threes: [expected, ±1], pace: ...}` with only clear cases, `out: [{t, c, n, k}]`.

- **Stakes**: the season simulation of `simulate_monte_carlo.py`, once, with the same inputs, the same order of games and the same seed (the round number) as Title Race, so that the two agree. "Now" is the chance Title Race publishes (`dashboard.json` `teams`), because the same seed gives slightly different numbers on another machine. Split the 10,000 seasons by the simulated result of each game of the round. `simulate_monte_carlo` is refactored, not copied: reading its inputs becomes a function, and `simulate_season` can hand out the margins of the remaining games. Its own output must stay the same byte for byte.
- **What to expect** (seasons from 2015-16, phases RS and TS, from `docs/data/finder/teams/{S}.json`): for each game, threes = both teams' threes as a share of both teams' shots; pace = possessions per team per 40 minutes, the formula of `coach_pages.team_games`. A club's number is the mean of its earlier games; the league's the mean of all games on earlier dates. Expected = league + b × (club − league + opponent − league), b by least squares through the origin over completed seasons (both clubs with 8+ games). Clear = beyond the highest or lowest fifth of the predictions in those seasons. Trial figures: threes b 0.84, r 0.44, limits +2.0 / −2.1 points, right side of the average 75% / 74%; pace b 0.77, r 0.46, limits +1.4 / −1.5, right 74% / 78%; 2,223 games.
- **Check** (completed seasons only, for About): `style` per stat `{r, right}` (right = share of clear cases on the predicted side) with the number of games and seasons; `back` = how often a player with 20+ minutes a game (5+ games) plays the next game after missing exactly 1, 2, or 3 to 5 in a row, and when he did not miss (about 48%, 30%, 24%, 95%).
- **Failure rules**: the page is an extra. Missing or unreadable input, or any error: a message, the old file stays, exit 0. No year hardcoded outside a named constant.

Runs in phase 3 after the dashboard export (it needs the forecast with dates and the published chances). The refresh workflow already commits `docs/data/`.

## Left out

Rest days, form, style clashes and the last meeting (no measurable effect beyond the forecast), free throws (weak), a key player, claims about what an absence costs, earlier rounds' previews, playoff games (Playoffs and Series cover them).

## About

A "Next Round" entry: the stakes and their check (replayed for rounds 6 to 18 of 2026-27: for the lines the page shows, the chance after the result that happened was within 2.7 points, on average, of the chance Title Race gave once the round was over; this checks the split, not whether the chances themselves are right), the two models, what to expect with its figures, absences with how often such players return, what is left out and why, and that in weeks with two rounds the preview comes on the morning of the round.
