# Fouls Drawn

Status: approved by the owner on 2026-12-31, with the three recommended choices. Built on the branch, not published.

## Why
Some players live at the free throw line and get opponents into foul trouble. The box score counts fouls drawn, but the site shows them nowhere. "Who draws the most fouls?" has no answer here.

**Success:** a visitor finds the season's and the all-time leaders in seconds, and sees which of them draw more fouls than their role explains.

**Not goals:** saying why a player draws fouls, calling it flopping or cleverness, judging referees, changing any rating or forecast. Teams and the fifth foul belong to The Bonus (`2026-12-31-the-bonus-design.md`).

## Approaches
1. **A page of its own in the Players menu** (recommended): one table with a season menu, and three short findings above it. There is room for the role comparison and the kinds of foul, and it is easy to find and share.
2. A "Fouls drawn" list on Records. Quickest, but it gives only totals: no role, no kinds, no luck range.
3. A row on the percentile card. Useful for one player, but it does not answer "who". It can come later.

## What the tests found
Finished seasons unless noted. "Listed" = the minimum under Definitions. Scripts: `.superpowers/sdd/fouls/` (main folder, not in git).

**It is a lasting trait.** The correlation from one season to the next is 0.74 (2,115 pairs since 2000-01). For players of 400 or more minutes since 2007-08:

| | Season to season |
|---|---|
| Assists | 0.90 |
| **Fouls drawn** | **0.76** (new club: 0.66) |
| Points | 0.74 |
| Fouls drawn beyond the role | 0.68 |
| Three-point percentage | 0.31 |

The five highest of each season were 4.4 fouls per 40 minutes above the league. The 80 of them listed again the next season were still 3.2 above, and every one was above the league.

**Role explains about four tenths of it.** Role = two-point shots, threes, assists, turnovers and offensive rebounds per 40 minutes. Shots inside the arc and turnovers carry nearly all of it.

**Three kinds** (since 2007-08): nearly half bring the player free throws, about 7% are offensive fouls by the opponent, the rest bring neither. Offensive fouls drawn are the least steady kind (0.56).

**Examples**

| Per 40 minutes | Fouls drawn | Expected from role | Difference |
|---|---|---|---|
| League, 2025-26 | 4.1 | | |
| Nadir Hifi, this season | 11.8 | 7.4 | +4.4 |
| Theo Maledon, this season | 10.1 | 7.2 | +2.9 |
| TJ Shorts, this season | 9.9 | 7.4 | +2.6 |
| Mathias Lessort, this season | 8.5 | 4.8 | +3.6 |
| Thomas Heurtel, 2025-26 | 3.7 | 6.7 | −3.0 |

Careers since 2000-01, this season included (417 of 2,000 or more minutes): Sofoklis Schortsanitis 10.2, Hifi 8.8, Nikola Pekovic 8.4, Shorts 8.4, Maledon 8.2, Felipe Reyes 8.2. Most in total: Mike James 1,598, Nando De Colo 1,589, Vassilis Spanoulis 1,583.

## The page
`docs/fouls-drawn.html`, "Fouls Drawn", Players menu. Menu text: "Who gets fouled most, and how".

