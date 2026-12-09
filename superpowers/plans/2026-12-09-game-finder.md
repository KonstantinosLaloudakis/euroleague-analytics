# Game Finder Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Game Finder page that answers "has anyone ever…?" questions over every player box score since 2007-08, with shareable URLs.

**Architecture:** `build_player_pages.py` writes compact column-major per-season files to `docs/data/finder/` from the same alias-remapped games frame it already uses for career pages. A pure module `docs/finder-core.js` (browser global + Node export) holds decoding, filtering, grouping, sorting and URL encoding; `docs/finder.js` is the page glue (loading, form, tables, history).

**Tech Stack:** Python 3 + pandas (pipeline), vanilla JS (no build step), pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-09-game-finder-design.md`

## Global Constraints

- Static site, no build step, vanilla JS; use the shared helpers `PlayerNames`, `PlayerLinks`, `TeamLogos`, `nav.js` (never format names or logos ad hoc).
- Never hardcode a season, in Python or JS: the season list and current season come from `docs/data/finder/index.json` (Python side: `season_config`).
- New page follows the compact header (`tests/test_page_header.py`: one `<header class="page-head">` inside `<main>`, one `<h1>`, no emoji) and the nav rule (`<nav class="site-nav" id="site-nav" aria-label="Main"></nav>` + `<script src="nav.js"></script>`).
- Nav: History group, "Game Finder", next to All-Time Records.
- Booleans 1/0; minutes stored as whole seconds (rounded to the nearest second); a MIN condition compares in minutes (seconds / 60).
- Phases: `RS` Regular season, `TS` Top 16, `PI` Play-in, `PO` Playoffs, `FF` Final Four; none checked = any phase.
- Condition stats: PTS, REB, OREB, DREB, AST, STL, BLK, TOV, PF, PIR, 3PM, 3PA, 2PM, 2PA, FTM, FTA, MIN, +/-. Comparators ≥ and ≤. Up to 6 conditions; the URL decoder keeps the first 6 valid ones.
- Double-double / triple-double: two / three of PTS, REB, AST, STL, BLK at 10+.
- Same write-if-changed rule and missing-CSV guard as the game files; byte-identical output on reruns.
- Opening the page with no query runs: current season, PTS ≥ 30, Games view; if that finds fewer than 10 games, the previous season instead.
- Players view's stat column: best value of the first condition's stat (highest for ≥, lowest for ≤); with no conditions, best PTS.
- Unknown or invalid URL parameters are ignored, never an error.
- Plans/specs live in `superpowers/`, never `docs/` (Pages publishes `docs/`).

## Review Focus

1. **Current season has no file yet** (index's `current` is not in `seasons`, e.g. before round 1): the default search must fall back to the latest season that exists, never show an error or an endless "Loading". Pinned by `test_default_seasons_when_current_missing` (Task 2).
2. **A URL whose season range is outside the data or reversed** (`from=1990&to=2099`, `from=2020&to=2010`): clamp to available seasons and swap a reversed range, rather than loading nothing. Pinned by `test_decode_clamps_and_swaps_range` (Task 2).
3. **A season file that fails to load** (404 or network error mid-search): the search still finishes with the seasons that loaded and says which failed. Checked in the browser step of Task 3.
4. **Typing a player name and pressing Search without picking a suggestion**: if exactly one player matches, use them; otherwise show "Pick a player from the list" and don't search. Checked in the browser step of Task 3.
5. **Ties when sorting** (many 30-point games): order must be stable and identical for everyone opening the same URL — tie-break newest date, then gamecode, then player code. Pinned by `test_sort_ties_are_deterministic` (Task 2).

---

### Task 1: Finder data files from the pipeline

**Files:**
- Modify: `player_pages.py` (add `FINDER_COLS`, `finder_season`)
- Modify: `build_player_pages.py` (new `finder_dir` parameter and outputs)
- Test: `tests/test_player_pages.py`, `tests/test_build_player_pages.py`

**Interfaces:**
- Consumes: the alias-remapped `games` DataFrame inside `build()` (columns per `player_games.COLUMNS`), `new_players` (career dict, `{code: {'name': 'LAST, FIRST', ...}}`), `_dump`, `_write_if_changed`, `_cell`/`_SRC` in `player_pages.py`.
- Produces:
  - `player_pages.FINDER_COLS = ['p', 'gc', 'date', 'ph', 'rd', 'team', 'opp', 'home', 'won', 'tp', 'op', 'st', 'sec', 'pts', 'fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta', 'oreb', 'dreb', 'reb', 'ast', 'stl', 'tov', 'blk', 'pf', 'pir', 'pm']` — `p` is the player code, `sec` is minutes × 60 rounded to an int; every other key means what it means in `GAME_COLS`.
  - `player_pages.finder_season(season: int, sg: pd.DataFrame) -> dict` returning `{'season': season, 'cols': FINDER_COLS, 'data': [[...col values...], ...]}` (one list per column, same length), rows ordered by date, gamecode, team, player code.
  - Files: `docs/data/finder/{S}.json` per season; `docs/data/finder/players.json` = `{code: name}` with keys sorted; `docs/data/finder/index.json` = `{"seasons": [sorted ints], "current": CURRENT_SEASON, "teams": [sorted codes appearing as team or opp in any season]}`.
  - `build(..., finder_dir=FINDER_DIR)` with `FINDER_DIR = os.path.join('docs', 'data', 'finder')`; `finder_dir=None` skips finder output. Report gains `finder_written` and `finder_unchanged` counts.

- [ ] **Step 1: Write the failing tests**

In `tests/test_player_pages.py`:

```python
def test_finder_season_is_column_major_and_ordered():
    sg = _df(dict(player_id='B', gamecode=2, date='2008-10-21', minutes=20.5),
             dict(player_id='A', gamecode=2, date='2008-10-21', minutes=30.0),
             dict(player_id='C', gamecode=1, date='2008-10-20', minutes=0.99))
    f = finder_season(2008, sg)
    assert f['season'] == 2008 and f['cols'] == FINDER_COLS
    assert len(f['data']) == len(FINDER_COLS)
    assert all(len(col) == 3 for col in f['data'])
    p = f['data'][FINDER_COLS.index('p')]
    assert p == ['C', 'A', 'B']                     # date, then gamecode, then team, then code
    sec = f['data'][FINDER_COLS.index('sec')]
    assert sec == [59, 1800, 1230] and all(isinstance(s, int) for s in sec)
    home = f['data'][FINDER_COLS.index('home')]
    assert set(home) <= {0, 1}
