# Garbage-time filter — validation

Date: 2026-12-18. Spec: `superpowers/specs/2026-12-13-garbage-time-design.md`.
Data: every season 2007-08 to 2026-27 (current season through round 18, 176 games in On/Off).

## Rule

Garbage time starts at the first row where the trailing side's win probability is under 0.5% (`GT_WP = 0.005`)
and it trails by 15 or more (`GT_MARGIN = 15`), with time left. It lasts to the end of the game.
The win probability is the ML model's (`data_cache/wp_model.pkl`), for the home side, with Elo difference 0.

## How it was rebuilt

- `build_onoff.py`, every season (On/Off files gain the stint column `gt`).
- `calculate_lineups.py`, every season.
- `build_impact.py --all` (recomputes alpha, replacement and points per win).
- `calculate_rapm.py` with `EUROLEAGUE_ROUND_SUFFIX=_R18`, only to compare. Its output was not committed;
  CI rebuilds this season's RAPM on its next run.
- The local cache for this season was behind (160 games). This season was rebuilt from a fresh fetch
  (play-by-play, box scores, game list) in a scratch folder, so it covers the same 176 games as before.
  Older seasons came from `data_cache/`.
- Check: per season, the rebuilt On/Off files have the same games, seconds, points and possessions as before.
  Only the stint count grows (a stint is cut where garbage time starts). This season differs by 60 seconds and
  2 possessions, from the fresher feed.
- No NaN or infinity in any rebuilt file (64 files checked).

## Stop rule: passed

- Share of game time flagged: 8.3% to 11.3% per season (bar: 4% to 16%).
- Margin after the first qualifying row of every flagged game: at least 15 in every season (smallest: 15).
  Checked on 1,667 flagged games in the play-by-play.

## Per season

Columns 3 to 5 come from the On/Off files. The last three columns count games flagged in the play-by-play:
1,667 games, including 24 that On/Off cannot use because their lineups do not parse.
"Without score data": games with no usable score, which can never be flagged. There are none.
"Came back within 5": the side that trailed at the flag later got within 5 (it includes the games it won).

| Season | Game time flagged | Possessions flagged | Games flagged | Share of games | Games without score data | Won by side trailing at flag | Came back within 5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2007-08 | 10.7% | 11.7% | 81 / 229 | 35.4% | 0 | 1 | 7 |
| 2008-09 | 10.2% | 10.8% | 57 / 186 | 30.6% | 0 | 0 | 8 |
| 2009-10 | 9.7% | 10.4% | 61 / 187 | 32.6% | 0 | 0 | 2 |
| 2010-11 | 9.8% | 10.5% | 59 / 186 | 31.7% | 0 | 1 | 2 |
| 2011-12 | 10.3% | 10.8% | 64 / 187 | 34.2% | 0 | 2 | 7 |
| 2012-13 | 9.3% | 9.5% | 71 / 252 | 28.2% | 0 | 1 | 5 |
| 2013-14 | 10.9% | 11.3% | 85 / 252 | 33.7% | 0 | 1 | 8 |
| 2014-15 | 10.1% | 10.5% | 77 / 250 | 30.8% | 0 | 1 | 11 |
| 2015-16 | 11.3% | 11.9% | 87 / 249 | 34.9% | 0 | 0 | 9 |
| 2016-17 | 8.3% | 8.6% | 73 / 258 | 28.3% | 0 | 0 | 9 |
| 2017-18 | 9.2% | 9.6% | 84 / 260 | 32.3% | 0 | 1 | 14 |
| 2018-19 | 10.2% | 10.9% | 83 / 259 | 32.0% | 0 | 1 | 10 |
| 2019-20 | 8.8% | 9.2% | 78 / 252 | 31.0% | 0 | 2 | 10 |
| 2020-21 | 9.8% | 10.2% | 102 / 328 | 31.1% | 0 | 2 | 14 |
| 2021-22 | 10.0% | 10.3% | 93 / 299 | 31.1% | 0 | 1 | 10 |
| 2022-23 | 8.5% | 9.0% | 108 / 327 | 33.0% | 0 | 0 | 10 |
| 2023-24 | 8.9% | 9.3% | 104 / 330 | 31.5% | 0 | 0 | 14 |
| 2024-25 | 9.6% | 9.9% | 103 / 330 | 31.2% | 0 | 2 | 14 |
| 2025-26 | 9.0% | 9.4% | 117 / 400 | 29.2% | 0 | 2 | 18 |
| 2026-27 | 10.9% | 11.3% | 56 / 176 | 31.8% | 0 | 1 | 10 |
| All | 9.7% | | 1643 / 5197 | 31.6% | 0 | 19 | 192 |

