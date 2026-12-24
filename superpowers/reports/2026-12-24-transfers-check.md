# Transfers: 60 random moves checked against independent reports (2026-12-24)

**Result: 58 right, 2 wrong, 0 without a report.** More than three wrong would have meant a fix and a new sample;
there were two, so there was no redraw. Both wrong rows are corrected.

| | checked | right | wrong | no report |
|---|---|---|---|---|
| Arrivals (`in`) | 30 | 28 | 2 | 0 |
| Departures (`out`) | 30 | 30 | 0 | 0 |
| All | 60 | 58 | 2 | 0 |

## Method

- **Population:** rows of `docs/data/transfers/{S}.json` with 5+ games whose other club is outside the EuroLeague that season and named
  (1,552 arrivals, 1,265 departures, `left` included).
- **Sample:** `random.Random(20261224)`, 30 arrivals and 30 departures, 8 / 8 / 7 / 7 from 2008-11, 2012-15, 2016-20 and 2021 on,
  drawn once and saved before anything was looked up. No row was swapped.
- **Evidence:** web search with Wikipedia and the league's own sites blocked. Right = a report names our club as the one the player came
  from (arrivals) or went to (departures) around that time; a sponsor name, a rename or a loan counts. Wrong = another club, or a club in
  between that we left out. Each link is marked with its kind.
- **Limits:** many pages refuse automated reading, so most verdicts rest on the search tool's extract of the linked page, not on a full
  reading of it. 13 of the 60 rest on a statistics page or roster list rather than on news or an announcement. The check is of the club
  only, not of the date or the "during the season" mark.
- **Looked up twice:** every row was looked up a second time by a different checker (16 in the task's review, 43 in a second pass; row 10
  was already wrong). What changed: row 16 went from right to wrong, the links of rows 23, 35, 41 and 42 were replaced because they did not
  support their rows, and rows 22 and 55 got the notes below. A very short spell could still be hidden.

## A club in between

A player counts as having been at a club once he joined it; a training camp counts (Bacon, Jaaber, Exum), and so does Ponitka's contract in
Reggio Emilia. A trade that held his contract for days does not (Milwaukee for Hayes-Davis, Detroit and Chicago for Saric, Toronto for
Vezenkov), and neither does a deal ended before he joined (Will Thomas with UNICS).

