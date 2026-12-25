# Luck label on Shot Quality

Approved by the owner on 2026-12-25 ("go with your picks and merge when clean"). Idea 9 of the owner's list of nine.

## Why

Shot-making (points per shot above what the shot locations predict) is partly luck. Readers cannot see how much. Probe over all seasons, stored rates:

- 2025-26: 26 of 153 qualifying players lie outside the range luck gives 95 times in 100; about 8 would by luck alone; 1 (Ndiaye) stands after correcting for testing that many.
  2026-27 so far: 15 of 149, none stands.
- Careers (1,000+ attempts, 3+ seasons, 2026-27 so far included): 51 of 167 stand, 39 above and 12 below.
- Players above expected but inside their range were above again the next season 66% of the time: "could be chance" would mislead, so nobody is called that.
- Players above their range kept about half of it the next season (96 pairs of finished seasons: +0.19, then +0.09).

## The numbers

- A shot of value `v` with expected make rate `p` = xPTS / v has variance v^2 p (1 - p). A player's `var` = the sum over his shots.
- **Range** per shot = 1.96 * sqrt(var) / FGA: what an average shooter taking the same shots stays within 95 times in 100 (either side of zero).
- **Beyond chance** = two-sided normal p-value of (points - xPTS) / sqrt(var), Benjamini-Hochberg at 5% within one list: the qualifying players (`q`) of a season; the ranked careers.
  Above or below. Never for players outside the list.
- **Fade**: over consecutive completed seasons with `q` in both, players above their range in the first: number of pairs, average shot-making then and in the next season. **Again**: players above zero but
  inside the range: pairs, and the share above zero in the next season.

## Data (`docs/data/shots/`, written by `build_shot_quality.py`; numbers in `shot_quality.py`)

- `{S}.json` players: `var` (3 decimals) for everyone, `beyond: true` only on those it applies to. Nothing else in a season file changes.
- `index.json`: `career` rows get `var` and `beyond` the same way; `chance` = `{z: 1.96, fdr: 0.05, fade: {n, now, next}, again: {n, share}}`, recomputed from the season files on every run (completed seasons only, so it moves once a year).
- `players.json`: `beyond: true` where the career row has it.
- New option `--seasons`: rewrites every season's file (and index) with the stored constants, like `--games`; local use, once now to add `var`. `--all` writes the same fields.
- A season file without `var` (written before this) must not break the build or the page: no range, no label.

## The page (Players tab, a season and Career)

- Under the shot-making number, small: "luck ±0.14" (the range). Beside or under the name a chip "Beyond chance" for those it applies to; it also reads right for negative numbers.
- One sentence above the table, from the data: "26 of 153 players are outside their luck range. About 8 would be by luck alone, so only the clearest case, 1 player, is marked Beyond chance."
  Forms for none, one, all marked and many; the season being played reads like any season; Career starts "Over whole careers,".
- In the note: what the range is; that the mark can be for shooting above or below expected; that hot seasons fade ("After a season above their range, players kept about half of that shot-making in the next one", from `fade`); that no mark does not mean luck, one season is often too short to tell; that the model knows
  only where a shot was taken: dunks and layups count for big men, hard shots against others; link to About.
- Not on teams, not on the best-seasons lists (League / all-time lists): picking the best of thousands of seasons needs another test.
- 360 px: no sideways page scroll, the shot-making column and the chip readable, text at least 12 px for anything new.

Careers page: the shot line gets " · beyond chance" for players with `beyond`.

Words: "beyond chance", "luck range". Never "proven", "real", "skill", "lucky player", never "could be chance" as a label.

## About, CLAUDE.md

`about.html#shot-quality`: a "Beyond chance" entry (how, the correction in plain words, the figures of the latest finished season and of careers, fade, again, what it cannot see), figures checked by a test against the data; figures of the season being played are
never quoted and career figures change nightly, so the career counts are quoted as of 2025-26 and computed from finished seasons only in the test, or left out if that is not possible simply. CLAUDE.md: the shots entry and `--seasons`. `superpowers/feature-ideas.md`: done.

## Left out

Three-point shooting on its own (works for careers: 26 of 167), teams, seasons lists, any forecast.
