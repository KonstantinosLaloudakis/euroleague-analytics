# Leaders by Shot Zone Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The Players tab of Shot Quality can list one part of the court at a time: who makes the most and who is most accurate, in a season or over a career, with the luck range.

**Architecture:** A new pure module `shot_zones.py` counts attempts and makes per player and zone from the shots `build_shot_quality.py` already loads. The builder writes one new file per season and one career file, made from the season files. The page draws the lists from those files; "Anywhere" stays exactly as it is.

**Tech Stack:** Python (pandas, numpy), vanilla JS, pytest, `node --test`. Nothing new.

**Spec:** `superpowers/specs/2026-12-29-zone-leaders-design.md`

## Global Constraints
- Every existing file in `docs/data/shots/` stays byte for byte as it is. New files only in `docs/data/shots/zones/`.
- Zones, in this order, with these keys everywhere (files, address, code): `close` = a two within 300 cm; `long` = any other two; `corner` and `other` = threes whose `sector` from `shot_quality.prepare` is `corner` and `above`. Every phase counts. Shots at exactly (0, 0) or without coordinates are left out, twos and threes alike.
- Minimum attempts: season 60 / 30 / 25 / 60, career 300 / 150 / 100 / 300. The season being played: `round(minimum * min_fga_current(gp_max) / 150)`.
- League accuracy = makes / attempts of all players in that zone and season. No other correction. The mark is `shot_quality.mark_beyond`, once per list, given `pts` = makes, `xpts` = expected makes, `var` = n p (1 - p).
- Names on the page: "Close twos", "Long twos", "Corner threes", "Other threes". Never "rim" or "mid-range" for them. Never "skill", "proven", "lucky", "real", "difficulty" or "contested" in the new texts of the page or About.
- Seasons come from `season_config`; no year in Python code (`tests/test_no_hardcoded_season.py`).
- Page text: plain, short English, at least 12px, everything put into HTML escaped, no sideways scroll of a zone table at 360px.
- No requests to any site. Never stage `*_fetched.json`.

## Review Focus
1. **A zone file missing or not loading.** One line says so, and "Anywhere" still works. Without `career.json` a season's list still shows, only without the sentence about the season after. (Task 2)
2. **One season's zone file missing when the careers are built.** The old `career.json` stays: careers that silently lack a season are worse than careers a day old. (Task 1)
3. **The first weeks of a season:** the minimum falls to 20 / 10 / 8 / 20 and no lower, and a list with nobody in it says so. (Tasks 1 and 2)
4. **An odd address:** `?from=xyz`, `?from=corner&sort=making`, `?tab=teams&from=corner`. The page opens on something sensible. (Task 2)
5. **Quick changes of zone and season:** the last choice is the one shown. (Task 2)

---

### Task 1: The numbers

**Files:**
- Create: `shot_zones.py`, `tests/test_shot_zones.py`
- Modify: `build_shot_quality.py` (docstring, `build_current`, `build_seasons`, `build_all`, `main`)
- Data: `docs/data/shots/zones/{S}.json` for every season, `docs/data/shots/zones/career.json`
- Test: also `tests/test_build_shot_quality.py`

