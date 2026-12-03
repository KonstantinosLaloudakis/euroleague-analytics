# Player Comparison Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `compare.html` + `compare.js` — a standalone page where users search two players and compare career averages (Tale of the Tape bars) plus per-season stat tables, with a shareable `?a=<code>&b=<code>` URL.

**Architecture:** Single-page vanilla JS; fetches `data/current/player_career_stats.json` once, builds an in-memory `{code → player}` lookup, and re-renders reactively on player selection. ToT bar CSS is copied from `series.html`. No backend changes. The `DOMContentLoaded` wiring is added last (Task 6) once all render functions exist.

**Tech Stack:** Vanilla JS, HTML/CSS (Inter + Outfit fonts, style.css, constants.js for TEAM_COLORS/TEAM_NAMES)

---

## Reference: Key Existing Patterns

**`player_career_stats.json` structure:**
```json
{
  "index": [{ "code": "018860", "name": "LARKIN, SHANE", "current_team": "IST", "seasons": 7 }],
  "players": {
    "018860": {
      "name": "LARKIN, SHANE",
      "image": "https://...",
      "position": "G",
      "nationality": "USA",
      "seasons": [
        { "season": "2024-25", "season_code": "E2025", "team_code": "IST", "team_name": "Anadolu Efes",
          "gp": 28, "ppg": 15.2, "rpg": 2.8, "apg": 6.1, "spg": 1.2, "bpg": 0.1,
          "tpg": 2.3, "pir": 14.5, "fg2_pct": 52.1, "fg3_pct": 37.4, "ft_pct": 85.2 }
      ],
      "career": { "gp": 180, "ppg": 14.8, "rpg": 2.5, "apg": 5.9, "spg": 1.1, "bpg": 0.1,
                  "tpg": 2.1, "pir": 13.2, "fg2_pct": 51.0, "fg3_pct": 36.8, "ft_pct": 84.1 }
    }
  }
}
```

**`constants.js` globals available:** `TEAM_COLORS` (`{IST: '#E30613', ...}`), `TEAM_NAMES`

**ToT CSS classes (from `series.html`):**
- `.tot-rows` — flex column container
- `.tot-row-block` — wraps label + bar row
- `.tot-row-label` — centered uppercase metric label above bars
- `.tot-row` — `grid-template-columns: 70px 1fr 70px`
- `.tot-value.high` / `.tot-value.low` / `.tot-value.dim` — numeric values left/right
- `.tot-bar-wrap` — full-width track
- `.tot-bar-half.high` + `.tot-bar-half.low` / `.tot-bar-half.dim` — colored fill segments

**Nav order on all pages** (add "Compare" between Careers and Head-to-Head):
```
Season Hub | Team Deep-Dive | Player Stats | Careers | [Compare] | Head-to-Head | Game Recap | Shot Lab | Playmaking | Game Replay | All-Time Records | Playoffs | MVP Race | Game Control | GCI History | About
```

---

## Task 1: compare.html — Page Shell and Styles

**Files:**
- Create: `docs/compare.html`