- When garbage time starts: 2nd quarter 12.8%, 3rd quarter 51.6%, 4th quarter 35.4%, 1st quarter 0.2% (3 games),
  overtime 0.1% (1 game). The 1st-quarter flags are leads of 25 to 27 late in the 1st. The overtime flag (2019-20 game 22, period 5, 84-69 with 0:59 left) is a 15-point margin in overtime, more likely a feed quirk than a real overtime blowout; it covers under a minute.
- The 19 games won by the side that trailed at the flag (1.1% of flagged games) look like real comebacks: the score just before the flag and the final score are consistent.
  Most were flagged in the 3rd quarter at 15 to 21 points down, for example 2024-25 game 29 (52-31 early in the
  3rd, lost 82-85). The model is overconfident in its tails. Under 0.5% at the flag means at most about 8 such games, not 19.
  The spec chose this cutoff knowing that ("hence strict").

## Minute-only clocks (2007-08 to 2010-11)

The feed for these seasons recorded whole minutes only. The garbage-time check reads the clock the same way the stint
code does (no interpolation, unlike Big Moments), so the start of garbage time can be off by up to a minute.
Shares for these seasons (9.7% to 10.7%) are in line with later seasons.

## Impact constants

| | Before | After |
|---|---:|---:|
| Alpha | 3000.0 | 3000.0 |
| Replacement, measured | -0.142 | -0.182 |
| Replacement, used | -2.0 | -2.0 |
| Points per win | 32.817 | 32.828 |
| R² (points per win) | 0.8693 | 0.8697 |
| Team-seasons fitted | 412 | 412 |
| Current-season minimum possessions | 237 | 237 |

## Career top 20 (wins added)

| # | Before | Wins | Rating | After | Wins | Rating |
|---:|---|---:|---:|---|---:|---:|
| 1 | Walter Tavares | 24.54 | +4.02 | Walter Tavares | 21.68 | +3.79 |
| 2 | Mike James | 23.5 | +2.11 | Mike James | 20.36 | +1.87 |
| 3 | Kostas Sloukas | 23.17 | +2.06 | Kostas Sloukas | 20.31 | +1.92 |
| 4 | Nikola Mirotic | 22.98 | +3.60 | Jan Vesely | 20.07 | +2.24 |
| 5 | Jan Vesely | 22.2 | +2.35 | Nando De Colo | 20.03 | +2.56 |
| 6 | Nando De Colo | 21.78 | +2.58 | Nikola Mirotic | 19.47 | +3.27 |
| 7 | Sergio Llull | 21.17 | +1.83 | Sergio Llull | 18.6 | +1.77 |
| 8 | Milos Teodosic | 20.37 | +3.02 | Milos Teodosic | 18.23 | +2.97 |
| 9 | Sasha Vezenkov | 19.29 | +2.89 | Sasha Vezenkov | 17.74 | +3.00 |
| 10 | Nick Calathes | 18.58 | +1.44 | Kyle Hines | 16.49 | +1.91 |
| 11 | Facundo Campazzo | 17.94 | +3.39 | Nick Calathes | 15.95 | +1.22 |
| 12 | Kyle Hines | 17.89 | +1.84 | Facundo Campazzo | 15.84 | +3.21 |
| 13 | Rudy Fernandez | 17.44 | +2.59 | Rudy Fernandez | 15.74 | +2.60 |
| 14 | Shane Larkin | 17.37 | +2.24 | Kostas Papanikolaou | 15.6 | +1.41 |
| 15 | Vassilis Spanoulis | 17.07 | +1.73 | Vassilis Spanoulis | 15.21 | +1.60 |
| 16 | Kostas Papanikolaou | 16.86 | +1.31 | Nikola Kalinic | 15.16 | +1.30 |
| 17 | Sergio Rodriguez | 16.76 | +1.90 | Sergio Rodriguez | 14.78 | +1.90 |
| 18 | Vasilije Micic | 15.73 | +1.87 | Shane Larkin | 14.55 | +1.94 |
| 19 | Nikola Kalinic | 15.73 | +1.17 | Vasilije Micic | 14.31 | +1.82 |
| 20 | Marko Guduric | 15.53 | +2.14 | Nicolo Melli | 13.8 | +1.22 |

## 10 biggest career movers (career rating, players ranked before and after)

Career rating = possession-weighted mean of the player's single-season ratings (the `rapm` field `build_impact.py` writes per career); rank is by wins added among players with enough qualified seasons. (Read from `build_impact.py`; the original script was not kept.)

