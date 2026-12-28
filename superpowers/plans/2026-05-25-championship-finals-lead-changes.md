# Championship Finals Lead Changes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a "Championship Finals — All-Time Ranking" section to `playoffs.html` that lists all 19 Euroleague championship finals sorted by lead changes, with times tied, biggest comeback, and replay links.

**Architecture:** A new top-level function `compute_championship_finals_history()` in `export_dashboard_data.py` reads WP replay JSONs from `docs/data/{season}/` (max gamecode = championship final), computes lead changes / times tied / max deficit from the `timeline` `a`/`b` score fields, and writes results to `dashboard.json` under `championship_finals_history`. The JS reads this on load and renders a ranked card list.

**Tech Stack:** Python 3, `os`/`json` stdlib only (no new dependencies). Vanilla JS, inline CSS matching existing `playoffs.html` patterns.

---

## File Map

| File | Change |
|------|--------|
| `export_dashboard_data.py` | Add `compute_championship_finals_history()` above `main()`; add key to `output` dict at line ~3291 |
| `docs/playoffs.html` | Add section div after the `playoff-players-section` div (~line 915) |
| `docs/playoffs.js` | Add `renderChampionshipFinals(data)` function; call it from `init()` |
| `docs/data/current/dashboard.json` | Generated — gets new `championship_finals_history` key |

---

## Task 1: Add `compute_championship_finals_history()` to export_dashboard_data.py

**Files:**
- Modify: `export_dashboard_data.py` (above `main()`, around line 1489)

### Algorithm

