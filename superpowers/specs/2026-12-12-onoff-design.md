# On/Off (WOWY): design

Date: 2026-12-12. Feature-ideas item 5. Owner's picks: approved 2026-12-12 ("go with your picks").

## Why

The site's identity is "Basketball Reference for Euroleague". On/off and with-or-without-you (WOWY) splits are a
staple of reference sites: how did a team play with a player on the floor versus off it, and how does that change
with or without a given teammate or opponent? Nothing on the site answers that today. Lineups shows 5-man and
2-man units with minimum-possession thresholds; RAPM gives one number per player. Visitors (mostly on phones,
arriving from LinkedIn) should be able to open a player and see the split, then narrow it with a teammate or
opponent and share the link.

## Goals

- A new page **`onoff.html`** ("On/Off", in the Players menu after Careers) for one player in one season.
- **Seasons:** 2024-25, 2025-26 and the current season — the three with 5-man lineup data
  (`data_cache/pbp_lineups_{S}.csv`, S = 2024, 2025, 2026). Older seasons are a later item in
  `superpowers/feature-ideas.md` ("On/off for older seasons").
- **What it shows (first version):**
  1. **On vs off** for the player's team: minutes, possessions, offensive rating, defensive rating, net rating
     (points per 100 possessions), with the player on the court and off it, and the on-minus-off difference.
  2. **With / without filters:** up to three other players, each a teammate or an opponent, each set to
     "with" (on the court) or "without" (off the court). The on/off table recomputes for the stints that satisfy
     every filter. Example: Vezenkov on/off *with* Fournier, *without* the opposing centre.
  3. **The player's per-100 box line** in each split where he is on the court: PTS, REB, AST, STL, BLK, TOV
     per 100 team possessions, and FG%, 3P%, FT% with makes/attempts.
- **Sharing:** the URL carries the state: `onoff.html?code=003469&season=2026&f=CODE:with,CODE:without`.
  Opening that URL shows the same view.
- **Entry points:** Careers (`player.html`) links "On/off" for players with at least one covered season;
  the On/Off page has its own player search (same search data as the nav) and a season picker.
- **Default view** (no `code`): the current season's MVP #1 from `highlights.json`, like other pages' topical
  defaults.
- Small samples are shown, not hidden, but flagged: under 100 possessions in a split, the numbers get a muted
  "small sample" note. A split with 0 possessions shows "—".

## Non-goals

- Shot charts per split (needs every shot matched to the 10 players on court — later).
- Seasons before 2024-25.
- Garbage-time filtering (feature-ideas item 6).
- Changing the existing Lineups page or RAPM.

## Anti-goals

- Numbers that disagree with the site's own Lineups page for the same stints. On/off uses the same stint and
  possession logic (`lineup_utils.extract_stints`, possessions = FGA + 0.44·FTA + TO − OREB per stint, divided by
  two per team as in `calculate_lineups.py`).
- A page that is unusable on a phone. The on/off table and filters must work at 390px without sideways page scroll.

## Constraints

- Static site, no build step: computation happens in the browser over a per-season data file.
- Data files must stay small enough for phones: target ≤ 800 KB gzip per season (see Calculation rules → Size).
- Python pipeline: a new script runs in `refresh_all.py` after `calculate_lineups.py`; `--commit` stages its output
  folder. Scripts never hardcode a season year (`tests/test_no_hardcoded_season.py`); seasons come from
  `season_config.py` and the lineup caches present.
- Player identity: PBP rows carry `PLAYER_ID` like `P000898`; career codes are the same digits without `P`
  (`docs/data/players/000898.json`). Lineup columns list names as "SURNAME, FIRST"; the builder maps names to
  codes per season from the event rows of the same team.
- Shared front-end helpers: names via `PlayerNames`, links via `PlayerLinks`, team logos via `TeamLogos`, errors
  via `ErrorState`, "last updated" via `updated-stamp.js`, nav via `nav.js` (`NAV_GROUPS`), header
  `header.page-head`. Text ≥ 11px; tap targets ≥ 44px on phones; phone breakpoint `max-width: 640px`.
- Update `docs/about.html` (a section for On/Off), `CLAUDE.md` (pages list, key data files) and mark item 5 done in
  `superpowers/feature-ideas.md` with the merge commit.

## Approaches

1. **Precompute stints, filter in the browser (chosen).** The pipeline writes one file per season with every
   stint: game, the two teams, the five players of each side, points for each side, possessions, seconds, and
   per-player box counts for events in that stint. The page sums stints that match the player and filters.
   Any combination of up to three filters works, and numbers match Lineups by construction.
2. **Precompute every on/off and with/without split.** Fast to load per player, but the combinations explode
   (each player × up to three others × with/without × teammate/opponent); only single-player on/off would be
   feasible, which drops the WOWY half of the feature.
3. **Per-team files instead of per-season.** Smaller downloads per view, but opponent filters need the other
   team's stints, which are the same stints anyway; per-season files are simpler and still small.

