# Game Finder — design

Date: 2026-12-09. Status: draft for owner approval.
Builds on: the player-games table (`data_cache/player_games_{S}.csv`) and `build_player_pages.py` (merged to `main`).

## Why

"Has anyone ever…?" is the question a Basketball Reference-style site exists to answer, and it makes shareable
posts (the owner shares the site on LinkedIn). The player-games table now holds every player's box score for every
game since 2007-08 (~110k rows), so any single-game question can be answered in the browser.

## Goals

Answer questions about single player-games, such as:

1. "Who has scored 30+ points in a Final Four game?"
2. "Every 20-point, 10-rebound game against Real Madrid since 2015"
3. "Games with 10+ assists off the bench"
4. "Most 25-point games by a player in the playoffs"

- Filter by any number of stat conditions (≥ or ≤), plus season range, phase, opponent, the player's team,
  home/away, win/loss, starter/bench and an optional single player.
- Two result views: **Games** (one row per matching game) and **Players** (count of matching games per player).
- Every search is encoded in the page URL, so a link reproduces it exactly.

## Non-goals (owner decision: later, as their own features)

- Team games ("teams that scored 110+ and lost") — needs a team-game table.
- Streaks and spans ("5 straight 20-point games") — different logic and screen.
- Season totals or career queries (Records covers bests; Careers covers one player).

## Anti-goals

- A page that downloads many megabytes before the first result, or freezes the browser while filtering.
- A link that opens a different search than the one that was shared.
- Results that disagree with career pages (same codes, same games).

## Approaches considered

- **A. One data file per season** (chosen by the owner). `docs/data/finder/{S}.json`, compact column arrays.
  Past seasons never change, so browsers cache them; each round rewrites only the current season's file
  (~100 KB compressed). An all-seasons search downloads ~1.3 MB compressed the first time.
- *Rejected:* B. one combined file — the whole ~11 MB file would be rewritten in git every round (repo grows ~11 MB a
  week) and every visitor would re-download it after each round.
- *Rejected:* C. a database engine in the browser (DuckDB-WASM) — a 10 MB+ download before the first search, far
  more machinery than these filters need; filtering 110k rows in a plain JS loop takes well under a second.

## Design

### Data (pipeline)

`build_player_pages.py` gains a second output, written in the same run from the same alias-remapped games frame (so
player codes always match career pages):

- `docs/data/finder/{S}.json` for every season in the table: `{"season": S, "cols": [...], "data": [[col0 values],
  [col1 values], ...]}` — column-major arrays, one entry per player-game. Columns: player code, gamecode, date,
  phase, round, team, opp, home, won, starter, minutes, pts, fg2m, fg2a, fg3m, fg3a, ftm, fta, oreb, dreb, reb, ast,
  stl, tov, blk, pf, pir, plus_minus, team_pts, opp_pts. Booleans 1/0; minutes as whole seconds (integer).
  Exact column names and order are the builder's call; they are listed once in the file (`cols`).
