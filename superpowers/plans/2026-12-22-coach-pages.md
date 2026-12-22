# Coach pages: design and plan

**Goal:** every head coach since 2007-08 gets a page: career record first, style of play below. A list page ranks all
coaches and answers "does changing coach help?".

**Decided by the user:** career record first, style below. Everything else here is our call.

**Non-goals:** careers before 2007-08 or outside the Euroleague (say so on the page), assistant coaches, a score
rating how good a coach is, end-of-game timeouts (possible follow-up).

**Approaches considered:** (1) keep the game-header names and match spellings: starts in 2015-16, 96 blank games.
(2) *Chosen:* the league's v2 game stats, which give a stable coach code for both teams of every game since 2007-08;
one source for the whole site, so the spelling-matching code goes away. (3) Both side by side: two identities to keep in sync.

## Global constraints

- Worktree `.claude/worktrees/coaches`, branch `feat/coach-pages`. Python: `../../../.venv/Scripts/python.exe`.
- No hardcoded season years in pipeline scripts (`tests/test_no_hardcoded_season.py`); use `season_config`.
- Data files are rewritten only when their bytes change (`build_onoff.write_if_changed`).
- Player names go through `docs/names.js`; logos through `docs/team-logos.js`; follow `docs/timeouts.html/.js/-core.js`
  for page structure. Text colours use `--text-*` tokens. Tap targets at least 44px high on phones, no sideways page scroll at 390px.
- Plain wording on the page: say what a number means; no jargon without an explanation; no overclaiming.
- `fetch_coaches.py --all` is running in this worktree and rewrites `data_cache/coaches_*.json` season by season (oldest
  first). Do not run it, stop it, or edit those files. An entry without `ka` is an old one, not yet replaced.
- Do not touch `analysis/`. Do not push. Commit messages end with `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- Slow commands: split test suites into parts run at the same time.

## Data already in place

- `data_cache/coaches_{S}.json`: `{gamecode: {ka, kb, ca, cb}}`; A = home, B = away; codes and "SURNAME, FIRST" names.
- `data_cache/coach_people.json`: `{code: {name, country, born}}`.
- `data_cache/player_games_{S}.csv` (read with `player_games.DTYPES`): one row per player-game with date, phase
  (RS, TS, PI, PO, FF), team, opp, home, won, team_pts, opp_pts, starter, minutes and the box score.

## Task 1: backend

**Identity (`coaches.py`).** Replace the spelling matching with codes. Keep `load_season(season, cache_dir)`; add
`ALIASES` (code -> code, for a person with two codes; empty until the data shows one), `canonical(code)`,
`display_name(raw, code)` ("First Last" with sensible capitals, `DISPLAY_NAMES` by code for exceptions such as TJ Parker,
taking over the reviewed names now in the file), `coach_names(cache_dir)` -> {code: display name}, and
`duplicate_names(...)` listing codes that share a normalised name. Delete what nothing uses any more, with its tests
(`resolve`, `key_map`, `coach_report`, `COACH_FIRST_SEASON`, `--coach-report`, ...).

**Timeouts (`timeouts.py`, `build_timeouts.py`).** Rows are keyed by code (`coach` = code, `name` = display name), all
seasons. The default run rebuilds only the current season and the index; `--all` every season. Drop
`coach_first_season`. League numbers must not change: check `league_all`, `ato_all` and `ice_all` are identical before and after.

**`coach_pages.py` (pure functions) and `build_coaches.py`** (Phase 2 in `refresh_all.py`, after `build_timeouts.py`;
output `docs/data/coaches/`). Raise a clear error if a season has no coach data; count and print games with an unknown coach.

`{code}.json`:
```
{code, name, country, born, first, last, active, teams: [codes, first to last],
 career: {gp, w, l, margin, rank_w, rank_pct, po_w, po_l, ff, finals, titles},
 seasons: [{season, team, gp, w, l, margin, po_w, po_l, finish, took_over, left, before}],   newest first
 splits: {home: [gp, w], away: [gp, w], close: [gp, w], RS/TS/PI/PO/FF: [gp, w]},
 rivals: [{code, name, gp, w}],     4+ meetings, most meetings first, at most 15
 style: null | {gp, metrics: {key: {v, lg, z, pct}}},
 changes: [entries of bounce.changes where he is `new` or `old`]}
