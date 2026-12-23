# Player Projections Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Projections page and a Careers card: what to expect from each player this season (later: next season), with honest ranges and a published test.

**Architecture:** `fetch_birth_dates.py` keeps ages current; pure numbers in `projections.py`; `build_projections.py` reads box scores, impact files and birth dates and writes one file, `docs/data/projections.json`; `projections-core.js` (pure) and `projections.js` render the page; `player.js` shows a card from the same file.

**Tech Stack:** Python 3.12 (pandas, numpy), vanilla JS, pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-23-projections-design.md` (read it; it is the authority)

## Global Constraints

- Python: `C:/Users/klalo/PycharmProjects/pythonProject/.venv/Scripts/python.exe`. Work only in this worktree.
- No hardcoded season (`tests/test_no_hardcoded_season.py`); seasons come from `season_config`. Spell "EuroLeague".
- Player names only through `PlayerNames`, player links through `PlayerLinks`, clubs through `ClubLinks`/`TeamLogos`, errors through `ErrorState`.
- No pronouns for players anywhere in text ("their" is allowed only for groups). Plain English a casual fan understands; no em-dash chains.
- `docs/data/projections.json` is byte-stable: rebuilt twice without new data = 0 changes; no randomness.
- Never commit `data_cache/*_2026*_fetched.json`, `data_cache/player_games_2026.csv`, `data_cache/games_2026.csv`.
- Commit messages end with `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- Touch targets 44px, text at least 12px (existing tests check the text floor), no sideways page scroll at 360px.
- Slow commands: run test files in parallel groups; keep any single command near a minute.

## Review Focus

- A player with no birth date: age null, projection as if 27.5, page shows a dash, no age reason.
- A player who changed club within the season, or whose name has accents or a suffix.
- Season states: before the first game, 1-4 games in, mid-season, champion crowned, rollover with no games. No state may show an empty page or wrong labels.
- A season's impact file missing or a player without an impact row: other stats still work.
- An address with an unknown stat, team or view falls back to the default without an error.

---

### Task 1: Birth dates

**Files:** Create `fetch_birth_dates.py`, `tests/test_fetch_birth_dates.py`. Modify `data_cache/birth_dates.json` (data), `refresh_all.py` (Phase 1, after the `fetch_coaches.py` step), `.github/workflows/refresh_data.yml` (the `git add` line with `coach_people.json`: add `data_cache/birth_dates.json`), CLAUDE.md (Phase 1 list and one Key Data Files line).

**Interfaces:**
- Produces: `load(path=...) -> {code: 'YYYY-MM-DD'}` (codes with a readable date only) and `fetch(seasons, path, session=None, budget=None) -> int` (codes added or corrected).
- File shape stays `{code: {'name': str, 'birthDate': 'YYYY-MM-DDT00:00:00'}}`.

- [ ] Tests first (fake session, as in `tests/test_fetch_coaches.py`): new code added; existing code with another date corrected; a person without a birth date changes nothing; a failed request keeps the file byte for byte, prints a WARNING, `main` returns 0; `load` skips blank dates; running twice does not rewrite the file.
- [ ] Implement with `fetch_coaches._get_json`, `BASE`, `Budget`: `GET {BASE}/people?personType=J&limit=1000` per season; each item has `person.code`, `person.name`, `person.birthDate`. Default `CURRENT_SEASON`; `--all` = `ALL_SEASONS`. Write atomically, keep existing order, new codes appended in sorted order.
- [ ] Run `--all` once (20 requests); expect about 2,600 players. Commit code and data.

### Task 2: The numbers and the file

**Files:** Create `projections.py` (pure), `build_projections.py`, `tests/test_projections.py`, `tests/test_build_projections.py`, `docs/data/projections.json`. Modify `refresh_all.py` (Phase 2, after Greatest Teams), `tests/test_pipeline_order.py` if it lists steps, CLAUDE.md (Phase 2 list, a Key Data Files entry).

**Interfaces:**
- Consumes: `fetch_birth_dates.load`; `clubs.open_season`; `page_data.load_games`, `load_impact`-style reading; `build_onoff.write_if_changed`.
- Produces `docs/data/projections.json`:
```
{ "stats": ["impact","min","pts","reb","ast","pir"],
  "now":  null | {"season": Y, "over": bool, "players": [P], "none": [[code, name, team]]},
  "next": null | {"season": Y, "players": [P]},
  "test": {"first": 2012, "last": Y, "seasons": n,
           "stats": {stat: {"same": mae, "proj": mae, "won": w, "of": n, "inside": share}},
           "rest":  {stat: {"now": mae, "mix": mae, "won": w, "of": n, "inside": share, "k": k}},      # not impact
           "right": {stat: [all, biggest third]},
           "misses": {"season": Y, "rows": [[code, name, team, projected, actual]]}} }      # 5, impact
P = {"c": code, "n": name, "t": team, "age": whole years or null, "gp": games this season (now only), "mpg": minutes a game this season (now only),
     "ls": season of "last", "why": {stat: [reason]}, "s": {stat: [exp, lo, hi, last, now, rest, rest_lo, rest_hi]}}   # next: first four; a missing value is null
reason = ["age", n] | ["young", n] | ["above"] | ["below"] | ["short"] | ["back", seasons missed]
```
  Players sorted by code. Rounding: impact, pts, reb, ast, pir, min to 1 decimal; shares 2; MAE 2.
- `now` is null while the current season has no games; `next` is null while the current season is open. `next.season` = the season after the latest done one.

- [ ] Tests first for `projections.py` on small hand-made frames, exact values worked out by hand in the test:
  `regular`, `league_average` (plain, and minutes-weighted for impact), `form` (weights 5/4/3 x minutes, a missing middle season, a non-regular season counted in form), `age_on` (1 October, unknown), `fit_season` uses only earlier target seasons (poison later seasons and assert the same result), floor at 0 except impact and PIR, `half_width` (grows with the level, floor), `rest` = (n·now + k·pre)/(n + k), `best_k`, `reasons` (each kind, at most two, largest first, none for a player close to the last season).
- [ ] Tests for `build_projections.py`: the five season states of Review Focus; no birth date; missing impact file (warning, other stats present); a completed season without box scores exits 1 and writes nothing; trouble in the current season keeps the old file, exit 0; second run changes nothing; on the real caches: each published improvement within 2 points of the spec's figures (assists 4), `won` at least 13 of 14 (assists 9), every `inside` between 0.76 and 0.86.
- [ ] Implement. A tested prototype of the method is in `C:/Users/klalo/AppData/Local/Temp/claude/s/852418119166/scratchpad/pj3.py` and `pj4.py` (reference only: write clean code; differences ruled in the spec win, e.g. the baseline is the raw last season).
- [ ] Build the file, run it twice, look at 5 known players by hand and put their rows in the report. Commit.

### Task 3: The page

**Files:** Create `docs/projections.html`, `docs/projections.js`, `docs/projections-core.js`, `tests/js/projections-core.test.js`, `tests/js/projections-page.test.js` (harness: `tests/js/page-harness.js`, model: `greatest-teams-page.test.js`). Modify `docs/nav.js` (Players: after Compare), CLAUDE.md (Pages line).

**Interfaces:**
- Consumes the file of Task 2; `ClubUI`, `ClubsCore`, `PlayerNames`, `PlayerLinks`, `TeamLogos`, `ClubLinks`, `ErrorState`.
- Produces browser global `ProjectionsCore` (also exported for Node), used by Task 4: `STATS` (`[{key, label, short, digits, signed}]`), `parseQuery(search, data)`, `query(state)`, `rows(data, state)`, `surprises(data, stat, view)`, `whyText(player, stat)`, `rangeText(row, stat)`, `fmt(value, stat)`, `seasonLabel(year)`.

- [ ] Core tests first: defaults and bad addresses; order by difference, expected, now; club filter; surprises need 10+ games and 10+ minutes a game and never put a player on the wrong side of zero; every reason's wording; impact shown with a sign, the others without; views per season state.
- [ ] Page tests: each season state renders its views and labels; "Show all" moves focus as on Greatest Teams; changing a control updates the address; a failed load shows `ErrorState`.
- [ ] Build in the order given in the spec. On phones the range goes under the expected number so that the table fits 360px. Explain impact once in the lead ("points per 100 possessions better than an average player").
- [ ] Check in a headless browser at 360, 390 and 1280px (Chrome `--headless=new --screenshot`, own `--user-data-dir`; the shared Playwright browser may be in use by another session). Save screenshots in the plan workspace. Commit.

### Task 4: Careers card, About, notes

**Files:** Modify `docs/player.js`, `docs/player.html` (script tag, styles), `tests/test_player_page_cards.py`, `docs/about.html` (contents link, feature list entry, section `id="projections"`), `superpowers/feature-ideas.md`; `tests/test_about_contents.py` if needed.

- [ ] Card `#projection-card`, after the percentile card, before Impact; hidden without a row. Now: expected (range), now, rest of season per stat; next: projection (range), last season. One sentence of reasons and a link to `projections.html`. The Careers page must keep working when the file is missing.
- [ ] About section: who gets one, the method in plain words, ranges, the test's numbers as in the built file (add a test that the quoted percentages equal the file), limits (players who lose their place, newcomers, transfers, impact ratings learned from all seasons).
- [ ] Full suites, screenshots of a player with a card (now) at 390 and 1280px. Commit.
