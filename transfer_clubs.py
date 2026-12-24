"""One name for every club in the transfer sources (fetch_transfers.py).

    club(text, season=None) -> (our code or None, plain name), or None when the text names no club
    same(a, b)              -> whether two results of club() are one club
    is_own(text, code)      -> whether the text is a youth, junior or second team of that club
    unknown(texts)          -> Counter of the club names in neither table

A club with a code here has played in the EuroLeague; its plain name is TEAM_NAMES of docs/constants.js. Every other
club has one plain name in OUTSIDE. The tables are reviewed by hand: names are matched after folding case, accents,
punctuation and "BC/KK/CB/BK", never by likeness. When it is not certain that two names are one club they are kept
apart, since a move that never happened is worse than a source that seems to disagree. A name in neither table stays
a club of its own, tidied up.
"""
import os
import re
import unicodedata
from collections import Counter
from contextlib import contextmanager

CONSTANTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'docs', 'constants.js')

# "name or code: variant | variant"; an indented line continues the one above
_EUROLEAGUE = """
ARI:  Aris | A.C ARIS THESSALONIKIS | ARIS B.S.A. | Aris Midea Thessaloniki | ARIS SALONICA | Aris Tehassloniki |
    Aris Tehssaloniki | Aris Thessaaloniki | Aris Thessaloniki | Aris Thessaloniki Betsson | ARIS THESSALONIKIS |
    Aris TT Bank
ASV:  ASVEL | Asvel Basket | ASVEL LYON | ASVEL LYON VILLEURBANE | ASVEL Lyon Villeurbanne | ASVEL Vileurbanne |
    ASVEL VILLERBAUNE | ASVEL Villeurbane | ASVEL Villeurbanne | Asvel Villeurbanne Lyon | ASVELL VILLEURBANNE | AVSEL |
    AVSEL Lyon Villeurbanne | AVSEL Villeurbanne | LASC ASVEL | LDCL ASVEL | LDLC ASVEL | LDLC ASVEL Basket |
    LDLC ASVEL Villeurbanne | LDLC ASVEL VILLURBANNE | LYON ASVEL | LYON VILLEURBANNE
AVE:  Air Avellino | FELICE SCANDONE AVELLINO | Scandone Avellino | SIDIGAS AVELLINO | SS Scandone Avellino
BAM:  Brose Bamberg | Bamberg | Bamberg Baskets | BMA365 BAMBERG BASKETS | Borse Bamberg | Brose Bamebrg |
    Brose Baskets | Brose Baskets Bamberg | GHP Bamberg | TSK Universa Bamberg
BAR:  Barcelona | AXA FC Barcelona | Barcelona team | FC Barcelona | FC BARCELONA BASQUET | FC Barcelona Lassa |
    FC Barcelona Regal | FC BARCELONE | FUTBOL CLUB BARCELONA | Regal Barcelona | Regal FC Barcelona
BAS:  Baskonia | Baskonia Vitori-Gasteiza | Baskonia Vitoria | Baskonia Vitoria-Gasteiz | Baskonia Vitoria-Gastez |
    Baskonia Vitoria-Gsteiz | BASKONIA VITTORIA BC | Baskonia Vtoria-Gasteiz | Bitci Baskonia Vitoria-Gasteiz |
    Caja Laboral | Caja Laboral Vitoria | Cazoo Baskonia Vitoria-Gasteiz | KIROLBET Baskonia |
    KIROLBET Baskonia Vitoria Gasteiz | KIROLBET BASKONIA VITORIA-GASTEIX | Kosner Baskonia Vitoria-Gasteiz |
    Laboral Kutxa | Laboral Kutxa Vitoria | Laboral Kutxa Vitoria Gasteiz | SASKI BASCONIA | SASKI BASKONIA |
    SASKI BASKONIA SAD | SASKIBASKONIA SAD | Tau Ceramica | Tau Ceramica Vitoria-Gasteiz | TAU Vitoria |
    TD Systems Baskonia Vitoria-Gasteiz
BER:  ALBA | ALBA Berlin | ALBA BERLIN BASKETBALL | Alba Berlin Basketball Team | ALBA BERLIN BASKETBALLTEAM |
    ALBE BERLIN
BES:  Besiktas | Beisktas JK Istanbul | BESIKTAS BASKETBALL | Besiktas Basketbol | Besiktas Cola Turka |
    Besiktas ColaTurka | Besiktas Emlakjet Istanbul | BESIKTAS FIBABANKA | Besiktas Fibabanka Istanbul |
    Besiktas Fuzul Istanbul | Besiktas GAIN Istanbul | BESIKTAS ICRYPEX | Besiktas Integral Forex Istanbul |
    Besiktas Istanbul | BESIKTAS JF | BESIKTAS S.J. | Besiktas Sompo Japan | Besiktas Sompo Japan Istanbul |
    BESIKTAS SOMPO SIGORTA
BIL:  Bilbao | Basket Bilbao | Basket Bilbao Berri | Bilbao Basket | BILBAO BERRI | BILBAO BERRI BASKET | BILBAO SURNE |
    Bizkaia Basket Bilbao | Bizkaia Bilbao | Bizkaia Bilbao Basket | Dominion Bilbao Basket | DOMINIONBILBAO BASKET |
    Gescrap Bilbao Basket | iurbentia Bilbao | Lagun Aro Bilbao | RETAbet Bilbao Basket | SURNE BILBAO BASKET |
    Uxue Bilbao
BUD:  Buducnost | BC Buducnost Belgrade | BC Buducnost Montenegro | BC Buducnost Posdgorica | Buducnost m:tel |
    Buducnost Podgorica | Buducnost VOLI | Buducnost VOLI Podgorica | Buducnost VOLI Pogdorica
CAN:  Gran Canaria | Dreamland Gran Canaria | DREAMLAND GRAN CANARIA - ACB | Gran Canaria 2014 | GRAN CANARIA SPAIN |
    HERBALIFE GC | Herbalife Gran Canaria | Herbalife Gran Canaria Las Palmas | HERRBALIFE GRAN CANARIA |
    Kalise Gran Canaria
CED:  Cedevita | Cedevita Zagreb
CHA:  Charleroi | Belgacom Spirou | Belgacom Spirou Basket | Belgacom Spirou Charleroi | CPH Spirou | CPH Spirou Gilly |
    Essor Charleroi | PROXIMUS SPIROU | Proximus Spirou Charleroi | Spirou Basket | SPIROU BASKET CHARLEROI |
    Spirou Charleroi
CHL:  Elan Chalon | Chalon | Chalon-sur-Saone | EC Chalon-sur-Saone | Elan Chalon-Sur-Saone | Elan Sportif Chalonnais |
    ES Calon-sur-Saone | ES Chalon | ES Chalon-sur-Saone | ES Chalon-sur–Saone
CHO:  Cholet | Cholet Bakset | Cholet Basket
CIB:  Cibona | Cibona Zagreb
CSK:  CSKA | CSKA MOCCOW | CSKA Moscow | CSKA MOSCU | CSKA Moscw | CSKA MOSKOW | PBC CSKA MOSCOW
CTU:  Cantu | Acqua Vitasnella Cantù | Bennet Cantu | FoxTown Cantu | Mapooro Cantu | MIA-RED OCTOBER CANTU |
    Pallacanestro Cantu | Pallacanetsro Cantu | Pallacanetstro Cantu
DAR:  Darussafaka | DARUSSAFAKA BASKETBOL | Darussafaka Dogus | Darussafaka Dogus Istanbul | Darussafaka Istanbul |
    DARUSSAFAKA S.K. | DARUSSAFAKA SPOR KULUBU DERMEGI | Darussafaka Tekfen | Darussafaka Tekfen Istanbul |
    DOGUS DARUSSAFAKKA ISTANBUL
DUB:  Dubai | DUBAI BASKET | Dubai Basketball
DYR:  Zenit | Zenit Saint Petersburg | ZENIT SAN PETERSBURGO | ZENIT SANT PETERSBURGO | Zenit St Petersburg |
    ZENIT ST. PETERBURG | ZENIT ST.PITERSBURG | ZENIT, SANKT- PETERBURG | ZENITH
GAL:  Galatasaray | BC GALATASARAY ODEBANK | Galatasaray Cafe Crown | Galatasaray Cafe Crown Istanbul |
    Galatasaray Doga Sigorta | Galatasaray Doga Sigorta Istanbul | GALATASARAY EKMAS | GALATASARAY ISTAMBUL |
    Galatasaray Istanbul | Galatasaray Liv Hospital Istanbul | Galatasaray Medical Park | GALATASARAY NEF |
    GALATASARAY NEF ISTANBUL | Galatasaray Odeabank | Galatasaray Odeabank Istanbul | GALATASARAY SPOR KULUBU DERNEGI |
    GALATASARY
GSS:  Zielona Gora | Stelemt Zielona Gora | Stelmet Zielona Gora | ZASTAL ENEA BC | Zastal Zielona Gora
HTA:  Hapoel Tel Aviv | Hapoel IBI Tel Aviv | Hapoel Shlomo Tel Aviv | Hapoel Vegan Friendly Tel Aviv | Hapol Tel Aviv |
    HAPPOEL TELAVIV
IST:  Anadolu Efes | ANADOLOU EFES PILSEN | Anadolu Efes Istanbul | Anadolu Efes SK | Andolu Efes Istanbul | EFES |
    EFES PIELSEN | Efes Pilsen | Efes Pilsen Istanbul
JOV:  Joventut | CLUB JOVENTUT BADALONA | DIVINA SEGUROS JOVENTUT | DKV Joventut | DKV Joventut Badalona | JOVENTUD |
    Joventut Badalaon | Joventut Badalona | Jovetut Badalona
KHI:  Khimki | BC KHIMKI MOSCOW REG | KHIMIKI MOSCOW REGION | Khimki Moscow | Khimki Moscow Region
KLA:  Neptunas | KLAIPEDOS NEPTUNAS | Neptunas Kalipeda | Neptunas Klaipeda | NEPTUNAS LOAN BY ZALGIRIS |
    NEPTUNAS-AKVASERVIS
KSK:  Karsiyaka | KARSIAKA | Karsiyaka Izmir | Karsyaka Izmir | Pinar Karisyaka | Pinar Kariyaka Izmir |
    Pinar Karsiyaka | Pinar Karsiyaka Izimir | Pinar Karsiyaka Izmir | Pinar Karsyaka | PINAR KARSYIAKA |
    Pynar Karsyaka
LEM:  Le Mans | Le Mans MSB | Le Mans Sarthe | Le Mans Sarthe Basket | MSB Le Mans | MSB LeMans
LIE:  Rytas | BC RITAS | LIETUVOS RITAS | Lietuvos Rytas | Lietuvos Rytas Vilnius | Lietuvos rytas Vinius |
    Lituvos rytas Vilnius | RITAS VILNIUS | Rytas Vilnius | VILNIAUS RYTAS
LJU:  Olimpija | BC Olimpia Ljubljana | CEDEVITA OLIMPIA | Cedevita Olimpija | Cedevita Olimpija Ljubljana |
    CEDVITA OLIMPIJA | Olimpija Ljubljana | Union Olimpija | Union Olimpija Ljubljana
LMG:  Limoges | CSP Limoges | Limoges CSP | LIMOGES CSP (FRANCE)
MAD:  Real Madrid | REAL MADRID BALONCESTO | Real Madrid CF | REAL MADRYT | REALMADRID
MAL:  Unicaja | BALONCESTO MALAGA, S.A.D., SPAIN | Malaga | UNICAJA BALONCESTO | Unicaja Malaga | UNICAJA, SD
MAR:  Maroussi | MAROUSI BC | MAROUSI, ATHENS | Maroussi Athens | Maroussi Costa Coffee
MCO:  Monaco | AS Monaco | AS Monaco Basket | MONAKO
MIL:  Milan | AD PALACANESTRO OLIMPIA | AJ Milano | ARMANI EXCHANGE MILANO | Armani Jeans Milano | Armani Milan |
    ARMANI MILANO | Armani Olimpia Milan | ARMANI OLIMPIA MILANO | AX ARMANI EXCHANGE | AX Armani Exchange Milan |
    AX ARMANI EXCHANGE MILANO | AX Armani Exchange Olimpia Milan | AX ARMANI MILANO | AX Olimpia Milan |
    AX Olimpia Milano | EA7 ARMANI JEANS MILANO | EA7 Emporio Armani | EA7 Emporio Armani Milan |
    EA7 EMPORIO ARMANI MILANO | EA7 EMPORTIO ARMANI MILANO | EA7 OLIMPIA MILANO | Olimpia Milan | Olimpia Milano |
    Olimpia Mlan | Olimpia Mlano | Olympia Milan | PALACANESTRO OLIMPIA MILANO | PALL OLIMPIA MILANO |
    PALL.OLIMPIA MILANO SSRL | Pallacanestro Olimpia Milan | Pallacanestro Olimpia Milano |
    PALLACANESTRO OLIMPIA MILANO SSRL
MUN:  Bayern | BAYER MUNICH | BAYERN MUNCHEN | Bayern Munich | BAYREN MUNICH | FC Bayern | FC BAYERN BASKETBALL |
    FC BAYERN MUCHEN | FC BAYERN MUENCHEN | FC BAYERN MUENCHEN BASKETBALL GMBH | FC BAYERN MUNCHEN | FC Bayern Munich |
    FC BAYERN MUNICH BASKETBALL
NAN:  Nancy | NANCY BASKET | SLUC Nancy | SLUC NANCY BASKET | SLUC NANCY BASKET PRO | SLUCNancy
NIK:  Budivelnik | BSK Budivelnik Kiev | BSK Budivelnyk Kiyv | BSK Budivelnyk Kyiv | BTS Budivelnyk Kyiv |
    Budivelnik Kiev | Budivelnik Kiiev | Budivelnyk Kyiv | Budivlenik Kiev
NIO:  Panionios | Panionios Athens | Panionios Cosmorama Travel Athens | Panionios Forthnet | Panionios ON Athens |
    Panionios On Telecoms
NOV:  Nizhny Novgorod | BC Nizhny Novgord | BC Nizhny Novogord | NBA Nizhny Novgorod | Nizgny Novgorod |
    NIZHNIY NOVGOROD | Nizhy Novgorod | Nyzhny Novgorod
NTR:  Nanterre | BC NNANTERRE 92 | JSF Nanaterre | JSF Nanterre | Nanterre 92 | Nanterre JSF | NANTERRE92
OLD:  EWE Baskets | BASKETS OLDENBURG | EWE Baskets Oldenburg | EWE OLDENBOURG | EWE Oldenburg
OLY:  Olympiacos | OLIMPIACOS PIRAEUS | Olympaicos Piraeus | Olympiacos Piraeus | Olympiacos Piraues |
    OLYMPIACOS PIREUS | OLYMPIACOS SFP BC | OLYMPIAKOS | OLYMPIAKOS ATHENS | OLYMPIOCOS PIREUS | Oympiacos Piraeus
ORL:  Orleans | Entente Orelans | Entente Orleanaise | Entente Orleans | Entente Orleans 45 | Orleans Loiret Basket
PAM:  Valencia | Pamesa Valencia | Power Electronics Valencia | VALECIA BASKET CLUB | Valencia Basket |
    Valencia Basket Club | VALENCIA BC SAD
PAN:  Panathinaikos | Panathianikos Athens | PANATHINAIKOS A.C. ATHENS | Panathinaikos AKTOR Athens |
    Panathinaikos Athens | PANATHINAIKOS BC OPAP | PANATHINAIKOS BC SUPERFOODS | PANATHINAIKOS BSA |
    Panathinaikos OPAP Athens | Panathinaikos Superfoods Athens | Panathiniakos Athens | PAO ATHENS
PAR:  Partizan | BC PARTIZAN NIS | KK PARTIZAN MOZZART BET BEOGRAD | Partizan Belgrade | PARTIZAN BELGRADO |
    Partizan Igokea | Partizan Mozzart Bet | Partizan Mozzart Bet Belgrade | Partizan mt:s Belgrade |
    Partizan NIS Belgrade
PRS:  Paris Basketball | Paris | Paris Basket
RED:  Crvena Zvezda | CERVENA ZVEZDA | Crevna Zvezda | Crevna Zvezda Belgrade | Crvena Zveda Belgrade | CRVENA ZVEVDA |
    Crvena Zvezda Belgrade | Crvena Zvezda Belgrade for | CRVENA ZVEZDA MERIDIANBET |
    Crvena Zvezda Meridianbet Belgrade | Crvena zvezda mts | Crvena Zvezda mts Belgrade | CRVENA ZVEZDA MTS BEOGRAD |
    Crvena Zvezda Telekom Belgrade | ESTRELLA ROJA | ESTRELLA ROJA DE BELGRADO | Red Star | RED STAR BELGRADE |
    Red Stard
ROA:  Chorale Roanne | Choarle Roanne | Chorale de Roanne | Chorale de Roanne Basket | Chorale Roanne Basket | Roanne
ROM:  Virtus Roma | Lottomatica Roma | Virtus Rome | Virtus Roms | Virtus Romw
SAS:  Dinamo Sassari | A.S.D. DINAMO BASKET | Banca di Sardegna Sassari | BANCO DI SARDEGNA SASSARI |
    Dinamo Banco di Sardegna Sassari | POL DINAMO SRL | SASSARI | SINAMO BDS SASSARI | SS Dinamo Sassari
SIE:  Montepaschi Siena | Mens Sana Basket Siena | Mens Sana Siena | MS Siena | MSB Siena
SOP:  Asseco Prokom | AMW ARKA GDYNIA | Arka Gdynia | ASSECO ARKA | Asseco Arka Gdynia | ASSECO GDYNIA |
    Asseco Prokom Gdynia | Asseco Prokom Sopot | Prokom Tref Sopot | Prokom Trefl | Prokom Trefl Sopot
STR:  Strasbourg | SIG STRASBOURG | SIG STRASBOURG, FRANCE | Strabourg IG | STRASBOURG BASKET | Strasbourg IG |
    Strasbourg SIG
TEL:  Maccabi Tel Aviv | MACABBI TEL AVIV | Maccabi | Maccabi Electra | Maccabi Electra Tel Aviv | Maccabi Elite |
    Maccabi Elite Tel Aviv | Maccabi FOX Tel Aviv | Maccabi Playtika Tel Aviv | Maccabi Rapyd Tel Aviv | MACCABI TA
TIV:  Lokomotiv Kuban | LOKOMOTIF KUBAN | Lokomotiv | Lokomotiv Kuban Krasnodar | LOKOMOTIV-KUBAN-TSOP |
    PBC LOKOMOTIV KUBAN
ULK:  Fenerbahce | Femerbahce Istanbul | Fenebrahce Istanbul | FENERBACHE | FENERBACHE BEXO ISTAMBUL |
    FENERBAHCE BASKETBALL | Fenerbahce Beko | Fenerbahce Beko Istanbul | Fenerbahce Dogus Istanbul |
    Fenerbahce Istanbul | FENERBAHCE SPOR KULUBU | FENERBAHCE SPORT CLUB | Fenerbahce Tarfin Istanbul |
    Fenerbahce Ulker | Fenerbahce Ulker Istanbul | Fenerbahce Ulker Sports Club Istanbul | FENERBAHCHE |
    Fenerbhace Istanbul | Fenerbhce Ulker Istanbul | Fnerbahce Ulker Istanbul
UNK:  UNICS | BC UNIKS | Kazan | UNICS Kazan | UNNICS KAZAN
VIR:  Virtus Bologna | BOLOGNA VIRTUS | Segafredo Virtus Bologna | VidiVici Bologna | Virtus 34 Bologna |
    VIRTUS OLIDATA BOLOGNA | VIRTUS PALACANESTRO BOLOGNA | VIRTUS SEGAFREDO | Virtus Segafredo Bologna |
    Virtus VidiVici
ZAG:  Zagreb
ZAL:  Zalgiris | BC Zagiris Kaunas | Zalgiris first team | Zalgiris Kaunas | ZALGRIS KAUNAS
ZGO:  PGE Turow Zgorzelec | BOT Turow Zgorzelec | PGE Turow | Turow | Turow Zgorzelec
"""

