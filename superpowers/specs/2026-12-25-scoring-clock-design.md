# When he scores (scoring clock on Careers)

Approved by the owner on 2026-12-25 ("go with your picks and merge when clean"). Why: Careers splits do not say when in a game a player scores.
A check on all 20 seasons came first: a single season's pattern is mostly noise (next-season correlation 0.24 for the last five minutes, less for quarters),
long careers show a real one, mostly in the last five minutes. So: careers only, and only the last five minutes are tested.

## Approaches
- Season by season with a menu: rejected, noise. Career only: chosen.
- Per-player files: a 404 for most players. One small file for all listed players: chosen (like `docs/data/impact/players.json`).

## Numbers (`scoring_clock.py`, no file I/O)
- Court time per game: `docs/data/rotations/{S}/{gc}.json`, `iv` runs in seconds. Points: made baskets and free throws of the play-by-play (values 2, 3, 1). Only games in both.
- Blocks: eight of five minutes, then overtime (everything after 2400 s) as the ninth. A basket's block comes from its `MINUTE` ((MINUTE - 1) // 5), kept inside its period
  (`pbp_order.in_play_order`; a late row of period 1 cannot fall into period 2; no MINUTE = the end of the period).
- All games count, garbage time, playoffs and annulled games too, as in the career totals.
- Listed: 2,500+ minutes on court and 1,000+ points in the used games. Same list in both views.
- League rate of a season and block = all players' points / minutes in it. A player's league line = those rates weighted by his own minutes per season in that block. Same for the view without free throws.
- The test (all points, regulation only): x = points, e = expected = minutes x league rate, summed over the career. last = x/e in block 8, rest = x/e in blocks 1-7, d = last - rest.
  Expected in the last five = rest x his league rate there. Standard error from games: per game a = (x8 - last*e8)/E8 - (xr - rest*er)/Er, se = sqrt(sum a^2).
  Range = 1.96 se x his league rate (points per 40).
- Mark: Benjamini-Hochberg at 5% over the listed players, with `shot_quality.mark_beyond` (pts = d, xpts = 0, var = se^2). Not a second copy of the rule.
- `check`, from completed seasons only (About quotes it): listed, marked; `season_r` [r, pairs] of d between consecutive seasons (500+ min, 150+ points in both);
  `fade`: seasons (500+ min, 150+ points) of players whose career before that season met the list rule and was above its luck range: {n, players, then, now, again}
  (mean d before, mean d in the season, share above 0), and `all_above` = that share over the seasons of every player whose career before met the list rule, whatever it showed; `role`: correlation over the
  listed players of d with assists and with rebounds per minute (box scores); `league`: points per 40 by block, all points and without free throws, all completed seasons.
  `kept` = how many of `marked` are also marked, the same way, when the same test (same listed players, same correction) leaves free throws out; `check.kept` the same
  for completed seasons, `check.kept_more` the kept that are marked for scoring more late.
  The minutes and points of the list rule and of a season of `check` count overtime.
  Expected: 211 listed, 14 marked, season_r 0.25 (731), fade 53 seasons of 18 players, +0.33 then +0.19, 75% against 50%; `check.kept` 2, `kept_more` 0; all seasons: 218 listed,
  12 marked, `kept` 2.

## Data: `docs/data/scoring_clock.json`, by `build_scoring_clock.py`
`{season, listed, marked: [[code, name, 1 or -1]...] by name, kept, check, players: {code: {g, out, early?, m: [9], p: [9], f: [9], l: [8], lf: [8], last: [actual, expected, range], beyond?}}}`
- `g` games on court used, `out` his box-score games left out, `early` true when he has games with minute-only clocks (rotation `approx`). `m` minutes (1 decimal), `p` points, `f` points without free throws,
  `l`/`lf` league per 40 (1 decimal), `last` per 40 (1 decimal).
- Every season on each run, in parallel, well under a minute. Deterministic, order of files does not matter, rewritten only when bytes change (`write_if_changed`).
- A completed season without rotation files, play-by-play or box scores: exit 1, nothing written. The current season with rotation files but without usable play-by-play or box scores, or any unforeseen error
  with it: message, old file kept, exit 0. The current season without rotation files (before its first game): built without it.
- Phase 2, right after `build_assists.py` (needs `build_rotations.py`).

## Card on Careers (`docs/scoring-clock-core.js` without DOM, drawn by `player.js`)
Below the Splits card, same card style, only for listed players; the page reads the same without the file. Title "When he scores". Sub-line "Points per 40 minutes on court, all seasons since 2007-08" (the data starts there; About says the same).
- Switch: All points | Without free throws.
- Eight blocks (0–5 ... 35–40, with the unit "Minute of the game", on phones too): a bar with its number, the league average as a line across the bar and as a number (no hover needed), and minutes a game (his minutes in the block / g) as smaller bars with numbers. The scale is the same in both views.
- Sentence (All points): "Last five minutes: 27.0, where his scoring in the rest of the game points to 21.4 (luck alone: about ±3.1)." with the `Beyond chance` chip when marked, linked to About. Without free throws the sentence and chip are hidden: "The last-five-minutes check counts all points."
  An unmarked player whose printed figures are further apart than the printed range also gets (All points only): "That is outside the luck range, but among 218 players about 1 in 20 land outside by luck alone, so only the clearest cases are marked."
- Overtime, one line, only with overtime minutes: "Overtime: 27 points in 59 minutes." It follows the switch.
- Fold-out: "12 of 217 players are marked Beyond chance" -> two lists, "Score more late than the rest of their game suggests" and "Score less late...", each by name, links through PlayerLinks. Above them: "Late free throws count here: without them, 2 of these 12 would still be marked." No ranking. None marked: no fold-out.
- Notes: league line = his seasons and minutes; ball-handlers tend to score more late and big men less (only while `check.role` says so: assists > 0.1 and rebounds < -0.1); what happened, not a forecast;
  "N of his games lack reliable court times and are left out" when `out` > 0; `early`: "Before 2011-12 the clock shows only minutes, so points and court time near a border can fall in the block next door."
- Never "clutch", "will", "skill", "proven".

## About
Entry `#scoring-clock` in the contents: method in short, who is listed, the mark, the `check` figures with their period, why no single seasons, what it does not see (who was on court, the score, free throws from late fouls).
Its test compares the figures with `check` and is skipped once a later season is finished (as the other About tests). CLAUDE.md: pages, phase list, data file, rollover step 12/13 style line. `superpowers/feature-ideas.md`: scoring clock shipped; also fix the stale December line about assist value.
