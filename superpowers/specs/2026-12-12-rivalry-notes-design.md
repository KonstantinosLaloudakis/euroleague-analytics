# Rivalry Notes on Head-to-Head: design

Date: 2026-12-12. Owner's picks: shareable facts (not a preview, not a history table); a copy button per fact
that carries a link back; the pipeline writes the facts (approach 1).

## Why

After the Dec 11, 2026 derby (PAN 83-76 OLY) a quick look at the box-score data turned up facts worth posting:
PAN's win snapped an 11-game Euroleague losing streak vs OLY, Moustapha Fall is 9-0 in the matchup with both
clubs, PAN's 40 three-point attempts were a matchup record. The owner shares the site on LinkedIn; facts like
these are what people repost. The site's identity is "Basketball Reference for Euroleague", and today the
Head-to-Head page (`docs/h2h.html`) knows only the current season: its "Matchup History" card reads
`oracle_backtest_predictions.json`, so for PAN–OLY it shows one game. Rivalry Notes add the all-time view, written
as facts a visitor can copy and post, each carrying a link back to the matchup.

## Goals

- A **"Rivalry Notes"** card on `h2h.html` for the two selected teams: a one-line summary plus 0–8 ranked facts.
- **Scope of every fact:** Euroleague games between the two clubs since 2007-08, all phases (regular season,
  Top 16, playoffs, Final Four), as found in `data_cache/player_games_{S}.csv`. Greek league and pre-2007 games
  are out of scope and every fact says "since 2007-08" or sits under a summary that does.
- **Every sentence stands alone.** Copied out of the page it must still make sense and be true: it names both
  clubs (or the player and the opponent) and the scope. Example:
  "Moustapha Fall is 9-0 in Euroleague games between Olympiacos and Panathinaikos since 2007-08 (8-0 with OLY,
  1-0 with PAN)."
- **Copy button per fact.** Copies `<sentence> <link>` where link is the canonical URL of this matchup:
  `location.origin + location.pathname + '?a=X&b=Y'` (the same `a`/`b` the page already reads; X/Y as selected).
  Button shows "Copied" for ~2 s. If `navigator.clipboard` fails, fall back to `prompt()` with the text, as
  `docs/playoffs.js` (around line 1123) already does.
- **Fresh facts lead.** When the pair's most recent meeting was in the current season's latest round, facts about
  that game rank first (this week, the streak-snap and the 40 threes lead the PAN–OLY notes).
- Works at 390px wide without sideways scroll.

## Non-goals

- An all-time game-by-game history table (possible later; the existing "Matchup History" card stays as is).
- Image cards for sharing (possible later, on top of the same facts).
- Pairs involving former teams (the H2H dropdown lists only current teams).
- Greek league games, pre-2007-08 games.
- Changing the existing H2H cards.

## Anti-goals

- **A false or misleading fact.** A copied sentence that overstates its scope ("never lost to OLY" when the data
  starts in 2007) is worse than no fact. Scope words are mandatory in every template.
- **Filler.** A pair with two meetings gets two or three short facts, not eight weak ones. No fact is better than
  a trivial one ("Team A has scored points against Team B").
- **Stale freshness.** "Last week's win snapped…" wording must not survive into later rounds. Templates use
  absolute dates ("PAN's 83-76 win on Dec 11, 2026 snapped…"), never "yesterday" or "last week".
- **Hand-formatted names.** Player names go through `docs/names.js` and links through `docs/player-links.js`;
  team names come from `TEAM_NAMES` in `docs/constants.js` (project rule in CLAUDE.md).

## Constraints

- Static site, no build step. Data is precomputed by the pipeline.
- New rules module **`rivalry_notes.py`** plus pipeline script **`build_rivalry_notes.py`**, mirroring
  `round_hooks.py` / `build_round_hooks.py`: read every `player_games_{S}.csv` (glob `CSV_GLOB` from
  `build_player_pages.py`, `dtype=player_games.DTYPES`), write with `_write_if_changed` and a sorted,
  compact JSON dump so unchanged data produces no diff.
- Add `('Build Rivalry Notes', 'build_rivalry_notes.py')` to `refresh_all.py`'s Phase 3 list right after
  `Build Round Hooks`. CI already stages `docs/data/current/*.json`.
- No hardcoded season years (`tests/test_no_hardcoded_season.py`); use `season_config` (`CURRENT_SEASON`,
  `season_label`).
- Player ids via `player_games.normalize_player_id`. Old seasons have alphabetic ids (e.g. `AMM`); keep them as
  they are. `PlayerLinks.link` links only when a career page exists.
- Team codes are taken as they appear in the CSVs and treated as one club across seasons.

## Approaches considered

1. **Pipeline writes the facts (picked).** Python computes and ranks facts for every pair of current teams into
   one JSON file; the page only renders it and adds copy buttons. Follows the round-hooks pattern, testable in
   pytest, light page. Wording changes need a pipeline run; only current-team pairs are covered (matches the
   dropdown).
