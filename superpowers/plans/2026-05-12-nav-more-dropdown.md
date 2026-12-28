# Nav "More ▾" Overflow Dropdown — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Trim the crowded 17-link nav bar to 11 main links by moving 5 lower-traffic pages (Playmaking, Game Replay, All-Time Records, Game Control, GCI History) into a CSS-only "More ▾" hover dropdown.

**Architecture:** One CSS block added to `docs/style.css`; all 17 HTML pages restructured so the 5 overflow links are replaced with a `.nav-more` wrapper containing a `.nav-more-dropdown`. No JS. No new files. The dropdown opens on `:hover` and `:focus-within`.

**Tech Stack:** Vanilla CSS, HTML

---

## Reference: Nav Structure After Change

All pages get this nav order (left to right):
```
Brand | Season Hub | Team Deep-Dive | Player Stats | Careers | Compare |
Head-to-Head | Game Recap | Shot Lab | Playoffs | MVP Race | More ▾ | About
```

Standard `.nav-more` wrapper (used on pages where none of the 5 overflow links is active):
```html
        <div class="nav-more">
            <span class="nav-link nav-more-btn">More ▾</span>
            <div class="nav-more-dropdown">
                <a href="network.html" class="nav-link">Playmaking</a>
                <a href="replay.html" class="nav-link">Game Replay</a>
                <a href="records.html" class="nav-link">All-Time Records</a>
                <a href="game-control.html" class="nav-link">Game Control</a>
                <a href="gci-history.html" class="nav-link">GCI History</a>
            </div>
        </div>
```

When one of the 5 overflow links IS the current page, `.nav-more-btn` also gets `.active`, AND the matching dropdown link gets `.active`:
```html
        <div class="nav-more">
            <span class="nav-link nav-more-btn active">More ▾</span>
            <div class="nav-more-dropdown">
                <a href="network.html" class="nav-link active">Playmaking</a>  ← only on network.html
                ...
            </div>
        </div>
```

---

## Task 1: Add CSS to `docs/style.css`

**Files:**
- Modify: `docs/style.css` (after the `.nav-link.active` block, around line 681)

- [ ] **Step 1: Find the `.nav-link.active` block in `style.css`**

It looks like this:
```css
.nav-link.active {
    color: var(--accent-purple);
    background: rgba(168, 85, 247, 0.12);
}
```

- [ ] **Step 2: Insert the `.nav-more` CSS block immediately after it**

```css
.nav-link.active {
    color: var(--accent-purple);
    background: rgba(168, 85, 247, 0.12);
}

/* ── More ▾ dropdown ─────────────────────────────────────── */
.nav-more {
    position: relative;
    display: flex;
    align-items: center;
}

.nav-more-btn {
    cursor: default;
    user-select: none;
}

.nav-more-dropdown {
    display: none;
    flex-direction: column;
    position: absolute;
    top: calc(100% + 4px);
    right: 0;
    background: var(--bg-secondary);
    border: 1px solid var(--border);
    border-radius: 8px;
    min-width: 160px;
    padding: 4px;
    z-index: 200;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4);
}

.nav-more:hover .nav-more-dropdown,
.nav-more:focus-within .nav-more-dropdown {
    display: flex;
}

.nav-more-dropdown .nav-link {
    border-radius: 6px;
    width: 100%;
}
```

- [ ] **Step 3: Commit**

```bash
git add docs/style.css
git commit -m "feat: add nav-more dropdown CSS"
```

---

## Task 2: Update 8 "Clean" Pages (No Overflow Link Active)

**Files:** `docs/index.html`, `docs/team.html`, `docs/players.html`, `docs/player.html`, `docs/compare.html`, `docs/h2h.html`, `docs/recap.html`, `docs/shots.html`

On all 8 of these pages the overflow links appear as a plain block with no `active` class. Apply the same edit to each file.