| Player | Rating before | After | Change | Rank before | After | Wins before | After |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nikolaos Rogkavopoulos | +1.79 | +1.16 | -0.64 | 283 | 319 | 3.21 | 2.24 |
| Chuck Eidson | +1.68 | +1.04 | -0.64 | 211 | 244 | 4.27 | 3.22 |
| Rokas Giedraitis | +0.90 | +0.31 | -0.59 | 89 | 128 | 7.56 | 5.27 |
| Pierria Henry | +1.93 | +1.35 | -0.57 | 143 | 181 | 5.62 | 4.27 |
| Linas Kleiza | +0.98 | +0.47 | -0.51 | 327 | 344 | 2.63 | 1.94 |
| Alex Abrines | +2.21 | +1.71 | -0.50 | 49 | 57 | 10.39 | 8.3 |
| Tyrese Rice | +1.04 | +0.55 | -0.49 | 198 | 228 | 4.44 | 3.38 |
| Marcus Brown | +1.55 | +1.09 | -0.46 | 303 | 313 | 2.91 | 2.31 |
| Usman Garuba | -0.20 | -0.65 | -0.45 | 406 | 387 | 1.62 | 1.07 |
| Theodoros Papaloukas | +1.81 | +1.38 | -0.43 | 208 | 229 | 4.32 | 3.37 |

## 10 biggest single-season movers (qualified before and after)

| Player | Season | Team | Rating before | After | Change | Poss before | After |
|---|---|---|---:|---:|---:|---:|---:|
| Konstantinos Mitoglou | 2024-25 | PAN | +1.43 | -0.36 | -1.79 | 1130 | 932 |
| Talen Horton Tucker | 2025-26 | ULK | +4.28 | +2.81 | -1.47 | 1778 | 1567 |
| Collin Malcolm | 2026-27 | IST | +0.19 | +1.49 | +1.30 | 775 | 682 |
| Deividas Sirvydis | 2024-25 | ZAL | +0.88 | -0.38 | -1.26 | 972 | 889 |
| Lorenzo Brown | 2024-25 | PAN | -0.35 | -1.58 | -1.23 | 1045 | 887 |
| Markus Howard | 2024-25 | BAS | +0.30 | -0.92 | -1.22 | 1284 | 1118 |
| Andrea Cinciarini | 2016-17 | MIL | -1.26 | -2.47 | -1.21 | 773 | 647 |
| Michael Roll | 2017-18 | TEL | -2.06 | -0.85 | +1.21 | 1334 | 1256 |
| Jonas Mattisseck | 2020-21 | BER | +0.04 | -1.16 | -1.20 | 783 | 691 |
| Guy Pnini | 2010-11 | TEL | +2.57 | +1.39 | -1.18 | 749 | 604 |

## Current-season RAPM top 10 (after round 18)

| # | Before | RAPM | After | RAPM |
|---:|---|---:|---|---:|
| 1 | Theo Maledon (MAD) | +4.43 | Tj Shorts (PAM) | +3.92 |
| 2 | Evan Fournier (OLY) | +4.01 | Theo Maledon (MAD) | +3.73 |
| 3 | Sasha Vezenkov (OLY) | +3.87 | Nadir Hifi (PRS) | +3.43 |
| 4 | Tj Shorts (PAM) | +3.81 | Sasha Vezenkov (OLY) | +3.14 |
| 5 | Nadir Hifi (PRS) | +3.77 | Armoni Brooks (PAM) | +3.14 |
| 6 | Kameron Taylor (PAM) | +3.43 | Zach Leday (HTA) | +2.86 |
| 7 | Armoni Brooks (PAM) | +3.07 | Evan Fournier (OLY) | +2.83 |
| 8 | Aliou Diarra (VIR) | +2.94 | Kameron Taylor (PAM) | +2.78 |
| 9 | Jean Montero (OLY) | +2.90 | Aliou Diarra (VIR) | +2.70 |
| 10 | Zach Leday (HTA) | +2.87 | Talen Horton Tucker (ULK) | +2.59 |

Rated players: 246 before, 246 after. Dropped: none. Added: none.

## Players who drop out of the qualified sets

Single season: 3235 qualified player-seasons before, 2961 after; 274 drop out.