For each season 2007–2025:
1. Scan `docs/data/{season}/` for `*.json` files whose names are digits.
2. The championship final = the file with the **highest integer gamecode**.
3. Load that file: `{ta, tb, timeline: [{a, b, ...}]}`.
4. Walk the timeline building a running score. Compute:
   - **lead_changes**: count sign flips of `(a - b)`, excluding transitions that pass through 0 (ties don't count as a change — only direct flips do).
   - **times_tied**: count moments where `a == b`, excluding the 0-0 game start.
   - **max_deficit_overcome**: for the winner, the maximum of `(opponent_score - winner_score)` at any scoring play (0 if they were never behind).
5. Look up team names via `TEAM_NAMES` dict (already in the file).
6. Set `has_replay: True` (all seasons have WP replay data).

- [ ] **Step 1: Add the function**

In `export_dashboard_data.py`, insert the following function **directly above** the `def main():` line (line 1489):

```python
def compute_championship_finals_history():
    """
    For each season 2007-2025, load the championship final WP replay JSON
    (highest gamecode in docs/data/{season}/), compute lead changes / times
    tied / max deficit, and return a list sorted by lead_changes descending.
    """
    results = []
    replay_base = os.path.join('docs', 'data')

    for season in range(2007, 2026):
        season_dir = os.path.join(replay_base, str(season))
        if not os.path.isdir(season_dir):
            continue

        # Championship final = highest gamecode in the season directory
        gc_files = [
            f for f in os.listdir(season_dir)
            if f.endswith('.json') and f[:-5].isdigit()
        ]
        if not gc_files:
            continue
        final_gc = max(int(f[:-5]) for f in gc_files)

        path = os.path.join(season_dir, f'{final_gc}.json')
        try:
            with open(path, 'r', encoding='utf-8') as fh:
                data = json.load(fh)
        except Exception as e:
            print(f'  [WARN] championship finals: could not load {path}: {e}')
            continue

        ta = data.get('ta', '')
        tb = data.get('tb', '')
        timeline = data.get('timeline', [])

        # Extract only scoring plays (entries that have 'a' and 'b')
        plays = [(p['a'], p['b']) for p in timeline if 'a' in p and 'b' in p]
        if not plays:
            continue

        final_a, final_b = plays[-1]
        winner = ta if final_a > final_b else tb

        # ── Lead changes & times tied ────────────────────────────────────
        lead_changes = 0
        times_tied = 0
        prev_sign = 0  # sign of (a - b) after last non-zero moment

        for a, b in plays:
            if a == b:
                if prev_sign != 0:
                    times_tied += 1
                # Don't update prev_sign — keep memory of who was last leading
            else:
                curr_sign = 1 if a > b else -1
                if prev_sign != 0 and curr_sign != prev_sign:
                    lead_changes += 1
                prev_sign = curr_sign

        # ── Max deficit overcome by winner ───────────────────────────────
        max_deficit = 0
        for a, b in plays:
            if winner == ta:
                deficit = b - a  # winner is ta; how far behind were they?
            else:
                deficit = a - b  # winner is tb
            if deficit > max_deficit:
                max_deficit = deficit

        results.append({
            'season': season,
            'gamecode': final_gc,
            'home': ta,
            'away': tb,
            'home_name': TEAM_NAMES.get(ta, ta),
            'away_name': TEAM_NAMES.get(tb, tb),
            'home_score': int(final_a),
            'away_score': int(final_b),
            'winner': winner,
            'lead_changes': lead_changes,
            'times_tied': times_tied,
            'max_deficit_overcome': max_deficit,
            'has_replay': True,
        })

    results.sort(key=lambda x: x['lead_changes'], reverse=True)
    print(f'  Championship finals history: {len(results)} seasons computed')
    return results
```

- [ ] **Step 2: Add the key to the `output` dict in `main()`**

In `export_dashboard_data.py`, find the `output = {` dict (around line 3270). Add `championship_finals_history` as the last entry before the closing `}`:

Find:
```python
        'playoff_player_stats': build_playoff_player_stats(),
    }
```

Replace with:
```python
        'playoff_player_stats': build_playoff_player_stats(),
        'championship_finals_history': compute_championship_finals_history(),
    }
```

- [ ] **Step 3: Validate output**

Run:
```
cd c:\Users\klalo\PycharmProjects\pythonProject
.venv\Scripts\python.exe -c "
from export_dashboard_data import compute_championship_finals_history
data = compute_championship_finals_history()
print(f'Seasons: {len(data)}')
for d in data[:5]:
    print(d)
"
```

Expected output: 19 seasons, top entries sorted by lead_changes descending. Spot-check that 2019 (BAS 73-72 BER) and 2011 (CSK 61-62 OLY) rank high. Example:
```
Seasons: 19
{'season': ..., 'lead_changes': 14, ...}
...
```

- [ ] **Step 4: Commit**

```bash
git add export_dashboard_data.py
git commit -m "feat: compute championship finals lead-changes history"
```

---

## Task 2: Regenerate dashboard.json

**Files:**
- Run: `export_dashboard_data.py`
- Output: `docs/data/current/dashboard.json` (gets new key)

- [ ] **Step 1: Run the export**

```
cd c:\Users\klalo\PycharmProjects\pythonProject
.venv\Scripts\python.exe export_dashboard_data.py
```

Expected: script completes with `dashboard.json written to docs/data/current/dashboard.json` and a line like `Championship finals history: 19 seasons computed`.

- [ ] **Step 2: Verify the key landed in dashboard.json**

```
cd c:\Users\klalo\PycharmProjects\pythonProject
.venv\Scripts\python.exe -c "
import json
with open('docs/data/current/dashboard.json', 'r', encoding='utf-8') as f:
    d = json.load(f)
hist = d.get('championship_finals_history', [])
print('Count:', len(hist))
print('Top 3:')
for e in hist[:3]:
    print(e)
"
```

Expected: 19 entries, sorted by `lead_changes` descending.

- [ ] **Step 3: Commit**

```bash
git add docs/data/current/dashboard.json
git commit -m "data: regenerate dashboard.json with championship_finals_history"
```

---

## Task 3: Add HTML section to playoffs.html

**Files:**
- Modify: `docs/playoffs.html` (after the `playoff-players-section` div, around line 915)

- [ ] **Step 1: Add the section markup**

In `docs/playoffs.html`, find the closing `</div>` of `playoff-players-section` (around line 915) and add this immediately after it, before `</main>`:

```html
        <div class="stat-card" id="championship-finals-section" style="margin-top:1rem;display:none">
            <h3>🏆 Championship Finals — All-Time Ranking</h3>
            <p style="font-size:0.78rem;color:var(--text-muted);margin-bottom:1rem">
                All 19 Euroleague championship finals ranked by lead changes — the most contested games at the top.
            </p>
            <div id="championship-finals-list"></div>
        </div>
```

- [ ] **Step 2: Add CSS for the cards**

In `docs/playoffs.html`, add the following inside the `<style>` block (before the closing `</style>` tag):

```css
        /* ── Championship Finals History ─────────────────────────── */
        .cf-card {
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 0.75rem 1rem;
            display: grid;
            grid-template-columns: 2.5rem 3.5rem 1fr auto;
            gap: 0.6rem;
            align-items: center;
            margin-bottom: 0.5rem;
            transition: background 0.12s ease;
        }

        .cf-card:hover { background: var(--bg-secondary); }

        .cf-rank {
            font-family: 'Outfit', sans-serif;
            font-size: 1rem;
            font-weight: 800;
            color: var(--text-muted);
            text-align: center;
        }

        .cf-season {
            font-family: 'Outfit', sans-serif;
            font-size: 0.9rem;
            font-weight: 700;
            color: var(--text-secondary);
            text-align: center;
        }

        .cf-matchup {
            display: flex;
            flex-direction: column;
            gap: 0.2rem;
        }

        .cf-teams {
            font-size: 0.88rem;
            font-weight: 600;
        }

        .cf-winner { font-weight: 800; }
        .cf-loser  { opacity: 0.45; }

        .cf-stats {
            display: flex;
            gap: 0.5rem;
            flex-wrap: wrap;
            font-size: 0.72rem;
        }

        .cf-pill {
            background: var(--bg-secondary);
            border: 1px solid var(--border);
            border-radius: 4px;
            padding: 0.15rem 0.45rem;
            font-weight: 600;
            white-space: nowrap;
        }

        .cf-pill-lead { color: var(--accent-blue, #60a5fa); }
        .cf-pill-tied { color: #a78bfa; }
        .cf-pill-comeback { color: #f59e0b; }
        .cf-pill-wire { color: var(--text-muted); }

        .cf-replay {
            font-size: 0.75rem;
            font-weight: 600;
            color: var(--text-muted);
            white-space: nowrap;
            text-decoration: none;
            padding: 0.25rem 0.5rem;
            border: 1px solid var(--border);
            border-radius: 6px;
            transition: var(--transition);
        }

        .cf-replay:hover {
            color: var(--text-primary);
            border-color: var(--border-hover);
        }

        @media (max-width: 600px) {
            .cf-card { grid-template-columns: 2rem 3rem 1fr; }
            .cf-replay { display: none; }
        }
```

- [ ] **Step 3: Commit**

```bash
git add docs/playoffs.html
git commit -m "feat: add championship finals section markup and styles"
```

---

## Task 4: Add renderChampionshipFinals() to playoffs.js

**Files:**
- Modify: `docs/playoffs.js` (add function before the boot comment at line ~1653; call from `init()`)

- [ ] **Step 1: Add the render function**

In `docs/playoffs.js`, find the `// ── Boot ──` comment (around line 1653) and insert the following **immediately before it**:

```javascript
// ── Championship Finals History ───────────────────────────────────────────
function renderChampionshipFinals(data) {
    const section = document.getElementById('championship-finals-section');
    const container = document.getElementById('championship-finals-list');
    if (!section || !container || !data || !data.length) return;

    section.style.display = '';

    let html = '';
    data.forEach((entry, i) => {
        const rank = i + 1;
        const winnerIsHome = entry.winner === entry.home;
        const winnerName = winnerIsHome ? entry.home_name : entry.away_name;
        const loserName  = winnerIsHome ? entry.away_name : entry.home_name;
        const winnerCode = entry.winner;
        const loserCode  = winnerIsHome ? entry.away : entry.home;
        const winScore   = winnerIsHome ? entry.home_score : entry.away_score;
        const loseScore  = winnerIsHome ? entry.away_score : entry.home_score;
        const winColor   = TEAM_COLORS[winnerCode] || '#555';
        const loseColor  = TEAM_COLORS[loserCode]  || '#555';

        const comebackPill = entry.max_deficit_overcome > 0
            ? `<span class="cf-pill cf-pill-comeback">Comeback: ${entry.max_deficit_overcome}pts</span>`
            : `<span class="cf-pill cf-pill-wire">Wire-to-wire</span>`;

        const replayLink = entry.has_replay
            ? `<a class="cf-replay" href="replay.html?season=${entry.season}&gamecode=${entry.gamecode}">▶ Replay</a>`
            : '';

        html += `<div class="cf-card">
            <div class="cf-rank">#${rank}</div>
            <div class="cf-season">${entry.season}</div>
            <div class="cf-matchup">
                <div class="cf-teams">
                    <span class="cf-winner" style="color:${winColor}">${winnerName}</span>
                    <span style="color:var(--text-muted);font-weight:400;margin:0 0.3rem">vs</span>
                    <span class="cf-loser" style="color:${loseColor}">${loserName}</span>
                    <span style="color:var(--text-muted);font-weight:400;margin-left:0.4rem">${winScore}–${loseScore}</span>
                </div>
                <div class="cf-stats">
                    <span class="cf-pill cf-pill-lead">${entry.lead_changes} lead changes</span>
                    <span class="cf-pill cf-pill-tied">${entry.times_tied} tied</span>
                    ${comebackPill}
                </div>
            </div>
            ${replayLink}
        </div>`;
    });

    container.innerHTML = html;
}
```

- [ ] **Step 2: Wire it into init()**

In `docs/playoffs.js`, find the `renderPlayoffPlayerStats(data.playoff_player_stats || []);` call inside `init()` (around line 224) and add the call immediately after it:

Find:
```javascript
        renderPlayoffPlayerStats(data.playoff_player_stats || []);
```

Replace with:
```javascript
        renderPlayoffPlayerStats(data.playoff_player_stats || []);
        renderChampionshipFinals(data.championship_finals_history || []);
```

- [ ] **Step 3: Commit**

```bash
git add docs/playoffs.js
git commit -m "feat: render championship finals lead-changes ranking on playoffs page"
```

---

## Task 5: Manual verification in browser

- [ ] **Step 1: Open playoffs.html in browser**

Open `docs/playoffs.html` via a local server or directly in Chrome. Scroll to the bottom.

Expected:
- "🏆 Championship Finals — All-Time Ranking" section is visible
- 19 cards rendered, sorted #1 first
- Each card shows: rank, year, winner (coloured, bold) vs loser (dimmed), score, lead changes pill, ties pill, comeback/wire-to-wire pill
- Replay links navigate to `replay.html?season=YYYY&gamecode=NNNN`

- [ ] **Step 2: Spot-check three known close finals**

These should rank high (many lead changes):
- **2019** BAS 73-72 BER — 1-point final, likely top-3
- **2011** CSK 61-62 OLY — 1-point final
- **2022** OLY 78-79 MAD — 1-point final

- [ ] **Step 3: Verify mobile layout**

Resize to <600px. Cards should collapse to 3-column grid and hide the replay link.

- [ ] **Step 4: Final commit if any visual fixes were needed**

```bash
git add docs/playoffs.html docs/playoffs.js
git commit -m "fix: championship finals card layout adjustments"
```
