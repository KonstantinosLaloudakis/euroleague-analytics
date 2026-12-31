# Shareable Cards Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A "Download image" button on the 19 findings of the three story pages and on every career, each saving a 1200x1350 PNG that can stand alone.

**Architecture:** One new file, `docs/share-card.js`, draws on a canvas: the frame, text, rows, charts (through `Plotly.toImage`), the career. The story pages' core files say what goes on each card; titles and sentences come from the data files the pages already read. Two builders add a short note, `card`, where the page's note is too long.

**Tech Stack:** Vanilla JS (browser global + Node export, like `percentile-card.js`), Canvas 2D, Plotly 2.27 already on the pages, Python builders, pytest, `node --test`.

**Spec:** `superpowers/specs/2026-12-31-share-cards-design.md`, with samples in `superpowers/specs/2026-12-31-share-cards/`. A throwaway prototype that drew them: `.superpowers/sdd/cards/proto.js` (positions and sizes are a good start; its spacing is not final).

## Global Constraints

- The image is 1200x1350 px, margins 60 px, colours of `percentile-card.js` (`BG #0f1117`, `TEXT #f0f0f5`, `MUTED #9ca3af`, `BORDER #2d2e3a`), accent `#a855f7`, best season and awards `#f59e0b`. Titles Outfit, text Inter; fonts are loaded before drawing.
- No library, no data file and no service is added. Nothing is uploaded.
- Title and sentence of a finding are those of the page, word for word, from its data file.
- Button text: "Download image". On failure: "Couldn't create image" for 2 seconds. The page never breaks because of a card.
- Footer: "EuroLeague Analytics", `konstantinoslaloudakis.github.io/euroleague-analytics`, and the source line "Data: euroleague.net, 31 December 2026" or "Data: euroleague.net and FIBA, 31 December 2026"; the day is `updated` of `data/current/updated.json` in UTC. Unknown day: the line without the date.
- Notes on a card: at most two lines, 185 characters. No text runs over an edge or over other text.
- No photos of players. Clubs in Home Court's list stay in the file's order (by name), never by size.
- Spelling "EuroLeague". No season written into a Python script. Pages must work at 360 px; buttons are at least 44 px high.
- `home_court.json` and `aging.json` may change only by `card` in their parts (and by newer games, if the inputs are newer); `league_history.json` doesn't change.
- Order rows, season codes, and the current season come from the existing helpers (`constants.js`), not from new constants.

## Review Focus

- A player with one game, no awards and no blocks: a clean card, "1 season", five tiles, no empty heading.
- A second tap while the first image is still being made: one file, not two.
- Plotly blocked or slow: findings with charts have no button, findings with rows still do.
- A season that has just started: the outlined "so far" bar is never the gold one, also when it is the highest or the only one.
- `updated.json` missing or broken: the image is still made, without a date.

---

### Task 1: The drawing file, and logos on a light tile

**Files:**
- Create: `docs/share-card.js`, `tests/js/share-card.test.js`
- Modify: `docs/percentile-card.js` (logo, `loadLogo`, `download`), `docs/player.html`, `docs/compare.html` (load `share-card.js` before `percentile-card.js`), `docs/style.css` (`.share-btn`)
- Test: `tests/js/percentile-card.test.js`, `tests/test_percentile_pages.py`

**Interfaces:**
- Consumes: `constants.js` (`getTeamColor`, `teamOnColor`), `TeamLogos.has`.
- Produces: browser global `ShareCard`, also `module.exports`, with
  - `wrap(measure, text, width) -> string[]`; `measure(string) -> px`
  - `sourceText(fiba, updated) -> string`; `fiba` boolean, `updated` ISO string or null
  - `updatedDay() -> Promise<string|null>`; never rejects
  - `loadLogo(code) -> Promise<Image|null>`; `drawLogo(ctx, img, code, x, y, size)`: light tile (`#f0f0f5`, rounded) with the logo fitted inside; without `img` the coloured badge with the code
  - `drawFinding(canvas, card, { plotly, updated }) -> Promise`
  - `fileName(...parts) -> string`: lowercase ASCII, hyphens, `.png`
  - `download(canvas, name)`
  - `buttonHtml(id, title, hidden) -> string`
  - `wire(button, make, name)`: `make() -> Promise<canvas>`; one image at a time
