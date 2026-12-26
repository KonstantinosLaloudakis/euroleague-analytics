# Coaching decisions (Coaches page)

Approved by the owner on 2026-12-26 ("ok" to the design; merge when clean). Three questions, seasons since 2011-12 (the play-by-play clock shows seconds from then on):
is a starter taken off after an early second foul, does a two-for-one pay, does fouling when up three pay? A check came first (test scripts). Only the first is a habit that differs
between coaches (chi-square 7 times what chance gives; the same coach in odd and even seasons r 0.66), so only it is shown per coach.

## Approaches
- A new page: rejected, too little for one. A grade or ranking of coaches: rejected, no result says one habit is better. One card on the coach list plus one line on each coach's page: chosen.
- Third and fourth fouls: too few per coach (nobody stands out). Coach challenges: the feed has no outcome. Both left out.
- Reading every season of play-by-play on each run: about 90 s. Small committed totals per season, as in `teammate_shots`: chosen.

## Numbers (`coach_decisions.py`, no file I/O). Every season from `FIRST = 2011`; all phases; games with minute-only clocks or without a rotation file are left out of the early fouls, games with minute-only clocks out of everything
Rows in play order through `timeouts.prepare_game`, clock through `timeouts.row_clock`, possessions through `possessions.game_possessions`, foul codes through `play_codes`.

**Early fouls.** A case: a starter (`st` in the rotation file) on court gets his second personal foul in the first quarter. The count is the "(2)" of the foul row's PLAYINFO; foul rows = `play_codes.FOULS` or `OF`.
Second of the foul t; `off` = end of his on-court run that contains t (t itself when he leaves in the same second). Rested = off - t <= 60.
Kept per case: game, home or away, t, rested, fouls at the end of the game, `net` = his team's margin at half-time minus its margin at t + 60.
Also kept: the same count for starters whose first foul comes in the first quarter: [cases, off within 60 s].
- Coach of the case = the league's head coach of that team in that game (`coaches.load_season`, `game_codes`, so ALIASES and CORRECTIONS count); unknown coach: only in the league numbers.
- Per coach n, k = rested, e = sum over his cases of the league's share in that season. Listed from 25 cases. Mark: `shot_quality.mark_beyond` over the listed (pts = k, xpts = e, var = sum p(1-p)).
- Does resting help: least squares of `net` on [1, rested, edge x share of the game between t + 60 and half-time]; `diff` = the coefficient of rested, `pm` = 1.96 x its standard error. Edge = `wp_model_utils.game_edge`, from that team's side. The cases set the size of the edge,
  because it is a parameter of the win-probability formula and not a margin in points (real margins are about 0.58 of it). It is not proof: coaches choose whom to rest.

**Two-for-one.** Possessions in quarters 1-3 that start with 32-43 s left (the clock at the row that gave the team the ball; unknown start: left out). Early = first shot, free throw or turnover with 28+ s left.
Value = the team's net points from there to the end of the quarter. Early minus later is partly good looks taken quickly, so the same split in ordinary minutes is taken off: possessions starting with
90-420 s left, value = net points over that possession and the next three (or to the end of the quarter). A possession there with first event after s seconds counts as early with weight w(s) = the share of the 32-43 s possessions
whose start second minus 28 is at least s, and as later with 1 - w(s). gain = (early - later) - (early - later in ordinary minutes). Standard error from both parts (ordinary part: influence of each possession on the difference).
Sums per second are enough (n, sum, sum of squares), so the season totals hold no single possessions.

**Fouling up three.** Fourth quarter or overtime: a possession of the team that is exactly three behind, starting with 4-24 s left. Fouled = a foul on it by the leader (`CM`, `CMU`, `CMU_FL`, `CMU_DI`, `CMD`) before the first shot
or turnover, and not three free throws (that is a foul on a three). Result = did the leader win the game. Kept per case.

Expected from the test scripts (whole period, small differences are fine and get explained): early fouls 4,382 cases, league 82%, one foul 22%, 42 coaches listed, 14 marked (Bagatskis 41%, Repesa 57%, E. Pashutin 58%, Ataman 60% of 184,
Kurtinaitis, Spahija, Z. Obradovic 69% of 224, Perasovic below; S. Obradovic, Plaza, Bartzokas 94% of 247, Scariolo, D. Blatt, Messina 99% of 100 above); fouled out 8% of the rested, 10% of the others; net +0.04 +-0.63 (with the edge at its real size, as built, about +0.28).
Two-for-one 9,575 possessions, 28% early, about 1.1 a team and game, early +0.82, later +0.38, gain +0.33 +-0.09. Up three: 193 fouled, leader won 92%; 275 not, 90%; fouled 56% in 2011-15, 27% since 2023 (built: 191 and 273, 28%: four possessions without a visible start are left out).
The scripts: `cd1.py` to `cd7.py` in the scratchpad named in the task.

