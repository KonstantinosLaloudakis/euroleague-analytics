# Compact Page Header Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One compact, left-aligned header (`<header class="page-head">`) as the first element of `<main>` on all 19
pages in `docs/`, with no emoji in titles.

**Architecture:** Static markup per page plus one shared style block in `docs/style.css`; a pytest file enforces the
markup on every page, like `tests/test_nav_pages.py` does for the nav.

**Tech Stack:** Static HTML/CSS/vanilla JS (no build step), pytest.

**Spec:** `superpowers/specs/2026-12-09-compact-header-design.md`

## Global Constraints

- Markup (first element inside `<main>`; banners that precede the header today stay where they are):
  `<header class="page-head"><div class="page-head-row"><h1>…</h1>[<p id="last-updated" class="last-updated" style="display:none"></p>]</div><p class="subtitle">…</p></header>`
  — the `last-updated` paragraph only on pages that have it today.
- Keep these IDs where they exist today: `last-updated`, `pace-title`, `pace-sub`, `playoffs-subtitle`, `chase-title`.
  `playoffs.js` selects `header h1` and `header .subtitle`; those selectors must still match.
- Style only in `docs/style.css`: title 1.5rem `'Outfit'` weight 800 with the existing gradient
  (`linear-gradient(135deg, #f0f0f5 0%, #a855f7 50%, #3b82f6 100%)`, text-clipped); subtitle one muted line ~0.85rem;
  `last-updated` right-aligned on the title row; `border-bottom: 1px solid var(--border)`; ~1rem margin below; no
  background band. At `max-width: 640px`: title ~1.25rem and the row wraps so `last-updated` goes under the title.
- No emoji in any page title: HTML `h1`s, `title-race.js` (`chase-title` text), `playoffs.js` (`header h1` text).
- Keep each page's current title and subtitle wording, minus emoji.
- Work in the worktree `C:/Users/klalo/PycharmProjects/pythonProject/.claude/worktrees/compact-header` on branch
  `feat/compact-header`. Tests: `../../../.venv/Scripts/python.exe -m pytest tests/ -q` from the worktree root (the
  venv lives in the main checkout) and `node --test tests/js/*.test.js`.

## Review Focus

1. **Pages whose JS rewrites the header** (Pace, Playoffs, Title Race): the rewritten title/subtitle still lands in the
   new header and carries no emoji. Pinned by `test_js_titles_have_no_emoji` (Task 1) and the Task 2 screenshots.
2. **Phone width (390px):** title, `last-updated` and subtitle wrap without horizontal scroll. Checked in Task 2.
3. **Season Hub:** intro text and hero stats still show, now below the header. Checked in Task 2.
4. **Careers deep link** (`player.html?code=…`) and the empty-state search: header above breadcrumb and hero, nothing
   hidden. Checked in Task 2.
5. **Leftover bare `<header>` or old heading classes** on any page. Pinned by `test_no_old_header_markup` (Task 1).

---

### Task 1: Shared header on all 19 pages

**Files:**
- Modify: `docs/style.css` (replace the `header` / `header h1` rules at the "Header" section and in both
  `@media (max-width: 640px)` blocks with `.page-head` rules; leave `.subtitle`, `.last-updated`, `.hero-*` rules
  in place, adjusting `.last-updated` margins for the row layout)
- Modify: all 19 `docs/*.html`
- Modify: `docs/title-race.js:59`, `docs/playoffs.js:243`
- Test: `tests/test_page_header.py`

**Interfaces:**
- Produces: the `.page-head` / `.page-head-row` markup and classes above; later work (Season Hub redesign) builds on
  them.

- [ ] **Step 1: Write the failing tests** in `tests/test_page_header.py` (pattern: `tests/test_nav_pages.py`, pages =
  `sorted(DOCS.glob("*.html"))`). An emoji is any character in `\U0001F300-\U0001FAFF` or `\u2600-\u27BF`.

