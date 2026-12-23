# Win-probability model: what is wrong and what beats it (2026-12-23)

**Verdict: retraining the current model on the corrected play order gains nothing. Replace it with a four-parameter
formula that knows both teams' strength, and fix the data faults found on the way.** Built and rebuilt for every season on
2026-12-23; see "What was built" at the end.

## Faults found

1. **Team strength stops in March 2026.** `data_cache/game_elos.json` is only written by `train_wp_model.py`, last run on
   2026-03-16. `get_elo_diff` returns 0 for the last 106 games of 2025-26 and every 2026-27 game, so both teams count as equal.
2. **Overtime is scrambled in Replay.** `preprocess_wp_data.py` stores elapsed = 2400 - seconds left, also in overtime,
   then sorts by it, so overtime plays land inside the last five minutes of the 4th quarter. All 242 overtime games since
   2007-08 have a score that goes backwards. The GCI scripts read the same files.
3. **Three inputs are never supplied.** The model was trained with scoring run, lead changes and an overtime flag; every
   caller passes 0 (overtime is inferred from seconds > 2400, which never happens).

## Test

Game states every 30 s of clock, 2011-12 on (earlier clocks are minute-only); log loss, lower is better; intervals from
resampling games.

2023-24 to 2026-27 (1,243 games, none used to train the current model):

| Season | Site today | Same model + strength | Formula + strength |
|---|---|---|---|
| 2023-24 | 0.4644 | 0.4668 | 0.4605 |
| 2024-25 | 0.4843 | 0.4841 | 0.4690 |
| 2025-26 | 0.4862 | 0.4830 | 0.4761 |
| 2026-27 (180 games) | 0.5097 | 0.4739 | 0.4690 |
| All | 0.4833 | 0.4777 | 0.4690 |

- Formula vs site today: -0.0143 (95% -0.0227 to -0.0056). Vs the same model with strength: -0.0086 (-0.0156 to -0.0013).
- Same recipe retrained in file order: 0.4787, against 0.4773 for the current model with (recomputed) strength. No gain.
- Dropping the unused inputs and retraining: 0.4816. No gain.

Walk-forward 2015-16 to 2026-27 (3,478 games, each season from earlier ones only): formula 0.4685-0.4710 depending on the
strength input, boosted trees 0.5026, trees forced to rise with the margin 0.4799. The formula beats both in 12 of 12 seasons
against the plain trees. Six parameters instead of four, or a logistic curve, do not help (0.4684, 0.4694).

## The formula

    P(home wins) = Phi( (margin + t * (home + k * strength gap)) / (sd * sqrt(t + c)) ),   t = seconds left / 2400

No home edge in the Final Four. Fitted on all earlier seasons: home / sd = 0.39, sd about 17, c about 0.001.
Strength: Elo with home edge 60, margin of victory and 75% carry-over (0.4685); the stored plain Elo gives 0.4710.

- Reliable at the ends: states given under 0.5% were won 0.0% of the time (5,460 states), over 99.5% 100.0% (16,490).
- Tied with a minute left, equal teams: current model 59.7% for the home side, formula 52.4%, actual 53.0% (164 games since
  2011-12). With five minutes left: 59.7%, 55.5%, actual 54.6% (174).
- The current model does not move at all in 29% of realistic states when a team scores a point.

## What a switch touches

Replay (every season), Big Moments, WPA and through it the MVP race, Game Control and its history, title-odds series
probabilities (`export_dashboard_data.py`, with their Platt correction to refit), and the garbage-time flags, so Lineups,
On/Off, Rotations, Timeouts and the impact ratings. `GT_WP` must be rechecked: the formula reaches 0.5% more often.

## More faults found while building

4. **Start-of-period rows read as 0:00 in WPA.** Their clock is blank. The 4th quarter opened at 0% or 100%, and the next
   player was charged or credited with the jump back.
5. **Several overtimes on one clock.** The feed calls every overtime period 5, so the second one ran on the first one's
   clock (20 games since 2007-08, up to four overtimes: Madrid-Efes 130-126 in 2023-24). `pbp_order.number_overtimes` numbers them from MINUTE and the
   clock, for every script that walks play-by-play.
6. **Wrong clocks.** About 1,150 games have at least one play stamped with a clock that does not fit its neighbours
   (2,537 plays); Replay now holds the last trusted clock.
7. **Last season's Elo carry-over was stuck at March 2026** (Olympiacos 1592, should be 1628). Current Elo moves by up to
   21 points and Oracle win chances by up to 5.6. Refitting the Oracle gives practically the same coefficients, so they stay.

## Garbage time: is 0.5% still the right line?

Games since 2011-12, equal teams, trailing by 15 or more:

| | Median start | Median lead | Trailing team won | Got within 5 |
|---|---|---|---|---|
| Old model at 0.5% | 720 s left | 17 | 15 games | 9.0% |
| Formula at 0.5% | 360 s left | 18 | 3 games | 1.6% |

The old model called games over too early. `GT_WP` stays at 0.005. Since 2007-08: 2,075 of 5,223 games have garbage time.

## Playoff match-up odds

253 playoff games since 2013-14, log loss: the Oracle's game model 0.6211, the method on the site (old model plus a
correction) 0.6308, home rate only 0.6616. Match-up odds now come from `oracle_model.game_forecast`, so the page and the
Oracle agree. Favourites get longer odds than before (average game chance 0.596 -> 0.677).

## What was built

- `wp_model_utils.py` (formula), `fit_wp_model.py` (fit; `--check` = each season from earlier ones), `team_strength.py`
  (ratings for every game, run by every refresh and before Replay).
- Replay and WPA start from the pre-game chance. Garbage time, lineups and timeouts use equal teams.
- Game Control scores every game from a level start (score and clock only). With the pre-game chance, an underdog's
  wire-to-wire win counted as a comeback and a big favourite as dominant before tip-off.
