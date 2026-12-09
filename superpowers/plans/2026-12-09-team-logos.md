# Team Logos Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Club logos (64px thumbnails via one shared helper) replace the colored text badges on every page that draws
them, with neutral text next to logos.

**Architecture:** A Python script makes `docs/logos/64/{CODE}.png` thumbnails; `docs/team-logos.js` (global
`TeamLogos`, Node factory export like `player-links.js`) renders logo-with-fallback markup; page scripts call it.

**Tech Stack:** Python 3 + Pillow, vanilla JS, pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-09-team-logos-design.md`

## Global Constraints

- Thumbnails: `docs/logos/64/{CODE}.png`, exactly 64×64 RGBA, source fit inside preserving aspect ratio, centered on
  transparent, saved with `optimize=True`. Pages never reference `logos/{CODE}.png` originals (Series page excepted,
  unchanged).
- Helper markup, exactly:
  `<span class="team-logo-wrap" title="{NAME}"><img class="team-logo" src="logos/64/{CODE}.png" width="{SIZE}" height="{SIZE}" alt="{NAME}" loading="lazy" onerror="this.parentNode.classList.add('no-logo')"><span class="team-badge" style="background:{COLOR};color:{ON}">{CODE}</span></span>`
  with `{NAME}` from `TEAM_NAMES` (fallback: the code), `{COLOR}` = `getTeamColor(code)`, `{ON}` = `teamOnColor(code)`,
  code and name HTML-escaped.
- CSS in `docs/style.css`: `.team-logo-wrap .team-badge { display: none }`, `.team-logo-wrap.no-logo .team-badge {
  display: inline-flex }`, `.team-logo-wrap.no-logo .team-logo { display: none }`; `.team-logo` `object-fit: contain`,
  `vertical-align: middle`, `flex-shrink: 0`.
- Sizes: 20 (tables, cards), 16 (Player Stats, MVP, Playmaking, Season Hub player table), 28 (team picker, H2H team
  cards).
- Text next to a logo uses `var(--text-primary)`, not `teamInk(...)`, in recap cards, H2H team titles, team picker
  chips. Non-text team-color accents stay.
- Out of scope: H2H `<select>`s, `series.js`, Plotly charts, Python charts.
- Work in worktree `C:/Users/klalo/PycharmProjects/pythonProject/.claude/worktrees/compact-header` on branch
  `feat/team-logos`. Python: `../../../.venv/Scripts/python.exe`. Tests: `../../../.venv/Scripts/python.exe -m pytest
  tests/ -q` and `node --test tests/js/*.test.js`.

## Review Focus

1. **Club with no logo file** (e.g. an old code): the colored badge shows, no broken-image icon. Pinned by
   `test_html_fallback_badge` (Task 1) and checked in the browser in Task 3 by pointing one logo at a missing code.
2. **Names with `&` or quotes** (e.g. a club name with an ampersand): escaped in `title`/`alt`. Pinned by
   `test_html_escapes` (Task 1).
3. **A page that calls `TeamLogos` without loading the script**: pinned by `test_pages_load_team_logos` (Task 2).
4. **Dense tables on phones (390px)**: logos don't widen columns into horizontal scroll that wasn't there before.
   Checked in Task 3.
5. **Season Hub standings sorting / row highlight** (`.winner-glow .team-badge` rule): still renders correctly with
   logos. Checked in Task 3.

---

### Task 1: Thumbnails and the TeamLogos helper

**Files:**
- Create: `make_logo_thumbs.py`, `docs/logos/64/*.png` (generated, committed), `docs/team-logos.js`
- Modify: `docs/style.css` (logo rules per Global Constraints), `CLAUDE.md` (season rollover step 4: add "run
  `make_logo_thumbs.py` after adding a logo to `docs/logos/`"; Frontend section: one line "Team logos go through
  `docs/team-logos.js` (`TeamLogos.html(code, {size})`), 64px thumbnails in `docs/logos/64/`")
- Test: `tests/test_logo_thumbs.py`, `tests/js/team-logos.test.js`

**Interfaces:**
- Produces:
  - `make_logo_thumbs.make_thumb(src: str, dst: str, size: int = 64) -> None` and `main()` (all logos; skips a
    thumbnail newer than its source).
  - `docs/team-logos.js`: Node export `{ createTeamLogos }`; `createTeamLogos({ names, colorOf, onColorOf })` returns
    `{ html(code, { size = 20 } = {}) -> string }`. In the browser the file defines `window.TeamLogos =
    createTeamLogos({ names: TEAM_NAMES, colorOf: getTeamColor, onColorOf: teamOnColor })` (constants.js loads first).

- [ ] **Step 1: Write the failing tests**

`tests/test_logo_thumbs.py`:

```python
def test_make_thumb_fits_and_centers(tmp_path):
    # 200x100 opaque red source -> 64x64 RGBA; pixel (32,32) red, pixel (32,2) transparent
def test_every_team_has_a_thumbnail():
    # codes parsed from TEAM_NAMES in docs/constants.js (same regex as the Node check: ([A-Z]{3})\s*:)
    # each docs/logos/64/{code}.png exists and Image.open(...).size == (64, 64)
```

`tests/js/team-logos.test.js` (fake `names = {OLY: 'Olympiacos', XYZ: 'A & "B"'}`, `colorOf = c => '#ff0000'`,
`onColorOf = c => '#ffffff'`):

```js
test('html renders the thumbnail at the requested size', ...)
  // includes src="logos/64/OLY.png", width="28" height="28" for {size: 28}; default size 20
test('html carries the full name as alt and title', ...)          // alt="Olympiacos" title="Olympiacos"
test('test_html_fallback_badge: badge has team colors and code', ...)
  // includes class="team-badge" style="background:#ff0000;color:#ffffff">OLY</span>
  // and onerror="this.parentNode.classList.add('no-logo')"
test('test_html_escapes', ...)                                   // XYZ name -> A &amp; &quot;B&quot;
test('unknown code falls back to the code as name', ...)         // html('ABC') alt="ABC"
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `../../../.venv/Scripts/python.exe -m pytest tests/test_logo_thumbs.py -q` and `node --test tests/js/team-logos.test.js`
Expected: FAIL (module/file not found)

- [ ] **Step 3: Implement `make_logo_thumbs.py`, run it, implement `docs/team-logos.js`, add the CSS and the two
  CLAUDE.md lines.**

Run: `../../../.venv/Scripts/python.exe make_logo_thumbs.py`
Expected: 306 thumbnails in `docs/logos/64/`, total well under 2MB (`du -sh docs/logos/64`).

- [ ] **Step 4: Run the tests to verify they pass** (same commands; then the full suites)

- [ ] **Step 5: Commit**

```bash
git add make_logo_thumbs.py docs/logos/64 docs/team-logos.js docs/style.css CLAUDE.md tests/test_logo_thumbs.py tests/js/team-logos.test.js superpowers/specs/2026-12-09-team-logos-design.md superpowers/plans/2026-12-09-team-logos.md
git commit -m "feat: 64px logo thumbnails and a shared TeamLogos helper"
```

---

### Task 2: Use logos on every page

**Files:**
- Modify: `docs/season.js` (standings ~:120-146, Oracle forecast ~:569-577, player table ~:705-706),
  `docs/team.js` (`renderSelector` ~:48-58), `docs/recap.js` (game card codes ~:105-121), `docs/h2h.js` (team
  cards ~:110-118), `docs/players.js`, `docs/mvp.js`, `docs/network.js`, and the inline `team-badge` markup/CSS in
  `docs/players.html`, `docs/mvp.html`, `docs/network.html`; each page HTML that now uses `TeamLogos` gets
  `<script src="team-logos.js"></script>` right after `constants.js`.
- Test: `tests/test_team_logos_pages.py`

**Interfaces:**
- Consumes: Task 1's `TeamLogos.html(code, { size })` and CSS classes.

- [ ] **Step 1: Write the failing tests** in `tests/test_team_logos_pages.py`:

```python
def test_no_hand_made_team_badges():
    # no 'class="team-badge' in docs/*.js or docs/*.html except docs/team-logos.js
def test_pages_load_team_logos():
    # for each docs/*.html: if any <script src="X.js"> it loads contains "TeamLogos.", the page loads
    # team-logos.js, and after constants.js (index of the two script tags)
def test_logo_text_is_neutral():
    # recap.js game-card code, h2h.js .h2h-team-title, team.js .team-chip-code no longer use teamInk(
```

- [ ] **Step 2: Run to verify they fail**

Run: `../../../.venv/Scripts/python.exe -m pytest tests/test_team_logos_pages.py -q`
Expected: FAIL on the first two tests (badges still hand-made; no page loads team-logos.js)

- [ ] **Step 3: Replace each badge with `TeamLogos.html(code, {size})`** per the sizes in Global Constraints; keep the
  team name text where it is shown today; switch the three text spots to neutral color; add the script tags; remove
  page-local badge CSS that no longer has markup.

- [ ] **Step 4: Run all tests** (pytest + node). Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add docs/ tests/test_team_logos_pages.py
git commit -m "feat: team logos instead of text badges across the site"
```

---

### Task 3: Visual check and backlog

Run by the controller (browser). Serve `docs/` on port 8765; screenshot Season Hub (standings + Oracle tab), Team
picker, Recap, H2H, Player Stats, MVP, Playmaking at 1440px and 390px; check Review Focus 1, 4, 5; measure total image
bytes on the Season Hub (expected well under 200KB of logos). After merge, move backlog items 6 and 8 (partial: note
which places remain) to "Done" in `superpowers/ui-ux-backlog.md`.