- `card = { page, title, text, note, fiba, plots | groups }`
  - `plots: [{ label, spec(width, height) -> { data, layout } }]`, sizes in CSS pixels at half the image's (the chart is 1080 px wide in the image, so `width` is 540, `scale: 2`)
  - `groups: [{ label, rows: [{ label, sub, text, share | dot, from, to, zero }] }]`; `share` = a bar 0..1, `dot` = a dot with its range (0..1, as `HomeCourtCore` gives them); neither = text only; `gain` = a bar in the lighter purple `#c084fc`

- [ ] **Step 1: Write the failing tests** in `tests/js/share-card.test.js`, with a mock canvas that records `fillText(text, x, y)` and gives `measureText` a width of 0.5 x font size x length:

```js
test('wrap keeps every word and no line is wider than asked', () => {
  const m = s => s.length * 10, lines = S.wrap(m, 'Home teams have won 63% of their games', 120);
  assert.strictEqual(lines.join(' '), 'Home teams have won 63% of their games');
  assert.ok(lines.every(l => m(l) <= 120));
});
test('source line', () => {
  assert.strictEqual(S.sourceText(true, '2026-12-31T07:54:22Z'), 'Data: euroleague.net and FIBA, 31 December 2026');
  assert.strictEqual(S.sourceText(false, '2027-01-01T00:30:00Z'), 'Data: euroleague.net, 1 January 2027');
  assert.strictEqual(S.sourceText(false, null), 'Data: euroleague.net');
  assert.strictEqual(S.sourceText(false, 'soon'), 'Data: euroleague.net');
});
test('file name', () => assert.strictEqual(S.fileName('Mirotić', 'career'), 'mirotic-career.png'));
test('a finding says its page, title, sentence, note, source and address', async () => { /* every one is among the texts, wrapped lines joined */ });
test('more than 12 rows go in two columns, in the order given', async () => { /* 29 rows: x of row 16 > x of row 1; labels in order */ });
test('no text below the footer line or above y = 40, with 3 plots, 29 rows, 2 groups of 4', async () => {});
test('wire: two taps make one file; a failure shows the message, then the label again', async () => {});
test('updatedDay: null for a failed request and for a file without a date', async () => {});
```

  In `percentile-card.test.js`: the logo is drawn on a tile (a `fill` with `#f0f0f5` before `drawImage`); without a logo nothing is drawn, as today. In `test_percentile_pages.py`: `share-card.js` loads before `percentile-card.js` on both pages.
- [ ] **Step 2: Run** `node --test tests/js/share-card.test.js` and see them fail: the module doesn't exist.
- [ ] **Step 3: Write `docs/share-card.js`.** Vertical layout is worked out from the top down (page name, title, sentence) and from the bottom up (footer, source, note by its real number of lines); charts and rows share what is left, equally by group. The title shrinks from 64 px to at least 44 px before it wraps to a third line. Rows: at most 96 px high; two columns when a card has more than 12. A chart's background is `BG`.
- [ ] **Step 4: `percentile-card.js`** takes `loadLogo` and `download` from `ShareCard` (its own exports keep their names) and draws the logo with `drawLogo` when there is one.
- [ ] **Step 5: `.share-btn` in `style.css`:** the look of `.pct-download`, 44 px high, `:focus-visible` outline, `[hidden]` hides it.
- [ ] **Step 6: Run** both JS test files and `pytest tests/test_percentile_pages.py`: all pass. Open Careers and Compare, save a percentile image of a player of ASVEL and look at it: the logo can be read, nothing else moved.
- [ ] **Step 7: Commit** `feat: a shared file that draws images, and logos on a light tile`

### Task 2: The career card

**Files:**
- Modify: `docs/share-card.js`, `docs/player.js`, `docs/player.html` (only if styles are needed)
- Test: `tests/js/share-card.test.js`, `tests/test_player_page_cards.py`

**Interfaces:**
- Consumes: Task 1; `CareerData.player` (seasons newest first: `season`, `season_code`, `team_code`, `ppg`, `comp`), `Honours.player(code)`, `Honours.early(code)`, `seasonName`, `seasonCount`, `totalsNote`, `hasFibaSeason`, `hasSuproSeason`, `PlayerNames.full`, `PlayerNames.surname`, `CURRENT_SEASON_CODE`.
- Produces:
  - `careerModel(player, { name, honours, early, current }) -> { name, span, clubs, tiles, honours, bars, note, fiba }`
  - `drawCareer(canvas, model, { logo, updated }) -> Promise`

