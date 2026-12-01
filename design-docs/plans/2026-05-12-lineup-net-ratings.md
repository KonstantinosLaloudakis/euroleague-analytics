# Lineup Net Ratings Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a standalone Lineups page showing 5-man and 2-man pair net ratings for all seasons that have lineup data, powered by a new `calculate_lineups.py` script and `docs/data/current/lineups.json`.

**Architecture:** Extract shared lineup parsing logic from `calculate_rapm.py` into `lineup_utils.py`, then build `calculate_lineups.py` that aggregates stints into per-100-possession ratings. The frontend fetches a single `lineups.json`, filters in-memory on season/team/tab change — no re-fetch.

**Tech Stack:** Python (pandas, json, glob, itertools), vanilla JS, existing `constants.js` utilities (`fetchJSON`, `TEAM_NAMES`), existing `style.css`.

---

### Task 1: Create `lineup_utils.py` — extract shared lineup logic

**Files:**
- Create: `lineup_utils.py`
- Read: `calculate_rapm.py:37-166` (source of constants + functions to extract)

- [ ] **Step 1: Write a validation script that will fail until the module exists**

Create `check_lineup_utils.py`:

```python
from lineup_utils import parse_lineup, extract_stints, FGA_TYPES, TO_TYPES, FTA_TYPES, OREB_TYPES
import pandas as pd
import numpy as np

# parse_lineup: valid input
val = "['LLULL, SERGIO', 'CAUSEUR, FABIEN', 'WILLIAMS-GOSS, NIGEL', 'TAVARES, WALTER', 'POIRIER, VINCENT']"
result = parse_lineup(val)
assert result is not None, "should parse valid lineup"
assert len(result) == 5, "should return 5 players"
assert isinstance(result, tuple), "should return tuple"
assert result == tuple(sorted(result)), "should be sorted"

# parse_lineup: invalid inputs
assert parse_lineup(None) is None, "None → None"
assert parse_lineup(float('nan')) is None, "nan → None"
assert parse_lineup("['A', 'B']") is None, "< 5 players → None"

# constants exported
assert '2FGM' in FGA_TYPES
assert 'TO' in TO_TYPES

print("OK: lineup_utils validation passed")
```

- [ ] **Step 2: Run validation — expect ImportError**

```
.venv\Scripts\python.exe check_lineup_utils.py
```

Expected: `ModuleNotFoundError: No module named 'lineup_utils'`

- [ ] **Step 3: Create `lineup_utils.py`**

```python
import ast
import pandas as pd
import numpy as np

FGA_TYPES = {'2FGM', '2FGA', '3FGM', '3FGA'}
TO_TYPES  = {'TO'}
FTA_TYPES = {'FTM', 'FTA'}
OREB_TYPES = {'O'}


def parse_lineup(val):
    """Parse a lineup column value into a sorted tuple of player names."""
    if pd.isna(val):
        return None
    try:
        players = ast.literal_eval(val) if isinstance(val, str) else val
        if isinstance(players, list) and len(players) == 5:
            return tuple(sorted(players))
    except Exception:
        pass
    return None


def extract_stints(game_df, lineup_col_a, lineup_col_b):
    """
    Extract stints from a single game's play-by-play data.
    A stint = contiguous stretch where the same 10 players are on court.
    Returns list of stint dicts: lineup_a, lineup_b, team_a, team_b,
    pts_a, pts_b, poss.
    """
    team_a = lineup_col_a.replace('Lineup_', '')
    team_b = lineup_col_b.replace('Lineup_', '')

    game_df = game_df.sort_values('NUMBEROFPLAY').copy()

    for col in ['POINTS_A', 'POINTS_B']:
        if col in game_df.columns:
            game_df[col] = pd.to_numeric(game_df[col], errors='coerce')
            game_df[col] = game_df[col].ffill().fillna(0)

    stints = []
    prev_key = None
    cur_a = cur_b = None
    start_score_a = start_score_b = 0.0
    last_a = last_b = 0.0
    stint_fga = stint_fta = stint_to = stint_oreb = 0

    for _, row in game_df.iterrows():
        la = parse_lineup(row.get(lineup_col_a))
        lb = parse_lineup(row.get(lineup_col_b))

        if la is None or lb is None:
            continue

        key = (la, lb)

        sa = row.get('POINTS_A', np.nan)
        sb = row.get('POINTS_B', np.nan)
        if pd.notna(sa):
            last_a = float(sa)
        if pd.notna(sb):
            last_b = float(sb)

        if key != prev_key:
            if prev_key is not None:
                poss = stint_fga + 0.44 * stint_fta + stint_to - stint_oreb
                if poss >= 1:
                    stints.append({
                        'lineup_a': cur_a, 'lineup_b': cur_b,
                        'team_a': team_a, 'team_b': team_b,
                        'pts_a': last_a - start_score_a,
                        'pts_b': last_b - start_score_b,
                        'poss': max(poss, 1),
                    })
            prev_key = key
            cur_a, cur_b = la, lb
            start_score_a = last_a
            start_score_b = last_b
            stint_fga = stint_fta = stint_to = stint_oreb = 0

        pt = row.get('PLAYTYPE', '')
        if pt in FGA_TYPES:
            stint_fga += 1
        elif pt in FTA_TYPES:
            stint_fta += 1
        elif pt in TO_TYPES:
            stint_to += 1
        elif pt in OREB_TYPES:
            stint_oreb += 1

    if prev_key is not None:
        poss = stint_fga + 0.44 * stint_fta + stint_to - stint_oreb
        if poss >= 1:
            stints.append({
                'lineup_a': cur_a, 'lineup_b': cur_b,
                'team_a': team_a, 'team_b': team_b,
                'pts_a': last_a - start_score_a,
                'pts_b': last_b - start_score_b,
                'poss': max(poss, 1),
            })

    return stints
```

