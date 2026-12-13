# Lineup data repairs: design

Date: 2026-12-13. Touches the lineup rebuild (`superpowers/specs/2026-12-12-lineup-rebuild-design.md`, merge
`208dc002`), On/Off, Lineups and the all-time impact ratings (merge `58c328f4`).

## Intent

Fix two losses in the lineup data at the source, so every number built on stints (impact ratings, RAPM, On/Off,
Lineups) counts more of each game correctly. Analytics first; nothing new on the pages except better numbers and
updated constants on About.

1. **Dropped substitution rows.** The feed sometimes omits an OUT (or IN) row, so a side holds 6 (or 4) players.
   `lineup_rebuild._walk` then breaks the game and every later row has a blank lineup. Example: 2026-27 game 37,
   Crvena zvezda bring on Jones and Butler at Q3 6:16 with no OUT rows. That is 8 of the 16 not-fully-valid 2026-27
   games (the season is at 89.3% valid all game; past seasons 92–98%). The other 7 contradict official minutes and
   stay excluded.
2. **Short stints are dropped.** `lineup_utils.extract_stints_detailed` keeps a stint only if its possessions
   (FGA + 0.44 × FTA + TO − OREB) reach 1, and floors kept stints at 1. A substitution between two free throws makes a
   stint holding one free throw (0.44 possessions): it vanishes with its points, seconds and box events, in every
   season.

## Goals

- **Repair by inference from events** (user decision 2026-12-13). When a substitution group (rows at the same clock)
  leaves a side with more than five players, take off whoever, reading forward, reaches his next IN row before any
  event of his (he was already off), or has no further row at all; when it leaves fewer than five, put on whoever,
  reading forward, records an event for that team or an OUT row before his next IN row. Apply the change at that
  substitution group. If exactly one resolution doesn't give five, break as today. The minutes guard
  (`GUARD_SECONDS` 120, official minutes) runs unchanged after the repair and is never relaxed: a repaired game
  that fails it is blanked as today.
- **Keep every stint with real possessions** (user decision). Every stint with at least one row is kept with its
  raw possessions (no floor, no minimum), points, seconds and box events. Aggregates (Lineups, On/Off) sum raw
  possessions. Per-stint rate fits (impact/RAPM) use only stints with possessions > 0, weighted by possessions as
  today. Nothing divides by a stint's possessions without that guard.
- **Rebuild every season and report** (user decision): `build_lineups.py --all`, `calculate_lineups.py`,
  `build_onoff.py`, `build_impact.py --all` (recomputes alpha, replacement, points per win), then About `#impact`
  constants. A validation report gives before/after per season: valid-all-game share, repaired games, game time with
  a lineup, points inside stints vs box-score points, possessions; impact constants; all-time top 20 and the biggest
  movers.

## Non-goals

- Garbage-time filter, rotation charts, new pages.
- Repairing games that contradict official minutes.
- Changing the possession formula.

## Anti-goals

- A repair that invents minutes: anything the minutes guard rejects stays blank.
- Silent rating swings: every change to the impact ratings is reported.

## Approaches

1. **Event inference plus the unchanged minutes guard (chosen).** Uses facts in the feed (who acts, who is subbed
   later) and keeps the guard as the safety net.
2. Solve lineups from official per-quarter minutes: the box score has no per-quarter minutes. Rejected.
3. Keep blanking: loses 8 of 16 broken current-season games and similar shares in past seasons. Rejected by the user.

For short stints: keep with real possessions (chosen) vs keep only for box counts (rejected by the user; it would
still lose their points from the ratings).

## Constraints

- `CLAUDE.md` rollover step 7 is the rebuild recipe; `--all` for impact is local-only and is the only run that
  recomputes its constants; CI's default run keeps reading `docs/data/impact/index.json` constants.
- The current season keeps rebuilding in CI through the same code.
- No hardcoded season years in scripts.

## Left to the builder

The exact look-ahead implementation, how repair stats are counted, report layout, and whether a repaired row is
marked in the output CSV (not required by any consumer).

## Settled after the builder check (controller's calls, 2026-12-13; override the text above)

- **Repair rule, deterministic, ties break.** A substitution group is a run of consecutive IN/OUT rows in the
  walk's chronological order (not "same clock": 2007–2010 clocks are minute-only). After a group, each side is checked
  on its own. Each player is classified by his own next row after the group: **on** if it is an event (any
  non-substitution row with his key) or an OUT; **off** if it is an IN; **unknown** if he has no further row.
  - Side has 5 + k players: remove the players classified **off**, only if exactly k of them are off. Otherwise
    the game breaks as today.
  - Side has 5 − k players: add the team's players not on court who are classified **on**, only if exactly k of
    them are. Otherwise break.
  - Never guess between candidates; unknown players are never moved. Both sides can be repaired in one group.
    The minutes guard then runs unchanged. Applies to every season; the report counts repairs per season.
- **Schema.** No change to file shapes: `poss` stays a number; it may now be fractional, zero or negative in a
  stint. The builder audits and fixes every consumer (`calculate_lineups.py`, `build_onoff.py` / `onoff.py`,
  `docs/onoff-core.js`, `impact.py`, `build_impact.py`, and anything else that reads stints or
  `pbp_lineups_{S}.csv`) so none filters on `poss >= 1`, floors it, or divides by a stint's own possessions without a
  `> 0` guard.
- **Local rebuild.** Every season's `pbp_{S}.csv` and `player_games_{S}.csv` are in `data_cache/` (checked
  2026-12-13), so `--all` runs locally with no fetch. "Before" numbers come from the committed `docs/data/` files
  and from running the current `main` code into a scratch folder.
- **Rating moves.** Rebuild, commit and report; no stop gate (user decision "Rebuild and report"). Merge and push
  are pre-approved when the final review is clean.

## Settled after the Task 1 diagnosis (controller's call, 2026-12-13; overrides the repair rule above)

- **The feed writes substitution rows late; it doesn't drop them.** All 15 still-broken 2026-27 games hold
  same-period IN/OUT rows with their true clock stamp, written 13–600 s later in play order. Game 37's OUTs
  (Weiler-Babb, Carter, plays 325–326) are stamped Q3 06:16 like the INs, after the 06:03 plays. In guard-only games
  a player's excess minutes equal how late his row was written.
- **Fix: place late substitution runs at their own stamp, within the period.** Extend `_chronological_order`'s
  late-row placement to the same period: a run of consecutive IN/OUT rows stamped more than 5 s before the running
  clock moves to its stamp, only if (a) the rows just before and after the run don't carry the same stamp (an
  inserted correction, not a misclocked stretch), (b) the run does not directly follow End of Period stamped at the
  full period length, and (c) at the target position its OUT players are on court and its IN players are off.
  Otherwise it stays where it is.
- **The event-inference repair is removed.** Its one 2026-27 success (game 34) put about 175 s on the wrong
  player, because it fixes the count at the end of the group, not when the substitution happened.
- **Acceptance:** report games gained and lost per season; a lost game must be blanked, never a wrong lineup that
  passes the guard. Unlimited moving is unsafe (2015 stamps period-start subs "11:00": valid games fell from 244 to
  78 of 250 without limits).