```
- `active` = coached in the latest season with games. `margin` = average points margin. Playoffs (`po_*`) = phases PO and FF; play-in is separate.
- `rank_w` among all coaches; `rank_pct` among coaches with 100+ games, else null.
- `close` = decided by 5 points or fewer, or in overtime.
- `finish` = the furthest stage of games he himself coached that season: `title`, `final`, `ff`, `po`, `pi`, `ts`, `rs`.
  The final is the FF game between the winners of the first two FF games (by date, gamecode); `ff`/`finals`/`titles` in career count these.
  Known champions to test against: 2007 CSK, 2011 OLY, 2013 TEL, 2015 CSK, 2020 IST, 2023 PAN, 2024 ULK; no champion in 2019.
- `took_over` = the team's first game that season had another coach; `left` = its last game so far had another coach; `before` = the team's games before his first.

Style, from team-game totals (possessions = FGA + 0.44 FTA − OREB + TOV, averaged over the two teams; game minutes =
team player minutes / 5): `pace` (possessions per 40 min), `ortg`, `drtg`, `fg3_rate` (3PA/FGA), `ast_rate` (AST/FGM),
`tov_rate` (TOV per possession), `oreb_rate`, `fta_rate` (FTA/FGA), `pf_rate` (fouls per possession), `rotation`
(players with 10+ minutes), `bench` (share of minutes by non-starters). For each: `v` = his average over games, `lg` =
the league's average over the same seasons weighted by his games, `z` = game-weighted mean of (team-game value − that
season's league mean) / that season's standard deviation across team averages, `pct` = share of the other ranked
coaches he is above (0–100, on `z`). Needs 30+ games, else `style` null; ranked = the same 30+.

New-coach bounce (`bounce` in the index), window N = 8:
- Adjusted margin of a team-game = margin + the opponent's average margin that season ∓ half the league's home edge
  that season (home edge = mean home margin).
- A change: consecutive spells of different coaches at a team in one season, after dropping stand-in spells under 4 games;
  8+ games by the old coach's last spell and 8+ by the new one's. `pre` = old coach's last 8, `post` = new coach's first 8.
- Expected `post`: similar teams that did not change coach at that point. Every split with 8 games each side before a team-season's first
  change (all splits when it never changed; stand-ins under 4 games ignored; never the changed team-season itself), whoever coaches the 8
  games after it: keeping only teams that kept their coach all season would leave out those that did not recover. Weighted by a Gaussian kernel on `pre` (sd 2), season-to-date adjusted margin (sd 2) and games played (sd 6). Same for win share.
- `bounce`: `{n, window, pre, post, expected, diff, se, w_pre, w_post, w_expected, changes: [{season, team, old, new (codes),
  old_name, new_name, pre, post, w_pre, w_post, expected}]}`, `diff` = mean(post − expected), `se` = bootstrap over team-seasons of both groups (2,000 draws, fixed seed).

`index.json`: `{season, seasons, min_rank: 100, min_style: 30, coaches: [{c, n, t: teams, f, l, gp, w, l_, m, pw, pl, ff,
fi, ti, a}], current: {TEAM: code of the coach of its latest game this season}, playing: [teams of `season` with games left], bounce}`, coaches by wins. (`l` = last season, `l_` = losses.)

Remove files of codes that no longer exist. Add tests for every rule above on small made-up frames, plus real-data tests for
champions. Wire `refresh_all.py`; make `refresh_data.yml` commit `data_cache/coach_people.json`. `fetch_coaches.py` is already
rewritten: replace its old tests (incremental, an entry without `ka` is refetched, 429 waits for Retry-After, blanks only refetched in the
current season, people merge).

## Task 2: frontend

`docs/coaches.html` + `coaches.js` + `coaches-core.js` (pure, Node-tested); nav entry "Coaches" in the Teams group; coaches in
the nav search (label, detail "Coach · OLY · 2010–2026", href `coaches.html?code=`; the search still works if the coach
index fails to load).

*No `?code`:* title; sortable table (coach with logos, seasons, games, W–L, win %, margin, playoff W–L, Final Fours, titles),
filters: minimum games (default 50), current coaches only; then the card **"Does changing coach help?"**: the answer in one sentence chosen
from the data (no measurable difference when |diff| < 2 se), the three numbers (before, after, what similar teams did without a
change), and the changes list sorted by post − expected with the five largest each way shown and the rest behind a button.

*With `?code`:* 1. header (name, country, age, teams, tiles: wins–losses, win %, playoff record, Final Fours, titles, rank in
wins). 2. Season table (season, team, W–L, win %, margin, playoff W–L, finish in words; a note when he took over or left
mid-season). 3. Splits. 4. Record against other coaches (linked). 5. **Style**: each metric as a bar from the league average,
with his value, the league's, and "higher than N% of coaches"; no good/bad colour except ratings. 6. Timeouts: his Timeout edge and
after-timeout edge through `TimeoutsCore.coachRows`, with its sample size, linking to Timeouts. 7. Coaching changes he was part of. Note: records are
Euroleague games since 2007-08; the league credits its listed head coach, who can be missing on the night. Unknown code: friendly message with a link to the list.

Links to coach pages: Timeouts coach names; the Team page header ("Coach: X", from the index: the coach of the team's latest game;
export `current: {TEAM: code}` in the index for this). Remove the "names from 2015-16" notes on Timeouts.
`about.html`: a Coaches entry and method section, and the Timeouts coach text; `CLAUDE.md`: pages, files, phases.
