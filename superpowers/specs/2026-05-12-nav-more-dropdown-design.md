# Nav "More ▾" Overflow Dropdown — Design Spec

**Date:** 2026-05-12
**Project:** Euroleague Analytics
**Status:** Approved

---

## Overview

The site nav has grown to 17 links and is visually crowded. This change trims the main nav bar to 11 primary links by moving 5 lower-traffic pages into a CSS-only "More ▾" dropdown at the end of the nav.

---

## Link Grouping

**Final nav order (left to right):**
Season Hub · Team Deep-Dive · Player Stats · Careers · Compare · Head-to-Head · Game Recap · Shot Lab · Playoffs · MVP Race · More ▾ · About

**"More ▾" dropdown contains (5 links, in this order):**
Playmaking · Game Replay · All-Time Records · Game Control · GCI History

The `.nav-more` wrapper is positioned between MVP Race and About.

---

## Architecture

**Files changed:**
- `docs/style.css` — one new CSS block for `.nav-more` and `.nav-more-dropdown`
- All 17 HTML pages — nav restructured to use `.nav-more` wrapper

**No new files. No JS.**

---

## HTML Structure

Replace the 5 individual overflow links in every page's `<nav>` with this wrapper:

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

**Active state:** On the 5 pages whose links move into the dropdown, the `.nav-more-btn` receives the `.active` class so the purple highlight appears on "More ▾", indicating the current section.

Example — `network.html`:
```html
<span class="nav-link nav-more-btn active">More ▾</span>
```
And inside the dropdown, `network.html`'s link also gets `.active`:
```html
<a href="network.html" class="nav-link active">Playmaking</a>
```

---

## CSS Addition to `style.css`

Add after the existing `.nav-link.active` block:

```css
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

---

## Pages to Modify

All 17 HTML files in `docs/`:

| File | Active link moves to dropdown? |
|---|---|
| index.html | No |
| team.html | No |
| players.html | No |
| player.html | No |
| compare.html | No |
| h2h.html | No |
| recap.html | No |
| shots.html | No |
| playoffs.html | No |
| mvp.html | No |
| about.html | No |
| network.html | Yes — `.nav-more-btn` gets `.active`, `network.html` link in dropdown gets `.active` |
| replay.html | Yes — `.nav-more-btn` gets `.active`, `replay.html` link in dropdown gets `.active` |
| records.html | Yes — `.nav-more-btn` gets `.active`, `records.html` link in dropdown gets `.active` |
| game-control.html | Yes — `.nav-more-btn` gets `.active`, `game-control.html` link in dropdown gets `.active` |
| gci-history.html | Yes — `.nav-more-btn` gets `.active`, `gci-history.html` link in dropdown gets `.active` |
| series.html | No |

---

## Behaviour

- **Desktop hover:** Dropdown opens on mouse-over `.nav-more`, closes when mouse leaves
- **Keyboard:** Tab into `.nav-more-btn`, then Tab through dropdown links; `:focus-within` keeps it open while focus is inside
- **Mobile:** Nav already uses `overflow-x: auto` scroll — no change to mobile behaviour
- **Active page in dropdown:** Both `.nav-more-btn` and the matching dropdown link carry `.active`

---

## Out of Scope

- Mobile-specific dropdown (touch tap-to-open) — existing horizontal scroll handles mobile
- Animation/transition on dropdown open — plain show/hide is sufficient
- Restructuring nav order beyond the specified grouping
