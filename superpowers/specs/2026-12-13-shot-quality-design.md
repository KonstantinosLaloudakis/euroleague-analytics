# Shot quality (expected points): design

Date: 2026-12-13. Branch: `feat/shot-quality`.

## Intent

Second half of the "bigger analytics" pick (after all-time impact ratings). We have about 600,000 field-goal
attempts since 2007-08 with court coordinates (99.8% of shots). Turn them into **expected points (xPTS)** per shot
from location, so the site can separate "takes good shots" from "makes hard shots", show which defences force bad
shots versus which got lucky, and show how the league's shot diet changed since 2007.

The feed has no defender positions, so this is **shot-location quality**, never "shot difficulty" or "contest
quality". That wording is an anti-goal if broken. Audience: fans on phones via LinkedIn.

## Decisions made by the user (2026-12-13)

1. **Location only**: the model uses distance, angle and shot value, with a separate baseline per season. No
   fast-break / second-chance context (those flags only exist from about 2016-17).
2. **A new "Shot Quality" page under Players** with a season picker (every season since 2007-08) plus a line on each
   Careers page.
3. **Include team defence**: quality of shots allowed vs opponents' actual points on them.
4. Merge and push when the final review is clean.

## Goals

- xPTS for every field-goal attempt since 2007-08.
- Per player-season and career: attempts, points, xPTS, **shot quality** (xPTS per shot) and **shot-making**
  (points minus xPTS, per shot).
- Per team-season: offence (shots taken) and defence (shots allowed), same measures.
- League trend by season: xPTS and points per shot, three-point attempt share, share of shots at the rim / mid-range
  / three.
- All-time lists: career shot-making, best shot-making seasons, best shot-quality seasons.
- CI refreshes only the current season; past seasons are built locally once and committed (as with impact).

## Non-goals

- No free throws (field goals only; and-ones are not credited to the shot).
- No defender, shot-clock, assist or play-type modelling.
- No change to the existing Shot Lab page beyond a link to the new page.
- No new fetching.

## Anti-goals

- Calling it shot difficulty or contest quality.
- False precision: shot-making from 40 shots presented as skill. Thresholds and a stated year-to-year stability
  number stop this.
- An unreadable phone table (ranked-by number off screen — the lesson from Greatest Players).

## Inputs

- `shot_data_{S}_{S}.csv` at the repo root for every season (2007–2025 tracked; the current season is fetched by
  `fetch_shot_data.py` in Phase 1 and lives in the CI cache). Columns used: `Season, Phase, Gamecode, TEAM,
  ID_PLAYER, PLAYER, ID_ACTION, POINTS, COORD_X, COORD_Y`. Coordinates are centimetres with the basket at (0, 0)
  (median three-point distance about 732 cm).
- Player code = `ID_PLAYER` with the leading `P` removed (matches `player_games.player_id`, hence Careers pages, for
  every player checked). Team codes match `player_games.team`.
- Opponent of each shot: the other team in that game, from `data_cache/player_games_{S}.csv` (two teams per
  gamecode).
- Field-goal actions: made = `2FGM`, `3FGM`, `LAYUPMD`, `DUNK`; missed = `2FGA`, `3FGA`, `2FGAB`, `3FGAB`, `LAYUPATT`
  (`AB` = blocked, counts as a miss). Value = 3 for `3FG*`, else 2. Reuse `lineup_utils.FGA_TYPES` for the set.
- All phases count.

## Method

- **Features**: shot value (2/3), distance d = hypot(x, y) in cm, angle sector (corner vs above the break for
  threes; for twos, left / middle / right). The builder picks bin edges (suggestion: 30 cm distance bins to 900 cm,
  one bin beyond) and documents them.
- **Unreliable locations** (rule below, under "Settled after the builder check") use the season's average make rate
  for that shot value instead of a location bin. Count them per season in the validation report.
- **Rates**: for each season, the make rate per (value, sector, distance bin), shrunk toward the all-seasons rate for
  the same bin (empirical Bayes; prior weight k shots, builder picks k, suggestion 100). xPTS = rate × value. Each
  season's expectation is therefore "the league that season, from that spot", which keeps eras comparable (the
  three-point line moved from 6.25 m to 6.75 m in 2010-11; distance + value bins absorb it).
- **All-seasons bin rates** are constants computed by `--all` and stored; the CI default run reads them.

### Measures

- Shot quality = Σ xPTS / FGA. Shot-making = (Σ points − Σ xPTS) / FGA. Also store totals (points above expected).
- Qualifying: player-season ≥ 150 FGA (current season scaled by games played, minimum 50); career ≥ 1,000 FGA and
  ≥ 3 seasons. Teams always qualify.
