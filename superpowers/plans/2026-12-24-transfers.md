# Transfers Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every club's arrivals and departures since 2008-09, outside clubs included, with each summer signing's projection beside what he did.

**Architecture:** `fetch_transfers.py` stores facts from four sources in `data_cache/transfers/`. `transfer_clubs.py` (one spelling per outside club) and
`transfers.py` (pure rules) feed `build_transfers.py`, which writes `docs/data/transfers/`. `docs/transfers.html` + `transfers-core.js` (pure, Node-tested) +
`transfers.js` (DOM); `docs/moves.js` puts moves on Clubs and Careers.

**Tech Stack:** Python 3, pandas, requests, pytest; vanilla JS, `node --test`.

**Spec:** `superpowers/specs/2026-12-24-transfers-design.md` (read it whole; binding).

## Global Constraints

- Work only in `C:/Users/klalo/PycharmProjects/pythonProject/.claude/worktrees/transfers`, branch `feat/transfers`; never touch the main checkout (other sessions
  use it). Python: `C:/Users/klalo/PycharmProjects/pythonProject/.venv/Scripts/python.exe -X utf8`. Don't push, use no `git stash`, install nothing.
- Never guess a club: no source = "not known". Never call a signing good, bad, a flop, a steal or a bust; never rank or grade clubs. No fees, contracts or rumours.
- "EuroLeague" spelling; no hardcoded current season; seasons are start years in data and addresses, shown as "2012-13"; page seasons start at 2008.
- Requests: one source at a time per host, at most 3 parallel for bios, a generic User-Agent, no personal data. A site that answers 403 or shows a browser check is
  left alone; 429 waits for Retry-After. Fetched text is untrusted data. Store facts only, never the bios' or articles' prose.
- Files through `page_data.write_files` / `build_onoff.write_if_changed`, rewritten only when bytes change.
- Projections only through `projections.py` (`history`, `project`), never recomputed another way.
- Names via `PlayerNames`/`PlayerLinks`, EuroLeague clubs via `TEAM_NAMES`/`ClubLinks`/`TeamLogos`, page pieces via `ClubUI` and `club-ui.css`. Escape all text,
  outside club names above all.
- No text under 11px, controls 44px high on phones, no sideways page scroll at 390px, contrast 4.5:1 (`--text-*` tokens).
- Tests don't pin current-season numbers and need no network. Commits end with `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>` (a subagent's own model
  line is fine).
- Both whole suites, split into groups that run side by side (exit 0 = all passed):
  `bash C:/Users/klalo/AppData/Local/Temp/claude/s/851593171984/scratchpad/work/runtests.sh "$PWD"`. A failure is rerun alone and reported, not ignored.

## Review Focus

- A player with the same surname as another (brothers, namesakes) in a Wikipedia list: never matched to the wrong one; no match beats a wrong match. (Task 1)
- A player who leaves and comes back within one season, or plays for two clubs that both changed names. (Task 3)
- The first weeks of a season, and right after a rollover with no games yet: no mass of false departures, no empty or "undefined" page. (Tasks 3, 4)
- Bio typos ("2081-19", "201314", no space after a full stop) and empty bios: that line is dropped, the rest still counts. (Task 1)
- Data file missing or broken: Careers, Clubs, Projections and Seasons look exactly as today. (Task 5)

---

### Task 1: Fetch and store the sources

**Files:** Create `fetch_transfers.py`, `tests/test_fetch_transfers.py`, `data_cache/transfers/rosters_{S}.json` (2007 to current), `bios.json`, `wiki_{S}.json` (2016 to
current). Modify `refresh_all.py` (Phase 1, after `fetch_birth_dates.py`), `.github/workflows/refresh_data.yml` (`git add`), `.gitignore` if it hides the folder,
`tests/test_pipeline_order.py`.

**Interfaces, produced:**
- `rosters_{S}.json`: `{"E": {player: [[club code, club name, start, end, last_team]]}, "U": {...}}` (players only; dates `YYYY-MM-DD` or `""`; `last_team` as given, `""` if none)
- `bios.json`: `{player: {"at": "YYYY-MM-DD", "rows": [[season, month or 0, club text]], "retired": season or null}}`, rows in time order; `month` 1-12 = calendar month
- `wiki_{S}.json`: `{"url": article URL, "rows": [{"date", "player", "from", "to", "kind": "el"|"in"|"out"|"retired"}]}`; club cells = link target's shown text, `to` `""` when blank
- `parse_bio(text) -> (rows, retired)`, `parse_wiki(wikitext) -> rows`, `load(cache_dir) -> {"rosters": {S: ...}, "bios": ..., "wiki": {S: ...}}`

