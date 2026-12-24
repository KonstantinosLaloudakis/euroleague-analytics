# Awards and honours: design

Status: approved by the owner on 2026-12-24. Chosen by the owner: the topic, and option B (the official record leads, our
numbers stand beside it). Everything marked *(call)* was decided by the builder and can be changed.

## Why

The site aims to be the "Basketball Reference for EuroLeague", and it has no awards at all. A visitor should be able to
look up who won what, see a player's, coach's, club's or season's honours where they already are, and compare each vote
with the numbers without the site claiming the voters were wrong.

**Goals:** a complete, sourced record; honours on the pages that exist; each winner's rank that season and the top five.
**Not goals:** our own ballot or "snubs"; predicting this season's winners (the MVP Race does that); weekly, monthly, phase
and All-Decade awards.
**It fails if** a winner is wrong, if an unconfirmed winner looks confirmed, or if the numbers read as the "right" answer.

## Awards covered

MVP, Final Four MVP, All-EuroLeague First and Second Team, Best Defender, Rising Star, Top Scorer (Alphonso Ford Trophy),
Coach of the Year (Alexander Gomelsky). From 2004-05 *(call)*: most of them began then. Numbers from 2007-08, where our box
scores start; earlier winners are listed without them. 2019-20: "not awarded". Titles are added to player honours *(call)*:
a player is a champion when the champion was his last club that season and he played at least one game for it.

## Approaches considered

1. **Read the public lists live.** No typing, but an outside edit could change our record, and matching names could break.
2. **One reviewed list in the repo, read by a nightly build step (chosen).** Every winner has a source and changes only by a
   commit, like `club_history.py`. Cost: one update each May.
3. **Winners written into the page.** Quickest, but no other page could use them.

## The list and its sources

`awards_history.py`: per award and season the winner's name, our player or coach code (none for those who never appear in our
data), our club code, the source and whether it is confirmed.

- Start from Wikipedia's lists (checked 2026-12-24), then confirm each winner against the league announcement cited there,
  or another independent report. Fetch slowly; a site that refuses automated reading is left alone.
- A winner with only the Wikipedia source is marked on the page: "one source".
- Already tested: all player awards match a player code in every season from 2007-08 (2019-20 aside). By hand: T.J. Shorts
  2024-25, K. Lavrinovic 2010-11 (not his brother Darjus), and the codes of coaches Itoudis and Jasikevicius.
- The 2006-07 First Team has six players (a tie at point guard), so a team is not always five.

## Numbers beside each winner

| Award | Shown | Opens to |
|---|---|---|
| MVP, First and Second Team | average PIR and place | top five by PIR; top five by impact |
| Best Defender | defensive impact and place | top five by defensive impact |
| Rising Star | average PIR and place among eligible players (under 22 on 1 July before the season) | top five of those |
| Top Scorer | points a game and place | top five scorers |
| Final Four MVP | points and PIR a game in the Final Four | top five by PIR there |
| Coach of the Year | record, finish, and the club's rating place | top five clubs by rating |

- PIR and points use the regular season and Top 16, among players with half as many games as the most any club played in
  those phases *(call)*. For the Top Scorer, first check which games the trophy counts against our box scores; if our leader
  still differs, show the official winner and our number with a note.
- Impact is our single-season rating, which includes the playoffs: the page says so.
- A winner without enough games shows his number and no place. One plain sentence on the page: voters also weigh team
  success, defence and big moments, which PIR does not show.

## What the visitor sees

`awards.html`, in the History menu. Tabs by award; `?award=` makes each one linkable.

    Awards                                   [MVP] [Final Four MVP] [All-EuroLeague] [Best Defender] ...
    6 of 18 MVPs since 2007-08 also led the league in PIR.
    2025-26  (logo) Sasha Vezenkov      OLY   23.1 PIR   1st    > top five
    2008-09  (logo) Juan Carlos Navarro BAR   15.7 PIR   13th   > top five
    2004-05         Anthony Parker      Maccabi             before our data

A last tab, **Most honours** *(call)*, ranks players by number of honours, with a column per award and titles.

On existing pages:

- **Careers:** a line of honours under the name, e.g. "MVP 2011 · 3x Final Four MVP · Best Defender 2008, 2009"; awards from
  2004-05 count even when our stats start later.
- **Coaches:** Coach of the Year in the header card. **Clubs:** an honours card, and the winners on each team-season.
- **Seasons:** an awards card. **MVP Race:** a link to past winners.

A page without honours shows nothing extra, and every page works as before if the honours file fails to load. Phones: the
list folds to two lines a winner, with no sideways scroll.

## How it is built

- `awards.py` (rules), `build_awards.py` (Phase 2, after `build_seasons.py`), `docs/data/awards/index.json` (compact honours
  for the other pages) and `docs/data/awards/details.json` (numbers and top fives for the awards page).
- Files are rewritten only when their bytes change. A listed winner whose code has no games for that club and season stops the
  build (exit 1, nothing written). Trouble with the current season only warns and keeps the old files.
- The current season's awards appear once they are added to the list. A test fails when a completed season has none (2019-20
  aside), and the annual rollover steps in `CLAUDE.md` gain "add last season's awards".
- About gets an entry (sources, what the numbers count), and `feature-ideas.md` and `CLAUDE.md` are updated.

## Tests

List: known awards only, no duplicates, valid clubs, every code played (or coached) for that club that season, sources present.
Numbers: places, ties, minimum games, under-22 rule, Final Four only, champion rule. Build: unchanged files stay untouched and
failure rules hold. Page: JS unit tests of the text and rows, then a browser check of every changed page on phone and desktop.

## Left to the builder

File layout inside the JSON, card styling (reuse `club-ui.css`), exact wording, order of the tabs.
