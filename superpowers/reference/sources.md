# Sources and caches

How the data is fetched and stored. {S} = a season's starting year.

## Fetching, refetching and corrections

`fetch_schedule.py` runs first and writes `schedule_{S}.json` / `official_schedule_{S}.xml`; `fetch_pbp.py`, `fetch_shot_data.py`, `fetch_lineups.py` use `incremental_fetch.py` to fetch only played games not yet cached (`--rebuild` deletes a cache to refetch). Play-by-play (`fetch_pbp.py` for root `pbp_{S}.csv`, `fetch_all_seasons.py` for `data_cache/pbp_{S}.csv`) also refetches, every run, the games played in the last 7 days plus the 20 fetched longest ago, because the league corrects play-by-play for weeks; fetch dates live in `pbp_{S}_fetched.json` next to each cache (the root one is in the CI cache and also committed by the refresh workflow's `git add -f *.json`; committed for `data_cache/`). The current season's box scores (`fetch_mvp_data_v2.py` → `mvp_all_game_stats_{S}.json`, log committed at the root; `fetch_player_games.py` → `data_cache/player_games_{S}.csv`) and shot data (`fetch_shot_data.py` → `data/shot_data_{S}_{S}.csv`) are refreshed the same way, with their `_fetched.json` logs next to each file (the two CSV logs live in the CI cache). `fetch_player_games.py` (writes `data_cache/player_games_{S}.csv`; read it with `player_games.DTYPES`) also takes `--rebuild` (delete the season CSV) and `--refetch GC [GC ...]` (drop just those games, then refetch); from the same download it keeps the official team totals, `data_cache/team_totals_{S}.json` (`team_totals.py`; every season committed, the current one by the refresh workflow; a cached game without totals that match its score is fetched again); a player the live feeds list under a second code is corrected at download by the reviewed `player_games.CODE_FIXES` (season, stray code -> code; also applied to play-by-play and shots, and the stored files are corrected), and `NAMESAKES` are different players with the same name (`tests/test_player_codes.py` fails when a roster lists one person twice: add the code, correct the stored files, rebuild that season); the games in its `WRONG_LIVE` (live box score complete but wrong, e.g. 2017-18 game 14) are read from the league's v2 game stats. `fetch_lineups.py` writes `data_cache/games_{S}.csv`; `build_lineups.py` writes `data_cache/pbp_lineups_{S}.csv`. To regenerate every season: `build_lineups.py --all`, then `calculate_lineups.py`, then `build_onoff.py`, then `build_impact.py --all`.

## Box scores: player_games

`data_cache/player_games_{season}.csv` — Official per-player per-game box scores, all seasons since 2000-01 (written by fetch_player_games.py; before 2007-08 see below)

## Seasons before 2007-08

Box scores, official standings, coaches and birth data only (no play-by-play), fetched once, by hand, never by CI: `fetch_player_games.py --early`, `fetch_coaches.py --early`, `fetch_birth_dates.py --early`, `fetch_final_standings.py --early`, in that order (coaches take their games from the box scores, standings their last rounds). Each goes on where it stopped; a box score run that was killed also asks again for that season's cached games without stored team totals. One request a second, rate limits waited out. A blank or refused box score is asked once per run and reported as failed. Box scores come from the v2 game stats only; `plus_minus` is stored empty (the source gives 0 for everybody); `coach_people.json`, `birth_dates.json` and `origins.json` only gain new codes (`add_only`). Reviewed tables in `player_games.py`: `FORFEITS` (no box score, never requested: they count in the standings only), `SCORE_DIFFERENCES` (games kept although the players' points miss the final score, which counts) and `TEAM_FIXES` (`ULK` is `UKS`, Ulker, to 2005-06; `ULK` is Fenerbahce after that; applied to box scores, totals, `schedule_{S}.json` and standings, not to the raw schedule XML). A team-game without exactly five starters marked has no bench share in coaching styles, in any season; who started is unknown (`unknown_starters`) for the unmarked rows where fewer are marked and for every row where more are. `check_early_seasons.py` (by hand, needs the API) holds the box scores against the league's final scores and season statistics and writes `tests/fixtures/early_scores.json`, which `tests/test_early_seasons.py` checks the files against; run it after fetching any early game again

## Box scores of the current season

`mvp_all_game_stats_{season}.json` — Per-player per-game box scores

## Game results

`data_cache/games_{season}.csv` — Game results with scores

## Standings

`mvp_standings_derived.json` — Current season standings, source of truth for round number

## Coaches per game

