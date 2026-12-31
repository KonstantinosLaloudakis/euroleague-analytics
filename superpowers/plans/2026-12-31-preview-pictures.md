# Preview Pictures Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A link to one of the four story pages shows a picture of its own with that page's main figure, kept up to date by the nightly run.

**Architecture:** `make_previews.py` (Pillow) turns each story's JSON into a small description (a dict), draws it, and stores the description inside the PNG; it draws again only when the description changes. It takes over `make_og_image.py`. The pages' `<head>` names the pictures.

**Tech Stack:** Python, Pillow 11 (already in `requirements.txt`), pytest. No new dependency.

**Spec:** `superpowers/specs/2026-12-31-preview-pictures-design.md`

## Global Constraints

- Work on the local branch `feat/preview-pictures`. No merge, no push. Never stage `data/shot_data_2026_2026_fetched.json` or `data_cache/player_games_2026_fetched.json`.
- Pictures are 1200 x 630 PNG, below 300 KB. Fonts: Outfit and Inter from `fonts/`, with their licences beside them.
- Every figure, season and bar comes from the page's JSON, finished seasons only (`s != current`). Nothing is typed in: no year in the script (`tests/test_no_hardcoded_season.py`), use `season_config`.
- A picture never shows half a finding. When a story's JSON is missing or damaged, or its finding no longer holds, the old picture stays, a line that starts with `WARNING` says so, and the exit code is 0. The other pictures are still drawn.
- "EuroLeague" is spelled so in all text. No JSON file of the site changes.
- The look is that of the approved mock-ups: `.superpowers/sdd/previews/mock.py` and `sheet.png` (sizes, colours and positions may be copied; it is throwaway code, so write the script properly).

## Review Focus

1. A story's file is missing, cut off, or has a null where the figure should be: that picture stays byte for byte, the others are drawn (Task 1).
2. The PNG on disk is damaged or carries no description (an old `og-image.png`): it is drawn again, not a crash (Task 1).
3. Longer figures or lines than today's (`100% → 100%`): they shrink to fit and stay inside the margins (Task 1).
4. The best years move to the edge of the ages or next to each other: no label twice, none on top of another (Task 1).
5. A season in which home teams scored less than the visitors: the bar goes down from the zero line, not above it (Task 1).

---

### Task 1: The script, the pictures and the nightly run

**Files:**
- Create: `make_previews.py`, `fonts/Outfit.ttf`, `fonts/Outfit-OFL.txt`, `fonts/Inter.ttf`, `fonts/Inter-OFL.txt` (copy all four from `.superpowers/sdd/previews/fonts/`), `docs/previews/{how-the-game-changed,how-players-age,home-court,the-bonus}.png`, `tests/test_make_previews.py`
- Delete: `make_og_image.py`
- Modify: `docs/og-image.png` (drawn by the script), `refresh_all.py`, `.github/workflows/refresh_data.yml:92`, `tests/test_since_texts.py:73,173`, `tests/test_pipeline_order.py`

**Interfaces (Produces):**
- `W, H = 1200, 630`; `STYLE = 1` (part of every description; raise it when the drawing changes, so every picture is drawn again)
- `SUBTITLE: str` = `Every season since {season_label(FIRST_FIBA_SEASON)}  |  8,500+ games` (the season computed, the count typed), `TITLE`, `TOPICS` as in `make_og_image.py`
- `game_changed(d)`, `players_age(d)`, `home_court(d)`, `the_bonus(d)`: the page's parsed JSON -> description `dict`, or `None` when the finding does not hold
- `STORIES: dict[str, tuple[str, callable]]`: page name without `.html` -> (file under `docs/data/`, function)
- `site() -> dict`: the description of `og-image.png`
- `draw(spec: dict) -> PIL.Image.Image` (all five kinds)
- `drawn_from(path) -> dict | None`: the description inside a PNG; `None` for a missing or damaged file or one without it
- `main(docs=DOCS) -> int`: updates the five pictures under `docs`, returns 0

**Descriptions** (plain JSON types, so that what comes back from the PNG equals what went in):

