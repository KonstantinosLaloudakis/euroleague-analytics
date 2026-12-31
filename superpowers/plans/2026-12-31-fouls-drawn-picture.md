# Fouls Drawn Picture Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A link to Fouls Drawn shows a picture of its own.

**Architecture:** `build_fouls_drawn.py` adds the five highest careers of the finished seasons to its index; `make_previews.py` gets a fifth story that reads them.

**Tech Stack:** Python, Pillow, pytest. No new dependency.

**Spec:** `superpowers/specs/2026-12-31-preview-pictures-design.md`, section "Added: Fouls Drawn"

## Global Constraints

- Work on the local branch `feat/fouls-drawn-picture`. No merge, no push. Never stage `data/shot_data_2026_2026_fetched.json` or `data_cache/player_games_2026_fetched.json`.
- Finished seasons only: up to `span.to` of the index. No year typed in a script.
- In `docs/data/`, only `fouls_drawn/index.json` changes, and there only by the new key `most`. The four other story pictures and `og-image.png` stay byte for byte.
- "Draws fouls" or "is fouled"; never "earns", "flops", "gets the calls".

## Review Focus

1. The index on disk has no `most` yet, or no fixed figures (`span` null): the build runs on, `most` is null or absent, the picture stays old with a WARNING (Task 1).
2. Two careers tie at the top as shown, or fewer than five are listed: no picture is claimed (Task 1).
3. A surname of two words or with Mc (`DE COLO`, `MCCALEBB`) reads as on the site; one too wide for its bar stays inside its own column (Task 1).
4. A player whose name is spelled differently between seasons counts once (Task 1).

---

### Task 1: The figures, the picture and the tags

**Files:**
- Modify: `fouls_drawn.py`, `build_fouls_drawn.py`, `make_previews.py`, `docs/fouls-drawn.html` (head), `docs/data/fouls_drawn/index.json` (by the builder's code)
- Create: `docs/previews/fouls-drawn.png` (by `make_previews.py`)
- Tests: `tests/test_fouls_drawn.py`, `tests/test_build_fouls_drawn.py`, `tests/test_make_previews.py`, `tests/test_pipeline_order.py`
- Notes: `superpowers/reference/frontend.md` ("Link previews"), `superpowers/reference/players.md` (Fouls Drawn: the key), `superpowers/reference/season-rollover.md` (steps 17 and 21), `superpowers/feature-ideas.md` and `superpowers/ui-ux-backlog.md` (one line in the Preview pictures entry: "Fouls Drawn has one too (built on `feat/fouls-drawn-picture`, not published)")

**Interfaces:**
- `fouls_drawn.most(seasons) -> dict | None`: `{'min': CAREER_MINUTES, 'avg': float, 'players': [{'c', 'n', 'v'}, ...]}`; the five highest careers of `careers(seasons)` by fouls drawn per 40 minutes (`v`, two decimals, highest first), `avg` = all fouls drawn / all minutes x 40 of the same seasons (two decimals, players below the minimum included); `None` without a listed career
- index: `'most'` beside the fixed figures, computed in `write_careers_and_index` from the season files up to `fixed['span']['to']`, `None` without a span. It is not one of `FIXED_KEYS`, so an index without it stays usable and the nightly run adds it.
- `make_previews.fouls_drawn(d) -> dict | None`, `STORIES['fouls-drawn'] = ('fouls_drawn/index.json', fouls_drawn)`

**Expected today:** 10.16 Schortsanitis, 8.39 Pekovic, 8.20 Reyes, 8.14 Langford, 7.59 Motley; average 4.16.

**The description:** kind `bars`; page `Fouls Drawn`; big `10.2 fouls`; line `Drawn per 40 minutes by Schortsanitis, the most in any career`; source `Careers of 2,000+ minutes, 2000-01 to 2025-26. Data: euroleague.net` (minimum from `most.min` with a thousands comma, seasons from `span`); values the five and the average; labels the five surnames and `Average`; hot for the five. `None` unless there are exactly five players, all numbers are drawable, the first is ahead of the second at one decimal, and above the average.

**Alt text** in `docs/fouls-drawn.html`: `Fouls Drawn: the players fouled most per 40 minutes over a career, against the average`

- [ ] **Step 1:** Failing tests: `most` on made-up seasons (order, average with players below the minimum, a player in two seasons counted once, None without careers); the index has `most` from finished seasons only (an open season's player far above everybody changes nothing), and None without a span; an index on disk without `most` is accepted; the description from made-up data, exactly as above; `None` for a tie at one decimal, four players, a null; surnames `DE COLO, NANDO` -> `De Colo`, `MCCALEBB, BO` -> `McCalebb`; labels never overlap or leave the margins with five long surnames; `build_fouls_drawn.py` runs before `make_previews.py`.
- [ ] **Step 2:** Implement. For the surname, look for a helper the project has before writing one. A label wider than its column gets a smaller font for all labels of that chart, without changing the other pictures.
- [ ] **Step 3:** Write `most` into the index without rebuilding any season: call `write_careers_and_index` with the stored fixed figures on the files on disk. `git diff --stat docs/data` must show only `fouls_drawn/index.json`; if `career.json` changes, stop and report.
- [ ] **Step 4:** Change `og:image` and `og:image:alt` in the page, run `make_previews.py`, look at the picture at full size and at 150 px wide.
- [ ] **Step 5:** Notes. Rollover step 21 ends with running `make_previews.py` and committing `docs/previews/fouls-drawn.png`; where the notes say "four story pages", say five or name them.
- [ ] **Step 6:** Run all tests, commit `feat: Fouls Drawn gets a preview picture of its own`.
