# Player Comparison Page — Design Spec

**Date:** 2026-05-07
**Project:** Euroleague Analytics (BBRef for Euroleague)
**Status:** Approved

---

## Overview

A standalone `compare.html` page that lets users pick any two players from the 19-season Euroleague dataset and compare them side-by-side: career averages via dual-bar Tale of the Tape, plus per-season stat tables for each. Shareable via URL params.

---

## Architecture

### New files
- `docs/compare.html` — page shell, nav, styles
- `docs/compare.js` — all rendering logic

### Data source
- `docs/data/current/player_career_stats.json` (already exists, no backend changes)
  - `index`: array of `{code, name, current_team, seasons}` — used for autocomplete
  - `players`: dict keyed by player code, each with:
    - `name`, `image`, `position`, `nationality`
    - `seasons[]`: per-season stats (season, team_code, team_name, gp, ppg, rpg, apg, spg, bpg, tpg, pir, fg2_pct, fg3_pct, ft_pct)
    - `career`: career averages (same stat keys)

### URL scheme
`compare.html?a=<code_a>&b=<code_b>`

- URL params are read on page load to pre-fill both slots (enables sharing)
- URL updates reactively whenever either player slot changes (via `history.replaceState`)
- Player codes are the numeric string codes from the index (e.g. `018860`)

### Data flow
1. Page loads → fetch `player_career_stats.json` once → build in-memory lookup `{code → player}`
2. Read `?a=` and `?b=` params → pre-fill slots if found
3. User types in search box → filter index by name (case-insensitive substring) → show dropdown
4. User selects player → update slot, update URL param, re-render affected sections

---

## Layout & Components

### 1. Search row (always visible)
- Two autocomplete inputs side by side: "Player A" (left) and "Player B" (right)
- Typing filters the 1,153-entry index by name substring
- Selecting a result sets the slot, updates the URL, and triggers re-render
- A swap button (⇄) between the inputs swaps both slots and updates both URL params
- Each input shows the selected player's name when a slot is filled

### 2. Hero cards (renders when ≥1 player selected)
- Two cards with: headshot (`image` field, fallback to initials placeholder), full name, nationality, seasons count in EL, teams played for (comma-separated from seasons array, deduplicated)
- Left-border accent color from the player's most recent team color (via `TEAM_COLORS` from `constants.js`)
- "vs" divider between the two cards (hidden / replaced by prompt when only one player selected)

### 3. Tale of the Tape — Career averages (renders when both players selected)
- Dual horizontal bar per stat row, reusing the `.tot-row` CSS pattern from `series.html`
- Player A bar extends left (A's last-team color), Player B bar extends right (B's last-team color)
- Metric label centered between the two bars
- Stats shown (in order): PPG, RPG, APG, SPG, BPG, PIR, FG2%, FG3%, FT%
- For FG2%, FG3%, FT%: bar widths scaled to 0–100% range (already a percentage)
- For counting stats: bar widths scaled relative to max of the two values
- The leader's numeric value is bolded; loser's is normal weight

### 4. Per-season tables (renders when ≥1 player selected)
- Two tables side by side on desktop (≥768px), stacked on mobile
- Identical column headers: Season · Team · GP · PPG · RPG · APG · SPG · PIR · FG2% · FG3%
- Pinned "Career" row at the top of each table (from `career` object) — visually separated by a subtle divider
- Season rows ordered newest-first
- Each table has a colored header strip using the player's last-team color
- If only one player selected, only that player's table renders (full-width)

---

## Navigation

- "Compare" nav link added to all pages, positioned between "Careers" and "Head-to-Head"
- `about.html` updated to document the Compare page

---

## Edge Cases

| Case | Behavior |
|---|---|
| Only Player A selected | Hero card for A shown solo; season table for A shown full-width; ToT section hidden; prompt shown to search Player B |
| Only Player B selected | Same as above but for B |
| Both selected, no seasonal overlap | Tables are independent — no empty cells; both show their full season history |
| Invalid code in URL param | Slot treated as empty; inline message "Player not found" shown in that slot |
| Player with no image | Initials-based circular placeholder using team color |
| Single-season player | Career row equals that one season; table shows 1 row |

---

## Responsive Behavior

| Breakpoint | Layout |
|---|---|
| ≥768px | Search inputs side-by-side; hero cards side-by-side; ToT full-width; season tables side-by-side |
| <768px | Search inputs stacked; hero cards stacked (A above B); ToT full-width; season tables stacked (A above B) |

---

## Out of Scope

- Advanced metrics (RAPM, WP) — excluded by design decision; box score + PIR only
- Season trajectory charts — excluded; per-season table covers this need
- Comparing more than two players
- Cross-season normalization or era adjustment