_OUTSIDE = """
Aalst: BBC Aalst | OKAPI AALST | Okapi Aalstar
Abejas de Leon: ABAJAS DE LEON
Academic Sofia: Lukoil Academic | Lukoil Academic Sofia | PBC Academic Sofia | PBC Lukoil Academic
Acibadem University: ACIBADEM UNIVERSITESI | Acidabem Universitesi
ADA Blois: ADA Blois Basket | ADA Blois Basket 41 | Blois
Adelaide 36ers: ADELAIDE
AEK Athens: AEK | AEK ATENE | AEK BETSSON
AEL Larissa: AEL 1964 Larissa
AEL Limassol: AEL Lemesos
AEP Patron:
Afyon: Afyon Belediye | AFYON BELEDIYESPOR | Afyon Beledyiespor | Afyonkarahisar Belediye | HDI Afyon |
    HDI Sigorta Afyon | HDI SIGORTA AFYON BELEDIYE | HDI SIGORTA AFYON BELEDIYESI | HDI Sigorta Afyon Belediyespor
AGO Rethymno: AGO Rethimnio | AGO Rethimno | Ago Rethimno Almeco | AGO Rethymnio | AGO Rethymno Aegean | RETHYMNO |
    Rethymno Aegean | Rethymno Cretan Kings
Agrigento: FORTITUDO AGRIGENTO
Agua Caliente Clippers: Agua Caliente Clippers of Ontario | Agua Cliente Clippers of Ontario |
    AGUAS CALIENTES CLIPPERS
Aisciai Kaunas: Asciai Kaunas
Al Manama:
Al Riyadi: Sporting Al Riyadi Beirut | SPORTING AL RIYADI BEIRUT,LEBANON
Al-Ahli Manama:
Alaska Aces:
Alba Fehervar: Albacomp-UPC Szekesfehervar
Albuquerque Thunderbirds:
Aliaga Petkim: Petkim | PETKIM SPOR | PETKIM SPOR KULUBU | Socar Petkimspor
Alicante: Etosa Alicante | Lucent Alicante | Lucentum Alicante | Lucentum Baloncesto Alicante | Meridiano Alicante
Alita Alytus: Alytus Alita
ALM Evreux: ALM Evreux Basket | Evreux
Alpella: Alpella Istanbul
Alvark Tokyo: Toyota Alvark | TOYOTA ALVARK TOKIO | Toyota Alvark Tokyo
Amchit Club:
Anaheim Arsenal:
Andorra: ANDORRA MORABANC | BASKET CLUB ANDORRA | Basquet Andorra | BASQUET CLUB ANDORRA | BC River Andorra |
    MoraBanc Andorra | MORABANK ANDORA-SPAIN
Andorra B: MORABANC ANDORRA B
Anhui Wenyi: ANHUI CHINA | Anhui Dragons | ANHUI WENYI ORIENTAL DRAGONS | WENYI ANHUI DRAGONS
Antalya BB: Antalya Belediye | Antalya Buyuksehir Belediye
Antbirlik Antalya:
Antibes Sharks: Antibes | Olympique Antibes | OLYMPIQUE D ANTIBES | Sharks Antibes | Sharks d'Antibes
Antwerp Giants: ANTWERPEN GIANTS | Giants Antwerp | Telenet Giants Antwerp | TELENETS GIANTS ANTWERP |
    Windrose Giants Antwerp
Anwil Wloclawek: Anvil Wloclawek | Anwil Wloclakek | ANWIL WLOCLAVEK | ANWILL | ANWILL WLOCLAWEK | WKS Anwil Wloclawek |
    WKT Anwil Wloclawek | WTK Anwil Wloclawek | WTK Wloclawek
Anyang KGC:
Apollon Patras: APOLLON PATRON | AS Apollon Patras | KAE APOLLON PATRASSO
APR: APR Basketball Club
APU Udine: GSA Udine | OLD WILD WEST UDINE
Araberri: Araberri Basket Club
Arkadia Traiskirchen: Arkadia Traischirchen | Arkadia Traisrkirchen Lions
Arkansas RimRockers: Arkansas Rim Rockers
Artland Dragons: Artland Dragons Quackenbrueck | Artland Dragons Quakenbrueck | Artland Quakenbrueck
AS Trikala: AS Trikala 2000
Asheville Altitude:
ASK Riga: ASK Broceni Riga
Assigeco Casalpusterlengo: Assigeco Casalpusterlengoduring
Astana: KAZACHSTAN ASTANA
Astoria Bydgoszcz:
Atenas Cordoba:
Atlanta Hawks:
Atlas Belgrade: KK Atlas Novi Beograd
Atletas Kaunas:
Atleticos de San German:
Audentes: Audentese SG/Noortekoondis
Auna Canarias:
Aurora Desio:
Aurora Jesi: Aurora Basket Jesi | BPA Jesi | Fileni Jesi | Jesi | SICC Jesi
Austin Spurs:
Austin Toros:
Australian Institute of Sport:
Auxilium Torino: AUXILIUM PALLACANESTRO TORINO | Auxilium Turin | FIAT TORINO | Fiat Turin
Avtodor Saratov: Autodor Saratov | Autodorozhnik Saratov | AVOTDOR SARATOV | AVTODOR | Avtodorozhnik Saratov |
    SARATOV AVATADOR
Azovmash Mariupol: Azovmash | BT Azovmash | BT Azovmash Mariupol | BT Azovmash Mriupol | SC Mariupol
AZS Koszalin: ASZ Koszalin
BA Riga:
Bahcesehir Istanbul: BAHCEHIR KOLEJI | Bahcesehir | BAHCESEHIR COLLEGE | Bahcesehir College Istanbul |
    BAHCESEHIR COLLEGE SPORTS CLUB | Bahcesehir Koleij Istanbul | Bahcesehir Kolej Istanbul | BAHCESEHIR KOLEJ SK |
    Bahcesehir Koleji | Bahcesehir Koleji Istanbul | BAHCESEHIR KOLEJI S.K. ISTANBUL | BAHCESEHIR KOLEJI SK |
    BAHCESEHIR KOLEJI SPOR KULUBU | BAHCESEHIUR KOLEJI ISTANBUL | Bahcesheir Istanbul | Bahcesheir Koelji Istanbul
Bahia Basket: BAHIA BLANCA | Bahia Blanca Basket
Bakersfield Jam: Bakersfield Jams | Baskersfield Jam
Balkan Botevgrad: Balkan
Baltai Kaunas: BK Baltai
Bandirma:
Bandirma Bordo:
Bandirma Kirmizi: Bandirma Kirmazi
Banvit: BANDIRMOS BANVIT | Bandit BK | Bandit BK Bandirma | Banvit Bandirma | Banvit Basket Club |
    BANVIT BASKETBALL KULUBU | BANVIT BASKETBOL KULUBU | BANVIT KULUBU | BANVIT S.C. | BANVIT SK
Barons Riga: BARONS KVARTALS | Barons Kvartals Riga | Barons/LMT | Barons/LMT Riga | BK Barons
Basket Livorno: Livorno Basket | Pallacanestro Livorno
Basket Mestre: BASKET MESTRE 1958
Basket Napoli: Eldo Napoli | Napoli | SS Basket Napoli | SS Napoli Basket | SS NAPOLIBASKET SRL
Basket Rimini: Rimini Basket | RIMINI CRABS
Basquet Girona: CLUB BASQUET GIRONA
Basquet Mallorca:
Bassano: ORANGE1 BASKET BASSANO | Orange1 Bassano
Batumi: Basketball Club Batumi
Baunach Young Pikes: Baunach Basket | BCM Baunach
Bayer Leverkusen: BAYER GIANTS LEVERKUSEN | Giants Leverkusen
BBC Bayreuth: MEDI BAYREUTH | media Bayreuth | MEDIKAMENTE PER KLICK BAYREUTH
BC Kyiv: Kiev
BC Odessa: BS Odessa
BC Prievidza:
BC Ryazan: BC RYAZAN, RYAZAN, RUSSIA
BC Samara:
BC Vienna: VIENNA AUSTRIA | VIENNA HALLMANN
Beijing Ducks: Beijing Dragons | BEIJING JINYU DUCKS | Bejing Shogang | Shougang Beijing Ducks
Beijing Royal Fighters: Beijing Fly Dragons | Beikong Fly Dragons | Bejing Royal Fighters
Benston Zagreb:
Besancon: Besancon Basket
Biancoblu Bologna:
Biella: Angelica Biella | Angelico Biella | Lauretana Biella | Pallacanestro Biella
Birmingham Squadron: BIRMIGHAM SQADRON
Bisons Loimaa:
Bnei HaSharon: Beni Hasharon
Bnei Herzliya: Beni Hertzeliya | Beni Herztliya | Bnei Hertzeliya | Bnei Hertzliya | Bnei Hertzlyia | BNEY HERTZELIA |
    BNEY HERZLIA ISRAEL
Boca Juniors: Atletico Boca Juniors | BOCA JUNIOR
Bonn: BASKETS BONN | TELECOM BASKETS BONN | TELEKOM BASKET BONN | Telekom Baskets Bonn | Telekom Bonn
Borac Banja Luka: BN Banja Luka | Borac Nektar | Borac Nektar Banja Luka | Borac Nektas Banja Luka |
    OKK Borat Banda Luka
Borac Cacak: BORAC MOZZART | KK Boric Cacak
Boras Basket:
Bornova Belediye: Bornova Bld
Bosco Zagreb:
Bosna Sarajevo: ASA Bosna Sarajevo | Bosna | BOSNA BH | BOSNA BH TELECOM | BOSNA BH Telecom Sarajevo
Boston Celtics: Boston Celtic | Boston Cetics
Boulazac: Basket Dordogne | BOULA ZAC BASKET DORDOGNE | BOULAZAC BASKET | BOULAZAC BASKET DORDOGNE
Bourg-en-Bresse: Bourg | BOURG BASKET | Cosea JL Bourg | Cosea JL Bourg-en-Bresse | JL Bourg | JL Bourg Basket |
    JL Bourg en Bresse | JL BOURG ENN BRESSE | Mincidelice JL Bourg en Bresse | MINCIDELICES JL BOURG
Braunschweig: Basket Loewen Braunschweig | Basketball Loewen Braunschweig | BASKETBALL LOWEN BRAUNSCHWEIG |
    Baskets Braunschweig | Braunchweig | Braunschweig Basket | BRAUNSCHWEIG LOEWEN | BRAUNSHWEIG |
    BS Energy Braunschweig | Loewen Braunschweig | Lowen Braunschweig | New Yorker P. Braunschweig |
    New Yorker Phantoms | New Yorker Phantoms Braunschweig | New Yorker Phatnoms Braunschweig | NYP Braunschweig |
    Phantoms Braunschweig | Stadt Sport Braunschweig | StadtSport Braunschweig |
    SU Medien Baskets Braunschweig Germany
Bree: Euphony Basket Bree | Euphony Bree
Bremen Roosters:
Bremerhaven: Eisbaeren Bremerhaven | Eisbaren Bremerhaven
Breogan: Baloncesto Lugo | Breogan Lugo | CAFES CANDELA BREOGAN | LECHE RIO BREOGAN LUGO | LUGO BREOGAN | Rio Breogan
Brescia: Basket Brescia | BASKET BRESCIA LEONESSA | GERMANI BASKET BRESCIA | GERMANI BRECIA | Germani Brescia |
    GERMANI BRESCIA LEONESA | Germani Brescia Leonessa | Leonessa Brescia | Pallacanestro Brescia
Brindisi: Basket Brindisi | Brindisi Basket | Enel Basket Brindisi | ENEL BRINDISI | HAPPY CASA BRINDISI |
    HAPPYCASA BRINDISI | NEW BASKET BRINDIDI SPA | NEW BASKET BRINDISI | Pallacanestro Brindisi |
    Pallacanetsro Brindisi
Brisbane Bullets:
Brooklyn Nets: Brookly Nets | Brooklyn | Brooklyn Ntes | NETS
Brujos de Guayama:
Brussels: Basic-Fit Brussels | PHOENIX BRUSSELS
Bucaneros de La Guaira: BUCANEROS DE LA GUAIRA (VENEZUELA) | Bucaneros del Guaira | Bucaneros del La Guaira
Burgos: Baloncesto Burgos | Basket Burgos | CB Miraflores Burgos | CLUB BALONCESTO SAN PABLO BURGOS |
    Recoletas Salud San Pablo Burgos | San Pablo Burgos | SAN PABLO INMOBILIARIA BURGOS
Bursaspor: BURSASPOR BASKETBOL | Bursaspor Durmazlar | Bursaspor Info Yatirim | BURSASPORT TURKIA |
    Frutti Extra Bursaspor
Buyukcekmece: AREL UNIVERSITESI BUYUKCEKMECE | AREL UNIVERSITESI BUYUKCEKMECE BASKETBOL | BUTUKCEKMECE BASKETBOL |
    Buyukcekmece Basketball | BUYUKCEKMECE BASKETBOL | BUYUKCEKMECE BELEDIYE ISTANBUL | ONVO Buyukcekmece |
    Tuyap Bukcekmece Basketball
Caceres: Caceres Basket | Caceres Ciudad del Baloncesto
Caciques de Humacao:
Cairns Taipans:
Calgary Surge:
Canaries Basketball Academy:
Cangrejeros de Santurce:
Cantabria Lobos:
Canton Charge: CANTON CHARGE USA NBDL
Capital City Go-Go:
Capitanes de Arecibo:
Capitanes de Ciudad de Mexico: Capitanes Ciudad de Mexico | Capitanes de la Ciudad de México | Mexico City Capitanes
Cariduros de Fajardo:
Casale Monferrato: JB Casale Monferrato | Junior Casale | Junior Casale Monferrato | NOVIPIU JB MONFERRATO
Caserta: BASKET JUVECASERTA SRL | Juve Caserta | Pepsi Caserta
Castellon: Pamesa Castellon
CB Cornella: WTC Cornella
CB Girona: Akasvayu Girona
CB Granada:
CB L'Hospitalet: CB Hospitalet
CB Prat: CB Prat Joventut | CB Prat Juventud
CB Valls: CB Valls Felix Hotel
CB Vic: Akasvayu Ferrer Vic | Akasvayu Vic
Ceba Guadalajara:
Celik Zenica:
Central Hoops Berlin:
Centre Federal: Centre Federal de Basketball | Centre Federal du Basket-Ball | Centre Federal du Basketball |
    Centre Fedral du Basket-Ball | CFBB | CFBB Paris | INSEP | POLE FRANCE | POLE FRANCE BASKETBALL |
    Pole France INSEP | Pole France Paris
Champagne Chalons-Reims: CHALON REIMS | Chalons-Reims | Champagne Basket | Champagne Chalons-Reims Basket
Champville:
Changwon LG Sakers: Changwon Sakers
Charlotte Bobcats:
Charlotte Hornets: CHARLOTTE HORNTES | NBA - CHARLOTTE HORNET
Chemnitz: BV CHEMNITZ 99 | NINERS Chemnitz | NINNERS CHEMNITZ
Cherkasy Monkeys: SK Cherasky Monkeys | SK Cherkassy | SK CHerkassy Monkeys | SK Cherkasy
Chicago Bulls: CHICAGO
Ciudad de Huelva: Huelva CB
Cleveland Cavaliers: CLEVELEND CAVALIERS
Cleveland Charge:
College Park Skyhawks: COLLEGE PARK SHYHAWKS
Cologne: Cologne 99ers | Koeln 99ers | Rhein Energy Cologne | RheinEnergie | RheinEnergie Cologne
Colorado 14ers:
Columbus Riverdragons:
Crailsheim Merlins: CRAILSHEIM MERLINS GMBH | Crailsheim Merllns | Cralisheim Merlins | HAKRO MERLINS CRAILSHEIM |
    Marlin Crailsheim | Merlins Crailsheim
CS Rapid Bucharest: CS RAPID BUCURESTI | Rapid Bucharest
CSK VVS Samara: CSK VVS-Standart Samara region | CSK-VVS Samara region | CVV Samara
CSM Oradea: CSM CSU Oradea | ORADEA - ROMANIA
CSU Asesoft Ploiesti: CSU Asesoft | CSU Ploiesti
CSU Sibiu: CSU Atlassib Sibiu
CUS Torino:
Czarni Slupsk: Energa Czarni Slupsk | Energia Czarni Slupsk
Daegu Orions:
Dafni Athens: AO Dafni
Dakota Wizards:
Dallas Mavericks: DALLAS MAVERICK | DALLAS MAVERICS | Dalllas Mavericks
Delaware 87ers:
Delaware Blue Coats: Delaware Blue Coast
Demir Insaat BB: Demir IBB | DEMIR INSAAT | Demir Insaat Bukcekmece Basketball | Demir Insaat Buyukcekmece Basketball
Den Bosch: Basketball Den Bosch | EiffelTowers Den Bosch
Denain: Denain ASC Voltaire | Denain ASV Voltaire | Denain Voltaire | Denin ASC Voltaire
Denizli Basket:
Denver Nuggets:
Derthona Tortona: Baglietto Derthona Tortona | BERTRAM DERTHONA | BERTRAM DERTHONA BASKET | BERTRAM DERTHONA TORTONA |
    Derthona | Derthona Basket | DERTHONA BASKET S.S.R.L. | Derthona Basket Tortona | Tortona
Detroit Pistons: Detroit | DETROIT NBA NBAGL | Pistons
Dijon: JDA Dijon | JDA Dijon Bourgogne
DJK Wurzburg: DJK S. Oliver Wurzburg
Dnipro: Dnipro Dnepropetrovsk | Dnipro Dnipropetrovsk
Dnipro Azot: SK Dnipro Azot
Don Bosco Livorno:
Donetsk:
Dongguan New Century Leopards: DongGuan Leopards | DonGuan New Century Leopards
Drac Inca: Drac Inca Mallorca
Dubrava Zagreb: Dubrava | KK Dona Dubrava Zagreb
Dubrovnik:
Dunav Stari Banovci: Dunav 2007
Dynamic Belgrade: DYNAMIC | DYNAMIC BG | Dynamic BG Beograd | KK DYNAMIC VIP PAY
Dynamo Moscow: MBC Dynamo Moscow
Dynamo Moscow Region:
Dynamo St Petersburg:
Dziki Warszawa: DZIKI WARSAW
Dzukija Alytus: BC DZUKIJA | Dzukija Altus
Edmonton Stingers:
Egaleo: Egaleo AO
Egis Kormend:
Egronom Best Nis: Egronom Nis | Ergonom Best Nis
Ehingen: EHINGEN URSPRING | Erdgas Ehingen | Erdgas Ehingen Urspringschule | SC Urspringschule Schelklingen |
    SG Urspringschule | Team Ehingen Unsparing | TSG Ehingen | TuS Urspringschule
Elitzur Ashkelon:
Elitzur Netanya:
Elitzur Ramla:
Enisey: BK JENISSEI KRASNOJARSK | Enisey Krasnoyark | Enisey Krasnoyarks | Enisey Krasnoyarsk | Enisy Krasnoyarsk |
    YENISEI
Erdemirspor: Erdemirspor Belediyesi | Erdemispor | Erdermirspor | Erdermispor
Erie BayHawks: ARIE BAY HAWKS G-LEAGUE | Eire Bay Hawks | Erie Bay Hawks
Eskisehir Basket: Eskhiseir Basketball | Eskisehir Basketball | Eskisheir Basket | Eskişehir
Estudiantes: Asefa Estudiantes | CLUB ESTUDIANTES | CLUB ESTUDIANTES SAD | Estudiante Madrid | Estudiantes Madird |
    Estudiantes Madrid | Estudiantes Mdrid | ESTUDIANTES SAD | MOVISTAR ESTUDIANTES
Estudiantes Olavarria:
Etendard de Brest: Etendard Brest
Fabriano Basket:
Fayetteville Patriots:
FC Arges Pitesti:
FC Porto:
Ferentino: FMC Ferentino
Ferrara: Basket Ferrara | Carife Ferrara | Carife Ferrare | Pallacanestro Ferrara
Ferro-ZNTU Zaporozhye: Ferro-ZNTU
Filathlitikos:
Flamengo: Club de Regatas do Flamengo | Clube de Regatas do Flamengo | FLAMENGO BASKETBALL
Florida Flame:
FMP: FMP Belgrade | FMP BEOGRAD | FMP MERIDIAN | FMP SOCCERBET | FMP Zeleknik | FMP Zeleznik
Forca Lleida:
Forli: Libertas Forli | PALLACANESTRO FORLI | PALLACANESTRO FORLI 2.015
Fort Wayne Mad Ants: Fort Wayyne Mad Ants
Fort Worth Flyers: Forth Worth Flyers
Fortitudo Bologna: Climamio Bologna | FortitudoBologna | Fortutudo Bologna
Fos Provence: Fos | Fos Ouest Provence Basket | Fos Provence Basket | FOS SUR MER
Foshan Long Lions:
Franca: Franca Basquetebol Clube | Semi Franca | SESI FRANCA BASQUETE | Vivo/Franca Basquete Sao Paulo
Fribourg: Benetton Fribourg | Olympic Fribourg
Frisco Texas Legends:
Fuenlabrada: Baloncesto Fuenlabrada | Fuenlabarada | Montakit Fuenlabrada
Fujian Sturgeons:
Fundacion CB Granada: COVIRAN GRANADA
G League Ignite: GLeague Ignite | IGNITE G-LEAGUE | NBA G League Ignite
Gary Steelheads:
Gaziantep: Gaziantep Basket | Gaziantep Basketball | GAZIANTEP BASKETBOL | Gaziantep BB | GAZIANTEP BSB |
    Roayl Hali Gaziantep | Royal Hali Gaziantep | Royal Hali Gaziatep
Getafe: Viten Getafe
Giessen 46ers: Giessen | GIESSEN46ERS | Gießen 46ers | JOBSTAIRS GIESSEN 46ERS | LTi Giessen 46ers | MTV 1846 Giessen
Gigantes de Carolina:
Gijon: Gijon Baloncesto
Gimnasia Comodoro Rivadavia: Gimnasia Rivadavia
Gipuzkoa: Bruesa BC | Bruesa-Guipuzcoa BC | Gipuzkoa Basket | Gipuzkoa Basket San Sebastian |
    Gipuzkoa BC San Sebastian | Guipuzcoa Basket | Guipuzcoa BC | Guipuzkoa BC | Lagun Aro Gipuzkoa BC
GKK Sibenik:
Gmunden: Swans Gmunden
Goettingen: BG 74 Goettingen | BG Goettingen | BG Gottingen | Gottingen | MEG Goettingen
Golden State Warriors: Golden St. Warriors | Golden State | Golden State Warrioirs |
    GOLDEN STATE WARRIORS SUMMERLEAGUE
Gornik Walbrzych:
Goyang Orions:
Goyang Sono Skygunners:
Grand Rapids Drive: Grand Rapid Drive
Grand Rapids Gold:
Grand Rapids Hoops:
Gravelines-Dunkerque: BCM Gravelines | BCM Gravelines-Dunkerque | BCM Gravelins-Dunkerque | BMC GRAVELINES |
    CBM Gravelines-Dunkerque | Gravelines
Greensboro Swarm: GREENSBORO SWAM USA | GREENSBORO SWARM - NBDL
Greenville Groove:
Grindavik:
Groningen: BC DONAR GRONINGEN | Capitals Groeningen | Capitals Groningen | Donar Groeningen | GasTerra Flames |
    Hanzevast Capitals
GTK Gliwice: Sauron GTK Gliwice
Guangdong Southern Tigers: CB Guangdong | Guandong Southern Tigers | GUANGDONG SOUTHERN TIGERS - CHINA
Guangxi Weizhuang: Guangxhi Rhinos | GUANGXI CHINA | Guangxi Rhinos
Guangzhou Long Lions: Guangzhou Liu Sui | GUANGZHOU LONGLIONS | Guangzhou Loong Lions | Guangzhou Securities
Guaros de Lara:
Guildford Heat:
Gunma Crane Thunders: Gumma Crane Thunders
Hacettepe University:
Hagen: PHOENIX HAGEN
Hamburg Towers: Veolia Towers Hamburg
Hamilton Honey Badgers: BRAMPTON HONEY BADGERS
Hapoel Afula:
Hapoel Beer Sheva: HAPOEL BE ER SHEVA | ISRAEL HAPOEL SHEVA
Hapoel Eilat: HAPOEL FATTAL EILAT
Hapoel Galil Elyon: Galil Elyon | HAPOEL GALIL ELION | Hapoel Kazrin/Galil Elion | Hapoel Kazrin/Galil Elyon
Hapoel Galil Gilboa Elyon: Galil Gilboa Elyon | Hapoel Galil Gilboa Elion
Hapoel Gilboa Galil: Galil Gilboa | Gilboa Galil | HAPOEL GALIL BILBOA | Hapoel Galil Gilboa
Hapoel Haifa: HAPOEL B CURE LAZXR HAIFA | HAPOEL B-CURE LASER HAIFA
Hapoel Holon: HAPOEL ATSMON HOLON | HAPOEL HULON
Hapoel Jerusalem: HAPOEL BANK JAHAV JERUSALEM | Hapoel Bank Yahav Jerusalem | HAPOEL IERUSALIM | Hapoel Jerualem |
    HAPOEL JERUSALEM (ISRAEL) | HAPOEL JERUSALEM BASKETBALL | HAPOEL JERUSLAEM | Hapoel Midtown Jerusalem |
    Hapoel Migdal | Hapoel Migdal Jerusalem
Hapoel Kfar Saba:
Hapoel Kiryat Tivon:
Heidelberg: HEIDELBERG MLP ACADEMICS | MLP ACADEMICS HEIDELBERG | USC Heidelberg
Helios Domzale:
Hemofarm Vrsac: Hemofarm | Hemofarm Stada | Hemofarm Stada Vrsac | KK Hemofram Vrsac
Honka Espoo: Tapiolan Honka
Houston Rockets:
Huesca:
Huntsville Flight:
Hyeres-Toulon: Hyeres-Toulon Basket | Hyeres-Toulon Var Basket
Ibaraki Robots:
Ibon Niksic:
Idaho Stampede:
Igokea: BC Igokea Aleksandrvoac | BC IGOKEA MTEL ALEKSANDROVAC | Igokea Aleksandrovac | IGOKEA MTEL | KK IGOKEA M TEL |
    KOSARKASKI KLUB IGOKEA
Ikaros Kallitheas: BC Kallitheas
Ilirija: Ilirija Ljubljana | Illirija Ljubljana
Illawarra Hawks: Wollongong Hawks
Ilysiakos: Ilisiakos | Ilysiakos Athens | Ilysiakos Athnes
Imola: A. Costa Imola | AC Imola | Andrea Costa Imola | Zarotti Imola
Incheon ET Land Black Slamer: Inchon ET Land Black SLamer
Indiana Mad Ants:
Indiana Pacers:
Indios de Mayaguez:
Ionikos Nea Filadelfeia: Ionikos NF
Ionikos Nikaias: AO Ionikos Nikaias | AO Ionikos Nikalas | Ionikos Basketball | IONIKOS BC
Iowa Energy:
Iowa Wolves:
Irakleio: Irakleio Crete
Iraklis: Iraklis Thassaloniki | Iraklis Thessaloniki
Ironi Ashkelon:
Ironi Kiryat Ata: IRONI QIRYAT ATA
Ironi Nahariya: Hapoel Ironi Nahariya | Hapoel Nahariya | Ironi Naharya | Ironi Nashariya | Nahariya
Ironi Nes Ziona: IRONI NESS ZIONA | NESS ZIONA
Istanbul BB: Buyuksehir Istanbul | ISTANBUL BBSK | ISTANBUL BSB. | ISTANBUL BUYUKSEHIR BELEDIYESI |
    ISTANBUL BUYUKSEHIR BELEDIYESI SK | Istanbul Buyusehir Beledyiesi
ITU Istanbul: ITU Basket Istanbul
Jena: Science City Jena | TuS Jena
Jiangsu Dragons: Dragons Nanjing | Jiangsu Nangang Dragons Nanjing
Jilin Northeast Tigers: JILIN NORTHEASTERN TIGER BASKETBALL CLUB | Jilin Tigers
Jonava: CBet Jonava | JONAVOS CBET | PETROCHEMA JONAVA
JSA Bordeaux:
Juventus Utena: Juventus | Juventus Stenos | JUVENTUS UTENA LITHUANIA | Juventus Utenas | Juventus Utenos |
    Juventus-LKSK Utenos | UNICLUB CASINO JUVENTUS UTENOS | Utenos Juventus
JuVi Cremona:
Kager Gdynia:
Kalev Tallinn: BC KALEV/CRAMO | BC Kalev/Cramo Talinn | KALEV | Kalev Cramo Tallinn
Kansas City Knights:
KAO Dramas:
Karhu Kauhajoki: Kahru Kauhajoki
Karlovac: Sanac Karlovac | SKK Karlovac
Karlsruhe: BG Karlsruhe
Kaunas Triobet:
Kavala: EK Kavalas | Kavala/panorama | Panorama GS Kavala
Kepez Antalya: Kepez Bld Antalya
Keravnos: Keranvos Strovolou | KERAVNOS STROVOLOU
Khimik Engels:
Khimik Yuzhne: Khimik OPZ Yuzny | Khimik Yuzne | Khimik Yuzny | Khimik-OPZ Yuzhny | Khimki-OPZ Yuzny
Khimki-Podmoskovye: Khimki Podmoskovye Moscow region | Khimki-Podmokovye Moscow Region
King Szczecin:
Klaipeda LCC: Klaipedos LCC TU
Kolossos Rhodes: BC KOLOSSOS | Colossos Rhodes | Colossus Rhode | Colossus Rhodes | Colossus Rhodou | Colossus Rodou |
    KOLOSOS RHODES | Kolosso Rhodou | KOLOSSOS H HOTELS | KOLOSSOS H. HOTELS RODOU | Kolossos Rodou | Kolossou Rhodes |
    VAP Kolossos | VAP Kolossos Rodou
Konyaspor: Konyaspor Basketball | Torku Konyaspor | Torku Konyasport
Koper Primorska: KK Koper | KOPAR PRIMORSKA | Primorska | Primorska Koper
Koping Stars:
Kortrijk Spurs: HOUSE OF TALENTS KORTRIJK SPURS
Kotwica Kolobrzeg: Kotwicca Kolobrzeg | SKK Kotwica Kolobrzeg
Kouvot Kouvola:
KR Reykjavik:
Krasny Oktyabr Volgograd: Krasny Oktybar Volgograd | KRASNYI OCTIABR, VOLGOGRAD | Oktybar Volgograd
Krasnye Krylia: Karsnie Krilya Samara | Krasne Krilya Samara | Krasne Krylia Samara | Krasnie Krilya |
    Krasnie Krilya Samara | Krasnie Krylia | Krasnie Krylia Samara | Krasnye Krylia Samara
Krka Novo Mesto: Kirk Novo Mesto | KK KRKA-SLOVENIA | Krka
Krusevac:
Kuwait SC: AI KUWAIT SC | KUWAIT CLUB
La Coruna: BASKET CORUNA | Basquet Coruna | Coruna | Leyma Coruna
La Palma: AB La Palma | UB La Palma
Laivite Klaipeda:
Lakeland Magic:
Larissa BC:
Latina: AB Latina | Latina Basket
Lavovi 063: Lavovi 063 Belgrade
Lavrio: GS Lavrio | GS LAVRIO MEGABOLT | LAVRIO AEGEAN CARGO
Le Havre: SRB Le Havre | STB Le Havre
Le Portel: ESSM Le Portal Cote d’Opale | ESSM Le Portel | ESSM Le Portel Cote d'Opale | ESSM Le Porter Cote d’Opale
Legia Warsaw: LEGIA WARSZAWA
Leiden: Zorg and Zekerheid Leiden | ZZ Leiden
LenVo St Petersburg:
Leon: Baloncesto Leon | Leon Caja España
Leones de Ponce: LEONS DE PONSE
Leones de Santo Domingo: LIONES DE SANTO DOMINGO
Leuven Bears: Basket Groot Leuven | Basket Leuvem | Basket Leuven | Lueven Bears
Levallois SCB:
Levanga Hokkaido: Levanga Hokkaido Sapporo
Levski Sofia: LEVSKI 1914
Liaoning Flying Leopards: Lianing Panpan Hunters | Lianoing Jiebao Hunters | Liaoning Hunters |
    Liaoning Jiebao Hunters
Libertad Sunchales: LIBERTAD DE SUNCHALES
Liege: Liege Basket | Liege Basketball
Liepaja:
Liepajas Lauvas:
Lietkabelis: 7BET-LIETKABELIS | 7Bet-Lietkabelis Panevezys | Kalnapilis Panevezys | KKSC PANEVEZYS |
    Lietkabelis Panevezys | Lietkableis Panevezys | Panevezys | Panevezys Aukstaitija | Panevezys Liatkabelis |
    Panevezys Lietkabelis
Lille: Lille Metropole | Lille Metropole Basket
Limburg United: EVL Baskets Limburg
Lions Vrsac:
LKKA Zalgiris:
Lleida Basquet: Caprabo Lleida | Lleida | PP Lleida
Lobnya: Lobnya Moscow region
Lokomotiv Novosibirsk:
Lokomotiv Rostov: Lokomotiv Rostov na Donu
Lokomotive Bernau: Lokomotiv Bernau | SSV Locomotive Bernau | SSV Lokomotiv Bernau | SSV Lokomotive Bernau
London Lions:
Long Island Nets: LONG ISLANDS NETS
Los Angeles Clippers:
Los Angeles D-Fenders:
Los Angeles Lakers: LA LAKERS, NBA | Lakers
Lovcen Cetinje: KK Cetinije Lovcen | Lovcen
Ludwigsburg: EnBW Ludwigsburg | EnBW Lugdwigsburg | LUDWIGSBURG RIESEN | LUDWISBURG | MHP LUDWISBURG |
    MHP RIESEN Ludwigsburg | MHP RIESEN LUDWIGSWURG | MHP Risen Ludwigsburg | Neckar Ludwigsburg | RIESEN LUDWIGSBURG
Maccabi Ashdod: Maccabi Ashod
Maccabi Haifa: Maccabi Haifa Bazan | MACCABI HUNTER HAIFA
Maccabi Raanana: Maccabi Ironi Raanana
Maccabi Rishon LeZion: MACCABI RISHO LE ZION | Maccabi Rishon | Maccabi Rishon Le Zion | Maccabi Rshon Le Zion
Maine Celtics:
Maine Red Claws: D LEAGUE MAINE RED CLAWS | Main Red Claws | RED CLAWS
Makedonikos Kozani:
Manisa: GLINT MANISA BASKET | Manisa Basket | Manisa BB | MANISA BBSK | MANISA BSB
Manresa: BASKET MANRESA | Basquest Manresa | Basquet Manresa | BAXI Manresa | BAXI MANRESA SPAIN | ICL MANRESA |
    Kids&Us Manresa | Manresa Basquet
Mantoulidis: Mas Mantoulidis | Mas Mantulidis
Mantova: Pallacanestro Mantova | PALLACANESTRO MANTOVANA | STAFF MANTOVA
Maxima Roma:
Mazeikiai:
Mega Basket: BC Mega Belgrade | BC Mega Bemax Belgrade | BC Mega Ishrana Belgrade | BC Mega Sremska Mitrovica |
    MAGA BEMAX | Mega | Mega Aqua Monta | Mega Basket Belgrade | Mega Bemax | Mega Leks | Mega Leks Belgrade |
    MEGA MIS | MEGA SOCCER BET | MEGA SOCCERBET | MEGA SUPERBET | Mega Vizura | Mega Vizura Belgrade
Melbourne South Dragons:
Melbourne Tigers:
Melbourne United:
Melilla: Caja Rural Melilla | CLUB MELILLA BALONCESTO | Melilla Baloncesto | Melilla Balonceto |
    Melilla Ciudad del Deporte
Memphis Grizzlies: GRIZZLIES MEMPHIS | MEHMPHIS GRIZZLIES | Memohis Grizzlies | MEMPIS GRIZZLIES NBA SUMMERLEAGUE
Memphis Hustle: HUSTLE MEMPLHIS
Menorca: HESTIA MENORCA | Llanera Menorca | Menorca Basquet | Vive Menorca | ViveMenorca
MENT Vassilakis:
Merkezefendi: Merkefezendi BB Denizli | Merkefezendi Beledyiesi Denizli Basket | MERKEZEFENDI BELEDIYESI |
    MERKEZEFENDI BELEDIYESI DENIZLI | Merkezefendi Belediyesi Denizli Basket | Merkezefendi Beledyiesi Denizli Basket |
    MERKEZEFENDI DENIZLI | YUKATEL MERKEZEFENDI BELEDIYESI | YUKATEL MERKEZEFENDI BELEDIYESI BASKET
Mersin BB: MERSIN | Mersin Belediyesi | MERSIN BSB | Mersin Buyuk Belediyesi | Mersin Buyuksehir Belediye |
    Mersin Buyuksehir Belediyesi | MERSIN BUYUKSEHIR BELEDIYESPOR | MERSIN SPOR
Metalac Valjevo: BC METALAC | KK Valjevo | Metalac Valijevo
Metropolitans 92: BOULOGNE - LEVALLIUS | Boulogne Levallois Metropolitans | BOULOGNE LEVALLOIS METROPOLITANS92 |
    Boulogne Metropolitans | Boulogne Metropolitans 92 | Boulone Metropolitans | LEVALLOIS METROPOLITAN |
    Levallois Metropolitans | METROPOLITAN 92 | METROPOLITANS | Metropolitans92 | Paris Levallois | PARIS LEVALOS
Metros de Santiago:
Mets de Guaynabo: METZ DE GUAYNABO
Miami Heat: Maiami Heat | MAIMI HEAT
Milwaukee Bucks: MILLWAUKEE BUCKS | MILWAUKEE
Minnesota Timberwolves: MINISOTTA NBA | Minnesota Timebrwolves | Monnesota Timberwolves | Timberwolves
Mitteldeutscher BC: Mitteldeutscher BC Weissenfels
MKS Dabrowa Gornicza:
Mladost:
Mobis Phoebus: HUNDAY MOBIS PHOEBUS | Ulsan Hyundai Mobis Phoebus | Ulsan Phoebus
Mons-Hainaut: Belfius Mons-Hainaut | Dexia Mons-Hainaut
Montecatini: Montecatini Sporting Club | RB Montecatini | SC Montecatini | Sporting Club Montecatini |
    sporting Montecatini | SS Montecatini
Montegranaro: PODEROSA PALLACANESTRO MONTEGRANARO | Premiata Montegranaro | SS Montegranaro | SS Sutor Montegranaro |
    Sutor Montegranaro
Monthey: BBC MONTHEY
Mornar Bar: MORNAR | MORNAR BARSKO ZLATO
Motor City Cruise:
Murcia: Polaris Murcia | UCAM Murcia | UCAM Murica | UNIVERSIDAD CATOLICA DE MURCIA CB
MZT Skopje: MZT Skopje Aerodrom | MZT Sopje
Namika Lahti:
Nanjing Monkey Kings: Jiangsu Tongxi | Jiangsu Tongxi Monkey Kings | NANJIN | Nanjing Monkey King |
    Nanjing Tong Monkey Kings | Nanjing Tongxi Monkey Kings
Nantes: HERMINE DE NANTES | Nantes Atlantique | Nantes Basket
Napoli Basket: GEVI NAPOLI | Napoli Basketball
Nea Kifisia: AE Nea Kifisia Athens | AO Nea Kifisia Athens
Near East:
Nevezis: Kedainiai Nevezis | KEDAINIU NEVEZIS | KEDAINIU NEVEZIS-OPTIBET | Kedainiu Nevezys | Nevezis Kaidenai |
    Nevezis Kedainai | Nevezis Kedainiai | NEVEZIS-OPTIBET | NEVEZIS-OPTIBET KEDAINIAI | Vevezis Kedainiai
New Jersey Nets:
New Mexico Slam:
New Mexico Thunderbirds:
New Orleans Hornets:
New Orleans Pelicans: New Orlans Pelicans | New Orlean Pelicans | New Orlenas Pelicans | PELLICANS NEW ORLEANS
New York Knicks: New Yirk Knicks
New Zealand Breakers: New Zealander Breakers
NGU Novosibirsk:
Ningbo Rockets:
Norrkoping Dolphins: Norkopping Dolphins | Norrkoping Dophins
North Charleston Lowgators:
Northern Arizona Suns:
Notec Inowroclaw: Inowroclaw | ITK Inowroclaw | ITK INowroclw
Novum Lublin: KKS Novum Lublin
Nymburk: Basketball Nymburk | CEZ Basketball Nymburk | CEZ Nymburk | CEZ Nymburk Basketball | ERA BASKETBALL NYMBURK |
    ERA NYMBURK
Obradoiro: CAB OBRADOIRO | MOMBUS OBRADOIRO | MONBUS OBRADOIRO | MONBUS OBRADOIRO SANTIAGO | Obradoiro CAB |
    OBRADOIRO CAB SAD | Obradorio CAB | OBRAIDORO CAB SPAIN | Rio Natura Monbus |
    SANTJAGO DE KOMPOSTELOS MONBUS OBRADOIRO | Xacobeo Obradoiro | Xacobeo Oradoiro
Obras Sanitarias: ATLETICO OBRAS SANITARIAS | Obras Sanitarias Buenos Aires
Ogre:
OKK Belgrade: OKK Beograd
Oklahoma City Blue:
Oklahoma City Thunder: OHLAHOMA CITY THUNDER | Oklahoma City Thunders | OKLAHOMA THUNDER
Olimpia Venado Tuerto:
Olin Edirne: Olin Edirne Basketball
Olympia Larissa: Olimpia GE Larisa | Olimpia Larissa
Ontario Clippers:
Oostende: BC OSTENDE TELENET | FILOU OOSTENDE | OOSTENDES FILOU | Telenet Oostende | Telenet Ostend |
    Telindus Oostende
Orange Academy Ulm: Orange Academy | Orange Academy Ullm | OrangeAcademy Ulm
Orlandina: BETALAND CAPO D ORLANDO | Capo d'Orlando Basket | Orlandina Basket | Orlandina Basket Capo d'Orlando |
    Orlandina Capo d'Orlando | Upea Capo D'Orlando
Orlando Magic: Orando Magic
Ormanspor: OGM ORMANSPOR | OGM Ormanspor Ankara | ORMANSPOR BASKETBOL
Orzinuovi: PALLACANESTRO ORZINUOVI
Osceola Magic:
Ottawa BlackJacks:
Ourense: Club Ourense Baloncesto | OURENSE BALLONCESTO SAD
Ovarense: Ovarense Aerosoles
Oviedo: ALIMERKA OVIEDO | Baloncesto Oviedo | LIBERBANK OVIEDO
Oyak Bursa:
Ozzano: Ozzano Basket
Palencia: ALimoentos de Palencia | CHOCOLATES TRAPA PALENCIA | Faymasa Palencia | Palencia Baloncesto |
    Palencia Basket | ZUNDER PALENCIA
Paleo Faliro: Paleo Faliro Piraeus | Paleous Faliro
Pallacanestro Treviso: Benetton | Benetton Basket | Benetton Basket Treviso | Benetton Tamoil | Benetton Treviso |
    Treviso
Palma: Palma Air Europe | Palma Aqua Magica
Panelefsiniakos: Panelefsiniakos AOK Eleusina | Panelefsiniakos Eleusina | Panelesfsiniakos AOK Eleusina
Panellinios: Panellinios Athens | Panellinios GS Athens | Panellinios OPAP Athens | Panellinos BC Athens |
    Panellnios Athens
Panevezio Sporto Centras: PANEVEZIO SC
PAOK Thessaloniki: PAOK | PAOK Thassaloniki | PAOK Thesaloniki | SALONIKI PAOK
Papagou: Papagou Athens
Paris Racing: Paris Basket Racing | Paris Racing Basket | Paris RB | PRB | PSG Racing Paris | Racing Paris Basket
Parklji Bezigrad:
Parma Perm: Parma | Parma Basket Perm | PARMA PERI-PERM | PARMA-PARI PERM
Pau-Orthez: EB Pau-Lacq-Orthez | EB Pau-Orhtez | EB Pau-Ortehz | EB Pau-Orthez | ELAN BARNAIS PAU LACQ ORTHEZ |
    ELAN BEARNAIS | ELAN BEARNAIS PAU LACQ ORTHEZ | Elan Bearnais Pau-Orthez | ELAN BEARNEIS PAU-LACQ-ORTHEZ |
    PAU-LACQ-ORTHEZ | Pau-Lacq-Orthez ProA team
Pavia: NP Pavia | Nuova Pallacanestro Pavia | Nuova Pallacanetsro Pavia | Pallacanestro Pavia
PBG Basket Poznan: PBG Poznan Basket
Penas Huesca: Levitec Huesca | Pensa Huesca
Pepinster: Go-Pass Verviers Pepinster | RBC Verviers-Pepinster | VERVIER PEPINSTER | Verviers-Pepinster |
    VOO Verviers Pepinster
Peristeri: PERISTEI BC | Peristeri Athens | PERISTERI BETSSON | Peristeri GS Athens | Persisteri Athens | Persiteri
Perlas Vilnius: BC Perlas | Perlas-MRU Vilnius | SKK-Perlas Vilnius | SSK Perlas Vilnius
Pertevniyal: Perteniyal Istanbul | Pertevniyal Istanbul | Pertevnyal | Pertevnyal Istanbul | Pertevtiyal Istanbul |
    Perteynival
Perth Wildcats: PERTH
Pesaro: Basket Pesaro | CARPEGNA PESARO | PEZARO CONSULTINVEST | Scavolini | Scavolini Pesaro | ScavoliniPesaro |
    US Scavolini Pesaro | US Victoria Libertas Pesaro | Victoria Libertas Pesaro | VL PESARO
Petrochimi Bandar Imam: Bandami Imam Harbour | Petrochimi Bandar | Petrochimi Bandar Imam Harbour |
    PETROSHIMI BANDAR IMAM
Philadelphia 76ers: 76ERS PHILADELPHIA | Philadelphia | PHILADELPHIA 76 | PHILADELPHIA 76 ERS
Phoenix Suns: Phoneix Suns
Pieno Zvaigzdes: Peno Zvaigzdes Pasvalys | Pieno Zvaigzdes Pasvalys
Pinheiros: EC Pinheiros/Sky Sao Paulo | ESPORTE CLUBE PINHEIROS - BRAZIL | Pinheiros Basquete | Sporte Club Pinheiros
Piratas de Quebradillas: Pirates de Quebradillas | QUEBRADILLAS | Quebradillas Pirates
Pistoia: Basket Pistoia | Giorgio Tesi Group Pistoia | Gruppo Tesi Pistoia | Pistoia Basket | PISTOIA BASKET 2000 |
    THE FLEXX PISTOIA
PKK Szczecin:
Plasencia: Club Baloncesto Plasencia | Plasencia Galco
Plastik Solin: Plastic Solin
PMS Moncalieri:
PMS Torino: PMS Turin
Poitiers: Poitiers Basket | POITIERS BASKET 86 | Union Poitiers | Union Poitiers Basket | UNION POITIERS BASKET 86 |
    Unon Poitiers Basket
Polet Keramika Novi Becej:
Politechnika Warszawa: AZS Politechnica Warszawska | AZS Politechnika Warszawa
Politekhnika Halychyna:
Polonia 2011 Warszawa:
Polonia Warszawa: PEC Polonia Wrszawa | Polonia Warbud Warszaw | Polonia Warsaw | Polonia Warszaw
Polpak Swiecie:
Polzela: Hoopsi Polzela | Hopsi Polzela | KK Kovinotehna Savinjska Polzela | Savinski Hopsi Polzela
Portland Trail Blazers: Portland TrailBlazers
Postojna: PJ Postojina | Postojina
Prienai: CBET PRIENAI | CBET PRINAI | Labas GAS Prienai | Prienai CBet | Prienai Rudupis | Prienu-Birstono Vytautas |
    Rudupis Pirenai | Rudupis Prienai | Rudupis Prienu | Skycoop Prienu | Tonybet Prienai | Vytautas Prienu
Prometey: Prometey Slobozhanske | SC PROMETEY KAMIANSKE
Promitheas Patras: ASP Prometheus Patras | ASP Promitheas Patras | Promitheas | PROMITHEAS PATRA
Pulkovo St Petersburg: Pulkovo
Pusan KTF Magic Wings: Pusan
Qingdao Eagles: Qingdao Double Star | Qingdao Double Star Eagles | QUINGDAO DOUBLESTAR
Quimper: Quimper Basket | Quimper UJAP | UJAP QUIMPER
Rabotnicki Skopje: KK RABOTNICKI
Radnicki Belgrade:
Radnicki Kragujevac:
Ragusa: Virtus Ragusa
Ramat Gan: Ironi Ramat Gan | Maccabi Ironi Ramat Gan | Maccabi Ramat Gan | Maccai Ironi Ramat Gan
Ramat Hasharon:
Raptors 905: Raptors 095 Missisaugua | Raptors 095 Mississauga | Raptors 905 Missisauga | Raptors 905 Mississauga |
    Toronto 095 | Toronto 905 | TORONTO RAPTORS 905
Rasta Vechta: SC RASTA VECHTA | VECHTA
Reales de la Vega:
Reflex Belgrade: BC Reflex
Reggio Emilia: EMILIO REDZIO GRISSIN BON | Grissin Bon Reggio Emilia | Pallacanestro Reggiana |
    PALLACANESTRO REGGIANA - ITALY | Pallacanestro Reggiana Reggio Emili | Pallacanestro Reggiana Reggio Emilia |
    PALLACANESTRO REGGIANA SRL | Pallacanestro Reggio Emilia | Reggiana | Reggiana Reggio Emilia
Reno Bighorns: BIGHORNS
Reyer Venezia: REYER VENEZIA MESTRE | Reyer Venica | Reyer Venice | S.S.P. REYER VENEZIA MESTRE | UMANA REYER VENEZIA |
    Umana Reyer Venice | VENEZIA | Venice
RheinStars Cologne: RHEINSTARS KOELN | RHEINSTARS KOLN
Ribola Kastela:
Rieti: AMG Sebastiani Rieti | NS Rieti | Rieti Basket | Sebastiani Rieti
Rigas Zelli: Riga Zelli
Rijeka: Croatia Rijeka | Kvarner Rijeka
Rinascita Basket Rimini:
Rio Grande Valley Vipers: io Grande Valley Vipers | Rio Grande Valley | Rio Grande Vipers | VIPERS RIO GRANDE VALLE
Rip City Remix:
Rist Wedel: SC RIST WEDEL
Roanoke Dazzle:
Rockford Lightning:
Roma Basketball: BC Roma
Rosa Radom: ROSA RADOM, POLAND
Roseto: Basket Roseto | Roseto Basket | Roseto Basket Town | Roseto Bsket Town | Roseto Sharks
Rostock Seawolves: Rostock | ROSTOCK SEAWOLVES GERMANY BBL
Rouen: Rouen Basket | Rouen Metropole Basket | SPO Rouen Basket
Rudes Zagreb:
Sacramento Kings: SACRAMENTO KINKGS | Scramento Kings
Sagesse: C.S. SAGESSE | Sagesse Al Hekmeh Beirut | Sagesse Beirut
Saint-Etienne:
Saint-Quentin: SAINT-QUENTIN BASKET-BAL | SAINT-QUENTIN BASKET-BALL | Saint-Quentin Basketball | SAINT-QUENTIN BB |
    St. Quentin
Sakalai Vilnius: Sakalai
Sakarya BB: A. SAKARYA BUYUKSEHIR BELEDIYE BASKETBOL | Sakarya | Sakarya Basketball | SAKARYA BSB |
    Sakarya Buyuksehir Basketball
Sakhalin: PSK Sakhalin Yuzhno | PSK Sakhalin Yuzhno-Sakhalinsk
Salon Vilpas:
Salt Lake City Stars: Salt Lake Stars
Samsun BSB Anakent: SAMSUN BUYUKSEHIR BELEDIYE ANAKENT
San Antonio Spurs: San Antonio
San Diego Clippers:
San Lorenzo de Almagro: San Lorenzo
San-en NeoPhoenix:
Sant Josep Badalona:
Sant Josep Girona:
Santa Cruz Warriors: D-LEAGUE SANTA CRUZ WARRIORS
Santeros de Aguada:
SC Derby: SC DERBI | SC Derby Pdogorica | SC Derby Podgorica | Studentski Centar | Studentski Centar Podgorica
Scafati: LONGOBARDI SCAFATI BASKET ACQUISTA BIGLIETTI | Scafati Basket
Scaligera Verona: Scaligera Basket Verona | TEZENIS SCALIGERA VERONA | TEZENIS VERONA | Verona
Scarborough Shooting Stars:
Seattle SuperSonics:
SEFA Arkadikos:
Sevilla: Baloncesto Sevilla | Baloncesto Seville | BETIS BALONCESTO SAD | Betis Sevilla | Betis Svilla |
    Caja San Fernando | Cajasol Sevilla | Cajasol Seville | CB Seville | CDB SEVILLA SAD | CSF Sevilla | CSF Seville |
    Real Betis | Real Betis Baloncesto | REAL BETIS ENERGIA PLUS | REAL BETIS SEVILA | Real Betis Sevilla |
    REAL BETIS SEVILLE | Sevilla Baloncesto | Sevilla CSF
Shandong Heroes: SHANDONG | Shandong Flaming Bulls | Shandong Flying Bulls | Shandong Golden Stars |
    Shandong Hi-Speed Kirin
Shanghai Sharks:
Shanxi Loongs: Shanki Zhongyu | Shanxi Brave Dragons | Shanxi Longs | Shanxi Zhongyu
Shenzhen Aviators: SHENGZHEN AVIATORS | Shenzhen Leopards
Siauliai: AB Siauliai | ABRO-Universitetas Siauliai | Siauliai Basketball | Siauliai Siauliai | SIAULIU SIAULIAI
Sibenik:
Sibenka: Sibenka Sibenik
Sichuan Blue Whales:
Silute:
Sioux Falls Skyforce: SIOUX FALL SKY FORCE | Sioux Falls Akyforce | Sioux Falss Skyforce | Six Falls Skyforce
Siroki Brijeg: CBC SIROKI BRIJEG | HKK Siroki | HKK Siroki Primorka | Siroki | Siroki Eronet | Siroki Hercegtisak
Skofja Loka: Loka Kava Skofja Loka | LTH Skofja Loka | Mercator Skofja Loka | TCG Skofja Loka
Skonto Riga:
Skyliners Frankfurt: Frankfurt Skyliners | Fraport Skyliners | Fraport Skyliners Frankfurt | Freeport Skyliners |
    Freeport Skyliners Frankfurt | Skyliners | SKYLINERS GMBH
Slask Wroclaw: WKS SLASK WROCLAW
Sloboda Tuzla: Sloboda Dita Tuzla
Sloga Kraljevo: KK Sloga Kralijevo
Slovan Ljubljana: BC SLOVAN | Geoplin Slovan | KD Slovan | KD Slovan Ljubljana
Smederevo: 1953 Smederevo | Smederevo 1953
SMS PZKosz: OSSM PZKosz Sopot | SMS PZKosz Warka | SMS PZKosz Wladyslawowo
SO Maritime Boulogne:
Sokhumi Tbilisi:
South Bay Lakers:
South East Melbourne Phoenix:
Spars Sarajevo: KK SPARS | KK Spars Sarejevo | OKK Spars Sarajevo | Spar Sarajevo | SPARS ZIRAAT BANK | SPARS-REALWAY
Sparta Prague:
Spartak:
Spartak Pleven:
Spartak Primorye: SPARTAK PRIMORIE | Spartak Primorie Vladivostok | Spartak Primorje Valdivostok |
    Spartak Primorje Vladivostok | Spartak Vladivostok
Spartak St Petersburg: Spartak S. Petersburg | Spartak Saint Petersburg
Spartak Subotica:
Spartak Vidnoye: Spartak Vidnoye Moscowskaya Oblast
Split: KK Slipt | KK Slit
Spojnia Stargard: LKS Stargard Szczecinski
Springfield Armor:
Stal Ostrow: BM SLAM STAL OSTROW WLKP | BM STAL OSTROW WIELKOPOLSKI | OSTROVO STAL POLAND | Stal Ostrow Wielkopolski |
    Stal Ostrow WLKP
Starogard: POLPHARMA GDANSKI | Polpharma Starogard | POLPHARMA STAROGARD GDANSKI | SKS Polpharma Starogard |
    SKS Starogard | SKS Starogard Gdansk | SKS STAROGARD GDANSKI | Starogard Gdansk | Starogard Gdanski
Start Gdynia: KS Start Gdynia
Start Lublin: TBV Start Lublin
Starwings Basel: STARWINGS BASKET REGIO BASEL
Steaua Bucharest: Steaua CSM Bucarest | Steaua CSM Bucharest | STEAUA CSM EXIMBANK | Steaua CSM EximBank Bucharest
Stella Azzurra Roma: Stella Azzurra | Stella Azzurra Rome
Stockton Kings: Stockton | STOCKTON KINGS NBA GLEAGUE
Sundsvall Dragons:
Sutjeska Niksic: KK SUTJESKA | SUTJESKA NIKSIC MONTENEGRO
Sydney Kings: Sydeny Kings
Szolnoki Olaj: Szolnok Olaj | Szolnok Olnaj | Szolnoki Olajbanyasz | Szolnoki Olnaj
Tartu Rock:
Tartu Ulikool: MTU TARTU ULIKOOLI AKADEEMILINE KORVPALLIKLUBI
Tasmania JackJumpers:
TED Ankara: Ankara Ted Kolejliler | Aykon TED Ankara Kolejliler | Kolejliler Ankara | Mydonose Kolejliler Ankara |
    TED Ankara Kolejliler | Ted Koleililer Ankara | TED Kolejliler Ankara
Tekelspor: Tekelspor Istanbul
Teksut Bandirma:
Tenerife: CANARIAS 1939 BC | CB 1939 Canarias | CB 1939 CANARIAS SAD | CB Canarias | CB Canarias Tenerife |
    Iberostar Canarias Tenerife | IBEROSTAR TENERIFE | IBEROSTAR TENERIFFA | La Laguna Tenerife | LALAGUNA TENERIFE |
    LENOVO TENERIFA | LENOVO TENERIFFA | NAUTICO TENERIFE | TENERIF | Tenerife Baloncesto | Tenerife CB Canarias
Tenerife Rural:
Teramo: BancaTercas Teramo | Teramo Basket
Texas Legends: Texas Legend | TEXAS LEGENGS
Tianjin Gold Lions: Tianjin Pioneers | TIANJIN RONGGANG | Tianjin Ronggang Pioneers | TianJin Steel
Tizona Burgos: Grupo Ureta Tizona Burgos | UBU TIZONA BURGOS
Tofas Bursa: Tofas | TOFAS SK | TOFAS SPORTS | TOFAS SPORTS CLUB | TUFAS
Toronto Raptors: NBA - TORONTO RAPTORS | TORONTO TAPTORS
Trabzonspor: Trabzonspor Basketball | Trabzonspor Basketbol | Trabzonspor Medical Park | Trbzonspor Basketball
Trapani Shark: Basket Trapani | LIGHTHOUSE TRAPANI | PALL TRAPANI | Pallacanestro Trapani | Trapani | TRAPANI SHARKS
Trefl Sopot: TREFEL SOPOT | Trefl | TREFOIL SOPOT
Trento: Aquila Basket Trento | Aquila Trento | AQUILA TRENTO BASKET | DOLOMINI ENERGIA TRENTO |
    DOLOMITI ENERGIA TRENTINO | Dolomiti Energia Trento
Treviso Basket: DE LONGHI TREVISO | NUTRIBULLET TREVISO | TVB TREVISO BASKET
Trier: GLADIATORS TRIER | TBB Trier | TVG Baskets Trier | VET-CONCEPT GLADIATORS TRIER
Trieste: ALLIANZ PALLACANESTRO TRIESTE | ALLIANZ TRIESTE | ALMA TRIESTE | NP Trieste | PALACANESTRO TRIESTE |
    PALL. TRIESTE | Pallacanestro Trieste
Triglav Kranj: KK Kranj | TRIGLAV
Triumph Lyubertsy: Triumoh Lyubersty | Triumph | Trumph Lyubertsy
Trotamundos de Carabobo: Cocodrilos de Carabobo
TSG GhostHawks:
Tsmoki Minsk: BK Minsk 2006
Tubingen: Tigers Tubingen | Tigers Tuebingen | Tubingen Sportverein | WALTER TIGERS TUBINGEN | Walter Tigers Tuebingen |
    Walters Tigers Tuebingen | WT Tuebingen
Tuborg Izmir:
Tulsa 66ers:
Turk Telekom: TURK TELECOM | Turk Telecom Ankara | Turk Telecom Basket | Turk Telekom Ankara |
    TURK TELEKOM SPOR KULUBU | Turk Telekon Ankara
TuS Lichterfelde: TusLi
U-BT Cluj-Napoca: Cluj | Cluj-Napoca | U-BANCA TRANSILVANIA | U-BANCA TRANSILVANIA CLUJ-NAPOCA
Udine: Amatori Basket Udine | Amatori Udine | Snaidero Udine
Ulkerspor: Ulker | Ulker Istanbul | Ulker Sports Club Istanbul
Ulm: ratiopharm Ulm | SSV Ulm | ULM RATIOPHARM
Unelco Tenerife:
Unia Tarnow:
Unicaja Macias:
Universitet Surgut: Universitet Yugra Surgut | University Surgut
UPV Alava: Araba Gorago Alava
Ural Ekaterinburg: Euras Ekaterinburg | Ural Ekaterinbug | Ural Ekaterinenburg
Ural Great Perm:
Usak Sportif: MURATBEY USAK SPORTIF | Usaf Sportlif | Usak Sportif Basketball | USAK SPORTIF TURQUIA | Usak Sportlif |
    Usak Sportlif Basketball | Usak Sportlif Basketbol
Usce Belgrade:
USK Prague: USK PRAGA
Utah Flash:
Utah Jazz:
Utah Snowbears:
Valladolid: CB Ciudad de Valladlid | CB Vallaolid | Forum Valladolid | GC Valladolid | Grupo Capitol Valladolid
Valley Suns:
Valmiera: BK Vlamiera | SK Valmiera | VALMIERA GLASS VIA | Valmiera/ORDO
Vancouver Bandits:
Vanoli Cremona: Cremona | GUERINO VANOLI BASKET | Vanoli Basket | Vanoli Basket Cremona | Vanoli Soresiina
Vaqueros de Bayamon:
Varese: Cimberio Varese | OPENJOBMETIS VARESE | PALACANESTRO VARESE | PALL. VARESE | Pallacanestro Varese |
    VARESE, ITALY | Whirlpool Varese
VEF Riga: VEF
Ventspils: BK Venstpils
Ventspils Augstskola: BK Ventspils augustskola
Veroli: Prima Veroli | Veroli Basket
Vichy: JA Vichy | JA Vichy Basket | Jean D’Arc Vichy Clermont Metropole | Vichy Basket | VICHY CLERMONT METROPOLE
Vigo: Gestiberica Vigo
Viola Reggio Calabria: NB Viola | NB Viola Reggio Calabria | NP Viola Reggio Calabria | Nuova Viola Reggio Calabria |
    Nuovo Basket Viola Reggio Calabria
Vita Tbilisi:
Vizura Belgrade:
Vojvodina Novi Sad: BC Novi Sad | NIS Vojvodina | Vojovodina Novi Sad | Vojvodina | Vojvodina Srbijagas
Vrsac:
Washington Wizards: Washingotn Wizards | WASHINGTON WIZRADS
Welcome Montevideo:
Westchester Knicks: WESTCHESTER KNIKS USA
Windy City Bulls: Wind City Bulls
Wingate Academy: Wingate Academy Netanya
Wisconsin Herd: WISCINSIN HERD
Wolves Vilnius: Wolves | Wolves Twinsbet Vilnius
Wonju DB Promy: DB Promy | WONJU DB
Wurzburg: Oliver Baskets Wurzburg | Oliver Wurzburg | s.Oliver Baskets Wurzburg | S.OLIVER WUERZBURG |
    S.OLIVER WURZBURG | Wuerzburg | WUERZBURG BASKETS | WURZBURG BASKET | Wurzburg Baskets
Xinjiang Flying Tigers: Xinjiang Gyang Hui Flying Tigers
Yakima Sun Kings:
Yesilgiresun: Yeselgiresun Belediye | Yesilgiresun Basket | Yesilgiresun Belediye | YESILGIRESUN BELEDIYESPOR |
    Yesilgiresun Beledyie
Yesilyurt: Yesilyurt IIstanbul | Yesilyurt Istanbul
Yokohama B-Corsairs: YOKAHAMA B-CORSAIRS
Zabok:
Zadar: Borik Puntamica Zadar | Pudmika Zadar
Zaglebie Sosnowiec:
Zaragoza: Baloncesto Zaragoza | BASKET ZARAGOZA | BASKET ZARAGOZA 2002 | BASKET ZARAGOZA 2002 SAD CASADEMONT ZARAGOZA |
    BASKET ZARAGOZA 2002, SAD | CAI Zaragoza | CASADEMONT ZARAGOZA | TECNICONTA ZARAGOZA | TECNYCONTA ZARAGOZA |
    Zaragoza Basket | ZARAGOZA, SPAIN | Zaragzoa CB
Zdravlje Leskovac:
Zhejiang Golden Bulls: Zhejiang Chouzhou Bank | Zhejiang Chouzou Bank | Zhejiang Chuozhou
Zhejiang Lions: Guangsha Lions | Zehjiang Guangsha Lions | Zhejiang Guangsha | Zhejiang Guangsha Lions
Zlatorog Lasko: Pivovarna Lasko | Zaltorog Lasko
Zrinjevac Zagreb: Zrinjevac
"""

