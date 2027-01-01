# Feature ideas

From a survey of ~25 stats sites (NBA, European basketball, football, baseball, hockey, cricket) on 2026-12-09,
checked against the codebase the same day. The goal is ideas, not copies. Ranked order is the build order.
Shipped items move to "Done" with their merge commit, like `ui-ux-backlog.md`.

## Data coverage (as of 2026-12-09)

| Data | Seasons |
|---|---|
| Play-by-play (`data_cache/pbp_{S}.csv`) | all 20 (2007–2026) |
| Shot locations (`shot_data_{S}_{S}.csv`) | all 20 |
| Birth dates (`data_cache/birth_dates.json`) | yes |
| Full box scores (`mvp_all_game_stats_{S}.json`: minutes, FG%) | 2024–2026 only |
| 5-man lineups (`data_cache/pbp_lineups_{S}.csv`) | 2024–2026 only |

At that date `game_highs.py` already turned play-by-play into a points/rebounds/assists/threes/PIR line for every
player in every game since 2007 (it ranks the box scores now, see Done), but exported only the top lines.
A full player-game table is the shared foundation for ideas 1, 2, 5, 6 and 8.

## Build order

0. **Player-game table, all 20 seasons.** Done, see below.
1. **Game logs, career highs and splits on career pages.** Done, see below. Home/away, W/L, by opponent, month, starter/bench,
   quarter, phase. Extends `player.html`, which shows season totals only today.
2. **Game Finder ("has anyone ever...?").** Done, see below.
3. **Round-by-round hooks.** Done, see below.
4. **Percentile player cards.** Done, see below.
5. **WOWY / on-off.** Done, see below.
6. **Garbage-time filter.** Done, see below.
7. **Greatest teams ever.** Done (2026-12-23): `greatest-teams.html`, every finished team-season since 2007-08 by strength and result,
   with "Who wins?" between any two. Design: `superpowers/specs/2026-12-23-greatest-teams-design.md`.

## Later

- **Late substitution stamps about a minute off.** Lineup repairs place late substitution rows at their own
  stamp; in 7 already-valid games (e.g. 2025-26 game 116) that stamp is ~60 s off (round-minute stamps, or after an
  End of Period not at full length), leaving 2–4 players a minute off official minutes, still inside the guard.
  Idea: distrust such stamps. Also left: 2026-27 games 34, 75, 125 (misstamped shot, ~48 interleaved late subs,
  late share over 2%). See `superpowers/reports/2026-12-13-lineup-repairs-validation.md`.
- **Role archetypes and lineup chemistry.** Needs role groups (position data is weak). Twins (Done) skipped them.
- **Chart builder.** Pick two metrics, scatter/bar, PNG download. Low priority.
- From the December list (2026-12-24):
  - **How possessions start.** Done, see below.
  - **Luck label.** Done (2026-12-25): a luck range under every shot-making figure on Shot Quality and a "Beyond
    chance" mark after correction, also on the Careers line. Spec: `specs/2026-12-25-luck-label-design.md`.
  - **Assist value.** Done, as Where assists land, see below.
  - **Scoring clock.** Done (2026-12-25), see below.
  - **Teammate lift.** Done (2026-12-25), see below. Shot quality only: shot-making is noise.
  - **Role evolution.** Twins scales within a season, which hides trends.

## Skipped for now

- **Daily grid / trivia game.** Off-mission for a reference site.

## Sites that inspired these

Basketball-Reference and Stathead (Game Finder, span/streak finders, milestones, On This Day), Cleaning the Glass and
Hoops Junkie (garbage time, percentiles, on/off), databallr (WOWY), BBall Index, CraftedNBA and FiveThirtyEight
CARMELO (similarity), FBref and Baseball Savant (percentile cards), Understat and FotMob (xG), Natural Stat Trick
(with/against), ESPNcricinfo Statsguru (records generator).

## Done

- **EuroCup on Careers** (built 2027-01-01 on `feat/eurocup-careers`, not published): a second table of a player's
  EuroCup (ULEB Cup) seasons since 2002-03 under the season table; they count nowhere else.
  Spec: `superpowers/specs/2027-01-01-eurocup-careers-design.md`.
