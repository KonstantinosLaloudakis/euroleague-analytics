# SuproLeague 2000-01 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The site shows the SuproLeague of 2000-01 (213 games, 20 clubs, 262 players, from FIBA's site) as a second competition of that season: counted in careers, records and titles, and always marked.

**Architecture:** FIBA's data lives in files of its own (`data_cache/suproleague/`), read only through a new module `suproleague.py`. A builder that wants the season asks that module for it; `page_data.load_games` and all other builders stay as they are. Team rules run on the SuproLeague's games as a separate table, with the same functions, and the results are merged: no club was in both competitions, and only one player was (Haris Brkic, `AEV`: 4 games for Buducnost, then 1 for Partizan), whose rows of both count for him. Player pages, Game Highs, Head-to-Head and hooks simply get the rows added.

**Tech Stack:** Python (pandas), vanilla JS, pytest, `node --test`. Nothing new.

**Spec:** `superpowers/specs/2026-12-29-suproleague-design.md`

## Global Constraints

- **Season** 2000 for every SuproLeague row. **Game codes** 1001 to 1213, by date and then FIBA's game id. That is how a game's competition is told: season 2000 and game code above 1000.
- **`comp: 'S'`** marks a row or file of the SuproLeague in JSON. EuroLeague rows get no such key.
- **Page id** `2000s`: `seasons.html?season=2000s`, `series.html?season=2000s`, files `season_pages/2000s.json` and `series/2000s.json`. `?season=2000` stays the EuroLeague.
- **Without `data_cache/suproleague/` every builder writes byte for byte what it writes today.** With it, files the season does not touch stay byte for byte the same (no `12` becoming `12.0`).
- **Missing is not zero:** PIR, plus-minus, starters, fouls drawn, blocks against, a whole team's 0 fouls and the minutes of FIBA's games 3243, 3252 and 3392 (our 1075, 1095, 1181) are empty in the data, `null` in JSON and a dash on the page.
- **Unchanged:** Coaches, Greatest Teams, How the Game Changed, league averages, forecasts, ratings, projections, percentiles, twins and everything that needs play-by-play.
- No year written in Python (`tests/test_no_hardcoded_season.py`): use `season_formats.SPLIT_EUROPE`.
- Text: plain, short English; "SuproLeague", and "EuroLeague" everywhere else; new text at least 12px; everything put into HTML escaped; never colour alone; no sideways page scroll at 360px.
- **"Before" picture:** what the builders wrote before this branch, kept in `.superpowers/sdd/supro_before/` (git-ignored). Tests marked *before* below are one-off checks: a script outside `tests/`, its output in the task's report. Nothing in `tests/` reads that folder, and no permanent test pins a number that this season's games can move.
- The permanent test of a build without the folder uses a small made-up cache in `tmp_path`: the folder present but unused by a builder, and absent, for every builder that opts in.
- FIBA's data is never written into the league's files. CI never contacts FIBA. Never stage `*_fetched.json`.

## Review Focus

1. **A name shared by two people.** A new SuproLeague player who has the same name as somebody on the site must get his own page, and links by name must keep going where they go today. (Tasks 1 and 3)
2. **An average with missing games.** A player of FIBA's game 3243, 3252 or 3392, or with no PIR at all: his averages use the games that have the figure, and he is not dropped from a list because his minutes are empty. (Task 3)
3. **One champion too many or too few.** Any code that keeps one champion or one final per season would lose Virtus Bologna or Maccabi. (Tasks 2 and 4)
4. **An old link or an old copy in a visitor's browser.** `seasons.html?season=2000`, `series.html?season=2000&id=final` and index files read by yesterday's JavaScript must still show the EuroLeague. (Task 4)
5. **A half-present data folder.** One of the three files missing or unreadable: the build stops with a message naming the file and writes nothing. It must not publish half a season. (Task 1)

---

### Task 1: The data and its checks