# Reserve teams that don't carry their club's name
OWN = {'ZAL': ('Zalgiris-Sabonis Kaunas', 'Zalgiris-Sabonio Kaunas', 'Zalgiris-Sabonio mokykla Kaunas',
               'Zalgiris-Sabonio',
               'Zalgirio-Sabonis'),
       'MAL': ('Clinicas Rincon', 'CB Clinicas Rincon', 'Clinica Rincon Axarquia', 'Clinica Rincon Azarquia',
               'Clinicas Rincon Axarquia', 'Clnicas Rincon Axaerquia', 'Clnicas Rincon Axarquia', 'CB Rincon',
               'CB Axarquia'),
       'BAS': ('Fundacion 5+11', 'Foundation 5+11'),
       'ULK': ('Fenerbahce Koleji Novotel',),
       'CSK': ('CSKA MOSCOW 2 TEAM',),
       'KHI': ('BC Khimki Moscow region-3',),
       'OLY': ('OLYMPIACOS B DEVELOPMENT TEAM', 'Olympiacos Piraeus B team')}

# A bare name two clubs have worn: {folded: (first season of the later one, before, from then on)}
SPLITS = {
    'cedevita': (2019, 'CED', 'LJU'),  # merged into Cedevita Olimpija in 2019
    'girona': (2014, 'CB Girona', 'Basquet Girona'),
    'granada': (2012, 'CB Granada', 'Fundacion CB Granada'),  # refounded in 2012
    'lleida': (2012, 'Lleida Basquet', 'Forca Lleida'),
    'napoli': (2016, 'Basket Napoli', 'Napoli Basket'),
    'paris': (2018, None, 'PRS'),  # before Paris Basketball it was one of the older Paris clubs
    'paris basket': (2018, None, 'PRS'),
    'treviso': (2012, 'Pallacanestro Treviso', 'Treviso Basket'),
}