1. **Three findings on top,** one sentence each: it lasts from season to season; role explains only part of it; what the fouls lead to. No charts: the table is the page.
2. **Season menu:** this season first, back to 2000-01, and "Careers". In the address: `?season=2015`, `?season=career`.
3. **Table:** player, club, fouls drawn, **per 40 minutes** with its luck range below, expected from role, difference. Then the three kinds per 40 minutes (as built, the first kind's column is "Led to free throws"). Every number sorts; it opens sorted by per 40 minutes.
4. **Phone:** player, per 40 minutes and difference; the rest under "More columns", as elsewhere.
5. **Search box** for a name. A player below the minimum gets a line that says so.
6. **Note below:** the minimum, what "expected from role" means, and "This says how often he is fouled, not why. His style, his strength and how referees see him all play a part, and the numbers cannot separate them."

Names link to player pages, clubs to club pages. As built: in Careers the club logos are pictures, not links, since a career's clubs belong to no one season. The player page and The Bonus link here, and this page links to The Bonus.

**No "Beyond chance" mark.** About half of a season's players and 305 of the 417 careers would get it, because the differences are real. A mark that most players carry tells nobody anything. The luck range stays.

**Wording limits**
- "Draws fouls" or "is fouled". Never "flops", "earns", "sells", "protected" or "gets the calls".
- "Expected from role" is an average of similar box scores, not what he deserves. Never "should".

## Definitions
- **Fouls drawn:** `fd` in the box score (`player_games`), all phases. **Per 40 minutes:** fouls drawn / minutes x 40.
- **Minimum:** a season, 10 minutes for each game of the club that played most (440 in 2025-26, 250 in 2007-08, 200 today): 133 to 231 players a season. A career, 2,000 minutes.
- **Expected from role:** a linear fit on all listed finished seasons. Each input is per 40 minutes less the league's average that season. One fit for all seasons, stored in the index and refitted by `--all` only. A career's figure is the average of his listed seasons, weighted by minutes.
- **Luck range:** 95%, from how much his fouls drawn vary from game to game around his own rate.
- **Kinds,** from the play-by-play since 2007-08:
  - *Offensive foul drawn:* each offensive foul (`OF`) is matched to one foul drawn (`RV`) by the other team at the same clock time, at most four rows away. This finds 95% to 100% of them in each season.
  - *Free throws:* the player himself shoots next. Matched by the order of plays, one foul for each trip to the line, not by clock: the feed stamps whole minutes before 2011-12 and is some seconds off in later seasons (settled while planning).
  - *Neither:* the rest.

## Limits, said on the page or in About
- Fouls drawn begin in 2000-01. The 1990s and the SuproLeague have none; those games are left out of careers, minutes included.
- In 2000-01 and 2001-02 about one drawn foul in twenty is missing, so totals are slightly low. Rates are compared with the same season's league.
- A foul on a missed shot removes the attempt from the box score. A player fouled often therefore shows fewer shots, and his expected figure is a little low.
- Offensive fouls went from about 4% to 6% of all fouls drawn before 2016-17 to 7% to 10% since. A career's kinds depend on when he played.

## Data and pipeline
- `fouls_drawn.py` (rules, no files) and `build_fouls_drawn.py`. Default: the current season, careers and the index; `--all`: every season and the fit.
- `docs/data/fouls_drawn/{S}.json`, `career.json`, `index.json` (seasons, the fit, the figures of the findings).
- One step in `refresh_all.py`, after the box scores and play-by-play. Missing or damaged current data keeps the old files and says so; the rest of the update goes on. Play-by-play missing for a game: totals stay, and that player's kinds are not shown.
- Finding texts come from the figures; a sentence they no longer support is not written.
- Before the first qualifiers of a season, the page opens on the last one.

## Checks
- Fouls drawn in the box score and in the play-by-play agree for every season (206,402 against 206,313 today). A season more than 1% apart stops `--all`.
- The kinds add up to the total for every player; no kind is negative.
- Offensive fouls drawn never exceed offensive fouls. My first test broke this rule by 10% since 2017-18, which is why it is here.
- A separate count reproduces the examples above.
- Tests for: a player with two clubs, a game without play-by-play, a season without qualifiers, a missing data file.
- 1280 and 360 px, keyboard, no sideways scroll.
- About gets a section with method and limits, tied to the data by a test. Notes: `players.md`, `frontend.md`, `season-rollover.md`, `feature-ideas.md`, `ui-ux-backlog.md`.

## Order of work
The Bonus is approved and changes the same shared files (`refresh_all.py`, `nav.js`, `about.html`). This page is merged after it.

## Choices for the owner
1. **A page of its own** (recommended), or a list on Records.
2. **Show "Expected from role"** (recommended), or only the counts. It separates the scorer who is fouled because he attacks from the one who is fouled more than that. It needs one sentence of explanation.
3. **Start in 2000-01** (recommended), with the kinds from 2007-08, or start everything in 2007-08. The longer list brings in Pekovic and the early years of Reyes and Spanoulis.

## Left for later
A row on the percentile card, foul trouble caused to opponents, and players who draw the fifth team foul.
