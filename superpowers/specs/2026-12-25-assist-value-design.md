# Where assists land

Approved by the owner on 2026-12-25 ("go with your picks and merge when clean"). Idea 6 of the owner's list of nine, on the Playmaking page (`network.html`).

## Why

The page counts who assists whom, this season only. It does not say what kind of shot the assists lead to. Probe, every season since 2007-08:

- 89-96% of assists can be matched to a basket (most of the rest led to free throws), and every matched basket to its spot in the shot data.
- 2025-26, expected points (xPTS, what an average player scores from there) of an assisted basket: rim 1.55, corner three 1.23, other three 1.06, mid-range 0.91; all 1.23, baskets without an assist 1.11.
- Players differ: 2025-26 (70 players with 60+) from 1.09 to 1.38; the spread is twice the noise. Nearly all of it is the share at the rim (correlation 0.87).
- It is not the passer alone. Season to season the number (against the league's) correlates 0.47 for passers who stay with a club and 0.31 for those who move (85 pairs, finished seasons); it follows what the same scorers usually get from others (0.67).
- Assists times value ranks players like the plain count (0.99): no total.

## The numbers

- **One matching rule**, `scouting.assisted`'s: an AS of the same team within 3 rows after the basket, before another basket, else the row just before it by another player and not already used; file order; each assist once. It moves to a function that returns the pairs;
  `scouting.assisted` uses it and its results (`data_cache/roles_*.json`) do not change by a byte. `export_dashboard_data.link_assists` and `build_assist_network` go, with `assist_network.json`.
- A pair whose passer is the scorer (feed error, about 130 in all seasons) or has no code has no known passer: it is left out here (the Scouting Report still counts the basket as assisted).
- Zones, from the prepared shots of Shot Quality: `rim`, `mid`, and threes split into `corner` and `above` (sector). Expected points = `xpts` with the stored constants. A matched basket without a shot row (shot file behind the play-by-play) counts as an assist
  but has no zone; it must not shift shares.
- **Listed**: 60 matched assists in a season; while the season is being played 60 x (most games by a team) / 38, at least 20.
- **League** per season: assisted baskets by zone with their expected points, baskets by zone (so the share assisted), expected points of baskets without an assist.
- **Lasting** (About only): correlation of (expected points per assisted basket - league) between consecutive finished seasons, both with 60+, for passers with one same club in both and for those with another club.

## Data

`docs/data/assists/{S}.json` for every season with games and `index.json`; compact; written only when bytes change. By `build_assists.py`, Phase 2, after `build_possession_starts.py` (needs the stored xPTS constants and the shot files); numbers in `assists.py`, no I/O.
Default run = current season and index, `--all` = every season (stored constants; local). A season file: `season`, `min`, `league`, `names`, `teams` `{CODE: {players: gp, pairs: [passer, scorer, rim, corner, above, mid, unknown zone, threes]}}`, `players` (listed: clubs, zones, exp),
the club's line (zones, exp, also a club's assists by passers not listed). Player codes without the leading P. The builder of the page decides the exact shape; it is described in the script's docstring and CLAUDE.md. A completed season without play-by-play, shots or box scores exits 1 with
nothing written; the current season only warns and keeps its files (also when an unforeseen error comes up), as `build_possession_starts.py` does. No current season yet (rollover): the page opens on the latest season with a file.

## The page

- A **Season** menu on top for the whole page: team grid (the clubs of that season), diagram, tables, new card. `?season=2019&team=OLY`; without `season` the latest. Changing season keeps the club when it played, else opens the first; the present default (standings leader) stays for the latest season.
- **Where assists land**, a new card after the diagram: tabs Players / Teams. Columns: AST (matched assists), Rim, Corner 3, Other 3, Mid-range (shares), Expected points. Sortable, opens on Expected points (high first). Above it one sentence from the data:
  "In 2025-26 an assisted basket came from a spot worth 1.23 points on average; a basket without an assist, 1.11." and a league row to compare with. The zone names carry their worth ("rim 1.55") in the league part.
- Under it, short: what expected points are; only passes that became baskets are recorded, so a pass that led to a miss counts nowhere and this is not a measure of passing quality; teammates shape the number; who is listed; shot spots were recorded differently in older seasons, so
  compare within a season; link to About.
- **Player detail** (click in the diagram): Top targets get where the assists landed, as counts ("81: 43 rim, 9 corner 3, ..."), and the player's own line. The ribbon tooltip gets the same counts in place of 2PT / 3PT only if it stays short. The diagram looks as before.
- The two league tables keep their contents and get the season; they must equal today's for 2026-27.
- 360 px: no sideways page scroll, new text at least 12 px, tap targets 44 px.

Words: "expected points per assisted basket", "where assists land". Never "passing quality", "best passer", "creates better shots", never a total value, no claim of cause.

## About, CLAUDE.md

About: the Playmaking entry updated and a section (`#assists`): matching, zones, expected points, what is not seen, who is listed, lasting figures and those of the latest finished season; a test checks them and skips once a later season is finished. CLAUDE.md: new entry, pipeline list, pages line,
rollover (update the About figures), `roles` and `assists` share the rule. `superpowers/feature-ideas.md`: done.

## Left out

Careers pages, eras compared, colouring the diagram by value, totals, passes that led to free throws or misses.