- [ ] **Step 1: In 7 of the 8 files (all except `compare.html`), find this exact block and replace it**

**Find (old) — 8-space indentation (index, team, players, player, h2h, recap, shots):**
```html
        <a href="network.html" class="nav-link">Playmaking</a>
        <a href="replay.html" class="nav-link">Game Replay</a>
        <a href="records.html" class="nav-link">All-Time Records</a>
        <a href="playoffs.html" class="nav-link">Playoffs</a>
        <a href="mvp.html" class="nav-link">MVP Race</a>
        <a href="game-control.html" class="nav-link">Game Control</a>
        <a href="gci-history.html" class="nav-link">GCI History</a>
        <a href="about.html" class="nav-link">About</a>
```

**Replace with (new) — 8-space indentation:**
```html
        <a href="playoffs.html" class="nav-link">Playoffs</a>
        <a href="mvp.html" class="nav-link">MVP Race</a>
        <div class="nav-more">
            <span class="nav-link nav-more-btn">More ▾</span>
            <div class="nav-more-dropdown">
                <a href="network.html" class="nav-link">Playmaking</a>
                <a href="replay.html" class="nav-link">Game Replay</a>
                <a href="records.html" class="nav-link">All-Time Records</a>
                <a href="game-control.html" class="nav-link">Game Control</a>
                <a href="gci-history.html" class="nav-link">GCI History</a>
            </div>
        </div>
        <a href="about.html" class="nav-link">About</a>
```

- [ ] **Step 2: Apply the same edit to `docs/compare.html` — note 4-space indentation**

`compare.html` uses 4-space indented nav links (not 8-space like the other pages).

**Find (old) — 4-space indentation:**
```html
    <a href="network.html" class="nav-link">Playmaking</a>
    <a href="replay.html" class="nav-link">Game Replay</a>
    <a href="records.html" class="nav-link">All-Time Records</a>
    <a href="playoffs.html" class="nav-link">Playoffs</a>
    <a href="mvp.html" class="nav-link">MVP Race</a>
    <a href="game-control.html" class="nav-link">Game Control</a>
    <a href="gci-history.html" class="nav-link">GCI History</a>
    <a href="about.html" class="nav-link">About</a>
```

**Replace with (new) — 4-space indentation:**
```html
    <a href="playoffs.html" class="nav-link">Playoffs</a>
    <a href="mvp.html" class="nav-link">MVP Race</a>
    <div class="nav-more">
        <span class="nav-link nav-more-btn">More ▾</span>
        <div class="nav-more-dropdown">
            <a href="network.html" class="nav-link">Playmaking</a>
            <a href="replay.html" class="nav-link">Game Replay</a>
            <a href="records.html" class="nav-link">All-Time Records</a>
            <a href="game-control.html" class="nav-link">Game Control</a>
            <a href="gci-history.html" class="nav-link">GCI History</a>
        </div>
    </div>
    <a href="about.html" class="nav-link">About</a>
```

- [ ] **Step 2: Commit**

```bash
git add docs/index.html docs/team.html docs/players.html docs/player.html \
        docs/compare.html docs/h2h.html docs/recap.html docs/shots.html
git commit -m "feat: nav more dropdown — clean pages"
```

---

## Task 3: Update Pages Where a Main-Nav Link Is Active

**Files:** `docs/series.html`, `docs/playoffs.html`, `docs/mvp.html`, `docs/about.html`

These pages are identical to Task 2 except Playoffs, MVP Race, or About carries `active`. Apply the correct edit per file.

- [ ] **Step 1: `docs/series.html` and `docs/playoffs.html` — Playoffs link is active**

**Find (old):**
```html
        <a href="network.html" class="nav-link">Playmaking</a>
        <a href="replay.html" class="nav-link">Game Replay</a>
        <a href="records.html" class="nav-link">All-Time Records</a>
        <a href="playoffs.html" class="nav-link active">Playoffs</a>
        <a href="mvp.html" class="nav-link">MVP Race</a>
        <a href="game-control.html" class="nav-link">Game Control</a>
        <a href="gci-history.html" class="nav-link">GCI History</a>
        <a href="about.html" class="nav-link">About</a>
```

