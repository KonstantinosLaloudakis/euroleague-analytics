# Rivalry Notes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A "Rivalry Notes" card on `docs/h2h.html`: an all-time summary plus up to 8 ranked, self-contained facts about the two selected teams' Euroleague meetings since 2007-08, each with a Copy button that copies the sentence plus a link back to the matchup.

**Architecture:** A pure rules module `rivalry_notes.py` turns the box-score frame (`data_cache/player_games_*.csv`) into ranked fact templates per pair of current teams; `build_rivalry_notes.py` writes them to `docs/data/current/rivalry_notes.json` in Phase 3 of `refresh_all.py`. The page fills `{t:CODE}` / `{p:ID}` tokens through `docs/rivalry-text.js` (names via `PlayerNames`, links via `PlayerLinks`, teams via `TEAM_NAMES`) and renders the card in `docs/h2h.js`.

**Tech Stack:** Python 3 + pandas + pytest; vanilla JS (browser global + `module.exports`), `node --test`.

**Spec:** `superpowers/specs/2026-12-12-rivalry-notes-design.md` (approved 2026-12-12). Read it before any task; its fact catalog and ranking sections are the source of truth for wording rules and thresholds.

## Global Constraints

- Branch `feat/rivalry-notes` from `main`, in its own worktree (superpowers:using-git-worktrees). Merge to `main` and push are pre-approved once tests pass and the final review is clean.
- Scope of every fact: Euroleague meetings between the two clubs since 2007-08, all phases in the CSVs (`RS`, `TS`, `PI`, `PO`, `FF`).
- Every fact text contains the word `Euroleague` and both team tokens of the pair (`{t:A}` and `{t:B}`). All-time records (series, margin_record, team_record, player_high, player_leader, player_games, player_perfect, both_sides, big_games) also contain `since 2007-08`, built as `season_label(FIRST_SEASON)` — never a literal year (`tests/test_no_hardcoded_season.py`).
- Dates in text are absolute, `Mon D, YYYY` (e.g. `Dec 11, 2026`, `Feb 5, 2021`, no leading zero). Never "yesterday", "last week", "last round".
- Scores in text are winner first (`83-76`). Numbers are digits.
- Tokens: `{t:CODE}` for a team, `{p:ID}` for a player (normalized id via `player_games.normalize_player_id`); nothing else is templated.
- Player names on the page only via `PlayerNames` (`docs/names.js`), links only via `PlayerLinks.link`, team names only from `TEAM_NAMES` (`docs/constants.js`).
- Facts per pair: at most 8; at most 2 per player-based type (`player_perfect`, `player_first_win`, `player_high`, `player_leader`, `player_games`, `both_sides`, `player_breakout`); at most 2 facts mentioning the same player.
- Output is deterministic: sorted keys, compact JSON, written with `build_player_pages._write_if_changed` (no diff when nothing changed).
- Designer's call (mark in code comment): record-style facts (`margin_record`, `team_record`, `player_high`) need at least 3 meetings; a fresh `team_record` needs at least 5 earlier meetings.

## Review Focus

1. A player whose id has no career page (old alphabetic ids like `AMM`) — displayed as plain full name, copied as full name; never a broken link. Test in Task 4.
2. Ties (equal margins, equal single-game highs, equal career totals) — the most recent game/player wins, so output never flips between runs. Test in Task 1 and Task 2.
3. One player qualifying for many facts (Moustapha Fall: perfect record, both sides, games) — capped at 2 facts. Test in Task 3.
4. Freshness edge: the current season has games but the pair's last meeting was in an earlier round or last season — not fresh; and before round 1 (no current-season rows) nothing is fresh. Test in Task 3.
5. Names with `'` or `&` (e.g. `O'NEALE, ROYCE`) — escaped in the displayed HTML, unescaped in copied text. Test in Task 4.

---

### Task 0: Worktree and spec

**Files:**
- Create (copy from the main checkout, where they are untracked): `superpowers/specs/2026-12-12-rivalry-notes-design.md`, `superpowers/plans/2026-12-12-rivalry-notes.md`
- Copy (gitignored, not committed): `data_cache/player_games_2026.csv` from the main checkout into the worktree