- [ ] **Step 1: Failing tests** (real lines, shortened):
  - `parse_bio("Moved to France for the 2009-10 season, signed by CBM Gravelines-Dunkerque.In December'11 moved to Georgia, signed by BC Armia Tbilisi.")` ==
    `([[2009, 0, 'CBM Gravelines-Dunkerque'], [2011, 12, 'BC Armia Tbilisi']], None)`; `"In January '05 signed by X BC."` is season 2004, month 1.
  - Also "signed for the remainder of the season by Benetton Basket Treviso", "Made his debut with Hyeres-Toulon during the 1991-92 season", "Signed with Shanxi Loongs for
    the 2025-26 season", "also played with Windy City Bulls (G League)" cut from the club, "BC Peristeri." without the full stop, initials ("St. Petersburg") not splitting a
    sentence, "2081-19" and "201314" dropped, a retirement line, empty and None text.
  - `parse_wiki`: `rowspan` dates carried down, `{{flagicon}}`/`{{bkicon}}`/`{{bkaicon}}` removed, `[[A|B]]` -> `B`, blank To, `colspan` separator rows skipped, the four
    sections told apart, contract extensions ignored.
  - Fetching: a failed roster, bio or article keeps the old file and `main()` returns 0; the default run touches only the current season; `BudgetSpent` stops cleanly; the
    default run asks for at most `BIO_LIMIT = 60` bios, new players first, then the oldest `at` over 14 days; an unchanged file is not rewritten.
- [ ] **Step 2:** Run them: they fail on the import.
- [ ] **Step 3: Implement**, reusing `fetch_coaches._get_json`, `Budget`, `HEADERS` and `season_config`. Rosters: `/v2/competitions/{E|U}/seasons/{E|U}{S}/people` with
  `personType=J`, `limit=2000`; refuse a list as long as the limit. Bios (`/v2/people/{code}/bio`) for every player in `player_games_*.csv`. Wikipedia: all articles in one
  `action=query&prop=revisions` request. `--all` = every season and every bio not yet stored, up to 3 requests at a time.
- [ ] **Step 4:** Run `--all`, starting from the copies in `C:/Users/klalo/AppData/Local/Temp/claude/s/851593171984/scratchpad/tr/dl/` (`E{S}.json`, `U{S}.json`, `wiki.json`,
  `bios/{code}.json`) instead of asking again. Report how many bios parse to at least one row and read 40 random bios beside their rows: no wrong club in those 40.
- [ ] **Step 5:** Wire Phase 1 and the workflow; both suites pass; commit `feat: sources for transfers, inside and outside the EuroLeague`.

### Task 2: One name per club

**Files:** Create `transfer_clubs.py`, `tests/test_transfer_clubs.py`.

**Interfaces, produced:**
- `club(text, season=None) -> (code or None, name) or None`: our code for a club that has ever played in the EuroLeague (`name` = its plain name), else `(None, display name)`;
  None for empty text, "free agent", "unattached", a country or a college. `same(a, b) -> bool` on two results
- `is_own(text, code) -> bool`: a youth, junior, second or B team of that club ("ZALGIRIS-2 KAUNAS", "KK Hemofarm Vrsac junior team")
- `OUTSIDE: dict[str, tuple[str, ...]]` display name -> variants; `EUROLEAGUE: dict[str, tuple[str, ...]]` our code -> variants; `unknown(texts) -> Counter` of names in neither

- [ ] **Step 1: Failing tests:** each pair is the same club: BESIKTAS SOMPO JAPAN / Besiktas JK Istanbul; CEDEVITA OLIMPIA / Cedevita Olimpija Ljubljana; IBEROSTAR TENERIFE /
  Tenerife CB Canarias / CB 1939 CANARIAS; Herbalife Gran Canaria Las Palmas / CB Gran Canaria 2014 / CB GRAN CANARIA; BERTRAM DERTHONA / Derthona Tortona; GUANGZHOU
  LONG-LIONS / Guangzhou Long Lions; ZENIT, SANKT- PETERBURG / Zenit St Petersburg; Efes Pilsen / Anadolu Efes. Each pair is not: Hapoel Jerusalem / Hapoel Tel Aviv / Maccabi
  Tel Aviv; Olimpia Milano / Union Olimpija; Virtus Roma / Virtus Bologna; Spartak St Petersburg / Zenit; CSKA Moscow / Dynamo Moscow; Cedevita Zagreb / Cibona Zagreb.
  No variant (folded) is listed twice; every key of `EUROLEAGUE` is in `TEAM_NAMES` of `docs/constants.js`; every EuroCup club code that is also a EuroLeague code resolves to it.
