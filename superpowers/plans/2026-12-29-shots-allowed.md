# Opponents' Shots With Him On Court Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The teammates card of the On/Off page gets a second part: how opponents' shots change with a player on court, over his career.

**Architecture:** `teammate_shots.py` already matches shots to the ten players on court and compares each shooter with himself. It learns to look at the defending five and to take a list of measures; a new module `shots_allowed.py` turns the totals into the published file. `build_teammate_shots.py` writes both files from one reading of a season. The page draws two independent parts in one box.

**Tech Stack:** Python (pandas, numpy), vanilla JS, pytest, `node --test`. Nothing new.

**Spec:** `superpowers/specs/2026-12-29-shots-allowed-design.md`

## Global Constraints
- `docs/data/teammate_shots.json`, `data_cache/teammate_shots_{S}.json` and every other published file stay byte for byte as they are.
- Rules shared with the teammates' part, never copied: ten known players, no garbage time, all phases, `MIN_SHOTS` 150 on each side per club-season, `LISTED` 2,000 per career, the variance from games, `shot_quality.mark_beyond`.
- Three measures: `pts` (points scored, per 50 shots), `q` (expected points, per 50 shots), `rim` (shots at the rim, per 100 shots). All are with him less without him, one decimal, never `-0.0`.
- Seasons come from `season_config`; no year in Python code (`tests/test_no_hardcoded_season.py`).
- Page text: plain, short English, at least 12px, everything put into HTML escaped, no sideways scroll at 360px. Fewer and more in words, no plus or minus signs.
- Never on the page or in About: "stops", "best defender", "rim protector", "makes opponents miss", "lockdown".
- No single seasons, no ranking, no numbers in the lists of marked players.
- No requests to any site. Never stage `*_fetched.json`.

## Review Focus
1. **One of the two files is missing or of another shape.** The other part still draws; without both there is no card, as today. (Task 2)
2. **A player listed in one part only** (56 here, 2 there): numbers in one part, one line in the other. (Task 2)
3. **This season's lineups or shots late or incomplete.** Both old files stay, exit 0. (Task 1)
4. **A difference that rounds to 0.0,** or a range of 0.0: no "0.0 points fewer", no mark on it by rounding. (Task 2)
5. **A link to the second part** (`#shots-allowed`) and quick changes of player: it scrolls once, and the last player's card stays. (Task 2)

---

### Task 1: The numbers

**Files:**
- Create: `shots_allowed.py`, `tests/test_shots_allowed.py`
- Modify: `teammate_shots.py`, `build_teammate_shots.py`, `.github/workflows/refresh_data.yml` (the `git add` line), `refresh_all.py` (the list with `teammate_shots.json`)
- Data: `data_cache/shots_allowed_{S}.json` for every season, `docs/data/shots_allowed.json`
- Test: also `tests/test_teammate_shots.py`, `tests/test_build_teammate_shots.py`

**Interfaces:**
- `teammate_shots.match(shots, lineups, box, fallback, wp, sides=False)`: with `sides=True` the counted shots also have `opp` (the defending club) and `against` (its five codes). Without it, the same frame as today.
- `teammate_shots.club_seasons(shots, measures=MEASURES)`, `careers(rows, measures=MEASURES)`, `marks(careers, listed, measure='q')`. New measure `p` = points. Helpers that `shots_allowed.py` needs lose their underscore (`rows`, `careers`, `is_listed`, `lift`, `se`, `marks`, `correlation`); update their callers and tests.
- `shots_allowed.club_seasons(matched) -> {code: {club: totals}}`: calls the shared function on the frame with `team = opp`, `five = against`, `measures=('p', 'q', 'rim')`.
- `shots_allowed.payload(totals, open_season=None) -> dict`.

```
data_cache/shots_allowed_{S}.json   {season, players: {code: {name, clubs: {CLUB: {on, off, g, w, p: [a, v], q: [a, v], rim: [a, v]}}}}}
docs/data/shots_allowed.json
  season, listed, min
  players  {code: {on, off, pts: [d, r], q: [d, r], rim: [d, r]}}      a third element 1 where the measure is beyond chance
  marked   {pts: [[code, name, 1 more or -1 fewer]...] by name, q: ..., rim: ...}
  check    completed seasons only: {from, to, listed, pts, q, rim}, each measure {marked, up, spread, season_r: [r, pairs], halves: [r, players]}
```

