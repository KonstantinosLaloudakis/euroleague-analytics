# How Players Age Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A page that shows how the league became older, when players peak and what fades first, with lists of the youngest and oldest since 1991-92.

**Architecture:** `aging.py` (pure functions) and `build_aging.py` write one file, `docs/data/aging.json`; `docs/how-players-age.html` with a script and a DOM-free core draws it. Birth dates get one reviewed table of corrections first, because the lists depend on them. The page follows How the Game Changed in form and reuses its trend chart.

**Tech Stack:** Python (pandas, numpy), vanilla JS, Plotly from the CDN, pytest, node:test.

**Spec:** `superpowers/specs/2026-12-30-how-players-age-design.md`

## Global Constraints

- Work on the local branch `feat/how-players-age`. No merge, no push. Never stage `data/shot_data_2026_2026_fetched.json` or `data_cache/player_games_2026_fetched.json`.
- No year typed in a script (`tests/test_no_hardcoded_season.py`): use `season_config`. "EuroLeague" is spelled so in all text.
- Numbers in a sentence come from the data. Every finding has a condition and a neutral sentence. Findings, curves and "best scorer" use finished seasons; the season being played is an open dot, "so far".
- "Record", "youngest" and "oldest" come with "since 1991-92" and the note that qualifying rounds are not counted. The page never says that age causes anything, and never names one peak age.
- Missing is never 0: a statistic is compared only with the minutes of the rows that have it.
- Without `data_cache/fiba/` or `data_cache/suproleague/` everything still builds, starting in 2000-01.
- No figure on another page changes, except the ages of the 27 corrected players.
- Reference figures: `.superpowers/sdd/age/reference.txt`, made by `reference.py` beside it (scratch, independent of the build; do not import it).

## Review Focus

1. A player with a birthday on 29 February, or on the day of the game: right number of years and days (Task 2).
2. A season whose current games lack box scores, or a summer without a current season: page and build still work (Tasks 2, 3).
3. A shared link with an unknown `list` or `end`: opens the first list, no error (Task 3).
4. The nightly fetch brings the league's wrong birth date again: the correction stays (Task 1).
5. FIBA rows without minutes: they count in lists and in points a game, not in averages and curves (Task 2).

---

### Task 1: Corrected birth dates

**Files:**
- Modify: `fetch_birth_dates.py`, `fetch_fiba_seasons.py`, `fetch_suproleague.py`, `data_cache/birth_dates.json`, `data_cache/fiba/people.json`, `data_cache/suproleague/people.json`, `superpowers/reference/sources.md`
- Test: `tests/test_fetch_birth_dates.py`, `tests/test_fiba_seasons.py`, `tests/test_suproleague.py`