2. **Browser computes the facts.** The page loads the Game Finder's per-season files (`docs/data/finder/*.json`,
   11 MB in total) and computes facts on the fly. Covers any pair, but 11 MB to show eight sentences, and the
   fact logic moves to JavaScript, away from the rest of the stats. Rejected.
3. **Hybrid** (Python numbers, JS sentences). Two places to keep in sync, no gain over 1. Rejected.

Note on 1: the sentence wording lives in Python. Player and team names are placeholders in the text, filled in by
the page through `PlayerNames` / `TEAM_NAMES`, because of the project's naming rule. That is name rendering, not
the hybrid.

## Output: `docs/data/current/rivalry_notes.json`

```json
{
  "season": 2026,
  "since": "2007-08",
  "players": {"008811": "FALL, MOUSTAPHA", "...": "..."},
  "pairs": {
    "OLY-PAN": {
      "meetings": 25,
      "wins": {"OLY": 18, "PAN": 7},
      "last": {"date": "2026-12-11", "season": 2026, "round": 16, "phase": "RS",
               "home": "PAN", "away": "OLY", "home_pts": 83, "away_pts": 76},
      "facts": [
        {"type": "streak_snapped", "fresh": true,
         "text": "{t:PAN}'s 83-76 win on Dec 11, 2026 snapped an 11-game Euroleague losing streak against {t:OLY} (since Feb 5, 2021)."}
      ]
    }
  }
}
```

- Pair key: the two codes sorted alphabetically, joined by `-`. All 190 pairs of current-season teams are present;
  a pair with no meetings has `meetings: 0`, `last: null`, `facts: []`.
- Tokens: `{t:CODE}` is a team, `{p:ID}` a player (raw name in `players`). Nothing else is templated; numbers,
  dates ("Dec 11, 2026") and season labels ("2024-25") are written out in Python.
- `facts` is already ranked and capped; the page shows them in order.

## The page

Card placement: directly under the VS header, above "Statistical Comparison" (it is the most shareable content).

```
RIVALRY NOTES
Olympiacos lead 18-7 · 25 Euroleague meetings since 2007-08
• Panathinaikos's 83-76 win on Dec 11, 2026 snapped an 11-game ...     [Copy]
• Panathinaikos's 40 three-point attempts on Dec 11, 2026 were ...      [Copy]
• Moustapha Fall is 9-0 in Euroleague games between ...                 [Copy]
```

- Summary line: leader and record (or "Series tied 3-3"), meeting count, "since 2007-08". 0 meetings:
  "No Euroleague meetings since 2007-08." and no facts.
- In the displayed text, `{p:ID}` becomes `PlayerLinks.link` around `PlayerNames.full(raw)` and `{t:CODE}` becomes
  `TEAM_NAMES[CODE]`. In the copied text both become plain text (full name, full team name).
- The token-filling function is a small pure function with a unit test in `tests/js/` (display and copy modes,
  unknown id falls back to the raw name, unknown team falls back to the code).
- If `rivalry_notes.json` fails to load, the card is hidden; the rest of the page works as today.

## Fact catalog

All counts are over the pair's meetings (scope above). A player's record in the matchup counts the games he played
(a row in the box score) for either club. "Active" = the player has a row in the current season.

| Type | When it qualifies | Example wording (tokens shown filled) |
|---|---|---|
| `series` | always when meetings ≥ 1 (copyable version of the summary) | Olympiacos lead the Euroleague series with Panathinaikos 18-7 since 2007-08. |
| `streak_active` | a club has won the last ≥ 3 meetings | Olympiacos have won 5 straight Euroleague games against Panathinaikos. |
| `streak_snapped` | the last meeting ended the other club's run of ≥ 4 | (example in Output above) |
| `home_streak` | a club has lost ≥ 3 straight home meetings (active), or its home win in the last meeting ended a run of ≥ 4 | Panathinaikos's win was their first home Euroleague win over Olympiacos since Dec 6, 2019. |
| `margin_record` | largest winning margin in the matchup (one fact) | Olympiacos's 101-73 win on Mar 17, 2022 is the widest margin in a Euroleague game between the clubs since 2007-08. |
| `team_record` | the last meeting set the matchup high for a team in points, 3PM or 3PA; otherwise only the all-time points high, ranked low | Panathinaikos's 40 three-point attempts on Dec 11, 2026 were the most by either club in a Euroleague meeting since 2007-08. |
| `big_games` | the clubs met in the playoffs or Final Four | Olympiacos and Panathinaikos have met twice at the Final Four: 2009 semifinal (PAN 84-82) and 2025 third-place game (OLY 97-93). |
| `player_perfect` | ≥ 5 games, all wins or all losses | (Fall example in Goals) |
| `player_first_win` | in the last meeting, a player won for the first time after ≥ 4 losses | Kendrick Nunn won his first Euroleague game against Olympiacos on Dec 11, 2026, after six losses. |
| `player_high` | the top single-game points in the matchup | Tyrese Rice's 41 points on Dec 6, 2019 are the most in a Euroleague game between Panathinaikos and Olympiacos since 2007-08. |
| `player_leader` | the matchup's career points leader; and, in the last meeting, a player passing someone in the top 5 | Kostas Sloukas passed Georgios Printezis for 2nd in points in Euroleague games between the clubs since 2007-08 (143). |
| `player_games` | most games played in the matchup, if ≥ 10 | Kostas Papanikolaou has played 20 Euroleague games between Olympiacos and Panathinaikos, the most since 2007-08. |
| `both_sides` | players with games for both clubs in the matchup (prefer active; list up to 3) | Kostas Sloukas, Moustapha Fall and Ioannis Papapetrou have all played this matchup for both clubs. |
| `player_breakout` | in the last meeting, a player with ≥ 3 earlier meetings scored his matchup high, ≥ 15 points | Evan Fournier's 21 points on Dec 11, 2026 were more than his previous four meetings combined. |