**Decisions:**
- `spread` = real spread between listed players as in `teammate_shots` (`sqrt(max(0, var(lift) - mean(se^2)))`), in the measure's unit. `season_r`: consecutive club-seasons with `PAIR` (300) on each side. `halves`: careers of odd against even seasons, 2,000 on each side in both halves.
- The builder keeps its command line and its failure rules, and applies them to both files: a completed season without either total stops the run (exit 1, nothing written); trouble with the current season keeps all old files (exit 0). Both payloads are made before anything is written.
- Its printed summary names both files. Its docstring describes both.

- [ ] **Step 1: Failing tests.**

```python
# tests/test_shots_allowed.py, made-up shots as in test_teammate_shots.py
def test_one_opposing_shooter_by_hand():        # X shoots 1.2 and 1.0 (3 and 0 points) with P on court, 0.8 and 1.0 (0 and 2) without, two games: q lift 0.2, pts lift 0.5
def test_the_defending_five_is_the_other_clubs():        # match(sides=True): opp and against of a shot by AAA are BBB and its five
def test_match_without_sides_is_as_before():             # same columns and values
def test_a_players_own_shots_and_his_teammates_never_count():
def test_a_planted_effect_comes_back():         # 0.10 points a shot planted for one defender over 6,000 shots: inside d +- r
def test_no_effect_is_marked_rarely():          # 200 players without an effect, fixed seed: at most 5% outside their range, 0 or 1 marked
def test_payload_shape_and_rounding():          # pts and q per 50, rim per 100, one decimal, never '-0.0', third element only where marked
def test_check_leaves_the_open_season_out():
def test_the_measures_are_marked_each_on_its_own():
# tests/test_build_teammate_shots.py
def test_all_writes_both_totals_and_both_files(world):
def test_current_season_trouble_keeps_all_four_files(world):
def test_a_completed_season_without_allowed_totals_stops_the_run(world):
def test_the_committed_allowed_file_is_what_its_totals_give():
def test_the_workflow_commits_the_new_totals():          # refresh_data.yml names data_cache/shots_allowed_*.json, refresh_all.py docs/data/shots_allowed.json
```

- [ ] **Step 2:** Run `pytest tests/test_shots_allowed.py tests/test_teammate_shots.py tests/test_build_teammate_shots.py -q`; expected: the new tests fail, the old ones pass.
- [ ] **Step 3:** Implement. Run the same command; expected: all pass.
- [ ] **Step 4:** `build_teammate_shots.py --all` (all lineup files are in `data_cache/`; about half a minute). `git status` must show only new files. Compare with the test scripts of 2026-12-29, all seasons, this season up to its 190 games:

| Player | Shots with / without | Points | Shot quality | At the rim |
|---|---|---|---|---|
| Tavares `005791` | 11,557 / 8,360 | -3.9 ±1.9, marked | -0.8 ±0.4, marked | -3.3 ±1.1, marked |
| Costello `010444` | 3,907 / 4,063 | -7.1 ±2.8, marked | -0.4 ±0.6 | -2.4 ±1.9, not marked |
| Diop `003540` | 2,479 / 7,581 | -2.7 ±3.0 | -1.7 ±0.8, marked | -2.8 ±2.2, not marked |

376 listed; 2 marked by points, 10 by shot quality, 21 at the rim. A difference is a reason to stop and ask, not to adjust.

- [ ] **Step 5:** All Python and JS tests; a second default run changes no file.
- [ ] **Step 6:** Commit code and data: `feat: opponents' shots with a player on court, the numbers`.

---

### Task 2: The card, About and the notes

**Files:**
- Create: `docs/shots-allowed-core.js`, `tests/js/shots-allowed-core.test.js`, `tests/test_shots_allowed_page.py`
- Modify: `docs/onoff.html` (script, styles), `docs/onoff.js`, `docs/about.html`, `superpowers/reference/players.md`, `frontend.md`, `season-rollover.md`, `superpowers/feature-ideas.md`
- Test: also `tests/js/onoff-page.test.js`, `tests/test_teammate_shots_page.py`

**Interfaces:**
- Consumes `docs/data/shots_allowed.json` as Task 1 writes it.
- `ShotsAllowedCore.model(file, code)`: `null` for a missing or other-shaped file; `{listed: false, line}`; else `{listed: true, sub, lines: [{html parts: before, strong, after, luck, beyond, say}], outside, based, note}`. `ShotsAllowedCore.markedLists(file)`: `[{head, players: [{code, name}]}]` without empty lists, `null` when nobody is marked. No DOM, like `teammate-shots-core.js`.