## Data
- `data_cache/coach_decisions_{S}.json`, one per season from 2011, committed; the workflow adds the current one like `teammate_shots_{S}.json`. It holds no coach, so a corrected coach needs no rebuild.
- `docs/data/coach_decisions.json`: `{season, from, min, early: {n, share, one, games, rested/stayed: {n, out}, diff, pm}, coaches: {code: {n, k, lg, beyond?: 1 or -1}}, two: {n, early, per, quick, later, gain, pm}, three: {foul: [n, won], none: [n, won], years: [[from, to, n, share]]},
  check}`. Every coach with a case is in `coaches` (`lg` = e / n). `years` = the first four seasons and the last four with cases. `check` = the same numbers over completed seasons only, plus `listed`, `marked`, `more`, `fewer`, `repeat` [r, coaches] (odd against even
  seasons, 15+ cases in both); About quotes it.
- `build_coach_decisions.py`: default = the current season's totals from `data_cache/pbp_{S}.csv` and `docs/data/rotations/{S}/`, the others are read; `--all` = every season, parallel. Follow `build_teammate_shots.py` for failure rules: a completed season without totals (or, with `--all`, without sources): exit 1,
  nothing written; the current season with a missing source, rotation files for under 80% of its games or any unforeseen error: message, old files kept, exit 0; before its first game: built without it. Files rewritten only when bytes change; the default run after `--all` changes nothing.
- Phase 2, after `build_coaches.py` (needs `build_rotations.py`, `team_strength.py`, the coach cache).

## Coach list: card `#co-decisions` below "Does changing coach help?" (`docs/coach-decisions-core.js` without DOM, drawn by `coaches.js`)
The page draws first and reads the same without the file. `#co-decisions` in the address scrolls to it once drawn.
- Title "Coaching decisions"; lead "Every season since 2011-12, when the play-by-play clock starts to show seconds."
- **h3 "Early foul trouble"**: "When a starter picks up a second foul in the first quarter, coaches take him off within a minute 82% of the time. After a first foul it is 22%."
  Rows (coach link, bar 0-100% in the neutral `--bar` colour with a line at the league's share, "94%", "247 cases", chip `Beyond chance` linked to About): groups "Take the starter off most often" (5) and "least often" (5), button "Show all 42 coaches"
  (then one list, most often first), toggle "Coached in 2026-27" as in Career records (10 or fewer: one list). Same share: more cases first.
  Note: "Coaches with 25 or more cases. Beyond chance: further from the league, in the seasons that coach worked, than luck usually gives. It is a habit, not a grade."
  Then **"Does taking him off help?"**: "We can't see that it does. From a minute after the foul to half-time, teams did about the same either way (+0.3 points, give or take 0.6). Coaches choose whom to take off, so this is not proof. 8% of those taken off and 10% of the others ended up fouling out."
  The words follow the numbers: "about the same either way" only when |diff| <= pm; otherwise "did better" / "did worse" with the number.
- **h3 "Two-for-one"**: "Shoot early enough near the end of a quarter and you usually get the ball back. From 32 to 43 seconds left, going early (with 28 or more to go) was worth about 0.3 points more than waiting (give or take 0.1). Teams did it 28% of the time."
  Note: "Quick shots are often good looks, so the same comparison in ordinary minutes is taken off first. Quarters one to three. The chance comes about once a game for each team." No coach numbers: coaches barely differ.
- **h3 "Fouling when up three"**: two tiles: "92%" "Won after fouling" "193 cases", "90%" "Won without fouling" "275 cases"; "With 4 to 24 seconds left and the other team on the ball. There are too few cases to tell the two apart. Teams foul less than before: 56% of the time in 2011–15, 27% since 2023-24."
  "too few cases to tell" only while the difference is inside 1.96 standard errors; otherwise "won more often when they fouled / did not foul". The trend sentence only when the last share differs from the first by 10 points or more.
- "How it works" link to `about.html#coaching-decisions`.

## One coach's page
After Timeouts, a card "Early foul trouble": from 25 cases "94%" tile "Starter taken off" with "247 cases, league 82% in the same seasons", chip when marked, and "Within a minute of a second foul in the first quarter. A habit, not a grade."; under 25: "Took the starter off within a minute 9 of 11 times after a
second foul in the first quarter. A percentage is shown from 25 cases." No case: no card. Link "Compare all coaches" -> `coaches.html#co-decisions`.

## Words
Never "good", "bad", "smart", "mistake", "should", "will", "proven". No green or red. Wording neutral about the coach ("this coach"); names through the index the page already has.

## About
Entry `#coaching-decisions` right after `#coaches` (and in the contents): the three rules in short, who is listed, the mark (linked to `#beyond-chance`), the `check` figures with their period, how stable the habit is, why not third fouls, challenges or earlier seasons, what is not seen (injuries, tiredness, who comes on,
why the coach did it), and that resting is chosen, so the comparison is not proof. `#coaches` links to it. Its test compares the figures with `check` and is skipped once a later season is finished. CLAUDE.md: phase list, pages, data files, a rollover line. `superpowers/feature-ideas.md`: shipped.
