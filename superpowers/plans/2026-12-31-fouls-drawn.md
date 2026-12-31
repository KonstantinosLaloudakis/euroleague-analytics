# Fouls Drawn Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A page that answers "who draws the most fouls?", by season and career, beside what each player's role predicts and what the fouls lead to.

**Architecture:** `fouls_drawn.py` holds the rules (no files), `build_fouls_drawn.py` writes one JSON per season, one for careers and an index. The page loads the index and one list at a time and works out rates in the browser from sums.

**Tech Stack:** Python with pandas and numpy, vanilla JS, pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-31-fouls-drawn-design.md`

## Global Constraints

- Work only in `C:/Users/klalo/PycharmProjects/pythonProject-totals`, branch `feat/fouls-drawn`. Python is `.venv/Scripts/python.exe`. Do not push. Leave the two untracked `*_fetched.json` files alone.
- No year in a script: `season_config.py` (`BOX_SEASONS` from 2000, `ALL_SEASONS`/`FIRST_SEASON` from 2007, `CURRENT_SEASON`).
- Play-by-play in file order (`pbp_order.in_play_order`), never by NUMBEROFPLAY. Foul codes from `play_codes.FOULS`.
- Minimum for a season: 10 minutes for each game of the club that played most, and 5 games. For a career: 2,000 minutes.
- No "Beyond chance" mark anywhere on this page. The luck range is always written "10.1 ±1.3".
- Words: "draws fouls", "is fouled". Never "flops", "earns", "sells", "protected", "gets the calls", "should", "deserves". "Expected from role" is the column's name. "EuroLeague" is spelled so.
- Pages: targets at least 44 px high on phones, no text under 11 px, no sideways scroll of the page at 360 px, colour never the only sign.
- Reference numbers of separate scripts: `C:/Users/klalo/PycharmProjects/pythonProject/.superpowers/sdd/fouls/reference.txt` (read only; it was made before this code and shares nothing with it).
- Commit messages end with `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.

## Decisions made while planning

- **Free throws, the open point of the spec:** matched by the order of plays, not by clock. Before 2011-12 the feed stamps whole minutes, and later some stamps are seconds off, so a clock rule jumps between seasons. Each trip to the line belongs to one foul.
- **Luck range:** each game against the player's own rate, not the league's. Stored as three sums, so that a career adds up from its seasons.
- **A career's expected figure** = his rate less the minutes-weighted average of his listed seasons' differences, so that the three columns always add up.
- **A career's kinds** come from his seasons with kinds, and only when those hold 2,000 minutes.
- **Games:** the same as on Careers (every row of `player_games_{S}.csv` with minutes).

## Review Focus

1. A traded player: one row for the season, both clubs shown, minutes added (Task 1, Task 3).
2. Minutes missing (`NaN`) in a box-score line that has fouls: the line is left out of minutes and fouls alike, no `NaN` in the JSON (Task 1).
3. The first rounds of a season: nobody listed, the page opens on the last season and `?season=` of the new one says why it is empty (Task 2, Task 3).
4. Search for a player below the minimum, and with accents or small letters: his line with his own numbers and "below the minimum", not "no results" (Task 3).
5. Quick changes of season while a file loads slowly or fails: the last choice wins, and a failed season can be asked for again (Task 3).

---

### Task 1: The rules

**Files:**
- Create: `fouls_drawn.py`, `tests/test_fouls_drawn.py`

**Interfaces:**
- Consumes: `player_games_{S}.csv` frames (`player_games.DTYPES`), one game's play-by-play frame in file order with `PLAYTYPE`, `CODETEAM`, `PLAYER_ID`, `MARKERTIME`.
- Produces:
  - `KINDS = ('ft', 'off', 'other')`, `ROLE = ('fg2a', 'fg3a', 'ast', 'tov', 'oreb')`, `MIN_PER_GAME = 10`, `MIN_GAMES = 5`, `CAREER_MINUTES = 2000`
  - `game_kinds(plays: pd.DataFrame) -> dict[str, tuple[int, int, int]]`: player code (without the leading `P`) to (all drawn, led to free throws, offensive)
  - `season_rows(pg: pd.DataFrame, kinds: dict[int, dict] | None) -> dict`: the season file without `exp`. `kinds` = `{gamecode: game_kinds(...)}`, None before 2007-08
  - `role_inputs(season: dict) -> (codes: list[str], X: np.ndarray, y: np.ndarray)`: listed players, everything per 40 minutes less the league's rate
  - `fit_role(seasons: list[dict]) -> dict`: `{'b': [const, *ROLE], 'r2': float, 'n': int}`, coefficients rounded to 4
  - `add_expected(season: dict, fit: dict) -> dict`
  - `careers(seasons: list[dict]) -> dict`
  - `fixed(seasons: list[dict], fit: dict) -> dict`, `findings(fixed: dict) -> dict`

