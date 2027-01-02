# Frontend

The site in `docs/`: shared code, conventions and every page.

## Conventions and shared code

- Seasons before 2007-08: `constants.js` has `FIRST_BOX_SEASON`, `FIRST_PBP_SEASON`, `hasReplay(season)` (no Replay link or game before 2007-08; `replay.html` says so), `hasFinalFour(season)`, `SERIES_FINAL` and its finish words. Core files take them from `require('./constants.js')` under Node. `TeamLogos.has(code)` tells whether there is a logo (Ulker has none). `tests/test_since_texts.py` keeps "2007-08" off the pages that reach back, but for the lines it lists
- Python scripts export to `docs/data/current/dashboard.json` (main data source for all pages)
- Per-game WP replay data lives in `docs/data/{season}/{gamecode}.json`
- The game file's `adv.b` (box lines, with `pir`), `adv.i` (impact) and `adv.f` (four factors) come from the play-by-play alone (`preprocess_wp_data.play_figures`, every feed's shot codes), because the daily job has no box scores of the season being played. Lines go by player id; two of a team with one surname get an initial. No line for a player fouled on the bench only. The feed's ids without a shirt number that never shoot or come on are not counted anywhere (in 2007-08 they would add rebounds and turnovers the official totals don't have). The page shows the file's PIR (a dash without one). A few lines differ from the official box score, mostly by 1 point of PIR (2016-17, 2022-23, 2025-26, 2026-27 to date), where the feed differs. After a change rebuild every season (`python preprocess_wp_data.py`); only these three parts may move
- Top Lineups come from the rotation file (`lu`, see `players.md` Rotations). Game files published before 2027-01-02 keep an `adv.l` that nothing reads (left so 5,000 files were not rewritten); new ones have none. `adv.s[].n` (shot chart) is the box score's name, by player id (`shot_labels`); a player without a box line keeps the surname
- Nav and search live only in `docs/nav.js`; each page has just `<nav class="site-nav" id="site-nav" aria-label="Main"></nav>` + `<script src="nav.js"></script>`. Add new pages to `NAV_GROUPS` there, each with `text` (also the page's `<h1>` and tab title), `desc` (at most 50 characters; shown in the menu and in "All pages" on the Season Hub, drawn by `docs/hub-pages.js`) and `words` (what else people type to find it); club nicknames for the search are in `CLUB_WORDS` (`tests/test_nav_pages.py` enforces the placeholder and that targets exist)
- `addCredit()` in `docs/nav.js` puts "Statistics: euroleague.net" at the foot of every page that loads it, inside `.site-footer` or in a new footer. The league's terms ask for a visible credit wherever its statistics are shown; `tests/js/nav-credit.test.js` checks it
- Player links go through `docs/player-links.js` (`PlayerLinks.link/url`; `bindChartClicks` for Plotly charts); links only when a career page exists
- Links to a club or team-season go through `docs/club-links.js` (`ClubLinks.link/url(team, season)`, after `ClubLinks.ready`); no link for an unknown club or a season outside its first and last one. The index doesn't list seasons missed in between (e.g. PAR 2015), so pass only seasons from rows that show the club played
- FIBA's seasons (before 2000-01): `constants.js` has `FIRST_FIBA_SEASON` (as `season_config`), `isFiba(season)`, `lacksPir(season, gamecode)`, `FIBA_MARK`, `FIBA_SPAN`, `FIBA_TOTALS_NOTE`, `hasFibaSeason(rows)`, `totalsNote`/`gameTotalsNote`, `fibaCredit(season)` (link to FIBA's page of the season) and `firstDataSeason(years)` = the first season of a page's own index, so that texts say 1991-92 only with the data. A season row may carry `have` (games behind an average) and `tot` (exact sums). The text tests keep "2000-01" off pages too (`tests/test_since_texts.py`, with its kept lines; About: `tests/test_about_early.py`)
- The SuproLeague of 2000-01: `constants.js` has `SUPRO` (season, page id, `comp`), `isSupro`, `seasonId`, `seasonName`, the marks (`SUPRO_MARK` with `SUPRO_KEY`, `SUPRO_TOTALS_NOTE`) and `SUPRO_CREDIT` (FIBA). In a browser name these constants directly: a `const` is not on `window`. A page that speaks of it reads the data (`suproleague` in an index file), so that it says nothing of it without the data; `season=2000` stays the EuroLeague.
- Links to a season's page go through `docs/season-links.js` (`SeasonLinks.link/url(season)`, after `SeasonLinks.ready`); only seasons in `docs/data/season_pages/index.json`, and pages read the same without it. It also writes the Season Hub's `#hub-season` line
- The Clubs, Seasons, Greatest Teams and Awards pages share `docs/club-ui.js` and `docs/club-ui.css` (`cl-` classes: cards, tables, finish marks, story list, award winners, tiles, tabs, previous/next)
- Moves on other pages come from `docs/moves.js` (`Moves.player(code)` after `Moves.ready`, `Moves.clubSeason(code, season)`, `Moves.has(season)`; load `transfers-core.js` first, its wording is reused): the Moves card on Careers, "In and out" on a Clubs team-season, one link each on Seasons and Projections. Files are asked for only when used (`players.json` is large); pages draw first and read the same without them
- Honours on the Careers, Coaches, Clubs and Seasons pages come from `docs/honours.js` (`Honours.player/coach(code)`, `club(code)`, `clubSeason(code, season)`, `season(season)`, after `Honours.ready`; needs `clubs-core.js` and `awards-core.js`); pages fill them in afterwards, nothing waits for them and they read the same without the file. Player codes and coach codes are separate: the same code can be both (`ADG`)
- Player names go through `docs/names.js` (`PlayerNames.full/short/surname/responsiveHtml/chartLabels/matches`); never format names ad hoc
- Team logos go through `docs/team-logos.js` (`TeamLogos.html(code, {size})`), 64px thumbnails in `docs/logos/64/`; `TeamLogos.name(code)` is the club's name beside a logo in a table (its code on phones)
- Spell the competition "EuroLeague" in all text (`tests/test_league_spelling.py`); URLs, the `euroleague_api` package and `EUROLEAGUE_*` variables keep their names.
- WPA is stored in percentage points and shown as 1.0 = 100 of them, like Scoring WPA: `wpaText` in `constants.js` (percentile card: `formatValue`)
- Shot Lab (`shot_stats.json`): zone `A`, "At Rim", is a two within `shot_quality.RIM_CM`, as on Shot Quality, not the league's own zone A
- Title Race shows the last playoffs until the new ones start: links to "this season's odds" go to `index.html#tab-standings`
- About: a new section goes into its group in the contents (`.toc-group`, with its count) and at the same place in the page; a new page also into Dashboard Pages, folded under its name (`tests/test_about_contents.py`)

