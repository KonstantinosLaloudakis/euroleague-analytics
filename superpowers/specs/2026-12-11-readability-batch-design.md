# Readability and consistency batch: design

Date: 2026-12-11. Backlog items 26, 30, 31 in `superpowers/ui-ux-backlog.md`.

## Why

Small text is hard to read on phones; three different "last updated" lines (some a day behind, many pages with
none) make the site look unmaintained to visitors arriving from LinkedIn; About is ~20,000px tall on a phone with
no way to jump to a section.

## Goals

- **30. One "last updated" line.** One source: `docs/data/current/updated.json`, written by
  `export_dashboard_data.py` in the same run and with the same timestamp as `dashboard.json`'s `updated`:
  `{"updated": "<ISO UTC>", "round": <int>, "season": <int>}`. One shared script `docs/updated-stamp.js`
  (global `UpdatedStamp`) fetches it and fills `#last-updated` in the page header (`header.page-head`) with one
  format: **"Round 16 · Updated 11 Dec 2026, 16:14 UTC"** (en-GB date, 24h UTC time; omit "Round N · " when round
  is missing or 0). Pure formatter `UpdatedStamp.format(data)` with node tests. Every page except `about.html`
  loads the script and has the element; the per-page stamp code (h2h, mvp, players, playoffs, recap, season,
  team, replay inline script, any other) is removed. A pytest test enforces the element + script on every page
  but About. A missing or failed `updated.json` leaves the line hidden, never an error.
- **26. 11px floor.** No visible page text renders under 11px at 390px or 1280px: HTML text and the site's own SVG
  text (playoff bracket, standings cutoff labels). Plotly's internal chart text (axis ticks, hover) is out of
  scope. The backlog lists: Game Finder and Records table headers (9px); Game Control labels and superlatives
  (9.6–10.4px); Pace, GCI History, Title Race, Compare, Lineups headers (10px); playoff series-length labels
  (9.9px); standings cutoff labels (10.4px). Find all, not just these: measure every page in the browser.
  Raise to 11px (0.6875rem); do not raise text that is already ≥ 11px. Layout must not overflow at 390px.
- **31. About contents.** A contents list at the top of `about.html` (after the header) linking to each `<h3>`
  section (Data Sources … Quick Glossary, Lineup Net Ratings), with stable ids on the sections. Two columns on
  desktop, one on phones; tap targets ≥ 44px on phones. Each section gets a small "Back to contents ↑" link.
  Jump targets must not hide under the sticky nav (`scroll-margin-top`).

## Non-goals

Plotly chart internals, desktop layout changes beyond the bigger text, item 25, follow-ups 35–38.

## Approaches

- Stamp source: a tiny `updated.json` (chosen) over reading `dashboard.json` (770KB) on pages that don't
  otherwise load it, and over injecting the stamp from `nav.js` (mixes concerns; pages lose the explicit opt-in).
- Text floor: per-page CSS edits (chosen) — the small sizes are scattered across inline page styles and JS-built
  markup; a global `font-size` clamp would break deliberate sizes and charts.

## Calls I made

- About is the only page without a stamp. Series, Careers, Compare, Records, Game Finder, GCI History get one too
  (their data also refreshes with the pipeline).
- Stamp format text above is final copy.

## Checks

Python and JS tests pass; the pipeline export test (if any) covers `updated.json`. Browser at 390px and 1280px:
the stamp shows the same text on every page; a scan finds no visible text under 11px outside Plotly; About links
jump to their sections below the nav; no horizontal overflow; no page errors.
