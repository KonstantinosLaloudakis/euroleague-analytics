# Championship Finals Lead Changes — Design

**Date:** 2026-05-25  
**Status:** Approved  
**Location:** New section on `playoffs.html`

## Overview

Add a "Championship Finals — All-Time Ranking" section to the playoffs page. It lists all 19 Euroleague championship final games ranked by lead changes, letting users see at a glance which finals were the most contested.

## Data Pipeline

**File to modify:** `export_dashboard_data.py`

New function `compute_championship_finals_history()`:

1. For each season 2007–2025, read `data_cache/pbp_{season}.csv`.
2. Do a discovery pass first to map the exact `Phase`/`Round` label for the championship final in each season (labels vary — e.g. "Final Four", "FF Final", etc.).
3. Filter rows to the championship final gamecode.
4. Build a running score timeline from scoring plays (rows where `POINTS_A` or `POINTS_B` is non-null). Forward-fill to get continuous score state.
5. Compute:
   - **lead_changes** — count transitions where `sign(A − B)` flips (ties don't count as a lead change)
   - **times_tied** — distinct play-indices where `A == B`, excluding the 0-0 game start
   - **max_deficit_overcome** — largest deficit the eventual winner ever faced (0 if they led wire-to-wire)
6. Pair with game metadata (home/away/scores/winner) from `all_po_games.csv` or season games CSVs.
7. Check `docs/data/{season}/{gamecode}.json` existence to set `has_replay: true/false`.
8. Write result to `dashboard.json` under key `championship_finals_history`, pre-sorted descending by `lead_changes`.

## Data Shape

```json
"championship_finals_history": [
  {
    "season": 2019,
    "gamecode": 260,
    "home": "CSK",
    "away": "PAN",
    "home_score": 91,
    "away_score": 83,
    "winner": "CSK",
    "lead_changes": 14,
    "times_tied": 8,
    "max_deficit_overcome": 12,
    "has_replay": true
  }
]
```

Fields:
- `winner` — team code, used for color-coding and bolding the winning side
- `max_deficit_overcome` — points; 0 means the winner led wire-to-wire
- `has_replay` — whether `docs/data/{season}/{gamecode}.json` exists
- List is pre-sorted by `lead_changes` descending

## Frontend

### playoffs.html

Add a new `stat-card` section after the Player of the Playoffs section:

```html
<div class="stat-card" id="championship-finals-section" style="margin-top:1rem;display:none">
    <h3>🏆 Championship Finals — All-Time Ranking</h3>
    <p>All 19 Euroleague championship finals, ranked by lead changes.</p>
    <div id="championship-finals-list"></div>
</div>
```

### playoffs.js

New `renderChampionshipFinals(data)` function called from `init()` with `data.championship_finals_history`.

Each row renders as a compact card:

```
#1  2019  CSKA vs Fenerbahçe  91–83  | 14 lead changes · 8 ties · Comeback: 12pts  ▶ Replay
```

Card anatomy:
- **Rank** — `#1`, `#2`, … badge on the left
- **Season year**
- **Matchup** — winner name in team color (bold), loser name at 50% opacity, final score
- **Stats** — three inline pills: `{N} lead changes`, `{N} tied`, `Comeback: {N}pts` (or `Wire-to-wire` if 0)
- **Replay link** — only when `has_replay: true`; links to `replay.html?season={season}&gamecode={gamecode}`

No sorting controls — 19 rows, fixed sort by lead changes. Section hidden until data present, matching all other conditional sections.

## Files Changed

| File | Change |
|------|--------|
| `export_dashboard_data.py` | Add `compute_championship_finals_history()`, call it and include output in dashboard export |
| `docs/playoffs.html` | Add new section markup |
| `docs/playoffs.js` | Add `renderChampionshipFinals()`, call from `init()` |
| `docs/data/current/dashboard.json` | New `championship_finals_history` key (generated) |
