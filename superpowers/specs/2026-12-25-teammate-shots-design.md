# Better shots for teammates (On/Off page)

Approved by the owner on 2026-12-25 ("go with your picks and merge when clean"). Question: do teammates get better shots when a player is on court?
A check on all 20 seasons came first. Whether teammates *make* more than expected is noise (next-season correlation 0.00). *Shot quality* has a small real effect: weak in one
season (0.20, 0.18 after a change of club), clearer over careers. So: careers only, shot quality only.

## Approaches
- Season by season on the On/Off table: rejected, noise. A new page or a ranking: rejected, the effect is small and a ranking would oversell it. One career card under the chosen player's results: chosen.
- All players and shared lineups in one regression (ridge): gives largely the same names (r 0.9 with the simple number) and is hard to explain. Each teammate against himself: chosen.
- Rebuilding every season on each run: impossible in CI, which has lineups for the current season only. Small committed totals per season: chosen (like `data_cache/roles_{S}.json`).

## Numbers (`teammate_shots.py`, no file I/O)
- Shots: field goals of the shot file with xPTS (`build_shot_quality.load_season` + `season_xpts`, stored constants), joined to the play-by-play lineup row on
  gamecode, NUM_ANOT = NUMBEROFPLAY, action and shooter code. A shot counts when both teams have five known players (names -> codes) and it is not in garbage time (same rule and code as the
  other lineup numbers: `lineup_utils` / `garbage_time`). All phases count. Annulled games count, as in the lineup data.
- For player p, club t, season s: the shots of his teammates (never his own) in the games where he was on court for at least one of the club's counted shots. `on` = he was on court.
  Each shooter is compared with himself: within shooter, x~ = x - mean, on~ = on - mean; w = sum(on~^2), a = sum(on~ * x~), b = a / w.
  Residual e = x~ - b on~; per game the score sum(on~ e); v = sum over games of score^2 times G/(G-1).
  Same a for being at the rim and for being a three (0/1 instead of xPTS), and for points above xPTS (used only by `check`; a and v).