FORM_WORDS = {'bc', 'kk', 'cb', 'bk', 'jk'}
_TRAILING = re.compile(r'(?: (?:nba|usa|nba g league|g league|d league|greece|turkey|russia|croatia))+$')
_YOUTH = re.compile(r'\b(?:u ?(?:1[4-9]|2[0-3])|2nd|second|juniors?|youth|espoirs|farm ?team|liga eba|reserves?|'
                    r'academy|academies|3rd|third|eba|development)(?: (?:team|academy|ranks))?\b|\b2\b| (?:ii|b)$')
_FIRST_TEAM = re.compile(r' (?:main|first)(?: team)?$')
_COLLEGE = re.compile(r'\b(?:university|college|ncaa|high school|prep school|secondary school|christian academy)\b')

NO_CLUB = {'', 'free agent', 'unattached', 'without team', 'no team', 'none', 'retired', 'main team', 'nba', 'nbagl',
           'g league', 'nba g league', 'd league', 'nba d league', 'youth team', 'from youth team',
           'junior team', 'second team', 'second division team', 'na', 'other'}
COUNTRIES = {c.strip() for c in """
albania, angola, argentina, armenia, australia, austria, azerbaijan, bahrain, belarus, belgium,
bosnia and herzegovina, brazil, bulgaria, canada, cape verde, chile, china, colombia, croatia, cuba, cyprus,
czech republic, denmark, dominican republic, egypt, england, estonia, finland, france, georgia, germany, ghana,
great britain, greece, hungary, iceland, iran, iraq, ireland, israel, italy, ivory coast, japan, jordan, kazakhstan,
kosovo, kuwait, latvia, lebanon, libya, lithuania, luxembourg, mali, mexico, montenegro, morocco, netherlands,
new zealand, nigeria, north macedonia, norway, panama, philippines, poland, portugal, puerto rico, qatar, romania,
russia, saudi arabia, senegal, serbia, slovakia, slovenia, south korea, spain, sweden, switzerland, syria, taiwan,
tunisia, turkey, ukraine, united arab emirates, united kingdom, united states, uruguay, usa, venezuela
""".split(',')}
# US schools the sources name without "university"
SCHOOLS = {
    'alabama', 'alabama crimson tide', 'arizona', 'arizona wildcats', 'arkansas', 'auburn', 'baylor', 'butler', 'byu',
    'cincinnati', 'clemson', 'connecticut', 'creighton', 'duke', 'florida', 'florida state', 'georgetown', 'gonzaga',
    'gonzaga bulldogs', 'illinois', 'illinois state', 'indiana', 'iowa', 'kansas', 'kansas state', 'kentucky',
    'louisville', 'lsu', 'lsu tigers', 'marquette', 'maryland', 'michigan', 'michigan state spartans', 'missouri',
    'north carolina', 'ohio state', 'oklahoma', 'oregon', 'oregon ducks', 'purdue', 'seton hall',
    'seton hall pirates', 'smu', 'stanford', 'stetson hatters', 'syracuse', 'tcu', 'tennessee', 'texas', 'ucla',
    'unlv', 'usc', 'vcu', 'villanova', 'virginia', 'washington', 'wisconsin', 'xavier',
}