- **Preview pictures** (published 2026-12-31): a shared link to one of the four
  story pages shows a picture with that page's main figure, redrawn by the nightly run when it changes; every page
  names its picture, size and alt text. `make_previews.py`. Spec:
  `superpowers/specs/2026-12-31-preview-pictures-design.md`.
  Fouls Drawn has one too (published 2026-12-31).
- **Fouls Drawn** (published 2026-12-31): `fouls-drawn.html`, in the Players menu: who is fouled most, by
  season since 2000-01 and over careers, per 40 minutes, beside what the role explains, and what the fouls lead to.
  `fouls_drawn.py` / `build_fouls_drawn.py` write `docs/data/fouls_drawn/`. Spec:
  `superpowers/specs/2026-12-31-fouls-drawn-design.md`. The percentile card has a row for it, per game. Left for later: foul trouble caused
  to opponents.
- **The Bonus** (published 2026-12-31): `the-bonus.html`, in the Teams menu after How
  Possessions Start: what a team's fifth foul of a quarter changes, what an attack is then worth, and which teams and
  coaches get there more often, since 2007-08. `team_fouls.py` / `build_team_fouls.py` write `docs/data/team_fouls/`.
  Spec: `superpowers/specs/2026-12-31-the-bonus-design.md`. A further card (2026-12-31): at four fouls, fouls move from guards
  to centers (`foul_targets.py`). Who draws the fifth foul was tested and is only a matter of who draws the most fouls. Left for
  later: players who commit the fifth foul, fouling on purpose at the end of games, and the bonus in Replay and the live win chances.
- **Shareable cards** (2026-12-31, published): "Download image" saves a picture of every player's career
  (Careers) and of each finding of How the Game Changed, How Players Age and Home Court, with its source and the day of
  the data. `docs/share-card.js`. Spec: `superpowers/specs/2026-12-31-share-cards-design.md`.
- **Home Court** (2026-12-31, published): `home-court.html`, last in the Teams menu: what playing at home is
  worth since 1991-92 and where the points come from, the year without crowds, whether bigger crowds help, the home
  games played in another country, the home edge by club (no ranking) and the crowds. `home_court.py` /
  `build_home_court.py` write `docs/data/home_court.json`. Spec: `superpowers/specs/2026-12-31-home-court-design.md`.
- **Best team games** (built 2026-12-31): a Players / Teams switch in Game Highs on All-Time Records, with the 25 best team
  games for the same seven stats, and each club's best game for them under its records, both for all games, home or away.
  From the Game Finder's team files: `team_highs.py` / `build_team_highs.py` write `docs/data/current/team_highs.json`,
  `build_clubs.py` the clubs'. Spec: `superpowers/specs/2026-12-31-team-game-highs-design.md`.
- **How Players Age** (2026-12-30, published): `how-players-age.html`, last in the
  Players menu: how the league became older, when players peak and what fades most, the youngest and oldest since
  1991-92, the best scorer at every age and the clubs by age. `aging.py` / `build_aging.py` write `docs/data/aging.json`;
  27 birth dates were corrected first. Spec: `superpowers/specs/2026-12-30-how-players-age-design.md`.
- **Leaders by shot zone** (2026-12-30; published): "Shots from" on the Players tab of
  Shot Quality lists close twos, long twos, corner threes or other threes, a season or careers: who made the most and who
  is most accurate against the league, with the luck range. `shot_zones.py` / `build_shot_quality.py` write
  `docs/data/shots/zones/`. Design: `superpowers/specs/2026-12-29-zone-leaders-design.md`.
- **The 1990s, 1991-92 to 1999-2000** (2026-12-30, published):
  FIBA's nine seasons (1,523 games, 58 clubs) in careers, records, Game Highs, the Game Finder, Compare, search, clubs,
  season and series pages, awards' titles, head-to-head and the hub, marked "FIBA"; About section, credit, and a build
  that works without `data_cache/fiba/`. Coaches, Greatest Teams and How the Game Changed stay as they are.
  Spec: `superpowers/specs/2026-12-30-nineties-design.md`.
