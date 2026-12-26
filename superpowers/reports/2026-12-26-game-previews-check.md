# What a game preview can say (check before building Next Round)

Test scripts, seasons 2016-17 to 2026-27 (until 26 December 2026) unless noted; the scripts themselves were not kept in the repo.
"Beyond the forecast" = against the margin left over after the Oracle's walk-forward forecast (3,234 games; right winner 65.5%, typical miss 9.2 points).

| Left out | Effect beyond the forecast |
|---|---|
| Short rest, home club | -0.7 points, give or take 1.9 |
| Short rest, away club | -0.5 points, give or take 2.2 |
| Form over the last five games | r 0.04 |
| The last meeting this season | r 0.02 |
| Clashes of style | r 0.02, the typical miss does not improve |
| A 25+ minute player suddenly out | the club -0.4 points, give or take 1.2 (372 cases) |

What can be said beforehand about a game's style, club average against opponent average (r): share of threes 0.46, pace 0.43, assists 0.35, free throws 0.29, scoring efficiency 0.24, turnovers 0.24, shooting 0.20, offensive rebounds 0.19.
The page uses the first two; its own fit and figures are in `docs/data/current/next_round.json` (`check`).

Stakes, replayed for rounds 6 to 18 of 2026-27: the chance shown for the result that happened against the same simulation rerun after the round: 2.7 points apart on average over 226 lines the page would show (8.1 when the result is ignored), leaning neither way (-0.2).