def fold(text):
    """The words of a club name that tell clubs apart: no case, accents, punctuation or "BC/KK/CB/BK"."""
    s = (text or '').replace('ı', 'i').replace('ł', 'l').replace('Ł', 'L')
    s = unicodedata.normalize('NFKD', s.replace('’', "'")).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r"'s\b|['`]", '', s.replace('’', "'"))  # "Zalgiris's" is "Zalgiris"
    s = re.sub(r'[^a-z0-9]+', ' ', s.replace('&', ' and '))
    # "B.C." and "A S" are one word each
    s = re.sub(r'\b[a-z](?: [a-z]\b)+', lambda m: m.group().replace(' ', ''), s.strip())
    words = ' '.join(w for w in s.split() if w not in FORM_WORDS)
    return _TRAILING.sub('', words) or words


def _parse(table):
    out = {}
    for line in re.sub(r'\n[ \t]+', ' ', table).split('\n'):
        if not line or line.startswith('#'):
            continue
        key, _, variants = line.partition(':')
        out[key] = tuple(v.strip() for v in variants.split('|') if v.strip())
    return out


EUROLEAGUE = _parse(_EUROLEAGUE)
OUTSIDE = _parse(_OUTSIDE)

NAME_LIMIT = 60         # characters of a club name no table knows