**Interfaces:**
- Consumes: `build_shot_quality.load_season(...)` (columns `code, name, team, value, sector, d, made`; `attrs['gp_max']`), `min_fga_current(gp_max)`, `shot_quality.mark_beyond(rows)`, `build_onoff.write_if_changed(path, obj)`.
- Produces in `shot_zones.py` (pure, no file access):
  - `CLOSE_CM = 300`, `ZONES = ('close', 'long', 'corner', 'other')`, `MIN_SEASON`, `MIN_CAREER` (dicts by zone)
  - `season_min(floor: int) -> dict` with `floor` = the attempts the page's main list asks for that season (150 for a finished one)
  - `season_zones(season: int, df: DataFrame, floor: int) -> dict`:
    `{"season", "min": {zone: n}, "league": {zone: [att, made]}, "left_out": [att, made], "players": [{"code", "name", "teams": [most attempts first], zone: [att, made], ...}], "beyond": {zone: [codes]}}`. Players sorted by code; every player with a shot in a zone; a zone he never shot from is absent. `teams` as in `season_payload`.
  - `career_zones(files: {season: payload}, completed: list) -> dict`:
    `{"min": MIN_CAREER, "lists": {zone: [{"code", "name", "first", "last", "fga", "made", "exp", "var", "beyond"?}]}, "check": {"from", "to", "zones": {zone: {...}}}}`. `first`/`last` = seasons with a shot from that zone; `name` = the newest season's; `exp` and `var` summed over seasons, rounded to 3 decimals; lists sorted by `(made - exp) / fga`, best first, then code.
  - `check["zones"][zone]`, finished seasons only, always with the full season minimum and recomputed from the counts (not from the stored marks): `share` (3 decimals, of all shots in the zones), `league` (3, last finished season), `listed`, `marked` (last finished season), `marked_per_season` (1), `next: {r (2), n}` (FG% above the league, one season and the next, listed in both), `top5: {now (3), next (3), n}` (each season's five most accurate that are listed again the next season), `careers: {listed, marked, above}`, `odd_even: {r (2), n}` (odd against even seasons, at least half the career minimum in each). A correlation over fewer than 3 pairs, or a mean over none, is `None`.

- [ ] **Step 1: Write the failing tests of the pure module** in `tests/test_shot_zones.py`, with a helper that builds a prepared frame from rows `(code, team, value, x, y, made)` through `shot_quality.prepare`:

```python
def test_a_shot_is_in_one_zone():
    # (value, x, y) -> zone
    assert zone_of(2, 0, 300) == 'close' and zone_of(2, 0, 301) == 'long'
    assert zone_of(2, 0, 900) == 'long'                       # a two far behind the line is still a two
    assert zone_of(3, 600, 300) == 'corner' and zone_of(3, -650, 0) == 'corner'
    assert zone_of(3, 599, 300) == 'other' and zone_of(3, 600, 301) == 'other'

def test_shots_at_the_origin_or_without_coordinates_are_left_out_and_counted():
    # a made two and a missed three at (0, 0), a made two without coordinates
    assert payload['left_out'] == [3, 2] and payload['players'] == []

def test_season_min_follows_the_main_lists_minimum():
    assert season_min(150) == MIN_SEASON == {'close': 60, 'long': 30, 'corner': 25, 'other': 60}
    assert season_min(75) == {'close': 30, 'long': 15, 'corner': 12, 'other': 30}
    assert season_min(50) == {'close': 20, 'long': 10, 'corner': 8, 'other': 20}

def test_the_league_counts_everyone_and_the_mark_only_the_listed():
    # league 40% from the corner over 1,000 shots; A makes 45 of 60, B 9 of 10 (under the minimum)
    assert payload['league']['corner'] == [1000, 400]
    assert payload['beyond']['corner'] == ['A']

def test_a_traded_player_has_one_row_teams_by_attempts()          # teams == ['BBB', 'AAA'], one player
def test_career_weights_the_league_by_his_attempts_in_each_season():
    # 100 of 200 when the league made 40%, 30 of 100 when it made 50%
    assert row['exp'] == 130.0 and row['var'] == 73.0 and (row['first'], row['last']) == (S1, S2)
def test_career_lists_need_the_career_minimum()                   # 299 close twos: not listed; 300: listed
def test_check_leaves_out_the_season_being_played()               # adding it changes the lists, not `check`
def test_top5_pairs_only_those_listed_again()                     # one of five missing next season: n == 4, now = mean of the four
def test_check_with_one_finished_season_has_none_not_nan()        # next.r, top5.now, odd_even.r are None
```

- [ ] **Step 2: Run them and see them fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_shot_zones.py -q` — Expected: FAIL, no module `shot_zones`.

- [ ] **Step 3: Write `shot_zones.py`.** The module docstring states the zones, why close ends at 3 m (arenas record twos differently: spec, "What the data says") and what the mark tests.

- [ ] **Step 4: Run them again.** Expected: PASS.

- [ ] **Step 5: Write the failing builder tests** in `tests/test_build_shot_quality.py`, with its `_run_all` and `_load`:

```python
def test_all_writes_the_zone_files(tmp_path):
    d = _run_all(tmp_path)
    for s in SEASONS:
        z, main = _load(d, f'zones/{s}.json'), _load(d, f'{s}.json')
        assert sum(n for n, _ in z['league'].values()) + z['left_out'][0] == main['league']['fga']
    assert set(_load(d, 'zones/career.json')['lists']) == set(shot_zones.ZONES)

def test_zones_flag_writes_only_the_zone_files(tmp_path)          # _snapshot of every other file unchanged; works without index.json
def test_default_run_writes_this_season_and_the_careers(tmp_path) # after deleting zones/{current}.json and career.json, both are back and equal
def test_careers_stay_when_a_season_file_is_missing(tmp_path, capsys):
    # delete zones/{SEASONS[0]}.json, change career.json's text, run the default: career.json untouched, the season named in the output, exit 0
def test_the_season_being_played_has_a_scaled_minimum(tmp_path)   # min == season_min(min_fga_current(gp_max))
```

- [ ] **Step 6: Run them and see them fail**, then **Step 7: implement in `build_shot_quality.py`**

  - `_write_zones(out_dir, season, df, floor)`, called wherever `_write_season` is called, with the same `floor`; makes the folder.
  - `_write_zone_careers(out_dir)`, called once at the end of `build_current`, `build_seasons` and `build_all`. It needs a zone file for every `{S}.json` in `out_dir`; if one is missing it prints which, writes nothing and the run goes on.
  - `build_zones(root, cache_dir, out_dir)` behind a new flag `--zones`: only the zone files of every season and the careers. It needs no stored rates, so `main` handles it before `stored_constants`.
  - The docstring's lists of files and flags name them.

- [ ] **Step 8: Run both test files.** Expected: PASS.

- [ ] **Step 9: Build the data and prove nothing else moved**

```bash
find docs/data/shots -name '*.json' -not -path '*/zones/*' | sort | xargs sha1sum > .superpowers/sdd/shots_before.txt
.venv/Scripts/python.exe build_shot_quality.py --zones
sha1sum -c .superpowers/sdd/shots_before.txt | grep -v ': OK'      # expected: nothing
.venv/Scripts/python.exe .superpowers/sdd/compare_zones.py          # expected: OK
```

`compare_zones.py` compares every player, mark, career and check figure with the test script of the design. If a value differs, stop and report it; do not adjust the code until it fits. Anchors, careers with this season's games so far:

| | Close twos | Long twos | Corner threes | Other threes |
|---|---|---|---|---|
| Listed / marked / above | 296 / 103 / 62 | 199 / 23 / 19 | 109 / 1 / 1 | 188 / 17 / 12 |
| Most accurate against the league | Donta Hall `011196` 551 of 717 | Trajan Langdon `BEB` 87 of 170 | Jon Diebler `004997` 63 of 108 | Alec Peters `008829` 261 of 585 |
| Most made | Jan Vesely `000925` 1,318 | Mike James `005985` 452 | Rodrigue Beaubois `006590` 155 | Sergio Llull `TGB` 641 of 1,997 |

- [ ] **Step 10: Run all tests, commit** (`feat: leaders by shot zone, the numbers`)

Run: `.venv/Scripts/python.exe .superpowers/sdd/runtests.py`. Stage `shot_zones.py`, `build_shot_quality.py`, the two test files and `docs/data/shots/zones/`. The nightly job already commits `docs/data/`, and `refresh_all.py` the whole folder `docs/data/shots`: nothing to add there.

---

### Task 2: The page, About and the notes

**Files:**
- Modify: `docs/shotquality-core.js`, `docs/shotquality.js`, `docs/shotquality.html`, `docs/about.html`, `superpowers/reference/models.md` ("Shot Quality"), `superpowers/reference/frontend.md` (`shotquality.html`: `?from=`), `superpowers/reference/season-rollover.md` (step 7), `superpowers/feature-ideas.md`
- Test: `tests/js/shotquality-core.test.js`, `tests/js/shotquality-page.test.js`, `tests/test_shotquality_page.py`

**Interfaces:**
- Consumes: the two file shapes of Task 1; `sq.index.chance.z`; `Q.chanceSentence(rows, z, career)`, `Q.luckRange(r, z)`, `Q.fmtSigned`, `Q.sortRows`.
- Produces in `ShotQualityCore`:
  - `ZONES`: `[{key, label, where}]` in order, `ZONE_SORTS = ['made', 'fg', 'diff']`
  - `parseParams` also returns `from` (a zone key or null). With `from`, `sort` is checked against `ZONE_SORTS`, without it against `SORTS`; an unknown one is null.
  - `zoneSort(sort, career)`: a valid sort as it is, else `'diff'` for careers and `'made'` for a season
  - `zoneRows(file, zone, sort)`: the listed players of a season; `zoneCareerRows(career, zone, sort)`: the careers. Both return `{code, name, teams?, first?, last?, fga, made, fg, diff, pts, xpts, var, beyond}`, with `fg` and `diff` in percentage points, `pts` = made and `xpts` = expected makes, so `chanceSentence` and `luckRange` work unchanged.
  - `zoneFade(top5)`: the sentence below, or `''` without figures

**Texts (exact):**
- Label of the choice "Shots from"; options "Anywhere", then the four names.
- `where`: close "Twos from within 3 metres of the basket." / long "Twos from more than 3 metres." / corner "Threes from the corners: at least 6 metres to the side of the basket and at most 3 metres up the court from it." / other "Threes from everywhere but the corners."
- Column heads: `#`, Player, Made ("641 of 1,997"), FG% ("32.1%"), Against league ("−3.0", under it "luck ±2.1").
- Above a list: `chanceSentence`, as today; in a season followed by "Of a season's five most accurate, those listed again the next season went from 11.2 points above the league to 4.0 on average." (`check.zones[zone].top5`, one decimal, points of FG%)
- Below a list, first line: `where`, then for a season "The league made 34.9% of them." and "Players with at least 60 attempts from there." (this season: "… from there (scaled to games played this season)."), for careers "Careers with at least 300 attempts from there."
- Second line: "Against league: his FG% minus the league's from the same zone in the same season" + (careers: ", weighted by his attempts in each season") + ". Luck ±: an average shooter with as many attempts lands within this of the league 95 times in 100. This says how often he scores from there, not how hard his shots were." + (close only: " Dunks and layups count as close twos, so big men lead that list.") + " How it works." linking `about.html#zone-leaders`.
- Zone file missing: "The list for this part of the court could not be loaded. Choose Anywhere to see all shots." Nobody listed: today's sentence, "No players meet the minimum attempts for this season yet."

- [ ] **Step 1: Write the failing core tests**

```js
// league 400 of 1,000 from the corner; A 30 of 50, B 10 of 30, C 9 of 10 (minimum 25), D without corner shots
test('zoneRows: the listed only, against the league, with what chance needs', () => {
  const rows = Q.zoneRows(FILE, 'corner', 'made');
  assert.deepEqual(rows.map(r => r.code), ['A', 'B']);
  assert.equal(rows[0].fg, 60); assert.equal(rows[0].diff.toFixed(6), '20.000000');
  assert.equal(rows[0].xpts, 20); assert.equal(rows[0].var, 12); assert.equal(rows[0].beyond, true); assert.equal(rows[1].beyond, false);
  assert.equal((100 * Q.luckRange(rows[0], 1.96)).toFixed(1), '13.6');
});
test('zoneRows of a file without the zone, or no file, is empty')
test('zoneCareerRows uses the stored expected makes', …)          // 100 of 300, exp 130, var 73 -> fg 33.3, diff −10.0
test('zoneSort: made in a season, diff in careers, a valid choice wins')
test('parseParams from', () => {
  assert.equal(Q.parseParams('?from=corner').from, 'corner'); assert.equal(Q.parseParams('?from=xyz').from, null);
  assert.equal(Q.parseParams('?from=corner&sort=making').sort, null); assert.equal(Q.parseParams('?from=corner&sort=fg').sort, 'fg');
  assert.equal(Q.parseParams('?sort=fg').sort, null);
});
test('zoneFade', …)   // {now: .112, next: .04, n: 49} -> the exact sentence; {now: null, next: null, n: 0} -> ''
```

- [ ] **Step 2: Write the failing page tests** (harness as in the file):

```js
test('a zone in a season: most made first, chip, luck in points, the two sentences, the notes')
test('a zone over careers: best against the league first, "Over whole careers", no sentence about the next season')
test('Anywhere is as before', …)                 // body for ?season=2025 equals the body with every zone file set to null, and asks for none of them
test('the choice shows on Players only; More columns not with a zone')   // sq-from-field, sq-more-field .hidden
test('the address keeps the zone and drops the old sort', …)  // change sq-from while sort=pae: replaced ends in 'tab=players&season=2025&from=corner'
test('?tab=teams&from=corner shows the teams, and no from in the address')
test('a missing zone file says so', …)            // zones/2025.json null: the sentence, no table, no page error
test('without career.json a season list stays, without the sentence about the next season')
test('nobody listed yet', …)                      // 'No players meet the minimum attempts for this season yet.'
test('the last choice is shown', …)               // corner then other before the files arrive: only 'Other threes' text in the body
```

- [ ] **Step 3: Run both files and see them fail**

Run: `node --test tests/js/shotquality-core.test.js tests/js/shotquality-page.test.js` — Expected: the new ones FAIL.

- [ ] **Step 4: Implement the page**
  - `shotquality.html`: `<label class="sq-field" id="sq-from-field"><span>Shots from</span><select id="sq-from">…</select></label>` after the season field, the four options with their keys as values and "Anywhere" with an empty one.
  - `shotquality.js`: `state.from`; the zone files and `career.json` cached like the season files (a failed load is asked for again); `zonesView(rows, …)` built with the page's `table`, class `sq-zones` on it. Changing between Anywhere and a zone clears the sort; between two zones it stays. `render` keeps its `token` rule for the new loads.
  - A career row shows its seasons as "2012-13 – 2025-26", without the number of seasons. Small text in `sq-zones` is 12px. At 640px and below the player's cell and the last column's head may wrap.

- [ ] **Step 5: Run the JS tests.** Expected: PASS.

- [ ] **Step 6: Write the failing About test** in `tests/test_shotquality_page.py`: `test_about_zone_leaders_quotes_the_built_figures`. It reads the part from `id="zone-leaders"` to the next `</ul>`, takes the period it names, skips when `check["to"]` is later (as `tests/test_shots_allowed_page.py` does), and else builds each figure below from `career.json`. A second test checks the minimums against `shot_zones.MIN_SEASON` and `MIN_CAREER` and the forbidden words in the part and in the page's new texts.

- [ ] **Step 7: Write About**, `<h4 id="zone-leaders">Leaders by shot zone</h4>` right after the "Beyond chance" list, in that list's form:

> The Players tab of Shot Quality can list one part of the court at a time: who makes the most from there, and who is most accurate.
> - **Zones** — Close twos are twos from within 3 metres of the basket, dunks and layups included; long twos are all other twos. Corner threes are taken at least 6 metres to the side of the basket and at most 3 metres up the court from it; other threes are the rest. Shots recorded without a location are left out.
> - **Against the league** — His FG% minus the league's from the same zone in the same season; over a career, weighted by his attempts in each season. It does not look at where inside a zone he shoots, so players who shoot from the easier end of it gain.
> - **Who is listed** — In a season 60 close twos, 30 long twos, 25 corner threes or 60 other threes, scaled to games played in the current one; over a career 300, 150, 100 or 300. The luck range and the mark work as above, for each list on its own.
> - **Why 3 metres** — Arenas record twos differently. Within 1.5 metres, the page's rim, visiting teams' accuracy typically differs by about 5 points of FG% from one arena to another. Within 3 metres it is about 2.5.
> - **What a season says** — In the finished seasons up to 2025-26 a list had on average 4.6 marked players for close twos, 0.3 for long twos, 0.0 for corner threes and 0.3 for other threes. Of a season's five most accurate, those listed again went from 14.6 points above the league to 8.1 the next season for close twos, from 15.8 to 6.6 for long twos, from 13.5 to 4.8 for corner threes and from 11.2 to 4.0 for other threes. So a season opens with who made the most.
> - **What a career says** — Up to 2025-26, 101 of 284 careers are marked for close twos, 20 of 193 for long twos, 1 of 106 for corner threes and 15 of 181 for other threes. The page also counts the season being played, so its figures differ.

- [ ] **Step 8: Run the Python page tests.** Expected: PASS.

- [ ] **Step 9: Look at it in a browser** (every host but 127.0.0.1 blocked before the first page opens), at 1280px and 360px: each zone in 2025-26, in the season being played and over careers; `?from=corner&season=career`; Anywhere; a zone file answered with 404. At 360px: `document.documentElement.scrollWidth` = 360 and each zone table no wider than its box. Save screenshots in the plan's workspace.

- [ ] **Step 10: Notes**
  - `models.md`: the two file shapes, the `--zones` flag, the rule that careers wait for every season file, why close ends at 3 m, and the words not used.
  - `season-rollover.md`, step 7: `build_shot_quality.py --all` also rewrites `docs/data/shots/zones/`; update the figures in `about.html#zone-leaders` (all in `check` of `career.json`; the arena figures come from a one-off test and stay).
  - `feature-ideas.md`: an entry in the form of its neighbours, "(2026-12-29, branch `feat/zone-leaders`, merge to come)".

- [ ] **Step 11: Run all tests, commit** (`feat: leaders by shot zone on Shot Quality`)

Run: `.venv/Scripts/python.exe .superpowers/sdd/runtests.py`