**Interfaces:**
- Produces: `fetch_birth_dates.FIXED: dict[str, tuple[str, str, str | None]]`, code -> (name, right day, the league's day or None). `fetch_birth_dates.load()` keeps its signature.

The 26 codes are those whose `why` in the two people files starts with "FIBA has him born"; the day after these words is the right one, `born` is the league's:

`ABC ABE ABZ ACC ADH ADN AEV AEW AGJ AJA AJB AJT APD AQL AWK AXE AXU BEZ BFP BSE KNI TFW AQM AWO AXT AYW`

plus `'000936': ('KANTER, ENES', '1992-05-20', None)`.

- [ ] **Step 1: Write the failing tests** in `tests/test_fetch_birth_dates.py`

```python
def test_a_corrected_date_survives_a_fetch():
    data = {'AWO': {'name': 'PACHULIA, ZAZA', 'birthDate': '1984-02-10T00:00:00'}}
    assert fb._merge(data, {'AWO': ('PACHULIA, ZAZA', '1984-10-02')}) == 0
    assert data['AWO']['birthDate'][:10] == '1984-02-10'


def test_the_corrections_are_put_in_even_when_nobody_was_fetched():
    data = {'AWO': {'name': 'PACHULIA, ZAZA', 'birthDate': '1984-10-02T00:00:00'}}
    fb._merge(data, {})
    assert {c: data[c]['birthDate'][:10] for c in ('AWO', '000936')} == {'AWO': '1984-02-10', '000936': '1992-05-20'}


def test_the_corrections():
    assert len(fb.FIXED) == 27
    for code, (name, day, league) in fb.FIXED.items():
        assert day != league and fb._day(day) == day and (league is None) == (code == '000936'), code
    born = fb.load(os.path.join(ROOT, 'data_cache', 'birth_dates.json'))
    assert all(born[code] == day for code, (_, day, _) in fb.FIXED.items())
```

Existing tests that count the entries of a made-up file may need `FIXED` patched to `{}`; do that in the fixture, not in the code.

- [ ] **Step 2: Run** `pytest tests/test_fetch_birth_dates.py -q`. Expected: the three new tests FAIL (`FIXED` missing).
- [ ] **Step 3: Implement** in `_merge`: a fetched day of a code in `FIXED` is replaced by the right one; then every code of `FIXED` is set to its day, also with `add_only`. The returned count still means entries changed. The docstring says where the corrections come from: FIBA and Wikidata agree against the league (Kanter: published biographies).
- [ ] **Step 4: Correct the three data files.** `birth_dates.json` through `_merge(data, {})` and the file's own `_write`. In `fetch_fiba_seasons.build_people` and `fetch_suproleague.build_people` a code in `FIXED` with a league day gets `why = "The league has him born <league day>"`, followed by `: <reason>` where a hand-made reason exists; the two people files get the same `born` and `why`. Prove it by rebuilding both from the saved pages into a temporary folder (`fetch_fiba_seasons.py --pages .superpowers/sdd/fiba90/pages`; the SuproLeague's pages are in `.superpowers/sdd/fiba_probe`): all files byte for byte equal to the repo's, no request sent.
- [ ] **Step 5: Adapt the tests** of both people files: `OTHER_BIRTH_DATE` stays the same set, now selected by `why` starting with "The league has him born "; the date in `why` differs from `born`, and `born` equals `FIXED[code][1]`.
- [ ] **Step 6: Rebuild what reads birth dates** (`build_awards.py`, `build_projections.py`, `build_transfers.py`, `build_scouting.py`) and look at `git diff --stat docs/data`. Expected: nothing changes, or only ages of the 27. Anything else: stop and report.
- [ ] **Step 7:** Describe the table in `sources.md` under "Birth dates", with the check behind it (3,861 of 3,954 dates agree with Wikidata, by the league's and FIBA's player numbers, 2026-12-30). Run the three test files and `tests/test_build_awards.py`. Expected: PASS.
- [ ] **Step 8: Commit** `fix: 27 birth dates where FIBA and Wikidata agree against the league`

---

### Task 2: The numbers

**Files:**
- Create: `aging.py`, `build_aging.py`, `docs/data/aging.json`, `tests/test_aging.py`, `tests/test_build_aging.py`
- Modify: `refresh_all.py` (step "Aging" right after "League History"), `tests/test_pipeline_order.py`, `superpowers/reference/players.md`

**Interfaces:**
- Consumes: `page_data.load_games`, `load_fiba`, `load_supro`, `load_impact(season, data_dir, keys=('code', 'rapm'))`; `fetch_birth_dates.load`; `fiba_seasons.people`, `suproleague.people`; `projections.whole_age`, `age_on`; `seasons.shown`, `seasons.final` (champion); `clubs.open_season`; `build_onoff.write_if_changed`.
- Produces, pure functions in `aging.py` (`pg` = player-games with `born`, one table of all seasons):
  - `years_days(born: date, day: date) -> tuple[int, int]`: full years and days since the last birthday; born on 29 February, the birthday in other years is 1 March.
  - `season_rows(pg, champions: dict) -> list[dict]`
  - `constant_clubs(pg, first, last) -> list[str]`: clubs with games in every finished season since play-by-play began.
  - `curve(table, stat, years=None) -> {'n', 'v': [...], 'e': [...]}` for ages 20 to 36, `v[7] == 0`
  - `best_years(curves) -> tuple[int, int] | None`
  - `mark_lists(pg) -> dict`, `best_by_age(pg)`, `club_ages(pg, season)`, `findings(payload) -> dict`
- Produces `docs/data/aging.json`:

```
{current, first, rows: [{s, avg, u24, mid, o30, n35, ten?, ch: [{c, a, comp?}]}],      oldest first; ages 2 decimals, shares 1
 ten: [codes], ages: [20..36],
 curves: {min|pts|impact: {n, v, e}},                   minutes a game; % of the league's rate; impact per 100
 best: [24, 29] | null,
 skills: [{k, v, e}], eras: [{from, to, n, v, e}],      change from 27 to 33; skills sorted, largest fall first
 back: {stay, gone},                                    points per minute, % of the league's: back the next season or not
 lists: {play|pts10|pts20|pts30|reb10|ast10: {young: [row], old: [row]}},
        row = {c, n, t, o, s, g, dt, y, d, v?, comp?}
 by_age: [{age, c, n, t, s, ppg, gp, comp?}], clubs: {s, rows: [{t, a}]}, unknown: {players, games},
 lede, parts: {older|shares|peak|skills|eras: {title, text, note}}}
```

