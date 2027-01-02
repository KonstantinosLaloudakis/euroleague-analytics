# Exact Career Shooting Percentages

**Goal:** the career 2P%, 3P% and FT% of every player equal makes / attempts of his games, to one decimal. Approved by the owner on 2027-01-02; no merge, no push.

**Cause:** `fetch_player_career_stats.attempt_weighted_pct` rebuilds makes and attempts from per-game season averages rounded to 1 or 2 decimals (Hayes `010390`: 83.6% from three, 3 of 7 in the box scores). Measured on 2,760 careers since 2000-01: 1,938 change, 468 / 531 / 801 by more than 0.5 points.

**Way:** a season row already keeps exact sums in `tot` (`player_pages.season_totals`), which `_total` prefers to averages x games. The makes and attempts go the same way.

## Task 1

**Files:** `player_pages.py`, `fetch_player_career_stats.py`, `eurocup.py`; outputs of `build_player_pages.py`; tests `tests/test_player_pages.py`, `tests/test_fiba_players.py`, `tests/test_supro_players.py`, `tests/test_eurocup.py`; `superpowers/reference/players.md`, `docs/about.html` if it says how the percentages are made.

- [ ] **Step 1, failing tests:** a league row with rounded averages and games 1 of 1 and 2 of 6 gives 42.9 in the career; a career with a row that has no `tot` (no box scores) still mixes its average x games in; no attempts gives None; FIBA rows with games that miss a figure (`have`) count only what the games have. On the published data: every career percentage equals `_pct` of the sums over all its stored games (EuroLeague, FIBA's seasons, SuproLeague), for every career whose rows all have `tot`; list how many do not and why.
- [ ] **Step 2:** `season_totals` also gives `fg2_made, fg2_att, fg3_made, fg3_att, ft_made, ft_att`; `attempt_weighted_pct` uses `tot` where a row has the key, as `_total` does, with no second copy of that rule. Season rows' own percentages and every average stay as they are.
- [ ] **Step 3:** `eurocup.careers` need not overwrite the percentages any more: drop that loop if its output stays the same.
- [ ] **Step 4:** rebuild with `build_player_pages.py`. Against HEAD only these may differ: `tot` of the season rows, the three career percentages, and the "Career Avg 2P%" lists of `records.json`. The EuroCup career figures stay the same. This PC's `data_cache/player_games_2026.csv` can differ from the published data: run `fetch_player_games.py` first and say what still differs. Commit none of the two untracked `*_fetched.json` files.
- [ ] **Step 5:** every page that shows or ranks by these figures (Careers, Compare, Records, saved cards) reads the changed fields; say where you looked. Growth of `docs/data/careers` in MB.
- [ ] **Step 6:** a table of the 15 largest changes with 100 or more attempts, and the players who enter or leave a top 10 of a 2P% list.
- [ ] **Step 7:** all tests pass (`.superpowers/sdd/runtests.py`); commit by name.

Out of scope, for the owner: career averages (PPG and others) come from rounded season averages too; about 150 to 190 careers are off by 0.1 in each.
