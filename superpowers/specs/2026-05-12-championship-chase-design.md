# Championship Chase Page — Design Spec

**Date:** 2026-05-12
**Project:** Euroleague Analytics
**Status:** Approved

---

## Overview

A standalone `title-race.html` page showing how every team's championship probability evolved through the playoff phase — from pre-playoff odds through the Final Four. Built around the existing `championship_odds_history` data (20 checkpoints). Three sections: hero stat strip, Plotly.js line chart, and a round-by-round odds table.

---

## Data Source

`docs/data/current/dashboard.json` → `championship_odds_history`

Structure (20 checkpoints, playoff phase only):
```json
[
  {
    "date": "2026-04-17",
    "label": "Pre-Playoff",
    "odds": { "OLY": 25.5, "PAM": 17.3, "MAD": 16.0, ... }
  },
  ...
]
```

- All 10 playoff teams are present from the first checkpoint
- Teams with `0.0%` in the latest checkpoint are eliminated
- Labels span: `Pre-Playoff` → `Play-In Day X` → `QF Day X` → `SF Day X` → `Final`

**No backend changes required.** All data already exported.

---

## New Files

- `docs/title-race.html` — page shell, nav, inline styles
- `docs/title-race.js` — all rendering logic (Plotly chart, hero strip, table)

---

## Layout (top to bottom)

### 1. Page header
Title: "🏆 2024-25 Championship Chase"
Subtitle: "Title probability for every contender through the playoffs · updated each round"

### 2. Hero stat strip (3 cards)

| Card | Content |
|---|---|
| **Current Leader** | Team code + full name + current % · left-border in team color |
| **Biggest Gainer** | Team with highest Δ vs pre-playoff odds · green left-border · shows `+Xpp since pre-playoff` |
| **Eliminated** | Count of teams currently at 0% · amber left-border |

All three derived at render time from `championship_odds_history`.

### 3. Plotly.js line chart

- X axis: checkpoint labels (e.g. "Pre-Playoff", "Play-In Day 3", "QF Day 8")
- Y axis: probability % (0–100, auto-scaled to max value present)
- One trace per team, colored by `TEAM_COLORS` from `constants.js`
- Teams eliminated (current odds = 0%) rendered with 40% opacity and a dashed line
- Active teams rendered solid, full opacity
- Vertical dashed annotation line at the first `QF` checkpoint (marks quarter-final start)
- Hover tooltip: team name + exact % at that checkpoint
- Legend: click to show/hide individual teams (Plotly built-in)
- No Plotly toolbar (displayModeBar: false)

### 4. Round-by-round odds table

Columns: Team · [one column per checkpoint label] · Δ (current vs pre-playoff)

- Rows sorted by current odds descending (eliminated teams at bottom)
- Eliminated rows: muted text color
- Δ column: green for positive, red for negative, bold
- Horizontally scrollable on mobile

---

## Navigation

- `title-race.html` added to the "More ▾" dropdown on all pages, between GCI History and the closing `</div>`
- `about.html` updated with a one-line description of the page

---

## Derived values (computed in JS at render time)

```js
// From championship_odds_history:
const checkpoints = dashboard.championship_odds_history;   // array
const latest      = checkpoints[checkpoints.length - 1];   // last checkpoint
const prePlayoff  = checkpoints[0];                        // first checkpoint

// Current leader
const leader = Object.entries(latest.odds)
  .sort((a, b) => b[1] - a[1])[0];   // [teamCode, pct]

// Biggest gainer among alive teams (vs pre-playoff) — eliminates teams are excluded
const biggestGainer = Object.entries(latest.odds)
  .filter(([, v]) => v > 0)
  .map(([t, v]) => [t, v - (prePlayoff.odds[t] || 0)])
  .sort((a, b) => b[1] - a[1])[0];   // [teamCode, deltaPP]

// Eliminated count
const eliminatedCount = Object.values(latest.odds)
  .filter(v => v === 0).length;

// All teams (sorted by current odds desc for table)
const teams = Object.entries(latest.odds)
  .sort((a, b) => b[1] - a[1])
  .map(([code]) => code);
```

---

## Responsive Behavior

| Breakpoint | Layout |
|---|---|
| ≥768px | Hero cards in a 3-column row; chart full-width; table scrollable |
| <768px | Hero cards stacked; chart full-width; table scrollable |

---

## Out of Scope

- Historical seasons (only current season's playoff odds)
- Regular-season odds history (data not exported)
- Animations or auto-play
- Mobile-optimised chart (Plotly handles this natively)
