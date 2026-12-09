# Season Hub "What's New" Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The Season Hub opens with the latest round's results and a "Game of the round" card; the vanity stats move
to About.

**Architecture:** `export_dashboard_data.build_highlights` adds `latest_round` and enriches `game_of_round` with `wp`
and `story` in `highlights.json`; a new `docs/hub-latest.js` renders them into `#hub-latest` on `index.html`.

**Tech Stack:** Python 3 (pytest), vanilla JS (`node --test`), inline SVG.

**Spec:** `superpowers/specs/2026-12-09-hub-whats-new-design.md`

## Global Constraints

- `highlights.json` new keys exactly as the spec's Design section: `latest_round {round, games[{gamecode, home, away,
  home_score, away_score}]}`; `game_of_round.wp` (≤ 60 points, first and last kept, values rounded to 3 decimals);
  `game_of_round.story` with types `winner {player, player_name, team, shot, clock, buzzer}`, `comeback {team,
  min_wp}` (integer percent, threshold: winner's minimum WP < 0.25), `margin {team, margin}`; precedence winner →
  comeback → margin. Any section that can't be computed is None; `safe_build_highlights` never raises.
- `wp_curve` points are `[t, home_wp]`; the winner's WP is `home_wp` if the winner is home, else `1 − home_wp`.
- Headline text: winner `{PlayerNames.short(player_name)} wins it with {a three|a two|a layup} with {clock} left`
  (shot `3PT`/`2PT`/`Layup`; clock `00:01` → `0:01`); comeback `{TEAM_NAMES[team]} came back from a {min_wp}% chance to
  win`; margin `{TEAM_NAMES[team]} win by {m}`, or `hold on by {m}` when m ≤ 3.
- Links: game card → `recap.html?round={R}&game={gamecode}`; "Full recap →" → `recap.html?round={R}`; "Replay it →" →
  `replay.html?season={season}&game={gamecode}`.
- Header subtitle on `index.html`: `Independent analytics for 20 seasons of Euroleague basketball`.
- The Hub must not fetch `game_recaps.json`, `game_winners.json` or `comebacks.json`.
- Work in worktree `C:/Users/klalo/PycharmProjects/pythonProject/.claude/worktrees/compact-header`, branch
  `feat/hub-whats-new`. Python `../../../.venv/Scripts/python.exe`; tests `… -m pytest tests/ -q` and
  `node --test tests/js/*.test.js`. Never bare `git stash`.

## Review Focus

1. **No game-winning shot and no comeback** (a blowout game of the round): margin headline, no crash. Pinned by
   `test_story_margin` (Task 1) and `margin headline` (Task 2).
2. **`highlights.json` from before this change** (no `latest_round`, no `story`/`wp`) — the live site until CI runs:
   the Hub hides those parts and the standings still render. Pinned by `render hides missing parts` (Task 2).
3. **Round 1 / preseason** (no played round): `latest_round` None, section hidden. Pinned by
   `test_latest_round_none_without_games` (Task 1).
4. **Phone width 390px**: the strip scrolls inside itself, no page-level horizontal scroll. Checked in Task 3.
5. **The game of the round is away-team win** (PAN at PAM): sparkline and comeback use the away team's WP. Pinned by
   `test_story_comeback_away_winner` (Task 1) and `sparkline flips for away winner` (Task 2).

---

### Task 1: Pipeline — latest round, story and WP in highlights.json

**Files:**
- Modify: `export_dashboard_data.py` (`build_highlights` ~:108, `safe_build_highlights` ~:59,
  `export_recaps_and_highlights` ~:77, its call ~:3788 loads `docs/data/current/game_winners.json` with the existing
  `load_json` helper)
- Modify: `docs/data/current/highlights.json` (refreshed with the new keys from current data, see Step 5)
- Test: `tests/test_highlights.py`

**Interfaces:**
- Produces (module-level helpers in `export_dashboard_data.py`, used by `build_highlights`):
  - `build_latest_round(recaps: dict) -> dict | None`
  - `downsample_wp(curve: list | None, max_points: int = 60) -> list | None`
  - `build_game_story(gor: dict, wp: list | None, game_winners: dict | None, season: int) -> dict | None`
  - `build_highlights(..., season, round_num, game_winners=None)` — keyword with default so existing callers/tests
    keep working; output gains `latest_round`; `game_of_round` gains `wp` and `story`.

- [ ] **Step 1: Write the failing tests** in `tests/test_highlights.py` (reuse `_call`):
  `test_latest_round_picks_latest_played` (rounds {'13': [g], '14': [g1, g2], '15': []} → round 14, two games with the
  five keys from recap fields `gameCode/home/away/homePts/awayPts`), `test_latest_round_none_without_games`,
  `test_downsample_keeps_endpoints_and_caps` (200 points → ≤ 60, first/last equal input's, values rounded to 3),
  `test_story_winner` (game_winners `all` has season/gamecode match → type winner with the listed keys),
  `test_story_winner_beats_comeback` (both apply → winner), `test_story_comeback_away_winner` (away winner, home_wp
  peaks at 0.9 → winner min WP 0.1 → `{type: 'comeback', team: away, min_wp: 10}`), `test_story_margin` (no winner
  record, winner min WP 0.4 → margin), `test_game_of_round_keeps_existing_keys`, `test_export_passes_game_winners`
  (extend the existing export test so the written highlights include `story`).

- [ ] **Step 2: Run to verify they fail** — `../../../.venv/Scripts/python.exe -m pytest tests/test_highlights.py -q`;
  expected: failures on the new tests (ImportError / missing keys).

- [ ] **Step 3: Implement** the helpers and wire `game_winners` through.

- [ ] **Step 4: Run tests** — the file, then the full suite; expected: all pass.

- [ ] **Step 5: Refresh the committed highlights.json** with a one-off (not committed) script: load the current
  `docs/data/current/highlights.json`, `game_recaps.json`, `game_winners.json` and `dashboard.json`
  (`game_control.game_of_round`), compute `latest_round`, `wp`, `story` with the new helpers, add them to the existing
  object (other keys unchanged), write it back with the same `json.dump(..., ensure_ascii=False,
  separators=(',', ':'))`. Expected for current data: `latest_round.round == 14` with 10 games; story type `winner`,
  player_name `HAYES-DAVIS, NIGEL`, shot `3PT`, clock `00:01`.

- [ ] **Step 6: Commit**

```bash
git add export_dashboard_data.py tests/test_highlights.py docs/data/current/highlights.json superpowers/specs/2026-12-09-hub-whats-new-design.md superpowers/plans/2026-12-09-hub-whats-new.md
git commit -m "feat: latest round and game-of-the-round story in highlights.json"
```

---

### Task 2: Season Hub section and About stats

**Files:**
- Create: `docs/hub-latest.js` (IIFE, browser global `HubLatest`, Node export of pure functions — module shape of
  `docs/player-links.js`)
- Modify: `docs/index.html` (subtitle; remove `.hero-intro` / `.hero-stats`; add `<section id="hub-latest"></section>`
  between the header and the tab bar; load `hub-latest.js` after `team-logos.js` and `player-links.js`; section CSS in
  the page `<style>`), `docs/season.js` only if it references removed elements, `docs/about.html` (stat boxes under the
  header), `docs/style.css` only if `.hero-*` rules need adjusting for About
- Test: `tests/js/hub-latest.test.js`, `tests/test_hub_page.py`

**Interfaces:**
- Consumes: Task 1's `highlights.json` keys; `TeamLogos.html`, `PlayerNames.short`, `PlayerLinks.link` (when
  loaded), `TEAM_NAMES`.
- Produces (Node exports): `storyText(story, { names, short }) -> string | null`,
  `sparklinePath(wp, { width, height, winnerIsHome }) -> string` (SVG path `d`, x from t∈[0,1], y from the winner's WP,
  1.0 at top), `renderHubLatest(highlights, deps) -> string` (HTML; empty string when nothing to show). Browser: on
  DOMContentLoaded fetch `data/current/highlights.json` and fill `#hub-latest` (hidden on fetch error).

- [ ] **Step 1: Write the failing tests.**
  `tests/js/hub-latest.test.js`: `winner headline` (3PT/2PT/Layup, clock `00:01` → `0:01`), `comeback headline`,
  `margin headline` (m=2 → "hold on by 2", m=12 → "win by 12"), `sparkline flips for away winner` (wp
  `[[0,0.9],[1,0.2]]`, winnerIsHome false → first point near the bottom, last near the top), `render hides missing
  parts` (no `latest_round` and no `story` → no results strip and no headline, no throw), `render links` (recap and
  replay URLs per Global Constraints).
  `tests/test_hub_page.py`: `index.html` has `id="hub-latest"`, no `hero-stats`/`hero-intro`, the new subtitle, and
  loads `hub-latest.js` after `team-logos.js`; `about.html` contains `hero-stats`; no page script under `docs/` that
  `index.html` loads fetches `game_recaps.json`, `game_winners.json` or `comebacks.json`.

- [ ] **Step 2: Run to verify they fail** (`node --test tests/js/hub-latest.test.js`,
  `../../../.venv/Scripts/python.exe -m pytest tests/test_hub_page.py -q`).

- [ ] **Step 3: Implement** `hub-latest.js`, the `index.html` changes and the About stat boxes.

- [ ] **Step 4: Run all tests** (pytest + node); expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add docs/ tests/js/hub-latest.test.js tests/test_hub_page.py
git commit -m "feat: Season Hub opens with the latest round and the game of the round"
```

---

### Task 3: Visual check, About page note, backlog

Controller (browser): serve `docs/` on 8765; screenshot `index.html` at 1440 and 390 (first screen), `about.html`; check
Review Focus 2 by temporarily loading the page with the old `highlights.json` (git show `main:docs/data/current/
highlights.json`) via request interception; confirm the Hub requests no recaps/winners/comebacks JSON. Update
`about.html` if it describes the Hub's first screen (memory: keep About current). After merge, move backlog item 5 to
"Done".
