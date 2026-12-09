# Replay Deep Links and Error States Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replay deep links open the game however slowly the list loads, and every page shows one clear, shared error box instead of bare or raw errors.

**Architecture:** A tiny shared helper `docs/error-state.js` (global `ErrorState`, Node export) renders an escaped `.error-state` box and wires its buttons; `nav.js` exposes `SiteNav.openSearch()`. Replay's `init` awaits its existing `loadSeason()` instead of polling. Each page's load-failure path switches to the helper.

**Tech Stack:** vanilla JS (no build step), pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-09-replay-links-and-error-states-design.md`

## Global Constraints

- Static site, no build step, vanilla JS; scripts loaded with plain `<script src>` tags.
- Error copy, verbatim:
  - load failure: title "Couldn't load the data", text "Try reloading. If it keeps happening, the site may be mid-update.", button "Reload".
  - Careers unknown player: title "We don't have a page for this player", text "The link may be old, or the player has no Euroleague games since 2007-08.", actions "Search players" (opens site search) and "Player Stats" (`players.html`).
  - Replay game/season not available: title "This game isn't in Game Replay yet", text "New games are added each morning after they're played."
  - Series unknown: title "Series not found", text = the existing reason message, action "All playoffs" (`playoffs.html`).
- Raw error objects go to `console.error` only, never into page HTML.
- No emoji in the new copy.

## Review Focus

1. **Replay link to a game the season list has but the game list lacks** (today's game before the 03:00 Replay update): the "isn't in Game Replay yet" box shows and the season/game pickers stay usable. Checked in the browser step of Task 2.
2. **Replay link while the visitor changes season before the list arrives**: their pick wins, the link's game is not forced afterwards. Checked in the browser step of Task 2 (existing `applyTopicalDefault` has the same guard; reuse its pattern).
3. **Names or codes from the URL in the error box** (e.g. `player.html?code=<script>`): rendered escaped. Pinned by `escapes every field` (Task 1).
4. **Search button on a phone**: opens the compact search panel, not just focusing a hidden input. Checked in the browser step of Task 3.
5. **A page whose data loads but is empty early in the season** (Game Control's "will appear once…" message): stays as is — it is not a failure. Pinned by leaving those branches untouched; reviewer checks the diff.

---

### Task 1: ErrorState helper and search hook

**Files:**
- Create: `docs/error-state.js`, `tests/js/error-state.test.js`
- Modify: `docs/nav.js` (expose `window.SiteNav = { openSearch() }` inside `initNav`, using the existing `revealSearch()` + `input.focus()`), `docs/style.css` (`.error-state` block: centered, padded card; title in `--text-primary`, text in `--text-muted`, actions as buttons/links in the site's existing button style)

**Interfaces:**
- Produces `ErrorState` (global `window.ErrorState`; `module.exports` in Node):
  - `html({title: string, text: string, actions?: Array<{label: string, href: string} | {label: string, action: 'reload'|'search'}>}) -> string` — a `<div class="error-state" role="alert">` with `<h2>`, `<p>`, and actions (`<a href>` for links, `<button type="button" data-error-action="reload|search">` for actions). Every string escaped.
  - `loadFailed() -> string` — `html` with the load-failure copy and a Reload action.
  - In the browser, one delegated `click` listener on `document` handles `[data-error-action]`: `reload` → `location.reload()`; `search` → `window.SiteNav && SiteNav.openSearch()`.
- Produces `window.SiteNav.openSearch()`.

- [ ] **Step 1: Write the failing tests** in `tests/js/error-state.test.js`:
  - `escapes every field` — title `<b>`, text `"x" & y`, link label `<i>`, href `a"b` all appear escaped; no raw `<b>`/`<i>`.
  - `renders links and action buttons` — `{label:'Player Stats', href:'players.html'}` → `<a ... href="players.html">`; `{label:'Search players', action:'search'}` → `<button type="button" data-error-action="search">`.
  - `ignores unknown actions` — `{label:'X', action:'explode'}` renders nothing for that entry.
  - `loadFailed uses the standard copy` — contains "Couldn't load the data", the text sentence verbatim (escaped apostrophe allowed) and `data-error-action="reload"`.
- [ ] **Step 2:** `node --test tests/js/error-state.test.js` → FAIL (module missing).
- [ ] **Step 3:** Implement `docs/error-state.js` (IIFE, same wrapper pattern as `docs/finder-core.js`), the `SiteNav` hook and the CSS.
- [ ] **Step 4:** `node --test tests/js/*.test.js` → all pass.
- [ ] **Step 5:** Commit `feat: shared error box and a site-search hook`.

---

### Task 2: Replay deep links

