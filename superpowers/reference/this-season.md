# This season

Files in `docs/data/current/`, and what becomes of them after the season.

## Dashboard

`docs/data/current/dashboard.json` — Aggregated export consumed by the frontend

## Next Round

`docs/data/current/next_round.json` — Next Round page (spec: `superpowers/specs/2026-12-26-next-round-design.md`; shape in the docstring of `build_next_round.py`): for each game of the Oracle's round the forecast, what a win or a loss does to each club's chance of first place or the top 4, 6, 8 or 10 (one line a club: `next_round.club_stake`), the clear cases of threes and pace, and regulars who missed the last game; `check` = the figures About quotes. Written by `build_next_round.py` (Phase 3, right after `export_dashboard_data.py`, whose forecast it reads; numbers in `next_round.py`). The stakes are `simulate_monte_carlo`'s own simulation (`load_season`, `simulate_season(margins=)`, seed = the round) split by each game's result; "now" is the chance the Season Hub shows (`dashboard.json` `teams`; first place and top 8 summed from `seed_distribution`), because the same seed gives other numbers (about a point) on another machine. Any missing input or error keeps the old file (exit 0)

## Milestones and On this day

`docs/data/current/round_hooks.json` — Season Hub milestones (reached last round, coming up) and active streaks; `docs/data/current/on_this_day.json` — per calendar day, best past performances and birthdays. Both written by `build_round_hooks.py` from every box score since 1991-92 (career totals too, FIBA's seasons from `fiba_seasons.with_rows`; `round_hooks.json` has a `since` (first season) only when FIBA's games are there); a game before 2007-08 has no Replay link (`hasReplay`). SuproLeague games count; an On this day game of it has `comp` and `pir: null` and is ordered by points, and so is a FIBA game, without `comp`

## Rivalry Notes

`docs/data/current/rivalry_notes.json` — Rivalry Notes for every pair of current teams, written by `build_rivalry_notes.py`; rules in `rivalry_notes.py`. Counts every box score since 1991-92 (`BOX_SEASONS` and, with `fiba_seasons.with_rows`, FIBA's; `rivalry_notes.data_from` gives the year the sentences say; a player's facts cannot see the logs of `fiba_seasons.INCOMPLETE`, only team three-point claims are guarded; Ulker is `UKS`, not Fenerbahce; forfeits are no meeting). A player whose games reach the first season of the data gets no "first" or new-high fact. SuproLeague meetings count: a pair with some has `supro` (how many) and, when the last one is such, `last.comp`; a fact names the competitions of the games it speaks of, and never cites a SuproLeague win as a EuroLeague one (`_win_since`)

## Highlights

`docs/data/current/highlights.json` — Topical picks for page defaults (headline matchup, game of the round, standings leader, MVP top 2, top performers), written by `export_dashboard_data.py`

## Last updated

`docs/data/current/updated.json` — `{updated, round, season}` for the shared "last updated" line (`docs/updated-stamp.js`, every page but About); written by `export_dashboard_data.py` with the same `updated` as `dashboard.json`

## Pace

`docs/data/current/pace.json` — League/team pace by season, written by `calculate_game_records.py`

## Search index

`docs/data/current/search_index.json` — Nav search index (players since 1991-92 + current teams), written by `fetch_player_career_stats.py`, then rewritten by `build_player_pages.py` (box-score players added); the same script also rewrites `player_career_stats.json` and `player_index.json` (box-score season rows and box-only players) after `fetch_player_career_stats.py`

## Archive

`archive/{year}/` holds that season's round outputs; `docs/data/archive/{year}/dashboard.json` is its final dashboard, shown (with a banner) on series/title-race pages until the new playoffs start; the Series page also uses it for that season's own link (`?season={year}`).