**Rules**
- Age for averages, shares, curves and `by_age`: on 1 October of the season (`avg` with its fraction, groups and curves by `whole_age`). In the lists: exact, on the day of the game.
- `avg` and the shares are weighted by minutes, all games, rows with minutes above 0. `u24` = up to 24, `mid` = 25 to 29, `o30` = 30 and over. `n35` = players of 35 or more. 2000-01 is one row for both competitions, with two champions.
- **Curve:** the same player in two seasons in a row, at least 200 minutes with the statistic in each; the change of his value (a rate as % of the league's rate that season, over the rows that have it); per age, the mean weighted by `2 / (1/m1 + 1/m2)`; the steps from 20 to 36 added up and shifted so that 27 is 0. `e` = 1.96 standard deviations over 1,000 draws of the players with replacement, `numpy.random.default_rng(1)`, players in sorted order. A curve needs every step from 20 to 35, else ValueError naming the statistic.
- **`best`:** the longest run of ages around 27 at which the player loses less than 1 minute, 5% of points and 0.5 of impact.
- **`eras`:** up to 2003, 2004 to 2014, from 2015, as constants with a comment, cut at the first and the last finished season; both seasons of a pair lie inside.
- **Lists:** ten players, each with his first (young) or last (old) time; ties by earlier date, then game code. A row counts for "to play" with minutes above 0, or without minutes when it has points. A player born on 1 January only when in `CONFIRMED = {'F105639', 'CBY'}` (Mitchell, Splitter). The season being played counts.
- **`by_age`:** most points a game at each age, at least 10 games, every row of a game he played, also without minutes.
- Players without a birth date are left out and counted in `unknown`.
- **Failure:** as `build_league_history.py`: missing data in a finished season is exit 1 and nothing written; trouble with the current season alone keeps the old file, exit 0. No birth date file: a warning, old file kept, exit 0.

**Findings** (first and last finished season; `A`, `B` their values)

| Part | Holds when | Title | Neutral title |
|---|---|---|---|
| `older` | `avg` rose by 1 year or more and `ten` rose | An older league | Average age |
| `shares` | `u24` fell and `o30` rose | Fewer young players, more over 30 | Minutes by age |
| `peak` | `best` exists | The best years are about {a} to {b} | How players change with age |
| `skills` | the largest fall is beyond its range | What fades first | From 27 to 33 |
| `eras` | the ranges of the first and last period overlap | Players do not fade more slowly than before | From 27 to 33, then and now |

Texts, with the numbers filled in:
- `older`: "The average age went from {A} in {then} to {B} in {now}, weighted by minutes." and, when `ten` rose: "It is not a change of clubs: the {n} clubs that played every season since {first} went from {a} to {b}."
- `shares`: "Players up to 24 had {A}% of the minutes in {then} and {B}% in {now}. Players of 30 and over went from {C}% to {D}%."
- `peak`: "At these ages a player loses less than a minute a game, 5% of his scoring and half a point of impact against age 27. At 31 he plays {x} minutes less than at 27, at 35 {y} less." Note: "Players who do not come back scored {z}% less per minute than those who do, so these changes compare only players with two seasons in a row. Many of them come back after a good year, which makes the fall look a little steeper than it is."
- `skills`: "From 27 to 33 a player loses {a}% of his {first} and {b}% of his {second} per minute, but only {c}% of his {last}." A skill whose range includes 0 is worded "no clear change".
- `eras`: "Points per minute fall by {a}% from 27 to 33 in the first period and by {c}% in the last, within the range of luck. Clubs use older players more; there is no sign that they age better." Without the condition: the three numbers, no conclusion.
- `lede`: "In {then} players of 30 and over had {C}% of the minutes. In {now} they had {D}%." or, when it did not rise, "How old EuroLeague players are, when they peak, and who was the youngest and the oldest since {first}."

- [ ] **Step 1: Write the failing tests** in `tests/test_aging.py`

```python
def test_years_and_days():
    d = date
    assert aging.years_days(d(2003, 9, 18), d(2019, 2, 22)) == (15, 157)
    assert aging.years_days(d(1987, 11, 26), d(2003, 11, 26)) == (16, 0)
    assert aging.years_days(d(2000, 2, 29), d(2019, 2, 28)) == (18, 364)          # the birthday is 1 March
    assert aging.years_days(d(2000, 2, 29), d(2019, 3, 1)) == (19, 0)
```

More, each with its own made-up table: `test_a_known_curve_comes_back` (60 players a season whose rate is a fixed function of age: `v` within 0.01, `v[7] == 0`); `test_missing_figures_do_not_count_as_zero` (adding rows with `pts` but `pir`/`blk` NaN leaves those curves unchanged; this was a real error of the first test); `test_rows_without_minutes_count_in_lists_only`; `test_one_player_once_in_a_list`; `test_ties_go_to_the_earlier_game`; `test_a_first_of_january_needs_confirmation`; `test_shares_add_up`; `test_best_years` (true run, and None when 27 stands alone); each finding with its condition true and false; `test_two_champions_in_one_season`.

- [ ] **Step 2: Run** `pytest tests/test_aging.py -q`. Expected: FAIL, no module `aging`.
- [ ] **Step 3: Implement `aging.py`.**
- [ ] **Step 4: Run** the same command. Expected: PASS.
- [ ] **Step 5: Write `tests/test_build_aging.py`:** the failure rules; no FIBA folder; an empty current season; and on the real files the reference figures:

```python
def test_the_real_file(payload):
    rows = {r['s']: r for r in payload['rows']}
    assert [r['s'] for r in payload['rows']] == sorted(rows) and payload['first'] == FIRST_FIBA_SEASON
    for s, avg, u24, o30, n35 in [(1991, 26.70, 40.9, 24.1, 5), (2002, 26.53, 34.0, 20.0, 3), (2025, 29.17, 12.3, 43.0, 22)]:
        r = rows[s]
        assert (r['avg'], r['u24'], r['o30'], r['n35']) == (avg, u24, o30, n35), s
    c = payload['curves']
    assert (c['min']['n'], c['pts']['n'], c['impact']['n']) == (3241, 3241, 2001)
    at = lambda k, age: c[k]['v'][age - 20]
    assert at('min', 35) == pytest.approx(-7.79, abs=.01) and at('pts', 33) == pytest.approx(-19.1, abs=.1)
    assert at('impact', 31) == pytest.approx(-0.98, abs=.01) and payload['best'] == [24, 29]
    assert [k['k'] for k in payload['skills']] == ['blk', 'fta', 'pts', 'stl', 'reb', 'ast', 'fg3a']
    first = {k: (v['young'][0]['c'], v['young'][0]['y'], v['young'][0]['d']) for k, v in payload['lists'].items()}
    assert first == {'play': ('009033', 15, 157), 'pts10': ('BED', 16, 151), 'pts20': ('AWO', 17, 47),
                     'pts30': ('005929', 18, 283), 'reb10': ('F117737', 17, 174), 'ast10': ('005929', 17, 347)}
```

  These numbers belong to the seasons finished by 2026-12-30: the season rows and lists of "young" can only change with a new record; the curves change once a year. Tests that a new season would break read their season from the file and say so. All twelve lists are compared once by script with `reference.txt`, all three curves too (`v` within 0.01, `e` within 10%); put the result in the report.
- [ ] **Step 6: Implement `build_aging.py`,** run it, run the tests. Expected: PASS; the script takes under 20 seconds; a second run writes nothing.
- [ ] **Step 7:** Pipeline step and its order test (after `fetch_birth_dates.py`, `build_impact.py`, `build_league_history.py`); a section in `players.md`: file shape, rules, failure, what to rebuild.
- [ ] **Step 8: Commit** `feat: the numbers behind How Players Age`

---

### Task 3: The page

**Files:**
- Create: `docs/how-players-age.html`, `docs/how-players-age.js`, `docs/how-players-age-core.js`, `tests/test_how_players_age_page.py`, `tests/js/how-players-age-core.test.js`, `tests/js/how-players-age-page.test.js`
- Modify: `docs/nav.js` (last in the Players menu, description "When players peak, and the youngest and oldest", words `age youngest oldest young old aging`), `docs/how-the-game-changed.js`, `docs/projections.js` or `.html`, `docs/records.html` (one link each), `tests/js/nav.test.js`, `tests/test_since_texts.py`

**Interfaces:**
- Consumes: `data/aging.json`; `GameChangedCore.chartSpec(data, chart, opts)` for the four trend charts, called with `{rows, current}` and only the rows that have the field; `PlayerNames`, `PlayerLinks`, `ClubLinks`, `SeasonLinks`, `ErrorState`, `fetchJSON`, `plotlyReady`.
- Produces: `PlayersAgeCore` = `{ LISTS, headTiles, curveSpec, changeRows, listRows, ageText, parseQuery, query }`, no DOM.

**Page, top to bottom:** lede; four tiles (average age, minutes of players up to 24, minutes of players 30 and over, players of 35 or more; first against last finished season); `older` with two charts (all clubs, the constant clubs); `shares` with two charts; `peak` with three charts; `skills`; `eras`; "Youngest and oldest" (`id="records"`); "The best scorer at every age"; "This season's clubs by age"; "Every season". A link to `about.html#how-players-age` at the end.

- `curveSpec`: ages 20 to 36, the line, the range as a band, a thin line at 0 labelled "age 27", own y range; hover "Age 31: 2.5 minutes less than at 27 (luck: ±0.8)". `role="img"` with a text that gives the value at 20, 31 and 35.
- `skills` and `eras` are rows with a bar and the text "−31% ±13", not Plotly charts.
- Lists: a select with the six marks and two buttons, Youngest and Oldest. Address `?list=pts20&end=old#records`; unknown values fall back to `play` and `young`; a change replaces the address and leaves other parameters alone. Columns: player, age ("16 years 151 days"), figure, club, game (opponent and date). A SuproLeague game says so. A game of the season being played is marked "this season".
- Below the lists: "Since 1991-92. Qualifying rounds are not counted. {players} players without a known birth date are left out."
- Phone: no sideways scroll of the page at 360 px; targets at least 44 px high; no text under 11 px. Text and tables draw before Plotly and stay when it is blocked.

- [ ] **Step 1: Write the failing JS tests:** core: `ageText(16, 1) === '16 years 1 day'`, `ageText(16, 0) === '16 years'`; `parseQuery('?list=zzz&end=x')` gives `{ list: 'play', end: 'young' }`; `query` keeps a foreign parameter; `curveSpec` draws 17 ages with the band around the line; `headTiles` with and without a current season. Page (with `page-harness.js`): the real file gives every title and text and seven charts; without Plotly all texts and lists are there; the file missing; a name with markup is escaped; `current` null; a list link opens its list; changing the select changes rows and address.
- [ ] **Step 2: Run** `node --test tests/js/how-players-age-*.test.js`. Expected: FAIL.
- [ ] **Step 3: Implement** the core, the page script and the HTML, in the form of `how-the-game-changed.*`.
- [ ] **Step 4: Page test in Python** like `tests/test_how_the_game_changed_page.py` (head, scripts in order, menu place), the three links, the page in `SWITCHED` of `test_since_texts.py`. Run both. Expected: PASS.
- [ ] **Step 5: Look at it** in a browser at 360, 820 and 1280 px, every host but 127.0.0.1 blocked and once with Plotly served from a local copy: all lists, both ends, keyboard use, no console error. Screenshots go to the report.
- [ ] **Step 6: Commit** `feat: How Players Age`

---

### Task 4: About, notes and final checks

**Files:**
- Modify: `docs/about.html`, `superpowers/reference/frontend.md`, `superpowers/reference/season-rollover.md`, `superpowers/feature-ideas.md`, `superpowers/ui-ux-backlog.md`
- Create: `tests/test_about_how_players_age.py`

- [ ] **Step 1: Write the failing test:** the section `id="how-players-age"` is in the contents and in the page list; every figure it quotes equals `aging.json`, read through the seasons the text names (as in `tests/test_about_how_the_game_changed.py`).
- [ ] **Step 2: Write the section:** what the page shows; age on 1 October and exact age; how the curves are made and their two biases, with the second method (each player against his own average gives the same shape and a smaller fall: points -16% instead of -30% at 35); what luck range means; where birth dates come from, the 27 corrections and that Wikidata was the second source; what is left out. These two figures of the second method were checked once by hand: say so in the test file.
- [ ] **Step 3:** Notes: the page in `frontend.md`; in `season-rollover.md`, after a final: run `build_aging.py`, update About's figures and the numbers in `test_build_aging.py`; the feature in `feature-ideas.md` and `ui-ux-backlog.md` as built, not published.
- [ ] **Step 4: Full checks:** `refresh_all.py --no-fetch` once (then restore files that changed only in time stamps); `build_aging.py` in a copy without `data_cache/fiba` and once without `data_cache/suproleague`; the whole Python and JS suites. Expected: all pass, and `git diff` shows only this feature's files.
- [ ] **Step 5: Commit** `docs: How Players Age on About and in the notes`