Nothing on the site changes. **Stop and report BLOCKED if a check fails in a way the spec does not cover.**

**Files:**
- Create: `fetch_suproleague.py` (by hand, never in `refresh_all.py`), `suproleague.py`
- Data: `data_cache/suproleague/games.json`, `player_games.csv`, `people.json` (commit all three)
- Modify: `player_games.py` (`CLUB_NAMES`), `docs/constants.js` (`TEAM_NAMES`, `TEAM_COLORS`), `docs/nav.js` if clubs need search words there
- Test: `tests/test_suproleague.py`

**Interfaces — produces:**

```python
# suproleague.py: reading and rules, no network
SEASON = season_formats.SPLIT_EUROPE
COMP, PAGE_ID, AFTER = 'S', '2000s', 1000
INCOMPLETE: dict[int, str]          # reviewed: the 13 Siena games, game code -> reason
def is_supro(season, gamecode) -> bool
def load(cache_dir, usecols=None) -> pd.DataFrame | None    # player_games.COLUMNS + 'ot'; None without the folder; ValueError when it is incomplete
def games(cache_dir) -> list[dict]      # gamecode, fiba, date, phase, round, home, away, score [h, a], ot (0 or 1), group
def people(cache_dir) -> dict[str, dict]    # our code -> {fiba, name, born, known, why?}
def tables(cache_dir) -> dict           # {'RS': [{'group': 'A'|'B', 'pos', 'code', ...}]}, the shape of final_standings.json
```

