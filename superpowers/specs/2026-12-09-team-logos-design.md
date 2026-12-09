# Team logos — design

Approved 2026-12-09. Backlog item 6 in `superpowers/ui-ux-backlog.md`, and item 8 where the same elements are touched.

## Why

`docs/logos/` holds 306 club logos (every club since 2007; all 51 codes in `docs/constants.js` covered), but the site
shows colored three-letter text badges. Logos make tables and cards scannable for casual visitors. Team names written in
team colors are hard to read on the dark background (item 8); once a logo carries the team's identity, the text can be
neutral.

## Goals

- Logos instead of text badges everywhere a team badge is drawn today: Season Hub standings, Oracle forecast and player
  table (`season.js`), team picker (`team.js`), recap cards (`recap.js`), H2H team cards (`h2h.js`), Player Stats
  (`players.js`, `players.html`), MVP (`mvp.js`, `mvp.html`), Playmaking (`network.js`, `network.html`).
- Small images: pages never load the original logos (up to 512px, ~80KB each).
- Neutral text color wherever a logo now sits next to the team name or code.

## Non-goals

- H2H team `<select>` dropdowns (options can't show images).
- Series page (already uses logos), Plotly charts, Python-generated PNG charts.
- Other uses of team colors (chart lines, borders, probability tiles).

## Approaches

- **64px thumbnails + one shared helper (chosen).** A script writes `docs/logos/64/{CODE}.png` (64×64, transparent,
  centered, optimized); `docs/team-logos.js` renders every logo, with today's badge as fallback.
- **Originals with `width`/`height`.** No build step, but ~1.5MB of images for one standings table. Rejected.
- **Inline CSS sprite sheet.** Fewest requests, but awkward to regenerate per season and hard to fall back per team.
  Rejected.

## Design

- `make_logo_thumbs.py` (repo root): for every `docs/logos/*.png`, fit inside 64×64 preserving aspect ratio, center on a
  transparent canvas, save `docs/logos/64/{CODE}.png` optimized. Idempotent; skips thumbnails newer than their source.
  Season rollover step 4 (new teams) gets "run `make_logo_thumbs.py` after adding a logo".
- `docs/team-logos.js`, same module shape as `player-links.js` (one browser global `TeamLogos`; Node exports a factory):
  `TeamLogos.html(code, { size = 20 } = {})` returns
  `<span class="team-logo-wrap" title="{Full name}"><img class="team-logo" src="logos/64/{CODE}.png" width="{size}" height="{size}" alt="{Full name}" loading="lazy" onerror="this.parentNode.classList.add('no-logo')"><span class="team-badge" style="background:{color};color:{onColor}">{CODE}</span></span>`.
  CSS: the badge is hidden unless the wrapper has `.no-logo`; then the image is hidden. Names come from `TEAM_NAMES`,
  colors from `getTeamColor` / `teamOnColor` (constants.js). Codes and names are HTML-escaped.
- Sizes: 20px in tables and cards, 16px in dense tables (Player Stats, MVP, Playmaking, the Season Hub player table),
  28px in the team picker and H2H team cards.
- Neutral text (`var(--text-primary)`) for the team name/code next to a logo in recap cards, H2H team titles and team
  picker chips (they use `teamInk` today). Team-color accents that are not text (borders, bars) stay.
- Tests: Python — every `TEAM_NAMES` code has `docs/logos/64/{CODE}.png` at 64×64; no `class="team-badge` markup left
  in `docs/*.js` / `docs/*.html` outside `team-logos.js` and `style.css`; every page whose JS calls `TeamLogos.` loads
  `team-logos.js` after `constants.js`. Node — `html()` output (src, size, alt/title name, escaping, fallback badge
  colors, unknown code falls back to the code as name).

## Left to the builder

- Exact vertical alignment and spacing of logos next to names.
- Whether a table column header ("Team") needs width tweaks after codes become logos.