## Data file (decided)

`docs/data/onoff/{S}.json`, column-major like the Game Finder files:

- `season`, `games` (count), `players`: array of `{code, name, team}` (name in the API's "SURNAME, FIRST" form,
  formatted on the page by `PlayerNames`), indexed by position.
- `stints`: arrays of equal length — `g` (game code), `ta`/`tb` (team codes), `a`/`b` (five player indexes each),
  `pa`/`pb` (points), `poss` (combined possessions as `extract_stints` returns them), `sec` (stint seconds).
- `box`: per stint, a sparse list of `[playerIndex, statIndex, count]` for that stint's events, with a fixed
  `stats` key list (`2PM`, `2PA`, `3PM`, `3PA`, `FTM`, `FTA`, `OREB`, `DREB`, `AST`, `STL`, `BLK`, `TOV`).
- `index.json` in the same folder: the seasons available and, per player code, the seasons he has stints in
  (used by Careers to decide whether to show the "On/off" link).

## Calculation rules (settled after the builder check — my calls)

- **Seasons and labels:** `S` is the season's start year, as everywhere on the site: `2024` = 2024-25,
  `2025` = 2025-26, `2026` = 2026-27 (`seasonLabel` in `docs/constants.js`). `?season=2026` means 2026-27.
- **Stints:** exactly what `lineup_utils.extract_stints` returns: a new stint whenever any of the 10 players changes
  (it compares the full `(lineup_a, lineup_b)` pair on every row); stints under 1 possession are dropped and others
  are stored with `max(poss, 1)`, as Lineups does. Do not change `extract_stints`.
- **Possessions:** a split's team possessions = sum of the stored `poss` of its stints ÷ 2, the same method as
  `calculate_lineups.py`. "Matches Lineups" means: for a 5-man unit, summing that unit's stints gives Lineups'
  `poss`, `ortg` and `drtg` exactly. A test checks this on real data.
- **Sides:** a stint is stored once with `ta`/`tb`. For a player on `tb`, the page swaps sides (points for =
  `pb`, against = `pa`).
- **Team per stint:** a player's team is the side he is on in that stint. A player who changed teams mid-season
  has stints for both; the page shows a team picker for that season (default: the team with more of his
  possessions) and computes on/off for the chosen team only.
- **On / off:** "on" = the chosen team's stints with the player on the court; "off" = the chosen team's stints with
  him off the court, **only in games where he played at least one stint** (games he missed entirely are excluded,
  so injuries don't inflate "off"). Filters apply to both sides equally: a stint counts only if every filter holds
  (filter player on court for "with", off court for "without"; teammates are checked on the chosen team's side,
  opponents on the other side).
- **Filter candidates:** only players who share at least one stint with the target in that season (teammates on
  his team, opponents faced). The target can't be a filter; a player can appear only once; at most three filters.
  The URL parser ignores malformed or unknown `f=` entries and caps at three.
- **Box line:** only for "on" splits. Per 100 = count ÷ (sum of `poss` ÷ 2 over the counted stints) × 100.
  Team events without a player (team rebounds, team turnovers) are not in `box` but still count in possessions,
  as today. Shooting: makes/attempts from the made and missed shot rows.
- **Player identity:** codes come from `PLAYER_ID` on event rows (any game of the season, same team). A player who
  appears in lineups but never in an event row for that team falls back to a name match in
  `docs/data/current/player_index.json`; if that also fails he is kept with `code: null` (shown as plain text, still
  filterable, never linked). Two players on one team with the same lineup name: resolve per game from that game's
  event rows; log any that stay ambiguous.
- **Empty cases:** a split with 0 possessions shows "—" in every cell; under 100 possessions the split is marked
  "small sample". If the target has no stints in the chosen season the page says so and offers the seasons he has.
- **Default view:** `highlights.json` MVP #1 for the current season; if missing (early season), the player with the
  most possessions in the latest season file.
- **Careers link:** in the player hero next to the existing links, shown only when `docs/data/onoff/index.json`
  lists the player; if that file fails to load, no link (no error shown).
- **Size:** measure. Target ≤ 800 KB gzip per season file (GitHub Pages serves gzip). If over, first shorten keys and
  drop `sec` precision to whole seconds; if still over, split `box` into a separate `{S}-box.json` loaded on demand.

## What's left to the builder

- Stint seconds from `MARKERTIME`/`PERIOD` (10-minute quarters, 5-minute overtimes).
- Exact PBP play-type to stat mapping (missed shots are `2FGA`/`3FGA`/`FTA` rows, made are `2FGM`/`3FGM`/`FTM`;
  `D`/`O` rebounds, `AS`, `ST`, `TO`, `FV` blocks) — verify against a known box score.
- Page layout details within the constraints above; reuse the Lineups and Compare page styles.
- How the player search is built (reuse the nav search index).
