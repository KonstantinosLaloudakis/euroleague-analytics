# Club and season pages: design (2026-12-23)

Status: direction, approach and the decisions marked "agreed" approved by the owner on 2026-12-23 ("go with your picks
and merge when clean"). Items marked "my call" were filled in while writing.

## Why

The site aims to be "Basketball Reference for EuroLeague". Players, coaches and playoff series have history pages; clubs
and seasons do not. The Team page covers the current season only. A visitor (typically a fan arriving from LinkedIn)
should land on a club's page and first get **the club's story and its best seasons** (owner's words), with the reference
tables below.

## Goals

1. A page for each of the 66 clubs since 2007-08, story and best seasons first.
2. A page for each of the 412 team-seasons.
3. A page for each season (Part 2).
4. The pages join what exists: careers, coaches, series, replays, lineups, rotations.

**Non-goals:** a "greatest teams ever" ranking with cross-era matchups (the next feature, builds on the ratings here);
one HTML file per team-season; hand-written club histories; domestic or EuroCup results; anything before 2007-08 except
the title years.

**Would make it a failure:** a fan spots a wrong title count or record; the story reads like filler; a title season is
missing from "best seasons"; the nightly refresh breaks.

## Approaches

- **A. New Clubs and Seasons pages reading small ready-made files (chosen).** Like Coaches. The Team page stays about
  this season; the two link to each other.
- B. Extend the Team page: one page fewer, but the story sits under this season's cards and the page knows only current
  teams.
- C. One HTML file per team-season: best for search engines, 412 more generated files. Possible later.

Order (agreed): Part 1 = clubs and team-seasons, Part 2 = seasons. Each part is merged on its own.

## Facts established

- 66 team codes = 66 clubs, no club has two codes. All have a name in `docs/constants.js` and a 64px logo.
- 2021-22: the league expelled CSK, UNK and DYR and annulled all their results. `player_games_2021.csv` still has those
  68 games. Official standings show 28 games per remaining team, matching our data without them.
- 2019-20 stopped after 28 rounds: no playoffs, no champion.
- Official final standings, with groups (regular season and, to 2015-16, Top 16), are available for every season from
  `/v3/competitions/E/seasons/E{S}/rounds/{r}/basicstandings`. In a Top 16 round it returns the Top 16 groups.
- Strength alone is the wrong order: Olympiacos' 2011-12 and 2012-13 title teams rate about 5th or 6th in the league.
- 2017-18 game 14 (Khimki-Zalgiris) is wrong in `player_games_2017.csv` (66-77, a player missing); the league has Khimki
  winning 85-77. Part 1 refetches it first. With that, wins match the official tables in every completed season but one:
- 2022-23: the league took two wins off Panathinaikos for breaching financial rules (announced April 2023). Played 11-23,
  officially 9-23 and 17th.
- Official points for and against leave out overtime in some seasons, so only wins, losses and places are used.

## Rules shared by both parts

**Voided games.** The 68 games are left out of every team result on these pages: records, ratings, team stats, streaks,
game records, coach records at a club. The three clubs' 2021-22 seasons are shown as "Expelled, results annulled"
with their results before that, and are never ranked. Player totals (club leaders, player bests, rosters) keep those
games so they agree with Careers. Coaches pages count them today and stay as they are; About says so. One constant, one
place: `clubs.VOID = {2021: {'CSK', 'UNK', 'DYR'}}`. The lineup, rotation and impact files still include those games: their
blocks say "Includes games that were later annulled" on every 2021-22 team-season.

**Penalties.** Records are results as played; `clubs.PENALTIES = {(2022, 'PAN'): 2}` adds a note ("The league later took
two wins off Panathinaikos for breaching its financial rules: officially 9-23") next to the official place.

**Rating.** Points per game better than an average team of that season. Exactly: home edge H = mean home margin over the
season's counted games outside the Final Four; y = margin minus H (home), plus H (away), unchanged in the Final Four;
solve (X'X + 2I) r = X'y over team-game rows with +1 for the team and -1 for the opponent. Unit: points. Rank = among
that season's teams, on the unrounded value. Near-ties are common, so the story mentions a champion's rank only when it is
3rd or lower. Pages call
it "rating" and explain it once. It must not use `coach_pages.adjusted_margins`, which corrects half the home edge.

**Finish.** Highest stage: title, final, Final Four, playoffs, play-in, Top 16, regular season; `stopped` for every team
in 2019-20; `expelled` for the three clubs in 2021-22; `playing` for a current-season team still in
(`coach_pages.still_playing`).

**Best seasons.** Ordered by finish, then rating (agreed). Completed seasons only. `stopped` seasons rank as regular
season; `expelled` ones are not ranked. Top 5; the block is hidden for clubs with fewer than 3 ranked seasons (my call).

**Titles before 2007-08** (agreed). `club_history.py` holds `EARLIER_TITLES = {code: [season start years]}`, with sources in its docstring:
the league API's `winner` for 2000-01 to 2006-07, Wikipedia's "EuroLeague Championship Game" title-holders list for
1957-58 to 1999-2000 (no second independent source could be opened). In 2000-01 two competitions crowned a champion:
Virtus Bologna (EuroLeague) and Maccabi (FIBA SuproLeague); both count, Maccabi's marked "SuproLeague".
MAD 1963 1964 1966 1967 1973 1977 1979 1994; CSK 1960 1962 1968 1970 2005; PAN 1995 1999 2001 2006; TEL 1976 1980
2000 2003 2004; OLY 1996; MIL 1965 1986 1987; BAR 2002; VIR 1997 2000; CTU 1981 1982; CIB 1984 1985; JOV 1993;
ZAL 1998; ROM 1983; PAR 1991; LMG 1992. Shown as one line under the header, by the year the title was won, e.g.
"Also champions in 1997 (before our data starts)". Titles in tiles and lists count from 2007-08 and say so.

**Player names, logos, colors, links** go through the shared helpers, as everywhere.

## Part 1: Clubs

### Address

`clubs.html` = list. `clubs.html?team=OLY` = club. `clubs.html?team=OLY&season=2012` = team-season (start year, as on the
Series page). Unknown team or a season the club did not play: a friendly message with a link back. Menu: "Clubs", second
in Teams.

### List

Sortable table of all clubs: logo and name, seasons, first–last, W–L, win %, Final Fours, titles since 2007-08. Default
order: titles, then finals, Final Fours, wins. Filter "This season's teams".

### Club page, top to bottom

```
[logo] Olympiacos                                      [This season ->]
20 seasons · 604 games · 3 titles since 2007-08
Also champions in 1997 (before our data starts)
[tiles: W-L | Playoffs W-L | Final Fours | Finals | Titles]

THE STORY            3 to 7 sentences written from the data
BEST SEASONS         up to 5 cards: season, finish, W-L, rating (rank), coach, best player -> team-season
SEASON BY SEASON     bar chart of rating per season, finish marked, gap where absent; the full table under it
GREATEST PLAYERS     top 10 in games, points, rebounds, assists, PIR (tabs)
CLUB RECORDS         team and player single-game bests, streaks; each links to Replay when the file exists
COACHES              every head coach here: seasons, W-L, best finish -> coach page
```
"This season" shows only for current teams. Sections without enough data are hidden (agreed): chart under 3 seasons,
story under 2 facts, streaks under 3 games.

### The story (agreed: automatic, from rules)

`club_story.py`, pure functions. Each rule looks at the club's data and returns None or a fact: `kind`, `season` (or
None), `weight`, `text`. Text uses `{t:CODE}`, `{p:code}`, `{c:code}` and `{s:2012}` tokens that the page turns into links,
as `rivalry-text.js` does. The page shows up to 7: the highest weights, then in time order, so it reads as a story. Rules:

1. Titles: opponent and score of the final, coach, and rank of the rating when it was 3rd or lower ("with only the
   5th-best rating"). Back-to-back titles are one sentence.
2. Finals lost. 3. Final Fours without a final, summed up in one sentence.
4. No Final Four: the furthest it went and when.
5. Longest run of seasons in the playoffs (4+). 2019-20, which had none, neither breaks nor adds to a run, and the
   sentence says so when it falls inside one. 6. Absence of 2+ seasons and the return.
7. Biggest one-season rise or fall in rating, only when it changed the finish.
8. 2019-20 when the club was in the league's top 3 at the stop. 9. 2021-22 expulsion.
10. All-time leading scorer at the club, with games.
11. This season so far (current teams): record and rating rank; always shown, last.

Sentences must be true, plain and not repeat each other (a season appears in at most two). Every number is computed. "Since 2007-08" is stated
wherever "first", "only", "most" or "all-time" is claimed. Superlatives are allowed only as such claims.

### Team-season page

Header: club, season, finish, W–L (home, away), official regular-season place (and group), rating and rank, coach(es)
with W–L, previous/next season of the club, links to the club, the season (Part 2) and each playoff series played.
Then: **Roster** (GP, GS, MIN, PTS, REB, AST, STL, TOV, BLK, FG2%, FG3%, FT%, PIR per game, impact and wins added when the
season file has the player; a player traded within the league shows only his games for this team; impact is marked "season
total" then), **Team stats** (offensive and defensive rating, pace, the four factors for both ends, 3-point share, each
with league rank), **Rotation** (the existing heatmap), **Best lineups** (from `lineups/{S}.json`, hidden when none),
**Games** (round, date, opponent, home/away, score, result, phase; Replay link; voided ones struck through and labelled).

### Data

`build_clubs.py` (Phase 2, after `build_series.py`; pure helpers in `clubs.py`), modelled on `build_coaches.py`: reads every
season each run, rewrites files only when bytes change, writes nothing and exits 1 when a completed season lacks data,
the current season only warns.

- `docs/data/clubs/index.json`: seasons, `season`, list rows.
- `docs/data/clubs/{CODE}.json`: club page.
- `docs/data/clubs/{CODE}/{S}.json`: team-season page.
- `data_cache/final_standings.json` (committed): official final tables of completed seasons, `{S: {RS: [...], TS: [...]}}`
  with group, position, code, w, l. Written once per season by `fetch_final_standings.py`, which is also
  added to the rollover steps in CLAUDE.md. The current season uses root `standings_{S}.json`. Missing standings leave the
  place empty; they never stop the build.
- Lineups, rotations and series are read in the browser from their existing files.

The rotation heatmap drawing moves from `team.js` into a shared `docs/rotation-heat.js`, used by both pages; the Team page
must look and behave as before.

### Links in

Team page header -> club page ("Club history"); Careers season table and Coaches season table -> team-season; Series page
team names -> team-season; nav search finds the 46 clubs not in the current season (-> club page) and current teams stay on
team.html.

## Part 2: Seasons

`seasons.html` = list of seasons (champion, final, leading scorer, best rating). `seasons.html?season=2012` = one season,
newest by default from the menu's list ("Seasons", first in History).

One season: header with champion, final score, format in one line ("24 teams, 4 groups, Top 16, best-of-five
quarterfinals", from the data); a short summary by the same story rules (champion and its rating rank, best team, biggest surprise =
lowest-rated Final Four team, tightest final); final standings from the official tables, by group and phase; playoffs as compact
results linking to Series; ratings of all teams; stat leaders (PTS, REB, AST, STL, BLK, PIR per game, impact), minimum
half of the most games any club played that season; best single games; league trends against the season before (pace, points, 3-point share). Every team links to its
team-season. 2019-20 and 2021-22 carry their notes. The current season shows "so far" and links to the Season Hub.

Data: `docs/data/season_pages/index.json` and `{S}.json`, by `build_seasons.py` using the same helpers. Links in: Records,
Series (season heading), team-season pages, Season Hub.

## Quality bar

- Python tests for each rule and for the invariants: titles since 2007-08 equal the champions in `series/index.json`;
  W–L per season equals official standings for every completed season (regular season and Top 16), 2021-22 included,
  after `PENALTIES`;
  team-season totals add up to the club totals.
- JS tests for the pure page logic (`clubs-core.js`), page tests in the style of `tests/test_coaches_page.py`.
- Every club's story read by a person-like review for truth and tone before merge, at least OLY, PAN, MAD, CSK, IST, ULK,
  PRS, TIV and a one-season club.
- 390 px and 1280 px: no sideways page scroll, 44 px controls, text contrast 4.5:1, no console errors.
- About entry, CLAUDE.md, `feature-ideas.md` updated. Nightly refresh runs the builder.

## Left to the builder

Weights of story rules, exact wording, card layout, chart styling (inline SVG), JSON key names, record list details.

## Builder check (2026-12-23)

An independent reviewer read this design against the repository. Settled from its questions: the 2017-18 game is repaired at
the source; penalties are a note; the exact rating formula; 2021-22 label on lineup and rotation blocks; 2019-20 in playoff
runs; no shot-quality block.