**Replace with (new):**
```html
        <a href="playoffs.html" class="nav-link active">Playoffs</a>
        <a href="mvp.html" class="nav-link">MVP Race</a>
        <div class="nav-more">
            <span class="nav-link nav-more-btn">More ▾</span>
            <div class="nav-more-dropdown">
                <a href="network.html" class="nav-link">Playmaking</a>
                <a href="replay.html" class="nav-link">Game Replay</a>
                <a href="records.html" class="nav-link">All-Time Records</a>
                <a href="game-control.html" class="nav-link">Game Control</a>
                <a href="gci-history.html" class="nav-link">GCI History</a>
            </div>
        </div>
        <a href="about.html" class="nav-link">About</a>
```

Apply to both `docs/series.html` and `docs/playoffs.html`.

- [ ] **Step 2: `docs/mvp.html` — MVP Race link is active**

**Find (old):**
```html
        <a href="network.html" class="nav-link">Playmaking</a>
        <a href="replay.html" class="nav-link">Game Replay</a>
        <a href="records.html" class="nav-link">All-Time Records</a>
        <a href="playoffs.html" class="nav-link">Playoffs</a>
        <a href="mvp.html" class="nav-link active">MVP Race</a>
        <a href="game-control.html" class="nav-link">Game Control</a>
        <a href="gci-history.html" class="nav-link">GCI History</a>
        <a href="about.html" class="nav-link">About</a>
```

**Replace with (new):**
```html
        <a href="playoffs.html" class="nav-link">Playoffs</a>
        <a href="mvp.html" class="nav-link active">MVP Race</a>
        <div class="nav-more">
            <span class="nav-link nav-more-btn">More ▾</span>
            <div class="nav-more-dropdown">
                <a href="network.html" class="nav-link">Playmaking</a>
                <a href="replay.html" class="nav-link">Game Replay</a>
                <a href="records.html" class="nav-link">All-Time Records</a>
                <a href="game-control.html" class="nav-link">Game Control</a>
                <a href="gci-history.html" class="nav-link">GCI History</a>
            </div>
        </div>
        <a href="about.html" class="nav-link">About</a>
```

- [ ] **Step 3: `docs/about.html` — About link is active**

**Find (old):**
```html
        <a href="network.html" class="nav-link">Playmaking</a>
        <a href="replay.html" class="nav-link">Game Replay</a>
        <a href="records.html" class="nav-link">All-Time Records</a>
        <a href="playoffs.html" class="nav-link">Playoffs</a>
        <a href="mvp.html" class="nav-link">MVP Race</a>
        <a href="game-control.html" class="nav-link">Game Control</a>
        <a href="gci-history.html" class="nav-link">GCI History</a>
        <a href="about.html" class="nav-link active">About</a>
```

**Replace with (new):**
```html
        <a href="playoffs.html" class="nav-link">Playoffs</a>
        <a href="mvp.html" class="nav-link">MVP Race</a>
        <div class="nav-more">
            <span class="nav-link nav-more-btn">More ▾</span>
            <div class="nav-more-dropdown">
                <a href="network.html" class="nav-link">Playmaking</a>
                <a href="replay.html" class="nav-link">Game Replay</a>
                <a href="records.html" class="nav-link">All-Time Records</a>
                <a href="game-control.html" class="nav-link">Game Control</a>
                <a href="gci-history.html" class="nav-link">GCI History</a>
            </div>
        </div>
        <a href="about.html" class="nav-link active">About</a>
```

- [ ] **Step 4: Commit**

```bash
git add docs/series.html docs/playoffs.html docs/mvp.html docs/about.html
git commit -m "feat: nav more dropdown — main-nav-active pages"
```

