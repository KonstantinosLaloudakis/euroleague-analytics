# Championship Chase Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `title-race.html` + `title-race.js` — a standalone page showing every team's championship probability through the 2024-25 playoff phase, with a hero stat strip, Plotly.js line chart, and a round-by-round odds table.

**Architecture:** Vanilla JS fetches `data/current/dashboard.json`, reads `championship_odds_history` (20 checkpoints), computes derived values (leader, biggest gainer, eliminated count), then renders three sections: hero cards, Plotly line chart, scrollable table. No backend changes.

**Tech Stack:** Plotly.js 2.27 (CDN), vanilla JS, HTML/CSS, `TEAM_COLORS`/`TEAM_NAMES` from `constants.js`

---

## Reference: Key Data Shape

```js
// dashboard.championship_odds_history — 20 checkpoints
// checkpoint[0]: { label: "Pre-Playoff", date: "...", odds: { OLY: 25.5, PAM: 17.3, ... } }
// checkpoint[19]: { label: "QF Day 15", date: "...", odds: { OLY: 30.4, MAD: 28.6, ..., ZAL: 0, HTA: 0 } }
// Teams at 0.0 in latest checkpoint are eliminated (currently: ZAL, HTA, MCO, BAR, RED)
```

## Reference: Nav More Dropdown (current state in all pages)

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

After this feature, "Title Race" is appended as the last link in the dropdown.

---

## Task 1: `title-race.html` — Page Shell and Styles

**Files:**
- Create: `docs/title-race.html`