**Shapes** (all sums; minutes to 2 decimals, `exp` to 2, `s` to 3):

```
season: {season, games, min, league: {fd, ft, off, other} per 40 (kinds null before 2007-08), inputs: {role: per 40},
         players: [{c, n, t: [clubs, latest first], g, m, fd, s: [sum fd^2, sum fd*m, sum m^2], r: [sums of ROLE],
                    k: [ft, off, other] | null, l: true when listed, exp: per 40 | null}]}   sorted by code
career: {min, players: [{c, n, t, from, to, g, m, fd, s, k | null, km (minutes behind k), exp | null}]}, only 2,000+ minutes
fixed:  {span: {from, to}, kinds: {ft, off, other} shares since 2007-08, fit,
         repeat: {fd, diff, ast, pts, fg3, moved, off: {r, n}}, top: {n, of, now, next, above}}
```

`pts`, `fg3m` and `fg3a` for `repeat` come through `season_rows` as `x: [pts, fg3m]` on each player (fg3a is in `r`). `fg3` compares percentages of seasons with 60 or more attempts. `moved` = seasons with one club each, not the same one.

**The kinds, exactly:**
1. Drop rows of type `IN`, `OUT`, `TOUT`, `TOUT_TV`, `AG`, `FV`. The rest is the list; "rows away" counts in it.
2. Each `OF`, in order, takes the nearest unused `RV` of the other team with the same `MARKERTIME`, at most 4 rows away; when two are equally near, the later one. That `RV` is offensive.
3. A trip = a run of `FTM`/`FTA` of one player; rows that are not free throws, live plays (`timeouts.LIVE_BALL`) or a new `RV` do not end it. For each trip's first shot, go back at most 8 rows and take the nearest unused, not offensive `RV` of the same player. Stop without a match at another player's free throw, or at a live play or another `RV` whose `MARKERTIME` differs from the candidate's.
4. `other` = box-score `fd` − ft − off. When it would be negative for a player in a game, his kinds of that season are null.

- [ ] **Step 1: Write the failing tests.** Small frames written out in the test:
  - `test_an_offensive_foul_takes_one_drawn_foul`: two `RV` at the same clock beside one `OF` give `off == 1`; an `RV` of the same team or at another clock gives 0; five rows away gives 0.
  - `test_a_trip_belongs_to_one_foul`: two `RV` of one player and one trip give `ft == 1`; the and-one order `LAYUPMD, CM, RV, FTM` gives 1; `RV` at 10:00 and `FTM` at 09:00 give 1; `RV` at 02:08 and `FTM` at 02:09 give 1; a technical shot by a teammate gives 0; `RV 00:09, CM, RV 00:04, FTM 00:04, FTM 00:04` gives 1.
  - `test_a_traded_player_has_one_row`: two clubs, `t` latest first, minutes and fouls added.
  - `test_a_line_without_minutes_counts_nowhere`: `minutes` NaN with `fd` 3: totals without it, `json.dumps(..., allow_nan=False)` works.
  - `test_the_minimum`: 38 games of the busiest club give `min == 380`; 379.9 minutes are not listed, 380 are; 4 games are never listed.
  - `test_a_game_without_plays_hides_the_kinds`: `k is None` for its players only, `fd` unchanged.
  - `test_careers_add_up`: `s`, `m`, `fd` are the seasons' sums, unlisted seasons included; rate − `exp` equals the minutes-weighted difference of the listed seasons; `k` null under 2,000 minutes with kinds.
  - `test_findings_say_only_what_holds`: `top.next` below half of `top.now`, or `above` under 90% of `n`, drops that sentence; `r2` outside 0.2 to 0.6 drops the role sentence; no finished season gives `{}`.
- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_fouls_drawn.py -q`. Expected: FAIL, no module `fouls_drawn`.
- [ ] **Step 3: Implement.** `fit_role` is `np.linalg.lstsq` with a constant. The findings, figures filled in from `fixed`:
  - `lasts`: "Drawing fouls lasts. The five highest of each season were {now} fouls per 40 minutes above the league. Those listed again the next season were still {next} above."
  - `role`: "Role explains only part of it. How much a player shoots, passes, loses the ball and rebounds in attack accounts for about {r2 as whole %} of the differences between players."
  - `kinds`: "About {ft}% of these fouls bring him free throws and {off}% are offensive fouls by the opponent. The rest bring neither (since 2007-08)."
- [ ] **Step 4: Run the tests.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: rules for fouls drawn, by kind and against the role`

