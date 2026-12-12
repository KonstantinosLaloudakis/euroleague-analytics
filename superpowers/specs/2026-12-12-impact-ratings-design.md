# All-time impact ratings: design

Date: 2026-12-12. Branch: `feat/impact-ratings`.

## Intent

The site calls itself "Basketball Reference for Euroleague", but it can't answer "who has been the best player
since 2007-08?". Its impact numbers (RAPM, TPM, WIR) cover the current season only. The lineup rebuild
(`208dc002`) gave us 10-man stints for every season since 2007-08, so an adjusted plus-minus can now run on all 20
seasons. This project turns that into:

- an **impact rating** for every player-season: box-score-informed RAPM, net points per 100 possessions, plus its
  offensive and defensive halves;
- a **3-season rating**: the same regression pooled over a season and the two before it, steadier than one season;
- a value number, **wins added**: impact above replacement level, turned into wins, summed per season and per
  career.

The audience is mostly on phones, through LinkedIn links. A leaderboard of greats has to look believable to a
Euroleague fan at a glance, so validation matters as much as the code.

## Decisions made by the user (2026-12-12)

1. **Replace the current-season RAPM.** The Players page RAPM tab and the percentile cards' impact rank use the
   new pipeline's current-season numbers. One RAPM on the whole site. This season's values shift when it ships.
2. **Single-season and 3-season ratings**, with a toggle on the page.
3. **A new "Greatest Players" page under History** (career wins added, best seasons, best 3-season peaks, a season
   browser) **plus an impact-by-season chart on each Careers page.**
4. Merge and push when the final review is clean.

## Goals

- Every season 2007-08 to the current one gets single-season ratings. Every season from 2009-10 gets a 3-season
  rating (window ending at that season; 2007-08 and 2008-09 get shorter windows, see below).
- Ratings are keyed by player code, so they link straight to Careers pages.
- Career wins added, best single seasons and best 3-season peaks, all-time.
- CI refreshes only the current season (and the 3-season window ending at it); past seasons are built locally once
  and committed, like lineups.

## Non-goals

