# Rotation charts (single game) — design

Date: 2026-12-19. Status: user opted out of design questions ("just dive in, go with the single game story");
every call below is mine unless marked as the user's.

## Intent

Tell the story of one game through its substitutions: who started, when the starters sat, who closed the game, how
long each run on court lasted and how it went. Basketball Reference-style reference tool for every game since
2007-08. User's choice: the single-game story (not season-long coach heatmaps).

## Goals

- A **Rotation** card on the Replay page for every game that has lineup data, all seasons since 2007-08.
- One row per player, grouped by team (home first), bars where the player was on court, quarter lines, OT shown.
- Hover/tap on a bar: in and out clock times and the team's +/- for that run on court. Row end: minutes and +/-.

## Non-goals

- Season-long coach minute heatmaps (the other view; possible later on the Team page).
- A chart on Recap (Recap only lists this season's games; a link from Recap to Replay could come later).
- Editing or repairing lineup data.

## Anti-goals

- A chart that looks precise when the data isn't: games whose lineup rows cover under 90% of the game are skipped
  (no card), and minute-only clocks (2007-08 to 2010-11) are labelled approximate.

## Data (my calls)

- Source: `data_cache/pbp_lineups_{S}.csv`, walked by `lineup_utils.extract_stints_detailed`, which already tracks
  the elapsed game clock; it gains a `start` (elapsed seconds at stint start) per stint. `extract_stints` keeps its
  current output (strips `start` like `sec` and `events`).
- Names to career codes exactly as On/Off does (`build_onoff` helpers, `onoff.resolve_codes`).
- New `rotation.py` (pure) and `build_rotations.py` (Phase 2, right after `build_onoff.py`), writing
  `docs/data/rotations/{S}/{gc}.json` per game plus `docs/data/rotations/index.json` (seasons). Per-game files, like
  Replay's own `docs/data/{S}/{gc}.json`, so Replay loads ~2 KB per game.
- CI has only the current season's lineup CSV, so CI rewrites the current season; past seasons are generated
  locally once and committed (same as On/Off and Lineups).
- Garbage time (`gt` stints) is shaded on the chart's axis; nothing is dropped.

## Look (my calls)

- Inline SVG (no Plotly dependency for this card), full-width card below the win-probability chart.
- Bars in the team colour (`teamInk`), team header rows with logo; starters first, then by first entry.
- Phones at 390 px: no horizontal scroll; short names; the time axis compresses.

## Left to the builder

Exact pixel sizes, tooltip markup, file field names (fixed in the plan).