```

(`_df(*rows)` is the file's existing helper; it fills defaults through `_g`.)

In `tests/test_build_player_pages.py` (`_setup` gains `finder_dir=str(tmp_path / 'finder')` in the returned kwargs):

```python
def test_build_writes_finder_files(tmp_path):
    kw = _setup(tmp_path, ROWS)
    rep = build(**kw)
    fdir = tmp_path / 'finder'
    season = json.loads((fdir / '2008.json').read_text(encoding='utf-8'))
    assert season['season'] == 2008 and len(season['data'][0]) == 2
    players = json.loads((fdir / 'players.json').read_text(encoding='utf-8'))
    assert players == {'P1': 'DOE, JOHN', 'P2': 'ROE, RICHARD'}
    index = json.loads((fdir / 'index.json').read_text(encoding='utf-8'))
    assert index['seasons'] == [2008] and index['teams'] == ['BAR', 'IST']   # team and opp codes
    assert index['current'] == CURRENT_SEASON   # from season_config
    assert rep['finder_written'] == 3

def test_finder_uses_aliased_codes(tmp_path):
    # same setup as test_build_applies_alias: the finder file must carry the remapped code, never the alias
    ...  # assert the alias code is absent from finder/2008.json 'p' column and from players.json

def test_finder_files_are_byte_identical_on_rerun(tmp_path):
    kw = _setup(tmp_path, ROWS)
    build(**kw)
    before = {p.name: p.read_bytes() for p in (tmp_path / 'finder').iterdir()}
    rep = build(**kw)
    assert {p.name: p.read_bytes() for p in (tmp_path / 'finder').iterdir()} == before
    assert rep['finder_written'] == 0 and rep['finder_unchanged'] == 3

