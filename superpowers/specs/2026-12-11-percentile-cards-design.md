# Percentile cards — design

Date: 2026-12-11 · Branch: `feat/percentile-cards` · Feature list item 4

## Intent

Show at a glance where a player's season ranks against other players: "98th percentile in points". It serves two
audiences. Readers get a Basketball-Reference-style summary on every career page and in Compare. The owner gets an
image to post on LinkedIn, where most of the site's visitors come from, on phones.

## Goals

- **Careers:** a percentile card for any season the player has played since 2007-08, defaulting to his latest season.
- **Compare:** the same card for two players, with the bars paired row by row.
- **Two ways to rank (owner decision):**
  - **This season:** against players from the same season. This is the default.
  - **All seasons since 2007-08:** against every qualifying player-season.
- **This season only:** an "Impact" group (RAPM, WPA, TPM per 40, MVP score) and a Guards/Forwards/Centers switch.
- **Download image:** a fixed 1200×1350 PNG, drawn by the page, identical from phone or desktop.

## Non-goals

- Positions for past seasons (the data has none).
- Advanced metrics for past seasons (they exist only for this season).
- Career-wide percentiles (one season at a time).
- Similar-player search.
- Sharing straight to LinkedIn. The image is downloaded, then posted by hand.

## Anti-goals

- **Red/blue "good/bad" colours.** The site's rule is one purple, darker = better (colour batch, backlog 7–10).
- **Misleading ranks:** no rank for someone with too few games, and no shooting rank from a handful of attempts.
- **Heavier pages:** no extra load on Careers or Compare until the card's season file is needed.

## Approaches (owner picked A and 1)

**Where percentiles are calculated**
- **A. Pipeline (picked).**
  - **How it works:** a new step writes one small file per season with every player's numbers and percentiles.
  - **Why:** the rules live in Python with tests, and RAPM/TPM (keyed by name) are matched to player codes there.
  - **Cost:** only this season's file changes each round.
- **B. Browser.**
  - **How it works:** percentiles are computed from the 1.7MB career file.
  - **Why not:** minutes would still have to be added to that file, the rules and name matching would live in page
    code, and all 5,500 seasons would be ranked on every view.

**How the image is made**
- **1. Page draws its own layout with the Canvas API (picked).** A fixed LinkedIn portrait size, no library. It is the
  most code of the three.
- **2. html2canvas screenshot.** Phone presses produce a narrow image, and font handling is uneven.
- **3. SVG converted to PNG.** The font has to be embedded by hand.

## Data

**Source:** the box-score table `data_cache/player_games_{S}.csv`, read with `player_games.DTYPES`. *(My call:* it is
the only source with minutes and attempts for every season. A few values can differ from the official season table
by a game or a decimal, as measured for the game logs.)*

**Season totals:**
- All phases of the season count (regular season, play-in, playoffs, Final Four), like the official season table.
- A traded player gets one combined row; his team is the one from his latest game.

**Stats** (per game unless noted). The key is used in the files, the label on the page:

| Key | Label | Calculation | Better |
|---|---|---|---|
| `min` | Minutes | minutes / gp | higher |
| `pts` | Points | | higher |
| `reb` | Rebounds | | higher |
| `ast` | Assists | | higher |
| `stl` | Steals | | higher |
| `blk` | Blocks | | higher |
| `tov` | Turnovers | | **lower** |
| `fg2_pct` | 2P% | fg2m / fg2a × 100 | higher |
| `fg3_pct` | 3P% | fg3m / fg3a × 100 | higher |
| `ft_pct` | FT% | ftm / fta × 100 | higher |
| `ts_pct` | True shooting | pts / (2 × (fg2a + fg3a + 0.44 × fta)) × 100 | higher |
| `pir` | PIR | | higher |

**Impact** (the current season only, from `docs/data/current/dashboard.json`):

| Key | Label | Source |
|---|---|---|
| `rapm` | RAPM | `rapm[].RAPM` |
| `wpa` | WPA | `player_stats[].wpa` |
| `tpm40` | TPM per 40 | `tpm[].tpm_40` |
| `mvp` | MVP score | `player_stats[].mvp_score` |

