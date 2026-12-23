# Game Finder: teams and streaks (design)

Date: 2026-12-24. Status: approved by the owner on 2026-12-24 ("go with your picks and merge when clean").
Builds on: `2026-12-09-game-finder-design.md` (its non-goals "team games" and "streaks" are this feature).

## Why
"Has anyone ever...?" is also asked about clubs ("most 90-point games in a row", "biggest road wins") and about runs ("most games in a row
with a three"). The Finder answers neither. The answers are shareable, and the box scores are already here.

## Goals
1. Search team games since 2007-08 with the same form as player games.
2. Search streaks, of teams and of players: the longest runs of games that all fit a condition, with the ones still going marked.
3. Every search stays a link. Links shared before this change open the same search.

## Non-goals
Season or career totals, streaks inside one game, combined two-player searches, page of ready-made records (example buttons do that job).

## Anti-goals
- A streak a fan can disprove: every streak can be opened to show its games.
- A page that needs a manual to use. The form shows only the fields that apply.

## Approaches
- **A. Extend the Game Finder** with two switches (picked by the owner): own questions, shareable, reuses the form and the season files.
- B. A separate page of ready-made lists: easier to browse, but no own questions, and it overlaps All-Time Records.

## Decisions the owner approved
1. Streaks carry over between seasons; a switch "Within one season" cuts them at each new season.
2. A game a player missed does not end the player's streak (as on the Season Hub).
3. A streak must keep the stat conditions, the milestones (double-double, triple-double) and the result. Season range, phase, team, opponent,
   home/away, role and player only choose which games count ("home wins in a row" skips road games).
4. Active streaks are marked, with a switch "Active only".
5. The Final Four counts as neither home nor away, in every Finder search (today it follows the listed home team).
6. The annulled 2021-22 games (`clubs.VOID`) are left out for teams and count for players.
7. Shared links keep working.

## The page
```
Game Finder
[Players | Teams]   [Games | Streaks]
form: Seasons, Phase, Team, Opponent, Home/away, Result, (players only: Role, Milestones, Player), Stat conditions,
      (streaks only: Within one season, Active only)                                     [Search]
Try: example buttons of the chosen combination
results
```
- **Switches** sit above the form, outside the part that folds on phones. They change the form and search at once. If the page still shows an untouched
  default, a switch opens the default of the new combination; otherwise what still applies is kept and the rest dropped (a role in Teams, a
  minutes condition in Teams, a margin condition in Players).
- **Defaults:** Players + Games as today. Teams + Games: 110+ points, this season (last season while there are few). Streaks: all seasons; Teams
  = wins, Players = 20+ points.
- **Team stats:** PTS, opponent's PTS, margin, REB, OREB, DREB, AST, STL, BLK, TOV, PF, PIR, 3PM, 3PA, 2PM, 2PA, FTM, FTA. The score is the
  official one, never the sum of the players.
- **Team games table:** date (Replay link), team, opponent, result, overtime mark, margin, then the main stats plus those searched for; sortable;
  "Games" and "Teams" views as Games/Players today.
- **Streaks table:** length, who (player with clubs, or team), from, to, "Active" mark. Runs of 2 or more, longest first, then the more recent
  one. A button in each row opens the games of that streak below it (date with Replay link, opponent, result, the stats of the conditions).
  A result line says what was searched in words, e.g. "Longest runs of games with PTS >= 20".
- **A streak needs something to keep.** Without a condition, milestone or result, a short message asks for one; nothing is searched.
- **Active** = the run reaches the last game that counts for that player or team, the chosen seasons include the latest season with data, and
  the player or team has a game in that season. Otherwise a run of a retired player would look alive.
- A line under the table: streaks are counted inside the chosen seasons, and the data starts in 2007-08.
- **Phones:** as the Finder today (44px targets, form folds after a search into one line that names the switches' choice too, no sideways page scroll at
  360px).
- **Links:** new parameters `who=team`, `mode=streaks`, `one=1`, `active=1`; without them everything means what it means today. Unknown values fall back.
- The Season Hub's "Hot streaks" card gets a link "All active 10+ point streaks" (`finder.html?mode=streaks&active=1&c=pts:ge:10`).

## Data
`docs/data/finder/teams/{S}.json`, one file per season (about 9 KB compressed; all seasons about 170 KB), column arrays like the player files: game code,
date, phase, round, team, opponent, home, won, points, opponent's points, overtimes, and the summed box score. Written by `build_player_pages.py` in the
same run and from the same frame as the player files, only when bytes change. The rule for overtimes is the one of `coach_pages.team_games`; annulled
games are dropped with `clubs.counted`. The nightly workflow already commits `docs/data/finder`.
Rows of players without minutes are not games for a streak.

## Known limits, to be said on About
- Six old team games have box scores that miss a player's points; their score is right, their other totals can be low.
- Team rebounds, turnovers and PIR add up the players. The official team totals also count a few credited to no player (a sample of 57 games:
  3.2 rebounds a team a game, at most 8; 0.5 turnovers; 2.7 PIR). Example: Fenerbahce on 2017-12-14, 0 by its players, 2 official. The page says so
  under every team result that shows one of these stats, not only on About.

## First results to check against (box scores to 2026-12-22, all seasons)
Teams: wins in a row 15 (CSK from 2014-10-17; MAD from 2023-05-02), then 14 (OLY from 2013-04-26); home wins 23 (ULK from 2015-02-06); road wins 12
(IST from 2019-11-07); losses 18 (ASV from 2023-01-31); 90+ points 7 (CSK, MCO, DUB, MAD); 80+ points 18 (OLY from 2026-01-29); biggest road win 85-40 (SIE
at CIB, 2009-10-21). Players: 10+ points 78 (Shved from 2017-10-13), 20+ points 8 (Larkin from 2020-01-03), a three 53 (Hayes-Davis from
2024-05-01), 47 active (Brooks), 44 active (Nunn).

## Left to the builder
Wording inside these rules, column order, the example buttons (about six per combination, each with a result worth reading), module split.

## Calls made after the design check (builder's calls, 2026-12-24)
- **Hub link:** the plain default (20+ points) has no active run on most days, so the link names its own condition and does not promise the card's list.
  "Active only" with nothing left says so and suggests turning it off.
- **Active with a team chosen (player streaks):** only if the player's latest game overall was for that team; a run at a former club cannot go on.
- **Active with "Within one season":** only runs of the latest season; an older one was cut and cannot go on.
- **"Has a game in the latest season"** looks at all games of that season, before the other filters (a playoff winning run is active in December).
- **A season that fails to load:** no streaks are listed, because a run could be joined across the hole; an error with Retry instead.
- **Final Four rows** show no "@" for either team.
- **Order inside a run:** date, then game code.
- **Grouped view of team games** is `view=teams` (players keep `view=players`); each switch turns the view back to games and drops the sort.
- **Annulled games on the page:** `index.json` carries `annulled` (from `clubs.VOID`); every team result whose seasons include one says which games are left out.
- **Active, early in a season:** while the latest season shows nothing after round 1, the season before counts as "now" too.
- **Active with an opponent:** only while that opponent has a game in a "now" season.
- **Active with phases:** only if one of them was played in the latest season or the one before it.
- **Active links:** `to` is left out of the link when it is the latest season; with an earlier `to`, the empty result says which seasons Active needs.