- **Stability check**, reported and quoted on About: correlation of player shot-making between consecutive seasons
  (both ≥ 150 FGA), and the same for shot quality.

## Outputs

`docs/data/shots/` (new folder, distinct from Shot Lab's data):

- `{S}.json`: players (code, name, team(s), fga, pts, xpts, quality, making, three-point share, rim share, q flag),
  teams (code, offence {fga, pts, xpts, quality, making}, defence {same, for shots allowed}), league row (fga, pts per
  shot, xpts per shot, shares by zone).
- `index.json`: seasons, constants (bin edges, k, thresholds, all-seasons rates, stability numbers), league trend
  (one row per season), all-time lists top 100 (career shot-making, best making seasons, best quality seasons), build
  date.
- `players.json`: per career code, career fga, quality, making, points above expected, rank among qualifiers, and
  per-season series (s, fga, quality, making) for the Careers line.

### Pipeline

- `shot_quality.py` (pure: classification, binning, shrinkage, aggregation; unit-tested) and `build_shot_quality.py`
  (I/O). Default run: current season file, then `index.json` and `players.json` from all season files on disk. `--all`
  recomputes the all-seasons rates and every season (local only). Missing current-season shot file: exit 0, write
  nothing.
- `refresh_all.py`: Phase 2, after `build_impact.py`. Its folder joins the auto-commit list.

## Site

### Shot Quality page (`shotquality.html`, `shotquality.js`, pure helpers in `shotquality-core.js`)

Under Players in `nav.js`. Phone first: the rank, the player and the number the table is ranked by are visible at
390 px without horizontal scrolling. Views:

1. **Players**: season picker (newest first, plus "Career"), sortable by shot-making (default), shot quality,
   attempts, points above expected.
2. **Teams**: offence and defence for the picked season. Defence reads as "opponents made X more/fewer points per
   shot than their shot locations predicted".
3. **League**: inline SVG trend lines since 2007-08 (xPTS and points per shot; three-point share; rim / mid / three
   shares).

Names via `PlayerNames`, links via `PlayerLinks`, logos via `TeamLogos`, signed numbers with a real minus. A short
explainer links About.

### Careers

One line in the hero (like Big Moments): "Shot-making +0.06 pts/shot above expected (#N since 2007-08) · shot quality
1.04 xPTS/shot". Hidden when no data; silent on fetch failure.

### Shot Lab

One link to the new page.

### About

A `#shot-quality` section: what xPTS is, location-only and per-season baseline, no defender data, the stability
numbers, thresholds, unreliable-location handling.

## Validation (the builder reports)

- Calibration: per season Σ xPTS vs Σ points (should be close by construction); per bin, predicted vs actual on held
  out seasons (fit on others) for a reality check.
- Stability numbers above.
- Top 20 career shot-makers and the bottom 10; top shot-quality teams and defences per season for 2 recent seasons.
- Count of unreliable-location shots per season.
- File sizes (KiB, gzip -9) and wall times.

## Settled after the builder check (controller's calls, 2026-12-13)

- **Action types vary by era** (2025 has only `2FGM/2FGA/3FGM/3FGA`; 2010 has all nine). Zones therefore come from
  distance only: **rim** = twos with d ≤ 150 cm, **mid-range** = other twos, **three** = threes.
- **Unreliable locations use the season's line**: line = 625 cm for seasons ≤ 2009, 675 cm from 2010. A three under
  (line − 50 cm) or a two over (line + 75 cm) is unreliable; so is a three at exactly (0, 0).
- **Ranks**: career and season ranks ("#N since 2007-08") are by **points above expected** (total, Σ points − Σ
  xPTS) among qualifiers, so low-volume outliers can't top them; per-shot shot-making is shown beside it and is the
  page's default sort only within qualifiers. Careers line: "Shot-making +0.06 pts/shot · +180 points above expected
  (#N since 2007-08) · shot quality 1.04 xPTS/shot".
- **players.json** holds every player with ≥ 100 career FGA; only qualifiers get a rank. Under 100 FGA, the Careers
  line is hidden; 100+ but not qualifying, it shows without a rank.
- **Traded players**: one row per player-season with all his shots, `teams` listed most attempts first; the team
  views use each shot's own `TEAM` and opponent.
- **Current season**: the scaled threshold only, no extra flag.
- **Default CI run** keeps the stored constants (bin rates, k, edges) and stability numbers from the last `--all`;
  it rebuilds the current season file, the league trend and the all-time lists from the season files on disk.

## Left to the builder

- Exact bin edges, sectors and k (documented, reported).
- Column-major files if a season file exceeds ~150 KiB gzip.
- Chart and table rendering.
