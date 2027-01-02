# Exact Career Averages

**Goal:** every career per-game average (points, rebounds, offensive and defensive rebounds, assists, steals, blocks, turnovers, PIR) is the sum over the player's games divided by the games, to one decimal. Approved by the owner on 2027-01-02; no merge, no push.

**Cause:** `fetch_player_career_stats.career_summary` weights season averages that are already rounded to one decimal. Measured on 2,760 careers since 2000-01: 150 to 190 are off by 0.1 in each average.

**Way:** as for the percentages (`superpowers/plans/2027-01-02-career-percentages.md`): the exact sums go into `tot` of a season row, and `_season_sum` reads them.

## Task 1

**Files:** `player_pages.py`, `fetch_player_career_stats.py`, `eurocup.py`; outputs of `build_player_pages.py`; tests `tests/test_player_pages.py`, `tests/test_fiba_players.py`, `tests/test_supro_players.py`, `tests/test_eurocup.py`; `superpowers/reference/players.md`; `docs/about.html` (the Careers line on how career figures are made); `docs/records.js` (`careerSub`/`avgSub` "GP-weighted average" and the legend "Career averages = GP-weighted").

- [ ] **Step 1, failing tests:** a league row with rounded averages gives the exact career average; rows with and without `tot` mix; a figure that some FIBA games lack is divided by the games that have it (`games_with`); a figure nobody has stays None; a career's `ppg` equals `total_pts` / games to one decimal. On the published data: every career average equals the sum over the stored games divided by the row games that have the figure, for every career.
- [ ] **Step 2:** `tot` keeps every average of `_AVERAGES` (drop `_TOTALS` if it is then the same list); `career_summary` takes the averages from `_season_sum` over `games_with`. Divide by the season row's games, as GP and the totals beside it do: in a few rows the league counts another number of games than the box scores; list them. Season rows' own figures, GP, totals and percentages stay as they are.
- [ ] **Step 3:** `eurocup.careers` need not overwrite the averages any more: drop that loop if its output stays the same.
- [ ] **Step 4:** rebuild with `build_player_pages.py`. Against HEAD only these may differ: new keys in `tot`, the nine career averages, and the lists of `records.json` that rank by career averages (with their name lookup). EuroCup career figures stay the same. Changes that come only from this PC's newer `data_cache/player_games_2026.csv` are restored to HEAD, not committed; if they reach a career file, say so.
- [ ] **Step 5:** wording: About, Records and the notes say that career averages are the sum of the games divided by the games; PIR included. No claim that a league season row is exact.
- [ ] **Step 6:** tables for the owner: careers changed per average and the largest change; changes of 0.2 or more with the reason; who enters or leaves a top 10 of a Records list of career averages. Growth of `docs/data/careers`.
- [ ] **Step 7:** all tests pass (`.superpowers/sdd/runtests.py`); commit by name.