- **Row 55** stays right, but: Alpha Diallo had agreed a deal with Dubai Basketball in summer 2026 and used its NBA opt-out before joining
  ([Basketnews](https://basketnews.com/news-251908-alpha-diallo-walked-away-from-millions-in-europe-to-sign-with-nuggets.html),
  [Hoops Rumors](https://www.hoopsrumors.com/2026/07/nuggets-showing-strong-interest-in-alpha-diallo.html)). Counting it as wrong would
  make 57 right and 3 wrong, still within the limit of three.
- **Row 22:** Kyle Wiltjer also had a Raptors camp deal (waived 7 October 2017) before Raptors 905, which is their own G League side.
- **Rows 2, 34 and 40** (Valanciunas, Van Den Spiegel, Samardziski) were moves made during the season before the one we list.

## The 60

| # | side | player | season | our club | our other club | the report's club | source | verdict |
|---|---|---|---|---|---|---|---|---|
| 1 | in | Jan Vesely | 2008-09 | Partizan | Slovan Ljubljana | Slovan Ljubljana | [news](https://www.24ur.com/sport/kosarka/vesely-v-partizan.html) | right |
| 2 | in | Jonas Valanciunas | 2010-11 | Lietuvos Rytas | Perlas Vilnius | Perlas Vilnius | [news](https://www.fiba.basketball/en/news/ltu-busy-times-for-valanciunas-videos) | right |
| 3 | in | Richard Hendrix | 2010-11 | Maccabi Tel Aviv | CB Granada | CB Granada | [statistics page](https://basketball.eurobasket.com/team/Maccabi-Playtika-Tel-Aviv/159/Roster/2010) | right |
| 4 | in | Nicolas Batum | 2011-12 | SLUC Nancy | Portland Trail Blazers | Portland Trail Blazers | [news](https://www.oregonlive.com/blazers/2011/11/trail_blazers_forward_nicolas_1.html) | right |
| 5 | in | Xavier Rabaseda | 2011-12 | FC Barcelona | Fuenlabrada | Fuenlabrada (loan) | [news](https://www.altaspulsaciones.com/mercado-acb-basile-renueva-barcelona-cede-rabaseda-fuenlabrada-herrmann-deja-caja-laboral.html) | right |
| 6 | in | Marius Petravicius | 2009-10 | EA7 Milan | Lietuvos Rytas | Lietuvos Rytas | [news](https://thehoop.blogspot.com/2009/06/olimpia-milano-to-sign-petravicius-for.html) | right |
| 7 | in | Rawle Marshall | 2008-09 | Cibona Zagreb | Hemofarm Vrsac | Hemofarm Vrsac | [statistics page](https://www.basketball-reference.com/international/players/rawle-marshall-1.html) | right |
| 8 | in | Doron Perkins | 2009-10 | Maccabi Tel Aviv | Maccabi Haifa | Maccabi Haifa | [club announcement](https://maccabi.co.il/en/doron-perkins-inked-by-maccabi-mekel-returns-to-the-team/) | right |
| 9 | in | Daniel Diez | 2015-16 | Unicaja Malaga | Gipuzkoa | Gipuzkoa Basket | [club page](https://www.unicajabaloncesto.com/historia/resumen/temporada/39) | right |
| 10 | in | Romeo Travis | 2015-16 | Strasbourg | Krasny Oktyabr Volgograd | Alaska Aces (Philippines, April-July 2015), after Krasny Oktyabr | [news](https://sports.inquirer.net/186674/alaska-import-romeo-travis-beats-az-reid-for-best-import-award) | wrong |
| 11 | in | Trey Thompkins | 2014-15 | Nizhny Novgorod | Los Angeles Clippers | Los Angeles Clippers (no club in 2013-14) | [statistics page](https://www.shamsports.com/players/trey-thompkins) | right |
| 12 | in | Matt Janning | 2012-13 | Montepaschi Siena | Casale Monferrato | Casale Monferrato | [club archive](https://menssanabasket.it/giocatori/matt-janning/) | right |
| 13 | in | Andrew James Ogilvy | 2012-13 | Brose Bamberg | Valencia Basket | Valencia | [news](https://www.schwaebische.de/sport/ueberregionaler-sport_artikel,-bamberg-holt-center-ogilvy-aus-valencia-_arid,5299901.html) | right |
| 14 | in | Brian Randle | 2014-15 | Maccabi Tel Aviv | Maccabi Haifa | Maccabi Haifa | [club announcement](https://www.maccabi.co.il/News.asp?id=4440&lang=en) | right |
| 15 | in | Matt Walsh | 2012-13 | Brose Bamberg | Charleroi | Spirou Charleroi | [club announcement](https://www.wiesentbote.de/2013/02/21/brose-baskets-matt-walsh-verstaerkt-die-brose-baskets/) | right |
| 16 | in | Ibrahim Jaaber | 2012-13 | Zalgiris | EA7 Milan | Houston Rockets (signed and waived in December 2011), after Olimpia Milano | [statistics page](https://basketball.realgm.com/player/Ibrahim-Jaaber/Summary/1741) | wrong |
| 17 | in | Victor Rudd | 2016-17 | Maccabi Tel Aviv | Nizhny Novgorod | Nizhny Novgorod | [news](https://piratasdelbasket.net/el-maccabi-anuncia-el-fichaje-de-victor-rudd/) | right |
| 18 | in | Nikola Jovanovic | 2017-18 | Crvena Zvezda | Westchester Knicks | Westchester Knicks | [statistics page](https://www.proballers.com/basketball/player/69360/nikola-jovanovic) | right |
| 19 | in | Jacob Wiley | 2018-19 | Gran Canaria | Adelaide 36ers | Adelaide 36ers | [club announcement](https://cbgrancanaria.net/news/jacob-wiley-refuerza-al-herbalife-gran-canaria/) | right |
| 20 | in | Christopher Evans | 2018-19 | Gran Canaria | AS Monaco | AS Monaco | [news](https://www.eurohoops.net/en/euroleague/721026/gran-canaria-announces-the-signing-of-chris-evans/) | right |
| 21 | in | Kevin Punter | 2019-20 | Olympiacos | Virtus Bologna | Virtus Bologna | [news](https://www.talkbasket.net/46048-olympiacos-acquired-kevin-punter) | right |
| 22 | in | Kyle Wiltjer | 2017-18 | Olympiacos | Raptors 905 | Raptors 905 | [club announcement](https://www.olympiacosbc.gr/en/news/announcements/4498-olympiacos-inks-kyle-wiltjer.html) | right |
| 23 | in | Georgios Kalaitzakis | 2020-21 | Panathinaikos | Nevezis | Nevezis (loan) | [news](https://www.eurohoops.net/en/euroleague/1089541/panathinaikos-extends-giorgos-kalaitzakis-contract-for-two-seasons/) | right |
| 24 | in | Aleksa Avramovic | 2025-26 | Dubai Basketball | CSKA Moscow | CSKA Moscow | [club announcement](https://www.dubaibasketball.com/media-article/aleksa-avramovic-joins-dubai-basketball-club) | right |
| 25 | in | Deividas Sirvydis | 2024-25 | Zalgiris | Lietkabelis | Lietkabelis | [news](https://www.eurohoops.net/en/euroleague/1686631/deividas-sirvydis-joins-zalgiris-i-worked-hard-to-be-in-the-euroleague/) | right |
| 26 | in | Kyle Alexander | 2022-23 | Valencia Basket | Fuenlabrada | Fuenlabrada | [league news](https://acb.com/es/liga/noticias/kyle-alexander-nuevo-refuerzo-para-el-valencia-basket-136388) | right |
| 27 | in | Saliou Niang | 2025-26 | Virtus Bologna | Trento | Aquila Trento | [league news](https://www.legabasket.it/news/135575/niang-trento-bologna) | right |
| 28 | in | Andrey Vorontsevich | 2021-22 | UNICS Kazan | Nizhny Novgorod | Nizhny Novgorod | [league news](https://vtb-league.com/en/news/andrey-vorontsevich-and-artem-komolov-move-from-nizhny-novgorod-to-unics/) | right |
| 29 | in | Chimezie Metu | 2024-25 | FC Barcelona | Detroit Pistons | Detroit Pistons | [news](https://basketnews.com/news-209824-chimezie-metu-officially-signs-with-barcelona.html) | right |
| 30 | in | Justus Hollatz | 2023-24 | Anadolu Efes | Olimpija Ljubljana | Cedevita Olimpija (loaned on after signing there) | [news](https://www.eurohoops.net/en/euroleague/1542262/justus-hollatz-anadolu-efes-leo-westermann-cedevita-olimpija-euroleague/) | right |
| 31 | out | Tarence Kinsey | 2008-09 | Fenerbahce | Cleveland Cavaliers | Cleveland Cavaliers | [news](https://gamecocksonline.com/news/2008/8/4/Former_Gamecock_Tarence_Kinsey_Signs_With_Cleveland_Cavaliers.aspx) | right |
| 32 | out | Willie Solomon | 2008-09 | Fenerbahce | Toronto Raptors | Toronto Raptors | [news](https://clemsontigers.com/will-solomon-signs-with-nbas-toronto-raptors/) | right |
| 33 | out | Brian Greene | 2011-12 | Charleroi | Orleans | Orleans | [statistics page](https://www.basketball-reference.com/international/players/brian-greene-1.html) | right |
| 34 | out | Tomas Van Den Spiegel | 2011-12 | EA7 Milan | Oostende | Oostende; signed March 2011, during 2010-11 | [statistics page](https://basketball.eurobasket.com/player/Tomas-Van-Den-Spiegel/Belgium/Filou-Oostende/13111) | right |
| 35 | out | Ermal Kuqo | 2008-09 | Anadolu Efes | Valencia Basket | Pamesa Valencia | [club page](https://valenciabasket.com/en-2008-09) | right |
| 36 | out | Andrea Michelori | 2008-09 | Virtus Bologna | Caserta | Juvecaserta | [statistics page](https://www.playbasket.it/campania/profile.php?exteid=4&subj=1&season=2009&obj=14023&extobj=837&mod=ws&action=view&eid=5) | right |
| 37 | out | Vedran Vukusic | 2010-11 | Cibona Zagreb | Cedevita Zagreb | Cedevita | [news](http://thehoopsmarket.blogspot.com/2010/07/cedevita-releases-ricardo-marsh.html) | right |
| 38 | out | Matt Nielsen | 2011-12 | Olympiacos | Khimki | Khimki | [club announcement](https://bckhimki.com/news/clubnews/2011/august/1899/) | right |
| 39 | out | Nikita Kurbanov | 2012-13 | CSKA Moscow | Spartak St Petersburg | Spartak St Petersburg | [club page](https://cskabasket.ru/en/team/player/456/) | right |
| 40 | out | Predrag Samardziski | 2013-14 | Lietuvos Rytas | Crvena Zvezda | Crvena zvezda; January 2013, during 2012-13 | [news](https://sportsport.ba/kosarka/predrag-samardziski-novi-igrac-crvene-zvezde/97064) | right |
| 41 | out | Milovan Rakovic | 2012-13 | Zalgiris | Bilbao Basket | Bilbao | [statistics page](https://www.basketball-reference.com/international/players/milovan-rakovic-1.html) | right |
| 42 | out | Maxim Grigoryev | 2015-16 | Lokomotiv Kuban | Nizhny Novgorod | Nizhny Novgorod | [club page](https://nn-basket.ru/team/maksim-grigorev/) | right |
| 43 | out | Ksistof Lavrinovic | 2013-14 | Zalgiris | Valencia Basket | Valencia | [statistics page](https://basketball.realgm.com/player/Ksystof-Lavrinovic/Summary/2902) | right |
| 44 | out | Omar Cook | 2014-15 | Lietuvos Rytas | Buducnost | Buducnost | [news](https://www.latestbasketballnews.com/omar-sharif-cook-heads-buducnost/) | right |
| 45 | out | Hrvoje Peric | 2012-13 | Unicaja Malaga | KK Zagreb | KK Zagreb | [statistics page](https://www.proballers.com/basketball/player/21792/hrvoje-peric) | right |
| 46 | out | Vlado Ilievski | 2013-14 | Cedevita Zagreb | Nymburk | Nymburk (signed November 2013) | [statistics page](https://basketball.realgm.com/player/wd/Summary/2460) | right |
| 47 | out | Kyle Weems | 2016-17 | Strasbourg | Besiktas Istanbul | Besiktas | [news](https://www.cumhuriyet.com.tr/haber/kyle-weems-besiktas-sompo-japanda-567833) | right |
| 48 | out | Brandon Paul | 2017-18 | Anadolu Efes | San Antonio Spurs | San Antonio Spurs | [news](https://www.mysanantonio.com/sports/spurs/article/Spurs-sign-Summer-League-standout-Brandon-Paul-11289374.php) | right |
| 49 | out | Marquez Haynes | 2016-17 | Panathinaikos | Reyer Venezia | Reyer Venezia | [news](https://nuovavenezia.gelocal.it/sport/2016/07/06/news/haynes-e-il-nuovo-play-la-reyer-sostituisce-green-1.13776595) | right |
| 50 | out | Ondrej Balvin | 2019-20 | Gran Canaria | Bilbao Basket | Bilbao | [news](https://kirolakeitb.eus/es/baloncesto/equipos/bilbao-basket/2019/07/23/fichajes-bilbao-basket-ondrej-balvin-nuevo-jugador-bilbao-bsaket/) | right |
| 51 | out | Mateusz Ponitka | 2016-17 | Zielona Gora | Karsiyaka | Pinar Karsiyaka | [statistics page](https://strefabasketu.pl/koszykarze/mateusz-ponitka/) | right |
| 52 | out | Luke Harangody | 2017-18 | Darussafaka | Ulm | ratiopharm Ulm | [league news](https://www.easycredit-bbl.de/de/n/news/2017/juli/luke-harangody-verstaerkt-ulm/) | right |
| 53 | out | Thomas Heurtel | 2020-21 | FC Barcelona | ASVEL | ASVEL | [news](https://www.talkbasket.net/123009-ldlc-asvel-signs-thomas-heurtel-until-the-end-of-the-season) | right |
| 54 | out | Jeffrey Dowtin Jr | 2026-27 | Maccabi Tel Aviv | Napoli Basket | Napoli | [club announcement](https://www.napolibasketball.com/en/blog/press-2/great-signing-jeff-dowtin-arrives-223) | right |
| 55 | out | Alpha Diallo | 2026-27 | AS Monaco | Denver Nuggets | Denver Nuggets | [club announcement](https://nuggets.com/news/nuggets-sign-alpha-diallo) | right |
| 56 | out | Stanley Johnson | 2024-25 | Anadolu Efes | South Bay Lakers | South Bay Lakers | [news](https://sportando.basketball/en/stanley-johnson-leaves-anadolu-efes-signs-with-south-bay-lakers-in-g-league/) | right |
| 57 | out | Brandon Davies | 2025-26 | Partizan | Alvark Tokyo | Alvark Tokyo | [news](https://basketnews.com/news-226889-official-brandon-davies-moves-to-japan.html) | right |
| 58 | out | Aleksa Avramovic | 2026-27 | Dubai Basketball | Bahcesehir Istanbul | Bahcesehir (loan) | [club announcement](https://www.dubaibasketball.com/media-article/aleksa-avramovic-loaned-to-bahcesehir-koleji) | right |
| 59 | out | Danielius Lavrinovicius | 2024-25 | Zalgiris | Lietkabelis | Lietkabelis | [news](https://www.eurohoops.net/en/eurocup/1696428/danielius-lavrinovicius-signs-with-lietkabelis-eurocup/) | right |
| 60 | out | Isaiah Canaan | 2026-27 | Crvena Zvezda | Trabzonspor | Trabzonspor | [news](https://www.eurohoops.net/en/fiba-champions-league/1999601/isaiah-canaan-moves-to-trabzonspor/) | right |

The two wrong ones are spells no source of ours lists. Romeo Travis played for Alaska Aces in the Philippines (April to July 2015) between
Krasny Oktyabr and Strasbourg. Ibrahim Jaaber signed with Houston on 12 December 2011 and was waived on 19 December, between Milan and
Zalgiris ([RealGM](https://basketball.realgm.com/player/Ibrahim-Jaaber/Summary/1741); [The Daily
Pennsylvanian](https://www.thedp.com/blog/buzz/2011/12/ibrahim-jaaber-to-join-the-rockets) reported that he was going to their camp).

## Disagreements between our sources

`build_transfers.py --review` lists 270 (271 before the fixes) disagreements since 2016-17. The 25 with the most minutes a game, checked
the same way (not part of the 60): **23 right, 2 wrong**. In both wrong ones the box scores joined two EuroLeague clubs and nothing dated
the club in between.

| # | player | season, side, our club | we show | the report | verdict |
|---|---|---|---|---|---|
| 1 | Justin Carter | 2016 out Karsiyaka | Guangdong Southern Tigers | [left for Guangdong in January 2016](https://www.chinatopix.com/articles/77338/20160217/cba-recap-guandong-southern-tigers-dump-shandong-golden-star-game-1-quarterfinal-round.htm) | right |
| 2 | Mike James | 2021 in Monaco | CSKA, via Brooklyn | [Brooklyn in April 2021, then Monaco](https://www.hoopsrumors.com/2021/09/mike-james-signing-with-as-monaco.html) | right |
| 3 | Dwayne Bacon | 2022 in Panathinaikos | Monaco, no via | [signed and waived by the Lakers in between](https://www.hoopsrumors.com/2022/10/lakers-waive-bacon-mccoy-sign-harrison-figueroa.html) | wrong |
| 4 | Sonny Weems | 2017 in Anadolu Efes | Maccabi, via Zhejiang | [from China](https://www.eurohoops.net/en/euroleague/622865/anadolu-efes-signed-sonny-weems/) | right |
| 5 | Sasha Vezenkov | 2024 in Olympiacos | Toronto Raptors | [traded to Toronto and waived](https://www.eurohoops.net/en/nba-news/1698856/raptors-waive-vezenkov-former-mvp-on-his-way-to-olympiacos/) | right (see below) |
| 6 | Kevin Pangos | 2021 out Zenit | Cleveland Cavaliers | [Cleveland](https://www.spokesman.com/stories/2022/feb/23/former-gonzaga-standout-kevin-pangos-returning-ove/) | right |
| 7 | Nigel Hayes-Davis | 2025 in Panathinaikos | Fenerbahce, via Phoenix | [Phoenix, then traded and waived](https://www.hoopsrumors.com/2026/02/nigel-hayes-davis-signing-with-panathinaikos.html) | right (see below) |
| 8 | Chris Singleton | 2016 in Panathinaikos | Lokomotiv Kuban, via Anhui | [a summer in China](https://www.shamsports.com/players/chris-singleton) | right |
| 9 | K.C. Rivers | 2016 in Panathinaikos | Real Madrid | [from Real Madrid](https://www.talkbasket.net/21497-kc-rivers-signs-for-panathinaikos) | right |
| 10 | Toney Douglas | 2018 in Darussafaka | Anadolu Efes, via Sakarya | [from Sakarya](https://www.talkbasket.net/33419-darussafaka-acquired-toney-douglas) | right |
| 11 | Elie Okobo | 2021 in ASVEL | Long Island Nets | [Long Island, Brooklyn's G League side](https://www.eurohoops.net/en/euroleague/1227287/asvel-brings-in-elie-okobo/) | right |
| 12 | Will Thomas | 2021 in Monaco | Zenit | [from Zenit; a UNICS deal was ended unplayed](https://www.latestbasketballnews.com/monaco-signs-will-thomas/) | right |
| 13 | James Nunnally | 2018 in Milan | Fenerbahce, via Houston | [from Houston](https://www.eurohoops.net/en/euroleague/818271/james-nunnally-joins-olimpia-milan/) | right |
| 14 | Norris Cole | 2018 in Buducnost | Maccabi, via Avellino | [from Avellino](https://www.pianetabasket.com/legabasket-serie-a/ufficiale-a-norris-cole-lascia-la-scandone-avellino-annunciato-dal-buducnost-170933) | right |
| 15 | Dario Saric | 2026 in Anadolu Efes | Sacramento Kings | [traded to Chicago and Detroit, waived](https://www.hoopsrumors.com/2026/02/pistons-to-promote-daniss-jenkins-waive-dario-saric.html) | right (see below) |
| 16 | Shaquielle McKissic | 2019 in Olympiacos | Besiktas | [from Besiktas](https://www.eurohoops.net/en/euroleague/1020537/olympiacos-officially-tabs-shaquielle-mckissic/) | right |
| 17 | Victor Rudd | 2016 in Maccabi | Nizhny Novgorod | [from Nizhny](https://piratasdelbasket.net/el-maccabi-anuncia-el-fichaje-de-victor-rudd/) | right |
| 18 | Andre Roberson | 2024 in ASVEL | Cholet | [from Cholet](https://www.bebasket.fr/apres-cholet-andre-roberson-signe-a-lasvel-comme-remplacant-medical) | right |
| 19 | Pierre Jackson | 2017 in Maccabi | Texas Legends | [from the Dallas Mavericks, whose G League side that is](https://www.eurohoops.net/en/euroleague/480465/pierre-jackson-joins-maccabi-dallas-mavericks/) | right |
| 20 | Pierre Jackson | 2018 out Maccabi | Beijing Royal Fighters | [left for China](https://www.eurohoops.net/en/others/707638/pierre-jackson-left-maccabi-for-china/) | right |
| 21 | Glynn Watson | 2025 in ASVEL | Gravelines-Dunkerque | [from Gravelines](https://www.basketeurope.com/lasvel-fait-venir-de-gravelines-glynn-watson-jr/) | right |
| 22 | Mateusz Ponitka | 2022 in Panathinaikos | Zenit, no via | [from Reggio Emilia](https://basketnews.com/news-178306-mateusz-ponitka-officially-transfers-from-reggio-emilia-to-panathinaikos.html) | wrong |
| 23 | Trevor Mbakwe | 2016 out Maccabi | Unicaja | [signed for Unicaja](https://shamsports.com/player-profile?pid=1673) | right |
| 24 | Shabazz Napier | 2022 in Milan | Capitanes de Ciudad de Mexico | [from the Capitanes](https://sport.sky.it/basket/serie-a/2023/01/28/olimpia-milano-napier-acquisto) | right |
| 25 | Trent Forrest | 2024 in Baskonia | Atlanta Hawks | [from Atlanta](https://basketnews.com/news-210311-baskonia-signs-trent-forrest.html) | right |

**Judgment call.** A club that held a player's contract only through a trade, for days, and never had them on the floor (Milwaukee for
Hayes-Davis, Detroit and Chicago for Saric, Toronto for Vezenkov) is not counted as a club in between, and a row naming it is not wrong.
A contract the player signed (Bacon's camp deal, Ponitka's in Reggio Emilia, Exum's in Houston) does count.

### The named suspects

| player | we showed | the report | outcome |
|---|---|---|---|
| Pero Antic, 2011 Olympiacos | from Academic Sofia | [2010-11 at Spartak St Petersburg](https://www.proballers.com/basketball/player/17680/pero-antic) | wrong, fixed |
| Dante Exum, 2021 Barcelona | from Cleveland | [with Houston until waived in October 2021](https://www.hoopsrumors.com/2021/12/dante-exum-close-to-joining-spanish-team.html) | wrong, fixed |
| Nigel Hayes-Davis, 2019 Zalgiris | from Galatasaray | [from Galatasaray](https://www.eurohoops.net/en/euroleague/892412/zalgiris-adds-nigel-hayes/) | right |
| Ismael Bako, 2022 Virtus | from Manresa | [from Manresa](https://sportando.basketball/en/virtus-bologna-signs-ismael-bako/) | right |
| Justus Hollatz, 2023 Efes | from Olimpija Ljubljana | [loaned by Olimpija](https://www.eurohoops.net/en/euroleague/1542262/justus-hollatz-anadolu-efes-leo-westermann-cedevita-olimpija-euroleague/) | right |
| Justus Hollatz, Efes to Bayern | in 2025-26 | [moved in January 2025](https://www.eurohoops.net/en/euroleague/1775175/justus-hollatz-returns-to-germany-for-bayern/) | clubs right, a season late; fixed afterwards (see below) |
| Adreian Payne, Panathinaikos | one stay, 2017-19 | [left, played in Nanjing and returned in January 2019](https://www.eurohoops.net/en/euroleague/810232/panathinaikos-finalizes-adreian-paynes-return/) | a departure and a return were missing; fixed afterwards (see below) |
| Cameron Payne, 2026 Efes | Partizan, via Philadelphia | not searched again: the league's rosters and Wikipedia agree on the order | no change |

## Fixes

Seven rows in `transfers.FIXES`, each with its source there. `FIXES` got a `via` side, for a club between two EuroLeague clubs: a `from` fix
would have replaced the EuroLeague end of the move. Both rows of such a move get the club.

| season | player | field | was | now |
|---|---|---|---|---|
| 2011 | Pero Antic | from | Academic Sofia | Spartak St Petersburg |
| 2011 | Ibrahim Jaaber | to (Milan) | Zalgiris, first seen in 2012 | Houston Rockets |
| 2012 | Ibrahim Jaaber | from (Zalgiris) | Milan | Houston Rockets |
| 2015 | Romeo Travis | from | Krasny Oktyabr Volgograd | Alaska Aces |
| 2021 | Dante Exum | from | Cleveland Cavaliers | Houston Rockets |
| 2022 | Dwayne Bacon | via | none | Los Angeles Lakers |
| 2022 | Mateusz Ponitka | via | none | Reggio Emilia |

The other side of each move was checked: Bacon and Ponitka change on the departure too; for the other three the other club was outside
the EuroLeague and has no page. Jaaber's two rows are two fixes, `to` and `from`: the same club is on both sides.

## Still open

- `FIXES` cannot move a row to another season or add one. Hollatz and Adreian Payne were fixed the same day in the rules of `transfers.py`:
  - a departure dated during a season counts when the club took the player off its EuroLeague roster before its last game (Hollatz
    January 2025, Payne March 2019);
  - a player who starts a season elsewhere and comes back to the same club during it now has a departure and an arrival. This was missing
    for ten players: Salenga 2011-12, Shermadini 2013-14, Harari 2014-15, Diagne 2016-17, Mike James 2017-18, Payne 2018-19, Ferrando
    2022-23, Topic and Lukosiunas 2023-24, McKissic 2026-27.
- Eight older moves that only a player bio dates during a season (2007-08 to 2013-14, e.g. Oleson and Garbajosa) are still listed under
  the next one: no roster date from those years backs the bio.
- Very short spells (an NBA camp, summer leagues in the Philippines, Puerto Rico, Venezuela) can be missing elsewhere too.
- NBA and G League affiliates are shown as separate clubs, whichever a source names.