---

## Task 4: Update 3 Pages Where a "Top-Group" Overflow Link Is Active

**Files:** `docs/network.html`, `docs/replay.html`, `docs/records.html`

On these pages one of the first 3 overflow links (Playmaking, Game Replay, All-Time Records) is active. The `.nav-more-btn` must also get `.active`, and the matching dropdown link gets `.active`.

- [ ] **Step 1: `docs/network.html` — Playmaking is active**

**Find (old):**
```html
        <a href="network.html" class="nav-link active">Playmaking</a>
        <a href="replay.html" class="nav-link">Game Replay</a>
        <a href="records.html" class="nav-link">All-Time Records</a>
        <a href="playoffs.html" class="nav-link">Playoffs</a>
        <a href="mvp.html" class="nav-link">MVP Race</a>
        <a href="game-control.html" class="nav-link">Game Control</a>
        <a href="gci-history.html" class="nav-link">GCI History</a>
        <a href="about.html" class="nav-link">About</a>
```

**Replace with (new):**
```html
        <a href="playoffs.html" class="nav-link">Playoffs</a>
        <a href="mvp.html" class="nav-link">MVP Race</a>
        <div class="nav-more">
            <span class="nav-link nav-more-btn active">More ▾</span>
            <div class="nav-more-dropdown">
                <a href="network.html" class="nav-link active">Playmaking</a>
                <a href="replay.html" class="nav-link">Game Replay</a>
                <a href="records.html" class="nav-link">All-Time Records</a>
                <a href="game-control.html" class="nav-link">Game Control</a>
                <a href="gci-history.html" class="nav-link">GCI History</a>
            </div>
        </div>
        <a href="about.html" class="nav-link">About</a>
```

- [ ] **Step 2: `docs/replay.html` — Game Replay is active**

**Find (old):**
```html
        <a href="network.html" class="nav-link">Playmaking</a>
        <a href="replay.html" class="nav-link active">Game Replay</a>
        <a href="records.html" class="nav-link">All-Time Records</a>
        <a href="playoffs.html" class="nav-link">Playoffs</a>
        <a href="mvp.html" class="nav-link">MVP Race</a>
        <a href="game-control.html" class="nav-link">Game Control</a>
        <a href="gci-history.html" class="nav-link">GCI History</a>
        <a href="about.html" class="nav-link">About</a>
```

**Replace with (new):**
```html
        <a href="playoffs.html" class="nav-link">Playoffs</a>
        <a href="mvp.html" class="nav-link">MVP Race</a>
        <div class="nav-more">
            <span class="nav-link nav-more-btn active">More ▾</span>
            <div class="nav-more-dropdown">
                <a href="network.html" class="nav-link">Playmaking</a>
                <a href="replay.html" class="nav-link active">Game Replay</a>
                <a href="records.html" class="nav-link">All-Time Records</a>
                <a href="game-control.html" class="nav-link">Game Control</a>
                <a href="gci-history.html" class="nav-link">GCI History</a>
            </div>
        </div>
        <a href="about.html" class="nav-link">About</a>
```

- [ ] **Step 3: `docs/records.html` — All-Time Records is active (4-space indentation)**

`records.html` uses 4-space indented nav links.

**Find (old):**
```html
    <a href="network.html" class="nav-link">Playmaking</a>
    <a href="replay.html" class="nav-link">Game Replay</a>
    <a href="records.html" class="nav-link active">All-Time Records</a>
    <a href="playoffs.html" class="nav-link">Playoffs</a>
    <a href="mvp.html" class="nav-link">MVP Race</a>
    <a href="game-control.html" class="nav-link">Game Control</a>
    <a href="gci-history.html" class="nav-link">GCI History</a>
    <a href="about.html" class="nav-link">About</a>
```