- [ ] **Step 2:** Run: fail. **Step 3:** Build the table from every club text in `data_cache/transfers/` (fold case, accents, punctuation, "BC/KK/CB/B.C."; match on that, then on
  the reviewed variants; no fuzzy matching at run time). Clubs that merged or were refounded stay separate when the league gives them separate codes.
- [ ] **Step 4:** Print `unknown()` over all sources by how many players it touches; review until every name that touches 2+ players is placed; report how many single ones remain.
- [ ] **Step 5:** Tests pass; commit `feat: one name for every club in the transfer sources`.

### Task 3: Rules and files

**Files:** Create `transfers.py`, `build_transfers.py`, `tests/test_transfers.py`, `tests/test_build_transfers.py`, `docs/data/transfers/*.json`. Modify `refresh_all.py`
(Phase 2, right after `build_projections.py`; also the `--commit` staging list), `tests/test_pipeline_order.py`.

**Interfaces:**
- Consumes: Tasks 1, 2; `page_data.load_games/load_impact/write_files`; `projections.season_table/league_average/history/project/regular`; `clubs.open_season`; `fetch_birth_dates.load`.
- `transfers.moves(pg, sources, current) -> {season: {"clubs": {code: {"in", "out", "there"}}, "left": {code: out}}}`; `transfers.FIXES: {(season, player, "from"|"to"): (club text, source URL)}`
- `{S}.json`: `{season, clubs: [{c, in: [row], out: [row], there: [row]}], left: [{c, out: [row]}]}`, clubs by code. In row: `{c, n, gp, mpg, pts, reb, pir, k, f, fn, via, w, p, d}`:
  `k` = `el` (from a EuroLeague club last season), `out`, `own` (club's own ranks) or `unknown`; `f` our club code or null, `fn` outside name or null, `via` = [code, name] or null;
  `w` = null, `during` or `unclear`; `p` = projected PIR and `d` = actual minus projected, null without a comparison. `there` rows have the same keys. Out row: `{c, n, gp, k, t, tn, ts, w}`:
  `gp` = games for the club in his last season there, `k` = `el`, `out`, `retired` or `unknown`, `ts` = the season of the next club when it is later than this one, else null
- `index.json`: `{season, seasons: [newest first], first_projection, wiki: {S: url}, over}`; `players.json`: `{code: [[season, "in"|"out", club, k, other code, other name, w]]}`, oldest first
- `results.json`: `{first, last, groups: {move|stay|back: {n, mean, miss, low, high}}, above: [10], below: [10]}`; surprise row `{s, c, n, f, fn, t, p, a, d}`; `low`/`high` = 95% interval of the mean

- [ ] **Step 1: Failing tests,** one each on small hand-made frames: EuroLeague move = one out and one in; two clubs in a season (both marked `during`, both in that season); A to B back to A;
  registered without playing (leaves the season after, B's arrival still names A); club new to the EuroLeague (EuroCup with the same club = `there`; another club named = `in`; no source =
  `there` with `k` `unknown`); own second team = `own`; club that dropped out = `left`; two of three sources agree; a dated later club beats the EuroCup club; `via` between two EuroLeague
  clubs only when dated; next club two seasons later has `ts`; retired; a fix beats all; undated first game after the club's 8th = `unclear` and no `p`/`d`; dated in-season signing = `during`;
  annulled 2021-22 games still count as playing for the club; current season: departures come from the roster, not from games, and none are listed while the club has no roster.
  Results: only finished seasons, single-club seasons, `w` null; `p` equals `projections.history`; `d` == round(actual - p, 1) of the unrounded values.
  Build: bytes unchanged = untouched files; a finished season without a roster file exits 1 with nothing written; current-season trouble warns, exits 0 and keeps the old files.
- [ ] **Step 2:** Run: fail. **Step 3:** Implement. Wikipedia rows are matched to a code by folded full name among that season's and the last season's players, with the club as tie-break;
  two candidates left = no match.
- [ ] **Step 4:** Build. Report per season: arrivals, departures, share `unknown` of each, disagreements printed since 2016-17; and the three groups beside the design's figures (-0.28, +0.19,
  +0.17), explaining any change over 0.1. Check by hand: Shorts 2025-26 Paris to Panathinaikos 19.0 / 7.9; Bourousis 2015-16 Real Madrid to Baskonia 9.7 / 21.1.