- [ ] **Step 4: Run validation — expect pass**

```
.venv\Scripts\python.exe check_lineup_utils.py
```

Expected: `OK: lineup_utils validation passed`

- [ ] **Step 5: Commit**

```
git add lineup_utils.py check_lineup_utils.py
git commit -m "feat: extract lineup_utils.py with parse_lineup and extract_stints"
```

---

### Task 2: Update `calculate_rapm.py` to import from `lineup_utils`

**Files:**
- Modify: `calculate_rapm.py`

- [ ] **Step 1: Replace constant definitions and function definitions with imports**

In `calculate_rapm.py`, replace lines 37–41 (the four constants) and lines 56–166 (`parse_lineup` + `extract_stints`) with a single import. The existing `import ast` line can also be removed since it's now only used in `lineup_utils.py`.

Find and replace the block:

```python
# Play types for possession estimation
FGA_TYPES = {'2FGM', '2FGA', '3FGM', '3FGA'}
TO_TYPES = {'TO'}
FTA_TYPES = {'FTM', 'FTA'}
OREB_TYPES = {'O'}
```

Replace with:

```python
from lineup_utils import parse_lineup, extract_stints, FGA_TYPES, TO_TYPES, FTA_TYPES, OREB_TYPES
```

Then delete the `parse_lineup` function definition (lines 56–66) and the `extract_stints` function definition (lines 69–166). Also remove the `import ast` line from the top of the file since `lineup_utils.py` now owns it.

- [ ] **Step 2: Verify RAPM still imports cleanly**

```
.venv\Scripts\python.exe -c "import calculate_rapm; print('OK')"
```

Expected: `OK`

- [ ] **Step 3: Commit**

```
git add calculate_rapm.py
git commit -m "refactor: import lineup utils from lineup_utils in calculate_rapm"
```

---

### Task 3: Create `calculate_lineups.py`

**Files:**
- Create: `calculate_lineups.py`

- [ ] **Step 1: Write the script**

