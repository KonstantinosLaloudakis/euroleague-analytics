# Coach Rotation Heatmaps Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A season Rotation heatmap card on the Team page, for every season since 2007-08.

**Architecture:** pure `rotation.team_heat(games)` summarises per-game rotation dicts; `build_rotations.py` writes
`docs/data/rotations/teams/{S}.json` from the per-game files on disk; `docs/rotation-heat-core.js` (pure, node-tested)
prepares rows; `team.js` draws an inline-SVG grid.

**Tech Stack:** Python 3 (pipeline), vanilla JS + inline SVG, pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-20-rotation-heatmaps-design.md`

## Global Constraints

- Input: per-game files `docs/data/rotations/{S}/{gc}.json` = `{gc, ta, tb, len, approx, gt, players: [{code, name, t:
  'a'|'b', st, sec, pm, iv: [[start, end, pm]...]}]}` (seconds elapsed from tip-off; `ta` home).
- Output `docs/data/rotations/teams/{S}.json` (compact UTF-8, written only when bytes change):
  `{"season": S, "teams": {"<CODE>": {"games": int, "players": [{"code": str|null, "name": str, "gp": int, "gs": int,
  "mpg": float (1 dp), "heat": [40 ints 0–100]}]}}}`.
  - A team's `games` = its charted games (files where it is `ta` or `tb`).
  - Player identity within a team = code, else name. `gp` = files where the player is listed for that team;
    `gs` = those with `st` 1; `mpg` = Σ sec / gp / 60.
  - `heat[m]` (m = 0…39) = round(100 × games with the player on court at second 60·m + 30 / team games); on court =
    some `iv` with start ≤ t < end.
  - Players ordered by `mpg` desc, then `gp` desc, then name.
- Summaries are written for every season directory on disk with ≥1 game file; a `teams/{S}.json` for a season with no
  game files is removed. `docs/data/rotations/index.json` keeps its current shape (`{"seasons": [...]}`) and must not list
  `teams`.
- No hardcoded season years in scripts. Names via `PlayerNames`, links via `PlayerLinks`, logos via `TeamLogos`.
- Phones at 390 px: no horizontal page scroll.

## Review Focus

1. A player traded mid-season: appears under each team with that team's games only.
2. A player listed for a game but with 0 seconds: counts in gp (as in the box score), adds nothing to heat.
3. Seasons 2007–2010 (`approx`): included as is; the card notes approximate times.
4. A team code with no data for the chosen season (e.g. a team new this season): picker lists only seasons with data;
   no data at all → card hidden.
5. Switching team or season quickly: no stale grid (sequence guard like the Pace card's `dataset.team` check).

---

### Task 1: `team_heat` and the season summary files

**Files:**
- Modify: `rotation.py` (add `team_heat(games) -> dict`), `build_rotations.py` (write `teams/{S}.json` after the
  per-season builds, from files on disk; keep `index.json` seasons-only), `CLAUDE.md` (the `docs/data/rotations/` Key
  Data Files bullet gains the teams summary)
- Test: `tests/test_rotation.py`, `tests/test_build_rotations.py`

**Interfaces:**
- Produces: `team_heat(games: list[dict]) -> {"<CODE>": {"games", "players"}}` (the `teams` value of the output);
  `build()` report gains `teams_written`, `teams_unchanged`.

- [ ] **Step 1: Failing tests:** two synthetic games for team X (one as `ta`, one as `tb`): heat at minute 0 = 100 for
  a starter in both, 50 for one in one; a run ending at 1230 does not count minute index 20 (its sample second is 1230; end is
  exclusive) while a run starting at 1230 does — assert both; gp/gs/mpg; ordering; traded player under two teams; 0-second player counted in gp.
  Build test: summary written for a season dir, idempotent second run, `index.json` unchanged shape, stale
  `teams/{S}.json` removed when its season has no game files.
- [ ] **Step 2: Run** — fails. **Step 3: Implement.**
- [ ] **Step 4: Run** the full pytest suite; then generate the summaries for all 20 seasons from the committed game
  files (`build_rotations.py --cache-dir` pointing at a directory with no lineup CSVs builds only summaries — check
  that path works, or add a `--teams-only` flag) and spot-check OLY 2025 (starters near 100 at minute 0).
- [ ] **Step 5: Commit** code + tests + CLAUDE.md, then the generated `docs/data/rotations/teams/` separately.

### Task 2: Team page card

**Files:**
- Create: `docs/rotation-heat-core.js`, `tests/js/rotation-heat-core.test.js`
- Modify: `docs/team.html` (card `<div class="stat-card" id="rotation-heat-card" style="margin-bottom:1rem" hidden>`
  right after the Pace card; scripts `player-links.js` if missing and `rotation-heat-core.js` before `team.js`),
  `docs/team.js` (`renderRotationHeat(teamCode)` called from `renderDeepDive` next to `renderPaceCard`, not awaited),
  `docs/about.html` (Team page entry: what a cell means, regulation minutes only, all phases, GP/GS/MPG, under-3-games
  toggle, approximate for 2007-08 to 2010-11)

**Interfaces:**
- Consumes: Task 1 files and `docs/data/rotations/index.json`.
- Produces (UMD like `docs/twins-core.js`: `window.RotationHeat` + `module.exports`):
  - `rows(summary, code, {all}) -> [{code, name, gp, gs, mpg, heat}]` (gp ≥ 3 unless `all`; order kept; `[]` when
    the team is absent) and `hiddenCount(summary, code) -> int`.
  - `cellText(name, minute, pct) -> "<short name> · minute 23 · on court in 72% of games"` (minute 1-based).
  - `quarterOf(m) -> 1..4`.

- [ ] **Step 1: Failing node tests** for each function (filter at gp 3, order preserved, hidden count, text, quarters).
- [ ] **Step 2: Run** — fails.
- [ ] **Step 3: Implement** the core, then the card: title "Rotation", season `<select>` (seasons from `index.json`,
  newest first, kept only where the team appears — load each season summary lazily on select; default newest with the
  team), explainer line, "Approximate times" note for 2007–2010, an SVG grid (row label via `PlayerLinks.link`, 40
  cells, fill = `teamInk(code)` with opacity pct/100, empty cells a faint neutral, quarter separators, header Q1–Q4),
  GP/GS/MPG columns, a "Show all (n)" toggle, and a tap/hover readout line (`aria-live="polite"`) plus `<title>` per
  cell. Card hidden when the team has no season with data.
- [ ] **Step 4: Run** `node --test tests/js/*.test.js` and the full pytest suite. Browser check (local server over
  `docs/`): OLY current season, a past season via the picker, show-all toggle, tap readout, a 2008 season (approx
  note), fast team switching, 390 px with no horizontal scroll.
- [ ] **Step 5: Commit** JS, test, HTML, About.
