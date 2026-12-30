# Home Court Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A page that shows what playing at home is worth since 1991-92, whether crowds and arenas change it, and the attendance of every season.

**Architecture:** `fetch_game_info.py` stores arena, crowd and quarter scores of every league game; FIBA's crowds go into FIBA's own folders. `home_court.py` (pure functions, one least-squares model) and `build_home_court.py` write one file, `docs/data/home_court.json`. `docs/home-court.html` with a script and a DOM-free core draws it, in the form of How Players Age.

**Tech Stack:** Python (pandas, numpy; scipy only if the project already installs it), vanilla JS, Plotly from the CDN, pytest, node:test.

**Spec:** `superpowers/specs/2026-12-31-home-court-design.md`

## Global Constraints

- Work on the local branch `feat/home-court`. No merge, no push. Never stage `data/shot_data_2026_2026_fetched.json` or `data_cache/player_games_2026_fetched.json`.
- No year typed in a script (`tests/test_no_hardcoded_season.py`): use `season_config`; the few fixed seasons (no crowds, games abroad) are named constants with a comment. "EuroLeague" is spelled so in all text.
- Numbers in a sentence come from the data. Every finding has a condition and a neutral sentence. Findings use finished seasons; the season being played is an open dot, "so far".
- Wording: "no sign of", never "crowds do not matter". Clubs abroad "could not play at home", without a reason. Crowds are "as reported". The page never ranks clubs by home edge and never says that referees follow the crowd.
- A crowd of 0 is "not known", never 0.
- Results, scores and home clubs come from the box scores, never from the games list. The Final Four and the two forfeits (`player_games.FORFEITS`) are out of everything.
- Without `data_cache/fiba/` or `data_cache/suproleague/` everything still builds, starting in 2000-01. No figure on another page changes. The CI cache paths do not change.
- Reference figures: `.superpowers/sdd/home/reference.txt`, made by `reference.py` beside it (scratch, independent of the build; do not import or copy it). `lib.py` there has a rating method that is biased for clubs abroad: do not use it.

## Review Focus

1. The games list cannot be fetched one night, or is empty or half as long: the old file stays and the page builds (Task 1).
2. A summer without a season being played, and the first rounds of a season when some clubs have had no home game (Tasks 2, 3).
3. A club moves to an arena abroad that nobody has listed: a warning in the nightly log, no wrong sentence (Task 2).
4. A season with almost no known crowds (2004-05, 2005-06): "not known" and a gap in the chart, not a false average (Tasks 2, 3).
5. An arena name with markup or an apostrophe, and a crowd above the arena's capacity: shown as reported, escaped (Task 3).

---

### Task 1: Arenas, crowds and quarters

**Files:**
- Create: `fetch_game_info.py`, `data_cache/game_info_{2000..2026}.csv`, `data_cache/fiba/crowds.csv`, `data_cache/suproleague/crowds.csv`, `tests/test_fetch_game_info.py`
- Modify: `fetch_fiba_seasons.py`, `fetch_suproleague.py`, `fiba_files.py`, `fiba_seasons.py`, `suproleague.py`, `refresh_all.py` (step "Fetch Game Info" right after "Fetch Player Games"; the file list of phase 5), `.github/workflows/refresh_data.yml` (only its `git add` line: `data_cache/game_info_*.csv`), `tests/test_pipeline_order.py`, `tests/test_fiba_seasons.py`, `tests/test_suproleague.py`, `superpowers/reference/sources.md`

**Interfaces:**
- Produces `fetch_game_info.COLUMNS = ['gamecode', 'arena', 'arena_code', 'capacity', 'crowd', 'h1', 'h2', 'h3', 'h4', 'a1', 'a2', 'a3', 'a4']`, played games only, sorted by game code; unknown capacity or crowd is empty.
- `fetch_game_info.rows(payload) -> DataFrame`; `fetch_game_info.load(season, cache_dir) -> DataFrame | None` (None without the file; ValueError for other columns).
- `fiba_seasons.crowds(cache_dir)`, `suproleague.crowds(cache_dir) -> DataFrame` with `season, gamecode, arena, city, crowd`; empty without the folder or the file.