- **The SuproLeague of 2000-01** (2026-12-29, published): the season's second top
  competition from FIBA's history pages (213 games, 20 clubs) in careers, records, the Game Finder, clubs, a season
  page and playoffs of its own, awards and head-to-head, always marked. 1991-92 to 1999-2000 from the same source
  was published on 2026-12-30 (above). Spec: `superpowers/specs/2026-12-29-suproleague-design.md`.
- **Game Highs back to 2000-01** (2026-12-29, published): the Game Highs tab of
  All-Time Records ranks the official box scores of every season since 2000-01, with new Steals and Blocks cards.
  `game_highs.py` / `build_game_highs.py` write `docs/data/current/game_highs.json`.
  Spec: `superpowers/specs/2026-12-29-game-highs-2000-design.md`.
- **How the Game Changed** (2026-12-29, branch `feat/how-the-game-changed`, published 2026-12-29): `how-the-game-changed.html`, last in the
  Season menu: seven findings with charts on how the league's averages moved since 2000-01, then a table of every season's
  averages. `league_history.py` / `build_league_history.py` write `docs/data/league_history.json`.
  Spec: `superpowers/specs/2026-12-29-how-the-game-changed-design.md`.
- **The seasons 2000-01 to 2006-07** (2026-12-29, branch `feat/early-seasons`, published 2026-12-29, `0b1e87219`): box scores, standings and coaches of the league's first seven seasons on Careers, Compare, Records, Game Finder, Clubs, Coaches, Seasons, Series, Greatest Teams (from 2001-02), Awards, rivalry notes and the hub's milestones. No play-by-play. Spec: `superpowers/specs/2026-12-28-early-seasons-design.md`.
- **Next Round** (2026-12-26, branch `feat/next-round`): `next-round.html`, a preview of every game of the next round: the
  forecast, what a win or a loss does to each club's chances, threes and pace for the clear cases, regulars who missed the
  last game and rivalry notes. Spec: `superpowers/specs/2026-12-26-next-round-design.md`. Later the same day
  (branch `feat/next-round-lines`): first place and the top 8 beside the top 4, 6 and 10, shown when they move clearly more.
  Spec: `superpowers/specs/2026-12-26-next-round-lines-design.md`.
- **0. Player-game table** (2026-12-09, merge `562dfbfa`): official API box scores for every game since 2007-08
  (`data_cache/player_games_{S}.csv`, ~108k rows; `fetch_player_games.py`, `check_player_games.py`). Past seasons
  committed; the current season lives in the CI cache. 2018-19 game 21 is blank in
  the live API and comes from the league's v2 game stats (2026-12-23); it still has no play-by-play or shots.
  Spec: `superpowers/specs/2026-12-09-player-games-table-design.md`.
- **1. Game logs, career highs and splits** (2026-12-09, merge `0e217e05`): per-player game files in
  `docs/data/players/`, season game logs with Replay links, career highs and splits (home/away, W/L, starter/bench,
  phase, month, opponent) on career pages; 1,045 players missing from the API got pages from box scores (†).
  Spec: `superpowers/specs/2026-12-09-career-game-logs-design.md`.
- **2. Game Finder** (2026-12-09, merge `41ffc88b`): `finder.html` searches every player-game
  since 2007-08 (~110k rows in compact per-season files `docs/data/finder/{S}.json`, written by
  `build_player_pages.py`) by season range, phase, team, opponent, home/away, result, starter/bench, player, up to six
  stat conditions and double/triple-double; Games and Players views; every search is a shareable URL. Player games
  only (teams and streaks came later, below). Spec: `superpowers/specs/2026-12-09-game-finder-design.md`.
- **2b. Teams and streaks in the Game Finder** (2026-12-24, branch `feat/finder-streaks`): Players/Teams and
  Games/Streaks switches; team games with the official score, margin and overtime (`docs/data/finder/teams/`); longest
  streaks of players and teams, active ones marked, each opening to its games; Season Hub link to all active 10+ point
  streaks. Spec: `superpowers/specs/2026-12-24-finder-teams-streaks-design.md`.
  Team rebounds, turnovers and PIR are the league's official totals since 2026-12-24 (`team_totals.py`), and so are the
  team stats of the club pages and the coaches' style profiles.