- **2007-08**: Arvydas Macijauskas (OLY, 533→444), Ermal Kuqo (IST, 583→497), Matt Nielsen (LIE, 558→471), German Gabriel (MAL, 531→420), Simas Jasaitis (BAS, 548→463), Tre Kelley (CIB, 604→464), Sani Becirovic (PAN, 542→493), Bojan Popovic (MAL, 553→420), Marcus Fizer (TEL, 502→463), Daniel Santiago (MAL, 529→461), Omer Faruk Asik (ULK, 527→444), Tomas Van Den Spiegel (SOP, 546→492), Dewarick Spencer (VIR, 573→494), Georgios Kalaitzis (ARI, 529→461), Demos Dikoudis (PAN, 522→468), Derrick Sharp (TEL, 547→468), Raviv Limonad (LEM, 586→474), Demond Greene (BAM, 509→473), Alain Koffi (LEM, 507→435), Ender Arslan (IST, 574→486), Marin Rozic (CIB, 560→399), Ronell Taylor (LJU, 524→455), Guilherme Giovannoni (VIR, 536→447), Sam Hoskin (CIB, 634→495), Robert Garrett (BAM, 537→446)
- **2008-09**: Viktor Khryapa (CSK, 572→488), Oguz Savas (ULK, 517→498), Roger Grimau (BAR, 616→495), Lubos Barton (BAR, 550→464), Paulius Jankunas (ZAL, 540→468), Dewarick Spencer (LEM, 504→479), Nikos Zisis (CSK, 508→394), Jared Homan (CIB, 504→454), Dainius Salenga (ZAL, 503→400), Jonas Maciulis (ZAL, 564→467), Lamayne Wilson (NAN, 517→453), Brandon Jennings (ROM, 539→434), Koko Archibong (SOP, 516→488), Aaron Miles (NIO, 548→461)
- **2009-10**: Nikola Vujcic (OLY, 560→427), Boniface Ndong (BAR, 537→445), Vitaly Fridzon (KHI, 518→444), Raul Lopez (KHI, 509→447), Travis Watson (ZAL, 564→498), Martynas Gecevicius (LIE, 557→460), Ibrahim Jaaber (ROM, 512→442), Adam Hrycaniuk (SOP, 500→465), Aleksandar Rasic (PAR, 526→470), Morris Finley (MIL, 527→461), Slavko Vranes (PAR, 518→466), Arturas Jomantas (LIE, 517→436), Kennedy Winston (ROM, 531→457), Yotam Halperin (OLY, 525→459), Vedran Vukusic (CIB, 507→480), Leon Radosevic (CIB, 501→474), Mirza Begic (ZAL, 549→471), Mindaugas Lukauskis (ASV, 519→498), Bojan Bogdanovic (CIB, 564→486), Martynas Pocius (ZAL, 543→462)
- **2010-11**: Ioannis Bourousis (OLY, 530→451), Bo Mccalebb (SIE, 546→460), Keith Langford (KHI, 538→496), Roko Ukic (ULK, 520→475), Loukas Mavrokefalides (OLY, 553→491), Ali Traore (ROM, 529→453), Sergio Rodriguez (MAD, 510→457), Mantas Kalnietis (ZAL, 527→477), Marco Carraretto (SIE, 502→414), Luigi Datome (ROM, 551→480), Richard Hendrix (TEL, 526→411), David Hawkins (MIL, 511→466), Malik Hairston (SIE, 511→435), Morris Finley (MIL, 509→474), Sammy Mejia (CHO, 554→499), Darjus Lavrinovic (ULK, 502→451), Victor Sada (BAR, 527→471), Omer Onan (ULK, 542→479), Stefano Mancinelli (MIL, 525→495), Nathan Jawai (PAR, 567→495), J.R. Holden (CSK, 510→478), Saul Blanco (MAL, 529→479), Charles Smith (ROM, 517→450), Rok Stipcevic (CIB, 510→440)
- **2011-12**: Sergio Rodriguez (MAD, 559→465), Andrey Vorontsevich (CSK, 561→422), Malik Hairston (MIL, 522→483), Steven Smith (PAN, 519→466), Adrien Moerman (NAN, 561→450), Milan Macvan (PAR, 555→476), Emir Preldzic (ULK, 541→489), Felipe Reyes (MAD, 511→440), Stanko Barac (IST, 531→483), Preston Shumpert (GAL, 554→498), Jorge Garbajosa (MAL, 517→475), Ender Arslan (GAL, 510→451), Ksistof Lavrinovic (SIE, 518→407), Dragan Milosavljevic (PAR, 509→437), Axel Hervelle (BIL, 509→440), Donatas Motiejunas (SOP, 540→451), Carlos Suarez (MAD, 509→458), Martynas Gecevicius (OLY, 506→430), Jamal Shuler (NAN, 536→470), Sinan Guler (IST, 532→430)
- **2012-13**: Mindaugas Kuzminskas (ZAL, 561→491), Oguz Savas (ULK, 546→488), Tibor Pleiss (BAS, 577→448), Ibrahim Jaaber (ZAL, 501→478), Mickael Gelabale (CED, 515→442), Guy Pnini (TEL, 540→460), Lukasz Koszarek (SOP, 532→441), Mario Delas (ZAL, 515→439), Cevher Ozer (BES, 534→456), Jekel Foster (BER, 508→451), Drew Gordon (PAR, 502→469), Bracey Wright (CED, 518→466), Derrick Byars (BER, 575→495)
- **2013-14**: Walter Hodge (BAS, 564→478), Chevon Troutman (MUN, 598→450), Yassin Idbihi (MUN, 554→470), Melih Mahmutoglu (ULK, 548→445), Darjus Lavrinovic (NIK, 538→462), Boris Savovic (MUN, 509→489), Sinan Guler (GAL, 553→435), Dajuan Summers (NIK, 514→424), Tadas Klimavicius (ZAL, 548→471), Djordje Gagic (PAR, 602→482), Kerem Gonlum (IST, 540→479)
- **2014-15**: Bostjan Nachbar (BAR, 525→472), Demetris Nichols (CSK, 603→458), Loukas Mavrokefalidis (PAN, 519→442), Marcus Slaughter (MAD, 585→457), Maciej Lampe (BAR, 536→497), Deividas Gailius (KLA, 504→418), Arturas Gudaitis (ZAL, 526→455), Kostas Kaimakoglou (UNK, 508→481), Niels Giffey (BER, 605→493), Luka Zoric (ULK, 522→465), Demarcus Nelson (PAN, 564→494), Janis Blums (PAN, 559→453), Akeem Vargas (BER, 533→397)
- **2015-16**: Richard Hendrix (MAL, 556→476), Patrick Heckmann (BAM, 528→429), Matt Janning (TIV, 531→481), Leon Radosevic (BAM, 600→479), Davis Bertans (BAS, 550→486), Jamar Smith (MAL, 538→446), Nemanja Dangubic (RED, 545→487), Lukas Lekavicius (ZAL, 541→397), Taylor Rochestie (TEL, 528→445), Rudy Fernandez (MAD, 587→492), Demetris Nichols (CSK, 521→455), Karlo Zganec (CED, 533→457), Samardo Samuels (BAR, 596→476), Heiko Schaffartzik (LMG, 514→471), Alberto Diaz (MAL, 565→478), Andres Nocioni (MAD, 603→482)
- **2016-17**: Maodo Lo (BAM, 503→437), Coty Clarke (UNK, 515→481), Emir Preldzic (GAL, 524→462), Patric Young (OLY, 509→426), Deon Thompson (GAL, 529→437), Furkan Aldemir (DAR, 520→487)
- **2017-18**: Mike James (PAN, 555→454), Patricio Garino (BAS, 605→487), Lucca Staiger (BAM, 504→421), Kevin Seraphin (BAR, 512→461), Luca Vildoza (BAS, 581→459), Stefan Jankovic (RED, 575→480), Daniel Diez (MAL, 540→455), Rakim Sanders (BAR, 502→481)
- **2018-19**: Jaka Blazic (BAR, 604→465), John Dibartolomeo (TEL, 539→447), Anthony Gill (KHI, 550→478), Devin Booker (MUN, 559→491), Erick Green (ULK, 594→494), Georgios Papagiannis (PAN, 573→486), Dogus Ozdemiroglu (DAR, 594→456), Goga Bitadze (BUD, 523→494), Suad Sehovic (BUD, 546→477), Sasha Vezenkov (OLY, 519→403), Ahmet Duverioglu (ULK, 567→490), Stephane Lasme (PAN, 512→491), Filip Barovic (BUD, 579→485), Vangelis Mantzaris (OLY, 573→474), Axel Toupane (OLY, 636→497), Petar Popovic (BUD, 506→369), Muhammed Baygul (DAR, 537→447)
- **2019-20**: Nate Wolters (TEL, 529→449), Mike Tobey (PAM, 562→491), Antonios Koniaris (OLY, 561→490), Sam Van Rossom (PAM, 518→470), Nicolas Laprovittola (MAD, 558→480), Ali Muhammed (ULK, 553→481), Jaycee Carroll (MAD, 537→490), Tyler Cavanaugh (BER, 536→461), Sasha Vezenkov (OLY, 635→483), Chris Kramer (KHI, 563→463), Amine Noua (ASV, 616→498), Sergey Karasev (KHI, 506→430), Taylor Rochestie (OLY, 536→466), Ilimane Diop (BAS, 517→438), Nemanja Nedovic (MIL, 500→481), Jacob Wiley (PAN, 516→487), Ron Baker (CSK, 535→480), Ognjen Dobric (RED, 575→486)
- **2020-21**: Iffe Lundberg (CSK, 542→495), Tibor Pleiss (IST, 500→452), Nihad Dedovic (MUN, 536→482), Duop Reath (RED, 535→439), Leandro Bolmaro (BAR, 523→432), Marcus Franklee Foster (PAN, 505→444)
- **2021-22**: Brock Motum (MCO, 501→410), Nikola Milutinov (CSK, 528→474), Sehmus Hazer (ULK, 536→456), Livio Jean-Charles (OLY, 548→427), Jeffery Taylor (MAD, 522→435), Georgios Printezis (OLY, 584→471), Mantas Kalnietis (ZAL, 530→474), Vanja Marinkovic (BAS, 608→465), Kendrick Perry (PAN, 560→486), Jarrell Brantley (UNK, 530→427)
- **2022-23**: Shabazz Napier (MIL, 515→453), Pierria Henry (BAS, 572→468), Giampaolo Ricci (MIL, 519→464), Oscar Da Silva (BAR, 559→495), Antoine Diot (ASV, 536→473), Kyle Kuric (BAR, 512→424), Uros Trifunovic (PAR, 529→458), Steven Enoch (BAS, 556→488)
- **2023-24**: Edmond Sumner (ZAL, 543→467), Mike Tobey (RED, 562→496), Alberto Abalde (MAD, 506→461), Rudy Fernandez (MAD, 630→499), Ognjen Jaramaz (PAR, 504→443), Boubacar Toure (PAM, 503→491), Ignas Brazdeikis (OLY, 500→438), Martin Hermannsson (BER, 513→471), Kevin Pangos (PAM, 501→465), Jonas Mattisseck (BER, 574→449)
- **2024-25**: Elias Harris (MUN, 508→422), Derek Willis (IST, 541→480), Mike Daum (RED, 504→441), Dyshawn Pierre (ULK, 513→461), Luka Mitrovic (RED, 555→493), Mbaye Ndiaye (ASV, 503→478), Tarik Black (ASV, 514→476), Ognjen Dobric (RED, 533→476), Ioannis Papapetrou (PAN, 502→439), Marial Shayok (TEL, 570→485), Edwin Jackson (ASV, 591→491)
- **2025-26**: Tonye Jekiri (PAR, 514→492), Terry Tarpey (MCO, 513→339), Hamidou Diallo (BAS, 545→488), Shaquielle Mckissic (OLY, 575→498), Aliou Diarra (VIR, 506→432), Onuralp Bitim (ULK, 551→486), Jabari Parker (PAR, 521→439), Juhann Begarin (MCO, 589→467), Dejan Davidovac (RED, 562→483), Kenan Kamenjas (DUB, 526→464)
- **2026-27**: Jean Montero (OLY, 284→226), Ousmane Diop (MIL, 246→235), Johnny Juzang (ULK, 307→205), Konstantinos Mitoglou (PAN, 266→214), Dejan Davidovac (RED, 298→233), Kenan Kamenjas (BAS, 241→224), Nick Smith Jr (MAD, 312→227), Iffe Lundberg (TEL, 254→232), Ignas Sargiunas (ULK, 290→199), Jacob Toppin (HTA, 242→215), David Lighty (ASV, 329→236), Yves Pons (ASV, 240→192), Omari Moore (PAM, 247→199), Tj Leaf (TEL, 254→179)

