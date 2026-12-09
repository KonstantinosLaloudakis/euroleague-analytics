# Career-page game logs, career highs and splits — design

Date: 2026-12-09. Status: draft for owner approval.
Depends on: the player-games table (`data_cache/player_games_{S}.csv`, branch `feat/player-games-table`), which
must be merged into `main` before this is built.

## Why

The site's identity is "Basketball Reference for Euroleague". A Basketball Reference player page has three things
our career pages lack: a game-by-game log, career highs, and splits. The player-games table (official box scores for
every game since 2007-08) makes all three possible. It also exposes a gap: in 2007–2012 about 80–120 players per
season have no career page at all (e.g. Massimo Bulleri, Adam Łapeta, Dino Murić), because the API's per-season
stats endpoint that builds today's pages leaves them out. Those players get pages too (owner decision).

## Goals

- Every career page shows, for every season the player has box scores for:
  - **Game log**: one row per game, one season at a time.
  - **Career highs**: best single game per stat, linked to that game.
  - **Splits**: averages by situation, for the career or one season.
- Every player in the player-games table has a career page. Missing players (and missing seasons of players who
  already have a page) get season rows computed from box scores. Their names then link across the site and appear
  in the nav search.
- Pages stay light: a career page downloads only its own player's game file.

## Non-goals

- No change to the season numbers already on existing pages: those stay the API's official averages (owner chose
  approach A, "fill in only the gaps").
- No Game Finder / cross-player queries (next feature, same table).
- No player photos, positions or nationalities for the new players (none are available from box scores).
- No advanced per-game metrics (WPA, GCI) in the log.

## Anti-goals

- Existing pages showing different season averages than today.
- A career page that loads megabytes.
- New pages that look broken or empty next to existing ones (e.g. a hero with "undefined").

## Approaches considered

- **Storage — one file per player** (chosen): `docs/data/players/{code}.json`, ~5 KB typical, up to ~30 KB for the
  longest careers; ~3,000 files. Each round only the current season's players' files change (~300).
  *Rejected:* one file per season with every player's games (~1 MB each); highs and splits need every season, so
  a page would download ~15 MB.
- **Season numbers for missing players — A. fill in only the gaps** (chosen): API averages stay where they exist;
  box-score averages fill (player, season) pairs the API lacks. *Rejected:* B. rebuild every season row from box
  scores — one source of truth, but numbers on existing pages could shift from what the official site shows.
  A consistency test (below) gives A most of B's safety.

## Design

### Data (pipeline)

New script `build_player_pages.py`, run in the pipeline after both `fetch_player_games.py` and
`fetch_player_career_stats.py` (it reads both outputs). It:

1. Reads every `data_cache/player_games_{S}.csv` (with `player_games.DTYPES`).
2. Writes `docs/data/players/{code}.json` for every player in the table (format below). It rewrites a file only
   when its content changed, so each round's commit touches only players who played.
3. Fills gaps in `docs/data/current/player_career_stats.json`: for each (player, season) present in the table but
   absent from the career data, adds a season row computed from box scores, in the same shape as API rows
   (`season`, `season_code`, `team_code`, `team_name`, per-game averages, made/attempt averages, percentages) plus
   `"source": "box"`. New players get a full record (`name`, `image: null`, empty `position`/`nationality`,
   `seasons`, `career`). Career averages for a touched player are recomputed with the existing formulas
   (GP-weighted, attempt-weighted percentages). Reuse those formulas from `fetch_player_career_stats.py`; don't
   copy them.
4. Rebuilds `player_index.json` (name → code, used by `PlayerLinks`) and `search_index.json` (nav search) from the
   merged data, with the existing builder functions.

Codes are the player-games `player_id` (already normalized to match career-page codes). Team names for box-score
rows come from that season's schedule (`hometeam`/`awayteam` for the code), title-cased the way the API names
look if practical — the builder's call.

