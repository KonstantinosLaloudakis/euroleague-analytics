# Replay's Lineups and Shot Chart Know Who Is Who

**Goal:** Game Replay's "Top Lineups" shows the lineups that really played, with their real minutes and margin, and its shot chart tells two teammates with one surname apart. Approved by the owner on 2027-01-02 (the same-surname mistake); no merge, no push.

**Cause:** `preprocess_wp_data.extract_advanced_stats` starts every game with an empty court and adds a player only at his first `IN` row. The starting five's first stretch never counts, nor does any lineup with a starter who has not yet come back in. Against the rotation files, over all seasons: about half the listed margins are wrong, 15% by 3 points or more (more in 2007-08 to 2010-11), a tenth of the minutes by 2 or more, and the starting fives are often left out. Players are also told apart by surname only: two Joneses are one player, and one going to the bench takes both off.

**Way:** `build_rotations.py` already has the right stints (`lineup_utils.extract_stints_detailed`), and the page already loads its file for the Rotation card. So the lineups go into the rotation file and the page draws them from there. The Replay file's `adv.l` is no longer written or read.

## Task 1

**Files:** `rotation.py`, `build_rotations.py`, `preprocess_wp_data.py`, `docs/app.js`, `docs/rotation-core.js`, `docs/replay.html` if needed; their tests; `docs/data/rotations/{S}/*.json`; the Replay files of games whose shots change; `superpowers/reference/` (`players.md` Rotations, `frontend.md` game files), `docs/about.html` where it speaks of Replay's lineups.

- [ ] **Step 1, failing tests:** a made-up game: the starting five's opening stretch counts, a five that plays twice is added up, two teammates with one surname are two people, the margin follows the order of plays (free throws after a substitution at the same clock), a five under 1.5 minutes is not listed, ties. On the rotation files: a player's margin equals the sum over his lineups; a team's over all its lineups equals the final margin.
- [ ] **Step 2:** the rotation file gains `lu`: per team the lineups the page lists, by the rule of today (at least 1.5 minutes; the two best margins, and the worst when it is negative and not one of these two), each as the five players' places in `players`, seconds and margin. Equal margins: the longer time first, then the order of `players`. Everything else in the file stays as it is.
- [ ] **Step 3:** the page draws Top Lineups from it, names as on the rest of the page (surname; two of a team with one surname get an initial), escaped. A game without a rotation file says that its lineups are not known. Opening another game never leaves the last one's lineups. Seasons with approximate clocks (`approx`) say so if the Rotation card does.
- [ ] **Step 4:** `preprocess_wp_data.py` no longer makes `l`. Its shots take the label of the box score by player id (`ID_PLAYER`), so the chart says "C. Jones" too; a player without a box line keeps his surname; shots kept from a published file keep their labels.
- [ ] **Step 5:** rebuild the rotation files of all seasons, several at the same time. Against HEAD only `lu` may be new. Replay files: rewrite only those whose shot labels change, and only `adv.s[].n` in them (past files keep an unused `adv.l`, to spare the repository some 5,000 rewritten files; say so in the reference). Report the growth.
- [ ] **Step 6:** check all published `lu` with separate code: minutes from the players' runs (`iv`), margins from the timeline where no substitution shares a clock with a score; how many lineups changed against today, and three well-known games before and after.
- [ ] **Step 7:** wording; all tests (`.superpowers/sdd/runtests.py`); commit by name.
