# Luck Label Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show on Shot Quality and Careers which players' shot-making is beyond chance, and how wide the luck range is for everyone else.

**Architecture:** `shot_quality.py` gets the pure numbers (variance, label, fade), `build_shot_quality.py` writes them into the existing files, `shotquality-core.js` makes the sentences, `shotquality.js` and `player.js` draw.

**Tech Stack:** Python/pandas, vanilla JS, pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-25-luck-label-design.md`

## Global Constraints

- No new files on the site, no libraries, no requests to the league. xPTS and the stored constants stay as they are: apart from the new fields no published number changes (`{S}.json`, `index.json`, `players.json`, `games/`, `clock.json`).
- No year hardcoded. The spec's words. Spell "EuroLeague". New text at least 12px; works at 360px without sideways page scroll.
- Plain, short English in UI and comments, in the style of the neighbouring code. Escape everything put into HTML.
- Work only in `C:/Users/klalo/PycharmProjects/pythonProject-luck`, branch `feat/luck-label`. Python: `../pythonProject/.venv/Scripts/python.exe`. Never touch the other `pythonProject*` folders. Do not push. Commit messages end with a `Co-Authored-By:` line for your model.

## Review Focus

1. Early season: few qualifiers, zero marked; one or no qualifier (sentence still right).
2. A season file without `var` beside newer ones: build and page work, nothing marked.
3. A player marked for a negative number: chip and sentence still read right.
4. Ties and equal p-values at the Benjamini-Hochberg cut; a player with `var` 0.
5. The nightly run cannot fail the About test.

### Task 1: Numbers, page, About

**Files:** Modify `shot_quality.py`, `build_shot_quality.py`, `docs/shotquality-core.js`, `docs/shotquality.js`, `docs/shotquality.html`, `docs/player.js`, `docs/about.html`, `CLAUDE.md`, `superpowers/feature-ideas.md`, generated `docs/data/shots/{S}.json`, `index.json`, `players.json`; tests in `tests/test_shot_quality.py`, `tests/test_build_shot_quality.py`, `tests/test_shotquality_page.py`, `tests/js/shotquality-core.test.js`.

- [ ] **Step 1:** Failing Python tests: `var` on hand-made shots; range; Benjamini-Hochberg against a worked example with a known answer, ties, `var` 0, empty list; labels only within the list; fade and again on constructed seasons, only consecutive completed ones; `--seasons` changes nothing but the new fields; a file without `var`; a second run changes no bytes.
- [ ] **Step 2:** Write it. Run `--seasons` on the real data and prove that every old field of every file is unchanged (2026-27 aside, whose shots may be newer or older than the committed file: keep the committed numbers, add only the fields).
- [ ] **Step 3:** Check the normal approximation once by simulation (every qualifier of 2025-26 and every ranked career, 20,000 draws of his shots): the same players marked. Table in the report.
- [ ] **Step 4:** Failing JS tests for the sentences and rows, then the page and the Careers line.
- [ ] **Step 5:** Look at it in a browser at 1280 and 360 px: 2025-26, 2026-27, Career, 2008-09; Careers pages of a marked and an unmarked player.
- [ ] **Step 6:** About with its test, CLAUDE.md, feature list. Full suites. Commit `feat: which shot-making is beyond chance`.