_names = None


def team_name(code):
    """The site's plain name of a EuroLeague club code; the code itself for a club docs/constants.js does not list."""
    global _names
    if _names is None:
        with open(CONSTANTS, encoding='utf-8') as f:
            block = re.search(r'const TEAM_NAMES = \{(.*?)\n\};', f.read(), re.S).group(1)
        _names = dict(re.findall(r"(\w{3}):'([^']*)'", block))
    return _names.get(code, code)


def _result(key):
    return (key, team_name(key)) if key in EUROLEAGUE or key in _EXTRA else (None, key)


def _build_index():
    index = {}
    for key, variants in list(EUROLEAGUE.items()) + list(OUTSIDE.items()):
        name = team_name(key) if key in EUROLEAGUE else key
        for text in (name, *variants):
            index[fold(text)] = key
    return index


_INDEX = _build_index()
_EXTRA = set()          # codes `also` has added for the length of a run
_OWN = {fold(v): code for code, variants in OWN.items() for v in variants}


@contextmanager
def also(aliases):
    """For the length of a run: these folded names ({name: code}) are the clubs with these codes, for clubs the tables
    do not list. A name of a club in EUROLEAGUE stays that club."""
    before = dict(_INDEX)
    for f, code in aliases.items():
        if _INDEX.get(f) not in EUROLEAGUE:
            _INDEX[f] = code
            _EXTRA.add(code)
    try:
        yield
    finally:
        _INDEX.clear()
        _INDEX.update(before)
        _EXTRA.clear()