**Rules**
- URL: `https://api-live.euroleague.net/v2/competitions/E/seasons/E{season}/games?limit=500&offset=N`; the answer is `{total, data}`. Fields: `gameCode`, `played`, `audience`, `venue.name/code/capacity`, `local.partials.partials1..4`, `road.partials...`. Default run: the current season, one request (two above 500 games). `--from-saved DIR` reads `E{S}_games.json` files instead, for the finished seasons; no `--all` that downloads.
- One try and one retry after 5 seconds; on failure, a refusal, fewer rows than the file already has, or `total` not reached: a warning, the old file kept, exit 0. The default run writes only when bytes change.
- Quarter scores are kept only when the four add up to the final score, or less in a game with overtime; else the eight cells are empty.
- FIBA: `spectators`, `venueName` and `hostCity` of the saved game lists (`.superpowers/sdd/fiba90/pages/{edition}_games.html`; the SuproLeague's in `.superpowers/sdd/fiba_probe`). Both fetch scripts write `crowds.csv` too; the other files must come out byte for byte the same.

- [ ] **Step 1: Write the failing tests** in `tests/test_fetch_game_info.py`: `test_rows` (a made-up payload with a game not played, `audience` 0 and null, capacity 0, a game with overtime, one whose quarters do not add up); `test_a_failed_request_keeps_the_file`; `test_a_shorter_answer_keeps_the_file`; `test_two_pages`; `test_nothing_is_written_when_nothing_changes`; and on the real files:

```python
def test_the_stored_seasons():
    for s in BOX_SEASONS:
        info = fgi.load(s, CACHE)
        box = pd.read_csv(f'{CACHE}/player_games_{s}.csv', usecols=['gamecode'])['gamecode'].unique()
        if s != CURRENT_SEASON:                     # tonight's games can be in one of the two only
            assert set(box) <= set(info['gamecode']), s
    known = {s: int(fgi.load(s, CACHE)['crowd'].notna().sum()) for s in (2000, 2005, 2025)}
    assert known == {2000: 158, 2005: 11, 2025: 390}
```

- [ ] **Step 2: Run** `pytest tests/test_fetch_game_info.py -q`. Expected: FAIL, no module.
- [ ] **Step 3: Implement**, then write the 27 files with `--from-saved .superpowers/sdd/league_extra/raw` and the two `crowds.csv` with the fetch scripts' `--pages`. No request to FIBA; one run of the default command against the league.
- [ ] **Step 4: Run** the new tests, `tests/test_fiba_seasons.py`, `tests/test_suproleague.py`, `tests/test_pipeline_order.py`. Expected: PASS. Known crowds: 1,476 rows in FIBA's file outside the Final Four, 203 in the SuproLeague's (add both to the tests).
- [ ] **Step 5:** `sources.md`: the new files, the failure rules, what a 0 means, the rounding before 2009, the six arena slips; the steps for removing FIBA's data need no change, because the files are in the same folders: say so.
- [ ] **Step 6: Commit** `feat: arenas, crowds and quarter scores of every game`

---

### Task 2: The numbers

**Files:**
- Create: `home_court.py`, `build_home_court.py`, `docs/data/home_court.json`, `tests/test_home_court.py`, `tests/test_build_home_court.py`
- Modify: `refresh_all.py` (step "Home Court" right after "Aging"), `tests/test_pipeline_order.py`, `tests/test_season_fences.py`, `superpowers/reference/teams.md`

**Interfaces:**
- Consumes: Task 1; `page_data.load_games`, `load_supro`, `load_fiba(...)`, `replay_check`; `clubs.open_season`; `seasons.shown`; `build_onoff.write_if_changed`. For FIBA's games without any player use the team-games of `load_fiba`, not its player rows.
- Produces in `home_court.py`, `games` = one row a game: `season, comp, gamecode, date, phase, home, away, hs, as, crowd, arena, abroad`:
  - `ABROAD: list[tuple[str, tuple[int, ...] | None, str, str, str]]`: club, seasons (None = from 2023 on), arena name or code, city, country. `abroad(games)`, `unlisted(games) -> list[tuple[club, arena]]` (see the rule).
  - `season_rows(games)`, `fit(games, effects: dict[str, array]) -> dict[str, tuple[value, range]]`, `crowd_groups(games)`, `club_edges(games)`, `sources(box)`, `quarters(info, games)`, `largest(games)`, `findings(payload)`.
- Produces `docs/data/home_court.json`:

```
{current, first, no_crowds: 2020,
 rows: [{s, comp?, n, win, v, e, crowd|null, known}],      oldest first; win %, points a game, 95% range, average crowd, % known
 spans: {old|new|closed|around: {from, to, n, win, win_e, v, e}},
 sources: {two, three, ft: {v, e}, tov, pf, fg2: [home, away], quarters: [{v, e} x4]},
 double: {v, e}, groups: [{lo, hi, n, win, v, e}],         v against the 90-110% group, which is 0 without a range
 abroad: {v, e, n, w, rows: [{c, s, n, w, city, country}]},
 clubs: [{c, n, v, e}],                                    alphabetical by club name; never sorted by v
 crowds: {s, rows: [{c, n, avg}]}, largest: [{c, o, s, g, dt, crowd, hs, as, comp?, r?}],      r = replay page exists
 lede, parts: {worth|sources|closed|crowds|abroad|clubs|attendance: {title, text, note}}}
```

**Rules**
- **Home edge:** phases RS and TS, without games abroad. `v` = average margin of the home club, `e` = 1.96 standard errors. The SuproLeague is a row of its own and in no `spans`.
- **`fit`:** margin = strength(home, season) - strength(away, season) + home edge(season) + the effects, least squares over all games; ranges from the residuals with (games - clubs in seasons - effects) degrees of freedom, a season being one competition. Effects are fitted in the same solution, never in a second step on residuals.
- **`spans`:** `old` = before the box-score era, `new` = since then without `no_crowds`, `closed` = that season, `around` = four finished seasons before it and four after the next one.
- **`double`, `groups`:** finished seasons whose crowds are at least 80% known, without `no_crowds` and the season after it (limits on spectators); games with a known crowd of clubs with 5 or more such home games that season; crowd divided by the club's average that season. Groups: up to 70%, 90%, 110%, 130%, above.
- **`clubs`:** league and FIBA games of finished seasons, clubs with 80 home games or more, each club's edge as an effect, all in one fit.
- **`crowds`:** the season being played when every club in it has 3 known home crowds, else the last finished one. Games abroad count. `largest`: ten clubs, each with its largest crowd, ties by date.
- **`rows.crowd`:** all phases but the Final Four, games with a known crowd; null when fewer than half are known, except in `no_crowds`.
- **Abroad:** the table holds the 137 games of `reference.txt`: PAR, CIB, SPL 1991; SPL, PAR 1996; RED, BUD 1999; TEL 2002 (PAOK Sports Arena, Palaverde); TEL, HTA, DUB, IST, ULK, PAR since 2023. Look for a second source for the 1996 and 1999 games and for Maccabi in Treviso; put what you find in a comment. Not abroad, a slip in the data (`SLIPS`, by game): CSKA twice and Roma once in 2003, Panathinaikos and Malaga in 2005-06, Avellino in 2008-09.
- **`unlisted`:** in the season being played, a home game in an arena where the club never played before and another club did, which is in neither table. The builder prints one WARNING line per arena and goes on.
- **Failure:** as `build_aging.py`: missing results in a finished season is exit 1 and nothing written; trouble with the current season alone keeps the old file, exit 0. A missing `game_info` or `crowds.csv` is a warning, and those games have no crowd.

**Findings**

| Part | Holds when | Title | Neutral title |
|---|---|---|---|
| `worth` | `new.v - new.e > 0` | Home is worth about {n} points | Home and away |
| `sources` | all three are above their range | Where the points come from | the same, numbers only |
| `closed` | `closed.v - closed.e > 0` | A year without crowds: home still counted | A year without crowds |
| `crowds` | the range of `double` includes 0 | Bigger crowds, no bigger edge | Crowds and the home edge |
| `abroad` | the range includes 0 | Home games far from home | the same, numbers only |
| `clubs` | clubs beyond their range <= 5% of all + 1 | No fortress we can prove | Home edge by club |
| `attendance` | last finished average > first | Crowds have grown | Attendance |

Texts, with the numbers filled in:
- `worth`: "Since {season} home teams have won {a}% of their games, by {b} points a game on average. In the 1990s it was {c} points." and, when `old` and `new` differ by more than the root of the two ranges squared and added: "That is a real fall, but nearly all of it came before {season}." Note: which games count, and that single seasons jump around by luck: "a season's figure can be off by about {typical e} points".
- `sources`: "Of the {v} points, {a} come from two-pointers, {b} from threes and {c} from free throws. Home teams also lose the ball {d} times less a game." Note: "Every quarter adds to it."
- `closed`: "In {season} most games had no spectators. Home teams won only {a}%, against {b}% in the seasons around it, but they were still {c} points better than away. The fall in points, {d}, is within the range of luck." The last sentence only when it is.
- `crowds`: "Home teams win {a}% in front of their smallest crowds and only {b}% in front of their largest, because the best visitors fill the arena. After allowing for the opponent the difference is gone: with twice its usual crowd a club does {v} points {better|worse}, within ±{e}." Note: "This is no proof that crowds change nothing: an effect of about a point could hide in the range, and a head count does not measure noise."
- `abroad`: "{k} clubs played {n} home games in another country, because they could not play at home. They won {w}. Their edge was {v} points {larger|smaller} than at home, with a range of ±{e}, so it may well have been the same."
- `clubs`: "Of {n} clubs with at least 80 home games, {k} {is|are} further from the average than luck explains; luck alone would give about {m}." Note: "In alphabetical order, because a ranking would mostly rank luck."
- `attendance`: "The average crowd went from {a} in {then} to {b} in {now}. The largest was {c}: {home} against {away} on {date}." Note: as reported, many estimates before 2009, unknown crowds left out.
- `lede`: "Playing at home is worth about {n} points a game in the EuroLeague. We found no sign that a bigger crowd makes it more." The second sentence only while `crowds` holds.

- [ ] **Step 1: Write the failing tests** in `tests/test_home_court.py` with made-up leagues (12 clubs, double round robin, fixed seed):

```python
def test_no_effect_gives_zero():                # random strengths, edge 4, no noise; `mark` = every third game
    assert hc.fit(games, {'mark': mark})['mark'][0] == pytest.approx(0, abs=1e-6)

def test_a_club_abroad_all_season_is_not_pulled_to_the_average():
    # edge 4, but club A, always abroad, has no edge at all: the effect must be -4, not -2
    assert hc.fit(games, {'abroad': games['abroad']})['abroad'][0] == pytest.approx(-4, abs=1e-6)
```

More: `test_a_crowd_effect_put_in_is_found` and `test_none_is_found_when_there_is_none` (noise 11 points, 20 seasons); `test_the_range_covers` (200 seeds with small leagues: the true value lies inside in 90 to 99%); `test_season_rows_leave_out_playoffs_final_four_forfeits_and_games_abroad`; `test_unknown_crowds_are_not_zero`; `test_a_season_with_few_known_crowds_has_none`; `test_crowd_groups_use_the_clubs_own_average`; `test_largest_once_a_club`; `test_clubs_are_alphabetical`; `test_an_unlisted_arena_is_named`; `test_slips_are_not_abroad`; `test_ulker_and_fenerbahce_are_two_clubs`; every finding with its condition true and false.

- [ ] **Step 2: Run** `pytest tests/test_home_court.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement `home_court.py`.** Run again. Expected: PASS.
- [ ] **Step 4: Write `tests/test_build_home_court.py`:** the failure rules, no FIBA folder, an empty current season, a missing `game_info`, and on the real files:

```python
def test_the_real_file(payload):
    rows = {(r['s'], r.get('comp')): r for r in payload['rows']}
    for key, n, win, v, crowd in [((1991, None), 91, 58.2, 3.14, 4746), ((2000, 'S'), 180, 66.1, 4.31, 3628),
                                  ((2005, None), 216, 64.4, 4.38, None), ((2020, None), 306, 55.2, 2.93, 1944),
                                  ((2025, None), 343, 64.4, 3.53, 9536)]:
        r = rows[key]
        assert (r['n'], r['win'], r['v'], r['crowd']) == (n, win, v, crowd), key
    s = payload['spans']
    assert (s['old']['n'], s['new']['n'], s['closed']['n'], s['around']['n']) == (1281, 5757, 306, 2196)
    assert (s['old']['v'], s['new']['v'], s['around']['v']) == (5.11, 3.92, 3.77)
    assert [payload['sources'][k]['v'] for k in ('two', 'three', 'ft')] == [1.85, 0.95, 1.11]
    assert payload['double']['v'] == pytest.approx(-0.55, abs=.02)
    assert [g['win'] for g in payload['groups']] == [69.4, 69.5, 64.7, 53.9, 47.4]
    assert (payload['abroad']['n'], payload['abroad']['w']) == (137, 82)
    assert [c['c'] for c in payload['clubs'] if abs(c['v']) > c['e']] == ['BAS'] and len(payload['clubs']) == 29
    assert payload['largest'][0]['crowd'] == 22567
```

  These figures belong to the seasons finished by 2026-12-31. Those that a new round or season changes (`abroad`, `clubs`, `new`, `around`) are tested on the games up to the last finished season of that day, or read their season from the file; say so in the test. Compare every line of `reference.txt` once by script (values within 0.02, ranges within 0.05) and put the result in the report.
- [ ] **Step 5: Implement `build_home_court.py`,** run it, run the tests. Expected: PASS; under 20 seconds; a second run writes nothing.
- [ ] **Step 6:** Pipeline step and its order test (after `fetch_game_info.py`, `build_aging.py`); `test_season_fences.py`; a section in `teams.md`: file shape, rules, failure, how to add an arena abroad.
- [ ] **Step 7: Commit** `feat: the numbers behind Home Court`

---

### Task 3: The page

**Files:**
- Create: `docs/home-court.html`, `docs/home-court.js`, `docs/home-court-core.js`, `tests/test_home_court_page.py`, `tests/js/home-court-core.test.js`, `tests/js/home-court-page.test.js`
- Modify: `docs/nav.js` (last in the Teams menu, description "What playing at home is worth, and the crowds", words `home away advantage crowd attendance arena spectators fans`), `docs/how-the-game-changed.js`, `docs/seasons.html` or `.js`, `docs/clubs.html` or `.js` (one link each), `tests/js/nav.test.js`, `tests/test_since_texts.py`

**Interfaces:**
- Consumes: `data/home_court.json`; `GameChangedCore` for shared chart helpers; `ClubLinks`, `SeasonLinks`, `TeamLogos`, `ErrorState`, `fetchJSON`, `plotlyReady`, `hasReplay`, the FIBA and SuproLeague marks and credits of `constants.js`.
- Produces: `HomeCourtCore` = `{ headTiles, edgeSpec, crowdSpec, sourceRows, groupRows, clubRows, rangeText }`, no DOM.

**Page, top to bottom:** lede; four tiles (home wins since 2000-01, points a game since 2000-01, average crowd of the last finished season, largest crowd); `worth` (points a game by season, range as thin bars, the averages of `old` and `new` as lines, `no_crowds` marked); `sources` (three bars and the four quarters); `closed` (two pairs of values with ranges); `crowds` (two charts side by side with the same five groups: wins, then the edge with ranges); `abroad` (table: club, season, city and country, games, won); `clubs` (a row per club with dot and range on one scale, alphabetical); `attendance` (`id="attendance"`: chart by season, this season's clubs, largest crowds); "Every season" (table, newest first). A link to `about.html#home-court` at the end.

- Only `worth` and the attendance chart are Plotly; the rest are HTML rows or tables like `pa-changes`, so they work when Plotly is blocked.
- A range is always written "3.9 ±0.3". Seasons without a known crowd show "not known" in the table and a gap in the chart; 2020-21 has the note "mostly without spectators".
- The largest crowds link to Replay where `r`, and to the season. A SuproLeague game says so.
- Phone: no sideways scroll of the page at 360 px; targets at least 44 px high; no text under 11 px. Colour is never the only sign of a difference.

- [ ] **Step 1: Write the failing JS tests:** core: `rangeText(3.92, 0.34) === '3.9 ±0.3'`; `edgeSpec` has one point a season, the open dot for `current`, none when it is null; `crowdSpec` has a gap for a null crowd; `clubRows` keeps the file's order and puts every range inside the scale. Page (with `page-harness.js`): the real file gives every title and text; without Plotly all texts and tables are there; the file missing; an arena or club name with markup is escaped; `current` null; a season of FIBA shows its mark and credit.
- [ ] **Step 2: Run** `node --test tests/js/home-court-*.test.js`. Expected: FAIL.
- [ ] **Step 3: Implement** the core, the page script and the HTML, in the form of `how-players-age.*`.
- [ ] **Step 4: Page test in Python** like `tests/test_how_players_age_page.py`, the three links, `test_since_texts.py`. Run both. Expected: PASS.
- [ ] **Step 5: Look at it** in a browser at 360, 820 and 1280 px, every host but 127.0.0.1 blocked and once with Plotly from a local copy; no console error. Screenshots go to the report.
- [ ] **Step 6: Commit** `feat: Home Court`

---

### Task 4: About, notes and final checks

**Files:**
- Modify: `docs/about.html`, `superpowers/reference/frontend.md`, `superpowers/reference/season-rollover.md`, `superpowers/feature-ideas.md`, `superpowers/ui-ux-backlog.md`
- Create: `tests/test_about_home_court.py`

- [ ] **Step 1: Write the failing test:** the section `id="home-court"` is in the contents and in the page list; every figure it quotes equals `home_court.json`, read through the seasons the text names (as in `tests/test_about_how_players_age.py`).
- [ ] **Step 2: Write the section:** what the page shows; which games count; the model in plain words and why clubs abroad need it; what the range means; how crowds are compared with the club's own usual; where crowds come from and what is unknown or estimated; why there is no ranking; that the home advantage in the forecasts (50 Elo points) is separate and unchanged.
- [ ] **Step 3:** Notes: the page in `frontend.md`; in `season-rollover.md`: what to run and update after a final, and to look at the arenas of a new season's clubs; the feature in `feature-ideas.md` and `ui-ux-backlog.md` as built, not published.
- [ ] **Step 4: Full checks:** `refresh_all.py --no-fetch` once (then restore files that changed only in time stamps); `build_home_court.py` in a copy without `data_cache/fiba`, without `data_cache/suproleague` and without both; the whole Python and JS suites. Expected: all pass, and `git diff` shows only this feature's files.
- [ ] **Step 5: Commit** `docs: Home Court on About and in the notes`