- `docs/data/finder/players.json`: `{code: name}` for every player code that appears in any season file (names in
  the career data's `LAST, FIRST` form, formatted on the page by `PlayerNames`).
- `docs/data/finder/index.json`: the list of available seasons (so the page never hardcodes a season) and the
  current season.
- Same write-if-changed rule as the game files, and the same missing-CSV guard (the build already refuses to run if
  a completed season's CSV is missing). Byte-identical output on reruns.

### Page: `docs/finder.html` + `docs/finder.js` (+ pure module `docs/finder-core.js`)

Nav: History group, "Game Finder", next to All-Time Records (`NAV_GROUPS` in `docs/nav.js`).

```
Game Finder
Every player box score since 2007-08
┌ Search ──────────────────────────────────────────────────────────────┐
│ Seasons [2007-08 ▾] to [2026-27 ▾]   Phase [Any ▾]   Player [search…] │
│ Team [Any ▾]  Opponent [Any ▾]  Home/Away [Any ▾]  Result [Any ▾]     │
│ Role [Any ▾]   □ Double-double  □ Triple-double                       │
│ Conditions:  [PTS ▾] [≥ ▾] [30]  ✕                                     │
│              [REB ▾] [≥ ▾] [10]  ✕      + Add condition               │
│ Examples: 40-point games · Final Four 30+ · Triple-doubles · ...      │
└──────────────────────────────────────────────────────────────────────┘
143 games by 97 players                         [ Games | Players ]
┌──────────────────────────────────────────────────────────────────────┐
│ Date        Player          Team  Opp      Res       MIN  PTS REB ... │
│ 3 Dec 2026  Moses Wright    MIL   @ PAN    W 95-91   31:24 29  8      │
└──────────────────────────────────────────────────────────────────────┘
```

- **Stats available in conditions:** PTS, REB, OREB, DREB, AST, STL, BLK, TOV, PF, PIR, 3PM, 3PA, 2PM, 2PA, FTM, FTA,
  MIN, +/-. Comparator ≥ or ≤. Up to 6 conditions. Double-double / triple-double toggles count two / three of
  PTS, REB, AST, STL, BLK at 10+.
- **Phase:** a multi-select of the five phases in the data: Regular season (`RS`), Top 16 (`TS`, older seasons),
  Play-in (`PI`), Playoffs (`PO`), Final Four (`FF`); none checked = any phase. *Call:* finer than the career-page
  buckets, because Finder questions often target one phase ("30+ in a Final Four") or a postseason mix; an example
  search for "playoff" questions checks Play-in + Playoffs + Final Four. The URL stores the set.
- **Team / Opponent:** codes that appear in the loaded seasons, shown with logos (`TeamLogos`) and names; old clubs
  without a logo show the code badge.
- **Player:** optional, chosen with the same name matching as the nav search (`PlayerNames.matches` over
  `players.json`).
- **Games view:** columns Date (Replay link), Player (career-page link via `PlayerLinks`/code), Team, Opp ("@" when
  away), Result, Role (GS ✓), MIN (mm:ss), and PTS, REB, AST, STL, BLK, 3PM, PIR, +/-; every column sortable;
  default sort by the first condition's stat, highest first (date, newest first, when there are no conditions).
  Show 100 rows, with "Show more".
- **Players view:** player, games matching, first and last match date, best value of the first condition's stat;
  sorted by games matching. Clicking a player sets the Player filter and switches to Games.
- **Summary line:** "N games by M players" (and "No games match" with the search kept on screen).
- **URL:** all filters, the view and the sort in the query string; opening a URL restores the full search and runs it.
  Unknown or invalid parameters are ignored, never an error.
- **Loading:** fetch only the seasons in the chosen range, in parallel; show progress ("Loading 12 of 20 seasons");
  cache loaded seasons in memory for later searches. Filtering runs on Search (button or Enter), not on every key.
- **Opening the page with no URL query:** run a topical default (backlog item 2's rule: pages never open empty):
  current season, PTS ≥ 30, Games view.
- **Examples:** 4–6 one-click example searches (e.g. 40-point games all-time, 30+ in a Final Four, triple-doubles,
  10+ assists off the bench, most 25-point playoff games → Players view).
- Phones: the search form stacks; result tables scroll sideways inside their card; the page must not.

### Logic module (testable)

`docs/finder-core.js` (browser global + Node export, like `career-games.js`): decode a season file, apply filters,
group by player, sort, and encode/decode the URL query. Node tests cover each filter, the DD/TD rules, phase
buckets, ≥/≤, the empty result, sorting, grouping, and URL round-trips (encode → decode gives the same search;
junk parameters ignored).

## Constraints

- Static site, no build step, vanilla JS; shared helpers (`PlayerNames`, `PlayerLinks`, `TeamLogos`, `nav.js`).
- Never hardcode a season (`tests/test_no_hardcoded_season.py`; the season list comes from `finder/index.json`).
- New page follows the compact header (`tests/test_page_header.py`) and nav (`tests/test_nav_pages.py`) rules.
- About page describes the Game Finder (owner's standing rule); the feature list marks item 2 done.

## Settled after the builder check

Facts checked in the data, and calls made by Claude (marked *call*):

- **No DNP rows**: the table holds only players with minutes > 0. **+/- exists for every season** (0 nulls in
  2007–2026), as do PTS/REB/AST/PIR/MIN; no null rules needed. *Call:* minutes are stored as seconds rounded to the
  nearest second; a MIN condition compares in minutes (seconds / 60).
- **Team = the game-level `team` column**, so a traded player's games count for the team he played for that night.
- **Seasons** are start years (`2025` = 2025-26), labelled with the same rule as `season_config.season_label`
  ("2025-26"); the current season comes from `finder/index.json`.
- **Replay links are unconditional**: replay files exist for every game since 2007 (same rule as career pages).
- *Call:* **default search fallback**: if "current season, PTS ≥ 30" finds fewer than 10 games (early season), the
  default uses the previous season instead, so the page never opens near-empty.
- *Call:* **Players view's stat column**: best value of the first condition's stat (highest for ≥, lowest for ≤);
  with no conditions it shows the best PTS.
- *Call:* **condition cap**: 6 conditions in the form; the URL decoder keeps the first 6 valid ones and ignores the
  rest.
- **Docs to update**: `docs/about.html`, and item 2 in `superpowers/feature-ideas.md` (Done section, as items 0–1).

## Left to the builder

Exact column encoding and names in the season files; the URL parameter names; the example searches' exact list;
the form's styling within the site's card/table styles; whether filtering runs in chunks to keep the page
responsive (required only if a full all-seasons search takes over ~200 ms on a mid-range phone).
