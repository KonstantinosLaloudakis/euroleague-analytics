"""Countries of players and clubs, for the Local Players page.

Players: data_cache/origins.json, the league's codes of birth country and nationality as fetch_birth_dates.py stores
them. `load` turns them into today's countries and corrects birth countries from the reviewed table BIRTHS. Clubs: the
reviewed table CLUBS. The names are reviewed against the ones the league gives.
"""
import json
import os

PATH = os.path.join('data_cache', 'origins.json')

# the league's codes for the same country
ALIASES = {'UK ': 'GBR', 'ENG': 'GBR', 'SCO': 'GBR', 'IVO': 'CIV', 'ZAI': 'COD', 'FYR': 'MKD'}
UNKNOWN = {'YUG', 'NAT'}    # say nothing about today's country

# club -> the countries whose players are local. A club not listed here needs an entry before the page can be built.
CLUBS = {club: {country} for country, clubs in {
    'BEL': 'CHA',
    'CRO': 'CED CIB ZAG',
    'ESP': 'BAR BAS BIL CAN JOV MAD MAL PAM',
    'FRA': 'ASV CHL CHO LEM LMG NAN NTR ORL PRS ROA STR',
    'GER': 'BAM BER MUN OLD',
    'GRE': 'ARI MAR NIO OLY PAN',
    'ISR': 'HTA TEL',
    'ITA': 'AVE CTU MIL ROM SAS SIE VIR',
    'LTU': 'KLA LIE ZAL',
    'MNE': 'BUD',
    'POL': 'GSS SOP ZGO',
    'RUS': 'CSK DYR KHI NOV TIV UNK',
    'SLO': 'LJU',
    'SRB': 'PAR RED',
    'TUR': 'BES DAR GAL IST KSK ULK',
    'UAE': 'DUB',
    'UKR': 'NIK',
}.items() for club in clubs.split()}
CLUBS['MCO'] = {'MON', 'FRA'}       # Monaco plays in the French league

