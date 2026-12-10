# Round-by-round extras: milestones, streaks, On this day

Feature-ideas item 3. Status: design, awaiting approval.

## Why

The Season Hub opens with the latest round (results strip and game of the round). This adds a section that is new
every round, and partly new every day, so returning visitors find something they haven't seen and the owner has
something to post on LinkedIn each week. The owner wasn't sure yet whether it will mostly be read on the Hub or
screenshotted for posts, so it is built for the Hub first, with each card self-contained enough to work as a
screenshot. An image-download button is a possible later addition, not part of this work.

## What visitors see

A new section on the Season Hub, directly below the latest-round section (`#hub-latest`) and above the
Standings/Oracle tabs. It has a short heading and three cards side by side, stacked on phones:

```
ROUND 15 · Milestones, streaks and history                       since 2007-08
┌ Milestones ───────────────┐ ┌ Hot streaks ──────────────┐ ┌ On this day · 10 Dec ─────┐
│ Reached                   │ │ Vezenkov  11 straight     │ │ 2009 Marić 34 pts 16 reb  │
│  Clyburn  500 assists     │ │           15+ PIR games   │ │      PAR vs IST           │
│  Wright   1,000 points    │ │ Herrera   a three in all  │ │ 2021 Mirotić 31 pts 10 reb│
│ Coming up                 │ │           15 games        │ │      BAR vs MAD           │
│  Vezenkov 12 from 4,000   │ │ Robinson  12 straight     │ │ Birthdays                 │
│  Mirotić  1 three from 500│ │           double-digit    │ │  Novi (38), Ney (34) ...  │
└───────────────────────────┘ └───────────────────────────┘ └───────────────────────────┘
```

- Each card shows at most 5 lines (On this day: up to 3 games plus one birthdays line).
- Player names link to career pages through `PlayerLinks.link` (no link when there is no page). Names are formatted
  through `PlayerNames` (never ad hoc). On-this-day games link to that game in Replay
  (`replay.html?season=S&game=GC`).
- Screenshot-ready: each card carries its own title, the "since 2007-08" label where it applies, and the site name
  ("Euroleague Analytics") in small muted text at the bottom, so a cropped screenshot of one card still says what it is
  and where it came from.
- No emoji anywhere in the section (emoji inside the site's gradient text render as squares; keep the section
  emoji-free so the same can't happen here).
- A card with nothing to show is hidden. If all three are empty, or the data files fail to load, the whole section is
  hidden and the rest of the Hub is unaffected (same behaviour as `#hub-latest`).

## Rules

All career numbers come from `data_cache/player_games_{S}.csv`, every season since 2007-08, all phases. They are
labelled "since 2007-08" because earlier careers are not in the data (only one active player started before then).

**Latest round.** The highest round number played in the current season (round numbers keep rising through the
play-in, playoffs and Final Four), and its games are every current-season game dated on or after that round's first
game. This matches the round the latest-round section shows. With a double-round week, only the later round counts.
(Changed after the final review: the first rule, "the round of the latest game date", picked an old round whenever a
postponed game was the newest game, which happened at least 8 times in 2025-26.)

**Played recently.** A player has played recently if he appears in the box score of at least one of his team's last
two games. We have no injury data; this rule is how injured players (e.g. Mike James, out since Round 3) drop out of
"Coming up" and streaks, and come back automatically when they return.

### Milestones card

Stats and steps (career totals): points every 1,000; rebounds every 500; assists every 500; threes made every 100;
games played every 100.

- **Reached:** a player whose career total crossed a step during a game of the latest round (total before that game
  below the step, total after at or above it). Shows the milestone ("500 assists").
- **Coming up:** current-season players who have played recently and whose gap to the next step is positive and no
  more than their current-season average per game for that stat (games played: gap of exactly 1). Shows the gap
  ("12 from 4,000 points"). Ranked by gap divided by that average, smallest first.
- Order: Reached first, then Coming up, 5 lines in total. Reached takes at most 3 lines when there are Coming-up
  entries (if there are fewer Coming-up entries, Reached fills the rest). Reached is ranked by stat (points, assists,
  rebounds, threes, games), then the higher step value relative to its stat's step size, then name. (Changed during
  the build: on Round 15 data the old rule showed five Reached lines, two of them "200 games", and no Coming up.)
- One line per player per section; if a player qualifies for several, keep his biggest.

### Hot streaks card

Current season only, games in date order, all phases. A game the player didn't play does not break or extend a streak
(the Basketball Reference convention). Only players who played in the latest round, and whose streak includes their
latest game, are shown.