- A club-season enters only with 150+ such shots with him on court and 150+ without.
- Career: lift = sum a / sum w, se = sqrt(sum v) / sum w, over all club-seasons. Shown per 50 shots: `d` = 50 x lift, `r` = 50 x 1.96 x se. Zones: share on minus off, `rim`, `three`, `mid` = -(rim + three).
- Listed: 2,000+ shots with him on court and 2,000+ without, in the club-seasons that entered.
- Mark: Benjamini-Hochberg at 5% over the listed players, with `shot_quality.mark_beyond` (pts = lift, xpts = 0, var = se^2). Not a second copy of the rule.
- `check`, from completed seasons only (About quotes it), per 50 shots: from, to, listed, marked, up (marked above zero); `bar` = the same test with 3,000 instead of 2,000: {min, listed, marked};
  `spread` = the real spread between the listed players, sqrt(max(0, var(lift) - mean(se^2))); `season_r` {quality, new_club, making}: [r, pairs] between a player's consecutive seasons, club-seasons with 300+ and 300+;
  `fade`: club-seasons (300+/300+) of players whose career before that season was listed and above its luck range: {n, players, then, now, again, all_above} (as in the scoring clock's `fade`).
  Expected from the probe: 295 listed, 20 marked, 17 up; bar 3,000: 189 and 13; spread 0.4; season_r quality 0.20 (1,406 pairs), new club 0.18 (417), making 0.00; fade 97 seasons of 34 players, +1.1 then +0.6,
  67% above zero against 58%. All seasons: 311 listed, 20 marked: up Teodosic (+2.0 +-0.6, 7,754 and 5,978 shots, rim +4 points, threes -1), Tunceri, Cordinier, Dubljevic, Howard, Micic, Pangos, Biberovic, Davies,
  Campazzo, S. Rodriguez, Ayon, Heurtel, N. Calathes, Spanoulis, Voigtmann, Papanikolaou; down Radosevic, A. Jackson, Birch.

## Data
- `data_cache/teammate_shots_{S}.json`, one per season, committed: totals per player and club (n on, n off, games, w and per measure a, v), enough for everything above; the workflow adds the current one like `roles_{S}.json`.
- `docs/data/teammate_shots.json`: `{season, listed, min, marked: [[code, name, 1 or -1]...] by name, check, players: {code: {d, r, on, off, rim, three, mid, beyond?}}}`. `d`, `r` 1 decimal; zones in percentage points, 1 decimal.
- `build_teammate_shots.py`: the default run makes the current season's totals from its lineup file and reads the others; `--all` (local, parallel) makes every season; `--lineups DIR` = where `pbp_lineups_{S}.csv` are
  (default the cache dir). `--all` is needed after `build_lineups.py --all`, `build_shot_quality.py --all`, a change of the garbage-time rule or of this method.
- Deterministic, rewritten only when bytes change (`write_if_changed`). A completed season without totals (default) or without its sources (`--all`): exit 1, nothing written. The current season without games:
  built without it. The current season with a missing source, under 80% of its shots matched to ten players, or any unforeseen error: message, old files kept, exit 0.
- Phase 2, right after `build_scoring_clock.py` (needs `build_lineups.py` and `build_shot_quality.py`).

## Card (`docs/teammate-shots-core.js` without DOM, drawn by `onoff.js`)
In its own element `#teammates` below `#oo-content`, `oo-card` style. It follows the chosen player, not the season, club, filters or the garbage-time switch. The page draws first and reads the same without the file
(no card). A link with `#teammates` scrolls to it once drawn, and choosing something else keeps working (`syncUrl` drops the hash).
- Title "Better shots for teammates"; sub-line "Career, all seasons since 2007-08. Garbage time is always left out."
- Main line: "+2.0 expected points per 50 teammate shots" with "luck alone: about ±0.6" and, when marked, the `Beyond chance` chip linked to About. Then: "Fifty shots is roughly what his teammates take in 40 minutes with him."
- Unmarked: "This could be luck." when |d| <= r as printed; when outside: "That is outside the luck range, but among 311 players about 1 in 20 land outside by luck alone, so only the clearest cases are marked."
- "Where the change comes from (share of teammates' shots)": At the rim, Threes, Mid-range, each as "+4 pts", whole percentage points, minus sign; 0 as "0 pts". Rounded so the three add up to zero is not needed; never "-0".
- "Based on 7,754 teammate shots with him on court and 5,978 without."
- Fold-out "20 of 311 players are marked Beyond chance" -> two lists by name, "Teammates got better shots" and "Teammates got worse shots", links to `onoff.html?code=X#teammates`. No numbers, no ranking. None marked: no fold-out.
- Note: "Each teammate is compared with himself, in the same season and club, with this player on court and without him. Expected points come from where a shot was taken: how open it was, turnovers, free throws won
  and who else was on court are not seen. This is what happened, not a forecast." + "How it works" link.
- Player not listed: same title and one line "No number for this player: it takes 2,000 teammate shots with him on court and 2,000 without." No fold-out of zones; the marked list may still be shown.
- Never "makes teammates better", "playmaker rating", "will", "skill", "proven".

## About
Entry `#teammate-shots` right after `#on-off` (and in the contents): method in short, who is listed, the mark, the `check` figures with their period, why no single seasons and why not whether shots went in, that marks near the line depend
on the minimum (3,000: 13 marked), how small it is, the fade, coverage (shots that cannot be matched to ten players are left out: a few percent, up to 12% in the first seasons), what is not seen. `#on-off` links to it. Its test compares the
figures with `check` and is skipped once a later season is finished. CLAUDE.md: phase list, pages, data files, rollover step 13. `superpowers/feature-ideas.md`: shipped.
