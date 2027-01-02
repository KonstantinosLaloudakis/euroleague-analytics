# Replay's Box Score Shows the Official Figures

**Goal:** Game Replay's box score, player impact and four factors count every shot, block and foul, and PIR is the official one, in every season since 2007-08. Approved by the owner on 2027-01-02; no merge, no push.

**Cause:** `preprocess_wp_data.extract_advanced_stats` knows only the play codes `2FGM`, `2FGA`, `3FGM`, `3FGA`. The feeds of 2008-09 to 2014-15 write most two-pointers as `LAYUPMD`, `LAYUPATT` and `DUNK`, and blocked shots are `2FGAB` and `3FGAB` up to 2016-17. So points are too low for about 60% of the players in seven seasons, and shooting percentages, impact and four factors are off. `docs/app.js` works PIR out with a formula of its own: no fouls, no blocks against, half a point a missed free throw; about 78% of the lines are wrong.

**Way:** the play-by-play with all codes gives the official figures. Measured with `.superpowers/sdd/replaybox/m.py` on about 104,000 player lines of 20 seasons: 21 differ in PIR, all by 1; points, assists, blocks never. No second source is needed, and the daily Replay job, which lacks the box scores of the season being played, can do it alone.

PIR = PTS + REB + AST + STL + BLK + fouls drawn (`RV`) - missed shots - missed free throws - TO - shots blocked (`AG`) - fouls committed (`play_codes.FOULS` and `OF`).

## Task 1

**Files:** `preprocess_wp_data.py`, `docs/app.js`, `tests/test_wp_replay_pipeline.py`, `tests/js/replay-page.test.js`, `docs/data/{2007..2026}/*.json`, `superpowers/reference/frontend.md`, `docs/about.html` if it says anything about these figures.

- [ ] **Step 1, failing tests:** a small play-by-play with every shot code, blocked shots, both kinds of fouls and free throws gives the right line, PIR, impact and four factors; two teammates with the same surname stay two lines; on the cached play-by-play (skip without it) the lines of one game of each feed (2007-08, 2010-11, 2016-17, current) equal the official box scores; the page shows the file's PIR and its sum, and a dash where a file has none.
- [ ] **Step 2:** one table of play code -> figures for box score, impact and four factors; reuse the sets that exist (`lineup_utils.FGA_TYPES`, `possessions.MAKE_POINTS`, `play_codes.FOULS`) instead of a fourth copy. Keep the JSON's shape; a box line gains `pir`. Box lines are keyed by player id, not surname; same surnames in one team get an initial, in the box score and in the impact list alike. Errors are not swallowed silently: say which game and part failed.
- [ ] **Step 3:** `docs/app.js` shows `pir` from the file, for the total too.
- [ ] **Step 4:** look for the same mistake elsewhere: every module that names `'2FGM'` (`git grep`) and reads seasons 2008-09 to 2014-15. Report, fix nothing outside the files above.
- [ ] **Step 5:** rebuild all 20 seasons (`preprocess_wp_data.py`, seasons at the same time). Against HEAD only `adv.b`, `adv.i` and `adv.f` may differ: not the timeline, `w0`, runs, quarters, lineups, shots, `games.json` or `seasons.json`. If anything else moves, keep HEAD's value for it and say why it moved.
- [ ] **Step 6:** check the published files against the official box scores for all games: lines compared, figures that differ, by season and figure; eFG%, TOV%, ORB% and FT rate against `data_cache/team_totals_{S}.json`.
- [ ] **Step 7:** wording in the reference and, if needed, About; all tests (`.superpowers/sdd/runtests.py`); commit by name.