**Exact words** (`X` = one decimal, no sign):

| | Fewer | More | 0.0 |
|---|---|---|---|
| `pts` | Opponents score **X points fewer** per 50 shots | Opponents score **X points more** per 50 shots | Opponents score **as many points** per 50 shots |
| `q` | Their shots are worth **X expected points less** per 50 shots, from where they are taken | … **X expected points more** … | Their shots are worth **the same**, from where they are taken |
| `rim` | **X fewer** of every 100 shots are at the rim | **X more** of every 100 shots are at the rim | **As many** of every 100 shots are at the rim |

- Title "Opponents' shots with him on court"; sub-line "Career, all seasons since 2007-08. Garbage time is always left out."
- Under each line: "luck alone: about ±X", then the chip `Beyond chance` (link `about.html#shots-allowed`) when marked, or "This could be luck." when |d| <= r as printed.
- A line outside its range without a mark: the teammates' sentence ("That is outside the luck range, but among N players about 1 in 20 land outside by luck alone, so only the clearest cases are marked."), once below the three lines however many there are, naming nothing else.
- "Based on 11,557 opponent shots with him on court and 8,360 without."
- Fold-out "Players marked Beyond chance", list heads: "Opponents scored less", "Opponents scored more", "Shots worth less", "Shots worth more", "Fewer shots at the rim", "More shots at the rim". Names link to `onoff.html?code=X#shots-allowed`.
- Note: "Each opposing shooter is compared with himself, in the same season, with this player on court and without him. Free throws, turnovers and rebounds are not counted. A player cannot be fully told apart from the teammates he defends with. This is what happened, not a forecast." and the link "How it works".
- Not listed: the title and "No number for this player: it takes 2,000 opponent shots with him on court and 2,000 without, counting only seasons at a club with 150 of each." The fold-out may follow.

**Decisions:**
- One box (`#teammates`), the new part in `<div id="shots-allowed">` below the old one with a line between them. The box shows when at least one part has a model. Both files are asked for together; a failed one counts as missing.
- `oo.toCard` remembers which of the two anchors the address had and scrolls to that one, once.
- **About:** a section `#shots-allowed` after `#teammate-shots`, in the contents too: method in short, the figures of `check` (listed; marked, spread and both correlations per measure), why careers only, why points are shown although they are mostly luck, what is not seen. The teammates' section says "So this part of the card stops at the quality of the shot." `#on-off` names the new part.
- **Reference:** `players.md` (file, rules, builder), `frontend.md` (anchor, core file), `season-rollover.md` (the figures in About with the teammates' step). `feature-ideas.md`: shipped entry, "merge to come".

- [ ] **Step 1: Failing tests.**

```js
// shots-allowed-core.test.js
test('Tavares: three lines in words, three ranges, three chips, no excuse')
test('more instead of fewer for a positive difference')
test('0.0 has words of its own and never a sign')
test('inside the range as printed: this could be luck; outside without a mark: the sentence once')
test('not listed: one line with the minimum and no numbers')
test('lists by measure and side, empty ones left out, no numbers')
test('a missing or other-shaped file gives null')
// onoff-page.test.js
test('both parts stand in one box, the teammates first')
test('one file missing: the other part alone; both missing: no card')
test('listed in one part only')
test('a link with #shots-allowed scrolls to that part once')
test('quick changes of player leave the last one\'s two parts')
```

```python
# test_shots_allowed_page.py
def test_the_core_loads_before_the_page_script():
def test_neither_card_nor_about_uses_the_forbidden_words():
def test_about_quotes_the_built_figures():      # against check; skipped once a later season is finished, as in test_teammate_shots_page.py
def test_about_links_both_ways():               # contents, #on-off, #teammate-shots
```

- [ ] **Step 2:** Run them; expected: failures.
- [ ] **Step 3:** Implement the core and the page; run the JS tests; expected: pass.
- [ ] **Step 4:** Write About and the notes; run the Python page tests; expected: pass.
- [ ] **Step 5:** All tests. Look at 1280px and 360px: Tavares (three marks), Costello, Hines, a player listed in one part only, one listed in neither, the page with `shots_allowed.json` blocked, and both links with an anchor.
- [ ] **Step 6:** Commit: `feat: opponents' shots on the On/Off card, with About and notes`.