A player who changed teams mid-season gets one combined season row, as the API does (see "Settled after the
builder check").

### Per-player file format

Compact, keyed by season, rows as arrays with a shared column list to keep files small:

```json
{
  "code": "012878",
  "cols": ["gc","date","ph","rd","team","opp","home","won","tp","op","st","min","pts","fg2m","fg2a","fg3m","fg3a",
           "ftm","fta","oreb","dreb","reb","ast","stl","tov","blk","pf","pir","pm"],
  "seasons": { "2026": [[135,"2026-12-03","RS",14,"MIL","PAN",1,1,95,91,1,31.4,29,...], ...] }
}
```

(Exact columns are the builder's call within the stats listed; `blk_against`/`fd` may be dropped.)

### Page (docs/player.js, player.html)

Below the existing season table, three new cards, loaded after the main page renders (the hero and season table
must not wait for the game file). If the game file is missing (old player data, fetch error), the cards don't
appear and nothing else changes.

```
┌ Career highs ───────────────────────────────────────────────┐
│ PTS 34  vs PAN, 3 Dec 2026   REB 14 @ BAR, 2 Feb 2024  ...   │
│ AST · STL · BLK · 3PM · PIR · MIN        20+ pt games: 41    │
│ Double-doubles: 7                                            │
└──────────────────────────────────────────────────────────────┘
┌ Game log   [2026-27 ▾]  [Regular season | Playoffs | All]    ┐
│ Date    Rd  Opp       Res        GS MIN PTS 2P 3P FT REB AST │
│ 3 Dec   14  [logo] PAN W 95-91    ✓ 31  29  ...              │
└──────────────────────────────────────────────────────────────┘
┌ Splits     [Career ▾ / 2026-27 / ...]                        ┐
│            GP  MIN  PTS  REB  AST  PIR  2P%  3P%  FT%        │
│ Home  / Away                                                 │
│ Wins  / Losses                                               │
│ Starter / Bench                                              │
│ Regular season / Playoffs / Final Four                       │
│ By month (Oct … May)                                         │
│ By opponent (sortable, logos)                                │
└──────────────────────────────────────────────────────────────┘
```

- **Game log**: defaults to the latest season. Opponent shows a team logo (`TeamLogos`) with "@" for away games.
  Each row's date links to that game's Replay (`replay.html?season={S}&game={gc}`) when one exists; Replay files
  exist for every season since 2007. Columns sortable like the season table. Phase filter: Regular season
  (RS and TS, i.e. Top 16), Playoffs (PO and play-in), Final Four (FF), All.
- **Career highs**: PTS, REB, AST, STL, BLK, 3PM, PIR, MIN, each with the opponent, date and a Replay link; ties
  show the most recent game. Counters: 20+ point games, double-doubles (two of PTS/REB/AST/STL/BLK ≥ 10).
- **Splits**: computed in the browser from the game file (small), in a separate pure module (e.g.
  `docs/career-games.js`) with Node tests, so the logic is testable without a page. Scope selector: Career or one
  season.
- On phones the tables scroll sideways inside their card; the page must not scroll sideways (existing rule).
- Player names in any new text go through `PlayerNames`; team logos through `TeamLogos`.
- Season rows built from box scores get a small marker (e.g. "†" with a footnote "From box scores; not in the
  official season stats"), so readers know why a number might differ from the official site.

### Consistency check (test)

For players present in both sources, box-score season averages must match the API's season averages within
rounding (±0.1 per game for PPG/RPG/APG, same GP). A test runs this on a fixture; `check_player_games.py` (or a new
check) reports mismatches across all seasons, so we learn where the API and box scores disagree. Mismatches are
reported, not failed, in the full-data check.

### About page and backlog

- About: describe game logs, career highs, splits and the box-score pages (owner's standing rule: update About
  with every feature).
- Backlog: the "Players with few games have no career page" data gap becomes done.

## Constraints

- Static site, no build step; vanilla JS; shared helpers (`PlayerNames`, `PlayerLinks`, `TeamLogos`).
- Never hardcode a season (`tests/test_no_hardcoded_season.py`).
- The current season's player-games CSV lives only in the CI cache; the build runs in CI each round, so the
  current-season files are refreshed there.
- Existing career data fields must keep their meaning; other pages read `player_career_stats.json` and
  `player_index.json`.

## Settled after the builder check

Facts checked in the data, and calls made by Claude (marked *call*):

- **No DNP rows.** The player-games table holds only players who played (minutes > 0); every row counts as a game
  played, in the log, GP, highs and counters.
- **Traded players.** The API gives a traded player one combined season row with a joined code (`IST;LIE`,
  55 such rows today). *Call:* box-score season rows do the same: one row per (player, season), team codes joined
  with `;` in order of first appearance, team names joined with " / ". A (player, season) pair counts as present if
  the career data has any row for that season; present pairs are never touched (no partial-stint filling).
- **Regeneration is from scratch every run.** The pipeline runs `fetch_player_career_stats.py --force` each round,
  which rewrites `player_career_stats.json` from the API alone. `build_player_pages.py` runs after it and
  re-derives every gap row each time, so the merge is idempotent: running it twice gives the same file, and no
  `source: "box"` row is ever duplicated (test this).
- **New players in every surface.** Box-only players go into `player_career_stats.json`, `player_index.json` and
  `search_index.json`, so they link everywhere and are searchable (owner: "include the missing players").
  `image: null` is already handled (388 existing players have no image; the hero falls back to initials). Box
  names are the same `LAST, FIRST` uppercase form as the API's, so `PlayerNames` formats them unchanged.
- **Phase codes** in the data: `RS` (regular season), `TS` (Top 16, older seasons), `PI` (play-in), `PO`
  (playoffs), `FF` (Final Four). 2019-20 has only `RS` (season cancelled). Buckets: Regular season = RS + TS;
  Playoffs = PI + PO; Final Four = FF. *Call:* any other code goes to "All" only and is reported by the build.
- **Replay links are unconditional.** Replay files exist for every gamecode since 2007 (the daily
  `wp_replay_update.yml` job adds current-season games), so every log row links; no per-game existence check.
- **Player codes.** `player_id` matches career codes: in 2007–2011, of the players missing a page, only one has a
  name already in the career data under another code (Milošević, `TGY` vs `THY`). *Call:* the build reports
  players whose normalized name matches an existing career player under a different code, and does not create a
  page for them (it adds their games to the existing code's file instead), since a duplicate page is worse than
  a merged log. Players sharing a name with a different person can't be told apart this way; the report lists
  them for a manual look.
- **Files are committed.** GitHub Pages serves `docs/` as committed; there is no deploy build. The ~3,000
  per-player files are committed like the rest of `docs/data/`; after the first commit, a round changes ~300.

## Left to the builder

Exact file column list and encoding; whether to skip writing unchanged files by hash or by content compare; the
JS module's name and API; card styling within the site's existing card/table styles; how to title-case team names.
