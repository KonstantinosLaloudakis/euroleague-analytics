# U23 Historical Stats Table — Design Spec

**Date:** 2026-06-23  
**Status:** Approved  
**File to create:** `u23-history.html` (project root)

---

## Overview

A standalone HTML page that displays the best U23 seasons in Euroleague history (2007–2025) in a sortable table. Served locally via a dev server. Not part of the published docs/ site — no nav bar, no `about.html` update needed.

---

## Data Source

Loaded via `fetch('../data_cache/u23_historical_stats.json')` (relative path from project root, served at `/u23-history.html`).  
The JSON is an array of 145 objects. Relevant fields:

| Field | Type | Notes |
|-------|------|-------|
| `name` | string | `"DONCIC, LUKA"` |
| `season` | string | `"2017-18"` |
| `team` | string | 3-letter code e.g. `"MAD"` |
| `age` | number | Age at season midpoint |
| `gp` | number | Games played |
| `mpg` | number | Minutes per game |
| `ppg` / `pts_per36` | number | Points |
| `rpg` / `reb_per36` | number | Rebounds |
| `apg` / `ast_per36` | number | Assists |
| `spg` / `stl_per36` | number | Steals |
| `bpg` / `blk_per36` | number | Blocks |
| `pir` / `pir_per36` | number | PIR |

---

## Styling

- Import `docs/style.css` for CSS variables (`--bg-primary`, `--bg-secondary`, `--text-primary`, `--text-muted`, `--border`, `--accent-blue`, `--accent-gold`, etc.)
- Inline `<style>` block for page-specific rules — same pattern as all other pages
- Font: Inter via Google Fonts (already used project-wide)
- Dark theme matches the rest of the site

---

## Layout

```
┌─────────────────────────────────────────────────────┐
│  🏀 Best U23 Seasons in Euroleague History          │
│  Subtitle: methodology note                         │
├─────────────────────────────────────────────────────┤
│  [ Per Game ]  [ Per 36 Min ]      145 seasons      │
├────┬──────────┬────────┬──────┬────┬──────┬─── ... ─┤
│  # │ Player   │ Season │ Team │Age │  GP  │ MPG ...  │
├────┼──────────┼────────┼──────┼────┼──────┼─── ... ─┤
│  1 │ Doncic   │ 2017-18│ MAD  │18.9│  33  │ 26.0 ...│
│ .. │ ...      │        │      │    │      │         │
└────┴──────────┴────────┴──────┴────┴──────┴─── ... ─┘
```

---

## Toggle — Per Game vs Per 36 Min

Two buttons above the table:
- `Per Game` — shows `ppg`, `rpg`, `apg`, `spg`, `bpg`, `pir`
- `Per 36 Min` — shows `pts_per36`, `reb_per36`, `ast_per36`, `stl_per36`, `blk_per36`, `pir_per36`

The `#`, Player, Season, Team, Age, GP, MPG columns are always visible.  
Switching the toggle re-renders stat column values in place (no reload). Active button gets a filled background.  
Default: **Per 36 Min** (since that was the primary analysis).

---

## Table Columns (in order)

| Col | Header | Always visible | Default sort |
|-----|--------|----------------|-------------|
| `#` | # | ✓ | — (rank derived from sort) |
| `name` | Player | ✓ | |
| `season` | Season | ✓ | |
| `team` | Team | ✓ | |
| `age` | Age | ✓ | |
| `gp` | GP | ✓ | |
| `mpg` | MPG | ✓ | |
| stat cols | PTS / REB / AST / STL / BLK | toggled | |
| pir col | PIR | toggled | ✓ descending |

---

## Sort Behaviour

- Click a column header → sort by that column descending
- Click same header again → flip to ascending
- Active header: subtle highlight (`--accent-blue` tint) + arrow indicator (`↑` / `↓`) appended
- Numeric columns sort as `parseFloat`; string columns sort lexicographically
- Default sort on load: `pir_per36` descending (Per 36 Min mode)
- The `#` column always reflects the current sort order (1-based rank)

---

## Methodology Note (subtitle)

> "145 qualifying seasons · age < 23.5 at season midpoint · min 15 GP · min 12 MPG · min PIR 5"

---

## Error State

If the JSON fetch fails, show a centered message: `"Could not load data — make sure you're serving the file from a local server."`

---

## What This Is NOT

- Not paginated (145 rows fits in one scroll)
- No search/filter input
- No position filter
- Not linked from site nav (standalone)
- No `about.html` update needed

---

## File Structure

```
u23-history.html          ← the only new file
data_cache/
  u23_historical_stats.json  ← already exists
docs/
  style.css                  ← imported, no changes
```