- **3. Round-by-round extras** (2026-12-10, merge `0e83350c`): three Season Hub cards,
  Milestones (career totals reached last round and coming up, counted since 2007-08), Hot streaks (this season; a missed
  game does not end a streak) and On this day (best performances on today's date in past seasons, plus birthdays).
  `build_round_hooks.py` writes `docs/data/current/round_hooks.json` and `on_this_day.json`; birth dates are cached in
  `data_cache/roster_{S}.json`. Spec: `superpowers/specs/2026-12-10-round-hooks-design.md`.
- **4. Percentile player cards** (2026-12-11, merge `5d006f1a`): color-coded percentile
  bars on Careers and Compare, this season or all completed seasons since 2007-08, impact rows and position switch for
  this season, image download. `build_percentiles.py` writes `docs/data/percentiles/{S}.json`.
  Spec: `superpowers/specs/2026-12-11-percentile-cards-design.md`.
- **5. WOWY / on-off** (2026-12-12, merge `db68e3c8`): `onoff.html` under Players, linked from Careers. On/off
  ratings, with/without up to three teammates or opponents, per-100 box line, for 2024-25, 2025-26 and 2026-27.
  `build_onoff.py` writes stints to `docs/data/onoff/{S}.json`; `docs/onoff-core.js` computes in the browser. A
  coverage line shows how much of a player's minutes the lineup data covers. No shot chart yet.
  Spec: `superpowers/specs/2026-12-12-onoff-design.md`.
- **Lineups rebuilt from play-by-play, all seasons** (2026-12-12, merge `208dc002`): `build_lineups.py` /
  `lineup_rebuild.py` rebuild 5-man lineups from IN/OUT substitutions and box-score starters, replacing the
  upstream lineup feed. Lineups (`docs/data/lineups/{S}.json`, one season loaded at a time) and On/Off now cover
  every season since 2007-08, with about 90–98% of a player's minutes covered. Also fixed: layup, dunk and
  blocked-shot codes were missing from possession counts. Spec: `superpowers/specs/2026-12-12-lineup-rebuild-design.md`.
- **Big Moments** (2026-12-12, merge `3ee0c659`): `moments.html` under History. Biggest shots since 2007-08 by
  win-probability swing, and Scoring WPA leaders (all plays and clutch time), filtered by season and phase; plus a
  one-line summary on Careers pages. `build_big_moments.py` / `big_moments.py` write `docs/data/moments/`.
  2007-08 to 2010-11 clocks are minute-only, so their final-minute times are interpolated and marked "≈".
  Spec: `superpowers/specs/2026-12-12-big-moments-design.md`.
- **Better impact ratings (v2)** (2026-12-22, branch `feat/impact-v2`): box scores with minutes per game, a team effect and
  own deviation, chosen by predicting hidden games and next seasons; weights learned out of sample. Validation:
  `superpowers/reports/2026-12-22-impact-v2-validation.md`. Plan: `superpowers/plans/2026-12-22-impact-v2.md`.
- **All-time impact ratings** (2026-12-12, merge `58c328f4`): box-score-informed RAPM for every player-season
  since 2007-08 (single season and 3-season windows, per 100 team possessions, one ridge alpha for every season,
  rapm = O + D) and wins added (replacement −2.0 assumed, 32.8 points per win). `greatest.html` (Greatest Players)
  under History, an Impact card on Careers pages, and the Players-page RAPM now comes from the same pipeline.
  `impact.py` / `build_impact.py` write `docs/data/impact/`; `--all` is local-only. Validation:
  `superpowers/reports/2026-12-12-impact-validation.md`. Spec: `superpowers/specs/2026-12-12-impact-ratings-design.md`.
- **Shot quality: expected points and shot-making** (2026-12-13, merge `2da9c397`): location-only xPTS for every
  field goal since 2007-08 (value × sector × 30 cm bins, each season shrunk toward the all-seasons rate with k = 25;
  unreliable locations take the season's make rate). Shot quality (xPTS per shot), shot-making (points minus xPTS
  per shot) and points above expected for players (season and career) and teams (offence and defence), plus a league
  trend. `shotquality.html` (Shot Quality) under Players, a line on Careers pages, About `#shot-quality`.
  `shot_quality.py` / `build_shot_quality.py` write `docs/data/shots/`; `--all` is local-only. Also completed the
  2025-26 shot CSV (82 games, incl. playoffs). Validation: `superpowers/reports/2026-12-13-shot-quality-validation.md`.
  Spec: `superpowers/specs/2026-12-13-shot-quality-design.md`.
- **Expected standings and steals** (2026-12-13, merge `f9b5b73a`): for every game since 2007-08, each team's
  expected points (xPTS of its field goals + its free throws), a win probability from the expected margin with a
  home-court term (a 0.387, b 0.065, Final Four neutral; log loss 0.625), expected standings per season (regular
  season incl. Top 16) and steals (wins by the side that lost the shot battle by 2+). A Games tab on Shot Quality, a
  card on every Replay game, a verdict line on Recap, About `#shot-quality`. `shot_games.py`; `build_shot_quality.py`
  writes `docs/data/shots/games/`. Validation: `superpowers/reports/2026-12-13-expected-standings-validation.md`.
  Spec: `superpowers/specs/2026-12-13-expected-standings-design.md`.
- **xPTS scoring check** (2026-12-13, merge `5daa766a`): `xpts_eval.py` / `evaluate_xpts.py` (local) score the
  model per shot on held-out seasons (30 cm bins beat a four-zone model in 20 of 20 seasons) and per game by
  first-half → second-half prediction. First candidate, expected free throws (attempts × league %), was not adopted:
  r 0.402 vs 0.462 for the current measure, 5 of 20 seasons. Also found: actual margin predicts later results better
  than expected margin (0.65 vs 0.46; leftover persists at r 0.48), so W − xW is described as not just luck.
  Report: `superpowers/reports/2026-12-13-xpts-scoring-check.md`. Spec: `superpowers/specs/2026-12-13-xpts-scoring-design.md`.
- **Shot quality with timing: tested, not adopted** (2026-12-23): putbacks, fast breaks, late clock, buzzer shots and a
  smooth location model all predict held-out shots better, but none predicts the second half of a season better, so the
  location-only model stays. Report: `superpowers/reports/2026-12-23-shot-timing-check.md`.
- **What the clock does to a shot** (2026-12-23): card on Shot Quality's League tab: make rate against the usual from the
  same spots after a steal, on a fast break, off an offensive rebound, late in the possession and at the buzzer; by shot
  type, since 2011-12 or this season. Descriptive only, no rating uses it. Same report.
- **Three-point luck** (2026-12-23): a 3PT luck tab on Shot Quality (`?tab=luck`), every season: points per game from
  threes above expectation, own and opponents', and the margin with half of it taken out. Report, with the walk-forward
  test on Oracle forecasts: `superpowers/reports/2026-12-23-three-point-luck.md`.
- **Oracle: three-point luck at half** (2026-12-23): the net rating behind the game forecasts keeps half of three-point
  luck (`oracle_model.forecast_net`); published ratings unchanged. Same report.
- **Lineup repairs** (2026-12-13, merge `10e3ee23`): the feed writes many substitution rows late with their true
  stamp, so `lineup_rebuild` places same-period late runs at their own stamp (under checks; the minutes guard
  unchanged): games valid all game 4,971 → 5,091 of 5,197 (2026-27: 144 → 157 of 160). Short stints keep their real
  possessions (no floor or minimum; empty 0-second substitution stints dropped), each stint starts at the score before
  its first row and the running score never goes backwards, so valid games' stints add up to the final score (509 fell
  short). Lineup game time 94.9% → 98.1%. All seasons' Lineups, On/Off and impact rebuilt; impact constants unchanged,
  career top 20 same names. Report: `superpowers/reports/2026-12-13-lineup-repairs-validation.md`.
  Spec: `superpowers/specs/2026-12-13-lineup-repairs-design.md`.
