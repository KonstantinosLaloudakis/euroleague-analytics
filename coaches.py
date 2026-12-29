"""Head coaches per game (cached by fetch_coaches.py), identified by the league's person code.

A cached game entry is {ka, kb, ca, cb}: code and "SURNAME, FIRST" name of the home (A) and away (B) coach, ''
when unknown. An entry without `ka` comes from an older cache format and counts as unknown.
"""
import glob
import json
import os
import re
import unicodedata
from collections import Counter

PEOPLE_FILE = 'coach_people.json'

# Reviewed: code -> code, for a person the league lists under two codes. `duplicate_names` lists candidates.
# After a change here run build_timeouts.py --all: its past-season files hold the codes.
ALIASES = {
    'DDT': 'KXA',       # Vlada Jovanovic, Partizan 2010-11 (KXA) and 2011-12 (DDT)
}

# Reviewed: (season, gamecode) -> fields replaced in the cached entry, where the league's record is wrong or blank. '' = unknown.
# build_coaches.py prints candidates.
CORRECTIONS = {
    (2007, 22): {'ka': '', 'ca': ''},   # Roanne - Partizan: lists Partizan's Vujosevic for both teams
    # Khimki - Efes: no coach listed; both coached their team in every game around it
    (2018, 21): {'ka': '001869', 'ca': 'BARTZOKAS, GEORGIOS', 'kb': 'WCL', 'cb': 'ATAMAN, ERGIN'},
    # the two coaches are on each other's sides
    (2000, 159): {'ka': 'WAB', 'ca': 'RECALCATI, CARLO', 'kb': 'WAF', 'cb': 'MESSINA, ETTORE'},   # Fortitudo - Virtus
    (2004, 140): {'ka': 'CAA', 'ca': 'GERSHON, PINI', 'kb': 'BVS', 'cb': 'KATSIKARIS, FOTIS'},     # Maccabi - AEK
    # one coach listed for several teams of one round: left unknown where it is not that coach's own team
    (2002, 9): {'kb': '', 'cb': ''},      # Real Madrid: Brazys, who coached Zalgiris
    (2002, 10): {'kb': '', 'cb': ''},     # ASVEL: the same
    (2002, 12): {'ka': '', 'ca': ''},     # Ulker: the same
    (2002, 85): {'kb': '', 'cb': ''},     # ALBA: Petrovic, who coached Cibona that day
    (2003, 14): {'kb': '', 'cb': ''},     # Cibona: Messina, who coached Treviso that day
    # a player's code listed as the coach, and not among the league's coaches
    **{(2004, gc): {'ka': '', 'ca': ''} for gc in (23, 46)},                    # Baskonia: Alfonso Reyes
    **{(2004, gc): {'ka': '', 'ca': ''} for gc in (29, 53)},                    # Pesaro: Arturas Karnisovas
    **{(2004, gc): {'kb': '', 'cb': ''} for gc in (17, 41)},                    # Pesaro: Karnisovas, away
    # Real Madrid: Michael Polite, 18 games
    **{(2004, gc): {'ka': '', 'ca': ''} for gc in (40, 63, 100, 109, 134, 159, 172, 187, 212)},
    **{(2004, gc): {'kb': '', 'cb': ''} for gc in (25, 50, 75, 86, 124, 147, 180, 196, 203)},
}

# Reviewed: code -> display name. The league's listed name varies between feeds and seasons for these.
DISPLAY_NAMES = {
    'WCL': 'Ergin Ataman',          # also "ATAMAN, HALIL ERGIN"
    'WBB': 'David Blatt',           # also "BLATT, DAVID MICHAEL"
    'KOW': 'Xavi Pascual',          # also "PASCUAL VIVES, XAVIER"
    'WBC': 'Zeljko Obradovic',      # also "OBRADOVIC, ZELIMIR" (his given name)
    '009169': 'Rick Pitino',        # also "PITINO, RICHARD ANDREW"
    '000264': 'TJ Parker',          # also "PARKER, TERENCE JONATHAN"
    'CCR': 'Selcuk Ernak',          # also "ERNAK, BURAK SELCUK"
    'LJC': 'Sito Alonso',           # also "ALONSO, ALFONSO"
    'JRO': 'Ahmet Caki',            # also "CAKI, AHMET ARIF"
    'AIP': 'Sasa Djordjevic',       # also "DJORDJEVIC, ALEKSANDAR"
}


