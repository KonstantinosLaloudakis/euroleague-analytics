# Scatter-plot labels that don't overlap — design (backlog item 13)

Short design for a small change. Approved by the owner on 2026-12-10.

## Why

On phones (322px-wide plots) the two team scatter plots are hard to read:

- **Game Control "Control vs Drama"** labels every dot with the full club name: names pile on each other, get cut
  off at the plot edges ("ayern Munich", "Valencia Bas"), and the four corner captions ("High Control / High
  Drama"…) sit on top of dots.
- **Season Hub power ratings** has labels off by default; "Show Labels" turns all 20 three-letter codes on at once,
  and the middle cluster overlaps (MIL/BES/TEL, HTA/BAR).

GCI History has no scatter plot (line charts only), so it is out of scope.

## Goals

- No label overlaps another label, a dot that isn't its own, a corner caption, or the plot edge.
- The most notable teams (furthest from the middle) get labels first.
- Every team stays reachable: tapping any dot shows its name (Plotly's existing hover-on-tap); on Game Control a
  tap still opens the team deep-dive.
- On desktop nearly every dot gets a label.

## Non-goals

- Other charts. Changing what the charts plot, their colors or sizes.

## Approaches

- **A. Collision-aware greedy labeling (chosen).** Sort dots by notability, try each label above, below, right,
  left of its dot, keep the first spot that collides with nothing already placed. Works at any width and labels
  as many as fit.
- **B. Fixed rule** ("top and bottom three on each axis"). Simpler, but still collides in crowded corners and
  under-labels desktop. Ruled out.
- **C. Leader lines / arrows to labels.** Clutter on a small screen. Ruled out.

## Design

- **Shared helper `docs/chart-labels.js`** (`ChartLabels`, also exported for Node):
  - a pure placement function that takes dots and label sizes in pixels plus obstacles and the plot box, and
    returns which labels to show and where;
  - a browser function that, for a Plotly scatter, converts the dots to pixels, measures label text, treats the
    page's own annotations (corner captions) as obstacles, and draws the chosen labels as annotations.
    It re-runs when the chart changes size (phone rotation, window resize).
- **Notability:** distance from the middle of the data, each axis scaled by its range.
- **Game Control:** three-letter codes when the plot is narrower than 500px, full club names otherwise. Corner
  captions are anchored inside the plot corners (as on the Hub) instead of being placed at 95% of the data range.
- **Season Hub:** labels on by default (only those that fit); the "Show Labels" button and its code are removed.

## Left to the builder

- Label padding, and the exact order of positions tried after "above".