`data_cache/coaches_{S}.json` — Head coaches per game, every season (`{gamecode: {ka, kb, ca, cb}}`: the league's person code and "SURNAME, FIRST" name of the home (A) and away (B) coach; '' = unknown), and `data_cache/coach_people.json` (`{code: {name, country, born}}`), from the league's v2 game stats and people endpoints; written by `fetch_coaches.py` (Phase 1, after `fetch_player_games.py`: games = play-by-play or box scores; incremental; current-season games with an unknown coach are refetched each run; the default run stops after 6 minutes lost to rate limits or failures, saves and exits 0; `--season S` and `--all` wait patiently); both committed by the refresh workflow. Read through `coaches.py`: a coach is a code, with the reviewed `ALIASES` (two codes, one person), `CORRECTIONS` (wrong game records) and `DISPLAY_NAMES`; after changing any of them run `build_timeouts.py --all` and `build_coaches.py`

## Birth dates

`data_cache/birth_dates.json` — `{code: {name, birthDate}}` of players, written by `fetch_birth_dates.py` (Phase 1, after `fetch_coaches.py`; the current season's people list, `--all` every season; only adds or corrects, a failure keeps the file and exits 0); committed by the refresh workflow, read through `fetch_birth_dates.load`

## Birth countries and nationality

`data_cache/origins.json` — `{code: {name, birth, nat}}` of players: the league's raw country codes of birth country and nationality ('' = none; today's, one nationality per player), written by `fetch_birth_dates.py` from the same request; only adds and corrects (a blank never replaces a known country); committed by the refresh workflow. Read through `origins.load`, which turns them into today's countries (`ALIASES`, e.g. 'UK ' = GBR; `YUG` = unknown) and puts the reviewed `origins.BIRTHS` over the league's birth country (the league sometimes gives the nationality there; each entry agrees between Wikidata and Wikipedia; never edit `origins.json` instead, the fetch would write it back; Kosovo counts as a country, as in the league's own list; after changing it run `build_local_players.py` and check the About figures). `check_birth_countries.py` (by hand, writes nothing) lists players Wikidata puts elsewhere and entries the league now agrees with; `origins.CLUBS` = the countries whose players are local at each club (MCO also France), `origins.COUNTRIES` = names

## Roster birthdays

`data_cache/roster_{S}.json` — Roster birth-date cache for On this day birthdays (from the people endpoint; gitignored, lives in the CI cache)

## SuproLeague 2000-01

- `fetch_suproleague.py [--pages DIR]` (by hand, once; never in `refresh_all.py` or CI) reads FIBA's history pages (the game list, the player list, one page per player with his game log; one request every 1.5 seconds) and writes `data_cache/suproleague/`: `games.json`, `player_games.csv` (`player_games.COLUMNS`) and `people.json` (our code -> FIBA number, name, birth date, `known`, `why`). `suproleague.py` is the only reader. Nothing of it goes into the league's files.
- Game codes are 1001 to 1213 in season 2000, by date and then FIBA's game id: season 2000 and code above 1000 is the SuproLeague.
- It writes nothing when a check fails: each log against FIBA's season line, points against the final score (`suproleague.INCOMPLETE`: Siena's 13 games, the log of Ron Rowan is empty), minutes against the length of the game, an unreviewed pair. Without the folder `suproleague` gives nothing; with a file of the three missing, unreadable or of another shape, or a row of a game `games.json` lacks, it raises ValueError.
- Reviewed by hand, in the script: `KNOWN` (players already on the site), `OTHER_BIRTH_DATE` (ours stays), `APART`, `NEW_NAMES`, the clubs (`CLUBS`), `BROKEN_MINUTES`. A new player's code is `F` + FIBA's number. Haris Brkic (`AEV`) is the one player with games in both competitions.
- Empty in the data: PIR, plus-minus, starters, fouls drawn, blocks against, a whole team's 0 fouls, the minutes of three games. After a change run the script again and commit the three files.
- To refetch: `python fetch_suproleague.py` asks FIBA for everything again (about 265 requests, 1.5 seconds apart); `--pages DIR` reads saved pages and asks only for the missing ones, so a change of a table in the script needs no request. New pairs are never accepted on their own: the script stops and lists them, and each is decided by hand (`KNOWN`, `APART`, `OTHER_BIRTH_DATE`).
- To take the data out: delete `data_cache/suproleague/` and run `refresh_all.py --no-fetch`. Every builder then writes what it wrote without it, and removes `series/2000s.json`, `season_pages/2000s.json`, the new clubs' files and the new players' `careers/F*.json`. Their game logs `docs/data/players/F*.json` stay, linked from nowhere: delete them by hand. The pages follow: their links and notes read the index files. About, README, meta descriptions and the reference describe it in fixed words and need editing.
- A 1991-92 to 1999-2000 from the same source would reuse `fetch_suproleague.py` (another `EDITION` per season, its own `CLUBS` and reviewed pairs), the rules for missing figures and `comp`; it would need season numbers or a competition key that does not assume one extra competition in one season (`season_formats.SPLIT_EUROPE`, `SUPRO` in `constants.js`).

## Transfer sources

`data_cache/transfers/` — What the sources say about players changing clubs, written by `fetch_transfers.py` (Phase 1, after `fetch_birth_dates.py`): `rosters_{S}.json` (EuroLeague and EuroCup registrations with the previous club the league names), `bios.json` (dated clubs from each player's league bio) and `wiki_{S}.json` (Wikipedia's transaction list, since 2016-17, CC BY-SA). Facts only, never a bio's or article's text. The default run reads the current season and at most 60 bios (new players first, then those seen this season or the last, then the rest, oldest first) and loses at most 90 s to rate limits; a failed request keeps the old file and exits 0 (an EuroCup list that answers empty keeps the stored EuroCup part and stores the EuroLeague rosters); `--all` (every season, every bio not yet stored) for first fills and the rollover; committed by the refresh workflow
