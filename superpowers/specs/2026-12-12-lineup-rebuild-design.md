# Lineup rebuild from play-by-play — design

Date: 2026-12-12. Branch: `feat/lineup-rebuild`. Backlog: feature-ideas "Rebuild lineups from play-by-play
IN/OUT rows (all seasons)" and "On/off for older seasons".

## Why

The site's 5-man lineups come from euroleague_api `get_game_pbp_data_lineups`. That feed is unreliable:
- `lineup_utils.parse_lineup` rejects about 25–35% of past-season rows, because they list duplicate names.
- 87 of 338 games in 2025-26 lose more than half their rows.
- Name-spelling mismatches leave phantom players on court. Alston Jr. 2025-26 "plays" 39 minutes in game 68
  against 14 official.

Lineups, RAPM and On/Off all inherit these errors, and only three seasons have lineup data at all.

We already hold everything needed to build lineups ourselves:
- `data_cache/pbp_{S}.csv`, committed for every season since 2007-08, has `IN`/`OUT` rows with `PLAYER_ID`.
- `data_cache/player_games_{S}.csv` has `starter` and official `minutes` per player-game.

A probe that starts from the box-score starters and applies every IN/OUT gives these results:

| Season | Games valid all game | Median abs. gap vs official min per player-game | Player-games > 3 min off |
|---|---|---|---|
| 2007-08 | 223 / 231 | 0.63 | 0.5% |
| 2015-16 | 246 / 250 | 0.03 | 0.2% |
| 2025-26 | 374 / 402 | 0.00 | 1.2% |

The user's goals are accurate lineup-based numbers, and the "BBRef for Euroleague" history: On/Off and Lineups
for all 20 seasons.

## Goals

1. Build 5-man lineups from our own PBP and box scores for every season 2007-08 to the current season.
2. Feed them, unchanged in shape, to the existing consumers: `calculate_lineups.py` (Lineups page),
   `calculate_rapm.py` (current-season RAPM) and `build_onoff.py` (On/Off).
3. Extend On/Off and the Lineups page to all 20 seasons.
4. Retire the upstream lineup download.

## Non-goals

- RAPM for past seasons. RAPM stays current-season only.
- On/Off shot chart, garbage-time filter and other new on/off features.
- Redesigning the Lineups or On/Off pages beyond loading one season at a time.

## Anti-goals

- Any player shown with more on-court minutes in a game than his official minutes plus a small tolerance. This
  is the Alston failure; it must not come back in any form.
- A phone downloading every season's data to view one season.
- A CI run that grows the cache or the run time by an order of magnitude.

## Approaches considered

- **A. Drop-in rebuild (chosen).** A new script writes `data_cache/pbp_lineups_{S}.csv` in today's format
  (event rows plus `Lineup_{TEAM}` columns), built from our PBP and box scores. The three consumers keep
  reading the same files.
  - Smallest blast radius: consumers are proven, and On/Off already matches Lineups exactly.
- **B. Consumers read substitutions directly.** This rewrites three working features for no user-visible
  gain. Rejected.
- **C. Patch the feed with our rebuild.** This keeps the feed's phantom and duplicate errors, and needs merge
  rules. Rejected.

The user picked A (2026-12-12), with all 20 seasons.

## Design

### Rebuild algorithm (`lineup_rebuild.py`, pure functions; `build_lineups.py`, the script)

Per game:
1. **Starters.**
   - The five `starter` rows per team from `player_games_{S}.csv`.
   - A game without exactly five starters per team, for both teams, is skipped.
2. **Event order.** Walk the game's PBP rows in `NUMBEROFPLAY` order.
3. **Substitutions.** `IN` adds and `OUT` removes the row's player (by `PLAYER_ID`) for its `CODETEAM`.
   - Within one timestamp, IN may come before OUT, so a side may hold 6 players transiently.
   - Sides are checked only at non-substitution rows.
4. **Breaks.**
   - A game "breaks" at the first non-substitution row where a side does not hold exactly five players.
   - From that row to the end of the game, rows get empty lineup cells, which consumers already drop.
   - The builder may add a repair rule only if it raises covered minutes without breaking the minutes guard
     below. Any rule must be tested and stated in the build log.
5. **Names.**
   - Every name written, in `Lineup_{TEAM}` arrays and in the `PLAYER` column of event rows, is one canonical
     spelling per `PLAYER_ID` per season.
   - Use the box-score `player_name`, falling back to the most common PBP spelling.
   - This removes the spelling class of bugs, and keeps `build_onoff`'s name→code resolution consistent.
6. **Minutes guard.**
   - After building, compare each player-game's lineup seconds with official minutes.
   - If any player-game exceeds official minutes by more than 2 minutes, blank the game's lineups from its
     first stint containing that player onward, as a break.
   - Log the count per season.

`PLAYER_ID` in PBP has a leading `P` (`P014102`); box-score `player_id` does not (`014102`). Team codes match
between the two files in every season checked.

### Output files

**`data_cache/pbp_lineups_{S}.csv`:**
- Same columns the consumers read today: `Season`, `Gamecode`, `NUMBEROFPLAY`, `CODETEAM`, `PLAYER_ID`,
  `PLAYTYPE`, `PLAYER`, `MARKERTIME`, `PERIOD`, `POINTS_A`, `POINTS_B`, `GameCode` and the `Lineup_{TEAM}`
  columns.
- The builder confirms the exact set by reading the three consumers, and may drop unused columns to keep files
  small.
- Lineup cells are Python-list strings, as today.

**Orientation without `games_{S}.csv`:** seasons before 2024 have no `games_{S}.csv`. The consumers'
`order_lineup_cols`/`infer_team_a` fallback must give the same A/B (home) orientation. Alternatively, the
builder supplies a home map from `player_games.home`. Either way, it must be tested on a pre-2024 game.