3-season windows: 217 player-windows drop out.

- **2008-09**: Ioannis Bourousis (1549→1369), Erazem Lorbek (1516→1351), Sarunas Jasikevicius (1588→1460), Sergi Vidal (1605→1349), Ksistof Lavrinovic (1575→1369), Mike Batiste (1631→1477), Andre Hutson (1630→1434), Drew Nicholas (1670→1454), Davor Kus (1530→1316), Zoran Planinic (1599→1393), Benjamin Eze (1609→1471), Jonas Maciulis (1551→1349), David Bluthenthal (1509→1407), Hollis Price (1519→1371)
- **2009-10**: Boniface Ndong (1663→1452), Ronnie Burrell (1634→1475), Lior Eliyahu (1513→1334), Dainius Salenga (1652→1398), Nikos Zisis (1575→1328), Sani Becirovic (1523→1403), Carlos Cabezas (1665→1468), Panagiotis Vasilopoulos (1500→1300), Marin Rozic (1529→1266)
- **2010-11**: Stanko Barac (1505→1303), Marcelinho Huertas (1556→1383), Ricky Rubio (1620→1498), Robertas Javtokas (1558→1435), Dusan Kecman (1668→1468), Jaka Lakovic (1502→1329), Lawrence Roberts (1506→1425), Nikos Zisis (1761→1421), Vlado Ilievski (1517→1408), Carlos Jimenez (1653→1468), Victor Sada (1502→1320), Yotam Halperin (1679→1494), Zoran Planinic (1641→1448), Dainius Salenga (1601→1372), Milenko Tepic (1586→1434), Roger Grimau (1582→1333), Charles Smith (1659→1493), Marcus Brown (1608→1470), Georgios Printezis (1506→1341)
- **2011-12**: David Moss (1601→1442), Henry Domercant (1515→1428), Georgios Printezis (1617→1416), Jaka Lakovic (1560→1382), Kelly Mccarty (1538→1371), Guy Pnini (1683→1433), Felipe Reyes (1512→1411), Fran Vazquez (1631→1496), Ioannis Bourousis (1592→1433), Theodoros Papaloukas (1693→1453), Marko Tomas (1530→1406), Berni Rodriguez (1639→1438), Saso Ozbolt (1596→1444)
- **2012-13**: Rudy Fernandez (1593→1475), Jaycee Carroll (1724→1471), Sasha Kaun (1510→1363), Bobby Brown (1612→1410), Darjus Lavrinovic (1512→1312), Krunoslav Simon (1501→1404), Kerem Gonlum (1608→1441), Brad Oleson (1663→1464), Omer Onan (1687→1480), Guy Pnini (1693→1387), Nihad Djedovic (1641→1423), Malik Hairston (1570→1430), Vlado Ilievski (1523→1342), Drew Nicholas (1531→1438)
- **2013-14**: Zoran Dragic (1504→1399), Andrey Vorontsevich (1539→1290), Joffrey Lauvergne (1517→1304), Darjus Lavrinovic (1549→1324), Shawn James (1654→1479), Maciej Lampe (1670→1447), Fabien Causeur (1709→1447), Gasper Vidmar (1532→1448), Henry Domercant (1635→1498), Zoran Erceg (1514→1379), Heiko Schaffartzik (1512→1301), Kerem Gonlum (1503→1315)
- **2014-15**: Andrew Goudelock (1510→1350), Boban Marjanovic (1537→1390), Ryan Toolson (1516→1415), Brent Petway (1556→1463), Romain Sato (1521→1276), Guy Pnini (1558→1343), Kostas Vasileiadis (1529→1350)
- **2015-16**: Stefan Jovic (1580→1438), Miro Bilan (1568→1409), Mike James (1717→1488), Zoran Dragic (1617→1459), Richard Hendrix (1526→1376), Manuchar Markoishvili (1505→1329), Matt Janning (1578→1477), Davis Bertans (1579→1444), Trey Thompkins (1532→1374), Alex Renfroe (1549→1361), Ender Arslan (1730→1493), Victor Khryapa (1606→1435), Vladimir Stimac (1601→1438), Kerem Gonlum (1508→1268), Luka Zoric (1706→1454)
- **2016-17**: Luka Doncic (1520→1326), Rodrigue Beaubois (1542→1297), Krunoslav Simon (1556→1417), Mantas Kalnietis (1535→1390), Marko Guduric (1637→1413), Sylven Landesberg (1683→1490), Jeffery Taylor (1514→1293), Pero Antic (1518→1356), Semen Antonov (1539→1420), Zoran Dragic (1569→1400), Marcus Slaughter (1622→1420), Andres Nocioni (1737→1429), Renaldas Seibutis (1504→1385)
- **2017-18**: Vladimir Stimac (1604→1377), Andrea Cinciarini (1672→1437), Sasha Vezenkov (1545→1417), Ilimane Diop (1671→1423), Rakim Sanders (1523→1396), Alberto Diaz (1541→1373), Justin Doellman (1738→1491), Birkan Batuk (1648→1497)
- **2018-19**: Edwin Jackson (1578→1415), Dogus Balbay (1615→1425), Coty Clarke (1564→1390), Andrea Cinciarini (1644→1431), Axel Toupane (1537→1303), Semen Antonov (1555→1396)
- **2019-20**: Nate Wolters (1631→1496), Vladimir Stimac (1613→1387), Yovel Zoosman (1746→1448), Ilimane Diop (1581→1275), Sergey Monia (1611→1449)
- **2020-21**: Klemen Prepelic (1514→1379), Rolands Smits (1712→1400), Shaquielle Mckissic (1520→1467), Mike Tobey (1649→1465), Dyshawn Pierre (1533→1361), Augustine Rubit (1712→1467), Peyton Siva (1659→1497), Antoine Diot (1614→1386), Jayson Granger (1562→1415), Nicolas Laprovittola (1567→1368), Guillem Vives (1522→1413), Greg Monroe (1540→1424), Tarik Black (1672→1486), Ognjen Dobric (1615→1366), Thomas Heurtel (1659→1397), Malcolm Thomas (1567→1482)
- **2021-22**: Leo Westermann (1598→1378), Anthony Randolph (1539→1425), Vanja Marinkovic (1692→1496), William Howard (1530→1420), Leon Radosevic (1649→1481), Tadas Sedekerskis (1783→1397), Matthew Strazel (1648→1465)
- **2022-23**: Darius Thompson (1650→1491), Tomas Satoransky (1502→1422), Ismael Bako (1625→1434), Danilo Andjusic (1515→1302), Nigel Williams-Goss (1571→1381), Ognjen Jaramaz (1665→1478), Matthew Strazel (1623→1468), Eleftherios Bochoridis (1637→1380), Joffrey Lauvergne (1592→1448), Steven Enoch (1691→1408)
- **2023-24**: Jabari Parker (1633→1477), Shabazz Napier (1661→1494), Matt Thomas (1523→1441), Gabriele Procida (1534→1328), Yam Madar (1616→1396), Matthew Strazel (1522→1362), Stefano Tonut (1531→1357), Stefan Lazarevic (1576→1453), Freddie Gillespie (1501→1380), Victor Claver (1515→1449), Giampaolo Ricci (1538→1366), Josep Puerto (1518→1376), Jonas Mattisseck (1561→1321)
- **2024-25**: Carlik Jones (1605→1484), Trent Forrest (1504→1316), Dan Oturu (1693→1498), Niccolo Mannion (1740→1438), Martin Hermannsson (1518→1404), Giampaolo Ricci (1624→1376), Derek Willis (1572→1351), Petr Cornelie (1628→1391), Jake Cohen (1659→1496), Ognjen Jaramaz (1582→1349), Yam Madar (1736→1465), Lukas Lekavicius (1665→1470), Jonas Mattisseck (1668→1382)
- **2025-26**: Trey Lyles (1649→1395), Jean Montero (1621→1477), Dwayne Bacon (1514→1409), Brancou Badio (1537→1396), Sebastian Herrera (1554→1411), Usman Garuba (1564→1333), Quinn Ellis (1639→1457), William Rayman (1552→1354), David Mccormack (1605→1493), Deividas Sirvydis (1568→1407), Awudu Abass (1612→1424)
- **2026-27**: Jared Butler (1591→1379), Kamar Baldwin (1526→1384), Braxton Key (1516→1340), Josh Nebo (1584→1425), Mamadi Diakite (1657→1496), Deividas Sirvydis (1647→1473), Derek Willis (1523→1353), Niels Giffey (1673→1443), William Rayman (1663→1434), Omari Moore (1660→1468), Jeremy Morgan (1537→1444), Josep Puerto (1584→1396)