| Page | `page` | `big` | `line` | Holds when |
|---|---|---|---|---|
| how-the-game-changed | How the Game Changed | `30% → 41%`: `sh3` of the first and last finished row, whole numbers | `Threes as a share of all shots, 2000-01 to 2025-26` | the last whole number is larger than the first |
| how-players-age | How Players Age | `24 to 29`: `best` | `Roughly a player’s best years. Line: minutes a game by age` | `best` is there |
| home-court | Home Court | `+4 points`: `spans.new.v`, whole number (`+1 point`) | `What playing at home is worth a game, since 2000-01` (`spans.new.from`) | `v - e > 0` and the whole number is at least 1 |
| the-bonus | The Bonus | `25% → 86%`: `fts` with `k` 4 and `k` 5, whole numbers | `Fouls that bring two free throws: 4th of the quarter, then 5th` | the fifth is at least 75 and at least twice the fourth (the page's own rule for its opening sentence, `team_fouls.findings`) |

Whole numbers round halves up (`int(x + 0.5)`), as on the pages. Charts: line of `sh3` with a dot at both ends and their seasons below; line of `curves.min.v` over `ages` with `best` shaded and the labels `age 20`, 24, 29, 36; bars of `rows[].v` from `spans.new.from` on, first and last season below (2000-01 has two rows, the EuroLeague and the SuproLeague, and gets two bars, as the page shows both); bars of all `fts` labelled `1st` … `6th`, `7th+`, purple from `k` 5, grey before. A null among a chart's values means the finding does not hold. Source: `Data: euroleague.net and FIBA` for how-players-age and home-court (the SuproLeague is FIBA's), `Data: euroleague.net` for the other two.

The site's picture: the same background, purple bar on top and fonts; `TITLE` in Outfit 800 as large as 1080 px allow, `SUBTITLE` in Inter at about 42 px, the purple-to-blue bar of today's picture, and `TOPICS` joined by ` · ` in one line as large as 1080 px allow.

- [ ] **Step 1: Write the failing tests** in `tests/test_make_previews.py`. Use the site's real JSON for the first three and small made-up dicts for the rest; pictures go to `tmp_path` (`main(docs=tmp_path)` with the needed JSON copied in).
  - `test_each_picture_shows_what_its_page_says`: for each story with a description from the current JSON, `drawn_from('docs/previews/{page}.png') == that description`; the same for `site()` and `docs/og-image.png`.
  - `test_pictures_have_the_size_that_sites_ask_for`: all five are 1200 x 630 and below 300,000 bytes.
  - `test_figures_come_from_finished_seasons`: changing the row of the current season (`sh3`, `v`) changes no description.
  - `test_the_figure_and_line_of_each_page`: made-up dicts give exactly `30% → 41%`, `24 to 29`, `+4 points`, `+1 point`, `25% → 86%` and the four lines above.
  - `test_no_picture_without_its_finding`: `None` for threes that fell or stayed, `best` null, home `v - e <= 0`, a fifth foul at 74 or below twice the fourth, and a null inside each chart's values.
  - `test_a_second_run_writes_nothing`: bytes and `st_mtime_ns` of all five unchanged after a second `main`.
  - `test_a_damaged_file_keeps_its_picture_and_only_its_own`: parametrized over a missing file, `{"rows": [`, `[]` and `{}` for one story whose figure had changed: its PNG stays byte for byte, the output has one line with `WARNING` and the page's name, the other three exist, `main` returns 0.
  - `test_a_damaged_or_foreign_png_is_drawn_again`: a text file, a cut-off PNG and a PNG without a description each get replaced.
  - `test_long_texts_stay_inside`: `draw` of a description with `big = '100% → 100%'` and a line of 90 characters has only the background colour left of x = 40 and right of x = 1160, below the top bar; the same for the five real descriptions.
  - `test_labels_never_repeat_or_overlap`: `players_age` with `best` `[20, 21]`, `[35, 36]` and `[27, 28]` draws, and the labels that are kept (a helper that returns them with their pixel ranges) are distinct and do not overlap; the labels of the best years win over their neighbours.
  - `test_a_negative_season_goes_down_from_zero`: bars `[4, -2, 3]`: the first and last end at the zero line, the second starts there and ends below it; equal values and a flat line do not divide by zero.