```python
"""
Lineup Net Ratings — All available seasons.
Computes offensive, defensive, and net rating per 100 possessions
for every 5-man lineup and 2-man pair that meets a minimum possession threshold.

Reads:  data_cache/pbp_lineups_{season}.csv  (all available seasons)
Writes: docs/data/current/lineups.json
"""

import os
import re
import json
import glob
from collections import defaultdict
from itertools import combinations

import pandas as pd

from lineup_utils import extract_stints

CACHE_DIR    = "data_cache"
OUT_FILE     = os.path.join("docs", "data", "current", "lineups.json")
MIN_POSS_5   = 75
MIN_POSS_2   = 150


def process_season(season):
    path = os.path.join(CACHE_DIR, f"pbp_lineups_{season}.csv")
    df = pd.read_csv(path, low_memory=False)
    print(f"  Season {season}: {len(df):,} rows, {df['Gamecode'].nunique()} games")

    fiveman = defaultdict(lambda: {'poss': 0.0, 'pts_for': 0.0, 'pts_against': 0.0, 'games': set()})
    pairs   = defaultdict(lambda: {'poss': 0.0, 'pts_for': 0.0, 'pts_against': 0.0, 'games': set()})

    for gc, game_df in df.groupby('Gamecode'):
        lineup_cols = [c for c in game_df.columns
                       if c.startswith('Lineup_') and game_df[c].notna().any()]
        if len(lineup_cols) != 2:
            continue

        col_a, col_b = lineup_cols[0], lineup_cols[1]
        stints = extract_stints(game_df, col_a, col_b)
        gamecode = int(gc)

        for s in stints:
            # ── 5-man: team A ──
            ka = (s['team_a'], s['lineup_a'])
            fiveman[ka]['poss']       += s['poss']
            fiveman[ka]['pts_for']    += s['pts_a']
            fiveman[ka]['pts_against']+= s['pts_b']
            fiveman[ka]['games'].add(gamecode)

            # ── 5-man: team B ──
            kb = (s['team_b'], s['lineup_b'])
            fiveman[kb]['poss']       += s['poss']
            fiveman[kb]['pts_for']    += s['pts_b']
            fiveman[kb]['pts_against']+= s['pts_a']
            fiveman[kb]['games'].add(gamecode)

            # ── Pairs: team A ──
            for pair in combinations(s['lineup_a'], 2):
                pk = (s['team_a'], tuple(sorted(pair)))
                pairs[pk]['poss']       += s['poss']
                pairs[pk]['pts_for']    += s['pts_a']
                pairs[pk]['pts_against']+= s['pts_b']
                pairs[pk]['games'].add(gamecode)

            # ── Pairs: team B ──
            for pair in combinations(s['lineup_b'], 2):
                pk = (s['team_b'], tuple(sorted(pair)))
                pairs[pk]['poss']       += s['poss']
                pairs[pk]['pts_for']    += s['pts_b']
                pairs[pk]['pts_against']+= s['pts_a']
                pairs[pk]['games'].add(gamecode)

    def to_records(agg, min_poss):
        records = []
        for (team, lineup), d in agg.items():
            if d['poss'] < min_poss:
                continue
            ortg = d['pts_for']    / d['poss'] * 100
            drtg = d['pts_against']/ d['poss'] * 100
            records.append({
                'season': season,
                'team':   team,
                'players': list(lineup),
                'poss':   round(d['poss'], 1),
                'ortg':   round(ortg, 1),
                'drtg':   round(drtg, 1),
                'netrtg': round(ortg - drtg, 1),
                'gp':     len(d['games']),
            })
        return records

    return to_records(fiveman, MIN_POSS_5), to_records(pairs, MIN_POSS_2)


def main():
    pattern = os.path.join(CACHE_DIR, "pbp_lineups_*.csv")
    files   = sorted(glob.glob(pattern))

    if not files:
        print(f"No pbp_lineups_*.csv files found in {CACHE_DIR}/")
        return

    all_fiveman, all_pairs, seasons = [], [], []

    for f in files:
        m = re.search(r'pbp_lineups_(\d{4})\.csv$', f)
        if not m:
            continue
        season = int(m.group(1))
        fiveman, pairs = process_season(season)
        all_fiveman.extend(fiveman)
        all_pairs.extend(pairs)
        seasons.append(season)
        print(f"    → {len(fiveman)} lineups, {len(pairs)} pairs qualifying")

    out = {
        'seasons':  sorted(seasons),
        'fiveman':  all_fiveman,
        'pairs':    all_pairs,
    }

    os.makedirs(os.path.dirname(OUT_FILE), exist_ok=True)
    with open(OUT_FILE, 'w') as f:
        json.dump(out, f)

    print(f"\n✅ {len(all_fiveman)} lineups + {len(all_pairs)} pairs "
          f"across {len(seasons)} seasons → {OUT_FILE}")


if __name__ == '__main__':
    main()
```

