# Timeouts page: after-timeout plays and icing the shooter — design

Date: 2026-12-20. Status: the user said "go with your choice" after I recommended after-timeout plays, with icing the
shooter as a quick second card. Calls below are mine. Builds on `superpowers/specs/2026-12-20-timeouts-design.md`.

## Intent

Finish the Timeouts page's question: do coaches get anything out of their timeouts? Two more checks of common beliefs:
1. **After-timeout plays:** does a team score more on the possession right after its own timeout (the coach draws up
   a play) than on comparable possessions?
2. **Icing the shooter:** does an opponent's timeout just before free throws make the shooter miss more?

## Prototype result (all seasons, rules below)

- Points per possession: after own timeout 1.069 (n ≈ 20,700), other dead-ball possessions 1.091 (n ≈ 347,000),
  live-ball possessions 1.147. After-timeout possessions score slightly less than other dead-ball ones in most seasons.
- First free throw of a trip vs the shooter's own rate: iced −2.8 points, not iced −2.2; last 2 minutes of Q4/OT
  iced −4.5 (n 370) vs −3.1. No measurable icing effect.

## Definitions (exact)

**Possessions** (one game, rows in file order, PLAYTYPE stripped):
- Offensive events: field-goal attempts and makes (`2FGA 2FGM 3FGA 3FGM 2FGAB 3FGAB LAYUPATT LAYUPMD DUNK`), free
  throws (`FTM FTA`), turnovers (`TO`). A possession starts at the first offensive event after the previous possession
  ended (or after `BP`); its team is that event's CODETEAM.
- A possession ends at: a made field goal not followed by the same team's free throw at the same MARKERTIME (and-one
  continues the possession; dead-ball rows between are skipped); the last free throw of a trip when made (a missed
  last free throw continues to the rebound); a turnover; a defensive rebound (`D`) by the other team; `EP`.
- Points = the team's points in the possession (2/3 per made field goal by type, 1 per `FTM`).
- **Start kind** = how the previous possession ended: `dead` (made basket or made last free throw, or a turnover with
  no `ST` within two rows either side), `live` (defensive rebound, or a turnover with an `ST`), `start` (first of a
  period).
- **After timeout (ATO):** a team `TOUT` by the possession's team after the previous possession ended and before
  its first offensive event.
- **Counted:** possessions not starting in garbage time, with more than 24 s left in the period at the start, and
  not in the last 120 s of period 4 or in overtime. The comparison is ATO vs **non-ATO dead-ball** possessions.

**Icing:**
- A free-throw trip = consecutive free throws by one team, with only dead-ball rows (`TRIP_GAP` in `timeouts.py`)
  between them. Its shooter is the first free throw's PLAYER_ID.
- **Iced:** an opponent `TOUT` between the last offensive event, rebound, `EP` or `BP` before the trip and the
  trip's first free throw.
- Only the trip's **first** free throw is judged. Expected = the shooter's free-throw rate in that season on all his
  other free throws, shrunk toward the league season rate with weight `FT_PRIOR = 20` attempts.
- Reported for the whole game and for the **last 2 minutes** (last 120 s of period 4, and overtime). Garbage time is
  excluded.

## Data (added to the existing files)

- Season file `{S}.json` gains:
  - `ato`: `{"ato": [n, pts], "dead": [n, pts], "live": [n, pts]}` (league, counted possessions);
  - per row (team-coach): `ato_n`, `ato_pts`, `dead_n`, `dead_pts` (that team's counted possessions);
  - `ice`: `{"all": {"iced": [n, made, exp_sum], "not": [n, made, exp_sum]}, "late": {same}}`.
- `index.json` gains `ato_all` and `ice_all` (sums over all seasons), per-season `ato` and `ice` summaries in `trend`,
  and the four `ato_*`/`dead_*` sums on each coach. Constants gain `ato_prior_k = 100` and `ft_prior = 20`.
- **ATO edge** (per coach or row) = (ato_pts − ato_n · own_dead_ppp) / ato_n × ato_n / (ato_n + `ato_prior_k`),
  where own_dead_ppp = (dead_pts + 50 · league dead PPP) / (dead_n + 50). Shown as points per possession, signed,
  two decimals.

## Page (`timeouts.html`): two new cards between the verdict card and the coaches card

1. **"Do after-timeout plays work?"**: picker (All seasons, then each season, as in the verdict card). One sentence
   ("After its own timeout a team scored 1.07 points per possession; on other dead-ball possessions, 1.09.").
   Horizontal bars: After timeout / Other dead-ball / Live-ball possessions, points per possession, n shown. One
   line explaining why live-ball possessions are shown separately (fast breaks score more).
2. **"Does icing the shooter work?"**: picker as above. Two groups, "Whole game" and "Last 2 minutes": for Iced and
   Not iced, made % on the first free throw vs the shooters' expected %, with the gap in points and n. One sentence.
3. **Coaches table** gains two columns after "Timeout edge": "After-timeout pts/poss" (ato_pts / ato_n, two
   decimals) and "ATO edge" (as defined, shrunk, with n). Default sort stays Timeout edge.
- About: extend the Timeouts entries with both checks, their rules and results. CLAUDE.md: the data entry gains the
  new fields.

## Non-goals and anti-goals

- No play-type breakdown (sideline vs baseline inbounds) — the play-by-play doesn't record it.
- Never report ATO points without the dead-ball comparison, or iced free throws without the shooter's expected rate.
