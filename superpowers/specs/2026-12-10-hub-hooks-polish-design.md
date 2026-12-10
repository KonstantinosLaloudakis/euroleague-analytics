# Hub hooks polish (small change)

Follow-up to `2026-12-10-round-hooks-design.md`. Approved by the owner on 2026-12-10 from a screenshot review: the three
Hub cards read like a plain list; the achievement doesn't stand out in a screenshot.

## Changes

1. **The achievement is the headline.** In Milestones and Hot streaks, the achievement text ("1,000 points",
   "12 from 4,000 points", "11 straight 15+ PIR games", "a three in all 15 games") is bold and `var(--accent-purple)`;
   the name stays normal weight in the primary text colour. In On this day, the stat line ("34 pts 16 reb 1 ast") is
   bold, primary colour.
2. **Team logos instead of team codes** in Milestones and Hot streaks: `TeamLogos.html(code, { size: 18 })` before the
   name, replacing the grey code. Same white-circle look as the rest of the site.
3. **Current total after each Coming-up line** (owner decision, replacing the progress bar): a muted
   `<span class="hub-hook-count">3,988 / 4,000</span>` (current total = value − gap, thousands separators) after the
   achievement, in `var(--text-secondary)`, smaller than the line, `white-space: nowrap`. Why: Coming up only lists
   players within about one game of the milestone, so a bar was always 95–100% full and read as an underline. The data
   keeps its `step` field (1000/500/500/100/100); the page no longer needs it.
4. **Names look clickable:** player links in the three cards get an underline on hover and focus (no colour change at
   rest).
5. **Quieter footer:** the "Euroleague Analytics" footer drops to `.65rem`. It stays at `var(--text-secondary)` without
   the extra opacity, so it remains readable (the site's readable-grey rule from the colour batch).
6. **Final score in On this day:** each game line ends with the score from the player's team's side, linked to Replay:
   `Partizan 98–89 Anadolu Efes` (en dash), using the club names from `TEAM_NAMES` (owner's choice: codes are cryptic for most readers; the code is the fallback when a name is missing). The year becomes a small muted tag before the name. Data gains `team_pts` and `opp_pts`
   on each On-this-day game (from the box-score columns of the same names).

New line shapes:

```
[logo] M. Wright  1,000 points
[logo] S. Vezenkov  12 from 4,000 points
       ███████████████████████████░
[logo] S. Vezenkov  11 straight 15+ PIR games
[2009] A. Maric  34 pts 16 reb 1 ast  · Partizan 93–92 Anadolu Efes
```

## Approaches

One sensible way: extend the two JSON files by three fields (`step`, `team_pts`, `opp_pts`) and update `hub-hooks.js`
and the inline styles. Working out the step in the page was ruled out (it would duplicate the Python step table).

## Non-goals

Uneven card heights stay equalized (the owner agreed). No change to which lines are chosen.