- [ ] **Step 1: Create `docs/title-race.html`**

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="theme-color" content="#0f1117">
  <title>Championship Chase — Euroleague Analytics</title>
  <meta name="description" content="Track how every team's Euroleague title probability evolved through the 2024-25 playoffs — round by round.">
  <meta property="og:title" content="Championship Chase — Euroleague Analytics">
  <meta property="og:description" content="Title probability for every contender through the 2024-25 Euroleague playoffs, round by round.">
  <meta property="og:image" content="og-image.png">
  <meta property="og:type" content="website">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&family=Outfit:wght@700;800&display=swap" rel="stylesheet">
  <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
  <link rel="stylesheet" href="style.css">
  <style>
    .chase-page { max-width: 1100px; margin: 0 auto; padding: 20px 16px; }

    /* ── Page header ──────────────────────────────────────── */
    .chase-header { margin-bottom: 20px; }
    .chase-title {
      font-family: 'Outfit', sans-serif;
      font-size: 28px;
      font-weight: 800;
      color: var(--text-primary);
      margin-bottom: 4px;
    }
    .chase-subtitle { font-size: 13px; color: var(--text-muted); }

    /* ── Hero strip ───────────────────────────────────────── */
    .chase-hero {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 12px;
      margin-bottom: 20px;
    }
    .chase-hero-card {
      background: var(--bg-secondary);
      border: 1px solid var(--border);
      border-left: 4px solid var(--card-accent, var(--accent-blue));
      border-radius: var(--radius);
      padding: 14px 16px;
    }
    .chase-hero-label {
      font-size: 10px;
      font-weight: 600;
      color: var(--text-muted);
      text-transform: uppercase;
      letter-spacing: .06em;
      margin-bottom: 4px;
    }
    .chase-hero-value {
      font-family: 'Outfit', sans-serif;
      font-size: 22px;
      font-weight: 800;
      line-height: 1.1;
    }
    .chase-hero-sub { font-size: 12px; color: var(--text-muted); margin-top: 2px; }

    /* ── Chart card ───────────────────────────────────────── */
    .chase-chart-card {
      background: var(--bg-secondary);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 16px;
      margin-bottom: 16px;
    }
    .chase-card-title {
      font-size: 13px;
      font-weight: 600;
      color: var(--text-primary);
      margin-bottom: 4px;
    }
    .chase-card-hint { font-size: 11px; color: var(--text-muted); margin-bottom: 12px; }
    #chase-chart { width: 100%; height: 380px; }

    /* ── Table card ───────────────────────────────────────── */
    .chase-table-card {
      background: var(--bg-secondary);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 16px;
      overflow-x: auto;
    }
    .chase-table {
      width: 100%;
      border-collapse: collapse;
      font-size: 12px;
      white-space: nowrap;
    }
    .chase-table thead th {
      padding: 7px 10px;
      text-align: right;
      font-size: 10px;
      font-weight: 600;
      color: var(--text-muted);
      text-transform: uppercase;
      letter-spacing: .05em;
      background: var(--bg-primary);
      position: sticky;
      top: 0;
    }
    .chase-table thead th:first-child { text-align: left; }
    .chase-table tbody tr { border-bottom: 1px solid #0f1929; }
    .chase-table tbody tr:hover { background: #1a2744; }
    .chase-table td { padding: 7px 10px; text-align: right; color: var(--text-secondary); }
    .chase-table td:first-child { text-align: left; font-weight: 700; }
    .chase-table tr.eliminated td { color: var(--text-muted); font-weight: 400; }
    .chase-table tr.eliminated td:first-child { font-weight: 400; }
    .delta-pos { color: var(--accent-green); font-weight: 700; }
    .delta-neg { color: var(--accent-red); font-weight: 700; }
    .delta-zero { color: var(--text-muted); }

    /* ── Responsive ───────────────────────────────────────── */
    @media (max-width: 767px) {
      .chase-hero { grid-template-columns: 1fr; }
      .chase-title { font-size: 22px; }
      #chase-chart { height: 300px; }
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
        <a href="title-race.html" class="nav-link active">Title Race</a>
      </div>
    </div>
    <a href="about.html" class="nav-link">About</a>
  </nav>

  <main class="chase-page">
    <div class="chase-header">
      <h1 class="chase-title">🏆 2024-25 Championship Chase</h1>
      <p class="chase-subtitle">Title probability for every contender through the playoffs · updated each round</p>
    </div>

    <div id="chase-hero" class="chase-hero"></div>

    <div class="chase-chart-card">
      <div class="chase-card-title">Title Probability Over the Season</div>
      <div class="chase-card-hint">Click legend to show/hide teams · hover for exact values</div>
      <div id="chase-chart"></div>
    </div>

    <div class="chase-table-card">
      <div class="chase-card-title" style="margin-bottom:12px">Round-by-Round Odds</div>
      <div id="chase-table"></div>
    </div>
  </main>

  <script src="constants.js"></script>
  <script src="title-race.js"></script>
  <!-- Cloudflare Web Analytics -->
  <script defer src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{"token": "5f641b8c23db459fa52246a9414adfb3"}'></script>
  <!-- End Cloudflare Web Analytics -->
</body>
</html>
```

- [ ] **Step 2: Commit**

```bash
git add docs/title-race.html
git commit -m "feat: add title-race.html page shell"
```

---

## Task 2: `title-race.js` — Data Loading, Derived Values, and Hero Strip

**Files:**
- Create: `docs/title-race.js`

- [ ] **Step 1: Create `docs/title-race.js`**

```js
'use strict';

const DASHBOARD_URL = 'data/current/dashboard.json';

function teamColor(code) {
  return (typeof TEAM_COLORS !== 'undefined' && TEAM_COLORS[code]) || '#6b7280';
}

function teamName(code) {
  return (typeof TEAM_NAMES !== 'undefined' && TEAM_NAMES[code]) || code;
}

function renderHero(checkpoints) {
  const latest     = checkpoints[checkpoints.length - 1];
  const prePlayoff = checkpoints[0];

  // Current leader (highest current odds)
  const [leaderCode, leaderPct] = Object.entries(latest.odds)
    .sort((a, b) => b[1] - a[1])[0];

  // Biggest gainer among alive teams
  const [gainerCode, gainerDelta] = Object.entries(latest.odds)
    .filter(([, v]) => v > 0)
    .map(([t, v]) => [t, v - (prePlayoff.odds[t] || 0)])
    .sort((a, b) => b[1] - a[1])[0];

  // Eliminated count
  const eliminatedCount = Object.values(latest.odds).filter(v => v === 0).length;

  const leaderColor  = teamColor(leaderCode);
  const gainerColor  = '#22c55e';
  const elimColor    = '#f59e0b';

  document.getElementById('chase-hero').innerHTML = `
    <div class="chase-hero-card" style="--card-accent:${leaderColor}">
      <div class="chase-hero-label">Current Leader</div>
      <div class="chase-hero-value" style="color:${leaderColor}">${leaderCode}</div>
      <div class="chase-hero-sub">${teamName(leaderCode)} · <strong style="color:var(--text-primary)">${leaderPct.toFixed(1)}%</strong></div>
    </div>
    <div class="chase-hero-card" style="--card-accent:${gainerColor}">
      <div class="chase-hero-label">Biggest Gainer</div>
      <div class="chase-hero-value" style="color:${gainerColor}">${gainerCode}</div>
      <div class="chase-hero-sub">${teamName(gainerCode)} · <strong style="color:${gainerColor}">+${gainerDelta.toFixed(1)}pp</strong> since pre-playoff</div>
    </div>
    <div class="chase-hero-card" style="--card-accent:${elimColor}">
      <div class="chase-hero-label">Eliminated</div>
      <div class="chase-hero-value" style="color:${elimColor}">${eliminatedCount}</div>
      <div class="chase-hero-sub">teams at 0% title odds</div>
    </div>
  `;
}

document.addEventListener('DOMContentLoaded', async () => {
  let dashboard;
  try {
    dashboard = await fetch(DASHBOARD_URL).then(r => r.json());
  } catch {
    document.getElementById('chase-hero').innerHTML =
      '<p style="color:var(--text-muted);padding:40px;text-align:center">Could not load data.</p>';
    return;
  }

  const checkpoints = dashboard.championship_odds_history || [];
  if (checkpoints.length === 0) {
    document.getElementById('chase-hero').innerHTML =
      '<p style="color:var(--text-muted);padding:40px;text-align:center">No championship odds data available.</p>';
    return;
  }

  renderHero(checkpoints);
  renderChart(checkpoints);
  renderTable(checkpoints);
});
```

- [ ] **Step 2: Verify hero strip renders in browser**

Open `docs/title-race.html` (via local server or directly). Expected: three hero cards visible — Current Leader (red for OLY), Biggest Gainer (green), Eliminated count (amber). No console errors. Chart and table divs are empty (those functions not yet defined).

- [ ] **Step 3: Commit**

```bash
git add docs/title-race.js
git commit -m "feat: add title-race.js data loading and hero strip"
```

---

## Task 3: Plotly Line Chart

**Files:**
- Modify: `docs/title-race.js` (append `renderChart`)

- [ ] **Step 1: Append `renderChart` to `docs/title-race.js`**

```js
function renderChart(checkpoints) {
  const labels     = checkpoints.map(c => c.label);
  const latest     = checkpoints[checkpoints.length - 1];

  // All teams present in the data, sorted by current odds desc
  const allTeams = Object.entries(latest.odds)
    .sort((a, b) => b[1] - a[1])
    .map(([code]) => code);

  // Build one trace per team
  const traces = allTeams.map(code => {
    const isEliminated = latest.odds[code] === 0;
    const color        = teamColor(code);
    const yValues      = checkpoints.map(c => c.odds[code] ?? 0);

    return {
      x: labels,
      y: yValues,
      name: teamName(code),
      type: 'scatter',
      mode: 'lines+markers',
      line:   { color, width: isEliminated ? 1.5 : 2.5, dash: isEliminated ? 'dash' : 'solid' },
      marker: { color, size: isEliminated ? 3 : 5 },
      opacity: isEliminated ? 0.4 : 1.0,
      hovertemplate: `<b>${teamName(code)}</b><br>%{y:.1f}%<extra></extra>`,
    };
  });

  // Find first QF checkpoint label for annotation
  const firstQF = checkpoints.find(c => c.label.startsWith('QF'));
  const qfLabel = firstQF ? firstQF.label : null;

  const layout = {
    paper_bgcolor: 'transparent',
    plot_bgcolor:  'transparent',
    font:  { color: '#9ca3af', family: 'Inter, sans-serif', size: 11 },
    xaxis: {
      ticktext:   labels,
      tickvals:   labels,
      gridcolor:  '#2d2e3a',
      tickangle:  -40,
      automargin: true,
    },
    yaxis: {
      title:       { text: 'Title Probability (%)', font: { size: 11 } },
      gridcolor:   '#2d2e3a',
      ticksuffix:  '%',
      rangemode:   'tozero',
      automargin:  true,
    },
    legend: {
      bgcolor:     'rgba(26,27,35,0.85)',
      bordercolor: '#2d2e3a',
      borderwidth: 1,
      font:        { size: 11 },
    },
    margin: { t: 16, r: 16, b: 80, l: 60 },
    shapes: qfLabel ? [{
      type: 'line',
      xref: 'x', yref: 'paper',
      x0: qfLabel, x1: qfLabel,
      y0: 0, y1: 1,
      line: { color: '#f59e0b', width: 1.5, dash: 'dot' },
    }] : [],
    annotations: qfLabel ? [{
      xref: 'x', yref: 'paper',
      x: qfLabel, y: 0.98,
      text: 'Quarters begin',
      showarrow: false,
      font: { color: '#f59e0b', size: 10 },
      xanchor: 'left',
      yanchor: 'top',
    }] : [],
  };

  Plotly.newPlot('chase-chart', traces, layout, { displayModeBar: false, responsive: true });
}
```

- [ ] **Step 2: Verify chart renders in browser**

Reload `title-race.html`. Expected:
- Line chart appears with one colored line per team (10 total)
- Eliminated teams (ZAL, HTA, MCO, BAR, RED) are dashed and faint
- Alive teams (OLY, MAD, ULK, PAM, PAN) are solid and bright
- A dotted amber vertical line marks "QF Day 3" with label "Quarters begin"
- Hovering a line shows the team name + exact % tooltip
- Clicking a team in the legend hides/shows that line

- [ ] **Step 3: Commit**

```bash
git add docs/title-race.js
git commit -m "feat: add Plotly championship chase line chart"
```

---

## Task 4: Round-by-Round Odds Table

**Files:**
- Modify: `docs/title-race.js` (append `renderTable`)

- [ ] **Step 1: Append `renderTable` to `docs/title-race.js`**

```js
function renderTable(checkpoints) {
  const latest     = checkpoints[checkpoints.length - 1];
  const prePlayoff = checkpoints[0];
  const labels     = checkpoints.map(c => c.label);

  // All teams sorted by current odds desc
  const allTeams = Object.entries(latest.odds)
    .sort((a, b) => b[1] - a[1])
    .map(([code]) => code);

  // Header row
  const headerCells = labels.map(l =>
    `<th title="${l}">${l.length > 10 ? l.slice(0, 9) + '…' : l}</th>`
  ).join('');

  // Data rows
  const rows = allTeams.map(code => {
    const isEliminated = latest.odds[code] === 0;
    const delta        = (latest.odds[code] ?? 0) - (prePlayoff.odds[code] || 0);
    const deltaClass   = delta > 0.05 ? 'delta-pos' : delta < -0.05 ? 'delta-neg' : 'delta-zero';
    const deltaStr     = delta > 0.05 ? `+${delta.toFixed(1)}pp` : delta < -0.05 ? `${delta.toFixed(1)}pp` : '—';
    const color        = teamColor(code);

    const cells = checkpoints.map(c => {
      const v = c.odds[code] ?? 0;
      return `<td>${v === 0 ? '—' : v.toFixed(1) + '%'}</td>`;
    }).join('');

    return `
      <tr class="${isEliminated ? 'eliminated' : ''}">
        <td style="color:${isEliminated ? 'var(--text-muted)' : color}">${code}</td>
        ${cells}
        <td class="${deltaClass}">${deltaStr}</td>
      </tr>`;
  }).join('');

  document.getElementById('chase-table').innerHTML = `
    <table class="chase-table">
      <thead>
        <tr>
          <th>Team</th>
          ${headerCells}
          <th>Δ</th>
        </tr>
      </thead>
      <tbody>${rows}</tbody>
    </table>`;
}
```

- [ ] **Step 2: Verify table renders in browser**

Reload `title-race.html`. Expected:
- Table shows 10 rows, one per team, sorted by current odds (OLY first, eliminated teams last)
- Eliminated team rows are visually muted
- Δ column: green `+Xpp` for risers (MAD +12.6), red `−Xpp` for fallers (HTA −9.8)
- Column headers are truncated checkpoint labels; the table scrolls horizontally

- [ ] **Step 3: Commit**

```bash
git add docs/title-race.js
git commit -m "feat: add round-by-round odds table to championship chase"
```

---

## Task 5: Add Title Race to "More ▾" Dropdown on All 17 Pages

**Files:**
- Modify: all 17 HTML pages in `docs/` (all except `title-race.html`)

The change is identical on all 17 non-active pages: append `<a href="title-race.html" class="nav-link">Title Race</a>` as the last link inside `.nav-more-dropdown`, immediately before its closing `</div>`.

**Important:** Two pages use 4-space indentation (`compare.html`, `records.html`). All others use 8-space. Also, `gci-history.html` has `active` on its own GCI History link, so it needs its own step.

- [ ] **Step 1: Update 14 pages with 8-space indentation (GCI History not active)**

In each of these files: `docs/index.html`, `docs/team.html`, `docs/players.html`, `docs/player.html`, `docs/h2h.html`, `docs/recap.html`, `docs/shots.html`, `docs/playoffs.html`, `docs/mvp.html`, `docs/about.html`, `docs/series.html`, `docs/network.html`, `docs/replay.html`, `docs/game-control.html`

Find (old):
```html
                <a href="gci-history.html" class="nav-link">GCI History</a>
            </div>
```

Replace with (new):
```html
                <a href="gci-history.html" class="nav-link">GCI History</a>
                <a href="title-race.html" class="nav-link">Title Race</a>
            </div>
```

- [ ] **Step 2: Update `docs/gci-history.html` (GCI History link is active)**

Find (old):
```html
                <a href="gci-history.html" class="nav-link active">GCI History</a>
            </div>
```

Replace with (new):
```html
                <a href="gci-history.html" class="nav-link active">GCI History</a>
                <a href="title-race.html" class="nav-link">Title Race</a>
            </div>
```

- [ ] **Step 2: Update `docs/compare.html` (4-space indentation)**

Find (old):
```html
            <a href="gci-history.html" class="nav-link">GCI History</a>
        </div>
```

Replace with (new):
```html
            <a href="gci-history.html" class="nav-link">GCI History</a>
            <a href="title-race.html" class="nav-link">Title Race</a>
        </div>
```

- [ ] **Step 3: Update `docs/records.html` (4-space indentation)**

Find (old):
```html
            <a href="gci-history.html" class="nav-link">GCI History</a>
        </div>
```

Replace with (new):
```html
            <a href="gci-history.html" class="nav-link">GCI History</a>
            <a href="title-race.html" class="nav-link">Title Race</a>
        </div>
```

- [ ] **Step 5: Commit**

```bash
git add docs/index.html docs/team.html docs/players.html docs/player.html \
        docs/compare.html docs/h2h.html docs/recap.html docs/shots.html \
        docs/playoffs.html docs/mvp.html docs/about.html docs/series.html \
        docs/network.html docs/replay.html docs/records.html \
        docs/game-control.html docs/gci-history.html
git commit -m "feat: add Title Race link to More dropdown on all pages"
```

---

## Task 6: Update `about.html`

**Files:**
- Modify: `docs/about.html`

- [ ] **Step 1: Find the Dashboard Pages section in `about.html` and add an entry for Title Race**

Find the existing `<li>` for Player Comparison (added in a prior session) and add alongside it:

```html
<li><strong>Championship Chase</strong> — Tracks how every team's title probability evolved through the 2024-25 playoff phase, round by round. Line chart, hero stat strip, and a scrollable odds table.</li>
```

- [ ] **Step 2: Commit**

```bash
git add docs/about.html
git commit -m "docs: add Championship Chase entry to about.html"
```