**Decisions:**
- **Source pages.** `fetch_suproleague.py [--pages DIR]`: the game list (`2177/games`), the player list and each player's page, one request every 1.5 seconds, `Mozilla/5.0`, no personal details. With `--pages` it reads saved pages and sends no request for a page it finds. The owner's machine has them in `.superpowers/sdd/fiba_probe/pages` (file name: `re.sub(r'\W+', '_', path) + '.html'`), so **do not download anything again**; if one is missing, say so in the report. `fiba_probe/fb.py` shows how to unpack a page.
- **Rounds:** QR 1–18 → phase RS, rounds 1–18. EFPO → PO, rounds 19–21. QFPO → PO, rounds 22–24. F4 → FF, round 25.
- **Clubs** (FIBA's club → code; group; wins in 18 games):

| A | | B | |
|---|---|---|---|
| Panathinaikos | PAN 13 | Maccabi | TEL 15 |
| CSKA | CSK 12 | Efes Pilsen | IST 13 |
| Split | **SPL** 12 | Partizan | PAR 11 |
| Ulker | UKS 11 | Iraklis | **IRA** 10 |
| ALBA | BER 9 | Pesaro (Scavolini) | PES 9 |
| ASVEL | ASV 9 | Pau-Orthez | PAU 9 |
| Lietuvos Rytas | LIE 7 | Oostende (Telindus) | OOS 8 |
| Slask Wroclaw (Zepter Idea) | WRO 7 | Krka Novo Mesto | MES 7 |
| Siena | SIE 6 | Bayer Leverkusen | **LEV** 6 |
| Maccabi Raanana (Ness) | **RAA** 4 | Plannja Lulea | **LUL** 2 |

  Each group is listed in its final order. Bold = new; check that no code is taken by a different club anywhere in the data. Names on the site: Split, Iraklis, Bayer Leverkusen, Maccabi Raanana, Plannja Lulea. `docs/logos/SPL.png` exists and is KK Split's. No logo file is added for the others; the pages already cope (see `UKS`).
- **Order in a group:** wins, then wins and point difference in the games among the tied clubs, then overall difference.
- **Players.** Suggest a pair when the birth date is the same and a word of the name is shared; then read every pair and every unpaired player whose surname is on the site. 151 known, 110 new (corrected after the final review: 152 known, 109 new; FIBA 125890, Arthur Long, is our `BTZ`). Ten known players have another birth date at FIBA: Alanovic AXU, Besok APD, Predrag Drobnjak KNI, Erdenay AWK, Fotsis BEZ, Frigout AQM, Pachulia AWO, Brkic AEV, Miglinieks AYW, Bigus AXT; `why` says so and our date stays. Van De Keere is new. A new player's code is `F` + FIBA's number. A known player keeps the name we have; a new one is written as the league writes names (`HENEFELD, NADAV`).
- **Empty values** as in Global Constraints. The 4 rows without minutes stay, minutes empty: each has a figure.
- `load` returns integer columns as nullable `Int64`, `starter` as nullable `boolean`.

- [ ] **Step 1: Failing tests** in `tests/test_suproleague.py`. Data checks read the committed files; rule tests use small made-up frames.

```python
def test_points_equal_the_score_except_in_the_listed_games():   # 426 team-games; the misses are exactly set(INCOMPLETE), all SIE, 13
def test_groups_are_complete():             # 10 clubs each, 18 games each, wins == losses overall; order and wins as in the plan's table
def test_format():                          # 213 games: 180 RS, then 8 and 4 best-of-three series, 4 FF; codes 1001..1213 without a gap
def test_the_final():                       # TEL 81-67 PAN, 2001-05-13; Bodiroga (his code on the site) 27 points, 8 rebounds
def test_overtime_games():                  # exactly FIBA's 3217 3219 3319 3233 3320 3329 3243 3364 3298 3299
def test_people():                          # 261 people (Rowan is left out until his games turn up), each with a row; no code twice; no FIBA number twice; every F code is new to the league's files; every known code exists there
def test_nobody_played_in_both_competitions():
def test_known_players_agree_on_the_birth_date():   # except the 10 listed, each with a `why`
def test_missing_is_empty():                # pir, plus_minus, fd, blk_against, starter all NA; no team-game whose pf are all 0; minutes NA in the three broken games
def test_shooting_adds_up():                # pts == 2*fg2m + 3*fg3m + ftm in every row; reb == oreb + dreb
def test_load_without_the_folder_is_none(tmp_path):
def test_load_with_one_file_missing_names_it(tmp_path):     # ValueError, the file's name in the message; the same for unreadable JSON
def test_is_supro():                        # (2000, 1001) True; (2000, 169) False; (2001, 1001) False
```

- [ ] **Step 2:** Run `.venv/Scripts/python.exe -m pytest tests/test_suproleague.py -q`; expected: import error.
- [ ] **Step 3:** Write the fetch script and build the files from the saved pages. It also checks that each player's log has as many games, and as many points, as FIBA's own season line for him (spec, check 3), and refuses to write when one does not.
- [ ] **Step 4:** Review the pairs by hand. Put the full list (FIBA name and date, our name and date, code, decision) into the report file.
- [ ] **Step 5:** Write `suproleague.py`, the club names and colours. Run the tests; expected: pass. Then `test_season_constants` and the JS tests that read `TEAM_NAMES`.
- [ ] **Step 6:** Save the "before" picture for the later tasks: run every builder the later tasks touch on the untouched code into a folder outside `docs/` and keep it at `.superpowers/sdd/supro_before/`; note in the report how it was made.
- [ ] **Step 7:** Commit: `feat: the SuproLeague season 2000-01 from FIBA, checked, not shown yet`.

---

### Task 2: Two competitions in one season

Rules only; still nothing on the site changes.

**Files:**
- Modify: `season_formats.py`, `coach_pages.py` (`team_games`, `_stages`, `_series_stages`), `series_history.py`, `seasons.py`, `clubs.py`, `season_story.py`, `club_story.py`
- Test: `tests/test_season_formats.py`, `tests/test_coach_pages.py`, `tests/test_series_history.py`, `tests/test_seasons.py`, `tests/test_clubs.py`, the two story tests, `tests/test_suproleague.py`

**Interfaces — produces:** a keyword `comp=None` (or `'S'`) on:

```python
season_formats.playoff_round(season, phase, rnd, comp=None)     # 'S': rounds 19-21 'r16', 22-24 'qf', FF None
season_formats.wins_needed(season, round, comp=None)            # 'S': 2 for r16 and qf
season_formats.has_final_four / has_third_place / third_place_required / has_quarterfinals(season, comp=None)    # 'S': all True
coach_pages.team_games(pg, totals=None, comp=None)
series_history.season_series(pg, complete, comp=None)
series_history.index_row(season, series, dash, comp=None)
clubs.season_rows(tg, standings, current, playing, comp=None)       # rows carry comp
seasons.format_facts / notes / best_games / final / index_row (..., comp=None)
```

**Decisions:**
- The SuproLeague's table is passed on its own, never mixed with the EuroLeague's of 2000. Without `comp` nothing changes, `SERIES_FINAL` included.
- **Stages:** round of 16 → `ts`, quarterfinals → `po`, Final Four as in a normal season.
- **Series slots:** `r1`–`r8`, `qf1`–`qf4`, `sf1`, `sf2`, `third`, `final`, with the rule that r1 and r2 lead to qf1. The Final Four is single games.
- **Overtime** comes from the `ot` column when the table has one, not from the minutes.
- **Rank by points where PIR is missing:** a series' best players, a team's top player, a season's best games. Each such row has `pir: null`.
- **Stories** (`club_story`, `season_story`): the special words for 2000-01 ("the round of 16", "among the last four", no Final Four) apply to a row by its season **and** `comp`. A SuproLeague row lost in the round of 16 says "the round of 16"; its Final Four is a Final Four. A sentence about one SuproLeague season names it: "the 2000-01 SuproLeague".
- **`INCOMPLETE` games:** Siena gets no team figures (shooting, rebounds, assists and so on). The opponent's own are complete and stay. Siena's season row has no team averages; its results, points and rating are complete.

- [ ] **Step 1: Failing tests.** On the real data (Task 1's files):

```python
def test_supro_stages():        # reached: TEL title, PAN final, IST and CSK ff; 4 clubs out in po, 8 in ts, 4 in the groups
def test_supro_series():        # 8 + 4 series, each winner has 2 wins; sf TEL 86-80 CSK, PAN 74-66 IST; third IST 91-85 CSK; final TEL 81-67 PAN
def test_supro_series_players_have_points_and_no_pir():     # the final's best player is Bodiroga with 27
def test_overtime_of_the_game_with_wrong_minutes():         # FIBA's 3243 has ot 1; 3252 has 0
def test_euroleague_2000_is_as_before():    # stages, series, final and rows of the league's table with comp=None: Virtus Bologna the champion, SERIES_FINAL words
def test_story_words_by_competition():      # a club out in the SuproLeague's round of 16; Panathinaikos lost its final; CSKA was in its Final Four
def test_siena_has_results_but_no_team_averages():
```

- [ ] **Step 2:** Run them; expected: `TypeError` on `comp`.
- [ ] **Step 3:** Implement. Run these tests, then all Python tests.
- [ ] **Step 4:** Rebuild clubs, seasons and series into a scratch folder and compare with Task 1's "before": identical.
- [ ] **Step 5:** Commit: `feat: stages, series and stories of a second competition in 2000-01`.

---

### Task 3: Players

**Files:**
- Modify: `build_player_pages.py`, `player_pages.py`, `build_game_highs.py`, `game_highs.py`, `docs/constants.js`, `docs/player.js`, `docs/compare.js`, `docs/records.js`, `docs/finder.js`, `docs/finder-core.js`, `docs/finder-tables.js`, the career helpers they use, `docs/season-links.js`
- Data: `docs/data/players/`, `careers/`, `finder/`, `current/records.json`, `current/game_highs.json`, the career, name and search index files
- Test: the Python and JS tests of these files; create `tests/test_supro_players.py`, `tests/js/supro.test.js`

**Interfaces:**
- Consumes: `suproleague.load`, `is_supro`, `people`.
- Produces in `docs/constants.js`, used by every page of Task 4:

```js
const SUPRO = { season: 2000, id: '2000s', comp: 'S', name: 'SuproLeague', after: 1000 };
isSupro(season, gamecode)       // Boolean
seasonId(season, comp)          // 2000, 'S' -> '2000s'; 2000 -> 2000
seasonName(season, comp)        // '2000-01 SuproLeague'; else seasonLabel(season)
SUPRO_TOTALS_NOTE               // 'Includes the SuproLeague, 2000-01.'
SeasonLinks.url(season, comp), SeasonLinks.link(season, html, cls, comp)    // 'S' -> seasons.html?season=2000s when the index has it, else null
```

**Decisions:**
- **Rows are added after the league's checks and before careers are built.** `F` codes never take part in `find_aliases`, and never take over a name from `player_index`: a name that already leads to a player keeps leading there.
- **Season row:** `season_code` stays `E2000`, plus `comp: 'S'`. An average uses the games that have the figure (minutes, PIR); with none it is `null`, and the career average leaves the season out.
- **Player and Finder files** need no new column: the game code tells the competition. Both competitions share `finder/2000.json` and the team file.
- **Records:** `records.json` gets `suproleague: [codes]`, the listed players with such a season. They carry the mark in career lists; a season-list row of 2000-01 carries it as "2000-01 SuproLeague". Same for the seven Game Highs lists; PIR ranks only games that have one.
- **Compare, career page:** the row says "2000-01 SuproLeague"; a total that includes it has `SUPRO_TOTALS_NOTE`. PIR charts skip the season instead of drawing 0.
- **Finder:** a choice "EuroLeague and SuproLeague / EuroLeague only / SuproLeague only", first one by default, kept in the address as `comp=E` or `comp=S`, no key for both. Old addresses mean both. When a search uses PIR, plus-minus or starters and 2000-01 is in range, one line says: "SuproLeague games have no PIR, plus-minus or starters, so this search leaves them out." A condition on a missing value never matches, also with "at most".
- **Streaks** run through a player's games in order of date, whatever the competition; the filter decides which games there are.

- [ ] **Step 1: Failing tests.**

```python
def test_bodiroga_career():         # 2000-01 row: comp 'S', team PAN, 24 games, 427 points, pir None; career points = the sum of his season rows
# before: test_top_25_career_points_unchanged           same codes in the same order
def test_new_player_with_a_name_already_on_the_site():  # own file under his F code; the index still leads to the other one
def test_minutes_average_leaves_out_the_broken_games():
def test_no_missing_value_is_written_as_zero():         # pir and pm null in every file for game codes above 1000
def test_highs_rank_supro_games():      # made-up rows: a SuproLeague game ranks by its value, and is on no PIR list
# before: number 1 of each real list unchanged; 21 rebounds (APD) is on the list
def test_build_without_the_folder():                    # made-up cache: no `comp`, no `suproleague` key, no F code anywhere
# before: files of players outside the season unchanged with the folder; all files unchanged without it
```

```js
test('isSupro, seasonId and seasonName')
test('a PIR condition never matches a SuproLeague row, with either comparator')
test('comp in the address: both by default, E, S, nonsense means both')
test('the note appears only with a PIR, plus-minus or starter condition and 2000-01 in range')
test('a career table row and a total show the mark and the note; a missing PIR is a dash')
test('season links: 2000 leads to the EuroLeague, 2000 with S to 2000s, null when the index lacks it')
```

- [ ] **Step 2:** Run them; expected: failures.
- [ ] **Step 3:** Implement the Python side and rebuild. Read the difference: only players of the season, 2000's finder files, records, highs and the index files change.
- [ ] **Step 4:** Implement the pages. Search needs nothing beyond the index; check that "Henefeld" is found.
- [ ] **Step 5:** All Python and JS tests; look at Bodiroga, Fotsis, one new player, Records and the Finder at 1280px and 360px.
- [ ] **Step 6:** Commit code and data: `feat: the SuproLeague in careers, records, Game Highs and the Game Finder`.

---

### Task 4: Teams

**Files:**
- Modify: `build_clubs.py`, `build_seasons.py`, `build_series.py`, `build_awards.py`, `awards.py`, `build_rivalry_notes.py`, `rivalry_notes.py`, `build_round_hooks.py`, `round_hooks.py`; `docs/clubs.js`, `clubs-core.js`, `seasons.js`, `seasons-core.js`, `series.js`, `series-core.js`, `awards.js` and its core, `hub-hooks.js`, `greatest-teams-core.js` and `how-the-game-changed.js` (only their old note, see Task 5)
- Data: `docs/data/clubs/`, `season_pages/`, `series/`, awards, rivalry notes, `round_hooks.json`, `on_this_day.json`
- Test: the tests of these files; create `tests/test_supro_teams.py`

**Interfaces:** consumes Task 2's `comp` keywords and Task 3's JS helpers.

**Decisions:**
- **Each builder** runs its functions once on the league's table and once on the SuproLeague's, then merges by club. All-time parts of a club page (leaders, records, longest runs) use both tables together. A club's `finals` holds its own competition's final for 2000-01, so a club never sees the other's.
- **`season_pages/index.json` and `series/index.json`** get a separate key `suproleague: {row}` beside `seasons`. The list `seasons` stays as it is, so older JavaScript and `prev`/`next` still see one 2000. The new pages put the row under 2000-01 EuroLeague in lists and pickers.
- **Names:** with the row present, the two entries read "2000-01 EuroLeague" and "2000-01 SuproLeague"; other seasons keep their label. The two pages link to each other at the top. `2000s.json` has no `prev` or `next`, and the arrows go to the EuroLeague's neighbours.
- **`parseQuery` and `parseState`** accept `2000s` as well as four digits and return `{season: 2000, comp: 'S'}`; any other letter is still "no such season". Series links from a SuproLeague page carry `season=2000s`.
- **Order of a build:** series before clubs and seasons, as now. `load_series` learns the id.
- **What a SuproLeague season page has:** format line, champion, final, summary, both group tables, series, ratings, leaders by points, rebounds, assists and the rest without PIR or impact, best games by points, and notes. No trend tiles. Notes: no PIR, starters or coaches; Siena ("The game logs of Ron Rowan of Siena are missing, so Siena's team figures are left out."); the credit (Task 5).
- **Titles:** `build_clubs` leaves 2000 out of the earlier titles of a club whose rows count it, so Maccabi's total stays the same and its 2001 title moves into the count. Without the folder `club_history` still supplies it. Awards calls `titles` per competition and merges. Every list of champions shows Virtus Bologna and Maccabi, each with its competition.
- **Awards' `born`** gets the dates of new players from `people`; the league's birth-date file is not touched.
- **Head-to-Head facts:** meetings count both. A fact about one SuproLeague game says "SuproLeague", not "EuroLeague"; a count that includes one says "EuroLeague and SuproLeague". Milestones and names of active players are otherwise as before.
- **On this day:** a game without PIR is ordered by its points among the others' PIR, has `pir: null`, and its text names the SuproLeague.
- **Clubs' five new pages** and the list count come from the data; no logo is needed.

- [ ] **Step 1: Failing tests.**

```python
def test_maccabi():                 # row 2000 comp 'S', finish title, 1st in group B, 15-3 in the groups; `earlier` without 2000; counted and earlier titles together have 2000 once
def test_two_champions_of_2000():   # index: seasons' row VIR, suproleague row TEL; awards titles hold players of both; nobody has the season twice
def test_five_new_clubs():          # SPL, IRA, LEV, RAA, LUL have a page with one season
def test_fenerbahce_has_no_supro_season():      # it is Ulker's
def test_season_page_2000s():       # 2 tables of 10, 8 + 4 series, final 81-67, no trend, no pir leaders, best game by points
def test_season_page_2000_is_the_euroleague():          # champion VIR; before: changes only by its link
def test_head_to_head_words():      # PAN-TEL: the final of 2001 is called SuproLeague, never EuroLeague
def test_on_this_day_has_no_zero_pir():         # 05-13 has the final's best game with pir null
def test_builds_without_the_folder():           # made-up cache: no `comp`, no `suproleague` key, no 2000s file
# before: coaches, greatest teams, league history, starts and all other seasons unchanged with the folder; everything unchanged without it
```

```js
test('season=2000 is the EuroLeague, 2000s the SuproLeague, 2000x and 2001s are unknown')
test('lists and pickers show two entries for 2000-01, the EuroLeague first; without the row one entry with the plain label')
test('the bracket of 2000s has a round of 16 and a Final Four')
test('a club row shows SuproLeague in the wide table and S with an explanation in the narrow one')
test('series and season links from a SuproLeague page keep 2000s')
```

- [ ] **Step 2:** Run them; expected: failures.
- [ ] **Step 3:** Implement the builders, rebuild in pipeline order, read the difference.
- [ ] **Step 4:** Implement the pages.
- [ ] **Step 5:** All tests; look at Maccabi, Panathinaikos, Split, Siena, both 2000-01 season pages, the final's series page, Awards and Head-to-Head at 1280px and 360px.
- [ ] **Step 6:** Commit code and data: `feat: the SuproLeague on club, season, series, awards and head-to-head pages`.

---

### Task 5: Texts, credit and final checks

**Files:**
- Modify: `docs/about.html`, the old notes in `docs/clubs.js`, `docs/seasons.js`, `docs/greatest-teams-core.js`, `docs/how-the-game-changed.js`, the Coaches note, `README.md`, `CLAUDE.md` (one line on `data_cache/suproleague/`), `superpowers/reference/` (`sources.md`, `players.md`, `teams.md`, `frontend.md`), `superpowers/feature-ideas.md`, `superpowers/ui-ux-backlog.md`
- Test: the About tests, `tests/test_league_spelling.py`, `tests/test_suproleague.py`

**Decisions:**
- **Credit:** "SuproLeague statistics: FIBA", linked to the competition's page on fiba.basketball, on `2000s` season and series pages and in About. The site-wide credit to euroleague.net stays.
- **About**, section on the early seasons: the split and both champions; that these games count and are marked, so totals can be higher than official ones; what is missing; Siena; players' pairs checked by hand. Update every quoted number that moved (games, players, clubs, Game Highs' game count).
- **Old notes** that say clubs played in another competition now link to `seasons.html?season=2000s`, and stay as plain text where the season is not in the index. Coaches says that it counts EuroLeague games only.
- **Reference** (`sources.md`): how to refetch, that the pairs are reviewed by hand, how to take the data out (delete the folder, rebuild; the pages follow), and what the 1990s would reuse.

- [ ] **Step 1: Failing tests:** the credit on both pages and in About; About's numbers against the data; `test_no_zero_for_missing` over all published files with game codes above 1000.
- [ ] **Step 2:** Write the texts; run the tests.
- [ ] **Step 3: Final checks.** Full rebuild with `refresh_all.py --no-fetch`; then once more with the folder moved aside into the scratch directory, compared with Task 1's "before" (byte for byte, time stamps aside), and put back; `git status` clean afterwards. All Python and JS tests.
- [ ] **Step 4:** Ten careers (Bodiroga, Fotsis, Diamantidis, Pachulia, Turkcan, Besok, Papadopoulos and three new players), five clubs and both season pages read against FIBA's saved pages, at 360px too. List them in the report.
- [ ] **Step 5:** Commit: `docs: the SuproLeague in About, the notes and the reference`.