### Pipeline and storage

- **`build_lineups.py`:**
  - Default: rebuilds the current season.
  - `--season S`: one season. `--all`: every season in `ALL_SEASONS` that has both input files.
  - Prints per season: games, games valid all game, games broken, player-games over the guard, and median
    coverage of official minutes.
- **`refresh_all.py`:** runs `build_lineups.py` after `fetch_pbp.py` and `fetch_player_games.py`, and before
  `calculate_lineups.py`, `calculate_rapm.py` and `build_onoff.py`.
- **`fetch_lineups.py`:** stops fetching `get_game_pbp_data_lineups` and keeps writing `games_{S}.csv`, which
  RAPM uses. It is renamed only if that is cheap; a docstring update is enough.
- **Past seasons are built once, locally, on this branch.** Their CSVs (about 30–60 MB each) are not committed
  and not CI-cached. Only their published outputs are committed.
  - CI keeps caching only the current season's `pbp_lineups_{S}.csv`, as now.
  - The workflow file is unchanged unless needed.
- **Untrack the old files:** `git rm --cached data_cache/pbp_lineups_2024.csv data_cache/pbp_lineups_2025.csv`.
  They are already gitignored, and they become rebuildable.
  - Update CLAUDE.md rollover step 6 to drop `pbp_lineups_{prev}.csv` from the force-add list.

**Consumers must not drop seasons whose CSV is absent in CI:**
- `build_onoff.py` and `calculate_lineups.py` rewrite a season's published file only when that season's CSV
  exists.
- Their `index.json` files list every season with a published file on disk, not only the seasons built in this
  run.
- `docs/data/onoff/index.json` already works this way, or is made to.

### Lineups page: one season at a time

- `calculate_lineups.py` writes `docs/data/lineups/{S}.json` (the same `fiveman`/`pairs` records for one
  season) plus `docs/data/lineups/index.json` (`{"seasons": [...]}`).
- `docs/data/current/lineups.json` is removed.
- `docs/lineups.js` loads the index, then the selected season's file, both on first load and on season change.
  The current season is the default, as now.
- Season labels use `seasonLabel()` from `constants.js`.
- Error and empty states use `ErrorState`, as today.

### On/Off

- `build_onoff.py` reads the rebuilt CSVs. Output now covers 2007-08 onward.
- Each season file is loaded on demand, as now. Expect about 0.8–1.3 MB raw per season, about 20 MB in total in
  the repo.
- The season dropdown and the Careers link come from `index.json`, so they extend automatically. Verify both.
- The coverage line stays, per-game capped as shipped.
- About text: update the coverage numbers to the rebuilt per-season medians. Say On/Off and Lineups cover every
  season since 2007-08.
- The name-merge logic (`norm_name`) stays. It becomes mostly a no-op, and must not break on canonical names.

### Docs

- `docs/about.html`: data-source text for Lineups, On/Off and RAPM. Lineups are now built from play-by-play
  substitutions.
- CLAUDE.md:
  - Key Data Files: the `pbp_lineups` origin, and `docs/data/lineups/`.
  - Phase lists: add `build_lineups.py`.
  - The rollover step.
- feature-ideas.md: mark both backlog items done at merge.

## Acceptance

1. For every season 2007-08 to the current season, the build log shows:
   - games valid all game ≥ 90% of games with box scores;
   - median per-player-season coverage of official minutes ≥ 90%;
   - 0 player-games over the minutes guard after the guard runs.
2. Alston Jr. (014005) 2025-26: no game with lineup minutes more than 2 minutes above official. Coverage above
   77%.
3. Lineups, RAPM and On/Off run unchanged on the rebuilt files. pytest and node suites pass.
4. Lineups and On/Off pages offer 2007-08 to 2026-27 and load only the selected season (checked in the browser,
   phone width 390).
5. A CI-like run with only the current season's CSV present leaves past seasons' published files and index
   entries intact.

## Calls made after the builder check (controller's, 2026-12-12)

1. **Partial games are fine everywhere.** A broken game contributes its valid stretch to Lineups, RAPM and
   On/Off, the way feed gaps (much larger ones) do today. No per-game filter in RAPM. The builder confirms that
   a blank `Lineup_*` cell is dropped in all three consumers (`parse_lineup` returns None on NaN).
2. **If a season misses an acceptance threshold:**
   - Try one repair rule, within the minutes guard.
   - If it still misses, ship anyway, and report that season's numbers in the final report and in the About
     coverage text.
   - Do not relax the minutes guard.
3. **Lineup cell order:** write each five sorted alphabetically by canonical name, so outputs are deterministic.
   The builder checks that no consumer relies on positional order.
4. **`docs/data/current/lineups.json`:** only `docs/lineups.js` reads it. The ad-hoc `inspect_*`/`check_*`
   scripts are not migrated.
5. **Pre-2024 seasons:**
   - `player_games.home` is enough for a home map.
   - Scores come from PBP `POINTS_A/B`, as today.
   - No `games_{S}.csv` is synthesised for past seasons.
6. **Reproducibility:** running `build_lineups.py --all`, then `calculate_lineups.py` and `build_onoff.py`
   locally, regenerates every published season. Document this in CLAUDE.md. No CI workflow for it.

## Left to the builder

- Module boundaries between `lineup_rebuild.py`, `build_lineups.py` and `lineup_utils.py`.
- The exact CSV column set, and any repair rule (subject to the minutes guard).
- How `games_{S}.csv`-less seasons get their orientation.
- Test fixtures: small synthetic games plus one real-game check per era.
