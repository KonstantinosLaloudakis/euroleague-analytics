# Greatest teams: design (2026-12-23)

Status: ranking method B, the page and its parts, and merging when clean were approved by the owner on 2026-12-23 ("go with your picks and
merge when clean"). Items marked "my call" were filled in while writing.

## Why

The site aims to be "Basketball Reference for EuroLeague" and is shared on LinkedIn. Clubs and seasons have pages since 2026-12-23. This page
answers the question those pages lead to: which was the best team since 2007-08, and who would have won? It must be good to argue with, and
honest about what is measured and what is judgement.

## Goals

1. One ranked list of every finished team-season since 2007-08, each linking to its team-season page.
2. "Who wins?": any two team-seasons on a neutral court, with a link that can be shared.
3. "Greatest surprises": the champions with the lowest strength.
4. Nightly updates without manual work, also when a season ends and when the current season changes.

**Non-goals:** seasons before 2007-08; player-by-player comparison; simulated box scores or series; an all-time club ranking; hand-written text.

**Would make it a failure:** old seasons rank high only because their leagues had weak teams; a number here disagrees with the club or season
pages; the odds are presented as fact; the nightly refresh breaks.

## Method (agreed)

- **Rating**: `clubs.ratings`, exactly the one on the club and season pages (points a game against an average team of that season, for
  opponents and home court). Used unrounded. Annulled games and expelled clubs are out, as there.
- **Strength** = rating minus the mean rating of the season's seven best-rated OTHER teams. Why not the rating itself: the 24-team leagues
  before 2016-17 had many weak teams, which lifts the best ones. Of the top 30 by rating, 25 are from before 2016-17; by strength, 13.
- **Score** = strength + bonus: title 4, lost final 2, Final Four without a final (finish `ff`) 1, anything else 0. The bonuses are judgement
  and the page says so. "Strength only" orders by strength.
- **Order**: score, then strength, then the newer season. Unrounded values decide; shown with one decimal.
- **Who is in**: every team-season of a season that is over. A current season joins, all its teams at once, when it has a champion
  (`clubs.open_season`). 2019-20 is in without any bonus, marked "Season stopped". Expelled clubs are out.
- **Odds on a neutral court** = Phi((strength A - strength B) / sd). `sd` = the strength gap that makes one standard deviation of a game, computed
  by the builder over all completed seasons, one row per game: x = the strength gap from ratings that did not see that game (leave-one-out, closed
  form, the ridge of `clubs.ratings`), y = the margin without the home edge; k is fitted in y = k x, s is the root mean square of y - k x, and
  `sd` = s / k (December 2026: k 0.81, s 11.5, `sd` 14.2). Why: real margins are smaller than strength gaps (the first version, 11.6 from margins
  around rating gaps, was a few points too confident and had checked something other than what the page shows). Checked on 4,972 games with the
  home edge added, Phi((k x + home edge) / s): teams given 50-60 / 60-70 / 70-80 / 80-90 / 90+ percent (mean 55, 65, 75, 84, 93) won 54, 67, 75,
  87 and 96 percent. Between two seasons it assumes that the seven best opponents were equally good in both. Nobody can check that, so the page
  calls the result a fun estimate.
- A rating is uncertain by about 2 points a game (standard error), so neighbours in the list are practically level. The page says so.

First list, to check against: 1 BAR 2009 (20-2, title, 8.8 / 12.8), 2 MAD 2013 (8.7 / 10.7), 3 MAD 2014 (6.4 / 10.4), 4 CSK 2007 (6.2 / 10.2),
5 OLY 2025 (4.7 / 8.7), 6 CSK 2015 (4.1 / 8.1), 7 IST 2020 (3.8 / 7.8), 8 BAR 2008 (6.7 / 7.7), 9 CSK 2011 (5.6 / 7.6), 10 PAN 2010 (3.2 / 7.2);
PAN 2008 24th, OLY 2012 39th, OLY 2011 56th, IST 2019 23rd. (Computed from ratings rounded to two decimals; 389 finished team-seasons.)

## Approaches

- **A. A page of its own reading one ready-made file (chosen).** Python computes strength and score with the club pages' own functions, the
  browser filters, orders and works out the odds.
- B. A tab on the Clubs page: one page fewer, but a ranking people should share needs its own address, and Clubs is already the longest page.
- C. All in the browser from the 20 season files: no new builder, but 20 downloads and the rules written a second time in JavaScript.

## The page: `greatest-teams.html`

Menu: "Greatest Teams" under History, right after "Greatest Players". Built with `club-ui.js`/`club-ui.css`, so it looks like Clubs and Seasons.

1. **Header** and one short paragraph: what strength is, what the bonus is, that gaps under about 2 points mean little. Link to About.
2. **Controls**: "Strength + results | Strength only"; club (all clubs with a ranked season, by name); era (All seasons, 2007-08 to 2015-16,
   Since 2016-17). They live in the address (`by=strength`, `team=OLY`, `era=old|new`), so a filtered list can be shared.
3. **Number one card**: the first team of the current list, with a sentence built from its numbers, for example "Barcelona went 20-2 and won
   the title. They were 8.8 points a game better than the season's seven best other teams, the most since 2007-08." With a filter it is that
   club's or era's best, and says so.
4. **The list**: place, team and season (link), record, finish mark, strength, score. The place is always the all-time one, also under a
   filter. 25 rows, then "Show all N". On phones the finish goes under the name. In "Strength only" the score column goes away.
5. **Where this season's teams stand** (my call: a card, only while a season is open and teams have at least 5 games): the five strongest of the
   current season with the place each would have now by strength alone, "so far, before any bonus".
6. **Who wins?**: two pickers (club, then season); result as two percentages, a bar and one sentence with both strengths; the finished
   team-seasons plus the current season's teams with at least 5 games ("so far"). Address: `a=OLY-2011&b=PAN-2023`, also the default pair.
   Percentages are whole numbers, never 0 or 100, and always add up to 100. The same team-season twice gives a friendly line instead of odds.
7. **Greatest surprises**: the five champions with the lowest strength, weakest first: strength, rating place in its season, all-time place.
   Text: a low number is no criticism; they won it anyway.

Bad addresses (unknown club, season without that club, garbage) fall back to the default without an error.

**Where it is linked from** (my call): the menu, and one line on every team-season page of a ranked season: "Nth of N in Greatest Teams", opening
the list for that club. No line when the file cannot be loaded. The club pages order "best seasons" by finish first, this page by score; About says why.

**About**: a "Greatest Teams" section: strength, bonus, odds, uncertainty, 2019-20 and 2021-22, difference from the club pages' best seasons.

## Data: `docs/data/greatest_teams.json`

Written by `build_greatest_teams.py` (Phase 2, right after `build_seasons.py`; numbers in `greatest_teams.py`), from the same inputs and with the
same failure rules as `build_clubs.py`: trouble with the current season keeps the old file and exits 0; a completed season without box scores or
coach codes exits 1 with nothing written. Rewritten only when its bytes change.

`{seasons: [first, last ranked], bonus: {title, final, ff}, sd, teams: [...], now: null | {season, teams: [...]}}`. Team rows in score order:
`{t, s, w, l, f` (finish)`, r` (rating place in its season)`, n` (teams rated)`, st` (strength)`, sc` (score)`, a` (place by score)`, b` (place by
strength)`}`, `st` and `sc` with two decimals. `now.teams`, strongest first: `{t, s, w, l, r, n, st, b}`, `b` = the place it would take.
Expected size about 45 KB.

## Quality bar

Phones first (390px, no sideways page scroll, 44px controls), keyboard and screen reader usable, no text under 11px, "EuroLeague" spelling,
names only from `docs/constants.js`, every number computed. Tests in Python (rules, file, broken inputs) and Node (order, filters, address,
odds, sentences), and a check that ratings, records and finishes equal the club pages for every row.