```python
def test_every_page_has_one_page_head_inside_main():
    for p in PAGES:
        html = p.read_text(encoding="utf-8")
        assert html.count('class="page-head"') == 1, p.name
        main = re.search(r"<main[^>]*>(.*?)</main>", html, re.S).group(1)
        head = re.search(r'<header class="page-head">(.*?)</header>', main, re.S)
        assert head, p.name
        assert len(re.findall(r"<h1[\s>]", head.group(1))) == 1, p.name
        assert len(re.findall(r"<h1[\s>]", html)) == 1, p.name

def test_no_emoji_in_titles():
    for p in PAGES:
        h1 = re.search(r"<h1[^>]*>(.*?)</h1>", p.read_text(encoding="utf-8"), re.S).group(1)
        assert not EMOJI.search(h1), p.name

def test_js_titles_have_no_emoji():
    assert '\\u{1F3C6} Playoff Bracket' not in (DOCS / "playoffs.js").read_text(encoding="utf-8")
    assert not EMOJI.search(re.search(r"chase-title'\)\.textContent = `([^`]*)`",
                                      (DOCS / "title-race.js").read_text(encoding="utf-8")).group(1))

def test_no_old_header_markup():
    for p in PAGES:
        html = p.read_text(encoding="utf-8")
        for old in ("<header>", 'class="page-header"', 'class="lineups-header"', 'class="lineups-title"',
                    'class="chase-header"', 'class="chase-title'):
            assert old not in html, f"{p.name}: {old}"
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `../../../.venv/Scripts/python.exe -m pytest tests/test_page_header.py -q`
Expected: FAIL on every test (no page has `page-head` yet).

- [ ] **Step 3: Replace the header CSS** in `docs/style.css` per Global Constraints.

- [ ] **Step 4: Convert the 15 pages with a `<header>`** (about, game-control, gci-history, h2h, index, mvp, network,
  pace, players, playoffs, recap, replay, shots, team): move the header to the first element inside `<main>`, switch
  to the shared markup, drop emoji from the `h1`. Season Hub (`index.html`): move `.hero-intro` and `.hero-stats` out
  of the header to directly after it inside `<main>`, unchanged.

- [ ] **Step 5: Convert the 3 bespoke headings** (records, lineups, title-race) to the shared markup and delete their
  page-local heading CSS (`.page-header*`, `.lineups-header`, `.lineups-title`, `.lineups-subtitle`, `.chase-header`,
  `.chase-title`, `.chase-subtitle`, including their `@media` overrides). Title Race keeps `id="chase-title"` on the
  `h1`.

- [ ] **Step 6: Add headers to Compare, Careers, Series** with the page name as title (`Compare Players`,
  `Player Careers`, `Playoff Series`) and a one-line subtitle in the same tone as the other pages. `series.js`
  injects its own `h1`s (`series.js:14`, `:25`, `:154`); change them to `h2` and update any `series.html` CSS that
  targets those `h1`s so they look the same, so the page keeps a single `h1`. Add
  `assert "<h1" not in (DOCS / "series.js").read_text(encoding="utf-8")` to `test_no_old_header_markup`.
- Modify (also): `docs/series.js`

- [ ] **Step 7: Remove emoji from JS titles**: `title-race.js:59` → `` `${seasonLabel(season)} Championship Chase` ``;
  `playoffs.js:243` → `'Playoff Bracket'`.

- [ ] **Step 8: Run all tests**

Run: `../../../.venv/Scripts/python.exe -m pytest tests/ -q` and `node --test tests/js/*.test.js`
Expected: all pass

- [ ] **Step 9: Commit**

```bash
git add docs/ tests/test_page_header.py superpowers/specs/2026-12-09-compact-header-design.md superpowers/plans/2026-12-09-compact-header.md
git commit -m "feat: one compact left-aligned header on every page"
```

---

### Task 2: Visual check and backlog

Run by the controller (it needs a browser), with fixes sent back to the Task 1 implementer.

**Files:**
- Modify: `superpowers/ui-ux-backlog.md` (move item 4 to "Done" with the merge commit, after merge)

- [ ] **Step 1: Serve the site**

Run (from the worktree): `../../../.venv/Scripts/python.exe -m http.server 8765 --directory docs`

- [ ] **Step 2: Screenshot every page at 1440px and 390px wide** (Playwright), plus `player.html?code=<a current
  player code>`, `playoffs.html` and `title-race.html` after their JS has run.
  Expected: header ≤ ~90px tall on desktop; title, `last-updated` and subtitle visible with no emoji blocks; no
  horizontal scroll at 390px; Season Hub intro and stats directly below the header; header aligned with the content
  column.

- [ ] **Step 3: Fix anything found** (resume the Task 1 implementer with the screenshots' findings), re-run tests,
  re-check the affected pages.