def _tidy(text):
    s = ' '.join(text.split()).strip(' .,;:-')
    if s.isupper() or s.islower():
        s = ' '.join(w.capitalize() for w in s.split())
    return s


def _short(name):
    """A name nobody's table knows is shown as the source writes it, cut at a word when it is very long."""
    if len(name) <= NAME_LIMIT:
        return name
    return name[:NAME_LIMIT - 1].rsplit(' ', 1)[0].rstrip(' .,;:-') + '\u2026'


def _youth_of(f):
    """Key of the known club that the folded name is a youth or second team of, else None."""
    if f in _OWN:
        return _OWN[f]
    base, found = _YOUTH.subn(' ', f)
    return _INDEX.get(' '.join(base.split())) if found else None


def _lookup(f, season):
    """Key of the club a folded name belongs to, else None."""
    if season is not None and f in SPLITS:
        first, before, after = SPLITS[f]
        return after if season >= first else before
    return _INDEX.get(f) or _INDEX.get(_FIRST_TEAM.sub('', f))


def club(text, season=None):
    """(our code or None, plain name) of the club a source names in a season, or None when it names no club."""
    f = fold(text)
    key = _lookup(f, season)
    if key:
        return _result(key)
    if f in NO_CLUB or f in COUNTRIES or f in SCHOOLS or 'free agent' in f or 'unattached' in f \
            or 'summer league' in f:
        return None
    parent = _youth_of(f)
    if parent:
        return (None, f'{_result(parent)[1]} (youth or second team)')
    if _COLLEGE.search(f):
        return None
    return (None, _short(_tidy(text)))


def same(a, b):
    """Whether two results of club() are one club. No club is never the same as anything."""
    if not a or not b:
        return False
    if a[0] or b[0]:
        return a[0] == b[0]
    return fold(a[1]) == fold(b[1])


def is_own(text, code):
    """Whether the text names a youth, junior, second or B team of the club with this code."""
    f = fold(text)
    return code is not None and f not in _INDEX and _youth_of(f) == code


def unknown(texts):
    """Counter of the clubs among these texts that are in neither table, by their tidied name."""
    out = Counter()
    for text in texts:
        f = fold(text)
        if club(text) and not _lookup(f, None) and not _youth_of(f):
            out[_tidy(text)] += 1
    return out
