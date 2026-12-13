# Shot quality (xPTS): validation, 2026-12-13

Built with `build_shot_quality.py --all` (all 20 seasons, 2007-08 to 2026-27), then the default run.
Wall times: `--all` 6 s of work (8 s with interpreter start-up); default run under 1 s (1.6 s wall).
Every season file is far under 150 KiB gzip (largest 16.6 KiB), so the row-per-player layout stays (no column-major switch).

## Constants

- **k = 25** (prior weight in shots, shrinking each season's bin rate toward the all-seasons rate). Tuned once from the
  suggested 100. Reason: the pool leans on recent seasons, and with k = 100 every early season's Σ xPTS sat above its
  actual points (2007-08: −1.55%, so every 2007-08 shooter lost about 0.017 pts/shot of shot-making to the era, not to
  his shooting). Bins are smaller than k = 100 assumes: weighted by shots, the median season bin holds 758 attempts
  and the 25th percentile 306. Bins under 25 attempts hold 0.25% of all shots.

  | k | Σ pts vs Σ xPTS, worst seasons | making r | quality r |
  |---|---|---|---|
  | 25 | −0.41% / +0.38% | 0.402 | 0.820 |
  | 50 | −0.83% / +0.53% | 0.401 | 0.820 |
  | 100 | −1.55% / +0.73% | 0.399 | 0.820 |
  | 200 | −2.68% / +0.97% | 0.398 | 0.820 |
  | 400 | −4.23% / +1.53% | 0.397 | 0.819 |

  The default (CI) run now takes k from `index.json`, like the bin rates (previously it used the module constant).
- **Bins**: value (2/3) × sector × 30 cm distance bin, bins 0–29 plus one bin for 900 cm and beyond.
  Sectors: threes `corner` (|x| ≥ 600 cm and y ≤ 300 cm) or `above`; twos `left` / `middle` / `right` (angle from
  the basket's axis beyond ±30°). 1,748 season bins in all.
- Zones (for shares only, not for xPTS): rim = twos with d ≤ 150 cm, mid = other twos, three = threes.
- Line 625 cm through 2009-10, 675 cm from 2010-11; unreliable rule as in the spec.

## Data notes

- **The tracked 2025-26 shot file was incomplete**: it stopped at Round 33 (320 of 402 games), without the playoffs
  or the Final Four. Rollover step 6 commits the previous season's `games` and `player_games` caches but not the shot
  file. Fetched the 82 missing games with `fetch_shot_data.py --season 2025` (no duplicates, about 130 FGA per game
  like the rest) and committed both copies (`shot_data_2025_2025.csv`, `data/shot_data_2025_2025.csv`).
  Every other completed season has shots for every box-score game.
- The local 2026-27 shot file (gitignored, CI cache) has 127 of 150 played games. The committed `2026.json` is
  therefore a little behind; the next CI run rebuilds it from the CI cache.
- Team codes in every shot file match `player_games` exactly (no shot-only or box-only teams in any season); no shot
  lacks an opponent; every team has both an offence and a defence row in every season. One 2007-08 shot has a player
  code that is not in that season's box scores (kept; it only counts for his team).

## Findings

- **Calibration**: Σ xPTS is within ±0.41% of Σ points in every season, and within 0.8% in every zone
  (table below). Held-out bins (pooled rates fit without the season) are off by 2.3–3.4 pp on average, and by up to
  5.7 pp in a whole zone (2016-17 rim). That drift between eras is why each season gets its own rates.
- **Stability**: per-shot shot-making r = 0.40 between consecutive seasons (n = 753 player pairs, both ≥ 150 FGA): real
  but noisy, as expected. Shot quality (where a player shoots from) r = 0.82: mostly a stable trait. Both go on About.
- **Shot diet**: the three-point share rose from 35.6% (2007-08) to 41.4% (2025-26, last complete season; 41.7% so far
  in 2026-27). Measured from 2010-11, when the line moved back to 6.75 m (32.7%), it is +8.7 pp. Mid-range fell from its
  2011-12 peak (42.6%) to 34.3%, but it is up from 25.3% in 2007-08.
- **Caveat on rim and mid-range shares**: the rim share (twos within 150 cm) is 39% of all shots in 2007-08, 20% in
  2015-16 and 24% now. That swing comes mostly from how scorers placed shots, not from basketball: labelled dunks and
  layups (2008-09 to 2014-15) have a median recorded distance of about 120 cm and a 75th percentile at 150–170 cm, so
  the 150 cm cut splits them. Twos within 100 cm: 27% (2007-08), then 8–16%. xPTS is not affected, because rates come
  from 30 cm bins fitted per season. Recommendation for Task 4/5: present rim vs mid-range shares with a one-line
  caveat (or only from 2016-17, when they are stable at 22–25%), and lead the League view with the three-point share
  and xPTS / points per shot.
- **Career top lists**: the top 20 is shooters and finishers fans will recognise: Carroll, Vezenkov, Mirotic,
  De Colo, Beaubois, Tomic, Peters, Punter, Datome, Tavares, plus Sloukas (#17), Larkin (#19), Heurtel (#20); just below:
  Teodosic (#22), Wilbekin (#23), Nunnally (#27) and Langford (#37). Navarro is #58 (1,814 FGA from 2008-09,
  +0.039 per shot). Some fans may question these: Micic #112 (−0.013/shot), Mike James #126 (−0.012),
  Llull #120 and Spanoulis #150 (−0.068). All took difficult pull-ups, which a location-only model cannot see; that is
  the "no defender data" caveat on About. The bottom 10 is six forwards who took plenty of shots near the basket and
  missed (Gist, Clyburn, Shengelia, Hanga, Bjelica, McKissic), plus four guards (Spanoulis, Calathes, Edwards, Granger).
- **Spot check**: Kuric 2020-21 (+0.407/shot, 4th-best season) matches the box score exactly: 199 FGA,
  290 FG points, 68/121 from three.

- **Three-point distances in 2008-09 and 2009-10** (added 2026-12-13, controller audit): the line was 6.25 m, but
  only 10–12% of threes are recorded between 6.25 and 6.75 m (2007-08: 33%; 2010-11, the first 6.75 m season, 12%,
  all corners). Scorers appear to have placed threes on a court drawn with the later line. xPTS is barely affected
  (rates are per season, 30 cm bins), but those seasons' distances aren't literal.
- **Audit (2026-12-13)**: pooled make rates are plausible (within 1 m 83%, 1–2 m 56%, 2–6 m 37–40%, corner threes
  41% vs 35% above the break, 9 m+ 14%). Per team-game xPTS agrees with a four-zone model (season make rate at the
  rim, mid-range, corner three, other three) at r 0.971 (mean |diff| 1.6 pts) and predicts the actual field-goal margin
  better (r 0.402 vs 0.366; field-goal attempts alone 0.312). Rating 2025-26 from 2007–2024 bins only: per-game r
  0.994, season total 3.1% lower (2025-26 shooting above history; xPTS is "an average shooter this season").

## Team sanity

- 2007-08: 24 teams, shots without opponent 0, teams missing a side none
- 2008-09: 24 teams, shots without opponent 0, teams missing a side none
- 2009-10: 24 teams, shots without opponent 0, teams missing a side none
- 2010-11: 24 teams, shots without opponent 0, teams missing a side none
- 2011-12: 24 teams, shots without opponent 0, teams missing a side none
- 2012-13: 24 teams, shots without opponent 0, teams missing a side none
- 2013-14: 24 teams, shots without opponent 0, teams missing a side none
- 2014-15: 24 teams, shots without opponent 0, teams missing a side none
- 2015-16: 24 teams, shots without opponent 0, teams missing a side none
- 2016-17: 16 teams, shots without opponent 0, teams missing a side none
- 2017-18: 16 teams, shots without opponent 0, teams missing a side none
- 2018-19: 16 teams, shots without opponent 0, teams missing a side none
- 2019-20: 18 teams, shots without opponent 0, teams missing a side none
- 2020-21: 18 teams, shots without opponent 0, teams missing a side none
- 2021-22: 18 teams, shots without opponent 0, teams missing a side none
- 2022-23: 18 teams, shots without opponent 0, teams missing a side none
- 2023-24: 18 teams, shots without opponent 0, teams missing a side none
- 2024-25: 18 teams, shots without opponent 0, teams missing a side none
- 2025-26: 20 teams, shots without opponent 0, teams missing a side none
- 2026-27: 20 teams, shots without opponent 0, teams missing a side none

## Unreliable locations and calibration

| Season | FG attempts | Unreliable | % | three under line−50 | two over line+75 | at (0,0) / missing | Σ pts | Σ xPTS | diff % | rim pts/xPTS | mid | three |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2007-08 | 27209 | 50 | 0.18 | 10 | 5 | 35 | 28837 | 28957 | -0.41 | 0.994 | 0.996 | 0.998 |
| 2008-09 | 21880 | 122 | 0.56 | 1 | 6 | 115 | 22897 | 22865 | +0.14 | 1.005 | 0.998 | 0.999 |
| 2009-10 | 21416 | 98 | 0.46 | 6 | 5 | 87 | 22602 | 22571 | +0.14 | 1.006 | 0.999 | 0.998 |
| 2010-11 | 22302 | 67 | 0.30 | 5 | 3 | 59 | 22577 | 22603 | -0.11 | 1.003 | 0.997 | 0.996 |
| 2011-12 | 22387 | 97 | 0.43 | 10 | 4 | 83 | 22704 | 22763 | -0.26 | 1.000 | 0.998 | 0.994 |
| 2012-13 | 30116 | 96 | 0.32 | 8 | 12 | 76 | 31220 | 31233 | -0.04 | 1.000 | 1.001 | 0.999 |
| 2013-14 | 30493 | 95 | 0.31 | 12 | 5 | 78 | 31877 | 31874 | +0.01 | 1.001 | 1.001 | 0.998 |
| 2014-15 | 31065 | 89 | 0.29 | 8 | 7 | 74 | 32224 | 32240 | -0.05 | 1.003 | 0.998 | 0.998 |
| 2015-16 | 30403 | 80 | 0.26 | 12 | 6 | 62 | 31779 | 31778 | +0.00 | 1.004 | 0.997 | 1.000 |
| 2016-17 | 31928 | 104 | 0.33 | 17 | 9 | 78 | 33967 | 33966 | +0.00 | 1.003 | 0.998 | 1.000 |
| 2017-18 | 31876 | 56 | 0.18 | 21 | 4 | 31 | 34500 | 34438 | +0.18 | 1.005 | 0.998 | 1.002 |
| 2018-19 | 31820 | 62 | 0.19 | 15 | 3 | 44 | 34607 | 34529 | +0.23 | 1.007 | 0.999 | 1.001 |
| 2019-20 | 31108 | 20 | 0.06 | 4 | 1 | 15 | 33696 | 33689 | +0.02 | 1.002 | 0.997 | 1.000 |
| 2020-21 | 39465 | 47 | 0.12 | 21 | 5 | 21 | 43278 | 43224 | +0.12 | 1.003 | 0.999 | 1.001 |
| 2021-22 | 36198 | 56 | 0.15 | 25 | 5 | 26 | 38707 | 38687 | +0.05 | 1.004 | 0.999 | 0.999 |
| 2022-23 | 39939 | 60 | 0.15 | 20 | 11 | 29 | 43494 | 43485 | +0.02 | 1.002 | 1.000 | 0.999 |
| 2023-24 | 41331 | 80 | 0.19 | 36 | 12 | 32 | 45187 | 45134 | +0.12 | 1.002 | 1.002 | 1.000 |
| 2024-25 | 41533 | 59 | 0.14 | 20 | 11 | 28 | 45721 | 45652 | +0.15 | 1.003 | 1.003 | 1.000 |
| 2025-26 | 51751 | 63 | 0.12 | 16 | 2 | 45 | 56755 | 56668 | +0.15 | 1.003 | 1.001 | 1.000 |
| 2026-27 | 16765 | 16 | 0.10 | 3 | 0 | 13 | 18266 | 18198 | +0.38 | 1.005 | 1.008 | 1.000 |

## Held-out bin calibration (pooled rates fit without the season, no shrinkage to the season)

| Season | Zone | Shots | Predicted make % | Actual make % | Diff (pp) |
|---|---|---|---|---|---|
| 2009-10 | mid | 7146 | 41.1 | 39.9 | -1.2 |
| 2009-10 | rim | 6306 | 70.0 | 66.6 | -3.4 |
| 2009-10 | three | 7866 | 37.4 | 35.2 | -2.1 |
| 2009-10 | bins ≥100 shots (58) | 20251 | MAE 3.3 pp | corr 0.972 | |
| 2016-17 | mid | 13273 | 41.0 | 39.3 | -1.7 |
| 2016-17 | rim | 6818 | 70.3 | 76.0 | +5.7 |
| 2016-17 | three | 11733 | 35.2 | 37.1 | +1.9 |
| 2016-17 | bins ≥100 shots (72) | 31521 | MAE 3.4 pp | corr 0.978 | |
| 2025-26 | mid | 17751 | 41.0 | 43.9 | +2.8 |
| 2025-26 | rim | 12549 | 70.3 | 71.9 | +1.6 |
| 2025-26 | three | 21388 | 35.4 | 35.9 | +0.5 |
| 2025-26 | bins ≥100 shots (69) | 51292 | MAE 2.3 pp | corr 0.981 | |

## Stability (consecutive seasons, both ≥ 150 FGA)

- Shot-making (pts − xPTS per shot): r = 0.402 (n = 753 player pairs)
- Shot quality (xPTS per shot): r = 0.82 (n = 753)

## Career: top 20 by points above expected (152 qualifiers: ≥ 1,000 FGA and ≥ 3 qualifying seasons)

| # | Player | FGA | Pts above exp. | Making /shot | Quality xPTS/shot | Seasons |
|---|---|---|---|---|---|---|
| 1 | CARROLL, JAYCEE | 1944 | +397.3 | +0.204 | 0.977 | 2011-12–2020-21 |
| 2 | VEZENKOV, SASHA | 2630 | +363.7 | +0.138 | 1.093 | 2015-16–2026-27 |
| 3 | MIROTIC, NIKOLA | 2891 | +350.4 | +0.121 | 1.064 | 2008-09–2026-27 |
| 4 | DE COLO, NANDO | 3417 | +311.1 | +0.091 | 1.056 | 2010-11–2025-26 |
| 5 | BEAUBOIS, RODRIGUE | 2512 | +263.9 | +0.105 | 1.055 | 2015-16–2025-26 |
| 6 | TOMIC, ANTE | 1921 | +247.6 | +0.129 | 1.055 | 2009-10–2019-20 |
| 7 | PETERS, ALEC | 1510 | +244.8 | +0.162 | 1.083 | 2018-19–2026-27 |
| 8 | PUNTER, KEVIN | 2285 | +232.9 | +0.102 | 0.983 | 2019-20–2026-27 |
| 9 | DATOME, LUIGI | 1667 | +227.4 | +0.136 | 1.012 | 2008-09–2022-23 |
| 10 | TAVARES, WALTER | 1807 | +222.2 | +0.123 | 1.252 | 2017-18–2026-27 |
| 11 | AYON, GUSTAVO | 1142 | +210.5 | +0.184 | 1.084 | 2014-15–2019-20 |
| 12 | RODRIGUEZ, SERGIO | 2926 | +199.7 | +0.068 | 1.013 | 2010-11–2023-24 |
| 13 | MILAKNIS, ARTURAS | 1385 | +183.3 | +0.132 | 1.087 | 2007-08–2021-22 |
| 14 | CAUSEUR, FABIEN | 1932 | +178.7 | +0.092 | 1.060 | 2010-11–2024-25 |
| 15 | DECK, GABRIEL | 1253 | +174.1 | +0.139 | 1.044 | 2018-19–2026-27 |
| 16 | PRINTEZIS, GEORGIOS | 2869 | +168.8 | +0.059 | 1.009 | 2007-08–2021-22 |
| 17 | SLOUKAS, KOSTAS | 3122 | +168.2 | +0.054 | 1.013 | 2009-10–2026-27 |
| 18 | THOMPKINS, TREY | 1324 | +163.1 | +0.123 | 1.042 | 2014-15–2023-24 |
| 19 | LARKIN, SHANE | 2688 | +162.5 | +0.060 | 1.079 | 2016-17–2026-27 |
| 20 | HEURTEL, THOMAS | 2156 | +161.5 | +0.075 | 0.978 | 2011-12–2025-26 |

### Bottom 10

| # | Player | FGA | Pts above exp. | Making /shot | Quality xPTS/shot | Seasons |
|---|---|---|---|---|---|---|
| 143 | MCKISSIC, SHAQUIELLE | 1215 | −103.5 | −0.085 | 1.163 | 2019-20–2025-26 |
| 144 | GRANGER, JAYSON | 1646 | −109.2 | −0.066 | 1.011 | 2013-14–2021-22 |
| 145 | EDWARDS, CARSEN | 1905 | −140.6 | −0.074 | 1.066 | 2022-23–2026-27 |
| 146 | HANGA, ADAM | 1654 | −152.9 | −0.092 | 1.098 | 2013-14–2023-24 |
| 147 | BJELICA, MILKO | 1339 | −154.2 | −0.115 | 1.101 | 2009-10–2017-18 |
| 148 | SHENGELIA, TORNIKE | 2895 | −161.2 | −0.056 | 1.127 | 2011-12–2026-27 |
| 149 | CALATHES, NICK | 3173 | −201.3 | −0.063 | 1.034 | 2009-10–2025-26 |
| 150 | SPANOULIS, VASSILIS | 3198 | −216.1 | −0.068 | 1.031 | 2007-08–2020-21 |
| 151 | GIST, JAMES | 1954 | −254.1 | −0.130 | 1.175 | 2010-11–2021-22 |
| 152 | CLYBURN, WILL | 3082 | −261.3 | −0.085 | 1.096 | 2016-17–2026-27 |

## Best shot-making seasons (points above expected, ≥ 150 FGA): top 10

| # | Player | Season | Team | FGA | Pts above exp. | Making /shot | Quality |
|---|---|---|---|---|---|---|---|
| 1 | GOUDELOCK, ANDREW | 2014-15 | ULK | 378 | +93.1 | +0.246 | 0.963 |
| 2 | MIROTIC, NIKOLA | 2021-22 | BAR | 368 | +85.7 | +0.233 | 1.112 |
| 3 | PETERS, ALEC | 2023-24 | OLY | 333 | +83.7 | +0.251 | 1.106 |
| 4 | KURIC, KYLE | 2020-21 | BAR | 199 | +81.0 | +0.407 | 1.050 |
| 5 | GOUDELOCK, ANDREW | 2016-17 | TEL | 250 | +80.7 | +0.323 | 0.889 |
| 6 | RODRIGUEZ, SERGIO | 2013-14 | MAD | 288 | +80.1 | +0.278 | 0.962 |
| 7 | LARKIN, SHANE | 2019-20 | IST | 317 | +77.1 | +0.243 | 1.094 |
| 8 | HOWARD, MARKUS | 2023-24 | BAS | 589 | +75.3 | +0.128 | 0.986 |
| 9 | VEZENKOV, SASHA | 2024-25 | OLY | 476 | +70.6 | +0.148 | 1.085 |
| 10 | AYON, GUSTAVO | 2016-17 | MAD | 229 | +68.9 | +0.301 | 1.096 |

## Best shot-quality seasons (xPTS per shot, ≥ 150 FGA): top 10

| # | Player | Season | Team | FGA | Pts above exp. | Making /shot | Quality |
|---|---|---|---|---|---|---|---|
| 1 | HALL, DONTA | 2021-22 | MCO | 162 | +13.2 | +0.082 | 1.449 |
| 2 | FALL, MOUSTAPHA | 2021-22 | OLY | 175 | −4.5 | −0.026 | 1.431 |
| 3 | HALL, DONTA | 2024-25 | BAS | 162 | +0.2 | +0.001 | 1.418 |
| 4 | FALL, MOUSTAPHA | 2022-23 | OLY | 169 | +6.2 | +0.037 | 1.407 |
| 5 | POIRIER, VINCENT | 2023-24 | MAD | 202 | −8.4 | −0.042 | 1.388 |
| 6 | JONES, TYRIQUE | 2024-25 | PAR | 220 | −26.8 | −0.122 | 1.385 |
| 7 | JONES, TYRIQUE | 2025-26 | PAR | 165 | −5.8 | −0.035 | 1.380 |
| 8 | POIRIER, VINCENT | 2024-25 | IST | 228 | −19.0 | −0.083 | 1.373 |
| 9 | HALL, DONTA | 2022-23 | MCO | 167 | +12.8 | +0.077 | 1.372 |
| 10 | LESSORT, MATHIAS | 2022-23 | PAR | 242 | −3.3 | −0.014 | 1.361 |

## 2024-25: teams

| Best offence (xPTS/shot) | xPTS/shot | Making | | Best defence (lowest xPTS/shot allowed) | xPTS/shot allowed | Opp. making |
|---|---|---|---|---|---|---|
| BER | 1.140 | −0.117 | | MCO | 1.038 | +0.048 |
| PAR | 1.138 | −0.040 | | MAD | 1.041 | +0.004 |
| ZAL | 1.136 | −0.100 | | PRS | 1.065 | +0.016 |
| ASV | 1.136 | −0.051 | | BAS | 1.069 | +0.026 |
| PAN | 1.136 | +0.015 | | OLY | 1.084 | +0.022 |

## 2025-26: teams

| Best offence (xPTS/shot) | xPTS/shot | Making | | Best defence (lowest xPTS/shot allowed) | xPTS/shot allowed | Opp. making |
|---|---|---|---|---|---|---|
| PAM | 1.155 | −0.035 | | MAD | 1.036 | +0.032 |
| ZAL | 1.136 | −0.015 | | BAS | 1.053 | +0.081 |
| PAR | 1.125 | −0.066 | | MCO | 1.055 | +0.059 |
| IST | 1.117 | −0.040 | | PRS | 1.063 | +0.028 |
| OLY | 1.114 | +0.028 | | HTA | 1.072 | +0.000 |

## League trend

| Season | FGA | Pts/shot | xPTS/shot | Three share | Rim share | Mid share |
|---|---|---|---|---|---|---|
| 2007-08 | 27209 | 1.060 | 1.064 | 35.6% | 39.1% | 25.3% |
| 2008-09 | 21880 | 1.046 | 1.045 | 35.4% | 32.2% | 32.4% |
| 2009-10 | 21416 | 1.055 | 1.054 | 36.8% | 29.8% | 33.4% |
| 2010-11 | 22302 | 1.012 | 1.014 | 32.7% | 29.3% | 38.0% |
| 2011-12 | 22387 | 1.014 | 1.017 | 32.8% | 24.6% | 42.6% |
| 2012-13 | 30116 | 1.037 | 1.037 | 34.5% | 27.9% | 37.6% |
| 2013-14 | 30493 | 1.045 | 1.045 | 34.9% | 24.0% | 41.1% |
| 2014-15 | 31065 | 1.037 | 1.038 | 36.1% | 22.7% | 41.2% |
| 2015-16 | 30403 | 1.045 | 1.045 | 37.2% | 20.2% | 42.6% |
| 2016-17 | 31928 | 1.064 | 1.064 | 36.8% | 21.6% | 41.6% |
| 2017-18 | 31876 | 1.082 | 1.080 | 37.2% | 24.5% | 38.3% |
| 2018-19 | 31820 | 1.088 | 1.085 | 37.6% | 23.2% | 39.2% |
| 2019-20 | 31108 | 1.083 | 1.083 | 40.1% | 24.9% | 35.0% |
| 2020-21 | 39465 | 1.097 | 1.095 | 39.6% | 24.9% | 35.5% |
| 2021-22 | 36198 | 1.069 | 1.069 | 39.9% | 22.3% | 37.8% |
| 2022-23 | 39939 | 1.089 | 1.089 | 41.2% | 24.3% | 34.5% |
| 2023-24 | 41331 | 1.093 | 1.092 | 40.6% | 24.5% | 34.9% |
| 2024-25 | 41533 | 1.101 | 1.099 | 41.3% | 23.0% | 35.7% |
| 2025-26 | 51751 | 1.097 | 1.095 | 41.4% | 24.3% | 34.3% |
| 2026-27 | 16765 | 1.089 | 1.085 | 41.7% | 24.2% | 34.1% |

## File sizes

| File | KiB | KiB gzip -9 |
|---|---|---|
| 2007.json | 74.4 | 16.1 |
| 2008.json | 74.3 | 16.0 |
| 2009.json | 72.5 | 15.6 |
| 2010.json | 72.2 | 15.6 |
| 2011.json | 72.3 | 15.6 |
| 2012.json | 73.7 | 16.1 |
| 2013.json | 74.9 | 16.3 |
| 2014.json | 76.9 | 16.6 |
| 2015.json | 75.8 | 16.4 |
| 2016.json | 53.0 | 11.8 |
| 2017.json | 55.0 | 12.2 |
| 2018.json | 54.8 | 12.1 |
| 2019.json | 63.9 | 14.1 |
| 2020.json | 64.3 | 14.2 |
| 2021.json | 63.0 | 13.9 |
| 2022.json | 63.2 | 14.0 |
| 2023.json | 62.7 | 13.9 |
| 2024.json | 64.4 | 14.3 |
| 2025.json | 73.1 | 16.1 |
| 2026.json | 65.8 | 14.3 |
| index.json | 50.3 | 12.2 |
| players.json | 409.1 | 73.6 |
