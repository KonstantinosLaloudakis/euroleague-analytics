# Leaders by shot zone (Shot Quality page)

Status: approved by the owner on 2026-12-29, including the three calls to check. Nothing is built.
The owner agreed to it on 2026-12-29 as the next feature, after a test of how much of it is skill.

## Why
"Who shoots best from the corner?" is a question every fan asks, and the site has no list for it. Shot Quality ranks players over all their shots together. The goal: who scores most, and who is most accurate, from each
part of the court, in one season or over a career, with the luck range beside it. It is **not** a rating and not a statement about how hard the shots were.

## What the data says (19 finished seasons, 2007-08 to 2025-26)
Corrected on 2026-12-29 while planning: the first version counted twos recorded at (0, 0) as close twos, against the rule under "Numbers", and mixed in the season being played.

| | Close twos (within 3 m) | Long twos (from 3 m) | Corner threes | Other threes |
|---|---|---|---|---|
| Share of all shots | 45% | 17% | 7% | 31% |
| League accuracy 2025-26 | 60.3% | 39.9% | 40.9% | 34.9% |
| **Seasons:** listed in 2025-26 | 159 | 89 | 47 | 116 |
| "Beyond chance" per finished season, average | 4.6 | 0.3 | 0.0 | 0.3 |
| From one season to the next (correlation) | 0.49 | 0.22 | 0.14 | 0.23 |
| Five most accurate of a season: points of FG% above the league, then the season after (those listed again) | 14.6, then 8.1 | 15.8, then 6.6 | 13.5, then 4.1 | 11.2, then 4.0 |
| **Careers:** listed | 284 | 193 | 106 | 181 |
| Careers marked "Beyond chance" (above the league) | 101 (61) | 20 (17) | 1 (1) | 15 (10) |
| Odd against even seasons (correlation) | 0.74 | 0.40 | 0.24 | 0.46 |

- **Careers show real skill in three of the four zones.** In the corner nearly everything can be luck: the shots are too few.
- **One season separates players only near the basket.** For the other zones a season's accuracy list is mostly luck. How many a player makes repeats a little better there (0.36 to 0.46, corner 0.16).
- **Arenas record twos differently.** At the 1.5 m line used on the page today, even visiting teams' accuracy depends on the arena (about 5 points of FG%, and it comes back the next season). With close shots up to 3 m,
  compared with the league's plain accuracy in that zone, it falls to about 2.5. A player's home and away figures then agree far better (correlation 0.65 instead of 0.17), partly for that reason and partly because plain
  accuracy also shows who gets the easiest shots.

Examples, careers with this season's games so far: Donta Hall 76.8% close (league 60.0), Walter Tavares 72.3%; Trajan Langdon 51.2% on long twos (37.8), Jaycee Carroll 48.6%; Jon Diebler 58.3% from the corner (41.4); Alec Peters 44.6% on other
threes (35.5), while Sergio Llull has made the most of them, 641, at 32.1%.

## Approaches
1. **A "Shots from" choice on the Players tab (chosen).** Anywhere (today's list), Close twos, Long twos, Corner threes, Other threes. Same season menu, same marks, no new place to find.
2. **A sixth tab "By zone" with four short lists.** All zones at once, but only five names each, and six tabs do not fit a phone.
3. **A page of its own.** More room, but it would repeat the season menu, the table and the explanations.

## Numbers
- **Zones:** a two within 3 m of the basket is close, any other two is long; threes split into corner and the rest as the page's model does today. Every phase counts. Shots without a location (at 0, 0; 1 in 600) are left out.
- **Accuracy** is made / attempted. **Against the league** is his FG% minus the league's FG% in that zone in the same season; over a career, weighted by his attempts in each season. No other correction.
- **Luck range:** where an average shooter with the same number of attempts lands 95 times in 100, from the league's accuracy. **"Beyond chance"**: the page's present test (`shot_quality.mark_beyond`), once per list.
- **Minimum attempts:** a season 60 close, 30 long, 25 corner, 60 other threes; the season being played is scaled by games, as today (now about half). A career 300, 150, 100, 300.

## Page
- The choice stands beside the season menu, on the Players tab only, and in the address (`?from=corner`), so a list can be shared.
- **Columns:** rank, player, Made ("641 of 1,997"), FG%, "Against league" ("+9.1", under it "luck ±3.9"), with the "Beyond chance" chip at the name as today. All three number columns sort. At 360px they all fit without
  "More columns".
- **A season opens sorted by most made; careers open sorted by accuracy against the league.**
- **Line above the list,** as today: how many are outside their luck range, how many luck alone would put there, how many are marked. In a season also: "Of a season's five most accurate, those listed again the next season
  went from 11.2 points above the league to 4.0 on average."
- **Note below:** what the zone is, in metres; the minimum; "This says how often he scores from there, not how hard his shots were. Dunks and layups count as close twos, so big men lead that list."
- The names are "Close twos" and "Long twos", not "rim" and "mid-range": those words mean another distance on this page (1.5 m) and stay as they are.
- Season without shots or without qualifiers: today's sentences. Zone file missing: one line, and "Anywhere" still works.

## Data and pipeline
- New files only: `docs/data/shots/zones/{S}.json` (attempts and makes per player and zone, the league's accuracy; about 35 KB) and `career.json` (the career lists and the figures About quotes).
- `build_shot_quality.py` writes them in the same step: the nightly run the current season and the careers, `--all` every season. Careers come from the season files, because the nightly job has only this season's shots.
- No existing file and no number on the page changes.

## About and notes
A part "Leaders by shot zone" after "Beyond chance": the zones, why 3 metres, the arena finding, how much a season says, the corner. A test compares its figures with `career.json`. Also `superpowers/reference/`
(models, frontend, season rollover) and `feature-ideas.md`.

## Checks before it is done
1. Every existing file in `docs/data/shots/` stays byte for byte the same.
2. The lists equal the test script of 2026-12-29 (lists, marks and all examples above).
3. In each season the makes of the four zones, plus the shots without a location, add up to the season's field goals.
4. The page at 1280px and 360px: each zone in a finished season, this season and careers; the first weeks of a season with no qualifiers; a zone file missing.

## My calls, to check
1. **Close means within 3 metres,** not the 1.5 metres the page uses for "rim", because of the arenas.
2. **A season opens with who made the most,** because accuracy in one season is mostly luck. Accuracy is one tap away.
3. **Players are compared with the league's plain accuracy in the zone,** not spot by spot as Shot-making does. It is easier to understand and steadier, but it favours those who shoot from the easier end of a zone.
