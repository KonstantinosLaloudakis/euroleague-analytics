# Shareable cards

Status: approved by the owner on 2026-12-31, including the three choices. Published on 2026-12-31.

## Why
The owner posts the project on LinkedIn, and most visitors come from there. The site has findings worth posting, but the only
image it can save is the percentile card (Careers and Compare, since 2026-12-11). A screenshot of a page loses the source, is
cut unevenly and is hard to read on a phone.

## What visitors get
A "Download image" button, the words the percentile card already uses, in two places:

1. **Every finding of the three story pages, 19 in all:** How the Game Changed (7), How Players Age (5), Home Court (7).
2. **Every player's career,** at the top of the Careers page, 4,004 players.

One click saves a PNG of 1200x1350, the size of the percentile image. Phones and computers give the same picture.

Samples drawn from today's data, in `superpowers/specs/2026-12-31-share-cards/`: `finding-chart.png`,
`finding-three-charts.png`, `finding-list.png` (without its source line), `career.png`. The spacing is not final.

### A finding
From top to bottom: the page's name, the finding's title, its sentence, its chart or rows, a note, the footer. Title and
sentence are those of the page, word for word, from its data file, so a picture never says something the page doesn't.

| Page | Finding | Drawn |
|---|---|---|
| How the Game Changed | threes, scoring, pace, line, assists, stars | its chart |
| | shooting | its three charts, one above the other, a season at the same place in each; first and last value labelled, or none |
| How Players Age | older, shares | its two charts |
| | peak | its three curves |
| | skills, eras | its bars; eras in two groups |
| Home Court | worth, attendance | its chart by season |
| | sources, closed | its two groups of rows |
| | crowds | only the comparison that allows for the opponent |
| | abroad | one row a club: cities, games, won (the page has a row per club and season) |
| | clubs | all clubs, by name, in two columns, never a ranking |

### A career
- Name, number of seasons, first and last season, and the logos of the clubs in the order he joined them.
- Games, then the career averages of points, rebounds, assists, steals and blocks. Blocks are left out where they are not
  known (734 players of the 1990s).
- His awards and titles with their seasons, as on the page. Without any, the chart takes the room.
- Points a game by season, the best season in gold, when there are two finished seasons to compare. The season being played is
  an outline that says "so far" and is never the best one; open means `playing` in the season list, and when that list
  does not load no season is gold.
- Where blocks are known for only some of the seasons, the note says since when. A career spent only in the SuproLeague is
  headed "Career in the SuproLeague".
- With at most three bars the highest is at most 300 px and the room left is under the chart, so that a short career does not
  draw one giant bar.
- The page's notes on what is included: FIBA's seasons, the SuproLeague, awards known only since a certain season.

## Rules
- **A picture must stand alone.** It is seen without the page, so a warning that belongs to the finding goes with it: the falls
  with age look steeper than they are, luck ranges are explained, crowds of old seasons are estimates.
  Where a note is too long for two lines, or the picture needs words that the page says beside its chart (the period, what
  `±` means, the order), the finding has a short version, `card`, beside `note` in the data file. The builders write it, so
  its figures stay correct. Today: threes, peak, skills, eras, worth, sources, closed, crowds, abroad, clubs, attendance. Every picture of
  How the Game Changed also starts its note with the games counted (regular season and Top 16, without the SuproLeague). The closed
  picture's note starts with "The scale starts at 0." when the page says so.
- **Source and date on every picture:** "Data: euroleague.net" or "euroleague.net and FIBA" when any of its figures are FIBA's,
  then the day the data was last updated. The figures change every round; a posted picture doesn't. Without a known update day
  the date is left out.
- **Logos on a light tile,** as some are nearly black. A club without a logo gets its coloured badge. The percentile images have
  the same problem and get the same tile; nothing else about them changes.
- **No photos of players:** they come from another site and block the download (decided 2026-12-11).
- **Long content shrinks or wraps, never overflows:** the longest name, 20 seasons, 8 clubs and 6 kinds of award are the largest
  today.
- **When it fails:** a finding with a chart shows its button only once the charts are drawn, so not when Plotly is blocked. A
  failed picture says "Couldn't create image" on the button and in its `aria-label`, and the error is logged. The page itself is never affected.

## How it is made
A new file, `docs/share-card.js`, draws the frame (heading, text, footer), rows and the career on a canvas; charts come from the
page's own chart functions through `Plotly.toImage`, so the picture shows the same chart as the page. In the test a card took
about 0.1 seconds. No library and no data file is added. Charts use a standard font inside the picture, as web fonts are not
available there; everything else uses the site's fonts.

Looked at and left: a screenshot library (uneven on phones, tried on paper for the percentile card) and pictures drawn every
night by the pipeline (4,000 files to store and publish).

## Not included
- Lists, records and club pages. The same file can draw them later.
- A preview, a share menu or posting straight to LinkedIn. The picture is saved, then posted by hand.
- The picture LinkedIn shows for a pasted link. All pages share one today; one per story page would be a separate small job.

## Also in this work
`tests/test_build_aging.py` fails when a new season is set up until How Players Age is rebuilt. It gets the same allowance as
Home Court's test.

## Checks
- Node tests: what goes into each card (texts, notes, source, tiles, order of clubs, the open season), wrapping and shrinking.
- Python tests: every note fits two lines, as `card` or as it is; the short ones carry the same figures as the page.
- In the browser at 360 and 1280 px: all 19 findings and careers with the most seasons, clubs, awards and the longest name, one
  game, no awards, only the 1990s, the SuproLeague, and an active player. Every picture is looked at.
- Not possible here: a real iPhone. Safari may open the picture or put it in Files instead of Photos. The owner can try it after
  publishing.

## Choices for the owner
1. Findings and careers first, not lists and records.
2. Points a game as the career's chart. PIR is the page's own trend, but 843 players have none, and fewer readers know it.
3. One click saves the picture, without a preview.

About gets a short text on the images and `superpowers/reference/frontend.md` a section.
