# Local Players

Approved by Kostas on 2026-12-24 (design in chat, then "yes" to the design and to merge and push once clean). Idea 7 of the December
idea list ("homegrown index").

## Why

How much of the EuroLeague is still played by local players? Rytis Davidovicius published the question for one season; we have
every season since 2007-08. Every number here is computed from our box scores and the league's player list.

## Goals

- **Local Players** (`docs/local-players.html`, History menu, nav text "Local Players"): the league trend, every club in every season, where the
  minutes come from, the most local teams and every champion's share.
- One line on each team-season of the Clubs page, with a link to the page.

Not goals: a claim that local players help or hurt a team, pages per country, birthplaces on Careers, "homegrown" in the sense of
players trained in the country (we cannot measure it, so the word is not used).

## Approaches

1. A page of its own, one line on Clubs. **Chosen**: it compares clubs and seasons and has its own link.
2. Tabs on Seasons and Clubs: the trend would be split over two pages. 3. Computing in the browser from the Finder files: 20 files per visit.

## Rules

- **Local** = born in the club's country. **By nationality** = the same with the player's nationality, always second. The league keeps one
  nationality per player (today's), not one per season; the page says so.
- **Countries of clubs** are a reviewed table in `origins.py`, a set of codes per club. Monaco counts France as well: the club plays in the French
  league. Dubai is UAE, so 0%.
- **Birth countries** are today's countries as the league lists them. Codes for the same country are merged (`UK `, `ENG`, `SCO` with `GBR`, `IVO` with
  `CIV`, `ZAI` with `COD`); `YUG` says nothing about today's country and counts as unknown.
- **Corrected birth countries.** The league's birth country is sometimes only the player's nationality. `origins.BIRTHS` is a reviewed table
  (player code -> country, with name and birthplace), each entry from Wikidata and at least one Wikipedia article that agree (December 2026).
  `origins.load` applies it over the league's code, also when that is blank; a code that is not in `origins.json` is ignored; nationality is never
  touched. `origins.json` is never edited: the nightly fetch would write the league's code back. Kosovo counts as a country, as in the
  league's own list (decided by the owner, 2026-12-25; five players). The page and About say where birth countries come from.
- `check_birth_countries.py`, run by hand, compares Wikidata (one request) with `origins.load()` for everyone who has played: it lists the players
  Wikidata puts elsewhere (the reviewed set `KEPT` aside) and the `BIRTHS` entries the league now agrees with. It writes nothing.
- **Share** = local minutes / minutes of the players whose country is known; points the same way. All games of the season, with playoffs, and with the
  annulled 2021-22 games (as for all player numbers on the site). A row without minutes is left out.
- **League share** = all clubs' local minutes over all minutes of players whose country is known, not a mean of club shares.
- **Steady clubs** = clubs with games in all seasons but at most one; their joint share shows that the trend is not only about which clubs are in. When all of
  them played every season, the words say that instead.
- **Place** of a club in a season: by minutes share, unrounded; equal shares have the same place.
- **Unknown**: players without a birth country are left out of the birth shares and listed on the page, with club, season and minutes.
- The open season is shown "so far".

## Files

- `data_cache/origins.json`: `{code: {name, birth, nat}}`, the league's raw country codes ('' = none), written by `fetch_birth_dates.py` from the request it
  makes anyway. Only adds and corrects: a blank never replaces a known country. Committed, and by the refresh workflow too.
- `docs/data/local_players/index.json`:
  `{seasons, open, steady: [codes], trend: [{s, b, n, p, st}], clubs: [{s, t, b, n, p, k, of, f}], origins: {S: [[country, share], ...]}, countries: {code: name},
  unknown: [{p, n, t, s, m}]}`. `open` = the unfinished season or null; `b`/`n` = minutes share by birth / nationality, `p` = points share by birth, `st` = the steady clubs'
  minutes share by birth, `k`/`of` = place and number of clubs, `f` = finish (`clubs.season_rows`); shares with 3 decimals; origins by share, all countries;
  `unknown` by minutes, most first, `m` = whole minutes.
- `docs/data/local_players/{S}.json`: `{season, clubs: {CODE: [{p, n, m, pts, s, b, c}]}}`, per club the players that are local by birth or by nationality,
  by minutes: code, name, minutes, points, share of the club's minutes (all players), birth country, nationality,
  local by birth (`l`, true or false).
- Rewritten only when bytes change. Failure rules as `build_starts.py`. Also "trouble with the current season" (old files stay, exit 0): birth countries known for under
  95% of its minutes, a club without a country in `origins.py`, an unreadable `origins.json`. In a completed season a club without a country is an error (exit 1),
  and so are birth countries known for under 95% of its minutes (a lost `origins.json` would be refilled with this season's players only).

## Page

1. **Trend**: a line chart by season, birth (strong) and nationality (thin); in words: the first season, the highest, the latest, then the steady clubs over the same
   seasons and the share of US-born players in the first and latest season.
2. **Clubs, season by season**: season menu; table with place, club, minutes, points, by nationality, and the three locals with most minutes. The share opens the club below.
3. **One club**: club menu; its share in every season it played against the league's, and its local players in the chosen season. Players local by
   nationality only are marked "born in Cyprus", so nobody wonders where Vezenkov is.
4. **Where the minutes come from**: birth countries in the chosen season, ten largest as bars, beside the first season's share; the rest as "N other countries".
5. **Most local teams** (ten team-seasons, finished seasons) and **Every champion** (season, club, share, place).
6. Notes: what local means (not where a player grew up or was trained), where birth countries come from, nationality is today's, Monaco,
   Kosovo, players without a birth country (folded list; its heading counts players). Monaco's card and player note say "Monaco or France"
   for "the club's country".

Address: `?season=2019&team=ZAL`, starting year; wrong values fall back to the latest season and its most local club. The address follows the choices.

Clubs page, team-season: "Local players: 53% of minutes, 1st of 20" with a link to `local-players.html?season=&team=`; without the file, no line.

## Words

Plain and neutral: "local players", "born elsewhere", never "foreigners", never "homegrown", never that a share is good or bad, or explains results. "Share of minutes" is always named.