Career list (3+ qualifying seasons): 446 players before, 407 after. Dropped: Amine Noua (rank 407), Anthony Gill (rank 309), Antoine Diot (rank 416), Axel Hervelle (rank 401), Boniface Ndong (rank 253), Bostjan Nachbar (rank 265), Charles Smith (rank 352), Daniel Diez (rank 429), Darjus Lavrinovic (rank 292), Davis Bertans (rank 284), Demetris Nichols (rank 399), Deon Thompson (rank 354), Derek Willis (rank 335), Dragan Milosavljevic (rank 436), Ender Arslan (rank 380), Erick Green (rank 328), Heiko Schaffartzik (rank 420), Ibrahim Jaaber (rank 384), Ilimane Diop (rank 320), Jabari Parker (rank 228), Livio Jean-Charles (rank 422), Malik Hairston (rank 394), Martynas Gecevicius (rank 391), Mike Tobey (rank 337), Milan Macvan (rank 387), Mirza Begic (rank 359), Ognjen Jaramaz (rank 421), Oguz Savas (rank 270), Omer Onan (rank 342), Raul Lopez (rank 370), Richard Hendrix (rank 276), Sam Van Rossom (rank 377), Samardo Samuels (rank 404), Shabazz Napier (rank 362), Sinan Guler (rank 332), Stanko Barac (rank 304), Tarik Black (rank 301), Taylor Rochestie (rank 275), Yotam Halperin (rank 310). Added: none.