---

### Task 2: The data and the pipeline

**Files:**
- Create: `build_fouls_drawn.py`, `tests/test_build_fouls_drawn.py`, `docs/data/fouls_drawn/*.json`
- Modify: `refresh_all.py` (step `'Fouls Drawn'`, "Counting who draws fouls", right after `build_team_fouls.py`; the folder in both lists of PHASE 5 where `possession_starts` stands), `tests/test_pipeline_order.py`, `tests/test_season_fences.py` if it asks for it, `superpowers/reference/players.md` (section "Fouls Drawn": shapes, rules, failure, when to run `--all`)

**Interfaces:**
- Consumes: Task 1; `build_team_fouls.read_json`, `games_on_disk`, `season_numbers`, `current_finished`; `build_lineups.pbp_source`; `build_onoff.write_if_changed`; `build_possession_starts.is_open`.
- Produces: `docs/data/fouls_drawn/{S}.json`, `career.json`, `index.json` = `{seasons (with at least one listed player, newest first), all (every season with a file), open, fit, fixed figures, findings: {lasts, role, kinds}}`; `python build_fouls_drawn.py [--all] [--out D] [--cache-dir D] [--jobs N]`.

- [ ] **Step 1: Write the failing tests.** With small files in `tmp_path`:
  - default run: only the current season, `career.json` and `index.json` change; `fit` and the fixed figures stay as on disk; careers come from the season files on disk plus the new one.
  - a second run writes nothing.
  - current season without play-by-play, unreadable, or with fewer games than the file on disk: exit 0, a message, old files byte for byte.
  - a finished season without box scores, or with box-score and play-by-play fouls more than 1% apart: `--all` exits 1 and writes nothing.
  - offensive fouls drawn above the season's `OF` rows: the same.
  - no listed player yet: the season is in `all`, not in `seasons`.
  - no index on disk: the default run writes one with empty fixed figures and says that `--all` is needed.
  - the real files: every player's `k` adds up to `fd`; `off` never above the season's `OF`; free throws' share between 43% and 53% in every season; listed 180 in 2025-26 and 417 careers on the day of the build (the current season's counts are not pinned).
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement** in the form of `build_team_fouls.py`, then run `--all` and the default run twice. Expected: under 60 seconds and under 20 seconds; the second default run changes 0 files; no file above 80 KB.
- [ ] **Step 4: Compare with `reference.txt` by a script** and put the result in the report: per 40 minutes and luck of the twelve season and eleven career lines (within 0.02), expected and difference (within 0.1), listed counts per season, r 0.74 and 0.65, 80 of 125 with 4.36 and 3.2, matched offensive fouls (within 0.5 points), free throws' share (within 2 points of the reference in every season). Explain every miss; do not adjust the rules to hide one.
- [ ] **Step 5: Run** the tests of this task, `test_pipeline_order.py`, `test_season_fences.py`, `test_no_hardcoded_season.py`, `test_repo_layout.py`, `test_play_order.py`. Expected: PASS.
- [ ] **Step 6: Commit** `feat: the numbers behind Fouls Drawn`

---

### Task 3: The page

**Files:**
- Create: `docs/fouls-drawn.html`, `docs/fouls-drawn.js`, `docs/fouls-drawn-core.js`, `tests/js/fouls-drawn-core.test.js`, `tests/js/fouls-drawn-page.test.js`, `tests/test_fouls_drawn_page.py`
- Modify: `docs/nav.js` (Players menu, between Shot Quality and How Players Age; "Fouls Drawn", "Who gets fouled most, and how", words `fouls foul fouled free throws line offensive charges drawn`), `tests/js/nav.test.js`, `docs/the-bonus.js` (a line beside "How it works": "Who draws the most fouls: Fouls Drawn"), `docs/player.html` and `docs/player.js` (a hero link like `hero-shots`, for players in `career.json`), `tests/test_since_texts.py` if it asks for it

