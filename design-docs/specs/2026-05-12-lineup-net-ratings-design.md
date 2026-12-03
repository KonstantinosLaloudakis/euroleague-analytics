# Lineup Net Ratings — Design Spec

**Date:** 2026-05-12  
**Feature:** Lineup Net Ratings (5-man units + pairs)  
**Status:** Approved, ready for implementation planning

---

## Overview

A new standalone **Lineups** page exposing net ratings for every 5-man lineup combination and every 2-man pair that meets a minimum possession threshold. This is the first publicly available lineup analytics tool for Euroleague and directly complements the existing RAPM metric (RAPM isolates individuals; lineups show which combinations work).

---

## Scope

- **Seasons:** All seasons where `data_cache/pbp_lineups_{season}.csv` exists (currently 2024, 2025). New seasons are picked up automatically as lineup CSVs are generated.
- **Granularity:** 5-man lineups and 2-man pairs. No 3- or 4-man combinations.
- **Minimum thresholds (fixed, no UI control):**
  - 5-man lineups: **75 possessions**
  - Pairs: **150 possessions**
  - Thresholds are absolute (not season-relative). Shorter historical seasons will surface fewer qualifying units, which is correct behaviour given less data.

---

## Architecture

### Phase: Pipeline (Phase 2 — Compute)

A new `calculate_lineups.py` script runs alongside `calculate_rapm.py` in `refresh_all.py` Phase 2.

**Steps:**
1. Scan `data_cache/` for all `pbp_lineups_{season}.csv` files.
2. For each season + game, call the existing `extract_stints()` / `parse_lineup()` logic (shared with `calculate_rapm.py`) to extract stint-level records: `(lineup_a, lineup_b, pts_a, pts_b, possessions_a, possessions_b)`.
3. Aggregate stints by `(season, team, lineup_tuple)` for 5-man units.
4. For pairs: enumerate all C(5,2) = 10 pair combinations from each 5-man lineup per stint, aggregate by `(season, team, pair_tuple)`.
5. Compute per-100-possession metrics: ORtg, DRtg, Net Rtg.
6. Filter: remove units below the possession threshold.
7. Output `docs/data/current/lineups.json`.

**Shared logic:** `parse_lineup()` and `extract_stints()` currently live in `calculate_rapm.py`. They should be extracted into a shared utility (e.g., `lineup_utils.py`) so both scripts can import them without duplication.

---

## Output Format

**File:** `docs/data/current/lineups.json`

```json
{
  "seasons": [2024, 2025],
  "fiveman": [
    {
      "season": 2025,
      "team": "MAD",
      "players": ["LLULL, SERGIO", "CAUSEUR, FABIEN", "WILLIAMS-GOSS, NIGEL", "TAVARES, WALTER", "POIRIER, VINCENT"],
      "poss": 210,
      "ortg": 118.4,
      "drtg": 102.1,
      "netrtg": 16.3,
      "gp": 14
    }
  ],
  "pairs": [
    {
      "season": 2025,
      "team": "MAD",
      "players": ["LLULL, SERGIO", "TAVARES, WALTER"],
      "poss": 480,
      "ortg": 116.2,
      "drtg": 103.5,
      "netrtg": 12.7,
      "gp": 22
    }
  ]
}
```

**Field definitions:**
- `seasons`: sorted list of all seasons present in the data
- `players`: array of player name strings in `"LASTNAME, FIRSTNAME"` format (existing convention)
- `poss`: total possessions the unit was on the floor together
- `ortg`: offensive rating — points scored per 100 possessions
- `drtg`: defensive rating — points allowed per 100 possessions (lower = better)
- `netrtg`: net rating = ortg − drtg
- `gp`: number of distinct games the unit appeared in together

---

## Frontend

**Files:** `docs/lineups.html`, `docs/lineups.js`

**Design pattern:** Follows existing page conventions — shared nav (`site-nav`), `style.css`, no build step.

### Page Structure

```
[Season Selector]    [5-Man Lineups | Pairs]    [Team Filter]

┌─────────────────────────────────────────────────────────┐
│ Players              │ Team │ GP │ Poss │ ORtg │ DRtg │ Net │
├─────────────────────────────────────────────────────────┤
│ Llull, Causeur, ...  │ MAD  │ 14 │ 210  │ 118  │ 102  │+16.3│
│ ...                  │ ...  │ .. │ ...  │ ...  │ ...  │ ... │
└─────────────────────────────────────────────────────────┘
Showing 47 lineups (min. 75 possessions)
```

### Behaviour

- **On load:** fetch `lineups.json`, populate season selector from `seasons` array, render table for latest season, all teams, 5-man tab.
- **Season change:** re-filter in-memory data, re-render table. No re-fetch.
- **Tab switch (5-Man ↔ Pairs):** swap data source, update threshold label in footer, re-render. No re-fetch.
- **Team filter change:** re-filter in-memory data, re-render. No re-fetch.
- **Default sort:** Net Rtg descending.
- **Column sort:** clicking any column header toggles asc/desc sort.
- **Net Rtg colour coding:** green for positive, red for negative — consistent with diverging bar style used elsewhere in the codebase.
- **Players column:** 5-man shows all 5 names comma-separated; pairs shows both names.

### Navigation

Added to the **More** dropdown in `site-nav`, consistent with how Title Race and other recent pages were integrated. All existing pages' nav dropdowns must be updated.

---

## Pipeline Integration

In `refresh_all.py` Phase 2, add `calculate_lineups.py` after `calculate_rapm.py` (it depends on the same `pbp_lineups_{season}.csv` files but not on RAPM output).

The script is unconditional — it always runs unless `--viz-only` is passed (same behaviour as other compute scripts).

---

## Refactor: `lineup_utils.py`

Extract `parse_lineup()` and `extract_stints()` from `calculate_rapm.py` into a new `lineup_utils.py` module. Update `calculate_rapm.py` to import from there. `calculate_lineups.py` also imports from there.

This is a small, targeted refactor that serves the current goal — not broader cleanup.

---

## Constraints & Edge Cases

- **Incomplete games mid-season:** only completed games are in the lineup CSV; no special handling needed.
- **Playoff/play-in games:** include all game codes (unlike TPM/WIR which exclude codes > 380). Lineups are meaningful across all phases.
- **Player name consistency:** use the raw name strings from the lineup CSV columns as-is — same approach as RAPM.
- **Season format variation:** the possession threshold is absolute. In seasons with fewer games, fewer lineups will qualify — this is intentional and correct.
- **about.html:** update to document the Lineups page and the lineup net rating metrics.