## Lineups: qualified units per season

| Season | 5-man before | After | Pairs before | After |
|---|---:|---:|---:|---:|
| 2007-08 | 33 | 26 | 779 | 691 |
| 2008-09 | 27 | 22 | 638 | 576 |
| 2009-10 | 29 | 26 | 619 | 546 |
| 2010-11 | 24 | 21 | 654 | 578 |
| 2011-12 | 18 | 15 | 694 | 616 |
| 2012-13 | 44 | 39 | 801 | 749 |
| 2013-14 | 38 | 33 | 801 | 713 |
| 2014-15 | 41 | 36 | 807 | 750 |
| 2015-16 | 38 | 33 | 833 | 747 |
| 2016-17 | 46 | 40 | 770 | 734 |
| 2017-18 | 35 | 30 | 784 | 730 |
| 2018-19 | 50 | 44 | 809 | 757 |
| 2019-20 | 29 | 27 | 882 | 803 |
| 2020-21 | 55 | 49 | 979 | 918 |
| 2021-22 | 38 | 35 | 910 | 843 |
| 2022-23 | 52 | 51 | 1003 | 940 |
| 2023-24 | 53 | 45 | 993 | 928 |
| 2024-25 | 47 | 44 | 988 | 931 |
| 2025-26 | 62 | 55 | 1200 | 1136 |
| 2026-27 | 11 | 11 | 710 | 614 |
| All | 770 | 682 | 16654 | 15300 |

## Notes

- Wins added counts only non-garbage possessions, so totals fall about 12% (median career change in the top 100:
  -12%). Ratings change much less: the career top 20 keeps 19 of its 20 players.
- Alpha (3000) and the replacement level used (-2.0) did not change. Points per win moved from 32.817 to 32.828.
- Possession minimums keep their numbers, so 274 player-seasons (8.5%), 217 3-season windows and 39 career-list
  players drop out. All were near the line before.
- This season's RAPM rates the same 246 players (its minimum is official minutes, which do not change).
