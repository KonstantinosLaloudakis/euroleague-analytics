# EuroLeague Analytics

[![EuroLeague Analytics: every season since 1991-92](docs/og-image.png)](https://konstantinoslaloudakis.github.io/euroleague-analytics/)

**[Open the website](https://konstantinoslaloudakis.github.io/euroleague-analytics/)** · [How the numbers are made](https://konstantinoslaloudakis.github.io/euroleague-analytics/about.html)

Statistics, history and forecasts for EuroLeague basketball. The site covers every season since 1991-92 (play-by-play since 2007-08), the SuproLeague of 2000-01 included, with a page for every player, club and season, and for every head coach since 2000-01, and updates itself during the season.

## What you can look up

**This season**

- [Season Hub](https://konstantinoslaloudakis.github.io/euroleague-analytics/): results, standings, playoff odds and forecasts
- [Next Round](https://konstantinoslaloudakis.github.io/euroleague-analytics/next-round.html): what each coming game is worth to both teams
- [MVP Race](https://konstantinoslaloudakis.github.io/euroleague-analytics/mvp.html): who leads, and why
- [Is It Real Yet?](https://konstantinoslaloudakis.github.io/euroleague-analytics/starts.html): what teams with a similar start did next

**Players**

- [Careers](https://konstantinoslaloudakis.github.io/euroleague-analytics/player.html): every player's seasons, games and honours
- [Projections](https://konstantinoslaloudakis.github.io/euroleague-analytics/projections.html): what to expect from each player, tested on past seasons
- [Scouting Report](https://konstantinoslaloudakis.github.io/euroleague-analytics/scouting.html): what a player would bring to another club
- [Shot Quality](https://konstantinoslaloudakis.github.io/euroleague-analytics/shotquality.html): how good the shots are, and who makes more of them than expected
- [On/Off](https://konstantinoslaloudakis.github.io/euroleague-analytics/onoff.html): a team with and without a player on court

**Teams and coaches**

- [Clubs](https://konstantinoslaloudakis.github.io/euroleague-analytics/clubs.html): every club's story, season by season
- [Coaches](https://konstantinoslaloudakis.github.io/euroleague-analytics/coaches.html): records, style and decisions
- [Transfers](https://konstantinoslaloudakis.github.io/euroleague-analytics/transfers.html): who signed whom, and how it turned out
- [Lineups](https://konstantinoslaloudakis.github.io/euroleague-analytics/lineups.html), [Playmaking](https://konstantinoslaloudakis.github.io/euroleague-analytics/network.html), [Timeouts](https://konstantinoslaloudakis.github.io/euroleague-analytics/timeouts.html) and [Pace](https://konstantinoslaloudakis.github.io/euroleague-analytics/pace.html)

**History**

- [Game Finder](https://konstantinoslaloudakis.github.io/euroleague-analytics/finder.html): search every box score, or look for streaks
- [Game Replay](https://konstantinoslaloudakis.github.io/euroleague-analytics/replay.html): any game, play by play, with each team's chance to win
- [Greatest Players](https://konstantinoslaloudakis.github.io/euroleague-analytics/greatest.html) and [Greatest Teams](https://konstantinoslaloudakis.github.io/euroleague-analytics/greatest-teams.html)
- [Seasons](https://konstantinoslaloudakis.github.io/euroleague-analytics/seasons.html), [Playoff Series](https://konstantinoslaloudakis.github.io/euroleague-analytics/series.html), [Awards](https://konstantinoslaloudakis.github.io/euroleague-analytics/awards.html) and [All-Time Records](https://konstantinoslaloudakis.github.io/euroleague-analytics/records.html)

## The main models

- **Impact:** a player's effect on the team's scoring margin per 100 possessions, from who was on court (adjusted plus-minus) combined with the player's box score.
- **Win probability:** each team's chance at every moment of a game, from the score, the clock, home court and both teams' strength.
- **Expected points:** what a shot from that spot is usually worth. It separates taking good shots from making them, and flags the results that go beyond chance.
- **Oracle:** the forecast of each game, from schedule-adjusted ratings and Elo. Ten thousand simulated seasons turn the forecasts into playoff odds.

Formulas, sample sizes and test results are on the [About page](https://konstantinoslaloudakis.github.io/euroleague-analytics/about.html).

## How it works

Python scripts download the data, compute the ratings and write JSON files. The website is plain HTML, CSS and JavaScript that reads those files, with no build step or server. GitHub Actions runs the full pipeline from Wednesday to Saturday and refreshes the game replays every day.

| Folder | What it holds |
|---|---|
| root | The pipeline: `refresh_all.py` runs the `fetch_*`, `calculate_*` and `build_*` scripts in order |
| `docs/` | The website and its data |
| `data/`, `data_cache/` | Downloaded shots, play-by-play and box scores |
| `outputs/rounds/` | Ratings, forecasts and charts of each round this season |
| `archive/` | The same for past seasons |
| `tests/` | Python and JavaScript tests |
| `superpowers/` | Design notes, plans and reference for working on the code |
| `legacy/` | [Early analyses](legacy/README.md), no longer used |

## Run it yourself

You need Python 3.12, and Node.js for the JavaScript tests. The history is large, so a shallow clone saves a long download.

```bash
git clone --depth 1 https://github.com/KonstantinosLaloudakis/euroleague-analytics.git
cd euroleague-analytics

python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS/Linux
pip install -r requirements.txt pytest

python -m http.server -d docs   # the website, at http://localhost:8000
python refresh_all.py           # download new games and rebuild everything
```

To run the tests:

```bash
python -m pytest tests/ -q
node --test tests/js/*.test.js
```

## Data and license

Games, box scores, play-by-play and shots come from the EuroLeague's API through [`euroleague_api`](https://pypi.org/project/euroleague-api/). Statistics of 1991-92 to 1999-2000 and of the SuproLeague: [FIBA](https://www.fiba.basketball/en/history/112-fiba-mens-european-club-competitions-tier-1). Transfers also use Wikipedia's transaction lists (CC BY-SA). The code is under the [MIT License](LICENSE).