- **6. Garbage-time filter** (2026-12-19, merge `2e8f76ce`): from the first play where the trailing side's model
  win probability is under 0.5% and it is down 15+, the rest of the game is left out of impact ratings, Greatest
  Players, Lineups and this season's RAPM (`garbage_time.py`; stint column `gt` in `docs/data/onoff/{S}.json`). On/Off
  has an "Include garbage time" switch (default off; the coverage line always counts every minute). 9.7% of game time
  (8–11% per season), about one game in three; impact constants barely moved (points per win 32.8, R² 0.87); 407
  ranked careers (446 before). The trailing side still won 19 of 1,667 flagged games (~1 in 90, model overconfident in
  its tails). Report: `superpowers/reports/2026-12-13-garbage-time-validation.md`.
  Spec: `superpowers/specs/2026-12-13-garbage-time-design.md`.
- **Historical twins** (2026-12-19, merge `ba728145`): each player-season (15+ GP, 10+ MPG) gets its 5 most
  similar seasons by other players from completed seasons: 16 features (per-40 box stats, shrunk shooting
  percentages, minutes), z-scored within season, Euclidean distance; score 0–100 against the median random-pair
  distance. `twins.py`, `build_twins.py` (Phase 2) write `docs/data/twins/`; a card on Careers pages
  (`docs/twins-core.js`). Career paths (ages) left out: birth dates cover 71% of players.
  Spec: `superpowers/specs/2026-12-19-historical-twins-design.md`.