- No new data fetching. Inputs are files we already have.
- No change to TPM, WIR, WPA or MVP numbers.
- No garbage-time filter (separate backlog item; it would later feed in here).
- No positions or role groups.
- No shot-quality work (that's the next project, idea 2).

## Anti-goals (failure even if it works)

- A leaderboard a fan laughs at: e.g. a bench player with 300 possessions in the career top 10, or all-time greats
  (Spanoulis, Diamantidis, Navarro, Llull, Mike James, De Colo, Sloukas, Vesely) missing from the career top 30.
  Qualifying thresholds and the replacement level exist to stop this.
- Two different current-season RAPM numbers on the site.
- A page that is slow or unreadable on a phone (no table wider than the screen without its own scroll; first view
  loads one small file).
- Presenting wins added as exact. It's an estimate; the About section says how it's built and what it misses.

## Inputs

- `docs/data/onoff/{S}.json`, every season: `players` (`code`, `name`), `stints` column-major (`g` gamecode, `ta`
  / `tb` team codes, `a` / `b` index lists into `players`, `pa` / `pb` points, `poss`, `sec`). Side A is **not**
  reliably the home team in older seasons (the home map comes from `games_{S}.csv`, which exists locally only for
  2024–2026).
- `data_cache/player_games_{S}.csv`, every season (read with `player_games.DTYPES`): per player per game `team`,
  `home`, `phase`, `minutes`, `pts`, `fg2m/a`, `fg3m/a`, `ftm/a`, `oreb`, `dreb`, `ast`, `stl`, `tov`, `blk`,
  `player_id` (= career code), `player_name`. The home team of each game comes from here
  (`home == True` row's `team`).
- All phases count (regular season `RS`, Top 16 `TS` in the seasons that had one, play-in `PI`, playoffs `PO`,
  Final Four `FF`). No logic may assume a phase exists only in one season. Playoff possessions are priced at the
  regular-season points-per-win rate; that's intended.

## Method

Reuse the current `calculate_rapm.py` method, moved into a pure module and keyed by code:

1. **Design matrix** from stints: +1 for side A's five, −1 for side B's five, one home-court column (+1 if side A
   is the home team, −1 if side B, from `player_games`). Target: margin per 100 possessions; weight: possessions.
   The O/D split matrix the same way as today (two rows per stint).
2. **Pass 1**: ridge with alpha 100, as today, to get noisy targets.
3. **Box prior**: per-minute box features (the current `BOX_FEATURES` list: pts, ast, orb, drb, stl, blk, tov,
   fga per minute and TS%) from `player_games` for the same season(s); a ridge (alpha 10) predicts pass-1 RAPM
   from them; players under 50 box minutes get prior 0.
4. **Pass 2**: informed ridge (RidgeCV over the current alpha list) centred on the prior. Same for O/D.
5. **3-season ratings** run the identical procedure on the pooled stints and pooled box minutes of seasons S−2..S.
   For 2007-08 the window is just 2007-08, for 2008-09 it's 2007-08 and 2008-09; mark those `window: 1` / `2`.

Outputs per player-season: `rapm`, `orapm`, `drapm`, `rapm_basic`, `prior`, `poss` (on-court possessions),
`min` (official box minutes), `team` (team with most minutes; list all teams if more than one), `gp`.

### Wins added

- **Points per win** comes from the data: regress team-season (wins − games/2) on team-season total point
  differential over all seasons (regular season only, so schedules are comparable), no intercept; the slope is
  wins per point, its inverse is points per win. Store both in `index.json` with the fit's R² and sample size.
- **Replacement level**: the possession-weighted mean single-season rating of players outside each team's top 10
  by minutes that season (the end of the bench), pooled over all seasons. One constant, stored in `index.json`.
  Expected around −1 to −3 per 100 (shrinkage pulls bench players toward their prior). If the measured value lands
  outside −0.5 to −5, the build uses a fixed −2.0 instead, stores `replacement_source: "fallback"` plus the
  measured value in `index.json`, and the builder reports it. The build never stops on this.
- **Wins added for a player-season** = (rating − replacement) × poss / 100 / points per win. A rating is net
  points per 100 of his team's possessions while he's on court, and the five on-court ratings add up to the
  lineup's expected margin, so (rating − replacement) × poss / 100 is points above a replacement player over his
  minutes. `poss` is his on-court possessions from the stints (the same unit the regression weights by).
- Check, reported, not a gate: correlation across team-seasons between Σ wins added over a team's players and the
  team's actual (wins − games / 2).
- Single-season wins added uses single-season ratings. Career wins added = sum of single-season wins added.
- **3-season windows** are ranked by 3-season rating (with the 1,500-possession floor). Each window also carries
  `wins_3` = the sum of the single-season wins added over the window's seasons, shown next to the rating.
- Negative seasons count (a player below replacement loses value), as in VORP.

### Qualifying

- Season leaderboards: at least 500 on-court possessions in that season (current season: scaled by games played
  so far, never below 150).
- 3-season leaderboards: at least 1,500 possessions in the window.
- Career leaderboard: at least 3 qualifying seasons. All players still get numbers on Careers pages.

If the anti-goal check fails, the builder may tune, in this order, with each change and its reason recorded:
the qualifying thresholds, the RidgeCV alpha grid, the prior model (its alpha and features). The ranking key
(wins added) and the method's shape stay; no per-player adjustments ever. If the check still fails after that,
ship anyway and report the misses to the user with a diagnosis.

## Outputs

`docs/data/impact/`:

- `{S}.json` per season: one row per player (code, name, team(s), gp, min, poss, single-season rapm/orapm/drapm,
  rapm_basic, prior, wins added; 3-season rapm/orapm/drapm and window poss, window size). Small enough for a
  phone; round to 2 decimals.
- `index.json`: seasons list, constants (replacement level, points-per-win fit, thresholds), all-time lists (career
  wins added top 100, best single seasons top 100, best 3-season peaks top 100 — one entry per player, his best
  window, plus an "all windows" top 100), build date.
- `players.json`: per career code, the per-season series (season, team, poss, rapm, orapm, drapm, 3-season rapm,
  wins added) plus career wins added and all-time rank. For the Careers chart.

Current-season replacement for the old RAPM: `calculate_rapm.py` keeps writing `rapm_ratings{suffix}.json` with
the same fields the site reads today (`player` name, `team`, `RAPM`, `ORAPM`, `DRAPM`, `RAPM_basic`, `prior`,
`est_minutes`, `possessions`, `RAPM_Rank`), plus `code`, but computed by the new module from the current season's
on/off stints, single-season, box prior from `player_games`. Field mapping: `player` = the `player_games`
`player_name` (same "SURNAME, FIRST" format as today), `team` = the team with most minutes this season,
`est_minutes` = official box minutes (rounded), `possessions` = on-court possessions. It keeps the
`MIN_MINUTES = 200` filter, now on official minutes, and drops the standings team whitelist (on/off stints hold only
Euroleague teams). `export_dashboard_data.py`, `players.js` and `visualize_rapm.py` need no field changes;
`percentiles.py` matches by `code` when present, by name otherwise.

### Pipeline

- New `impact.py` (pure: matrices, box features, two-pass fit, wins-added conversion; unit-tested on synthetic
  stints) and `build_impact.py` (I/O: reads inputs, writes `docs/data/impact/`).
- `build_impact.py` with no flags rebuilds the current season's file, the 3-season window ending at it, then
  `index.json` and `players.json` from all season files on disk. `--all` rebuilds every season (local only). The
  constants (replacement level, points per win) are computed in `--all` and read from `index.json` otherwise.
- `refresh_all.py`: `calculate_rapm.py` moves after `build_onoff.py` (it now reads on/off stints);
  `build_impact.py` runs right after it. Its outputs join the auto-commit list.

## Site

### Greatest Players page (`greatest.html`, `greatest.js`, pure helpers in `greatest-core.js`)

Under History in `nav.js`. Phone first. Three views (tabs or a segmented control):

1. **Career**: wins added, career impact (possession-weighted single-season rating), peak 3-season rating,
   seasons, possessions. Sortable. Default sort wins added.
2. **Best seasons**: single-season / 3-season toggle; the top 100 player-seasons (single) or player peaks (3-season).
3. **By season**: pick a season (newest first), single / 3-season toggle, the full qualifying leaderboard with O/D.

Every name links via `PlayerLinks`, names via `PlayerNames`, logos via `TeamLogos`. A one-paragraph explainer at
the top links to the About section. Loads `index.json` first; `{S}.json` only when "By season" opens.

### Careers page

An "Impact" card on `player.html`: bars per season (single-season rating, possession-weighted opacity or a
low-sample marker under the season threshold) with a single / 3-season toggle, and a line "Wins added +X.X (#N
all-time) · peak 3-season +Y.Y (S1–S3)". Hidden for players with no rows. Reads `players.json` (lazy-loaded,
like the Big Moments line).