## Link previews

`make_previews.py` (Pillow, fonts in `fonts/`) draws what a shared link shows: `docs/previews/{page}.png` for each page in `STORIES` (the five story pages: How the Game Changed, How Players Age, Home Court, The Bonus, Fouls Drawn), from that page's JSON and finished seasons only, and `docs/og-image.png` for every other page. It runs last in the charts phase of `refresh_all.py`, so nightly.

- **Drawn again** only when the picture's description (its words, figures and chart values, and `STYLE`) differs from the one stored inside the PNG, or the PNG is missing or damaged. A change of the drawing code or of a font is in no description: raise `STYLE`.
- **The old picture stays** when a story's data is missing or damaged or its finding no longer holds; the other pictures are still drawn and the exit code is 0, so the only sign is a `WARNING {page}` line in the nightly log. If the finding has really changed, the story's function needs a new line and rule.
- **After running a story's builder by hand** (`build_league_history.py`, `build_aging.py`, `build_home_court.py`, `build_team_fouls.py`, `build_fouls_drawn.py`) a figure may have changed: run `make_previews.py` and commit the picture, or `tests/test_make_previews.py` fails.
- **A new page** needs the tags `og:image` (full address), `og:image:width`, `og:image:height` and `og:image:alt` (no figures in it), or `tests/test_link_previews.py` fails. A new story page also needs its function and entry in `STORIES` and its own picture, named after the page.

## Pictures to share

