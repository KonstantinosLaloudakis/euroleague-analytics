# Feature ideas

From a survey of ~25 stats sites (NBA, European basketball, football, baseball, hockey, cricket) on 2026-12-09,
checked against the codebase the same day. The goal is ideas, not copies. Ranked order is the build order.
Shipped items move to "Done" with their merge commit, like `ui-ux-backlog.md`.

## Data coverage (as of 2026-12-09)

| Data | Seasons |
|---|---|
| Play-by-play (`data_cache/pbp_{S}.csv`) | all 20 (2007–2026) |
| Shot locations (`shot_data_{S}_{S}.csv`) | all 20 |
| Birth dates (`data_cache/birth_dates.json`) | yes |
| Full box scores (`mvp_all_game_stats_{S}.json`: minutes, FG%) | 2024–2026 only |
| 5-man lineups (`data_cache/pbp_lineups_{S}.csv`) | 2024–2026 only |

`game_highs.py` already turns play-by-play into a points/rebounds/assists/threes/PIR line for every player in every
game since 2007, but exports only the top lines. A full player-game table is the shared foundation for ideas 1, 2,
5, 6 and 8.

## Build order

0. **Player-game table, all 20 seasons.** Done, see below.
1. **Game logs, career highs and splits on career pages.** Done, see below. Home/away, W/L, by opponent, month, starter/bench,
   quarter, phase. Extends `player.html`, which shows season totals only today.
2. **Game Finder ("has anyone ever...?").** Done, see below.
3. **Round-by-round hooks.** Done, see below.
4. **Percentile player cards.** Done, see below.
5. **WOWY / on-off.** Done, see below.
6. **Garbage-time filter.** Defined by the existing WP model, adapted to 40 minutes. Touches RAPM, lineups and
   ratings.

## Later

- **On/off for older seasons.** On/off (item 5) starts with 2024-25, 2025-26 and the current season, the three
  with 5-man lineup data. Rebuilding lineups from play-by-play for 2007-08 to 2023-24 (`fetch_lineups.py` logic
  run on the older PBP caches) would extend it, plus Lineups and RAPM, to every season. Do it if the page proves
  popular.
- **Rebuild lineups from play-by-play IN/OUT rows (all seasons).** The upstream `get_game_pbp_data_lineups`
  arrays are unreliable: `parse_lineup` rejects about 25–35% of past-season rows (duplicate names), 87 of 338
  games in 2025-26 lose over half their rows, and name-spelling mismatches leave phantom players on court
  (Alston Jr. 2025-26: starter `ALSTON JR., DERRICK` vs IN/OUT `ALSTON JR. , DERRICK`, so he "plays" 39 min in
  game 68 against 14 official). Tracking IN/OUT ourselves with normalised names fixes Lineups, RAPM and on/off
  coverage (now about 75% / 63% / 96% for 2024-25 / 2025-26 / 2026-27) and makes the older-seasons item above
  cheap.
- **Rotation charts and coach minute heatmaps.** Small; stints exist for 2024–26. Good for Recap and Replay.
- **Runs and timeout lab.** Some run detection exists in `analyze_game.py`. Sits next to Game Control.
- **Historical twins / career paths.** Needs role groups (position data is weak).
- **Role archetypes and lineup chemistry.** Shares the role-group work with twins.
- **Expected points (xPTS) and shot-making.** Highest ceiling, highest cost. 20 seasons of shots available. Label it
  shot-location quality, not contest quality.
- **Chart builder.** Pick two metrics, scatter/bar, PNG download. Low priority.

## Skipped for now

- **Daily grid / trivia game.** Off-mission for a reference site.

## Sites that inspired these

Basketball-Reference and Stathead (Game Finder, span/streak finders, milestones, On This Day), Cleaning the Glass and
Hoops Junkie (garbage time, percentiles, on/off), databallr (WOWY), BBall Index, CraftedNBA and FiveThirtyEight
CARMELO (similarity), FBref and Baseball Savant (percentile cards), Understat and FotMob (xG), Natural Stat Trick
(with/against), ESPNcricinfo Statsguru (records generator).

## Done

- **0. Player-game table** (2026-12-09, merge `562dfbfa`): official API box scores for every game since 2007-08
  (`data_cache/player_games_{S}.csv`, ~108k rows; `fetch_player_games.py`, `check_player_games.py`). Past seasons
  committed; the current season lives in the CI cache. Known gap: 2018-19 game 21 (malformed API data).
  Spec: `superpowers/specs/2026-12-09-player-games-table-design.md`.
- **1. Game logs, career highs and splits** (2026-12-09, merge `0e217e05`): per-player game files in
  `docs/data/players/`, season game logs with Replay links, career highs and splits (home/away, W/L, starter/bench,
  phase, month, opponent) on career pages; 1,045 players missing from the API got pages from box scores (†).
  Spec: `superpowers/specs/2026-12-09-career-game-logs-design.md`.
- **2. Game Finder** (2026-12-09, merge `41ffc88b`): `finder.html` searches every player-game
  since 2007-08 (~110k rows in compact per-season files `docs/data/finder/{S}.json`, written by
  `build_player_pages.py`) by season range, phase, team, opponent, home/away, result, starter/bench, player, up to six
  stat conditions and double/triple-double; Games and Players views; every search is a shareable URL. Player games
  only; team-game search not built. Spec: `superpowers/specs/2026-12-09-game-finder-design.md`.
- **3. Round-by-round extras** (2026-12-10, merge `0e83350c`): three Season Hub cards,
  Milestones (career totals reached last round and coming up, counted since 2007-08), Hot streaks (this season; a missed
  game does not end a streak) and On this day (best performances on today's date in past seasons, plus birthdays).
  `build_round_hooks.py` writes `docs/data/current/round_hooks.json` and `on_this_day.json`; birth dates are cached in
  `data_cache/roster_{S}.json`. Spec: `superpowers/specs/2026-12-10-round-hooks-design.md`.
- **4. Percentile player cards** (2026-12-11, merge `5d006f1a`): color-coded percentile
  bars on Careers and Compare, this season or all completed seasons since 2007-08, impact rows and position switch for
  this season, image download. `build_percentiles.py` writes `docs/data/percentiles/{S}.json`.
  Spec: `superpowers/specs/2026-12-11-percentile-cards-design.md`.
- **5. WOWY / on-off** (2026-12-12, merge `db68e3c8`): `onoff.html` under Players, linked from Careers. On/off
  ratings, with/without up to three teammates or opponents, per-100 box line, for 2024-25, 2025-26 and 2026-27.
  `build_onoff.py` writes stints to `docs/data/onoff/{S}.json`; `docs/onoff-core.js` computes in the browser. A
  coverage line shows how much of a player's minutes the lineup data covers. No shot chart yet.
  Spec: `superpowers/specs/2026-12-12-onoff-design.md`.