| Streak | Condition per game | Minimum length |
|---|---|---|
| 20+ points | PTS ≥ 20 | 3 |
| Double figures | PTS ≥ 10 | 8 |
| A three made | 3PM ≥ 1 | 8 |
| 15+ PIR | PIR ≥ 15 | 5 |
| Double-double | two of PTS/REB/AST ≥ 10 | 3 |

- One line per player: his streak with the highest length divided by its minimum.
- Top 5 by that ratio, ties by length, then name, with at most 2 lines of the same streak type. (Added during the build:
  on Round 15 data four of five lines were "a three made".)
- Wording: "11 straight 15+ PIR games"; when the streak covers every game he has played this season, "a three in all
  15 games".

### On this day card

The page picks today's date from the visitor's own clock, so the card changes every day even though the data only
updates Wednesday to Saturday.

- **Games:** the 3 best single-game performances on this calendar day (month and day) in earlier years, by PIR, ties
  by points. One line each: year, player, points/rebounds/assists, team vs opponent, linked to Replay. Games from the
  current year are never shown (only earlier years count as history).
- **Birthdays:** players who have played this season, born on this day, with the age they turn today (worked out on
  the page from the birth year). Up to 5 names, oldest first; "and N more" if there are more.
- 29 February is a date like any other (shown only in leap years, since the page only asks for today's date).

## Approaches

- **A. The pipeline works it all out, the page only picks today's date (chosen).** A new step builds milestones and
  streaks from the box scores each round into one small file, and writes an On-this-day file covering all 366 dates.
  The Hub loads both small files and picks today's entry. Rules live in Python with tests, like the Hub's
  latest-round section.
- B. The browser works everything out from the Game Finder's season files. Ruled out: the Hub would download about
  1.3MB of box scores for three small cards, and the rules would live in untested page code.
- C. The pipeline writes only today's On-this-day entry. Ruled out: the site updates only Wednesday to Saturday, so it
  would be stale Sunday to Tuesday unless tied to the separate daily Replay workflow.

## Data and pipeline

- **Birth dates.** `data_cache/birth_dates.json` is an old snapshot (generator not saved) that misses 77 of this
  season's 309 players. Instead, birth dates come from the official API's season roster endpoint,
  `GET https://api-live.euroleague.net/v2/competitions/E/seasons/E{S}/people?personType=J` (one call; `person.code`
  matches `player_id` in the box scores; `person.birthDate`). Tested 2026-12-10: all 309 players who have played this
  season matched, all with a birth date. Saved to a current-season cache file in `data_cache/` and kept in the CI cache
  like the other current-season fetch files. If the call fails, the last cached file is used; with no cache, the
  birthdays line is simply empty.
- **New build step**, run by `refresh_all.py` in the visualize/export phase, just before the dashboard export (a non-core step: a failure does not block the data commit), writing:
  - `docs/data/current/round_hooks.json`: season, round label, milestones (reached, coming up) and streaks, already
    ranked and cut to what the cards show, with the player codes the page needs for links.
  - `docs/data/current/on_this_day.json`: keyed by `MM-DD` (366 keys), each with up to 3 games and the birthdays
    (name, player code, birth year). About 15KB compressed.
  - Before the first game of a season (after the season rollover), the build still writes both files: an empty
    round_hooks.json, so last season's cards disappear, and On this day without birthdays.
  - Both files are rewritten only when their contents change, and a second run with the same data changes nothing.
- **Page:** a new `docs/hub-hooks.js` (same module shape as `hub-latest.js`: pure render functions exported for Node
  tests, a small DOM bootstrap), loaded by `index.html`. Styles inline in `index.html` next to `.hub-latest`.

## Goals, non-goals, anti-goals

- Goals: something new on the Hub every round, plus a daily On this day; every line linkable; correct numbers.
- Non-goals: image download; injury data; "moves up the all-time list" lines; team streaks; a streak search in the
  Game Finder (later, may reuse the streak logic); milestones before 2007-08.
- Anti-goals: showing a player who hasn't played in weeks as "coming up"; stale On this day on non-update days;
  slowing the Hub down (no large downloads).

## Also update

`docs/about.html` (Season Hub description), `superpowers/feature-ideas.md` (item 3 done, with the merge), `CLAUDE.md`
(key data files: the two new JSON files and the roster cache), the CI cache list in `refresh_data.yml`.

## Calls made after the builder check

- "Earlier years" in On this day means calendar years: a game dated this year on today's month and day is today's game,
  not history. Games from last season on the same day count.
- The per-game average used for "Coming up" is over the games the player has played this season.
- If the latest round is only partly played, it means the games played so far.

## Left to the builder

File and function names beyond those above, the roster cache file name, exact CSS, and how the round label is worded
when the latest round is a playoff or Final Four game.