- [ ] **Step 1: Write the failing tests** for `careerModel`:

```js
// span: '13 seasons, 2000-01 to 2015-16'; one season: '1 season, 1998-99'
// clubs: codes in the order he joined them, each once; 'BAS;MIL' and 'BAS/MIL' are two clubs
// tiles: [['291','games'],['8.7','points'],['3.4','rebounds'],['4.4','assists'],['1.5','steals'],['0.4','blocks']]; an average that is null has no tile
// honours: [{ label: '6× Best Defender', seasons: '2004-05, 2005-06, …' }], [{ label: 'MVP', seasons: '2010-11' }]; 'one source' said as on the page
// bars: oldest first, { label: "'01", v: 2.2, now: false, best: false }; the current season: label 'so far', now true, best false
// best: the first highest finished season; no finished season: none
// two competitions in one season (player AEV): two bars, "'01" and "'01 S"
// note: totalsNote and Honours.early, joined by a space; '' without either
// fiba: true with a season of FIBA's or of the SuproLeague
```

  and for `drawCareer`: a name of 36 letters is at most 1080 px wide; 8 clubs and 6 awards stay above the chart; without awards no gap is left; the heading "Career averages a game" is above the tiles and touches nothing.
- [ ] **Step 2: Run** them and see them fail.
- [ ] **Step 3: Implement both,** headings "Career in the EuroLeague" (upper case) and "Points a game by season". Awards take 44 px a line and shrink to 34 px when there are more than six.
- [ ] **Step 4: The button** is the last thing in the hero (`id="hero-card-image"`), wired in `player.js`. A tap waits for `Honours.ready`; if the honours failed to load, the card is made without them. File name `{surname}-career.png`.
- [ ] **Step 5: Run** `node --test tests/js/share-card.test.js`, `pytest tests/test_player_page_cards.py`: pass. In the browser at 360 and 1280 px save and look at: `JKO`, `005791`, `ADI`, `TGB` (20 seasons), `005094` (8 clubs), `002100` (6 awards), `F104921` (longest name), `F5662` (only the 1990s), `AEV`, and one player with a single game.
- [ ] **Step 6: Commit** `feat: a career can be saved as an image`

### Task 3: The 19 findings

**Files:**
- Modify: `home_court.py`, `aging.py` (`_part`, the notes below), `docs/data/home_court.json`, `docs/data/aging.json` (rebuilt), `docs/home-court-core.js`, `docs/how-players-age-core.js`, `docs/how-the-game-changed-core.js`, the three pages' `.js` and `.html`
- Test: `tests/test_home_court.py`, `tests/test_aging.py`, `tests/test_league_history.py`, `tests/js/home-court-core.test.js`, `tests/js/how-players-age-core.test.js`, `tests/js/how-the-game-changed-core.test.js`, the three page tests

**Interfaces:**
- Consumes: Task 1.
- Produces: `_part(title, text, note=None, card=None)`: `card` is a key only when given. In each core file `cards(data) -> { key: card }`, in the shape of Task 1, without the parts that are missing.

- [ ] **Step 1: Write the failing Python tests:** every part of the three files has `card or note` of at most 185 characters (or none); and these texts, their figures from the payload:

| Part | `card` |
|---|---|
| peak | The falls look steeper than they are: players who have just had a good year are more likely to get another season. The band is the range that luck alone gives. |
| skills, eras | ± = the range that luck alone gives. The falls look steeper than they are: players who have just had a good year are more likely to get another season. |
| worth | The line through a dot shows how far luck could have moved the figure. Group stages and regular seasons only; the average since 2000-01 leaves out 2020-21. |
| sources, closed | ± = how far luck could have moved the figure. |
| crowds, title "Bigger crowds, no bigger edge" | Points a game against the usual crowd, allowing for the opponent. ± = luck. This is no proof that crowds change nothing: an effect of about a point could hide in the range. |
| crowds, otherwise | Points a game against the usual crowd, allowing for the opponent. ± = how far luck could have moved the figure. |
| abroad | The edge comes from the group-stage games (132 of the 137). For some of the older games we found no second source. |
| clubs | In alphabetical order. Points a game that home is worth more or less to a club than to the league. ± = how far luck could have moved the figure. |
| attendance | Crowds as reported by the clubs and the league; many before 2009 are estimates. Games with an unknown crowd are left out. |

  "about a point" and the second sentence of abroad follow the same conditions as in the note. The exact-dictionary tests of `skills` and `eras` get the new key.
