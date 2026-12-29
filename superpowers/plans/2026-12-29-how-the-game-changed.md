# How the Game Changed Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A page that tells in seven short parts how EuroLeague basketball changed since 2000-01, and ends in a table of league averages for every season.

**Architecture:** `league_history.py` (pure functions) turns official team totals, playing time and `pace.json` into one row per season, and the rows into findings. `build_league_history.py` writes them to `docs/data/league_history.json` in the nightly refresh. The page draws that file; it works out no number of its own.

**Tech Stack:** Python/pandas, vanilla JS, Plotly (CDN), pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-29-how-the-game-changed-design.md` (approved 2026-12-29, binding; read it whole)

## Global Constraints

- Games: phases `RS` and `TS` only (`game_pace.REGULAR_PHASES`). Rates are sums over the season, not averages of games.
- Every number in a sentence comes from the data. A finding has a condition; when it fails, a neutral title and sentence take its place.
- Findings compare completed seasons only. The season being played is an open dot labelled "so far", and its table row says so.
- A rule change is given as a date, never as a proven cause.
- No figure on another page changes except the three-point share on Seasons.
- A completed season with missing data stops the build (exit 1, nothing written). The season being played may be thin or empty.
- A year in Python stands in a named constant (`tests/test_no_hardcoded_season.py`).
- Text: plain, short English; "EuroLeague". Text at least 12px; no sideways page scroll at 360px; everything put into HTML escaped.
- No requests to the league. Never stage `*_fetched.json`. No push or merge: the owner decides.
- Branch `feat/how-the-game-changed`, in a worktree, from `main` if it has the early seasons by then, else from `feat/early-seasons`. Task 1 also commits this plan and the spec.
- Subagents: `sonnet` for building, fixing and task reviews; `opus` for the one final review.

## Review Focus

1. **The summer between two seasons, and the first round.** `CURRENT_SEASON` has no games, or a handful: no "so far" dot or row without games, no division by zero, the same findings as before. (Task 1)
2. **The night after a final.** 2026-27 becomes the last completed season and every sentence is written anew from other numbers. A finding that no longer holds must turn neutral, title included. (Task 1)
3. **`pace.json` older or newer than the box scores.** The daily replay job rewrites it after this file is built. Tests on real files compare the current season only when both count the same games. (Task 1)
4. **Plotly blocked or slow (ad blocker, bad connection).** The sentences and the table still show; only the charts are missing. (Task 3)
5. **A 360px phone.** Seven parts of charts and an 18-column table: the table scrolls inside its card with the season in place, the page does not. (Task 3)

---

### Task 1: The numbers and the findings

**Files:** Create `league_history.py`, `build_league_history.py`, `tests/test_league_history.py`, `tests/test_build_league_history.py`, `docs/data/league_history.json`. Modify `refresh_all.py` (a step after `build_seasons.py`; the file in the `--commit` list), `tests/test_pipeline_order.py`, `seasons.py` (`_shown` becomes `shown`, used here too).

**Interfaces, produces:**
- `league_history.season_rows(pg, totals, pace_league, current) -> list[dict]`, oldest first. `pg` = player-games (`season gamecode phase team player_id minutes team_pts`), `totals` = `team_totals.frame(...)`, `pace_league` = `league` of `pace.json`. Raises `ValueError` for a completed season with a gap.
- A row: `s` season, `gp` games, `pts`, `pace`, `ortg`, `fg2`, `fg3`, `ft`, `sh3`, `ftr`, `reb`, `ast`, `astp`, `tov`, `tovp`, `stl`, `blk`, `pf`, `n30`; 3 decimals.
- `league_history.scoring_split(a, b) -> float`: the share (0 to 1) of the points change from row `a` to row `b` that is efficiency: `ln(ortg_b/ortg_a) / (ln(ortg_b/ortg_a) + ln(pace_b/pace_a))`.
- `league_history.findings(rows) -> dict` of the completed rows: `{'lede': str, 'parts': {key: {'title', 'text', 'note'}}}`, keys `threes scoring pace shooting line assists stars`; `note` may be None.
- `docs/data/league_history.json`: `{"current": season being played with games, or null, "line_moved": 2010, "rows": [...], "lede": ..., "parts": {...}}`

**How each number is made** (sums over the season's team-games `n`; `FGA` = twos + threes tried)

| Key | Formula |
|---|---|
| `pts` `reb` `ast` `tov` `stl` `blk` `pf` | sum / n |
| `fg2` `fg3` `ft` | 100 × made / tried |
| `sh3`, `ftr` | 100 × threes tried / FGA, 100 × free throws tried / FGA |
| `astp` | 100 × assists / baskets made |
| possessions | FGA + `game_pace.FTA_WEIGHT` × FTA − OREB + TOV |
| `ortg`, `tovp` | 100 × points / possessions, 100 × TOV / possessions |
| `pace` | mean over games of (mean possessions of both teams × 40 / (40 + 5 × overtimes)) |
| overtimes | from the larger of the two teams' summed player minutes `m`: `max(0, round((m/5 − 40) / 5))` |
| `n30` | player-games with `minutes >= 30` / n |

`pts`, `pace` and `ortg` are replaced by `pts_per_game`, `pace` and `ortg` of `pace.json` for every season it has. A completed season from `FIRST_SEASON` on that it lacks is a gap; the season being played then keeps the formula's values.

- [ ] **Step 1: Failing tests** in `tests/test_league_history.py`, on a hand-made season of two games (one with an overtime, one `PO` game beside them that must not count): every key of the row against a value worked out by hand; `pace` of the overtime game divided by 45 minutes; `n30` with one player at exactly 30. A completed season with a team-game without totals raises `ValueError` naming the season and the game; in the current season that game is left out, both teams. A current season without games gives no row.
- [ ] **Step 2:** Run them, see them fail, write `season_rows`, see them pass.
- [ ] **Step 3: Failing tests for the findings.** `F` = first, `L` = last completed row, `low` = the completed row with the smallest value. Numbers are written with `shown` (one decimal, as `toFixed`). One test per key with the condition true and one with it false; one where only the current season differs and nothing may change; one with a single completed season.

| Key | Condition | Title | Text |
|---|---|---|---|
| `threes` | L.sh3 > F.sh3 | The three-point era | Threes grew from {F}% of all shots in {F season} to {L}% in {L season}. |
| `scoring` | F.pts > low < L.pts | Scoring: down, then up | Teams scored {F} points a game in {F season}, {low} in {low season}, the fewest of any season, and {L} in {L season}. |
| `pace` | F.pace > low < L.pace | Slower, then faster again | Teams had {F} possessions per 40 minutes in {F season}, {low} in {low season}, the fewest of any season, and {L} in {L season}. |
| `shooting` | fg2 and ft higher, tovp lower | Better shooting, fewer mistakes | Two-pointers went in {F}% of the time in {F season} and {L}% in {L season}, free throws {F}% and {L}%. Turnovers fell from {F} to {L} per 100 possessions. |
| `line` | L.ftr < F.ftr | Fewer trips to the line | Teams tried {F} free throws per 100 shots in {F season} and {L} in {L season}. |
| `assists` | L.astp > F.astp | More baskets come from a pass | {F}% of baskets came with an assist in {F season}, {L}% in {L season}. |
| `stars` | L.n30 < F.n30 | Stars play less | A team had {F} players a game with 30 minutes or more in {F season}, and {L} in {L season}. |

Neutral titles, in the same order: Threes; Scoring; Pace; Shooting and turnovers; Free throws; Assists; Long minutes. Neutral text: `{Label}: {F} in {F season}, {L} in {L season}.` with the labels Threes, share of all shots / Points a team a game / Possessions per 40 minutes / Two-point percentage / Free throws tried per 100 shots / Baskets with an assist / Players a team a game with 30 minutes or more (percent signs where the number is a percentage). "Lower" and "higher" compare the shown numbers.

Notes:
- `threes`, when `sh3` fell in `LINE_MOVED` (2010) and a later completed season is above the one before it: `The three-point line moved from 6.25 m to 6.75 m for 2010-11. Threes fell from {2009}% to {2010}% of shots that season and were back above the old level in {first such season}.` Otherwise only the first sentence.
- `scoring`, when the condition holds and the split from `low` to `L` lies between 0.05 and 0.95: `About {split to the nearest 10}% of the rise since {low season} is better scoring per possession; the rest is more possessions.` Otherwise None.
- `assists`, always: `Part of the rise may come from scorers giving assists more freely. The box scores cannot tell the two apart.` (neutral case: None)

`lede`, when `threes` and `assists` both hold: `From {F season} to {L season}, threes went from {F}% to {L}% of all shots, and baskets with an assist from {F}% to {L}%.` Otherwise: `League averages of every EuroLeague season since {F season}.`

- [ ] **Step 4:** Write `scoring_split` and `findings`. Test the split: pace unchanged gives 1, `ortg` unchanged gives 0, and swapping the two changes gives one minus it.
- [ ] **Step 5: The builder.** `build_league_history.main(argv) -> int` with `--cache-dir`, `--data-dir`, `--out`, reading through `page_data.load_games` (`BOX_SEASONS`), `team_totals.frame` and `pace.json`, writing with `write_if_changed`. Tests in a temporary folder: a gap in a completed season gives exit 1 and leaves the old file as it was; a broken current season exits 0 with a warning; a second run writes nothing.
- [ ] **Step 6: Real files** (in `tests/test_build_league_history.py`): one row for each of `COMPLETED_BOX_SEASONS`, no missing number; `pts`, `pace`, `ortg` equal `pace.json` for the seasons it has (the current one only when `games` agree); the committed file equals a fresh build of the completed rows. For 2017-18 to 2025-26 the formula's own pace is within 0.05 of `pace.json`, for all its seasons within 0.3. Pinned, since these seasons are over (one decimal):

| | sh3 | ortg | fg2 | ftr | astp | n30 | tovp |
|---|---|---|---|---|---|---|---|
| 2000 | 30.1 | 107.6 | 53.2 | 40.8 | 38.3 | 2.2 | 19.5 |
| 2010 | 32.6 | 104.3 | 50.9 | 33.2 | 51.1 | 1.4 | 19.6 |
| 2025 | 41.3 | 116.0 | 55.6 | 30.8 | 61.9 | 0.7 | 16.8 |

Lowest points 2010, lowest pace 2021, split 2010 to 2025 rounds to 70%, threes back above 2009 in 2015.
- [ ] **Step 7:** Pipeline: `build_league_history.py` runs after `calculate_game_records.py` and `fetch_player_games.py` (test in `test_pipeline_order.py`); the file is in the `--commit` list. Run `refresh_all.py`'s step by hand, both suites, commit `feat: league averages of every season`.

### Task 2: One three-point share

The Seasons page counts all games, the new page regular season and Top 16. Seasons changes, by up to half a point. Shot Quality keeps counting every game and says so.

**Files:** Modify `seasons.py` (`trend`), `docs/seasons.js` (`leagueCard` note), `docs/shotquality.js` (caption), `docs/about.html` ("The league that season"), `tests/test_seasons.py`, `tests/js/seasons-page.test.js`, `docs/data/season_pages/*.json`.

**Interfaces, consumes:** `docs/data/league_history.json`, rows `s`, `sh3`.

- [ ] **Step 1: Failing tests.** `trend(...)['fg3_rate']` leaves out a `PO` game; a season with only playoff games has None. On the real files `fg3_rate` equals `sh3` of `league_history.json` for every completed season, as shown. `test_trends_are_those_of_the_pace_and_shot_quality_pages` compares Shot Quality's share with the box scores of every game instead of with `trend` (same tolerance, 0.11).
- [ ] **Step 2:** `trend` takes the shots from `games` (already regular season and Top 16). Rebuild the season pages: only `trend.fg3_rate` may differ, by at most 0.6 (check with a script, put the largest change in the report).
- [ ] **Step 3: Words.** Seasons note: drop `The three-point share counts every game.`; the first sentence names all three numbers. Shot Quality caption: `The share of field-goal attempts that were threes, every game counted, playoffs too.` About: the share is that of the regular season and Top 16. Both suites; commit `fix: the three-point share of a season counts the games pace counts`.

### Task 3: The page

**Files:** Create `docs/how-the-game-changed.html`, `docs/how-the-game-changed.js`, `docs/how-the-game-changed-core.js`, `tests/js/how-the-game-changed-core.test.js`, `tests/js/how-the-game-changed-page.test.js`, `tests/test_how_the_game_changed_page.py`. Modify `docs/nav.js`, `tests/js/nav.test.js`.

**Interfaces, produces** (`window.GameChangedCore`, also `module.exports`):
- `PARTS`: seven `{key, charts: [{field, label, unit}]}` in the order threes, scoring, pace, shooting, line, assists, stars. Fields: `sh3`; `pts`; `pace`; `fg2`, `ft`, `tovp`; `ftr`; `astp`; `n30`
- `headTiles(data) -> [{label, from, to, fromSeason, toSeason}]`: points a game, threes, baskets with an assist, players with 30+ minutes; first against last completed season
- `chartSpec(data, chart, {small}) -> {data, layout}` for Plotly, on a copy of `PLOTLY_THEME`
- `tableRows(data) -> [{season, soFar, cells}]`, newest first; `COLUMNS` in the spec's order

- [ ] **Step 1: Core tests, failing, then the code.** `chartSpec`: completed seasons are one line; the current season is a separate open marker with the text `so far`, joined by a dotted line, and is absent when `current` is null; the hover shows season and one decimal; the chart of `sh3` alone has a dotted vertical line between 2009-10 and 2010-11 labelled `Line moves to 6.75 m`. `headTiles` never uses the current season. `tableRows` on the real file: 18 columns with the season, no `undefined`, `null` or `NaN`.
- [ ] **Step 2: The page.** Head as on the other pages (`<h1>` and title "How the Game Changed", description, preview image tags). Order: lede, four tiles, the seven parts (title, text, chart or charts, note), the table, the notes. Titles and texts come from the file, escaped. The part `pace` ends with a link: `Teams and playoffs: Pace`. Charts have an `aria-label` with the part's text. Look: the cards and trend chart of the Pace page; one colour for the lines.
  Table: "League averages by season", `Regular season and Top 16. Per team a game unless the column says otherwise.`; season cells link through `SeasonLinks`; the current row reads `2026-27 so far`; the season column stays in place (`sticky-col`, opaque).
  Notes under the table: `2000-01: many of Europe's top clubs played in another competition that season, so part of the change to 2001-02 is a change of teams.` / `2019-20 was stopped in March 2020; its numbers cover the games played.` / `Playoffs and Final Four are left out: they are slower, and only a few teams play them.` / `How it works` linking to `about.html#how-the-game-changed`.
- [ ] **Step 3: Page tests** with `page-harness.js` and a stub for Plotly: the real file loads without errors and draws nine charts; without `Plotly` the texts and the table are there and no error is thrown; a failing file shows `ErrorState.loadFailed()`; a title with `<b>` in the data comes out escaped; `current: null` has no "so far" anywhere.
- [ ] **Step 4: Menu.** Last in the Season group of `NAV_GROUPS`: text `How the Game Changed`, desc `League trends and averages since 2000-01`, words `averages eras history threes scoring trends evolution`. Python test for head, scripts and menu, after `tests/test_possession_starts_page.py`.
- [ ] **Step 5: Look at it** at 1280 and 360px, served locally: no page error, no sideways page scroll, labels do not overlap, the table's season column stays. Screenshots into the task workspace. Both suites; commit `feat: How the Game Changed page`.

### Task 4: Links, About, reference and the last checks

**Files:** Modify `docs/seasons.js`, `docs/pace.html`, `docs/about.html`, `superpowers/reference/{teams,frontend,season-rollover}.md`, `superpowers/feature-ideas.md`. Create `tests/test_about_how_the_game_changed.py`.

- [ ] **Step 1: Links.** Seasons: under the trend tiles, `Every season side by side: How the Game Changed`. Pace: the same page in the subtitle, beside How Possessions Start. Test each once.
- [ ] **Step 2: About.** A section `how-the-game-changed`, in the group and at the place of "Pace and possessions" (contents link, count, back link), and an entry in Dashboard Pages. It says: which games count, team totals, the pace formula and where `pace.json` takes over (from 2007-08 on), that annulled games of 2021-22 count as on Pace, that causes are not claimed, why shot locations and era-adjusted player numbers are left out. The figures it quotes name their seasons, and the test compares them with the data; after a later final it skips, as in `test_possession_starts_page.py`.
- [ ] **Step 3: Reference.** `teams.md`: file shape, failure rule, order after `pace.json`, the rule for findings. `frontend.md`: the page in the list. `season-rollover.md`: About's figures after a final. `feature-ideas.md`: Done.
- [ ] **Step 4: Nothing else moved.** `git diff --stat` against the start of the branch, below `docs/data/`: only `league_history.json` and `season_pages/` (`fg3_rate`). Both suites. Commit `docs: How the Game Changed in About and the reference`.
- [ ] **Step 5:** Final review of the whole branch by one `opus` subagent, spec and Review Focus in hand; one round of fixes, one re-review. Bring in `origin/main`, rebuild `league_history.json` and the season pages, both suites again. Then stop: the owner decides on merge and push.

## Calls made in this plan

- The page is last in the Season menu.
- Titles are conditional too, not only the sentences: "Stars play less" would otherwise stay when it is no longer true.
- Shot Quality's share of threes keeps counting every game, so it can differ from Seasons by up to 0.4 points; both pages say what they count.
- "About 70%" is rounded to the nearest ten, because the split depends a little on how possessions are estimated.
- If the replay job rewrites `pace.json` first, the current season's pace here can be one night behind the Pace page. Its row says "so far", and no sentence uses it. (2026-12-29, correction from the final review: it is the other way round. The nightly refresh builds this file before the replay job updates the play-by-play, so `pace.json` is then a night short of the box scores; the row takes its points, pace and rating only when `pace.json` has as many games, else the formula's own.)