- [ ] **Step 2: Run the script and validate output**

```
.venv\Scripts\python.exe calculate_lineups.py
```

Expected output (values will vary):
```
  Season 2024: ... rows, ... games
    → N lineups, M pairs qualifying
  Season 2025: ... rows, ... games
    → N lineups, M pairs qualifying

✅ NNN lineups + MMM pairs across 2 seasons → docs/data/current/lineups.json
```

- [ ] **Step 3: Spot-check the output JSON**

```
.venv\Scripts\python.exe -c "
import json
with open('docs/data/current/lineups.json') as f:
    d = json.load(f)
print('seasons:', d['seasons'])
print('fiveman count:', len(d['fiveman']))
print('pairs count:', len(d['pairs']))
sample = d['fiveman'][0]
print('sample fiveman:', sample)
assert len(sample['players']) == 5, 'fiveman must have 5 players'
sample2 = d['pairs'][0]
assert len(sample2['players']) == 2, 'pairs must have 2 players'
assert sample['poss'] >= 75, 'fiveman must meet min threshold'
assert sample2['poss'] >= 150, 'pairs must meet min threshold'
print('OK: lineups.json structure valid')
"
```

- [ ] **Step 4: Commit**

```
git add calculate_lineups.py docs/data/current/lineups.json
git commit -m "feat: add calculate_lineups.py — 5-man and pair net ratings"
```

---

### Task 4: Integrate `calculate_lineups.py` into `refresh_all.py`

**Files:**
- Modify: `refresh_all.py:152-158`

- [ ] **Step 1: Add lineup compute step after RAPM in Phase 2**

In `refresh_all.py`, find:

```python
        results.append(('RAPM Ratings', run_step(
            'Computing Regularized Adjusted Plus-Minus (RAPM)',
            'calculate_rapm.py'
        )))
        results.append(('GCI Ratings', run_step(
```

Replace with:

```python
        results.append(('RAPM Ratings', run_step(
            'Computing Regularized Adjusted Plus-Minus (RAPM)',
            'calculate_rapm.py'
        )))
        results.append(('Lineup Net Ratings', run_step(
            'Computing Lineup Net Ratings (5-man + pairs)',
            'calculate_lineups.py'
        )))
        results.append(('GCI Ratings', run_step(
```

- [ ] **Step 2: Verify the pipeline step appears correctly**

```
.venv\Scripts\python.exe refresh_all.py --viz-only
```

Expected: the summary at the end should list `Lineup Net Ratings` as a step (it will be skipped by `--viz-only` but should not error).

Actually `--viz-only` skips Phase 2 entirely, so instead verify the import is clean:

```
.venv\Scripts\python.exe -c "import refresh_all; print('OK')"
```

Expected: `OK`

- [ ] **Step 3: Commit**

```
git add refresh_all.py
git commit -m "feat: add calculate_lineups to Phase 2 of refresh pipeline"
```

---

### Task 5: Create `docs/lineups.html`

**Files:**
- Create: `docs/lineups.html`