### Players page

The RAPM tab keeps its look; a line under it links to Greatest Players for other seasons.

### About

A new `#impact` section: what RAPM is, the box prior, the 3-season window, wins added and replacement level in
plain words, the constants with their values, and the limits (no garbage-time filter, lineup coverage per season
~90–98% of game time, 2007-10 minute-only clocks barely matter here because stints are weighted by possessions).
Note that the current-season RAPM changed method on the ship date.

## Validation (the builder reports these)

- Synthetic test: stints generated from known player ratings recover them (correlation > 0.9).
- Current season: new vs old RAPM correlation and the biggest movers, reported (not a gate).
- Team check per season: Σ wins added by team vs actual wins (correlation reported).
- Anti-goal check: the named greats appear in the career top 30; no career top-30 player under 3,000 career
  possessions. Report the career top 30 and best-seasons top 20 to the user at the end.
- Build time for `--all` and for the default CI run (CI target: under 2 minutes).

## Left to the builder

- Exact wins-added formula derived from the regression units (documented in `impact.py`).
- Chart rendering (inline SVG, as elsewhere), table layout, colours from the site's palette.
- File-size tactics (column-major rows if a season file exceeds ~150 KB gzip).
- Whether `calculate_rapm.py` becomes a thin wrapper or is folded into `build_impact.py`, as long as
  `rapm_ratings{suffix}.json` keeps its fields and filename.
