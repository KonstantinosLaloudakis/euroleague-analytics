"""Countries of players and clubs, for the Local Players page.

Players: data_cache/origins.json, the league's codes of birth country and nationality as fetch_birth_dates.py stores
them. `load` turns them into today's countries. Clubs: the reviewed table CLUBS. The names are reviewed against the ones
the league gives.
"""
import json
import os

PATH = os.path.join('data_cache', 'origins.json')

# the league's codes for the same country
ALIASES = {'UK ': 'GBR', 'ENG': 'GBR', 'SCO': 'GBR', 'IVO': 'CIV', 'ZAI': 'COD'}
UNKNOWN = {'YUG'}       # says nothing about today's country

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

COUNTRIES = {
    'ALB': 'Albania', 'AND': 'Andorra', 'ANG': 'Angola', 'ARG': 'Argentina', 'AUS': 'Australia', 'AUT': 'Austria',
    'AZE': 'Azerbaijan', 'BAH': 'Bahamas', 'BEL': 'Belgium', 'BEN': 'Benin', 'BIH': 'Bosnia and Herzegovina',
    'BIZ': 'Belize', 'BLR': 'Belarus', 'BRA': 'Brazil', 'BUL': 'Bulgaria', 'BUR': 'Burkina Faso',
    'CAF': 'Central African Republic', 'CAM': 'Cambodia', 'CAN': 'Canada', 'CGO': 'Congo', 'CHA': 'Chad',
    'CHI': 'Chile', 'CHN': 'China', 'CIV': 'Ivory Coast', 'CMR': 'Cameroon', 'COD': 'DR Congo', 'COL': 'Colombia',
    'CPV': 'Cape Verde', 'CRO': 'Croatia', 'CUB': 'Cuba', 'CYP': 'Cyprus', 'CZE': 'Czechia', 'DEN': 'Denmark',
    'DOM': 'Dominican Republic', 'ESP': 'Spain', 'EST': 'Estonia', 'FIN': 'Finland', 'FRA': 'France', 'GAB': 'Gabon',
    'GBR': 'Great Britain', 'GEO': 'Georgia', 'GER': 'Germany', 'GHA': 'Ghana', 'GRE': 'Greece', 'GUI': 'Guinea',
    'GUY': 'Guyana', 'HUN': 'Hungary', 'IRI': 'Iran', 'IRL': 'Ireland', 'IRQ': 'Iraq', 'ISL': 'Iceland',
    'ISR': 'Israel', 'ITA': 'Italy', 'JAM': 'Jamaica', 'KOS': 'Kosovo', 'LAT': 'Latvia', 'LTU': 'Lithuania',
    'LUX': 'Luxembourg', 'MEX': 'Mexico', 'MKD': 'North Macedonia', 'MLI': 'Mali', 'MNE': 'Montenegro',
    'MON': 'Monaco', 'NED': 'Netherlands', 'NGR': 'Nigeria', 'NIG': 'Niger', 'NZL': 'New Zealand', 'POL': 'Poland',
    'POR': 'Portugal', 'PUR': 'Puerto Rico', 'ROU': 'Romania', 'RSA': 'South Africa', 'RUS': 'Russia',
    'SEN': 'Senegal', 'SEY': 'Seychelles', 'SLE': 'Sierra Leone', 'SLO': 'Slovenia', 'SRB': 'Serbia',
    'SSD': 'South Sudan', 'SUD': 'Sudan', 'SUI': 'Switzerland', 'SVK': 'Slovakia', 'SWE': 'Sweden',
    'TRI': 'Trinidad and Tobago', 'TUN': 'Tunisia', 'TUR': 'Türkiye', 'UAE': 'United Arab Emirates',
    'UKR': 'Ukraine', 'URU': 'Uruguay', 'USA': 'USA', 'VEN': 'Venezuela',
}


def clean(code):
    """Today's code of one of the league's country codes; None when it says nothing."""
    if not code or not code.strip() or code in UNKNOWN:
        return None
    return ALIASES.get(code, code)


def load(path=PATH):
    """{player code: (birth country, nationality)}, None where unknown. ValueError for a file it cannot use."""
    try:
        with open(path, encoding='utf-8') as f:
            return {code: (clean(p['birth']), clean(p['nat'])) for code, p in json.load(f).items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        raise ValueError(f'{path}: {type(e).__name__}: {e}') from e