# The league's birth country is sometimes only the player's nationality: where players were born, player code ->
# country, from Wikidata and at least one Wikipedia article that agree, December 2026. The league's file
# origins.json is never edited, because the nightly fetch would write the league's code back. Kosovo counts
# as a country, as in the league's own list (Sadiku).
BIRTHS = {
    '006195': 'TPE',  # ALEXANDER, JOE: Kaohsiung
    'TFN': 'UKR',  # ANISIMOV, MICHAILIS: Kyiv
    'AOC': 'GRE',  # APOSTOLIDIS, GEORGIOS: Thessaloniki
    'DBE': 'USA',  # ARCHIBONG, KOKO: New York City
    '000185': 'TUR',  # ATSUR, ENGIN: Istanbul
    'AUQ': 'BIH',  # AVDALOVIC, VULE: Gacko
    'TGC': 'BIH',  # BARAC, STANKO: Mostar
    '005206': 'AUS',  # BARLOW, DAVID: Melbourne
    'LGR': 'AZE',  # BASAK, RASIM: Baku
    '004549': 'BIH',  # BENDER, DRAGAN: Čapljina
    '001436': 'MNE',  # BESOVIC, NEMANJA: Podgorica
    '002289': 'CRO',  # BEZBRADICA, NEMANJA: Knin
    '000009': 'BIH',  # BOGDANOVIC, BOJAN: Mostar
    'COC': 'COD',  # BOKOLO, YANNICK: Kinshasa
    '002987': 'USA',  # BOONE, JASON: New York City
    'JNL': 'CRO',  # BOROVNJAK, DEJAN: Knin
    '005284': 'USA',  # BRACKINS, CRAIG: Lancaster
    '004117': 'USA',  # BROOKS, JEFF: Louisville
    '004221': 'CRO',  # BUBNIC, DRAZEN: Rijeka
    'ATH': 'BIH',  # CAPIN, ALEKSANDAR: Sarajevo
    '002081': 'ARG',  # CERELLA, BRUNO: Bahía Blanca
    '004445': 'CYP',  # CHRISTODOULOU, ANTREAS: Limassol
    'KOE': 'BIH',  # CVETKOVIC, BRANKO: Gračanica
    'ARF': 'GER',  # DEMIREL, MITHAT: Berlin
    '002862': 'FRA',  # DIARRA, MAMOUTOU: Paris
    'AZH': 'RUS',  # DROZDOV, ARTUR: Yakutsk
    '000316': 'USA',  # DUDLEY, ERWIN: Uniontown
    'DHF': 'CRO',  # ERCEG, ZORAN: Pakrac
    '000354': 'BUL',  # EVTIMOV, ILIAN: Sofia
    'BIM': 'VEN',  # GABRIEL, GERMAN: Caracas
    '000406': 'AUS',  # GEORGALLIS, IOANNIS: Sydney
    '000689': 'USA',  # GIOVACCHINI, ANTHONY: Salt Lake City
    '004435': 'USA',  # GOMES, RYAN: Waterbury
    '005944': 'AUT',  # GOSPODAREK, MICHAEL PATRYK: Salzburg
    '001934': 'USA',  # GRAVES, ANTONIO: Mansfield
    'KNA': 'USA',  # GREER, JEFF: Manhattan
    'KMZ': 'USA',  # GREER, RICARDO: New York City
    '012103': 'FRA',  # GRUJICIC, MATHIEU: Arles
    '002439': 'MDA',  # GUDUMAK, ALEXANDER: Bălți
    '005200': 'FRA',  # IMHOFF, ARNAUD: Colmar
    '004796': 'SRB',  # JELOVAC, STEVAN: Novi Sad
    '014107': 'SRB',  # JOKSIMOVIC, STEFAN: Belgrade
    '014102': 'BAH',  # JONES, KAI: Nassau
    '002628': 'KOS',  # KASTRATI, ERJON: Pristina
    '000393': 'CAN',  # KENDALL, LEVON: Vancouver
    'BCQ': 'UKR',  # KHRYAPA, VICTOR: Kyiv
    '003571': 'UZB',  # KOROBKOV, PAVEL: Guliston
    '005207': 'POL',  # KUCHAREK, MACIEJ: Łowicz
    '001928': 'CRO',  # LESIC, SAVA: Knin
    'DID': 'ISR',  # LIMONAD, RAVIV: Netanya
    'BWL': 'SLO',  # LORBEK, ERAZEM: Ljubljana
    'JEA': 'CRO',  # MACVAN, MILAN: Vukovar
    'BCC': 'BIH',  # MARKOTA, DAMIR: Sarajevo
    '003474': 'BIH',  # MASIC, ANTE: Tomislavgrad
    '014094': 'CAN',  # MILJENOVIC, STEFAN: Niagara Falls
    'JPP': 'MNE',  # MILOSEVIC, STEVAN: Bar
    '001471': 'KOS',  # MORINA, GEZIM: Suva Reka
    '011200': 'COD',  # MUDIAY, EMMANUEL: Kinshasa
    'LUR': 'KOS',  # MUSLI, DEJAN: Prizren
    'CIA': 'BIH',  # NESOVIC, ALEKSEJ: Sarajevo
    'BOS': 'MNE',  # NIKOLIC, GORAN: Nikšić
    '006591': 'BEL',  # NTILIKINA, FRANK: Ixelles
    '014121': 'NGR',  # OMORUYI, CLIFFORD: Benin City
    '004197': 'GHA',  # OUATTARA, YAKUBA: Tepa
    'AQA': 'CRO',  # OZBOLT, SASO: Dubrovnik
    '003603': 'COL',  # PALACIOS, JUAN: Medellín
    'APP': 'RUS',  # PAPADOPOULOS, LAZAROS: Krasnodar
    '005093': 'FRA',  # PASSAVE, JOHAN: Noisy-le-Grand
    'JSE': 'GER',  # PAVIC, IVAN: Burghausen
    '003205': 'ESP',  # PEREZ, JOSEP: Llíria
    '005238': 'ESP',  # PEREZ, PABLO: Cuenca
    'BFG': 'CRO',  # PEROVIC, KOSTA: Osijek
    '004575': 'BIH',  # PLANINIC, DARKO: Mostar
    '006832': 'HAI',  # PONS, YVES: Port-au-Prince
    '000092': 'BIH',  # PRINC, VEDRAN: Mostar
    'KPM': 'SRB',  # RAICEVIC, MIROSLAV: Vrbas
    '012740': 'CAN',  # ROBERTSON, KASSIUS: Toronto
    '004485': 'USA',  # SABONIS, DOMANTAS: Portland
    'AZW': 'MKD',  # SAMARDZISKI, PREDRAG: Skopje
    'LNY': 'CMR',  # SAMNICK, VICTOR: Douala
    'KVK': 'UZB',  # SAMOYLENKO, PETR: Uchkuduk
    'KML': 'USA',  # SANTIAGO, DANIEL: Lubbock
    '002392': 'ESP',  # SANZ, JORGE: Madrid
    'JMR': 'BIH',  # SAVOVIC, BORIS: Trebinje
    '003424': 'USA',  # SCHEYER, JONATHAN: Northbrook
    'JXX': 'CMR',  # SCHORTSANITIS, SOFOKLIS: Tiko
    'LRU': 'KOS',  # SIMONOVIC, MARKO: Pristina
    '005275': 'KOS',  # SIPAHI, KENAN: Pristina
    '004918': 'USA',  # SMITH, NOLAN: Louisville
    'ALC': 'SLO',  # SMODIS, MATJAZ: Trbovlje
    '005242': 'USA',  # SOSA, EDGAR: New York City
    '000688': 'SRB',  # STOJKOV, STEVAN: Belgrade
    'LWP': 'KAZ',  # STREBKOV, IVAN: Almaty
    '003992': 'BIH',  # SULEJMANOVIC, EMIR: Žepa
    'JJZ': 'CRO',  # SUPUT, PREDRAG: Gospić
    '002106': 'BIH',  # SUTON, GORAN: Sarajevo
    '000134': 'USA',  # THOMPSON, DIJON: Los Angeles
    '005173': 'UKR',  # TISHCHENKO, OLEKSANDR: Kyiv
    '005018': 'ITA',  # TOURE, MOHAMED: Angera
    'BBE': 'CIV',  # TRAORE, ALI: Abidjan
    '004840': 'USA',  # TRAVIS, ROMEO: Akron
    'BGJ': 'MNE',  # VRANES, SLAVKO: Pljevlja
    '001924': 'USA',  # WAFER, VAKEATON: Homer
    '005288': 'USA',  # WALKER, ERVING: Brooklyn
    '005353': 'UZB',  # YURTSEVEN, OMER: Tashkent
    'KVO': 'KAZ',  # ZHUKANENKO, ALEXEY: Almaty
    '002025': 'KAZ',  # ZOZULIN, ALEKSEY: Almaty
}