**Replace with (new):**
```html
    <a href="playoffs.html" class="nav-link">Playoffs</a>
    <a href="mvp.html" class="nav-link">MVP Race</a>
    <div class="nav-more">
        <span class="nav-link nav-more-btn active">More ▾</span>
        <div class="nav-more-dropdown">
            <a href="network.html" class="nav-link">Playmaking</a>
            <a href="replay.html" class="nav-link">Game Replay</a>
            <a href="records.html" class="nav-link active">All-Time Records</a>
            <a href="game-control.html" class="nav-link">Game Control</a>
            <a href="gci-history.html" class="nav-link">GCI History</a>
        </div>
    </div>
    <a href="about.html" class="nav-link">About</a>
```

- [ ] **Step 4: Commit**

```bash
git add docs/network.html docs/replay.html docs/records.html
git commit -m "feat: nav more dropdown — top-group overflow active pages"
```

---

## Task 5: Update 2 Pages Where a "Bottom-Group" Overflow Link Is Active

**Files:** `docs/game-control.html`, `docs/gci-history.html`

- [ ] **Step 1: `docs/game-control.html` — Game Control is active**

**Find (old):**
```html
        <a href="network.html" class="nav-link">Playmaking</a>
        <a href="replay.html" class="nav-link">Game Replay</a>
        <a href="records.html" class="nav-link">All-Time Records</a>
        <a href="playoffs.html" class="nav-link">Playoffs</a>
        <a href="mvp.html" class="nav-link">MVP Race</a>
        <a href="game-control.html" class="nav-link active">Game Control</a>
        <a href="gci-history.html" class="nav-link">GCI History</a>
        <a href="about.html" class="nav-link">About</a>
```

**Replace with (new):**
```html
        <a href="playoffs.html" class="nav-link">Playoffs</a>
        <a href="mvp.html" class="nav-link">MVP Race</a>
        <div class="nav-more">
            <span class="nav-link nav-more-btn active">More ▾</span>
            <div class="nav-more-dropdown">
                <a href="network.html" class="nav-link">Playmaking</a>
                <a href="replay.html" class="nav-link">Game Replay</a>
                <a href="records.html" class="nav-link">All-Time Records</a>
                <a href="game-control.html" class="nav-link active">Game Control</a>
                <a href="gci-history.html" class="nav-link">GCI History</a>
            </div>
        </div>
        <a href="about.html" class="nav-link">About</a>
```

- [ ] **Step 2: `docs/gci-history.html` — GCI History is active**

**Find (old):**
```html
        <a href="network.html" class="nav-link">Playmaking</a>
        <a href="replay.html" class="nav-link">Game Replay</a>
        <a href="records.html" class="nav-link">All-Time Records</a>
        <a href="playoffs.html" class="nav-link">Playoffs</a>
        <a href="mvp.html" class="nav-link">MVP Race</a>
        <a href="game-control.html" class="nav-link">Game Control</a>
        <a href="gci-history.html" class="nav-link active">GCI History</a>
        <a href="about.html" class="nav-link">About</a>
```

**Replace with (new):**
```html
        <a href="playoffs.html" class="nav-link">Playoffs</a>
        <a href="mvp.html" class="nav-link">MVP Race</a>
        <div class="nav-more">
            <span class="nav-link nav-more-btn active">More ▾</span>
            <div class="nav-more-dropdown">
                <a href="network.html" class="nav-link">Playmaking</a>
                <a href="replay.html" class="nav-link">Game Replay</a>
                <a href="records.html" class="nav-link">All-Time Records</a>
                <a href="game-control.html" class="nav-link">Game Control</a>
                <a href="gci-history.html" class="nav-link active">GCI History</a>
            </div>
        </div>
        <a href="about.html" class="nav-link">About</a>
```

- [ ] **Step 3: Commit**

```bash
git add docs/game-control.html docs/gci-history.html
git commit -m "feat: nav more dropdown — bottom-group overflow active pages"
```