- **Matching:** `player_stats` carries `code`. `rapm` and `tpm` carry only `player` names, so they are matched by
  exact name first, then via `fetch_player_career_stats.normalize_name`, then that with all whitespace removed (`ALSTON JR., DERRICK` vs `ALSTON JR. , DERRICK`). Unmatched names are skipped and listed in
  the step's output.
- **Missing values:** a player without a value for an impact metric gets no rank for it (for example `mvp_score` is
  missing under 5 games, and TPM needs 10).
- **Impact peers:** the games-qualified players of the current season who have a value for that metric. A player
  who doesn't qualify on games gets no impact ranks. *(My call.)*

**Who counts as a peer:**
- **Games:** gp ≥ max(5, ceil(season_max_gp / 3)), where season_max_gp is the most games any player has played that
  season. After 15 rounds this is 5, and in a full season about 13.
- **Shooting:** 2P% needs ≥ 1.5 2PA per game, 3P% ≥ 1.0 3PA per game, FT% ≥ 1.0 FTA per game, true shooting
  ≥ 2.0 shot attempts (2PA + 3PA) per game. A player under a limit gets no rank for that stat but still shows his
  value. *(My call on the exact limits.)*
- **This season:** the peers are the qualifying players of the same season.
- **All seasons:** the peers are the qualifying player-seasons of the **completed** seasons 2007-08 to last season,
  each season qualifying by **its own** games threshold and shooting limits (seasons differ in length).
  A current-season player is ranked against that same pool, as if added to it (see Percentile). *(My call:* including the unfinished current season
  would change every past season's ranks each round and rewrite all 20 files weekly.)* The card says "vs 5,148
  seasons, 2007-08 to 2025-26".
- **Position** (current season, This season only): from `player_stats[].position` (Guard, Forward, Center). The
  peers are qualifying players of that position.

**Percentile:** for a player with value x among n peers, including himself: pct = round(100 × (below + 0.5 ×
(equal − 1)) / (n − 1)). Here *below* counts peers with a worse value and *equal* counts peers with the same value,
himself included. For turnovers, "worse" means higher. The best is 100 and the worst 0. With n = 1 the pct is 100.
A player who doesn't qualify on games gets values but no percentiles. A player ranked against a pool he isn't part
of (a current-season player in All seasons mode) is added to it for his own calculation: n becomes the pool size
+ 1 and *equal* includes him, so the same formula and the 0–100 range hold. *(My call.)*

**Files:** `docs/data/percentiles/{S}.json`, one per season (2007 … current). Written with
`build_player_pages._write_if_changed` and sorted, so a second run with the same data changes nothing.

```json
{
  "season": 2026, "label": "2026-27", "min_gp": 5,
  "stats": ["min","pts", "..."], "impact": ["rapm","wpa","tpm40","mvp"],
  "peers": {"season": 241, "all": 5148, "all_range": "2007-08 to 2025-26",
            "position": {"Guard": 92, "Forward": 98, "Center": 51}},
  "players": {
    "003469": {"name": "VEZENKOV, SASHA", "team": "OLY", "gp": 15, "pos": "Forward", "ok": true,
               "v": [26.1, 19.8, "..."], "s": [88, 98, "..."], "a": [80, 97, "..."], "p": [85, 99, "..."],
               "iv": [2.1, 785.8, 18.0, 95.4], "is": [90, 100, 97, 100], "ip": [92, 100, 98, 100]}
  }
}
```

- **Arrays:** `v` holds the values, `s` the season ranks, `a` the all-seasons ranks and `p` the position ranks,
  aligned with `stats`. `iv`, `is` and `ip` are the same for the impact metrics, aligned with `impact`.
- **Null:** marks "no rank" or "no value".
- **Only in the current season's file:** `impact`, `iv`, `is`, `ip`, `pos`, `p` and `peers.position`.
- **Not qualified:** `ok: false` marks a player who doesn't qualify on games. His `s`, `a` and `p` are all null.
- **Numbers:** rounded to 1 decimal, percentiles as integers.

**Size:** about 300 players per season, around 100KB raw and 25KB downloaded. Each round only the current season's
file changes.

**Pipeline:**
- **Script:** a new `build_percentiles.py` (logic in `percentiles.py`).
- **Where it runs:** in the visualization phase, right after `('Dashboard Export', 'export_dashboard_data.py')`,
  because it reads `dashboard.json`. Like the other steps there, a failure doesn't block the data commit.
- **CI:** it already commits `docs/data/`.
- **No dashboard yet:** if `dashboard.json` is missing or for another season, the current file is written without
  the impact and position parts.

## Careers page

- **Where:** a card right under the player's header (`.hero-card`), above the season table.
- **Loading:** it loads `data/percentiles/{S}.json` for the selected season. The player's seasons come from the data
  the page already has.
- **Header:**
  - The title "Percentiles", then a season picker (his seasons, latest first) and the mode switch [This season |
    All seasons since 2007-08].
  - The peer line, e.g. "vs 241 players with 5+ games · [All | Forwards]". The position switch shows only for the
    current season in This season mode, labelled by his position.
- **Each row:** label, value, a bar whose width is the percentile, and the percentile number.
  - The bar is filled with the site's one-hue purple scale, darker for higher: `HeatShade.scale` in
    `docs/heat-shade.js` (the shared helper from the colour batch). The canvas uses the same ramp with literal
    colours, since it can't read CSS variables.
  - Rows without a rank show the value and "–" with no bar. A small note explains: "Too few attempts to rank".
- **Impact group:** below a divider labelled "Impact · this season only", for the current season in This season mode.
- **Too few games:** "Too few games to rank: 3 of 5 needed". The values still show, and no bars.
- **Errors:** a player missing from the file (no box-score games that season) hides the card. If the file fails to
  load, the card shows the shared error box (`ErrorState`) with Reload.
- **Footer:** the "Download image" button and "Euroleague Analytics · since 2007-08".
- **Phones:** the card fits 390px without sideways scrolling. Label and value sit on one line, and the bar and
  number on the next if needed.

## Compare page

- **Where:** a "Percentiles" section after the tale of the tape, using the same season file(s).
- **Layout:**
  - Each player has his own season picker. The mode switch is shared.
  - Each stat row shows two bars, one per player, in Compare's existing player colours (`lastTeamInk`). Those colours
    say who, not how good, so they are not the value scale.
  - The impact group shows only when both selected seasons are the current season in This season mode.
- **Download:** a two-player image.

## The image

- **Size:** a 1200×1350 PNG drawn on a `<canvas>` with the Canvas 2D API, no library.
- **Look:** dark site background. Top: team logo (original `docs/logos/{CODE}.png`, same origin, so it doesn't taint
  the canvas), full player name, season label, and the peer line.
- **Rows:** all stat rows with the same bars and purple scale. Impact rows when shown. Footer: "Euroleague Analytics
  · since 2007-08" and the site address.
- **No player photo:** the photo comes from another site and would block the download.
- **Fonts:** drawing waits for `document.fonts.ready` and uses the site fonts (Outfit for titles, Inter for text).
- **File name:** `{surname}-{season-label}-percentiles.png`, lowercase ASCII, e.g. `vezenkov-2026-27-percentiles.png`.
  Compare: `{surnameA}-vs-{surnameB}-percentiles.png`.
- **Compare image:** same size, both names at the top in their colours, and paired bars.
- **What it shows:** the image reflects the mode, season(s) and position switch currently selected.

## Tests

- **Python:**
  - season totals (traded player, all phases)
  - games threshold
  - shooting limits
  - percentile formula: ties, n = 1, turnovers reversed
  - completed-seasons pool
  - impact name matching, including the normalized fallback and unmatched names
  - file shape and the current-season-only keys
  - stable second run
  - dashboard missing
- **JS:** row building from a file entry (values, ranks, nulls), peer-line text, mode/position switching, and the
  file name builder.
- **Browser check:** Careers and Compare at 390px and 1280px, the downloaded PNG opened and looked at, and an old
  season with no impact or position.

## Left to the builder

- Module and function names, beyond the files named here.
- Exact spacing and typography of the card and the image, within the site's styles.
- How the season picker and switches are built, matching existing controls.
- Whether Compare's section reuses the Careers card renderer.

## Docs

`docs/about.html` (a short section), `CLAUDE.md` (key data files, Phase 3), `superpowers/feature-ideas.md` (item 4
done at merge).