def canonical(code):
    """The code a person is listed under on the site; None for a blank code."""
    code = (code or '').strip()
    seen = set()
    while code in ALIASES and code not in seen:
        seen.add(code)
        code = ALIASES[code]
    return code or None


def _capitals(word):
    """'JEAN-DENYS' -> 'Jean-Denys', 'MCCALL' -> 'McCall', "D'ANTONI" -> "D'Antoni"; initials ('JD') stay."""
    if len(word) == 2 and word.isalpha() and not set(word.upper()) & set('AEIOUY'):
        return word.upper()
    return re.sub(r'\bMc([a-z])', lambda m: 'Mc' + m.group(1).upper(), word.title())


def display_name(raw, code=None):
    """'First Last' from "SURNAME, FIRST"; `DISPLAY_NAMES` wins; None when there is no name."""
    if code in DISPLAY_NAMES:
        return DISPLAY_NAMES[code]
    sur, comma, first = (raw or '').partition(',')
    words = (first.split() + sur.split()) if comma else sur.split()
    return ' '.join(_capitals(w) for w in words) or None


def load_season(season, cache_dir='data_cache'):
    """gamecode -> cached entry with `CORRECTIONS` applied; {} when the season has no file."""
    path = os.path.join(cache_dir, f'coaches_{season}.json')
    if not os.path.exists(path):
        return {}
    with open(path, encoding='utf-8') as f:
        return {int(k): {**v, **CORRECTIONS.get((season, int(k)), {})} for k, v in json.load(f).items()}


def load_people(cache_dir='data_cache'):
    """code -> {name, country, born}; {} when the file is missing."""
    path = os.path.join(cache_dir, PEOPLE_FILE)
    if not os.path.exists(path):
        return {}
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def game_codes(entry):
    """(home coach, away coach) as canonical codes; None = unknown. One code on both sides is an error in the source
    and leaves both unknown (`CORRECTIONS` can say which side is right)."""
    entry = entry or {}
    a, b = canonical(entry.get('ka')), canonical(entry.get('kb'))
    return (None, None) if a == b else (a, b)


def coach_names(cache_dir='data_cache'):
    """Canonical code -> display name, for everyone in coach_people.json or in a cached game. The people file's
    name comes first, else the name most often listed with the code."""
    raws = {}
    for path in sorted(glob.glob(os.path.join(cache_dir, 'coaches_*.json'))):
        with open(path, encoding='utf-8') as f:
            for e in json.load(f).values():
                for k, n in (('ka', 'ca'), ('kb', 'cb')):
                    code, raw = canonical(e.get(k)), (e.get(n) or '').strip()
                    if code and raw:
                        raws.setdefault(code, Counter())[raw] += 1
    out = {code: display_name(cnt.most_common(1)[0][0], code) for code, cnt in raws.items()}
    for code, p in load_people(cache_dir).items():
        name = display_name(p.get('name'), code)
        if name and canonical(code) == code:
            out[code] = name
    return out


def _normal(name):
    flat = unicodedata.normalize('NFKD', name or '').encode('ascii', 'ignore').decode()
    return ' '.join(sorted(re.findall(r'[A-Z]+', flat.upper())))


def duplicate_names(names):
    """Groups of codes in {code: name} that share a name (accents, case and word order ignored): one person under
    two codes (add to `ALIASES`) or two people with one name."""
    groups = {}
    for code, name in names.items():
        if _normal(name):
            groups.setdefault(_normal(name), []).append(code)
    return sorted(sorted(g) for g in groups.values() if len(g) > 1)