**Interfaces:**
- Consumes: the files of Task 2; `PlayerLinks`, `PlayerNames.matches`, `ClubLinks`, `TeamLogos`, `ErrorState`, `fetchJSON`, `seasonLabel`.
- Produces: `FoulsDrawnCore` = `{ rates, luck, listRows, sortRows, findPlayers, parseParams, buildQuery, careerLine }`, no DOM.
  - `rates(p) -> {per40, exp, diff, ft, off, other}` (null where unknown; a career's kinds over `km`)
  - `luck(p) -> number | null`: with `r = fd/m`, `v = s[0] - 2*r*s[1] + r*r*s[2]`, `1.96 * sqrt(v * g/(g-1)) / m * 40`; null under 5 games
  - `parseParams(search, index) -> {season: number | 'career', sort, asc, q}`; unknown values fall back to the newest listed season and per 40 minutes
  - `careerLine(p) -> string`: "Fouled 8.2 times per 40 minutes, career"

**Page, top to bottom:** title and subtitle with a link to About; the findings that exist, one paragraph each; season menu ("Careers" first, then the seasons; "so far" on the open one) and search box; the table; the note; links to The Bonus and About.

**Table:** rank, player (club logos, name), Per 40 min with "±" below, Difference, Expected from role, Fouls drawn, Minutes, then per 40: Free throws, Offensive fouls, Neither. All numbers sort; it opens on Per 40 min, highest first. Under 640 px only rank, player, Per 40 min and Difference show, the rest after "More columns" (`aria-pressed`, as in `shotquality.html`). 50 rows, then a "Show all 180" button. Before 2007-08 the three kinds are not shown at all, with one sentence saying why. A career with earlier seasons shows its kinds with "since 2007-08" in the note.

**The note:** "Listed: at least {min} minutes. Expected from role: what players with similar shots, assists, turnovers and offensive rebounds draw on average. This says how often he is fouled, not why. His style, his strength and how referees see him all play a part, and the numbers cannot separate them."

**Search:** filters as you type. A player of the season below the minimum shows in a second list, "Below the minimum of {min} minutes", with his numbers but no rank. For careers without a hit: "No career of 2,000 minutes or more by that name since 2000-01."

- [ ] **Step 1: Write the failing JS tests.** Core: Hifi 2025-26 from the real file gives `per40` 10.05 and `luck` 1.33 (both within 0.01); `per40 - exp === diff`; nulls sort last in both directions; ties by name; `luck` null at 4 games; `parseParams('?season=2003&sort=ft')` falls back to per 40 (no kinds then). Page (`page-harness.js`): each point of Review Focus 1, 3, 4 and 5; index missing gives `ErrorState`; one season failing leaves the menu usable; a name with markup is escaped; the address follows the choices; `aria-sort` on one column only; none of the forbidden words in the page's files.
- [ ] **Step 2: Run** `node --test tests/js/fouls-drawn-*.test.js`. Expected: FAIL.
- [ ] **Step 3: Implement,** in the visual form of `the-bonus.html` and the table of `shotquality.html`.
- [ ] **Step 4: Python page test** like `tests/test_home_court_page.py`: scripts in order, the menu entry, the three links. Run both, `tests/js/nav.test.js`, the player page's and The Bonus' tests. Expected: PASS.
- [ ] **Step 5: Look at it** in a browser at 360, 820 and 1280 px, with every host but 127.0.0.1 blocked: this season, 2025-26, 2003-04, Careers, a search, More columns, Show all. No console error, no sideways scroll. Screenshots go to the report.
- [ ] **Step 6: Commit** `feat: Fouls Drawn`

---

### Task 4: About, notes and final checks

**Files:**
- Create: `tests/test_about_fouls_drawn.py`
- Modify: `docs/about.html`, `superpowers/reference/frontend.md`, `superpowers/reference/season-rollover.md`, `superpowers/feature-ideas.md`, `superpowers/ui-ux-backlog.md`

- [ ] **Step 1: Write the failing test:** section `id="fouls-drawn"` in the contents and the page list; every figure it quotes equals `index.json`, `career.json` or a finished season's file.
- [ ] **Step 2: Write the section:** what the page shows; the minimum; what the luck range is; expected from role and what goes into it; how lasting it is beside assists, points and three-point percentage; the three kinds and how they are recognised; the limits, all four of the spec (starts in 2000-01 and what is missing; about one foul in twenty missing in the first two seasons; fouled shots are not counted as attempts; offensive fouls rose around 2016-17); why there is no "Beyond chance" mark; no claim about why or about referees.
- [ ] **Step 3: Notes:** the page and its parameters in `frontend.md`; after a final: run `--all` (`season-rollover.md`); the feature in `feature-ideas.md` and `ui-ux-backlog.md` as built, not published.
- [ ] **Step 4: Full checks:** the whole Python and JS suites; `build_fouls_drawn.py` in a copy without `data_cache/fiba` and `data_cache/suproleague`; `git diff --stat origin/main` shows only this feature's files. Expected: all pass, same output files.
- [ ] **Step 5: Commit** `docs: Fouls Drawn on About and in the notes`
