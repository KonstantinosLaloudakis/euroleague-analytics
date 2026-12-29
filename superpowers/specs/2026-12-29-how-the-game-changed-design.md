# How the Game Changed

Status: approved by the owner on 2026-12-29. Everything marked "my call" was approved with it.

## Why
With 2000-01 to 2006-07 on the site, it covers 27 seasons, but no page says how the league's basketball changed over them. The page tells that story to visitors (and to a LinkedIn audience), and ends in the table a reference site should have: the league averages of every season.

**Success:** a visitor learns three or four true things in two minutes, and somebody writing about a season finds its averages in one place.

**Not goals:** ranking players or teams; saying which era was better; explaining causes the data cannot show.

## Approaches
1. **Guided story, then a table** (chosen by the owner). Each chart has one finding. Easy to share, useful as a reference.
2. An explorer: any statistic, any season. Flexible, but the visitor has to find the story.
3. More charts on the Pace page. Least work, but that page starts in 2007-08 and is about speed only.

**Left out after a check: era-adjusted player numbers.** Scaling every season to today's scoring keeps the same 12 players at the top of career points and the same 12 seasons at the top of points per game (order changes a little). It would add a second set of numbers and no new insight.

(2026-12-29, correction: that check used all games and a 12-game minimum. Under All-Time Records' 15 games a few names on the season list change, and career points keep the same names at the top 12 and 20, not at every length. What holds is that most names at the top of both lists stay, and About says that.)

## What the check found
Regular season and Top 16, official team totals. The build works everything out again.

| | 2000-01 | 2010-11 | 2021-22 | 2025-26 |
|---|---|---|---|---|
| Points a team a game | 81.3 | 74.3 | 77.2 | 86.2 |
| Possessions per 40 minutes | 75.2 | 70.5 | 69.6 | 73.8 |
| Points per 100 possessions | 107.6 | 104.2 | 110.2 | 116.0 |
| Threes, % of shots | 30.1 | 32.6 | 39.7 | 41.3 |
| Two-point % | 53.2 | 50.9 | 53.4 | 55.6 |
| Three-point % | 34.8 | 33.1 | 35.8 | 36.0 |
| Free throws tried per 100 shots | 40.8 | 33.2 | 26.0 | 30.8 |
| Baskets with an assist, % | 38.3 | 51.1 | 58.5 | 61.9 |
| Players with 30+ minutes, per team a game | 2.2 | 1.4 | 1.0 | 0.7 |

- **Why scoring rose since 2010-11:** about 70% better scoring per possession, 30% more possessions. Since 2021-22 it is about half and half.
- **The line:** it moved from 6.25 m to 6.75 m for 2010-11. Threes fell from 36.6% to 32.6% of shots and were back above the old level in 2015-16.
- **Three-point accuracy** by season matches a table Eurohoops published in 2013 to a tenth of a point (all games), so the old box scores can be trusted here.

## The page
`how-the-game-changed.html`, in the Season menu (my call). Address: no parameters.

**Top:** one sentence with the biggest change, then four numbers, first season against the last completed one: points, threes, assisted baskets, players with 30+ minutes.

**Seven parts.** Each has a title, one finding, a line chart over all seasons and, where needed, one note.

1. **The three-point era.** Share of threes. The line change is marked on the chart.
2. **Scoring: down, then up.** Points a game. The finding names the lowest completed season and splits the rise since then into pace and efficiency.
3. **Slower, then faster again.** Possessions per 40 minutes. Link to Pace for teams and playoffs.
4. **Better shooting, fewer mistakes.** Three small charts: two-point %, free-throw %, turnovers per 100 possessions.
5. **Fewer trips to the line.** Free throws tried per 100 shots.
6. **More baskets come from a pass.** Assisted baskets. Note: "Part of the rise may come from scorers giving assists more freely. The box scores cannot tell the two apart."
7. **Stars play less.** Players with 30+ minutes per team a game.

**The table:** one row per season, newest first; the season links to its page. Columns: games, points, pace, points per 100 possessions, 2P%, 3P%, FT%, share of threes, free throws per 100 shots, rebounds, assists, assisted %, turnovers, steals, blocks, fouls, players with 30+ minutes. The first column stays in place when the table scrolls sideways.

**Rules for the text**
- Numbers in a finding come from the data, never typed. Each finding has a condition ("threes are higher than in the first season"); if it stops holding, a neutral sentence takes its place.
- Findings compare completed seasons. The season being played is an open dot labelled "so far" and its table row says so. The text therefore does not change every night.
- A rule change is shown as a date, not as a proven cause: "the line moved back" and "threes fell", side by side.
- 2000-01 carries a note: half of Europe's top clubs played in another competition, so part of the change to 2001-02 is a change of teams.
- 2019-20 was stopped: its numbers cover the games played.

## Numbers
- **Games:** regular season and Top 16. Playoffs and Final Four are left out because they are slower and only a few teams play them. The two forfeits have no box score and are left out.
- **Source:** official team totals (`data_cache/team_totals_{S}.json`), which also count what is credited to no player. Playing time comes from the box scores.
- **Pace, points and points per 100 possessions** come from `pace.json` for the seasons it has. For 2000-01 to 2006-07 the same formula runs on the team totals. For the later seasons both ways differ by at most 0.3 possessions, and by almost nothing from 2017-18 on, so the line has no visible step.
- **The three-point share has to agree with the Seasons page.** That page counts all games today. My call: it changes to regular season and Top 16 too, which moves its numbers by a few tenths.
- **Rates** are sums over the season (all makes over all tries), not averages of games.

**Left out:** where shots come from (rim, mid-range). The share recorded at the rim falls from 39% to 32% within one season, 2007-08 to 2008-09, and to 24% by 2013-14, which points to a change in how locations were recorded. Also home advantage, which belongs to a later page on crowds and arenas.

## Parts
- `league_history.py`: pure functions, season totals to one row per season, the split of a scoring change, the findings.
- `build_league_history.py`: writes `docs/data/league_history.json`; runs in `refresh_all.py` after pace. A completed season with missing data stops the build; the season being played may be thin or empty.

  (2026-12-29, after the final review: when all the missing data is in the current season, also once it has a champion, the old file is kept and the build exits 0, because exit 1 stops the nightly commit of the whole site. Older seasons still stop it. And the season being played takes pace.json's numbers only when they are of as many games as its row.)
- Page, page script and a core script without DOM, like the other pages. Charts use the site's Plotly theme and look like the trend chart on Pace. On a phone they stack and the page does not scroll sideways.
- Links to the page from Seasons (the trend tiles) and Pace. About gets a section, `superpowers/reference/` too.

## Tests
- Hand-made season: every rate, overtime in pace, a team-game without totals.
- Real files: 27 seasons, no gap; pace and points equal `pace.json`; the three-point share equals the Seasons page.
- The split of a scoring change adds up to 100%.
- Each finding: its condition true, false, and with the current season empty.
- Figures quoted on About equal the data. No figure on another page changes except the three-point share on Seasons.

## Order
Building starts when the seasons 2000-01 to 2006-07 are finished, because the page needs their data and changes the same Seasons files.

## Sources for the rule change
- [FIBA, 2008: the line moves to 6.75 m from October 2010](https://www.fiba.basketball/en/news/pr-n-025-the-fiba-central-board-approves-historic-rule-changes)
- [Eurohoops, 2013: EuroLeague three-point shooting before and after 2010-11](https://eurohoops.net/en/dribbling/22072/675-meters-no-problem)

## Left to the builder
Exact wording within the rules above, chart heights, the order of table columns on a phone.