- **Oracle accuracy in the playoffs** (2026-12-23): forecasts and results are matched by game, not by the two teams, so a playoff
  rematch no longer regrades a regular-season forecast (2025-26: 1 game) or drops the playoff game (11 of 22). Same for Recap dates.
- **No home advantage in the Final Four for the Oracle** (2026-12-23): forecast, backtest and fit. Over 67 Final Four games
  since 2008-09 it picks 39 winners instead of 31 and the margin error falls from 12.5 to 11.5 points. Refit: home edge 64.9 -> 65.1%.
- **Replay shot charts** (2026-12-23): this season had none (the daily run never fetched shots) and every shot in every
  season said Q1; both fixed, all 5,224 Replay files have shots. Four games were missing only from the `data/` copies of the
  shot files (Shot Quality reads the root copies, which had them); the copies now match. 2018-19 game 21 has no shots or
  play-by-play in any league feed.
- **Rotation charts** (2026-12-20, merge `2db1b694`): a Rotation card on Replay for every game since 2007-08 with
  lineup data covering 90%+ of the game (5,098 games): bars when each player was on court, quarter/OT ticks,
  garbage-time band, per-run clock times and +/- on hover or tap, minutes and +/- per player; approximate for
  2007-08 to 2010-11. `rotation.py`, `build_rotations.py` (Phase 2, after `build_onoff.py`) write
  `docs/data/rotations/{S}/{gc}.json`; `docs/rotation-core.js`. Spec: `superpowers/specs/2026-12-19-rotation-charts-design.md`.
- **Coach minute heatmaps** (2026-12-20, merge `793ced2c`): a Rotation card on the Team page for every team-season
  since 2007-08: per player, the share of the team's charted games he was on court at each regulation minute (40
  cells, quarter lines), GP/GS/MPG, readout on hover or tap, under-3-game players behind "Show all". Season picker
  lists only seasons with data (`docs/data/rotations/teams/index.json`); summaries in `teams/{S}.json` (with
  `approx`), written by `build_rotations.py` from the per-game files, so CI rebuilds every season.
- **Runs and timeout lab** (2026-12-20, merge `262b1d21`): a Timeouts page (Teams menu). "Do timeouts stop runs?"
  compares every moment an opponent's run reached 8+ (judged after the whole scoring trip) with and without a
  timeout before the trailing team's next live ball: 64.1% vs 64.0% scored next over 13,885 moments since 2007-08,
  so no measurable difference. Coaches table from 2015-16 (names from the game header, `data_cache/coaches_{S}.json`,
  spelling variants merged in `coaches.py`) with a Timeout edge against the coach's own no-timeout results.
