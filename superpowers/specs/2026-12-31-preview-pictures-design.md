# Preview pictures for the story pages: design

Status: approved by the owner on 2026-12-31; built and published the same day. After the final review two lines changed (what the age line shows, whose fouls).

## Why

Every page of the site names the same preview picture, so a shared link to The Bonus looks like a link to any other page. The owner shares the site on LinkedIn.

What the check found: LinkedIn shows links in ordinary (unpaid) posts with a small thumbnail beside the title; only paid posts get the large picture. The current picture cannot be read at that size. Other apps may show the picture larger. So a picture has to work at both sizes.

## What it does

Each of the four story pages gets a picture of its own (1200 x 630): the page's name, one very large figure, one line that says what it is, a simple chart without a grid, the site's name and the source.

| Page | Figure | Line | Chart |
|---|---|---|---|
| How the Game Changed | 30% → 41% | Threes as a share of all shots, 2000-01 to 2025-26 | line by season (`sh3`) |
| How Players Age | 24 to 29 | Roughly a player's best years. Line: how minutes change with age | line by age (`curves.min`), the best years shaded |
| Home Court | +4 points | What playing at home is worth a game, since 2000-01 | bars by season (`v`), from 0, one a season (without the SuproLeague) |
| The Bonus | 25% → 86% | Team fouls that bring two free throws: 4th of the quarter, then 5th | bars by foul number (`fts`), from 0, the fifth and later in purple |

- Every figure, season and bar comes from the page's own JSON, finished seasons only. Nothing is typed in.
- The site's picture (`og-image.png`, the other pages and the README) is drawn again in the same style and the site's fonts, with the same facts in larger type.
- The four pages name their picture, its size and a text for screen readers (`og:image`, `og:image:width`, `og:image:height`, `og:image:alt`); the other pages get the size and text of the site's picture.

## How

One script, `make_previews.py`, with Pillow (already installed in the nightly run). It takes over `make_og_image.py`.

- Fonts: Outfit and Inter, the site's own, under the SIL Open Font License, kept in `fonts/` with their licences (about 1 MB; not published on the site).
- Pictures: `docs/previews/{page}.png`, about 100 KB each.
- A step of `refresh_all.py` after the four story builders. Each picture holds, as text inside the PNG, what it was drawn from; it is drawn again only when that changes, in practice once a season. `docs/previews/` joins the files the nightly run commits.
- Without a story's JSON or a figure in it, the old picture stays, with a message and exit code 0. A picture never shows half a finding.
- The conclusion can change with a season (the page's own title does). If the page no longer has the finding behind a picture's line, the old rule applies: the picture stays and the log says so.

## Approaches considered

1. **Python with Pillow, in the pipeline (chosen).** Keeps itself up to date, no new dependency. Repeats a little drawing code that the site has in JavaScript.
2. **The site's own card code, run in a browser.** Exactly the look of the saved cards, but it needs a browser in the nightly run, or someone who remembers to run it.
3. **Reuse the saved cards.** They are portrait and full of text; cut to a wide thumbnail nothing can be read.

## Limits

- A post that is already shared keeps its old picture until LinkedIn reads the page again. LinkedIn's Post Inspector asks it to.
- In a LinkedIn post the picture stays small whatever we draw. For a large picture, post a saved card ("Download image") and put the link in the text or the first comment.
- Player, club and season pages share one HTML file each, so a link to one player cannot have a picture of its own without a page per player. Not part of this.

## Tests

- Each of the four pages names its own picture; every picture exists, is 1200 x 630 and below 300 KB.
- The text inside each picture equals what the current JSON gives, so a stale picture fails.
- The line fits on one line and the figure inside the margins, also with the longest season names.
- A second run writes nothing; missing or damaged JSON leaves the old picture.
- By eye: each picture at full size and at 150 px wide.

## Notes to update

`about.html` needs nothing (no figure or method is new). `frontend.md`, `season-rollover.md` (step 17 names `make_og_image.py`), `tests/test_since_texts.py`, `feature-ideas.md`, `ui-ux-backlog.md`.

## Added: Fouls Drawn (2026-12-31)

The owner asked for the same picture for Fouls Drawn, which was published after the four. The page's question is who is fouled most, so the picture names a player.

| Figure | Line | Chart |
|---|---|---|
| 10.2 fouls | Drawn per 40 minutes by Schortsanitis, the most in any career | bars: the five highest careers by surname, then the average in grey, from 0 |

- Beside the source: "Careers of 2,000+ minutes, 2000-01 to 2025-26". Finished seasons only, as in the other pictures. The page's own career list includes this season, so active players can stand higher there: today Hifi is 2nd, Shorts 4th and Maledon 5th, each past the minimum of 2,000 minutes only this season. The period says why.
- The figures are a new entry `most` in `docs/data/fouls_drawn/index.json`, worked out from the season files at every run. No other file of the page changes.
- The finding holds when five careers are listed, the first is ahead of the second as shown (one decimal) and above the average. Otherwise the old picture stays.