- [ ] **Step 2: Run them** (`.venv/Scripts/python.exe -m pytest tests/test_make_previews.py -q`). Expected: fail, no module `make_previews`.
- [ ] **Step 3: Write `make_previews.py`.** Draw at twice the size and scale down (LANCZOS). A label under an end bar that is wider than the bar lines up with the bar's outer edge instead of its middle (the flaw of the mock-up). The description goes into a PNG text chunk as JSON with ASCII escapes. Write to a temporary file beside the target and `os.replace` it. Missing fonts are a real error: let it raise.
- [ ] **Step 4: Copy the fonts, run `.venv/Scripts/python.exe make_previews.py`,** then run the tests. Expected: pass. Look at the five pictures at full size and scaled to 150 px wide (Read tool): nothing cut, nothing overlapping, the figure readable at 150 px.
- [ ] **Step 5: The nightly run.** Failing tests first, in `tests/test_pipeline_order.py`: `make_previews.py` comes after `build_league_history.py`, `build_aging.py`, `build_home_court.py` and `build_team_fouls.py`, and after `n_core = len(results)` (a picture that cannot be drawn must not hold back the data); the `git add docs/data/` line of the workflow and the `--commit` list both name `docs/previews` and `docs/og-image.png`. Then add `('Preview Pictures', 'make_previews.py')` at the end of `viz_scripts`, and both paths to both lists (the workflow line gets `docs/previews/`).
- [ ] **Step 6: Take over `make_og_image.py`.** Delete it; in `tests/test_since_texts.py` list `make_previews.py` in its place and compare the image's text through `make_previews.SUBTITLE` instead of the source text.
- [ ] **Step 7: Run all tests** (`.venv/Scripts/python.exe .superpowers/sdd/runtests.py`, about two minutes). Expected: pass.
- [ ] **Step 8: Commit** `feat: the four story pages get preview pictures of their own, drawn from their data`.

### Task 2: The pages name their pictures, and the notes

**Files:**
- Modify: all `docs/*.html` (head only), `tests/test_link_previews.py`, `superpowers/reference/frontend.md:22`, `superpowers/reference/season-rollover.md` (step 17, and the step that rebuilds The Bonus after the final), `superpowers/reference/sources.md:90`, `superpowers/feature-ideas.md`, `superpowers/ui-ux-backlog.md`

**Interfaces (Consumes):** `make_previews.STORIES` (page names), `docs/previews/{page}.png`, `docs/og-image.png`.

- [ ] **Step 1: Failing tests** in `tests/test_link_previews.py`: every page has exactly one `og:image:width`, `og:image:height` and `og:image:alt`; width and height equal those of the PNG the page names; the alt text is not empty and has no digit (figures change, the tag does not); the four pages of `STORIES` name `previews/{page}.png`, every other page `og-image.png`; no file in `docs/previews/` is without a page.
- [ ] **Step 2: Run them.** Expected: fail on the missing tags.
- [ ] **Step 3: Write the tags,** with a throwaway script, directly below each page's `og:image` line, in the same indentation, keeping each file's line endings. Alt texts:
  - how-the-game-changed: `How the Game Changed: threes as a share of all shots, by season`
  - how-players-age: `How Players Age: a player's best years, and minutes a game by age`
  - home-court: `Home Court: what playing at home is worth a game, by season`
  - the-bonus: `The Bonus: the share of fouls that bring two free throws, by the team's foul number in the quarter`
  - every other page: `EuroLeague Analytics: player impact, win probability, shot quality, title odds and the MVP race`
- [ ] **Step 4: Run them.** Expected: pass. `git diff --stat docs/*.html`: three added lines a page, plus one changed line on the four story pages.
- [ ] **Step 5: The notes.** `frontend.md`: replace the sentence on `make_og_image.py` by what `make_previews.py` draws, when a picture is drawn again, when the old one stays, `STYLE`, and what a new story page needs (a function and an entry in `STORIES`, its three tags, its own picture). `season-rollover.md` step 17: the game count is now in `make_previews.py`; after The Bonus is rebuilt by hand, run `make_previews.py`. `sources.md:90`: the new name. `feature-ideas.md` and `ui-ux-backlog.md`: an entry in their list of finished work, "built 2026-12-31 on `feat/preview-pictures`, not published". Older plans and specs keep the old name.
- [ ] **Step 6: Run all tests, commit** `feat: every page names its preview picture, its size and what it shows`.