**Files:**
- Modify: `docs/app.js` (`init`, `loadSeason`, game `change` handler), `docs/replay.html` (load `error-state.js` before `app.js`)

**Interfaces:**
- Consumes: `ErrorState.html`, `ErrorState.loadFailed` (Task 1).

- [ ] **Step 1:** In `init`, replace the `setInterval`/`setTimeout` polling with: set the season, `await loadSeason()`, then — if the visitor hasn't changed season/team/game meanwhile (same guard as `applyTopicalDefault`) — select the game and dispatch `change`. If the URL's season isn't in `seasons.json` or its game isn't in the loaded list, show the "isn't in Game Replay yet" box in the chart area (where `#placeholder` sits) and leave the pickers enabled.
- [ ] **Step 2:** `loadSeason` and the game `change` handler check `resp.ok` (throw on non-OK); their `catch` blocks keep `console.error` and show `ErrorState.loadFailed()` in the chart area (and keep the select's short "Error loading games" text). `init`'s catch does the same for `seasons.json`.
- [ ] **Step 3:** `.venv/Scripts/python.exe -m pytest tests/ -q` and `node --test tests/js/*.test.js` → all pass.
- [ ] **Step 4:** Commit `fix: Replay links wait for the game list and explain missing games`.
- [ ] **Step 5 (controller, browser):** with network throttled (e.g. Playwright route delay of 6 s on `games.json`), `replay.html?season=2025&game=1` opens the game; `?season=2025&game=99999` and `?season=1990&game=1` show the box; Review Focus 1 and 2.

---

### Task 3: Error box on every page

**Files:**
- Modify: the load-failure paths in `docs/player.js` (both messages), `docs/series.js` (`renderError`, keep its message as the text, add "All playoffs" link), `docs/compare.js`, `docs/game-control.js`, `docs/gci-history.js`, `docs/h2h.js`, `docs/lineups.js`, `docs/mvp.js`, `docs/network.js`, `docs/pace.js`, `docs/players.js`, `docs/playoffs.js`, `docs/recap.js`, `docs/records.js` (`errorMsg` and the player-data message), `docs/season.js`, `docs/shots.js`, `docs/team.js`, `docs/title-race.js`; and each matching page's HTML to load `error-state.js` before its own script.
- Test: `tests/test_error_states.py`

**Interfaces:**
- Consumes: `ErrorState` (Task 1), `SiteNav.openSearch` via the `search` action.

Per page: where a fetch fails, keep the `console.error`, and put `ErrorState.loadFailed()` (or the page-specific box from the Global Constraints) into the element the page already uses for its content or its existing `#load-error` area; where a page only logged to the console, also show the box. Table-cell error rows (e.g. `mvp.js`) become a single full-width cell containing the box. Leave non-failure empty states (early-season messages) unchanged. Careers' "Run the data pipeline first" wording is replaced by `loadFailed()`.

- [ ] **Step 1: Write the failing test** `tests/test_error_states.py`:

```python
def test_no_error_object_in_page_html():
    # `${err...}` may only appear on console.* lines
    for p in DOCS.glob('*.js'):
        for i, line in enumerate(p.read_text(encoding='utf-8').splitlines(), 1):
            if re.search(r'\$\{\s*err', line) and 'console.' not in line:
                raise AssertionError(f'{p.name}:{i}: {line.strip()}')

def test_pages_using_error_state_load_it_first():
    for html in DOCS.glob('*.html'):
        src = html.read_text(encoding='utf-8')
        own = [s for s in re.findall(r'<script src="([a-z0-9-]+\.js)"', src)
               if 'ErrorState' in (DOCS / s).read_text(encoding='utf-8')]
        for s in own:
            assert 'src="error-state.js"' in src, (html.name, s)
            assert src.index('src="error-state.js"') < src.index(f'src="{s}"'), (html.name, s)

def test_no_bare_pipeline_wording():
    for p in DOCS.glob('*.js'):
        assert 'Run the data pipeline first' not in p.read_text(encoding='utf-8'), p.name
```

(`error-state.js` itself contains `ErrorState`; exclude it from `own`.)

- [ ] **Step 2:** `.venv/Scripts/python.exe -m pytest tests/test_error_states.py -q` → FAIL.
- [ ] **Step 3:** Convert every listed page.
- [ ] **Step 4:** Both full suites → all pass.
- [ ] **Step 5:** Commit `fix: one clear error box on every page`.
- [ ] **Step 6 (controller, browser):** `player.html?code=NOPE` shows the Careers box and its Search players button opens search at 1280px and 390px; stubbed 404 on `data/current/dashboard.json` shows the box on the Season Hub, MVP and Team pages; `series.html?id=zzz` shows the series box.