- **After-timeout plays and icing** (2026-12-20, merge `18c78a8e`): two more Timeouts cards. After-timeout
  possessions score 1.06 points vs 1.09 on other dead-ball possessions and 1.15 on live-ball ones (all seasons,
  `possessions.py`); coaches table gains After-timeout pts/poss and a shrunk ATO edge. Icing: first free throw after
  an opponent timeout 73.5% vs 74.0% expected from the shooter's other first free throws (not iced 74.0% vs 74.3%).
  Follow-up: process play-by-play in file order rather than NUMBEROFPLAY order (`timeouts.prepare_game`; ~3% of
  after-timeout possessions lost; also moves the run decision points slightly).
  Done (`0f87f1ab`, `f17c3cea`, data `c33a6f22`): the whole pipeline walks play-by-play in file order
  (`pbp_order.in_play_order`); every season rebuilt. After-timeout possessions 17,881 -> 18,327; 60 Replay games that
  ended below an earlier score now end on the official result.
  The same rebuild put every season's Replay files on the ML win-probability model (2007-2024 had used the analytic
  formula); GCI History (`calculate_gci_historical.py`) was rebuilt from them afterwards.
- **Coach pages** (2026-12-22, `feat/coach-pages`): `coaches.html`, one page per head coach since 2007-08 (180): career record,
  seasons, splits, record against other coaches, style of play against the league of the same seasons, timeouts. The list
  page also answers "does changing coach help?": 36 in-season changes, +0.5 points a game against similar teams that did
  not change coach then (se 0.7), so no measurable difference. Coaches now come from the league's v2 game stats with a stable code for every game
  (`fetch_coaches.py`), which replaced the game-header spellings and takes the Timeouts coach table back to 2007-08.
  Follow-up idea: end-of-game timeouts.
- **Club pages** (2026-12-23, `feat/club-pages`): `clubs.html`, one page per club since 2007-08 (66) and one per team-season (412):
  a story written by rules from the data, best seasons (by finish, then rating), rating chart, leaders, records, coaches; per season
  the roster, team stats with ranks, rotation, lineups and games. Linked from Team, Careers, Coaches, Playoff Series and the search.
  Spec: `superpowers/specs/2026-12-23-club-season-pages-design.md` (Part 2: the season pages).
  2017-18 game 14 (Khimki-Zalgiris, corrected to 85-77) is in every file since the full rebuild of impact and shot quality on 2026-12-23,
  which also took in the box score of 2018-19 game 21 (Khimki-Efes). Lineup, on/off and rotation files were right already.
  Six players had one to three games under a second code (MAD 2007 Aguilar, SOP 2007 Shakur, CIB 2008 Andric, PAR 2008
  Milosevic, ULK 2015 Yurtseven, PAM 2022 Mari): merged everywhere on 2026-12-23 (`player_games.CODE_FIXES`).
- **Season pages** (2026-12-23, `feat/season-pages`): `seasons.html`, one page per season since 2007-08: champion and
  final, a summary written by rules from the data, playoffs, official standings, team ratings, stat leaders, best games,
  pace and scoring against the season before; linked from the Season Hub, Series, Records and team-season pages.
  Spec: `superpowers/specs/2026-12-23-club-season-pages-design.md` (Part 2).
- **Win-probability formula** (2026-12-23, `feat/wp-retrain`): one four-number formula (score, clock, home court, team strength) replaced the
  300-tree model for Replay, Big Moments, the MVP race's WPA, Game Control, garbage time and playoff match-ups; every season rebuilt.
  Log loss 0.483 -> 0.469 on 1,243 games. Also fixed: team strength missing since March 2026, overtime mixed into the 4th quarter in
  Replay, several overtimes on one clock (20 games), last season's Elo carry-over. Report: `superpowers/reports/2026-12-23-wp-model-check.md`.
  Follow-ups: the Oracle still gives the listed home team a home edge in Final Four games; `data_cache/pbp_2012.csv` lacks game 207.
- **Player projections** (2026-12-23, `feat/projections`): `projections.html` and a Projection card on Careers pages: what to
  expect of each player this season (and, once it is over, the next one), each number with a range, who is beating or missing
  it, and a published test on 2012-13 to 2025-26 (average miss 5% to 15% smaller than "same as last year").
  Spec: `superpowers/specs/2026-12-23-projections-design.md`.