COUNTRIES = {
    'ALB': 'Albania', 'ALG': 'Algeria', 'AND': 'Andorra', 'ANG': 'Angola', 'ARG': 'Argentina', 'AUS': 'Australia', 'AUT': 'Austria',
    'AZE': 'Azerbaijan', 'BAH': 'Bahamas', 'BEL': 'Belgium', 'BEN': 'Benin', 'BIH': 'Bosnia and Herzegovina',
    'BIZ': 'Belize', 'BLR': 'Belarus', 'BRA': 'Brazil', 'BUL': 'Bulgaria', 'BUR': 'Burkina Faso',
    'CAF': 'Central African Republic', 'CAM': 'Cambodia', 'CAN': 'Canada', 'CGO': 'Congo', 'CHA': 'Chad',
    'CHI': 'Chile', 'CHN': 'China', 'CIV': 'Ivory Coast', 'CMR': 'Cameroon', 'COD': 'DR Congo', 'COL': 'Colombia',
    'CPV': 'Cape Verde', 'CRO': 'Croatia', 'CUB': 'Cuba', 'CYP': 'Cyprus', 'CZE': 'Czechia', 'DEN': 'Denmark',
    'DOM': 'Dominican Republic', 'ESP': 'Spain', 'EST': 'Estonia', 'FIN': 'Finland', 'FRA': 'France', 'GAB': 'Gabon',
    'GBR': 'Great Britain', 'GEO': 'Georgia', 'GER': 'Germany', 'GHA': 'Ghana', 'GRE': 'Greece', 'GUI': 'Guinea',
    'GUY': 'Guyana', 'HAI': 'Haiti', 'HUN': 'Hungary', 'IRI': 'Iran', 'IRL': 'Ireland', 'IRQ': 'Iraq', 'ISL': 'Iceland',
    'ISR': 'Israel', 'ITA': 'Italy', 'JAM': 'Jamaica', 'KAZ': 'Kazakhstan', 'KOS': 'Kosovo', 'LAT': 'Latvia', 'LTU': 'Lithuania',
    'LUX': 'Luxembourg', 'MDA': 'Moldova', 'MEX': 'Mexico', 'MKD': 'North Macedonia', 'MLI': 'Mali', 'MNE': 'Montenegro',
    'MON': 'Monaco', 'NED': 'Netherlands', 'NGR': 'Nigeria', 'NIG': 'Niger', 'NZL': 'New Zealand', 'PAN': 'Panama', 'POL': 'Poland',
    'POR': 'Portugal', 'PUR': 'Puerto Rico', 'ROU': 'Romania', 'RSA': 'South Africa', 'RUS': 'Russia',
    'SEN': 'Senegal', 'SEY': 'Seychelles', 'SLE': 'Sierra Leone', 'SLO': 'Slovenia', 'SRB': 'Serbia',
    'SSD': 'South Sudan', 'SUD': 'Sudan', 'SUI': 'Switzerland', 'SVK': 'Slovakia', 'SWE': 'Sweden',
    'TPE': 'Taiwan', 'TRI': 'Trinidad and Tobago', 'TUN': 'Tunisia', 'TUR': 'Türkiye', 'UAE': 'United Arab Emirates',
    'UKR': 'Ukraine', 'URU': 'Uruguay', 'USA': 'USA', 'UZB': 'Uzbekistan', 'VEN': 'Venezuela',
}


def clean(code):
    """Today's code of one of the league's country codes; None when it says nothing."""
    if not code or not code.strip() or code in UNKNOWN:
        return None
    return ALIASES.get(code, code)


def load(path=PATH):
    """{player code: (birth country, nationality)}, None where unknown; BIRTHS wins over the league's birth country.
    ValueError for a file it cannot use."""
    try:
        with open(path, encoding='utf-8') as f:
            return {code: (BIRTHS.get(code, clean(p['birth'])), clean(p['nat'])) for code, p in json.load(f).items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        raise ValueError(f'{path}: {type(e).__name__}: {e}') from e