- [ ] **Step 1: Create `docs/compare.html`**

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="theme-color" content="#0f1117">
  <title>Player Comparison — Euroleague Analytics</title>
  <meta name="description" content="Compare any two Euroleague players across their careers: scoring, rebounding, playmaking, efficiency.">
  <meta property="og:title" content="Player Comparison — Euroleague Analytics">
  <meta property="og:description" content="Side-by-side career comparison for any two players in 19 seasons of Euroleague history.">
  <meta property="og:image" content="og-image.png">
  <meta property="og:type" content="website">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&family=Outfit:wght@700;800&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="style.css">
  <style>
    .compare-page { max-width: 1100px; margin: 0 auto; padding: 20px 16px; }

    /* ── Search row ────────────────────────────────────────────── */
    .compare-search-row {
      display: grid;
      grid-template-columns: 1fr auto 1fr;
      gap: 12px;
      align-items: start;
      margin-bottom: 24px;
    }
    .search-slot { position: relative; }
    .search-slot label {
      display: block;
      font-size: 10px;
      font-weight: 600;
      color: var(--text-muted);
      text-transform: uppercase;
      letter-spacing: .06em;
      margin-bottom: 6px;
    }
    .search-slot input {
      width: 100%;
      padding: 10px 14px;
      background: var(--bg-secondary);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      color: var(--text-primary);
      font-family: 'Inter', sans-serif;
      font-size: 14px;
      box-sizing: border-box;
      outline: none;
      transition: border-color .15s;
    }
    .search-slot input:focus { border-color: var(--accent-blue); }
    .autocomplete-dropdown {
      position: absolute;
      top: 100%;
      left: 0;
      right: 0;
      background: var(--bg-secondary);
      border: 1px solid var(--border);
      border-top: none;
      border-radius: 0 0 var(--radius) var(--radius);
      max-height: 260px;
      overflow-y: auto;
      z-index: 100;
    }
    .autocomplete-item {
      padding: 9px 14px;
      cursor: pointer;
      font-size: 13px;
      color: var(--text-primary);
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
    }
    .autocomplete-item:hover, .autocomplete-item.active { background: #1a2744; }
    .autocomplete-item-meta { font-size: 11px; color: var(--text-muted); white-space: nowrap; }
    .swap-btn {
      margin-top: 24px;
      padding: 10px 14px;
      background: var(--bg-secondary);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      color: var(--text-muted);
      font-size: 16px;
      cursor: pointer;
      transition: color .15s, border-color .15s;
    }
    .swap-btn:hover { color: var(--text-primary); border-color: var(--accent-blue); }

    /* ── Hero cards ────────────────────────────────────────────── */
    .compare-heroes {
      display: grid;
      grid-template-columns: 1fr auto 1fr;
      gap: 16px;
      align-items: center;
      margin-bottom: 24px;
    }
    .compare-hero-card {
      background: var(--bg-secondary);
      border: 1px solid var(--border);
      border-left: 4px solid var(--team-color, var(--accent-blue));
      border-radius: var(--radius);
      padding: 18px 20px;
      display: flex;
      align-items: center;
      gap: 16px;
    }
    .compare-avatar {
      width: 72px;
      height: 72px;
      border-radius: 50%;
      background: var(--team-color, #1d4ed8);
      border: 2px solid var(--team-color, #2563eb);
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 22px;
      font-weight: 800;
      color: #fff;
      flex-shrink: 0;
      object-fit: cover;
    }
    .compare-hero-name {
      font-family: 'Outfit', sans-serif;
      font-size: 17px;
      font-weight: 700;
      color: var(--text-primary);
      margin-bottom: 3px;
    }
    .compare-hero-meta { font-size: 11px; color: var(--text-muted); margin-bottom: 6px; }
    .compare-hero-tags { display: flex; gap: 6px; flex-wrap: wrap; }
    .tag { padding: 2px 10px; border-radius: 999px; font-size: 11px; font-weight: 500; }
    .tag-team { background: #1e3a8a; color: #93c5fd; }
    .tag-span { background: var(--bg-secondary); color: var(--text-muted); border: 1px solid var(--border); }
    .compare-vs {
      font-family: 'Outfit', sans-serif;
      font-size: 22px;
      font-weight: 800;
      color: var(--text-muted);
      text-align: center;
      user-select: none;
    }
    .compare-hero-prompt {
      text-align: center;
      color: var(--text-muted);
      font-size: 13px;
      padding: 24px;
    }

    /* ── Tale of the Tape ──────────────────────────────────────── */
    .tot-rows { display: flex; flex-direction: column; gap: 0.45rem; margin-top: 1rem; }
    .tot-row-block {}
    .tot-row {
      display: grid;
      grid-template-columns: 70px 1fr 70px;
      align-items: center;
      gap: 0.6rem;
    }
    .tot-row-label {
      text-align: center;
      font-family: 'Outfit', sans-serif;
      font-size: 0.7rem;
      font-weight: 700;
      color: var(--text-muted);
      text-transform: uppercase;
      letter-spacing: 0.05em;
      margin-bottom: 0.2rem;
    }
    .tot-bar-wrap {
      display: flex;
      height: 24px;
      background: var(--bg-secondary);
      border-radius: 4px;
      overflow: hidden;
    }
    .tot-bar-half {
      display: flex;
      align-items: center;
      font-family: 'Outfit', sans-serif;
      font-size: 0.78rem;
      font-weight: 700;
      color: var(--text-primary);
      padding: 0 0.5rem;
      transition: width 0.3s ease;
    }
    .tot-bar-half.high { justify-content: flex-end; border-radius: 4px 0 0 4px; }
    .tot-bar-half.low  { justify-content: flex-start; border-radius: 0 4px 4px 0; }
    .tot-bar-half.dim  { opacity: 0.45; }
    .tot-value { font-family: 'Outfit', sans-serif; font-size: 0.85rem; font-weight: 700; color: var(--text-primary); text-align: center; }
    .tot-value.high { text-align: right; }
    .tot-value.low  { text-align: left; }
    .tot-value.dim  { color: var(--text-muted); font-weight: 600; }

    /* ── Season tables ──────────────────────────────────────────── */
    .compare-tables-row {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
      margin-top: 24px;
    }
    .compare-table-wrap {}
    .compare-table-header {
      padding: 10px 12px;
      border-radius: var(--radius) var(--radius) 0 0;
      font-family: 'Outfit', sans-serif;
      font-size: 13px;
      font-weight: 700;
      color: #fff;
    }
    .stat-table { width: 100%; border-collapse: collapse; font-size: 12px; }
    .stat-table thead th {
      padding: 7px 8px;
      text-align: right;
      font-size: 10px;
      font-weight: 600;
      color: var(--text-muted);
      text-transform: uppercase;
      letter-spacing: .05em;
      background: var(--bg-primary);
      white-space: nowrap;
    }
    .stat-table thead th:first-child,
    .stat-table thead th:nth-child(2) { text-align: left; }
    .stat-table tbody tr { border-bottom: 1px solid #0f1929; }
    .stat-table tbody tr:hover { background: #1a2744; }
    .stat-table td { padding: 7px 8px; text-align: right; color: var(--text-secondary); }
    .stat-table td:first-child { text-align: left; }
    .stat-table td:nth-child(2) { text-align: left; color: var(--text-muted); font-size: 11px; }
    .career-row { background: var(--bg-primary) !important; font-weight: 700; border-top: 2px solid var(--border) !important; }
    .career-row td { color: var(--text-secondary); }

    /* ── Empty / error states ───────────────────────────────────── */
    .compare-empty { text-align: center; color: var(--text-muted); font-size: 13px; padding: 40px 20px; }

    /* ── Responsive ─────────────────────────────────────────────── */
    @media (max-width: 767px) {
      .compare-search-row { grid-template-columns: 1fr; }
      .swap-btn { margin-top: 0; width: 100%; }
      .compare-heroes { grid-template-columns: 1fr; }
      .compare-vs { display: none; }
      .compare-tables-row { grid-template-columns: 1fr; }
      .tot-row { grid-template-columns: 56px 1fr 56px; gap: 0.35rem; }
      .tot-value { font-size: 0.75rem; }
      .tot-bar-half { font-size: 0.68rem; padding: 0 0.35rem; }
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
    <a href="compare.html" class="nav-link active">Compare</a>
    <a href="h2h.html" class="nav-link">Head-to-Head</a>
    <a href="recap.html" class="nav-link">Game Recap</a>
    <a href="shots.html" class="nav-link">Shot Lab</a>
    <a href="network.html" class="nav-link">Playmaking</a>
    <a href="replay.html" class="nav-link">Game Replay</a>
    <a href="records.html" class="nav-link">All-Time Records</a>
    <a href="playoffs.html" class="nav-link">Playoffs</a>
    <a href="mvp.html" class="nav-link">MVP Race</a>
    <a href="game-control.html" class="nav-link">Game Control</a>
    <a href="gci-history.html" class="nav-link">GCI History</a>
    <a href="about.html" class="nav-link">About</a>
  </nav>

  <main class="compare-page">
    <div class="compare-search-row">
      <div class="search-slot" id="slot-a">
        <label>Player A</label>
        <input type="text" id="input-a" placeholder="Search player…" autocomplete="off">
        <div class="autocomplete-dropdown" id="dropdown-a" style="display:none"></div>
      </div>
      <button class="swap-btn" id="swap-btn" title="Swap players">⇄</button>
      <div class="search-slot" id="slot-b">
        <label>Player B</label>
        <input type="text" id="input-b" placeholder="Search player…" autocomplete="off">
        <div class="autocomplete-dropdown" id="dropdown-b" style="display:none"></div>
      </div>
    </div>

    <div id="compare-heroes"></div>
    <div id="compare-tot"></div>
    <div id="compare-tables"></div>
  </main>

  <script src="constants.js"></script>
  <script src="compare.js"></script>
  <!-- Cloudflare Web Analytics -->
  <script defer src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{"token": "5f641b8c23db459fa52246a9414adfb3"}'></script>
  <!-- End Cloudflare Web Analytics -->
</body>
</html>
```

- [ ] **Step 2: Open `compare.html` in browser and confirm the page renders**

Navigate to `docs/compare.html` (or via local server). Expected: dark nav with all links including "Compare" highlighted as active, two search boxes side-by-side with a ⇄ button between them. No JS errors (no script loaded yet — `compare.js` doesn't exist).

- [ ] **Step 3: Commit**

```bash
git add docs/compare.html
git commit -m "feat: add compare.html page shell with styles"
```

---

## Task 2: compare.js — Data Loading, Helpers, and State

**Files:**
- Create: `docs/compare.js`

Note: The `DOMContentLoaded` wiring is added in Task 6 after all render functions are defined.

- [ ] **Step 1: Create `docs/compare.js` with constants, state, and helper functions**

```js
'use strict';

const COMPARE_DATA_URL = 'data/current/player_career_stats.json';

const TOT_STATS = [
  { key: 'ppg',     label: 'PPG',  pct: false },
  { key: 'rpg',     label: 'RPG',  pct: false },
  { key: 'apg',     label: 'APG',  pct: false },
  { key: 'spg',     label: 'SPG',  pct: false },
  { key: 'bpg',     label: 'BPG',  pct: false },
  { key: 'pir',     label: 'PIR',  pct: false },
  { key: 'fg2_pct', label: 'FG2%', pct: true  },
  { key: 'fg3_pct', label: '3P%',  pct: true  },
  { key: 'ft_pct',  label: 'FT%',  pct: true  },
];

const TABLE_COLS = [
  { key: 'ppg',     label: 'PPG',  dec: 1 },
  { key: 'rpg',     label: 'RPG',  dec: 1 },
  { key: 'apg',     label: 'APG',  dec: 1 },
  { key: 'spg',     label: 'SPG',  dec: 1 },
  { key: 'pir',     label: 'PIR',  dec: 1 },
  { key: 'fg2_pct', label: 'FG2%', dec: 1 },
  { key: 'fg3_pct', label: '3P%',  dec: 1 },
];

let _lookup = {};   // code → player object
let _index  = [];   // [{code, name, current_team, seasons}]
let _slotA  = null; // enriched player object (with _code) or null
let _slotB  = null; // enriched player object (with _code) or null

function buildLookup(data) {
  _index = data.index || [];
  _lookup = {};
  Object.entries(data.players || {}).forEach(([code, player]) => {
    _lookup[code] = player;
  });
}

function getParams() {
  const p = new URLSearchParams(window.location.search);
  return { a: p.get('a'), b: p.get('b') };
}

function updateURL() {
  const p = new URLSearchParams();
  if (_slotA) p.set('a', _slotA._code);
  if (_slotB) p.set('b', _slotB._code);
  const qs = p.toString();
  history.replaceState(null, '', qs ? `?${qs}` : window.location.pathname);
}

function lastTeamColor(player) {
  const code = player.seasons && player.seasons[0] && player.seasons[0].team_code;
  return (code && typeof TEAM_COLORS !== 'undefined' && TEAM_COLORS[code]) || '#1d4ed8';
}

function playerInitials(player) {
  return player.name.split(/[\s,]+/).filter(Boolean).map(w => w[0]).slice(0, 2).join('');
}

function fmt(v, dec = 1) {
  return (v != null && !isNaN(v)) ? Number(v).toFixed(dec) : '—';
}

function syncInputs() {
  document.getElementById('input-a').value = _slotA ? _slotA.name : '';
  document.getElementById('input-b').value = _slotB ? _slotB.name : '';
}

function renderAll() {
  renderHeroCards();
  renderToT();
  renderSeasonTables();
}
```

- [ ] **Step 2: Commit**

```bash
git add docs/compare.js
git commit -m "feat: add compare.js data helpers, state, and constants"
```

---

## Task 3: Autocomplete Search

**Files:**
- Modify: `docs/compare.js` (append)

- [ ] **Step 1: Append `setupSearch` to `compare.js`**

```js
function setupSearch(slot) {
  const input    = document.getElementById(`input-${slot}`);
  const dropdown = document.getElementById(`dropdown-${slot}`);
  let activeIdx  = -1;

  function hideDropdown() {
    dropdown.style.display = 'none';
    dropdown.innerHTML = '';
    activeIdx = -1;
  }

  function selectItem(code) {
    const player = _lookup[code];
    if (!player) return;
    if (slot === 'a') _slotA = Object.assign({ _code: code }, player);
    else              _slotB = Object.assign({ _code: code }, player);
    updateURL();
    syncInputs();
    hideDropdown();
    renderAll();
  }

  input.addEventListener('input', () => {
    const q = input.value.trim().toLowerCase();
    if (q.length < 1) { hideDropdown(); return; }

    const matches = _index
      .filter(p => p.name.toLowerCase().includes(q))
      .slice(0, 12);

    if (matches.length === 0) { hideDropdown(); return; }

    dropdown.innerHTML = matches.map((p, i) => `
      <div class="autocomplete-item" data-code="${p.code}" data-idx="${i}">
        <span>${p.name}</span>
        <span class="autocomplete-item-meta">${p.current_team || ''} · ${p.seasons} szn${p.seasons !== 1 ? 's' : ''}</span>
      </div>
    `).join('');
    dropdown.style.display = 'block';
    activeIdx = -1;
  });

  dropdown.addEventListener('mousedown', e => {
    const item = e.target.closest('.autocomplete-item');
    if (item) selectItem(item.dataset.code);
  });

  input.addEventListener('keydown', e => {
    const items = dropdown.querySelectorAll('.autocomplete-item');
    if (!items.length) return;
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      activeIdx = Math.min(activeIdx + 1, items.length - 1);
      items.forEach((el, i) => el.classList.toggle('active', i === activeIdx));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      activeIdx = Math.max(activeIdx - 1, 0);
      items.forEach((el, i) => el.classList.toggle('active', i === activeIdx));
    } else if (e.key === 'Enter') {
      e.preventDefault();
      const active = dropdown.querySelector('.autocomplete-item.active');
      if (active) selectItem(active.dataset.code);
      else if (items.length === 1) selectItem(items[0].dataset.code);
    } else if (e.key === 'Escape') {
      hideDropdown();
    }
  });

  input.addEventListener('blur', () => setTimeout(hideDropdown, 150));
}
```

- [ ] **Step 2: Commit**

```bash
git add docs/compare.js
git commit -m "feat: autocomplete search with keyboard nav"
```

---

## Task 4: Hero Cards

**Files:**
- Modify: `docs/compare.js` (append)

- [ ] **Step 1: Append `renderHeroCard` and `renderHeroCards` to `compare.js`**

```js
function renderHeroCard(player) {
  const color    = lastTeamColor(player);
  const initials = playerInitials(player);
  const current  = player.seasons && player.seasons[0];
  const first    = player.seasons && player.seasons[player.seasons.length - 1];
  const span = (first && current && first !== current)
    ? `${first.season.slice(0, 4)}–${current.season.slice(5)}`
    : (current ? current.season : '');

  const teams = [];
  const seen  = new Set();
  (player.seasons || []).forEach(s => {
    if (s.team_name && !seen.has(s.team_code)) {
      seen.add(s.team_code);
      teams.push(s.team_name);
    }
  });

  const avatarHtml = player.image
    ? `<img class="compare-avatar" src="${player.image}" alt="${player.name}"
           style="--team-color:${color}"
           onerror="this.outerHTML='<div class=\\'compare-avatar\\' style=\\'--team-color:${color}\\'>${initials}</div>'">`
    : `<div class="compare-avatar" style="--team-color:${color}">${initials}</div>`;

  return `
    <div class="compare-hero-card" style="--team-color:${color}">
      ${avatarHtml}
      <div>
        <div class="compare-hero-name">${player.name}</div>
        <div class="compare-hero-meta">${[player.position, player.nationality].filter(Boolean).join(' · ')}</div>
        <div class="compare-hero-tags">
          ${current ? `<span class="tag tag-team">${current.team_name || current.team_code}</span>` : ''}
          <span class="tag tag-span">${player.seasons.length} season${player.seasons.length !== 1 ? 's' : ''}${span ? ' · ' + span : ''}</span>
        </div>
      </div>
    </div>`;
}

function renderHeroCards() {
  const el = document.getElementById('compare-heroes');
  if (!_slotA && !_slotB) { el.innerHTML = ''; return; }

  if (_slotA && _slotB) {
    el.innerHTML = `
      <div class="compare-heroes">
        ${renderHeroCard(_slotA)}
        <div class="compare-vs">VS</div>
        ${renderHeroCard(_slotB)}
      </div>`;
  } else {
    const player = _slotA || _slotB;
    el.innerHTML = `
      <div class="compare-heroes" style="grid-template-columns:1fr">
        ${renderHeroCard(player)}
        <p class="compare-hero-prompt">Search a second player to compare</p>
      </div>`;
  }
}
```

- [ ] **Step 2: Commit**

```bash
git add docs/compare.js
git commit -m "feat: hero cards with headshots and team accents"
```

---

## Task 5: Tale of the Tape

**Files:**
- Modify: `docs/compare.js` (append)

- [ ] **Step 1: Append `renderToT` to `compare.js`**

```js
function renderToT() {
  const el = document.getElementById('compare-tot');
  if (!_slotA || !_slotB) { el.innerHTML = ''; return; }

  const careerA = _slotA.career || {};
  const careerB = _slotB.career || {};
  const colorA  = lastTeamColor(_slotA);
  const colorB  = lastTeamColor(_slotB);

  const rowsHtml = TOT_STATS.map(({ key, label, pct }) => {
    const vA = careerA[key];
    const vB = careerB[key];
    if (vA == null && vB == null) return '';

    const numA   = Number(vA) || 0;
    const numB   = Number(vB) || 0;
    const aWins  = numA >= numB;
    const total  = numA + numB || 1;
    const pctA   = Math.max(15, Math.min(85, Math.round((numA / total) * 100)));
    const pctB   = 100 - pctA;
    const suffix = pct ? '%' : '';

    return `
      <div class="tot-row-block">
        <div class="tot-row-label">${label}</div>
        <div class="tot-row">
          <div class="tot-value high ${!aWins ? 'dim' : ''}">${fmt(vA)}${suffix}</div>
          <div class="tot-bar-wrap">
            <div class="tot-bar-half high ${!aWins ? 'dim' : ''}"
                 style="width:${pctA}%;background:${colorA}"></div>
            <div class="tot-bar-half low ${aWins ? 'dim' : ''}"
                 style="width:${pctB}%;background:${colorB}"></div>
          </div>
          <div class="tot-value low ${aWins ? 'dim' : ''}">${fmt(vB)}${suffix}</div>
        </div>
      </div>`;
  }).join('');

  el.innerHTML = `
    <div class="stat-card">
      <h3>Career Averages</h3>
      <div style="display:flex;justify-content:space-between;font-size:11px;margin-bottom:4px">
        <span style="color:${colorA};font-weight:700">${_slotA.name}</span>
        <span style="color:${colorB};font-weight:700">${_slotB.name}</span>
      </div>
      <div class="tot-rows">${rowsHtml}</div>
    </div>`;
}
```

- [ ] **Step 2: Commit**

```bash
git add docs/compare.js
git commit -m "feat: Tale of the Tape career averages dual-bar comparison"
```

---

## Task 6: Per-Season Tables and Full Wiring

**Files:**
- Modify: `docs/compare.js` (append)

- [ ] **Step 1: Append `buildSeasonTable`, `renderSeasonTables`, and the `DOMContentLoaded` initializer to `compare.js`**

```js
function buildSeasonTable(player) {
  const color  = lastTeamColor(player);
  const career = player.career || {};

  const headerCols = TABLE_COLS.map(c => `<th>${c.label}</th>`).join('');
  const careerCols = TABLE_COLS.map(c => `<td>${fmt(career[c.key], c.dec)}</td>`).join('');

  const seasonRows = (player.seasons || []).map(s => {
    const cols = TABLE_COLS.map(c => `<td>${fmt(s[c.key], c.dec)}</td>`).join('');
    return `<tr>
      <td>${s.season}</td>
      <td>${s.team_name || s.team_code}</td>
      <td>${s.gp != null ? Math.round(s.gp) : '—'}</td>
      ${cols}
    </tr>`;
  }).join('');

  return `
    <div class="compare-table-wrap">
      <div class="compare-table-header" style="background:${color}">${player.name}</div>
      <table class="stat-table">
        <thead>
          <tr>
            <th style="text-align:left">Season</th>
            <th style="text-align:left">Team</th>
            <th>GP</th>
            ${headerCols}
          </tr>
        </thead>
        <tbody>
          <tr class="career-row">
            <td>Career</td>
            <td></td>
            <td>${career.gp != null ? Math.round(career.gp) : '—'}</td>
            ${careerCols}
          </tr>
          ${seasonRows}
        </tbody>
      </table>
    </div>`;
}

function renderSeasonTables() {
  const el = document.getElementById('compare-tables');
  if (!_slotA && !_slotB) { el.innerHTML = ''; return; }

  if (_slotA && _slotB) {
    el.innerHTML = `<div class="compare-tables-row">${buildSeasonTable(_slotA)}${buildSeasonTable(_slotB)}</div>`;
  } else {
    const player = _slotA || _slotB;
    el.innerHTML = `<div>${buildSeasonTable(player)}</div>`;
  }
}

document.addEventListener('DOMContentLoaded', async () => {
  let data;
  try {
    data = await fetch(COMPARE_DATA_URL).then(r => r.json());
  } catch {
    document.getElementById('compare-heroes').innerHTML =
      '<p class="compare-empty">Could not load player data.</p>';
    return;
  }
  buildLookup(data);

  const { a, b } = getParams();
  if (a && _lookup[a]) _slotA = Object.assign({ _code: a }, _lookup[a]);
  if (b && _lookup[b]) _slotB = Object.assign({ _code: b }, _lookup[b]);

  setupSearch('a');
  setupSearch('b');

  document.getElementById('swap-btn').addEventListener('click', () => {
    [_slotA, _slotB] = [_slotB, _slotA];
    updateURL();
    syncInputs();
    renderAll();
  });

  syncInputs();
  renderAll();
});
```

- [ ] **Step 2: Full end-to-end browser test**

1. Open `compare.html` with no URL params — expect empty page with two search inputs and no errors in the console.
2. Type "larkin" in Player A — expect dropdown showing "LARKIN, SHANE · IST · 7 szns". Select it. Expect: hero card renders, season table renders full-width, ToT hidden.
3. Type "sloukas" in Player B — select SLOUKAS. Expect: two hero cards with "VS" divider, Career Averages ToT section, two tables side by side.
4. Verify the leader in each ToT row has a non-dimmed value (e.g. if LARKIN has higher PPG, his side should be bright; SLOUKAS's should be muted).
5. Press ⇄ — players swap in inputs, URL params swap, all sections re-render with the new ordering.
6. Copy the URL (e.g. `compare.html?a=018860&b=025714`). Open in new tab — both players load from URL params without any interaction.
7. Test on mobile (DevTools → 375px): search inputs stack, tables stack, ToT is full-width.

- [ ] **Step 3: Commit**

```bash
git add docs/compare.js
git commit -m "feat: season tables and DOMContentLoaded wiring — compare page complete"
```

---

## Task 7: Add "Compare" Nav Link to All Pages

**Files:**
- Modify: `docs/index.html`, `docs/team.html`, `docs/players.html`, `docs/player.html`, `docs/h2h.html`, `docs/recap.html`, `docs/shots.html`, `docs/network.html`, `docs/replay.html`, `docs/records.html`, `docs/playoffs.html`, `docs/mvp.html`, `docs/game-control.html`, `docs/gci-history.html`, `docs/series.html`, `docs/about.html`

- [ ] **Step 1: In each file above, find the Careers nav link and insert Compare immediately after it**

The Careers link looks like one of these (the `active` class varies per page):
```html
<a href="player.html" class="nav-link">Careers</a>
```
or
```html
<a href="player.html" class="nav-link active">Careers</a>
```

After it (without `active`), insert:
```html
<a href="compare.html" class="nav-link">Compare</a>
```

Do this for all 16 files. The `compare.html` nav already has `active` on Compare — leave it as-is.

- [ ] **Step 2: Verify on three pages**

Open `index.html`, `player.html`, and `records.html`. Confirm "Compare" appears between "Careers" and "Head-to-Head". Click it to confirm navigation to `compare.html`.

- [ ] **Step 3: Commit**

```bash
git add docs/index.html docs/team.html docs/players.html docs/player.html \
        docs/h2h.html docs/recap.html docs/shots.html docs/network.html \
        docs/replay.html docs/records.html docs/playoffs.html docs/mvp.html \
        docs/game-control.html docs/gci-history.html docs/series.html docs/about.html
git commit -m "feat: add Compare nav link to all pages"
```

---

## Task 8: Update about.html

**Files:**
- Modify: `docs/about.html`

- [ ] **Step 1: Find the section in `about.html` that lists site pages/features and add an entry for Compare**

Find the existing list items describing pages like Careers and All-Time Records. Add alongside them:

```html
<li><strong>Player Comparison</strong> — Pick any two players from the 19-season dataset and compare career averages side-by-side via a dual-bar Tale of the Tape (PPG, RPG, APG, SPG, BPG, PIR, FG%), plus full per-season stat tables for each. Shareable via URL params.</li>
```

- [ ] **Step 2: Commit**

```bash
git add docs/about.html
git commit -m "docs: add Compare page entry to about.html"
```
