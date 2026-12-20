# Coach rotation heatmaps (Team page) — design

Date: 2026-12-20. Status: approved by the user ("yes, build it as designed") from the short design in the conversation.

## Intent

Show how a coach uses his roster over a season: who plays which minutes of a game, who starts, who closes. The
season-long companion to the per-game Rotation card on Replay. Every season since 2007-08.

## Goals

- A **Rotation** card on the Team page with a season picker (newest first, seasons where the team has data).
- One row per player, ordered by minutes per game; 40 cells (regulation minutes), shaded pale → full team colour by
  the share of the team's charted games in which the player was on court at that minute's midpoint; quarter lines.
- Row end: GP, GS, MPG. Hover or tap a cell: "Vezenkov · minute 23 · on court in 72% of games".
- Players with under 3 games hidden behind a "show all" toggle.

## Non-goals

- Overtime minutes (every game is measured on the same 40 minutes).
- Splitting regular season and playoffs (the per-game rotation files carry no phase).
- Per-coach views across teams (a coach is not in the data).

## Data (decided)

- `build_rotations.py` also writes `docs/data/rotations/teams/{S}.json`, summarised from the committed per-game files
  `docs/data/rotations/{S}/{gc}.json` (so CI refreshes every season's summary without the lineup CSVs).
- Per team: number of charted games; per player: code, name, gp, gs, mpg, and 40 values 0–100.
- 390 px phones: cells shrink to fit, no horizontal page scroll.

## Approaches considered

- Summarise in the pipeline (chosen): one small file per season.
- Compute in the browser from the per-game files: ~30–40 downloads per team-season; rejected.
