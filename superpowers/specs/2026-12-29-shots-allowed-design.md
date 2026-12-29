# Opponents' shots with him on court (On/Off page)

Status: approved by the owner on 2026-12-29, including the three calls at the end. Nothing is built.
The owner asked for it after two tests on 2026-12-29: a second part on the "Better shots for teammates" card, careers only, with the luck range shown.

## Why
Visitors know that some big men change how the other team shoots; Walter Tavares is the example everybody gives. The site answers the attacking question (do his teammates get better shots?) but not
this one. The goal is an honest number for one player's career. It is **not** a ranking, a defensive rating or a season table.

## What the data says (all 20 seasons, 99% of shots matched to ten players)
376 players have 2,000 opponent shots with them on court and 2,000 without.

| Per player, on court against off | Points per 50 shots | Expected points per 50 (shot quality) | Shots at the rim, per 100 |
|---|---|---|---|
| Typical real difference between players | 0.9 | 0.35 | 1.2 |
| Typical luck range | ±2.9 | ±0.7 | ±2.0 |
| Marked "Beyond chance" | 2 | 10 | 21 |
| From one season to the next (correlation) | 0.04 | 0.18 | 0.17 |
| Odd against even seasons, long careers (118 players) | 0.23 | 0.31 | 0.37 |
| Tavares | **-3.9 ±1.9** (marked) | -0.8 ±0.4 (marked) | -3.3 ±1.1 (marked) |

- **Points are what fans ask for, and the noisiest of the three.** Only Tavares and Matthew Costello (-7.1 ±2.8, lower in each of his four seasons) are marked. For nearly everybody else the card will say
  that it could be luck. That is the honest answer, and the reason why no list by points exists.
- **Shot quality and the share at the rim** repeat a little, as the attacking card does (0.19).
- Single seasons say almost nothing. So: careers only.

## Approaches
1. **Second part on the existing card (chosen).** Same method, same words, same place; one more small file. The card gets longer.
2. **Shot quality only, like the teammates' part.** Simpler, but it hides most of what a shot blocker does: Tavares is 18th by shot quality and 5th by points.
3. **A page or a ranking of defenders.** Rejected: points separate 2 of 376 players from luck, and nobody can be told apart from the teammates he defends with.

## Numbers (same rules as `teammate_shots.py`, seen from the other side)
- A shot counts when the ten players on court are known and it is not garbage time. All phases and annulled games count, as today.
- For a player, club and season: the shots of the opponents in the games he was on court in. Each opposing shooter is compared with himself: his shots with this player on court against his shots without him.
- Three measures: points scored, expected points (shot quality), at the rim or not. The luck range comes from games, as today. A club-season needs 150 shots on each side, a career 2,000.
- "Beyond chance": the same test, once per measure (`shot_quality.mark_beyond` over the listed players).
- `check` for About, from finished seasons only: listed, marked and real spread per measure, next-season correlation per measure, odd against even seasons.

## Card
Below the teammates' part, in the same box, with its own title. It follows the player only, like the part above.
- **Title:** "Opponents' shots with him on court". Sub-line: "With him on court against without him. Career, all seasons since 2007-08. Garbage time is always left out." (the first sentence added after the final review: "fewer" alone can read as fewer than average).
- **Three lines in words, not signs,** because fewer is better here:
  - "Opponents score **3.9 points fewer** per 50 shots" · luck alone: about ±1.9 · `Beyond chance`
  - "Their shots are worth **0.8 expected points less** per 50 shots, from where they are taken" · ±0.4 · `Beyond chance`
  - "**3.3 fewer** of every 100 shots are at the rim" · ±1.1 · `Beyond chance`
- **A difference that prints as 0.0** names the other side (changed after the final review): "Opponents score **as many points** per 50 shots as without him", "Their shots are worth **the same** as without him, from where they are taken", "**As many** of every 100 shots are at the rim as without him". Only its luck range stands under it: no mark, no sentence of its own, and it never calls for the sentence about differences outside their range.
- **A line that is not marked** says "This could be luck." inside its range; outside it without a mark, one sentence below the three lines: "A difference outside its luck range is not always marked 'Beyond chance': among N players about 1 in 20 land outside by luck alone, so only the clearest cases are." (changed after review, so that it does not read as part of the third line).
- "Based on 11,557 opponent shots with him on court and 8,360 without."
- **Fold-out** "Players marked Beyond chance": three short lists by name, one per measure, split into fewer and more. No numbers and no order by size.
- **Note:** "Each opposing shooter is compared with himself, in the same season, with this player on court and without him. Free throws, turnovers and rebounds are not counted. A player cannot be fully told
  apart from the teammates he defends with. This is what happened, not a forecast."
- **Not listed:** the title and one line with the minimum. The two parts have their own minimum: 320 players are in both, 56 only here.
- Never "stops", "best defender", "rim protector rating", "makes opponents miss".

## Data and pipeline
- `data_cache/shots_allowed_{S}.json` (totals per season, committed, about 45 KB each) and `docs/data/shots_allowed.json` (about 45 KB). `docs/data/teammate_shots.json` does not change.
- `build_teammate_shots.py` writes both from one reading of a season, so no new pipeline step. The same failure rules: old files stay when this season's data is late or incomplete; the page draws without the file.
- The refresh workflow adds the current season's new file. `--all` once, locally, for the finished seasons.

## About and notes
A part after "Better Shots for Teammates": the method in short, the figures of `check`, why careers only, why points are shown although they are mostly luck, and what is not seen. A test compares the figures
with `check`. Also `superpowers/reference/` (players, frontend, season rollover) and `feature-ideas.md`.

## Checks before it is done
1. `teammate_shots.json` and every other published file unchanged, byte for byte.
2. Tavares, Costello and Diop agree with the test scripts of 2026-12-29 to one decimal.
3. A made-up season with a planted effect gives it back; one without gives about 5% outside the range.
4. The card at 1280px and 360px for a marked, an unmarked and an unlisted player, and without the file.

## My calls, to check
1. **Points come first,** although they are the noisiest: it is the question visitors ask, and the range stands beside it.
2. **Each line has its own mark,** instead of one for the player.
3. **Costello is named beside Tavares** in the points list. The test finds him, but part of a difference that large is usually luck; the note says it is no forecast.