The builder may tighten thresholds after looking at real output for all 190 pairs, and may drop a type that
produces mostly weak facts; adding new types is a later change.

## Ranking

- A fact is **fresh** when it is about the pair's last meeting and that meeting is in the current season's latest
  round (`round_hooks.latest_round` / `round_games`). Fresh facts come first.
- Then by a fixed type priority, roughly: streak_snapped, player_perfect, streak_active, home_streak, team_record
  (fresh), big_games, player_first_win, player_leader (pass), player_high, margin_record, player_games,
  both_sides, player_breakout, series, team_record (all-time). Active players rank above inactive ones within a type.
- Cap: 8 facts per pair; at most 2 facts per player-based type; at most 2 facts mentioning the same player.
- Ties break on recency of the game the fact is about, then on text, so output is deterministic.

## Tests

- pytest for `rivalry_notes.py` on small synthetic frames: each fact type's qualify / not-qualify boundary,
  freshness, ranking and caps, pair with 0 / 1 / 2 meetings, scope words present in every template
  (assert "since 2007-08" or both team tokens in each text, as the template requires).
- One test that runs the builder end to end on a tiny CSV set and checks the JSON shape and that a second run
  writes nothing.
- `tests/js/` unit test for token filling (see The page).
- Existing suites still pass: `pytest tests/ -q`, `node --test tests/js/*.test.js` (incl. `test_nav_pages.py`,
  `test_no_hardcoded_season.py`).

## Also update

- `docs/about.html`, Head-to-Head entry (around line 365): mention the Rivalry Notes and copy buttons.
- `superpowers/ui-ux-backlog.md`: add a done entry when it ships.
- CLAUDE.md "Key Data Files": add `docs/data/current/rivalry_notes.json` and what writes it.

## Calls made after review (designer's, not the owner's)

- **Play-in games** (phase `PI`, from 2023-24) count as meetings but are not "big games"; if mentioned, they are
  called play-in, never playoffs.
- **Final Four games** carry a nominal home flag; they are left out of `home_streak`.
- **Streaks that reach back to the first meeting in the data** are worded with the scope ("every Euroleague meeting
  since 2007-08"), never "never lost".
- **"First win"** is always scoped to games between the two clubs ("his first Euroleague win against Olympiacos"),
  as the data cannot see other competitions.
- **Fresh** applies only to facts that cite the last meeting's date; an all-time record that merely includes that
  game is not fresh.
- **Team list before round 1** of a new season: take the current teams from `schedule_{S}.json` when the season's
  CSV has no rows yet.
- Team codes were checked: all 20 current codes mean the same club in every season they appear.

## Left to the builder

- Exact wording of each template (within the rules above) and exact type priorities.
- Final thresholds after checking real output.
- Card styling, following `docs/style.css` and the existing H2H cards.
- Whether the token filler lives in `h2h.js` or a small shared file, as long as it is unit-tested.

## Delivery (owner's decisions, 2026-12-12)

- Build on a new branch `feat/rivalry-notes` from `main`, in its own worktree (the lineup rebuild is still on
  `feat/lineup-rebuild`; expect at most a small `refresh_all.py` conflict when that one merges).
- Merge to `main` and push once tests pass and a code review is clean.
- Ship with the derby data: fetch the Dec 11 game locally (`fetch_player_games.py`, incremental, gitignored cache
  only), run `build_rivalry_notes.py`, and commit the generated `docs/data/current/rivalry_notes.json` with the
  feature so the derby facts are live as soon as it is pushed, before round 17.

## Data note

The local cache ends at Dec 4, 2026; the Dec 11 derby (game 160) arrives with the next CI run or a local
`fetch_player_games.py` (incremental, touches only the gitignored cache). Verify the PAN–OLY output against the
facts above once it is in.