- [ ] **Step 1: Create the page**

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="theme-color" content="#0f1117">
  <title>Lineup Net Ratings — Euroleague Analytics</title>
  <meta name="description" content="5-man lineup and 2-man pair net ratings for every Euroleague season — offensive, defensive, and net rating per 100 possessions.">
  <meta property="og:title" content="Lineup Net Ratings — Euroleague Analytics">
  <meta property="og:description" content="Discover which 5-man lineups and player pairs dominate on both ends of the floor.">
  <meta property="og:image" content="og-image.png">
  <meta property="og:type" content="website">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&family=Outfit:wght@700;800&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="style.css">
  <style>
    .lineups-page { max-width: 1100px; margin: 0 auto; padding: 20px 16px; }

    .lineups-header { margin-bottom: 20px; }
    .lineups-title {
      font-family: 'Outfit', sans-serif;
      font-size: 28px;
      font-weight: 800;
      color: var(--text-primary);
      margin-bottom: 4px;
    }
    .lineups-subtitle { font-size: 13px; color: var(--text-muted); }

    .lineups-controls {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
      margin-bottom: 16px;
    }
    .lineups-controls select {
      background: var(--bg-secondary);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      color: var(--text-primary);
      font-size: 13px;
      padding: 6px 10px;
      cursor: pointer;
    }
    .lineups-tabs {
      display: flex;
      gap: 4px;
      background: var(--bg-secondary);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 3px;
    }
    .lineups-tabs .tab-btn {
      padding: 5px 14px;
      border-radius: calc(var(--radius) - 2px);
      font-size: 12px;
      font-weight: 600;
      color: var(--text-muted);
      cursor: pointer;
      border: none;
      background: transparent;
      transition: background .15s, color .15s;
    }
    .lineups-tabs .tab-btn.active {
      background: var(--accent-blue);
      color: #fff;
    }

    .lineups-card {
      background: var(--bg-secondary);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 16px;
      overflow-x: auto;
    }
    .lineups-table {
      width: 100%;
      border-collapse: collapse;
      font-size: 12px;
      white-space: nowrap;
    }
    .lineups-table thead th {
      padding: 7px 10px;
      font-size: 10px;
      font-weight: 600;
      color: var(--text-muted);
      text-transform: uppercase;
      letter-spacing: .05em;
      background: var(--bg-primary);
      position: sticky;
      top: 0;
      user-select: none;
    }
    .lineups-table thead th.text-right { text-align: right; }
    .lineups-table thead th:first-child { text-align: left; }
    .lineups-table tbody tr { border-bottom: 1px solid #0f1929; }
    .lineups-table tbody tr:hover { background: #1a2744; }
    .lineups-table td { padding: 7px 10px; color: var(--text-secondary); }
    .lineups-table td.text-right { text-align: right; }
    .lineups-table td.text-left  { text-align: left; }
    .lineups-table td.players-cell {
      max-width: 340px;
      white-space: normal;
      line-height: 1.4;
    }
    .lineups-count {
      margin-top: 10px;
      font-size: 11px;
      color: var(--text-muted);
    }

    @media (max-width: 767px) {
      .lineups-title { font-size: 22px; }
      .lineups-controls { flex-direction: column; align-items: flex-start; }
    }
  </style>
</head>
<body>

  <nav class="site-nav">
    <span class="site-nav-brand">🏀 Euroleague Analytics</span>
    <a href="index.html" class="nav-link">Season Hub</a>
    <a href="team.html" class="nav-link">Team Deep-Dive</a>
    <a href="players.html" class="nav-link">Player Stats</a>
    <a href="player.html" class="nav-link">Careers</a>
    <a href="compare.html" class="nav-link">Compare</a>
    <a href="h2h.html" class="nav-link">Head-to-Head</a>
    <a href="recap.html" class="nav-link">Game Recap</a>
    <a href="shots.html" class="nav-link">Shot Lab</a>
    <a href="playoffs.html" class="nav-link">Playoffs</a>
    <a href="mvp.html" class="nav-link">MVP Race</a>
    <div class="nav-more">
      <span class="nav-link nav-more-btn active">More ▾</span>
      <div class="nav-more-dropdown">
        <a href="network.html" class="nav-link">Playmaking</a>
        <a href="replay.html" class="nav-link">Game Replay</a>
        <a href="records.html" class="nav-link">All-Time Records</a>
        <a href="game-control.html" class="nav-link">Game Control</a>
        <a href="gci-history.html" class="nav-link">GCI History</a>
        <a href="title-race.html" class="nav-link">Title Race</a>
        <a href="lineups.html" class="nav-link active">Lineups</a>
      </div>
    </div>
    <a href="about.html" class="nav-link">About</a>
  </nav>

  <main class="lineups-page">
    <div class="lineups-header">
      <h1 class="lineups-title">Lineup Net Ratings</h1>
      <p class="lineups-subtitle">Offensive, defensive, and net rating per 100 possessions · 5-man lineups and 2-man pairs</p>
    </div>

    <div class="lineups-controls">
      <select id="season-select" aria-label="Season"></select>
      <div class="lineups-tabs" role="tablist">
        <button class="tab-btn active" data-tab="fiveman" role="tab">5-Man Lineups</button>
        <button class="tab-btn" data-tab="pairs" role="tab">Pairs</button>
      </div>
      <select id="team-select" aria-label="Team filter"></select>
    </div>

    <div class="lineups-card">
      <div id="lineups-table-container"></div>
      <p class="lineups-count" id="lineups-count"></p>
    </div>
  </main>

  <script src="constants.js"></script>
  <script src="lineups.js"></script>
  <!-- Cloudflare Web Analytics -->
  <script defer src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{"token": "5f641b8c23db459fa52246a9414adfb3"}'></script>
  <!-- End Cloudflare Web Analytics -->
</body>
</html>
```

- [ ] **Step 2: Commit**

```
git add docs/lineups.html
git commit -m "feat: add lineups.html page shell"
```

---

### Task 6: Create `docs/lineups.js`

**Files:**
- Create: `docs/lineups.js`

- [ ] **Step 1: Create the script**

```javascript
'use strict';

const LINEUPS_URL   = 'data/current/lineups.json';
const MIN_POSS_5    = 75;
const MIN_POSS_2    = 150;

let lineupData  = null;
let activeTab   = 'fiveman';
let activeSeason = null;
let activeTeam  = 'ALL';
let sortCol     = 'netrtg';
let sortAsc     = false;

document.addEventListener('DOMContentLoaded', async () => {
  try {
    lineupData = await fetchJSON(LINEUPS_URL);
  } catch (e) {
    document.getElementById('lineups-table-container').innerHTML =
      '<p style="color:var(--text-muted);padding:40px;text-align:center">Could not load lineup data.</p>';
    return;
  }

  activeSeason = Math.max(...lineupData.seasons);
  buildSeasonSelector();
  buildTeamFilter();
  bindTabButtons();
  renderTable();
});

function buildSeasonSelector() {
  const sel = document.getElementById('season-select');
  lineupData.seasons.slice().reverse().forEach(s => {
    const opt = document.createElement('option');
    opt.value = s;
    opt.textContent = `${s}-${String(s + 1).slice(-2)}`;
    if (s === activeSeason) opt.selected = true;
    sel.appendChild(opt);
  });
  sel.addEventListener('change', () => {
    activeSeason = parseInt(sel.value, 10);
    activeTeam = 'ALL';
    buildTeamFilter();
    renderTable();
  });
}

function buildTeamFilter() {
  const sel = document.getElementById('team-select');
  sel.innerHTML = '<option value="ALL">All Teams</option>';
  const rows = lineupData[activeTab].filter(r => r.season === activeSeason);
  const teams = [...new Set(rows.map(r => r.team))].sort();
  teams.forEach(t => {
    const opt = document.createElement('option');
    opt.value = t;
    opt.textContent = (typeof TEAM_NAMES !== 'undefined' && TEAM_NAMES[t]) || t;
    if (t === activeTeam) opt.selected = true;
    sel.appendChild(opt);
  });
  sel.addEventListener('change', () => {
    activeTeam = sel.value;
    renderTable();
  });
}

function bindTabButtons() {
  document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      activeTab = btn.dataset.tab;
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      activeTeam = 'ALL';
      document.getElementById('team-select').value = 'ALL';
      buildTeamFilter();
      renderTable();
    });
  });
}