- [ ] **Step 2: Run** `pytest tests/test_home_court.py tests/test_aging.py`: they fail. **Implement**, run again: pass.
- [ ] **Step 3: Rebuild** with `build_home_court.py` and `build_aging.py`; compare with the committed files: only `card` is new.
- [ ] **Step 4: Write the failing JS tests** for `cards(data)` on the real files: keys and kinds as below, title and text equal to the part's, `note` = `card` of the part, else its note.

| Page | Card | Content | `fiba` |
|---|---|---|---|
| How the Game Changed | threes, scoring, pace, shooting, line, assists, stars | the charts of `PARTS` through `chartSpec(data, c, { small: true, width, height })` | never |
| How Players Age | older, shares | the page's trend charts, every second tick as on the page | `isFiba(data.first)` |
| | peak | three curves through `curveSpec(…, { small: true })`, without the axis title; labels end in ", against age 27" | same |
| | skills | one group of bars | same |
| | eras | two groups: "Change in minutes a game", "Change in points per minute" | same |
| Home Court | worth, attendance | `edgeSpec`, `crowdSpec` at `width: 540` | `isFiba(data.first)` |
| | sources | "Points a game more than the visitors", "By quarter" (left out when there are none) | never |
| | closed | "Home wins", "Points a game" | never |
| | crowds | `groupRows` with their edge, not their wins; labels "Under 70% of the usual crowd" and so on | never |
| | abroad | one row a club in the order of its first season: name, `sub` = its cities, text "61 games, 33 won" | a row before 2000-01 |
| | clubs | `clubRows`, club names in full | `isFiba(data.first)` |

  How Players Age builds its list of charts in the page file (`chartsOf`); move it to the core file so that page and card use the same one. The figures since 2000-01 hold no SuproLeague games (`home_court.new_games`), so those cards are the league's alone.
- [ ] **Step 5: Implement `cards`,** then the buttons: at the end of each finding, `id="sc-{key}"`, `aria-label="Download image: {title}"`. A finding with charts shows its button when `drawCharts` has run; one with rows shows it at once. File name `home-court-{key}.png`, `how-players-age-{key}.png`, `how-the-game-changed-{key}.png`. The three HTML files load `share-card.js` after `team-logos.js`.
- [ ] **Step 6: Page tests:** without Plotly only rows' buttons are visible; with it all 7, 5 and 7; a missing part has no button.
- [ ] **Step 7: Run** the listed tests. In the browser at 360 and 1280 px save all 19 and look at each: no overlap, every label readable at a third of the size, the chart the same as on the page.
- [ ] **Step 8: Commit** `feat: every finding of the three story pages can be saved as an image`

### Task 4: About, notes, the season test and the final checks

**Files:**
- Modify: `docs/about.html` (a short text "Images to share" after "Percentile cards"), `superpowers/reference/frontend.md` (a line for `share-card.js`, how a new page adds a card), `superpowers/reference/teams.md` and `players.md` (`card` in `home_court.json`, `aging.json`), `superpowers/feature-ideas.md`, `superpowers/ui-ux-backlog.md` ("2026-12-31, built, not published"), `tests/test_build_aging.py`
- Test: `tests/test_about_share_cards.py`

- [ ] **Step 1: Failing test:** About names the three story pages and Careers, says the picture carries its source and the day of the data, and that nothing is uploaded.
- [ ] **Step 2: Write the texts.** Plain, short sentences.
- [ ] **Step 3: `tests/test_build_aging.py`,** the assertion on `committed['current']`: also allow the season before, until the file is rebuilt after a rollover (as `test_the_committed_file_is_that_of_the_data` of Home Court does).
- [ ] **Step 4: Run everything:** `python .superpowers/sdd/runtests.py`. All pass.
- [ ] **Step 5: Final look:** no console errors on the five pages, no sideways scroll at 360 px, keyboard: a button can be reached and pressed; with `updated.json` blocked the image has no date; with Plotly blocked rows still save.
- [ ] **Step 6: Commit** `docs: About and the notes explain the images`

Stop here. Merging into `main` and pushing need the owner's approval.
