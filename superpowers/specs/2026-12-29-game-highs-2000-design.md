# Game Highs back to 2000-01: design

**Status:** approved by the owner on 2026-12-29. A small change.

## Why
The Game Highs tab of All-Time Records starts in 2007-08, but the site now covers 2000-01 on. Its lists therefore miss the real records: 24 rebounds (Fotsis, 2006-07) against 21 on the list, a PIR of 63 (Beard, 2003-04) against 53. The Game Finder already shows those games, so two pages disagree.

**Success:** every list shows the best single games of all 27 seasons, and agrees with the Game Finder.

**Not goals:** Comebacks and Game-Winners (they need play-by-play, so they stay at 2007-08); percentiles, twins and other pages that start in 2007-08; longer lists; new filters.

## What visitors see
- The same tab and the same cards: Points, Rebounds, Assists, Threes, PIR. Two new ones: **Steals** and **Blocks**. Seven cards.
- Steals and Blocks rows add their own number to the small line (`10 PTS · 5 REB · 3 AST · 9 STL · 28 PIR`), as Threes does today.
- The text above the cards: `Single-game bests from the official box scores · 6,791 games since 2000-01 · click a game for its replay (from 2007-08)`. The number of games comes from the data.
- Games before 2007-08 have no replay, so their game is plain text. Player and season links work as in the other rows.
- Ranking, ties ("T-1"), newest first among equals, top 10 with "Show top 25" and the NEW tag stay as they are.

| List | Best | Rows from before 2007-08 in the top 25 |
|---|---|---|
| Points | 50, Hayes-Davis 2023-24 (as today) | 10 |
| Rebounds | 24, Fotsis 2006-07 (today 21) | 14 |
| Assists | 20, Miller-McIntyre 2023-24 (as today) | 0 |
| Threes | 11, Obst 2024-25 (as today) | 1 |
| PIR | 63, Beard 2003-04 (today 53) | 13 |
| Steals (new) | 11, Trepagnier 2005-06 | 8 |
| Blocks (new) | 10, Vrankovic 2000-01 | 10 |

## Approaches
1. **Official box scores for every season (chosen).** One source and one rule for all 27 seasons, the same files the Game Finder and Careers use. Also counts the 13 games since 2007-08 that have no usable play-by-play.
2. **Play-by-play from 2007-08, box scores before.** Less to change, but two sources in one list and two sets of code to keep.
3. **Remove the tab and point to the Game Finder.** No work to keep up, but visitors lose the simplest answer to "what is the record?".

Checked for 1: all 125 rows of today's five lists have the same value in the box scores, and no box score above a list's last value is missing from it.

## How it works
- `game_highs.py` ranks rows of the player-games tables (`data_cache/player_games_{S}.csv`, `BOX_SEASONS`) instead of play-by-play lines. Overtime comes from `coach_pages.overtimes`, the rule of the Finder.
- A new step `build_game_highs.py` in `refresh_all.py`, right after Game Records, writes `docs/data/current/game_highs.json`: the same shape plus `steals` and `blocks`, in the lists and in each row's `line`.
- `calculate_game_records.py` stops writing that file. It also runs in the daily replay job, which has no box scores of the season being played and would otherwise overwrite the lists.
- Replay links: `page_data.replay_check`, as on the season and club pages. A game of this season links at once; until its replay exists, the Replay page says so.
- The play-by-play stat lines in `game_highs.py` (`stat_line` and its code sets) have no other user and go, with their tests and the by-hand comparison in `check_player_games.py`. The guard on new foul codes in `tests/test_play_codes.py` stays.
- **Missing data:** a completed season without its table stops the step (exit 1, the old file stays). Before the first game of a season the lists are built from the finished ones. When this season's box scores are far behind its schedule, the old lists stay (a warning, exit 0), so that a record of this season does not drop off for a night.

## Effect on updates
The lists are written by the main refresh (Wednesday to Saturday nights, after each game night), no longer by the daily replay job as well. There are no EuroLeague games on the other nights of a normal week, so nothing arrives later.

## Texts to change
- About: Game Highs (source, first season, the two new lists), the coverage note under the Records tabs, and "The Seasons Before 2007-08", where game highs move to the pages that do cover them.
- `records.html`: the description says that comebacks and game-winners start in 2007-08.
- Reference files, and `feature-ideas.md` when it ships.

## Checks
- Every list equals the top of the box scores for all seasons, with ties; the records above are pinned for completed seasons by "at least", so that a new record does not turn a test red.
- Today's rows from 2007-08 on keep their values.
- A game before 2007-08 has no replay link, one from 2007-08 has it; every player on the lists has a Careers page and every club a name (checked on today's data: none missing).
- Overtime marks: the two sources differ in 9 of 5,217 games since 2007-08. In all nine the two teams' minutes agree with each other (200, 225 or 250), so the box scores are taken. A changed OT mark on a listed game is looked at before the change.
- The tab at 360 px and 1280 px, with seven cards.

## My calls
- Steals and Blocks are added now, because the box scores have them and a record tab without them has a gap.
- Offensive rebounds, free throws made and fouls drawn are left out: the Game Finder answers those.
- The cards keep their order, with Steals and Blocks after Threes and PIR last.
