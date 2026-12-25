"""Ad-hoc check of players' birth countries against Wikidata. Run by hand; writes nothing, not part of the refresh.

  python check_birth_countries.py

Asks Wikidata, in one request, for everyone with a EuroLeague player id (P3536) and their place and country of birth,
and compares with origins.load() for everyone with minutes in our box scores (a player who never played changes no
figure). Lists the players Wikidata puts elsewhere (KEPT aside) and the entries of
origins.BIRTHS the league now agrees with, which can be removed. A difference is something to look up, not a fact:
an entry goes in origins.BIRTHS only when a Wikipedia article agrees.
"""
import glob
import json
import sys

import pandas as pd
import requests

import origins
import player_games

URL = 'https://query.wikidata.org/sparql'
QUERY = '''SELECT ?id ?placeLabel ?iso WHERE {
  ?player wdt:P3536 ?id; wdt:P19 ?place.
  OPTIONAL { ?place wdt:P17/wdt:P298 ?iso }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}'''
# ISO 3166 codes that the league writes differently
ISO = dict(pair.split(':') for pair in (
    'AGO:ANG ARE:UAE BFA:BUR BGR:BUL BHS:BAH BLZ:BIZ CHE:SUI CHL:CHI COG:CGO DEU:GER DNK:DEN DZA:ALG GIN:GUI GRC:GRE '
    'HRV:CRO HTI:HAI IRN:IRI KHM:CAM LVA:LAT MCO:MON NER:NIG NGA:NGR NLD:NED PRI:PUR PRT:POR SDN:SUD SVN:SLO SYC:SEY '
    'TCD:CHA TTO:TRI TWN:TPE URY:URU XKS:KOS XKX:KOS ZAF:RSA').split())
GONE = {'CSK', 'DDR', 'SCG', 'SUN', 'YUG'}        # countries that no longer exist

# looked at in December 2026: the league stands
KEPT = {
    'KOD',      # Savanovic: Wikipedia has Zagreb, as the league has it
    '001098',   # Lima: Wikipedia has Rio de Janeiro
    '014029',   # Izundu: Wikipedia has Lagos
    '010652',   # Terry: Wikipedia has Birmingham, Alabama
    '000498',   # Rowland: English Wikipedia has Salinas, California
    '000564',   # Stevic: English Wikipedia has Nova Gorica
    'BCA',      # Arroyo: Puerto Rico, which Wikidata puts under the USA
    # born in Kosovo: as the league lists them
    '001471', '002628', '005275', 'LRU', 'LUR',     # Morina, Kastrati, Sipahi, Simonovic, Musli
    # only Wikidata says so, no Wikipedia article agrees
    '001650', '002877', '003068', '004946', 'LKZ',  # Dudu, Cobos, Baptist, Savelyev, Shukhovtcov
}


def league(iso):
    return ISO.get(iso, iso)


def compare(ours, raw, wiki, births, kept):
    """(codes Wikidata puts elsewhere, codes of `births` the league agrees with). ours = {code: birth country we use};
    raw = {code: the league's}; wiki = {code: (place, set of countries)}; None = unknown."""
    elsewhere = [c for c, country in ours.items()
                 if c not in kept and c in wiki and wiki[c][1] and country not in wiki[c][1]]
    agreed = [c for c, country in births.items() if raw.get(c) == country]
    return sorted(elsewhere), sorted(agreed)


def read_answer(rows):
    """{code: (place, set of countries)} of Wikidata's rows. It often has our letter codes in lower case."""
    out = {}
    for row in rows:
        place, countries = out.setdefault(row['id']['value'].strip().upper(), (row['placeLabel']['value'], set()))
        iso = row.get('iso', {}).get('value')
        if iso and iso not in GONE:
            countries.add(league(iso))
    return out


def ask_wikidata():
    r = requests.get(URL, params={'query': QUERY, 'format': 'json'}, headers={'User-Agent': 'birth-country-check/1.0'},
                     timeout=50)
    r.raise_for_status()
    return read_answer(r.json()['results']['bindings'])


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    with open(origins.PATH, encoding='utf-8') as f:
        people = json.load(f)
    raw = {c: origins.clean(p['birth']) for c, p in people.items()}
    pg = pd.concat(pd.read_csv(f, usecols=['player_id', 'minutes'], dtype=player_games.DTYPES)
                   for f in glob.glob('data_cache/player_games_*.csv'))
    minutes = pg.groupby('player_id')['minutes'].sum()
    ours = {c: birth for c, (birth, _) in origins.load().items() if minutes.get(c, 0) > 0}
    wiki = ask_wikidata()
    elsewhere, agreed = compare(ours, raw, wiki, origins.BIRTHS, KEPT)
    print(f'{len(wiki)} players on Wikidata, {len(set(wiki) & set(ours))} of them among the {len(ours)} who have played')
    print(f'Wikidata puts elsewhere: {len(elsewhere)}')
    for c in sorted(elsewhere, key=lambda c: -minutes.get(c, 0)):
        used = f", we say {ours[c]}" if ours[c] != raw[c] else ''
        print(f"  {people[c]['name']} ({c}): league {raw[c] or 'none'}{used}; Wikidata {wiki[c][0]}, "
              f"{'/'.join(sorted(wiki[c][1]))}; {minutes.get(c, 0):.0f} minutes")
    print(f'BIRTHS entries the league now agrees with: {len(agreed)}')
    for c in agreed:
        print(f"  {people[c]['name']} ({c}): {origins.BIRTHS[c]}")


if __name__ == '__main__':
    main()
