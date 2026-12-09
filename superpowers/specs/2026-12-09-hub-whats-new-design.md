# Season Hub leads with what's new — design

Approved 2026-12-09. Backlog item 5 in `superpowers/ui-ux-backlog.md`.

## Why

The Hub's first screen is an intro paragraph and vanity stats (20 seasons / 5,000+ games / 2M+ events). Returning
visitors want last round's results; newcomers (the site is shared on LinkedIn) should see live basketball, not a
brochure. The best story of each round (e.g. round 14: Hayes-Davis's three with 0:01 left, Valencia 83–86
Panathinaikos) is already computed by the pipeline but never shown here.

## Goals

- Under the header: a results strip for the latest round, then a "Game of the round" card with a data-written headline,
  a small win-probability sparkline, replay link and the round's top performer. Standings tabs follow, unchanged.
- The intro becomes the header subtitle: "Independent analytics for 20 seasons of Euroleague basketball".
- The three stat boxes move to the About page.
- The Hub loads only `highlights.json` (a few KB) for this; no new large downloads.

## Non-goals

- Changing how the game of the round is chosen (highest drama, `calculate_gci.py`).
- Active streaks / milestones (they come later from the player-games table and get their own design).
- Playoff-specific variants beyond hiding gracefully.

## Approaches

- **Pipeline writes a compact "latest round" into `highlights.json` (chosen).** Story rules in Python with tests; the
  page renders.
- **Browser derives it from `game_recaps.json` + `dashboard.json` + `game_winners.json`.** ~1.4MB on the landing page
  and untested rules in page code. Rejected.

## Design

**Pipeline (`export_dashboard_data.py`).** `build_highlights` gains a `game_winners` argument (the parsed
`docs/data/current/game_winners.json`, written earlier in the pipeline by `calculate_game_records.py`; missing → None)
and adds:

- `latest_round`: `{round, games: [{gamecode, home, away, home_score, away_score}]}` for the latest round with games
  in the recaps (same "latest" rule as `top_performers`), in recap order; None if no round has games.
- `game_of_round` (existing keys kept) gains:
  - `wp`: the game-control `wp_curve` (`[[t, home_wp], …]`) downsampled to at most 60 points (keep first and last),
    values rounded to 3 decimals; None if absent.
  - `story`, first rule that applies:
    1. A `game_winners['all']` record with the same season and gamecode →
       `{type: 'winner', player, player_name, team, shot, clock, buzzer}`.
    2. Else the winner's minimum win probability over `wp` is below 0.25 →
       `{type: 'comeback', team: winner, min_wp: <percent, integer>}`.
    3. Else `{type: 'margin', team: winner, margin: |home_score − away_score|}`.
- `safe_build_highlights` / `export_recaps_and_highlights` pass `game_winners` through; any failure still yields the
  all-null file. The committed `docs/data/current/highlights.json` is refreshed with the new keys from current data so
  the Hub shows them before the next CI run.

**Page (`docs/index.html`, new `docs/hub-latest.js`).** A `#hub-latest` section between the header and the tab bar,
rendered from `highlights.json`; each part hides when its data is null.

- Results strip: one compact card per game (logos via `TeamLogos.html(code, {size: 20})`, codes, score, winner's
  score emphasized), horizontally scrollable on small screens, each linking to `recap.html?round={R}&game={gamecode}`;
  a "Full recap →" link to `recap.html?round={R}`. Title "Round {R} results".
- Game of the round card: both logos (28px) and team names with the score; the headline; an inline SVG sparkline of
  the winner's win probability (no charting library), 50% midline; "Replay it →" to
  `replay.html?season={season}&game={gamecode}`; "Top performer:" line from `top_performers.players[0]` (name via
  `PlayerNames`, linked via `PlayerLinks` when available).
- Headline text (JS, from `story`, names via `PlayerNames.short`, teams via `TEAM_NAMES`):
  - winner: `{player} wins it with {a three | a two | a layup} with {clock} left` (clock without a leading zero, e.g.
    `0:01`).
  - comeback: `{Team} came back from a {min_wp}% chance to win`.
  - margin: `{Team} win by {margin}` (`{Team} hold on by {margin}` when margin ≤ 3).
- Header subtitle → "Independent analytics for 20 seasons of Euroleague basketball"; `.hero-intro` and `.hero-stats`
  removed from `index.html`.

**About (`docs/about.html`).** The three stat boxes (same `.hero-stats` markup and styles) at the top of the page
content, under the header.

**Tests.** Python: `latest_round` selection and shape; `wp` downsampling (≤60, endpoints kept, rounding); each `story`
rule and its precedence; null cases; the export passing `game_winners`. Node: headline text for each story type and
shot; sparkline path from a small curve (winner flips home/away); render hides parts with null data. Python page
check: `index.html` has `#hub-latest` and no `hero-stats`; `about.html` has `hero-stats`; `index.html` loads
`hub-latest.js` after `team-logos.js`.

## Left to the builder

- Card styling details within the existing visual language (`.card`, `--bg-card`, borders, Outfit headings).
- Sparkline size (about 160×40 desktop) and whether it sits right of the headline or below it on phones.
