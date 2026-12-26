# First Place and Top 8 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Next Round shows first place or the top 8 for a club when the result moves that chance clearly more than top 4, 6 and 10.

**Architecture:** `next_round.club_stake` chooses among five lines; `build_next_round.published_chances` adds 1 and 8 from the seed distribution; `next-round-core.js` gets the words.

**Spec:** `superpowers/specs/2026-12-26-next-round-lines-design.md` (binding), beside `2026-12-26-next-round-design.md`

## Global Constraints

- Work only in `C:/Users/klalo/PycharmProjects/pythonProject-clock`, branch `feat/next-round-lines`. Python `../pythonProject/.venv/Scripts/python.exe`. Do not push. Do not commit `data_cache/player_games_2026_fetched.json`. No other published data file changes.
- The spec's words, "EuroLeague", plain short English, the style of the neighbouring code. Works at 360px without sideways scroll.

## Review Focus

1. The choice at its edges: 2.9 and 3.0 points more; only 1 counts, only 8, both; a tie; 8 against 10.
2. `now`: position keys are strings, a missing or empty distribution, a sum over 100, an export without a Title Race run.
3. The last round, with chances of exactly 0 and 100.
4. Words that still say "top 4, 6 or 10" anywhere (page, fold, About, CLAUDE.md, docstrings, tests).

### Task 1: Lines, words, About

**Files:** Modify `next_round.py`, `build_next_round.py`, `docs/data/current/next_round.json`, `docs/next-round-core.js`, `docs/about.html`, `CLAUDE.md`, `superpowers/feature-ideas.md`, and the tests of these.

- [ ] **Step 1:** Failing tests for the rules above, then the code. Rebuild the file: in round 20 only ASV-OLY changes (OLY: k 1, about 62 / 65 / 45; the order of the games may move with it).
- [ ] **Step 2:** Replay rounds 6 to 37 of 2025-26 with the real functions (`club_stake`), as a scratch script: the average miss, its sign, the miss when the result is ignored, and the lines of rounds 36 to 38. Compare with the spec.
- [ ] **Step 3:** Words with failing core tests first; About and its test; CLAUDE.md.
- [ ] **Step 4:** Browser at 360 and 1280 px: ASV-OLY, a card with first place and top 4 side by side, one with top 8 and top 10, both-null (replaced data). Screenshots in the workspace.
- [ ] **Step 5:** Full suites. Commit `feat: first place and top 8 on Next Round`.