- **Awards and honours** (2026-12-24, branch `feat/awards`): `awards.html` under History, every MVP, Final Four MVP,
  All-EuroLeague team, Best Defender, Rising Star, Top Scorer and Coach of the Year since 2004-05, each with a source and
  beside our numbers from 2007-08, plus a Most honours table; honours on Careers, Coaches, Clubs and Seasons pages.
  `awards_history.py` / `awards.py` / `build_awards.py` write `docs/data/awards/`; new winners are added each May.
  Spec: `superpowers/specs/2026-12-24-awards-design.md`.
- **Transfers** (2026-12-24, branch `feat/transfers`): `transfers.html` under Teams, every club's arrivals and departures
  since 2008-09 with clubs outside the EuroLeague, and how signings turned out against their projections; moves on Careers
  and club-season pages, links from Seasons and Projections. `fetch_transfers.py` / `transfers.py` / `build_transfers.py`
  write `docs/data/transfers/`. Spec: `superpowers/specs/2026-12-24-transfers-design.md`.
- **Is it real yet? and Season replay** (2026-12-24, branch `feat/starts`): `starts.html` in the Season menu (what teams
  with a similar start since 2016-17 did next, and how much of a start lasts) and an offence / defence map, game by game,
  on every season page. `starts.py` / `build_starts.py` write `docs/data/starts/`.
  Spec: `superpowers/specs/2026-12-24-starts-design.md`.
- **Local Players** (2026-12-25, branch `feat/local-players`): `local-players.html` under History (from the December list's
  "Homegrown index"): how much of the EuroLeague is played by players born in their club's country, by season, club and birth
  country, plus a line on each club-season page. `origins.py` / `local_players.py` / `build_local_players.py` write
  `docs/data/local_players/`. Spec: `superpowers/specs/2026-12-24-local-players-design.md`.
- **Scouting Report** (2026-12-25, branch `feat/scouting-report`): `scouting.html` under Players, linked from Careers: for any
  listed player and current club, how he plays, where his role would sit, his numbers beside the club's, what usually lasts
  after a change of club and what happened after earlier moves. A what-if with no score. `scouting.py` / `build_scouting.py`
  write `docs/data/scouting/`. Spec: `superpowers/specs/2026-12-25-scouting-report-design.md`.
- **How possessions start** (December list): `possession-starts.html`, what a steal, a rebound, a basket or a timeout is worth,
  with one definition of a possession in `possessions.py`. Design: `superpowers/specs/2026-12-25-possession-starts-design.md`.
- **Where assists land** (December list, "assist value"): on the Playmaking page, for every season since 2007-08, the spots each
  player's and club's assists led to and the expected points there. `assists.py` / `build_assists.py` write `docs/data/assists/`.
  Design: `superpowers/specs/2026-12-25-assist-value-design.md`.
- **Scoring clock** (December list): the "When he scores" card on Careers, points per 40 minutes on court in each five
  minutes of a career against the league, with a test of the last five. Careers only: a single season is mostly noise.
  `scoring_clock.py` / `build_scoring_clock.py` write `docs/data/scoring_clock.json`.
  Design: `superpowers/specs/2026-12-25-scoring-clock-design.md`.
- **Better shots for teammates** (December list, "teammate lift"): a career card on the On/Off page, whether teammates get
  better shots with a player on court, each teammate against himself. Careers and shot quality only: one season is mostly noise.
  `teammate_shots.py` / `build_teammate_shots.py` write `docs/data/teammate_shots.json`.
  Design: `superpowers/specs/2026-12-25-teammate-shots-design.md`.
- **Opponents' shots with him on court** (2026-12-29; published): the second part of that card, how opponents' points,
  shot quality and shots at the rim change with a player on court, over his career, with the luck range and no ranking.
  `shots_allowed.py` / `build_teammate_shots.py` write `docs/data/shots_allowed.json`.
  Design: `superpowers/specs/2026-12-29-shots-allowed-design.md`.
- **Coaching decisions** (2026-12-26): a card on the Coaches page: how quickly each coach takes a starter off after an early
  second foul, and for the league whether two-for-one and fouling when up three pay. `coach_decisions.py` /
  `build_coach_decisions.py` write `docs/data/coach_decisions.json`.
  Design: `superpowers/specs/2026-12-26-coaching-decisions-design.md`.