- [ ] **Step 1:** Create the worktree on new branch `feat/rivalry-notes` from `main` (superpowers:using-git-worktrees).
- [ ] **Step 2:** Copy the spec and this plan into the worktree; copy the gitignored current-season `data_cache/player_games_{CURRENT_SEASON}.csv` (and `data_cache/roster_*.json` if present) from `c:/Users/klalo/PycharmProjects/pythonProject/data_cache/`.
- [ ] **Step 3:** Run the baseline: `.venv/Scripts/python.exe -m pytest tests/ -q` and `node --test tests/js/*.test.js` (use the main checkout's `.venv` if the worktree has none). Expected: all pass. Record any pre-existing failure before going on.
- [ ] **Step 4: Commit**

```bash
git add superpowers/specs/2026-12-12-rivalry-notes-design.md superpowers/plans/2026-12-12-rivalry-notes.md
git commit -m "docs: rivalry notes design and plan"
```

### Task 1: Meetings table and team facts

**Files:**
- Create: `rivalry_notes.py`
- Test: `tests/test_rivalry_notes.py`

**Interfaces:**
- Consumes: a DataFrame with `player_games.COLUMNS` (one row per player per game).
- Produces (in `rivalry_notes.py`):
  - `SINCE: str` = `season_label(FIRST_SEASON)` (→ `'2007-08'`).
  - `fmt_date(iso: str) -> str` — `'2026-12-11'` → `'Dec 11, 2026'`, `'2021-02-05'` → `'Feb 5, 2021'`.
  - `meetings(games: DataFrame, a: str, b: str) -> DataFrame` — one row per game between `a` and `b`, sorted by (`date`, `gamecode`), columns: `season, gamecode, date, phase, round, home, away, home_pts, away_pts, winner, loser, win_pts, lose_pts, margin`. `home`/`away` from the `home` flag of the rows. 
  - A fact is a dict: `{'type': str, 'key': str, 'text': str, 'players': list[str], 'date': str | None, 'cites_last': bool, 'active': bool, 'value': float}`. `key` is the ranking key (equals `type` except `team_record_fresh`); `date` is the ISO date of the game the fact is about (or None); `cites_last` is True when the text names the last meeting's date; `value` orders candidates within a type (higher first).
  - `team_facts(m: DataFrame, games: DataFrame, a: str, b: str) -> list[dict]` — types `series`, `streak_active`, `streak_snapped`, `home_streak`, `margin_record`, `team_record`, `big_games`. `games` is the full frame (needed for `team_record` team totals and for naming Final Four rounds).

- [ ] **Step 1: Write the failing tests** (helpers `make_games`/`g` as in `tests/test_round_hooks.py`; one player row per team per game is enough for team facts; pair `AAA`/`BBB`)

```python
def test_fmt_date():
    assert fmt_date('2026-12-11') == 'Dec 11, 2026'
    assert fmt_date('2021-02-05') == 'Feb 5, 2021'

def test_meetings_one_row_per_game_sorted():
    # 3 games, 2 player rows per team per game -> 3 rows, winner/margin right, ordered by date
    ...
    assert list(m['winner']) == ['AAA', 'BBB', 'BBB']; assert list(m['margin']) == [2, 11, 7]

def test_series_fact_names_leader_and_scope():
    f = by_type(team_facts(m, games, 'AAA', 'BBB'), 'series')
    assert '{t:BBB}' in f['text'] and '{t:AAA}' in f['text'] and '2-1' in f['text']
    assert 'Euroleague' in f['text'] and 'since 2007-08' in f['text']

def test_series_tied_wording():
    assert 'tied 1-1' in by_type(..., 'series')['text']

def test_streak_active_needs_three():
    # BBB won last 3 -> fact with '3 straight'; BBB won last 2 -> no streak_active
def test_streak_active_covering_every_meeting_says_every_meeting_since():
    assert 'every Euroleague meeting since 2007-08' in text

def test_streak_snapped_after_run_of_four():
    # BBB wins 4, then AAA wins 83-76 on 2026-12-11
    f = by_type(..., 'streak_snapped')
    assert f['cites_last'] and '83-76' in f['text'] and 'Dec 11, 2026' in f['text'] and '4-game' in f['text']
def test_no_streak_snapped_after_run_of_three(): ...

def test_home_streak_active_three_home_losses(): ...
def test_home_streak_snapped_names_previous_home_win_date():
    assert 'first Euroleague home win' in text and 'Dec 6, 2019' in text and f['cites_last']
def test_home_streak_ignores_final_four_games(): ...

def test_margin_record_tie_takes_most_recent():
    # two 28-point wins -> the later date is in the text
def test_records_need_three_meetings():
    # 2 meetings -> no margin_record / team_record

def test_team_record_fresh_when_last_meeting_sets_3pa_high():
    # >= 5 earlier meetings, last meeting AAA fg3a=40 > all earlier team-games (max 37)
    f = [x for x in facts if x['key'] == 'team_record_fresh'][0]
    assert '40 three-point attempts' in f['text'] and f['cites_last']
def test_team_record_all_time_points_when_nothing_fresh():
    assert by_type(...,'team_record')['key'] == 'team_record'

def test_big_games_final_four_names_rounds():
    # season 2008 FF: semifinal date AAA beats BBB; season 2024 FF: both lose semis on day 1 to others, meet on day 2 -> third-place
    assert '2009 semifinal' in text and '2025 third-place game' in text and 'Final Four' in text
def test_big_games_playoff_series_result():
    # 2011 PO: AAA 3 wins, BBB 2 -> '2011-12 playoffs' and '3-2'
def test_play_in_is_not_a_big_game(): ...

def test_every_team_fact_has_scope():
    for f in team_facts(...): assert 'Euroleague' in f['text'] and '{t:AAA}' in f['text'] and '{t:BBB}' in f['text']
```

- [ ] **Step 2:** Run `.venv/Scripts/python.exe -m pytest tests/test_rivalry_notes.py -q`. Expected: FAIL (module not found).
- [ ] **Step 3: Implement** `SINCE`, `fmt_date`, `meetings`, `team_facts` per the spec's fact catalog and the Global Constraints. Final Four round naming: in a season's FF, the earlier date is the semifinal; a meeting on the later date is the final if both clubs won a game on the earlier date, else the third-place game; year label = `season + 1`. Playoff series: group `PO` meetings by season, text `'{season_label} playoffs ({t:W} won 3-2)'`. Home streaks skip `FF` rows. Team totals for `team_record` come from summing player rows per (gamecode, team) over `pts` (use `team_pts`), `fg3m`, `fg3a`.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Commit** — `git add rivalry_notes.py tests/test_rivalry_notes.py && git commit -m "feat: rivalry notes meetings and team facts"`

### Task 2: Player facts

**Files:**
- Modify: `rivalry_notes.py`
- Test: `tests/test_rivalry_notes.py`

**Interfaces:**
- Consumes: `meetings`, `fmt_date`, `SINCE`, the fact dict shape (Task 1).
- Produces: `player_facts(games: DataFrame, m: DataFrame, a: str, b: str, active_ids: set[str]) -> list[dict]` — types `player_perfect`, `player_first_win`, `player_high`, `player_leader`, `player_games`, `both_sides`, `player_breakout`; `players` lists every `{p:ID}` in the text; `active` True when any listed player is in `active_ids`. Also `player_names(games: DataFrame, ids: Iterable[str]) -> dict[str, str]` — id → raw name from the player's latest row.

- [ ] **Step 1: Write the failing tests** (values from the spec's catalog)

```python
def test_perfect_record_needs_five_games():
    # player 008811: 4 wins with BBB, 1 win with AAA -> fact; text has '5-0', '(4-0 with {t:BBB}, 1-0 with {t:AAA})', 'since 2007-08'
    # same with 4 games -> no fact
def test_winless_record_is_perfect_too():  # 0-5 -> '0-5'
def test_first_win_after_four_losses_in_last_meeting():
    f = by_type(..., 'player_first_win'); assert f['cites_last'] and 'after 4 losses' in f['text'] and 'Dec 11, 2026' in f['text']
def test_no_first_win_after_three_losses(): ...
def test_player_high_tie_takes_most_recent(): ...
def test_player_leader_and_pass_in_last_meeting():
    # before last meeting: X 139, Y 135; last meeting Y +8 -> 143
    texts = [f['text'] for f in facts if f['type'] == 'player_leader']
    assert any('{p:Y}' in t and 'passed {p:X}' in t and '2nd' in t and '(143)' in t for t in texts)
def test_pass_outside_top_five_is_ignored(): ...
def test_player_games_needs_ten(): ...
def test_both_sides_prefers_active_and_lists_up_to_three():
    # 4 two-club players, 1 inactive -> the 3 active ones listed, 'for both clubs'
def test_breakout_needs_three_earlier_games_and_15_points():
    # earlier 2,5,2,5; last 21 -> 'more than his previous 4 meetings combined'
def test_player_names_uses_latest_row(): ...
def test_every_player_fact_has_scope(): ...  # 'Euroleague' + both team tokens
```

- [ ] **Step 2:** Run the tests. Expected: new tests FAIL.
- [ ] **Step 3: Implement** `player_facts` and `player_names`. A player's matchup record counts rows in the meetings for either club (`won` column). Pass detection: rank players by matchup points before and after the last meeting; a player whose rank rose to ≤ 5 gets one fact naming the player now directly behind him. `value` for ordering: perfect → games played; first_win → earlier losses; high/leader/games → the number; breakout → points.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Commit** — `git commit -am "feat: rivalry notes player facts"` (stage the test file too).

### Task 3: Ranking, pair notes, whole file

**Files:**
- Modify: `rivalry_notes.py`
- Test: `tests/test_rivalry_notes.py`

**Interfaces:**
- Consumes: `meetings`, `team_facts`, `player_facts`, `player_names`; `round_hooks._in_season`, `round_hooks.round_games`.
- Produces:
  - `PRIORITY: list[str]` = `['streak_snapped', 'player_perfect', 'streak_active', 'home_streak', 'team_record_fresh', 'big_games', 'player_first_win', 'player_leader', 'player_high', 'margin_record', 'player_games', 'both_sides', 'player_breakout', 'series', 'team_record']`.
  - `rank_facts(facts: list[dict], fresh: bool, cap: int = 8) -> list[dict]` — returns `[{'type', 'text', 'fresh'}]`. A fact is fresh when `fresh and f['cites_last']`. Order: fresh first; then `PRIORITY` index; then `active` first; then `value` desc; then `date` desc (None last); then `text`. Apply caps from Global Constraints while walking that order.
  - `pair_notes(games: DataFrame, a: str, b: str, season: int, active_ids: set[str]) -> tuple[dict, set[str]]` — the pair entry `{'meetings', 'wins': {a: n, b: n}, 'last': {...} | None, 'facts': [...]}` and the player ids its facts reference. `fresh` = the last meeting's date ≥ the first date of `round_games(current-season rows)`; False when the current season has no rows.
  - `current_teams(games: DataFrame, season: int, schedule_path: str) -> list[str]` — sorted team codes in the current season's rows; if none, `homecode`/`awaycode` from the schedule JSON.
  - `build_rivalry_notes(games: DataFrame, season: int, teams: list[str]) -> dict` — `{'season', 'since', 'players', 'pairs'}`, pair keys `'-'.join(sorted((a, b)))`, every pair of `teams` present (0 meetings → `{'meetings': 0, 'wins': {a: 0, b: 0}, 'last': None, 'facts': []}`).

- [ ] **Step 1: Write the failing tests**

```python
def test_rank_puts_fresh_first_then_priority(): ...
def test_rank_caps_at_eight(): ...
def test_rank_caps_two_per_player_type(): ...
def test_rank_caps_two_facts_per_player():
    # player in perfect, both_sides, games -> only 2 of those survive
def test_rank_is_deterministic_on_ties(): ...
def test_pair_notes_fresh_only_when_last_meeting_in_latest_round():
    # current season: other teams' games in round 16; pair met in round 15 -> no fact fresh
def test_pair_notes_not_fresh_before_round_one():
    # no current-season rows; pair met in last season's final -> no fact fresh
def test_pair_with_no_meetings(): ...
def test_pair_with_two_meetings_has_few_facts():
    # 2 meetings -> only series / player facts that qualify, no records, len <= 3
def test_current_teams_falls_back_to_schedule(tmp_path): ...
def test_build_has_every_pair_and_referenced_players():
    # 3 teams -> 3 pair keys; every {p:ID} in any text is a key of out['players']
```

- [ ] **Step 2:** Run the tests. Expected: new tests FAIL.
- [ ] **Step 3: Implement** the four functions above.
- [ ] **Step 4:** Run `.venv/Scripts/python.exe -m pytest tests/test_rivalry_notes.py -q`. Expected: PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat: rank rivalry facts and build notes for every pair"`

### Task 4: Pipeline script

**Files:**
- Create: `build_rivalry_notes.py`
- Modify: `refresh_all.py:239` (add `('Build Rivalry Notes', 'build_rivalry_notes.py'),` right after `('Build Round Hooks', 'build_round_hooks.py'),`)
- Modify: `CLAUDE.md` (Key Data Files: `docs/data/current/rivalry_notes.json` — Rivalry Notes for every pair of current teams, written by `build_rivalry_notes.py`, rules in `rivalry_notes.py`; Phase 3 list: add `build_rivalry_notes.py`)
- Test: `tests/test_build_rivalry_notes.py`

**Interfaces:**
- Consumes: `build_rivalry_notes`, `current_teams` (Task 3); `build_player_pages.CSV_GLOB`, `_write_if_changed`; `player_games.DTYPES`, `COLUMNS`.
- Produces: `main(csv_glob=CSV_GLOB, out_path='docs/data/current/rivalry_notes.json', schedule_path=f'schedule_{CURRENT_SEASON}.json') -> int` — returns 0, prints `Rivalry notes: N pairs, written|unchanged.`; JSON dump `ensure_ascii=False, sort_keys=True, separators=(',', ':')`.

- [ ] **Step 1: Write the failing tests** (CSV helpers as in `tests/test_build_round_hooks.py`)

```python
def test_main_writes_every_pair(tmp_path):
    # 3 teams in the current-season CSV, one past-season meeting -> 3 pairs, season == CURRENT_SEASON, since == '2007-08'
def test_second_run_writes_nothing(tmp_path, capsys):
    main(...); main(...); assert 'unchanged' in capsys.readouterr().out.splitlines()[-1]
```

- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement `build_rivalry_notes.py`; wire `refresh_all.py`; update `CLAUDE.md`.
- [ ] **Step 4:** Run `.venv/Scripts/python.exe -m pytest tests/ -q`. Expected: all pass, including `test_no_hardcoded_season.py`.
- [ ] **Step 5: Commit** — `git add build_rivalry_notes.py refresh_all.py CLAUDE.md tests/test_build_rivalry_notes.py && git commit -m "feat: build_rivalry_notes pipeline step"`

### Task 5: The H2H card

**Files:**
- Create: `docs/rivalry-text.js`
- Modify: `docs/h2h.html` (card markup right after `<div class="h2h-header" id="h2h-header"></div>`, card styles in the inline `<style>`, `<script src="rivalry-text.js"></script>` before `h2h.js`)
- Modify: `docs/h2h.js` (load the JSON, render, copy)
- Modify: `docs/about.html:365` (Head-to-Head entry: all-time Rivalry Notes since 2007-08 with copy buttons that include a link back)
- Test: `tests/js/rivalry-text.test.js`

**Interfaces:**
- Consumes: JSON shape from Task 3; `PlayerNames.full`, `PlayerNames.escape`, `PlayerLinks.link(name, label, {code})`, `TEAM_NAMES`.
- Produces (`docs/rivalry-text.js`, browser global `RivalryText`, `module.exports` in Node like `docs/names.js`):
  - `pairKey(a: string, b: string) -> string` — sorted codes joined by `-`.
  - `fill(text: string, mode: 'html' | 'copy', deps: {players: object, teamName(code): string, fullName(raw): string, escape(s): string, link(raw, label, code): string}) -> string` — `{t:CODE}` → `teamName(code)` (falls back to the code); `{p:ID}` → in `copy` mode `fullName(raw)`, in `html` mode `link(raw, fullName(raw), id)`; unknown id → the id itself. In `html` mode all literal text and team names are escaped; in `copy` mode nothing is escaped.
  - `summary(pair: object|undefined, a: string, b: string, since: string, teamName) -> string` — `'Olympiacos lead 18-7 · 25 Euroleague meetings since 2007-08'`, `'Series tied 3-3 · 6 Euroleague meetings since 2007-08'`, 1 meeting → `'1 Euroleague meeting'`, 0 or missing → `'No Euroleague meetings since 2007-08.'`
  - `shareUrl(loc: {origin, pathname}, a: string, b: string) -> string` — `origin + pathname + '?a=' + a + '&b=' + b`.

- [ ] **Step 1: Write the failing tests** — `pairKey('PAN','OLY') === 'OLY-PAN'`; `fill` in both modes with stub deps (team token, player token, unknown id, unknown team code, `O'NEALE, ROYCE` escaped as `&#39;` in html and plain in copy, a link stub that returns plain text for an id without a career page); `summary` for leader / tied / 1 meeting / 0 / undefined; `shareUrl`.
- [ ] **Step 2:** Run `node --test tests/js/rivalry-text.test.js`. Expected: FAIL.
- [ ] **Step 3:** Implement `docs/rivalry-text.js`.
- [ ] **Step 4:** Run it. Expected: PASS.
- [ ] **Step 5:** Wire the page. In `h2h.js` add `fetchJSON('data/current/rivalry_notes.json').catch(() => null)` to the boot `Promise.all`; add `renderRivalryNotes(a.team, b.team)` to `renderH2H`. Card: `<h3>Rivalry Notes</h3>`, the summary line, then a list; each item shows the html-filled sentence and a `<button type="button">Copy</button>`. Click copies `fill(text,'copy') + ' ' + shareUrl(location, a, b)` with `navigator.clipboard.writeText`; label becomes "Copied" for 2 s; on failure `prompt('Copy this fact:', text)` (as `docs/playoffs.js` ~1123). If the JSON is null the whole card is hidden. `a`/`b` in the link are the two dropdown values. At ≤ 400px the button sits under the sentence or beside it without sideways scroll.
- [ ] **Step 6:** Run `node --test tests/js/*.test.js` and `.venv/Scripts/python.exe -m pytest tests/ -q`. Expected: all pass (incl. `test_nav_pages.py`).
- [ ] **Step 7: Commit** — `git add docs/rivalry-text.js docs/h2h.html docs/h2h.js docs/about.html tests/js/rivalry-text.test.js && git commit -m "feat: Rivalry Notes card on Head-to-Head with copy buttons"`

### Task 6: Real data, verification, ship

**Files:**
- Modify: `schedule_2026.json` and `official_schedule_2026.xml` (both tracked, refreshed by `fetch_schedule.py`), `docs/data/current/rivalry_notes.json` (generated)
- Modify: `superpowers/ui-ux-backlog.md` (done entry: Rivalry Notes, date, merge hash)
- Possibly modify: thresholds in `rivalry_notes.py` (and their tests) after reading real output

- [ ] **Step 1:** Fetch the Dec 11 derby: `.venv/Scripts/python.exe fetch_schedule.py` then `.venv/Scripts/python.exe fetch_player_games.py`. Expected: game 160 (and the rest of round 16) in `data_cache/player_games_2026.csv`.
- [ ] **Step 2:** `.venv/Scripts/python.exe build_rivalry_notes.py`. Expected: `Rivalry notes: 190 pairs, written.`
- [ ] **Step 3:** Check `OLY-PAN` against the spec's facts: 25 meetings, OLY 18-7; fresh facts first, including the 11-game streak snapped (83-76, Dec 11, 2026), the first home win since Dec 6, 2019, the 40 three-point attempts; Fall 9-0 (8-0 OLY, 1-0 PAN) appears; at most 8 facts; no player in more than 2.
- [ ] **Step 4:** Read the facts for all 190 pairs (print them). Look for weak or awkward facts, pairs with filler, wrong grammar. Tighten thresholds or wording where needed, updating the tests to match; rerun Step 2.
- [ ] **Step 5:** Open `docs/h2h.html?a=PAN&b=OLY` through a local server (`python -m http.server` in `docs/`) with Playwright, at desktop width and 390px: card under the VS header, names linked, Copy writes the sentence plus `…/h2h.html?a=PAN&b=OLY`, no sideways scroll. Also open a pair with 0 meetings, and one with the JSON request blocked (card hidden, rest of page works).
- [ ] **Step 6:** Full suites: `.venv/Scripts/python.exe -m pytest tests/ -q`, `node --test tests/js/*.test.js`. Expected: all pass.
- [ ] **Step 7: Commit** — `git add schedule_2026.json official_schedule_2026.xml docs/data/current/rivalry_notes.json rivalry_notes.py tests/ && git commit -m "data: rivalry notes with the Dec 11 derby"`
- [ ] **Step 8:** Whole-branch review; fix findings. Then merge to `main` (`git merge --no-ff feat/rivalry-notes`), add the backlog done entry with the merge hash, commit, push `main`.