`docs/share-card.js` (global `ShareCard`, tests in `tests/js/share-card.test.js`; design: `superpowers/specs/2026-12-31-share-cards-design.md`) draws the 1200x1350 images of the findings of the story pages and of a career, and gives the percentile card (`percentile-card.js`, loaded after it) its logo tile and download. A page loads it after `constants.js` and `team-logos.js`; the button's look is `.share-btn` in `style.css`.

- **A finding's picture on a page:** the core file's `cards(data)` calls `findingCards(page, data.parts, [[key, fiba, content]])`, `content()` giving `{plots}` or `{groups}` (and `lead`, words before the note; every picture of How the Game Changed leads with the games its figures count, and names the SuproLeague's clubs only while its season is in the data). The page file puts `findingButton(cards, key)` into the finding's HTML, calls `wireFindings(cards, file)` once that HTML is written, and `showFindings(cards)` once its charts are drawn: a button of a chart is hidden until then, one of rows shows at once.
- **Title, sentence and note** come from the data file's part. The note of the picture is `card`, else `note`, at most 185 characters (two lines), with `lead` in front counted too. Nothing at run time checks the 185: only the builders' tests do (and the JS test of How the Game Changed for its `lead`), so a new page needs its own. A picture is seen without its page, so a warning or a unit that the page says beside the chart goes into `card`.
- **The page never fails because of a picture:** a picture that cannot be built leaves only its button out (`findingCards` catches it), one that cannot be drawn or saved says so on the button and in its `aria-label`, and `wire` logs the error. The saved file's address is revoked after 60 seconds.
- **Charts stacked in one picture:** `GameChangedCore.chartSpec` has the option `labels` (`'ends'` or `'none'`) so that a season is at the same place in each: the same room on the left, and either all of them label their first and last value or none does (`stackedSpecs`).
- **A career** (`careerModel`, `drawCareer`; the page loads `honours.js` too): with at most 3 bars the highest is at most 300 px, so that a short career draws no giant bar. Gold needs two finished seasons with points. A season is open ("so far", never gold) only while its row in `season_pages/index.json` says `playing` (`openSeason`), not by the dashboard's season, which stays from the final to the next autumn; with none open the last bar is an ordinary one with its year; when the list did not load none is gold, as one could be open. The tile of blocks averages only the games where they are known: when some season has none, the note says since when they are (`FIRST_BOX_SEASON`). When every season is the SuproLeague's (`comp`), the heading names it. The words of an award are `Honours.words`, as on the chips.

## Pages

- index.html (Season Hub)
- next-round.html (Next Round, second in the Season menu; `#PAR-ZAL` = home-away lands on a game; the Season Hub forecast cards and Head-to-Head link to it through `previewHref` in `constants.js`; `next-round.js`/`next-round-core.js`)
- team.html
- players.html
- player.html (Careers; `?code=`; the When he scores card; the EuroCup card under the season table, for a player with the `eurocup` key (`players.md`, "Careers"): the season table's columns, which its tabs switch too, no sorting, clubs as text, the ULEB Cup note only with a season up to `LAST_ULEB_SEASON`; the row of shortcuts under the hero is `career-jumps.js`, a new card needs an entry in its `CARDS`, and `#clock-card`, `#gc-splits-card`… lands on a card)
- h2h.html
- recap.html
- shots.html
- network.html (Playmaking; `?season=` = starting year, `?team=`; the Where assists land card)
- replay.html
- playoffs.html
- mvp.html
- pace.html (Pace)
- how-the-game-changed.html (How the Game Changed, last in the Season menu; no parameters; `how-the-game-changed.js`/`-core.js` over `data/league_history.json`, see `teams.md`. Text and table draw first; Plotly loads `async` and the charts, hidden until then, follow. Each chart's y range comes from `yRange` in the core. The core also places the value labels, in the pixels of the chart's box: each belongs to its own season and is left out on a narrow chart where it has no clear place, so the page redraws when a chart's width changes)
- how-players-age.html (How Players Age, last in the Players menu; `?list=play|pts10|pts20|pts30|reb10|ast10&end=young|old#records` opens a list; `how-players-age.js`/`-core.js` over `data/aging.json`, see `players.md`. Text and tables draw first; the trend charts are `GameChangedCore.chartSpec` (load `how-the-game-changed-core.js` before the page's core), with every second season label on a narrow box)
- fouls-drawn.html (Fouls Drawn, Players menu; `?season=` = starting year or `career`, `&sort=per40|diff|exp|fd|m|ft|off|other` (opens on `per40`; the last three only in seasons with play-by-play and in careers), `&asc=1`, `&q=` a name; `fouls-drawn.js`/`fouls-drawn-core.js` (rows, order, search, address; also used by the Careers page) over `data/fouls_drawn/`, see `players.md`. Only the season on show is loaded. Linked from The Bonus and, for careers in `career.json`, from the hero of `player.html`)
- home-court.html (Home Court, last in the Teams menu; no parameters, `#attendance` and the other parts' ids land on a part; `home-court.js`/`-core.js` over `data/home_court.json`, see `teams.md`. Text, rows and tables draw first; only the two charts by season are Plotly. The clubs' list is in the file's order, never a ranking)
- possession-starts.html (How Possessions Start, Teams menu; `?season=` = starting year or `all`, `?team=`)
- the-bonus.html (The Bonus, Teams menu; `?season=` = starting year for the team table, `#teams`, `#habit`; `the-bonus.js`/`-core.js` over `data/team_fouls/`. Pictures of rows only, no Plotly; the `habit` picture holds 26 coaches, past that those with more clubs. Linked from How Possessions Start, Timeouts and Coaches. Method in `about.html#the-bonus` (`tests/test_about_the_bonus.py`), which the page's "Beyond chance" chip links to)
- finder.html (Game Finder; player or team games and streaks: `?who=team`, `?mode=streaks`, `one=1` = within one season, `active=1`, `comp=E`/`S` = EuroLeague or SuproLeague only)
- onoff.html (On/Off; the Better shots for teammates career card under the results, `#teammates`, and its second part, Opponents' shots with him on court, `#shots-allowed`; a link with either anchor scrolls there once. Cores: `teammate-shots-core.js`, `shots-allowed-core.js`)
- moments.html (Big Moments)
- shotquality.html (Shot Quality, with a Games tab: expected standings and steals, and a 3PT luck tab: `?tab=luck`; `?from=close|long|corner|other` = the Players tab for one zone, then `?sort=made|fg|diff`)
- greatest.html (Greatest Players)
- timeouts.html (Timeouts)
- coaches.html (Coaches; `?code=` for one coach; `#co-decisions` = the Coaching decisions card)
- clubs.html (Clubs; `?team=` for one club, `&season=` = starting year for one team-season)
- series.html (Playoff Series; `?season=` = starting year (`2000s` = the SuproLeague), `?id=` = r1..r8 (2000-01)/qf1..qf4/sf1/sf2/final/third for one series)
- seasons.html (Seasons; `?season=` = starting year for one season, `2000s` = the SuproLeague of 2000-01)
- starts.html (Is It Real Yet?, Season menu; `?games=`&`wins=` pick a start)
- greatest-teams.html (Greatest Teams; `?by=strength`, `?team=`, `?era=old|new`, `?a=OLY-2011&b=PAN-2023` for "Who wins?")
- local-players.html (Local Players; `?season=` = starting year, `&team=`, `#club` lands on the One club card)
- awards.html (Awards; `?award=` = `mvp`, `f4mvp`, `all`, `defender`, `rising`, `scorer`, `coach` or `most`)
- projections.html (Projections; `?stat=`, `?team=`, `?order=exp|diff|now`, `?view=next|now` once the season is over)
- transfers.html (Transfers, Teams menu; `?season=` = starting year from 2008, `?team=`, `?view=results` for How they turned out)
- scouting.html (Scouting Report, Players menu; `?player=`&`team=`; a what-if, not transfer news)
- compare.html (Compare Players; `?a=`&`b=` = player codes)
- lineups.html (Lineups)
- game-control.html (Game Control; `?team=`)
- gci-history.html (Game Control History)
- records.html (All-Time Records)
- title-race.html (Title Race)
- about.html