function renderTable() {
  let rows = lineupData[activeTab]
    .filter(r => r.season === activeSeason)
    .filter(r => activeTeam === 'ALL' || r.team === activeTeam);

  rows.sort((a, b) => {
    const av = a[sortCol], bv = b[sortCol];
    if (typeof av === 'string') return sortAsc ? av.localeCompare(bv) : bv.localeCompare(av);
    return sortAsc ? av - bv : bv - av;
  });

  const minPoss = activeTab === 'fiveman' ? MIN_POSS_5 : MIN_POSS_2;
  const label   = activeTab === 'fiveman' ? 'lineups' : 'pairs';
  const container = document.getElementById('lineups-table-container');

  if (rows.length === 0) {
    container.innerHTML = `<p style="color:var(--text-muted);padding:40px;text-align:center">No ${label} meeting the minimum ${minPoss} possessions threshold.</p>`;
    document.getElementById('lineups-count').textContent = '';
    return;
  }

  const cols = [
    { key: 'players', label: 'Players',  align: 'left'  },
    { key: 'team',    label: 'Team',     align: 'left'  },
    { key: 'gp',      label: 'GP',       align: 'right' },
    { key: 'poss',    label: 'Poss',     align: 'right' },
    { key: 'ortg',    label: 'ORtg',     align: 'right' },
    { key: 'drtg',    label: 'DRtg',     align: 'right' },
    { key: 'netrtg',  label: 'Net',      align: 'right' },
  ];

  const thead = cols.map(c => {
    const arrow = c.key === sortCol ? (sortAsc ? ' ↑' : ' ↓') : '';
    return `<th class="sortable${c.align === 'right' ? ' text-right' : ''}" data-col="${c.key}">${c.label}${arrow}</th>`;
  }).join('');

  const tbody = rows.map(r => {
    const net      = r.netrtg;
    const netColor = net > 0 ? 'var(--accent-green)' : net < 0 ? 'var(--accent-red)' : 'var(--text-muted)';
    const netStr   = (net > 0 ? '+' : '') + net.toFixed(1);
    const players  = Array.isArray(r.players) ? r.players.join(', ') : r.players;
    return `<tr>
      <td class="text-left players-cell">${players}</td>
      <td class="text-left">${r.team}</td>
      <td class="text-right">${r.gp}</td>
      <td class="text-right">${r.poss}</td>
      <td class="text-right">${r.ortg.toFixed(1)}</td>
      <td class="text-right">${r.drtg.toFixed(1)}</td>
      <td class="text-right" style="color:${netColor};font-weight:700">${netStr}</td>
    </tr>`;
  }).join('');

  container.innerHTML = `
    <table class="lineups-table">
      <thead><tr>${thead}</tr></thead>
      <tbody>${tbody}</tbody>
    </table>`;

  container.querySelectorAll('th.sortable').forEach(th => {
    th.style.cursor = 'pointer';
    th.addEventListener('click', () => {
      if (sortCol === th.dataset.col) {
        sortAsc = !sortAsc;
      } else {
        sortCol = th.dataset.col;
        sortAsc = false;
      }
      renderTable();
    });
  });

  document.getElementById('lineups-count').textContent =
    `Showing ${rows.length} ${label} (min. ${minPoss} possessions)`;
}
```

- [ ] **Step 2: Commit**

```
git add docs/lineups.js
git commit -m "feat: add lineups.js — season/team filter, sortable table, 5-man and pairs tabs"
```

---

### Task 7: Update nav on all existing pages

**Files:**
- Modify: `docs/index.html`, `docs/team.html`, `docs/players.html`, `docs/h2h.html`, `docs/recap.html`, `docs/shots.html`, `docs/playoffs.html`, `docs/mvp.html`, `docs/series.html`, `docs/network.html`, `docs/replay.html`, `docs/game-control.html`, `docs/player.html`, `docs/gci-history.html`, `docs/compare.html`, `docs/records.html`, `docs/about.html`, `docs/title-race.html`

- [ ] **Step 1: Add the Lineups nav link after Title Race in all existing pages**

Each page has this pattern in its More dropdown:
```html
<a href="title-race.html" class="nav-link">Title Race</a>
```

Add `<a href="lineups.html" class="nav-link">Lineups</a>` immediately after it. Run a PowerShell replacement across all HTML files:

```powershell
Get-ChildItem "docs\*.html" | Where-Object { $_.Name -ne "lineups.html" } | ForEach-Object {
    $content = Get-Content $_.FullName -Raw
    $updated = $content -replace '(<a href="title-race\.html" class="nav-link">Title Race</a>)', '$1
        <a href="lineups.html" class="nav-link">Lineups</a>'
    if ($content -ne $updated) {
        Set-Content $_.FullName $updated -NoNewline
        Write-Host "Updated: $($_.Name)"
    }
}
```

- [ ] **Step 2: Verify the replacement worked on a sample page**

```powershell
Select-String -Path "docs\index.html" -Pattern "lineups.html"
```

Expected: one match showing the new nav link.

- [ ] **Step 3: Verify no page was accidentally broken (check all have the link)**

```powershell
$missing = Get-ChildItem "docs\*.html" | Where-Object {
    -not (Select-String -Path $_.FullName -Pattern 'href="lineups\.html"' -Quiet)
}
if ($missing) { Write-Host "Missing lineups nav in: $($missing.Name -join ', ')" }
else { Write-Host "OK: all pages have lineups nav link" }
```

Expected: `OK: all pages have lineups nav link`

- [ ] **Step 4: Commit**

```
git add docs/*.html
git commit -m "feat: add Lineups to More nav dropdown across all pages"
```

---

### Task 8: Update `docs/about.html`

**Files:**
- Modify: `docs/about.html`

- [ ] **Step 1: Add a Lineup Net Ratings section**

Find the last `.about-section` block in `about.html` (before the closing `</main>` or similar). Add the following section immediately after it:

```html
<div class="about-section">
  <h3>📋 Lineup Net Ratings</h3>
  <p>
    <span class="metric-name">Lineup Net Ratings</span> measures the combined impact of 5-man
    units and 2-man pairs on the scoreboard, expressed as points scored or allowed per 100
    possessions while that group was on the floor together.
  </p>
  <ul>
    <li><span class="metric-name">ORtg</span> — Points scored per 100 possessions when the unit was on the floor.</li>
    <li><span class="metric-name">DRtg</span> — Points allowed per 100 possessions. Lower is better.</li>
    <li><span class="metric-name">Net Rtg</span> — ORtg minus DRtg. Positive means the unit outscored opponents.</li>
    <li><span class="metric-name">Poss</span> — Estimated possessions, using the standard formula: FGA + 0.44 × FTA + TO − OREB.</li>
    <li>Minimum threshold: 75 possessions for 5-man lineups, 150 for pairs. Units below this are hidden to reduce small-sample noise.</li>
    <li>Unlike RAPM, lineup ratings are <em>raw</em> — they do not adjust for the quality of opponents faced. A great lineup on a weak schedule will look better than it truly is.</li>
  </ul>
</div>
```

- [ ] **Step 2: Commit**

```
git add docs/about.html
git commit -m "docs: add Lineup Net Ratings section to about.html"
```

---

## Self-Review

**Spec coverage check:**

| Spec requirement | Covered by |
|---|---|
| Standalone Lineups page | Task 5, 6 |
| Multiple seasons | Task 3 (scans all pbp_lineups_*.csv) |
| 5-man lineups | Task 3, 6 |
| 2-man pairs | Task 3, 6 |
| Fixed thresholds (75 / 150 poss) | Task 3 constants, Task 6 MIN_POSS_* |
| Dedicated lineups.json | Task 3 OUT_FILE |
| Season selector | Task 6 buildSeasonSelector() |
| Tab toggle 5-man/pairs | Task 5 HTML, Task 6 bindTabButtons() |
| Team filter | Task 6 buildTeamFilter() |
| Sortable table | Task 6 renderTable() + sort listeners |
| Net Rtg colour coding | Task 6 netColor logic |
| Net Rtg default sort descending | Task 6 sortCol='netrtg', sortAsc=false |
| Row count footer | Task 6 lineups-count element |
| Nav — More dropdown | Task 5 (lineups.html nav), Task 7 (all pages) |
| Pipeline integration | Task 4 |
| lineup_utils.py refactor | Task 1, 2 |
| about.html update | Task 8 |

**Placeholder scan:** No TBDs, TODOs, or "implement later" found.

**Type consistency:**
- `activeTab` values `'fiveman'` and `'pairs'` match the keys in `lineupData` JSON.
- `sortCol` default `'netrtg'` matches the field name in all row objects.
- `lineupData[activeTab]` indexing matches JSON structure `{ fiveman: [...], pairs: [...] }`.
- `extract_stints` import in `calculate_lineups.py` matches the function name exported from `lineup_utils.py`.
- `FGA_TYPES`, `TO_TYPES`, `FTA_TYPES`, `OREB_TYPES` imported in `calculate_rapm.py` match names exported from `lineup_utils.py`.