def test_finder_not_written_when_required_csv_missing(tmp_path):
    kw = _setup(tmp_path, ROWS)
    kw['required_seasons'] = [2008, 2009]
    build(**kw)
    assert not (tmp_path / 'finder').exists()
```

Fill in `test_finder_uses_aliased_codes` by reusing the setup of the existing `test_build_applies_alias`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_player_pages.py tests/test_build_player_pages.py -q`
Expected: FAIL (`finder_season` / `FINDER_COLS` not defined; no `finder` directory).

- [ ] **Step 3: Implement `finder_season` in `player_pages.py` and the finder outputs in `build()`**

Reuse `_cell` and `_SRC` for every column except `p` (`player_id`) and `sec` (`int(round(minutes * 60))`). In `build()`, write the finder files after the game files, from the same `games` frame; `players.json` names come from `new_players[code]['name']`, falling back to the latest `player_name` in the CSV rows for that code. Print one line in `__main__`: `Finder: {finder_written} written, {finder_unchanged} unchanged`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/Scripts/python.exe -m pytest tests/ -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add player_pages.py build_player_pages.py tests/test_player_pages.py tests/test_build_player_pages.py
git commit -m "feat: per-season Game Finder data files from the player-pages build"
```

---

### Task 2: Finder logic module

**Files:**
- Create: `docs/finder-core.js`
- Test: `tests/js/finder-core.test.js`

**Interfaces:**
- Consumes: the season-file shape from Task 1 (`{season, cols, data}` with `FINDER_COLS`).
- Produces `FinderCore` (global `window.FinderCore`; `module.exports` in Node), all pure:
  - `STATS`: ordered object `{pts, reb, oreb, dreb, ast, stl, blk, tov, pf, pir, fg3m, fg3a, fg2m, fg2a, ftm, fta, min, pm}`, each `{label, get(row) -> number}`; labels `PTS, REB, OREB, DREB, AST, STL, BLK, TOV, PF, PIR, 3PM, 3PA, 2PM, 2PA, FTM, FTA, MIN, +/-`; `min.get` = `row.sec / 60`.
  - `PHASES = ['RS', 'TS', 'PI', 'PO', 'FF']`, `PHASE_LABELS = {RS: 'Regular season', TS: 'Top 16', PI: 'Play-in', PO: 'Playoffs', FF: 'Final Four'}`, `MAX_CONDS = 6`.
  - Search object: `{from: int, to: int, phases: string[], team: string, opp: string, ha: ''|'home'|'away', res: ''|'W'|'L', role: ''|'starter'|'bench', dd: bool, td: bool, player: string, conds: [{stat, op: 'ge'|'le', val: number}], view: 'games'|'players', sort: {key: string, dir: 'asc'|'desc'}|null}`.
  - `decodeSeason(file) -> row[]` (objects keyed by `cols`, plus `season`).
  - `tens(row) -> int` (count of pts, reb, ast, stl, blk ≥ 10).
  - `matchRow(row, search) -> bool`; `filterRows(rows, search) -> row[]`.
  - `defaultSort(search) -> {key, dir}`: first condition's stat, `desc` for `ge` and `asc` for `le`; `{key: 'date', dir: 'desc'}` with no conditions.
  - `sortRows(rows, sort) -> row[]` (new array; ties: date desc, then gc asc, then p asc).
  - `groupByPlayer(rows, search) -> [{p, games, first, last, best}]`, sorted by games desc, then best (better first), then p.
  - `encodeSearch(search) -> string` (query string without `?`, defaults omitted) and `decodeSearch(query: string, seasons: int[], current: int) -> search`.
  - `defaultSearch(seasons: int[], current: int) -> search` and `fallbackSearch(search, seasons) -> search|null` (the previous season, or null if none).
  - `seasonsInRange(search, seasons) -> int[]`.
  - URL parameter names: `from`, `to`, `ph` (comma list), `team`, `opp`, `ha`, `res`, `role`, `dd=1`, `td=1`, `p`, `c` (repeated, `stat:op:val`, e.g. `c=pts:ge:30`), `view=players`, `sort=key:dir`.

- [ ] **Step 1: Write the failing tests** in `tests/js/finder-core.test.js` (require `../../docs/finder-core.js`; build rows with a helper like `career-games.test.js`'s `row()`):

- `decodeSeason maps column arrays to row objects with season` — a 2-row file gives 2 objects with the right `p`, `pts`, `season`.
- `conditions ge and le` — `{stat:'pts',op:'ge',val:30}` keeps 30 and 31, drops 29; `le` with 5 keeps 5, drops 6.
- `min condition compares in minutes` — `sec: 1800` matches `min ge 30`; `sec: 1799` does not.
- `pm condition allows negatives` — `pm: -12` matches `pm le -10`.
- `double and triple doubles` — `{pts:10, reb:10}` is DD not TD; `{pts:10, reb:10, ast:10}` is TD; `{pts:10, stl:10}` is DD; 9s count for nothing.
- `phase set` — `phases: ['PI','PO','FF']` keeps PO and FF rows, drops RS and TS; `phases: []` keeps all.
- `team, opp, home/away, result, role, player filters` — each narrows a mixed set correctly (`ha:'away'` keeps `home:0`; `res:'L'` keeps `won:0`; `role:'bench'` keeps `st:0`).
- `season range` — `seasonsInRange({from:2010,to:2012}, [2007..2026])` is `[2010,2011,2012]`.
- `empty result` — impossible conditions give `[]`, and `groupByPlayer([])` is `[]`.
- `test_sort_ties_are_deterministic` — five rows with equal `pts` and mixed dates/gc/p sort the same regardless of input order (shuffle twice, compare).
- `defaultSort` — `ge` → desc, `le` → asc, none → date desc.
- `groupByPlayer best is highest for ge and lowest for le` — counts, first/last dates and best are right for both comparators; no conditions → best PTS.
- `URL round trip` — a search with every field set encodes and decodes to a deep-equal search.
- `decode ignores junk` — `c=xyz:ge:3&c=pts:gt:3&c=pts:ge:abc&ph=RS,ZZ&ha=sideways&view=nope&dd=2` gives no conditions, `phases:['RS']`, `ha:''`, `view:'games'`, `dd:false`.
- `decode keeps first 6 conditions` — 8 valid `c` params give 6, in order.
- `test_decode_clamps_and_swaps_range` — seasons `[2007..2026]`: `from=1990&to=2099` gives 2007..2026; `from=2020&to=2010` gives 2010..2020.
- `defaultSearch` — current season both ends, `conds:[{stat:'pts',op:'ge',val:30}]`, view games.
- `test_default_seasons_when_current_missing` — seasons `[2007..2025]`, current 2026: `defaultSearch` uses 2025; `fallbackSearch` from 2025 gives 2024; from 2007 gives null.

- [ ] **Step 2: Run tests to verify they fail**

Run: `node --test tests/js/finder-core.test.js`
Expected: FAIL (cannot find module `docs/finder-core.js`).

- [ ] **Step 3: Implement `docs/finder-core.js`**

Same wrapper pattern as `docs/career-games.js` (IIFE; `window.FinderCore` in the browser, `module.exports` in Node). No DOM, no fetch. Use `URLSearchParams` for encode/decode.

- [ ] **Step 4: Run tests to verify they pass**

Run: `node --test tests/js/*.test.js`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add docs/finder-core.js tests/js/finder-core.test.js
git commit -m "feat: Game Finder filtering, grouping, sorting and URL encoding"
```

---

### Task 3: The Game Finder page

**Files:**
- Create: `docs/finder.html`, `docs/finder.js`
- Modify: `docs/nav.js` (History group: `{ href: 'finder.html', text: 'Game Finder' }` right after All-Time Records)
- Test: existing `tests/test_page_header.py` and `tests/test_nav_pages.py` cover the new page; add `tests/test_finder_page.py`

**Interfaces:**
- Consumes: `FinderCore` (Task 2); `docs/data/finder/index.json`, `players.json`, `{S}.json` (Task 1); `PlayerNames.full/matches/responsiveHtml`, `PlayerLinks.link(name, null, {code})` and `PlayerLinks.ready`, `TeamLogos.html(code, {size})`, `TEAM_NAMES` and `seasonLabel(s)` from `constants.js`.
- Produces: the page; no exports.

Page behaviour (from the spec; builder's call on styling within the site's card/table styles):
- Header: title "Game Finder", subtitle "Every player box score since 2007-08".
- Form: season from/to selects (labels via `seasonLabel`), phase checkboxes (`PHASE_LABELS`), team and opponent selects (from `index.json` `teams`, text `TEAM_NAMES[code] || code`; selects are text-only, logos appear in result rows), home/away, result, role (Starter/Bench), DD/TD checkboxes, player text input with up to 8 suggestions from `players.json` via `PlayerNames.matches` (clear button when set), condition rows (stat, ≥/≤, number, ✕) with "+ Add condition" hidden at 6.
- Search runs on the Search button or Enter, never per key. Each search pushes the encoded query with `history.pushState`; `popstate` restores and reruns.
- Loading: fetch only `seasonsInRange`, in parallel, cache decoded seasons in memory; show "Loading N of M seasons"; a failed season is skipped and named under the summary ("2013-14 could not be loaded").
- Player typed but not picked on Search: exactly one match → use it; otherwise show "Pick a player from the list" and don't search.
- Summary: "N games by M players" or "No games match" (form stays as it was).
- Games view: Date (link `replay.html?season=S&game=GC`), Player (`PlayerLinks.link`), Team (logo + code), Opp (`@ ` when away, logo + code), Result (`W 95-91`), GS (✓ when starter), MIN (`mm:ss` from `sec`), PTS, REB, AST, STL, BLK, 3PM, PIR, +/-, plus one extra column for each condition stat not already shown. Headers click to sort (toggle dir), sort goes in the URL. 100 rows, then "Show more" adds 100.
- Players view: Player, Games, First, Last, Best <stat label>; clicking a player sets the player filter, switches to Games and searches.
- View toggle `Games | Players` next to the summary.
- No query: `defaultSearch`; if it finds fewer than 10 games and `fallbackSearch` is not null, run that instead (and put it in the URL with `replaceState`).
- Examples (one-click, each sets the form and searches): "40-point games" (all seasons, PTS ≥ 40), "30+ in a Final Four" (FF, PTS ≥ 30), "Triple-doubles" (TD), "10+ assists off the bench" (bench, AST ≥ 10), "Most 25-point playoff games" (PI+PO+FF, PTS ≥ 25, Players view), "20 & 10 vs Real Madrid since 2015" (opp `MAD`, from 2015, PTS ≥ 20, REB ≥ 10) — compute the "all seasons" ends from `index.json`, never literal years except the example's own 2015 start.
- Phones (≤ 600px): the form stacks to one column; result tables scroll sideways inside their card; the page itself never scrolls sideways.
- Scripts: `constants.js`, `names.js`, `player-links.js`, `team-logos.js`, `finder-core.js`, `finder.js`, `nav.js`.

- [ ] **Step 1: Write the failing test** `tests/test_finder_page.py`:

```python
def test_finder_page_loads_shared_helpers_in_order():
    html = (DOCS / 'finder.html').read_text(encoding='utf-8')
    order = ['constants.js', 'names.js', 'player-links.js', 'team-logos.js', 'finder-core.js', 'finder.js']
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)

def test_finder_in_history_nav_after_records():
    js = (DOCS / 'nav.js').read_text(encoding='utf-8')
    assert js.index("'records.html'") < js.index("'finder.html'") < js.index("'gci-history.html'")

def test_finder_js_has_no_literal_season_years():
    js = (DOCS / 'finder.js').read_text(encoding='utf-8')
    assert not re.findall(r'\b20[0-2]\d\b', js.replace('2015', ''))
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_finder_page.py tests/test_page_header.py tests/test_nav_pages.py -q`
Expected: FAIL (no `finder.html`).

- [ ] **Step 3: Build `docs/finder.html`, `docs/finder.js` and the nav entry** as described above.

- [ ] **Step 4: Run all tests**

Run: `.venv/Scripts/python.exe -m pytest tests/ -q` and `node --test tests/js/*.test.js`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add docs/finder.html docs/finder.js docs/nav.js tests/test_finder_page.py
git commit -m "feat: Game Finder page"
```

- [ ] **Step 6 (controller, needs a browser): check the page** at 1280px and 390px with the real data from Task 4 (or a local build of it): default search shows this season's 30-point games; each example works; a shared URL reproduces the search after reload; back button restores the previous search; Review Focus items 3 and 4 behave as stated; no console errors except blocked analytics; no sideways page scroll on the phone width.

---

### Task 4: Real data, docs and records

**Files:**
- Generated: `docs/data/finder/*.json` (by running the build)
- Modify: `docs/about.html` (new "Game Finder" section after "All-Time Records"; Dashboard Pages list gains the page)
- Modify: `CLAUDE.md` (Pages list gains `finder.html (Game Finder)`; Key Data Files gains `docs/data/finder/{S}.json` — per-season player-games for the Game Finder, written by `build_player_pages.py`)
- Modify: `superpowers/feature-ideas.md` (item 2 moves to Done, like items 0–1, with the branch name until merged)

**Interfaces:**
- Consumes: `build_player_pages.py` (Task 1); the page (Task 3).

- [ ] **Step 1: Run the build on all seasons**

Run: `.venv/Scripts/python.exe build_player_pages.py`
Expected: exit 0; `Finder: 22 written, 0 unchanged` (20 seasons + players + index) on the first run; player game files unchanged.

- [ ] **Step 2: Run it again**

Expected: `Finder: 0 written, 22 unchanged`; `git status` shows no further changes.

- [ ] **Step 3: Check sizes and coverage**

Run a one-off Python check: total `data` rows across season files equals the row count of all `data_cache/player_games_*.csv` files; every `p` code is a key in `players.json` and has `docs/data/players/{code}.json`; report each season file's size and the gzip-compressed total (expect about 1.3 MB compressed). Put the numbers in the task report.

- [ ] **Step 4: Update `docs/about.html`, `CLAUDE.md` and `superpowers/feature-ideas.md`** as listed above. The About section says what it searches (every player box score since 2007-08), the filters, the two views, that links are shareable, and that the Khimki–Efes game of 19 Oct 2018 is missing from the official data.

- [ ] **Step 5: Run all tests**

Run: `.venv/Scripts/python.exe -m pytest tests/ -q` and `node --test tests/js/*.test.js`
Expected: all pass.

- [ ] **Step 6: Commit**

```bash
git add docs/data/finder docs/about.html CLAUDE.md superpowers/feature-ideas.md
git commit -m "feat: Game Finder data for all seasons; About and records"
```
