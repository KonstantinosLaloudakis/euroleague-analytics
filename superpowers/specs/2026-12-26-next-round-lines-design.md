# First place and top 8 on Next Round

Approved by the owner on 2026-12-26 ("go with your picks and merge when clean"). Adds to `2026-12-26-next-round-design.md`, which stays binding for everything not named here.

## Why

The page checks the top 4, 6 and 10 only. In the last three rounds of 2025-26, 12 of 60 club lines would be better told by first place or the top 8 (Olympiacos before round 38: first place 100% after a win, 49% after a loss; Panathinaikos: top 8 100% / 13%), and four of them would say nothing at all.

## Rules

- Lines: 1, 4, 6, 8, 10. What counts stays: 3 points or more, 3 standard errors or more, 100 simulated seasons on each side.
- One line per club. Among the counting lines of 4, 6 and 10 the largest difference, as now (a tie: the better place). First place or top 8 (the larger of the two, a tie: first place) replaces it only when its difference is at least 3 points larger, or when none of 4, 6 and 10 counts. Named constant.
- `now` for 1 and 8: the published chance, from the club's `seed_distribution` in `dashboard.json` (position 1; the sum of positions 1 to 8, never over 100), under the same conditions and with the same fallback as `top4_pct` and the others. Title Race, its files and `export_dashboard_data.py` stay as they are.
- `k` in `next_round.json` may be 1 or 8; nothing else in its shape changes. Order of the games: as now, by the differences shown.

## Words

- "First place (meets the last play-in team)", "Top 8 (a second chance in the play-in)"; under a club's name "First place" / "Top 8".
- One club without a line: "no clear change for first place or the top 4, 6, 8 or 10". Both: "The result makes no clear difference to either club's chance of first place or the top 4, 6, 8 or 10."
- Fold and About: "Other places, such as second against third, are not counted."
- About: the five lines and the rule for first place and top 8 in one plain sentence; the check becomes: replayed for rounds 6 to 37 of 2025-26, for the lines the page would have shown, the chance after the result that happened was within N points, on average, of the chance the same simulation gave once the round was over; this checks the split, not whether the chances themselves are right. (Trial N = 2.8 over 513 lines, against 9.4 when the result is ignored; the build settles it.)

Left out: second place, two lines per club.
