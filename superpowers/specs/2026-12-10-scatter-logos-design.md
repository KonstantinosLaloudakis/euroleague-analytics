# Team logos on the team scatter plots — design (backlog item 13, revised)

Short design for a small change. Approved by the owner on 2026-12-10. Supersedes
`2026-12-10-scatter-labels-design.md` (text labels placed to avoid overlaps), which was built, reviewed, and then
replaced at the owner's request before merge.

## Why

On phones the two team scatter plots (Season Hub power ratings, Game Control "Control vs Drama") either had no
labels or overlapping text labels. A team logo identifies the team by itself, so the chart needs no text at all.

While reviewing, the Hub's corner captions turned out to be wrong: the defense axis is reversed (better defense at
the top), so the top-left corner is good defense / weak offense but was captioned "Offensive", and the bottom-right
is good offense / weak defense but was captioned "Defensive".

## Goals

- Each team is drawn as its logo (64px thumbnail from `docs/logos/64/`) on the same white circle used elsewhere on
  the site, about 24px on desktop and 18px when the plot is narrower than 500px.
- No text labels on these two charts. Tapping/hovering a logo still shows the team's name and numbers; on Game
  Control a tap still opens the team deep-dive.
- Hub corner captions are correct and say what the corner means, two lines each:
  top-right **Elite** / good at both; top-left **Defense-first** / good D, weak O;
  bottom-right **Offense-first** / good O, weak D; bottom-left **Struggling** / weak at both.
- Corner captions on both charts sit just outside the band the teams occupy, so they never cover a logo.

## Non-goals

- Avoiding logo-on-logo overlap in dense clusters (accepted; tap shows the team).
- Other charts.

## Approaches

- **A. Logos replace the dots, no text labels (chosen by the owner).**
- B. Logos plus text labels: says the same thing twice and stays crowded.
- C. Dots and labels, logo only on tap: smallest change, chart looks the same.

## Design

- **Shared helper `docs/chart-logos.js`** (`ChartLogos`, also exported for Node): for a Plotly scatter, adds one
  `layout.images` entry per point (data coordinates, centered on the point), sized in pixels by converting to
  data units from the axis range and plot length; re-sizes when the chart changes size. The trace keeps a white
  circle marker slightly larger than the logo as the backing and as the hover/tap target.
- **Hub:** marker color no longer encodes net rating (the position already does). The "Show Labels" toggle stays
  removed.
- **Game Control:** marker color no longer uses team colors (the logo replaces it). Captions become one line each
  ("High control · High drama", etc.).
- **Captions:** anchored in data coordinates at the extreme team values, pushed outward by the logo radius plus a
  few pixels (top captions above the highest team, bottom captions below the lowest; left captions start at the
  leftmost team, right captions end at the rightmost). Autorange makes room for them.
- `docs/chart-labels.js` and its tests are removed.