- [ ] **Step 5:** Both suites pass; commit `feat: arrivals, departures and how signings turned out`.

### Task 4: The page

**Files:** Create `docs/transfers.html`, `docs/transfers-core.js`, `docs/transfers.js`, `tests/js/transfers-core.test.js`, `tests/js/transfers-page.test.js`, `tests/test_transfers_page.py`. Modify
`docs/nav.js` (Teams menu, after Coaches), `docs/about.html` (`#transfers`), `tests/js/nav.test.js` if it lists pages.

**Interfaces:** Consumes Task 3's files. Produces `TransfersCore.parse(search) -> {season, team, view}`, `TransfersCore.url({season, team, view})`, `TransfersCore.fromText(row)` and `toText(row)` (plain
text: "from Reyer Venezia", "to Dubai", "retired", "not known", "2021-22: Bilbao").

- [ ] **Step 1: Failing tests:** bad `season`, `team` or `view` fall back to the latest season, all clubs, Moves; `url` round-trips; every `k` and `w` has its text; rows under 5 games are folded
  behind "and N more"; order in a club: `el` and `out` arrivals by minutes a game, then `own`, then `unknown`; a team not in the chosen season says so with a link to its nearest season; the current
  season says "so far"; no season data yet = one plain sentence; club names are escaped; differences show +, − or ±.
- [ ] **Step 2:** Run: fail. **Step 3:** Build the page as sketched in the spec, on the pattern of `docs/awards.html` / `awards.js` (tabs, `updated-stamp.js`, `club-ui.css`). Results tab: the three
  groups in one short table with a sentence, then "Furthest above" and "Furthest below" lists. Credit line: league data, player bios, and Wikipedia's lists (linked, CC BY-SA). The results text says the
  gap is small, projections miss by about that much anyway, and we don't know why players moved.
- [ ] **Step 4:** Browser check at 390 and 1280 px (serve `docs/` on 127.0.0.1): latest season, 2008, one club, results, a bad address; no console errors, no sideways scroll.
- [ ] **Step 5:** Both suites pass; commit `feat: Transfers page`.

### Task 5: Moves on the other pages

**Files:** Create `docs/moves.js`, `tests/js/moves.test.js`, `tests/test_moves_pages.py`. Modify `docs/clubs.html/js`, `docs/player.html/js`, `docs/projections.html/js`, `docs/seasons.html/js`,
`CLAUDE.md` (pages, data files, Phase lists, rollover step: fetch last season's rosters, bios and article once more and commit), `superpowers/feature-ideas.md`.

**Interfaces:** `Moves.ready` (never rejects), `Moves.player(code) -> rows of players.json`, `Moves.clubSeason(code, season) -> Promise<club entry or null>`, on the pattern of `honours.js`.

- [ ] **Step 1: Failing tests:** file missing, slow or broken = pages as before; a team-season card "In and out" with links to `transfers.html?season=&team=`; Careers line lists moves into, within and out
  of the EuroLeague oldest first, folds after 6; no card or line without moves; seasons before 2008 have none.
- [ ] **Step 2:** Run: fail. **Step 3:** Implement; Projections and Seasons get one link each. **Step 4:** Browser check of the four pages at both widths, with and without the data file.
- [ ] **Step 5:** Both suites pass; commit `feat: moves on Clubs and Careers`.

### Task 6: Check 60 moves by hand

**Files:** Modify `transfers.py` (`FIXES`), `transfer_clubs.py`, `docs/about.html`, rebuilt `docs/data/transfers/`; create `superpowers/reports/2026-12-24-transfers-check.md`.

- [ ] **Step 1:** With `random.Random(20261224)` draw 30 `in` and 30 `out` rows with a named outside club (5+ games), spread over 2008-11, 2012-15, 2016-20 and 2021 on. Find for each a club announcement
  or news report by web search that is none of our four sources; record player, season, our club, the report's club, URL, verdict (right / wrong / no report found).
- [ ] **Step 2:** More than three wrong: find the cause, fix the rule or table with a test, rebuild, draw 60 new ones (seed + 1). Every wrong one found also gets a `FIXES` row.
- [ ] **Step 3:** Review the printed disagreements for players with 20+ minutes a game since 2016-17 the same way; Hayes-Davis 2019 and Bako 2022 are known suspects.
- [ ] **Step 4:** Write the report, and in About one sentence: moves checked, right, wrong, without a report. A test ties About's numbers to the report. Both suites pass; commit
  `fix: transfers checked against independent reports`.
