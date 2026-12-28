"""Store what the sources say about players changing clubs, in data_cache/transfers/:

  rosters_{season}.json  EuroLeague (E) and EuroCup (U) registrations of the league's people list, with each player's
                         previous club as the league names it
  bios.json              the dated clubs in each player's league bio
  wiki_{season}.json     Wikipedia's "List of ... EuroLeague transactions" (CC BY-SA), since 2016-17

Only facts are stored (player, club, season, date, link), never the text of a bio or an article.

The default run (the nightly refresh) reads the current season's rosters and article and at most BIO_LIMIT bios: new
players first; then, of those read more than BIO_DAYS days ago, the ones seen this season or the last and after them the
rest, each group longest ago first. A failed or refused request, or an answer without the expected content, keeps the
old file (a warning, exit 0); an EuroCup list that answers empty keeps the stored EuroCup part (empty for a new season)
beside the new EuroLeague one. It loses at most RATE_WAIT seconds to rate limits and failed requests. A site that refuses (403, or a web
page where data was asked for) is not asked again in that run.

Usage: python fetch_transfers.py [--all]      (--all: every season, and every bio not yet stored)
"""
import argparse
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from glob import glob
from urllib.parse import quote, urlsplit

import pandas as pd
import requests

import fetch_coaches
import player_games
from season_config import ALL_SEASONS, CURRENT_SEASON

CACHE_DIR = 'data_cache'
SUBDIR = 'transfers'
BIO_URL = 'https://api-live.euroleague.net/v2/people/{code}/bio'
ROSTER_URL = 'https://api-live.euroleague.net/v2/competitions/{c}/seasons/{c}{season}/people'
WIKI_URL = 'https://en.wikipedia.org/w/api.php'
FIRST_WIKI_SEASON = 2016
USER_AGENT = 'stats-client/1.0'
ROSTER_LIMIT = 2000
BIO_LIMIT = 60
BIO_DAYS = 14
RATE_WAIT = 90        # default run: seconds that rate limits and failed requests may cost (the job has 30 minutes)
BIO_WORKERS = 3       # --all only
FLUSH_EVERY = 100

# ── bios ────────────────────────────────────────────────────────────────

_MONTH = r'(Jan[a-z]*|Fe[a-z]+|Mar(?:ch)?|Apr[a-z]*|May|June?|July?|Aug[a-z]*|Sep[a-z]*|Oct[a-z]*|Nov[a-z]*|Dec[a-z]*)'
_MONTHS = ('ja', 'fe', 'mar', 'ap', 'may', 'jun', 'jul', 'au', 'se', 'oc', 'no', 'de')
_DATE = re.compile(r'\b(?:[Ii]n|[Oo]n)\s+(?:(?:late|early)\s+)?' + _MONTH + r'\s*[,\'’‘"`´]?\s*(\d{4}|\d\d)\b')
# a new sentence: a line, a full stop (not after an initial or "St"), or a usual opening with the full stop missing
_SENTENCES = re.compile(
    r'[\r\n]+|\.{2,}'
    r'|(?<!\b[A-Za-z])(?<!\bSt)(?<!\bMt)(?<=[^\s.])\.\s*(?=[A-Z0-9])'
    r'|\.(?=\s*(?:in|n|on) (?:late )?' + _MONTH + r'[ \'’‘"`´]*\d)'
    r'|(?=(?:Signed |Moved |Moevd |Made his |Grew up |Loaned |Returned |He\'s |He is |Back (?:to|for) '
    r'|Played (?:college|high|with|for|there|also) |In (?:(?:late|early) )?' + _MONTH + r'[ \'’‘"`´]*\d))')
# tried in this order: where a loan sends him is where he plays
_CLUB = [re.compile(p) for p in (
    r'\b[Ll]oan(?:ed)?\b(?:\s+back)?(?:\s+for the \d{4}[-–]\d\d season)?\s+to\s+(.+)',
    r'\b[Ss]igned\b(?:,?\s+(?:for|fo|a|an|on|again|multi|multiyear)\b[^,]*?)??,?\s+(?:[Bb]y|with)\s+(?:by\s+)?(.+)',
    r'\b[Ss]igned\b[^,]*\bseason,?\s+(?:to|b|y)\s+(.+)',
    r'\b[Tt]raded (?:on [^,]*? )?to\s+(.+)',
    r'\b(?:[Bb]ack|[Rr]eturned)\b(?:\s+for the \d{4}[-–]\d\d season)?\s+to\s+(.+)',
    r'\b[Mm]ade (?:his )?(?:professional |senior )?debut (?:with|for)\s+(.+)',
    r'\b[Mm]ade (?:his )?(?:professional |senior )?debut\b[^,]*?\bseason with\s+(.+)',
    r'\b(?:[Rr]e)?[Jj]oined\s+(?!them\b)(.+)',
    r'^Moved to [^,]*?\bseason,? by\s+(.+)',
    r'\b[Ss]igned for (?!the\b|a\b)([A-Z].+)',
    r'\bsigned ([A-Z].+)',
    r'^Moved (?:back )?to [^,]*?\bseason with\s+(.+)',
    r'^Moved to ([^,]+?) for the \d{4}[-–]\d\d season\b',
)]
# "Played with X" only as the sentence's own statement: "also played with" is a second team
_PLAYED = re.compile(r'^(?:In [^,]*?,? )?(?:Played|Finished)(?: the \d{4}[-–]\d\d season)? (?:with|for)\s+(.+)')
_TYPOS = ((re.compile(r'<'), ''), (re.compile(r'\b(?:SIgned|Sgned|ssigned)\b'), 'Signed'),
          (re.compile(r'\bsgned\b'), 'signed'), (re.compile(r'\bsignedby\b'), 'signed by'),
          (re.compile(r'\bby(?=[A-Z])'), 'by '),
          (re.compile(r'\.oved to\b'), '.Moved to'))
# a country (or the NBA) is where he went, not a club
_COUNTRY = (r'(?:USA|United States|Spain|France|Italy|Greece|Turkey|Turkiye|Russia|Serbia|Germany|Lithuania|Israel|China'
            r'|Poland|Croatia|Puerto Rico|Japan|Australia|Ukraine|NBA)')
# "the main team" names no club
_TEAM_ONLY = re.compile(r'(?:the )?(?:(?:main|first|senior|youth|junior|espoirs|reserve|second|2nd) )+team', re.I)
_NOT_STINT = re.compile(r'college basketball|high[- ]school|^Assigned\b|\bDraft\b', re.I)
_CUT = re.compile(
    r',|\s\(|\)|\s+-\s'
    r'|\s+(?:for (?:the\b|a\b|\d)|till\b|until\b|during\b|through\b|before\b|since\b|where\b|but\b|also\b|played\b'
    r'|for\.?$|starting\b|to play\b|to a \d|on (?:a|loan)\b|as a\b|and (?!Zekerheid\b|Hove\b)|of the\b|in (?=the\b|[A-Z])'
    r'|(?:in|on) (?:late )?' + _MONTH + r'\b|in \d{4}\b|(?:(?:the|from|fror|tll|uring|starting)\s+){1,3}\d{4}[-–]\d\d)')
_NOT_CLUB = re.compile(r'^(?:both|the same|them|there|same|another|for|a|an)\b')     # lower case: "A.S." is a club
_RETIRED = re.compile(r'\bretire[ds]?\b|\bretirement\b|(?:finished|ended) (?:his |the )?(?:playing )?career', re.I)
_NOT_RETIRED = re.compile(r'number|jersey|national team|out of retirement', re.I)


def _season_of(year, month):
    """The season a date belongs to: January to June close the one that started the year before."""
    return year if month >= 7 else year - 1


def _named_season(sentence):
    """(start year of the first 'YYYY-YY' or None, True when the sentence has a garbled season)."""
    if re.search(r'\b\d{5,}\b', sentence):
        return None, True
    found = None
    for start, end in re.findall(r'\b(\d{4})\s*[-–]\s*(\d{4}|\d\d)\b', sentence):
        y = int(start)
        if not 1950 <= y <= CURRENT_SEASON + 1 or int(end) % 100 != (y + 1) % 100:
            return None, True
        found = found or y
    return found, False


def _month_date(sentence):
    """(season, month) of "In December'11" and the like, or None."""
    m = _DATE.search(sentence)
    if not m:
        return None
    word = m.group(1).lower()
    month = next((i for i, start in enumerate(_MONTHS, 1) if word.startswith(start)), None)
    year = int(m.group(2))
    if year < 100:
        year += 2000 if year <= (CURRENT_SEASON + 1) % 100 else 1900
    if month is None or not 1950 <= year <= CURRENT_SEASON + 2:
        return None
    return _season_of(year, month), month


def _clean(captured):
    """The club name at the start of what a pattern captured, or None."""
    name = ' '.join(_CUT.split(captured)[0].split()).strip(' .;:')
    name = re.sub(r'^(?:(?:with|to) )?(?:the |[A-Z][a-z]+ with )?', '', name)
    name = re.sub(r'(?:[’\']s (?:first|senior)| main) team$', '', name)
    if re.search(r'\b[A-Z]\.[A-Z]$', name):
        name += '.'
    if len(name) < 2 or _NOT_CLUB.match(name) or re.fullmatch(_COUNTRY, name) or _TEAM_ONLY.fullmatch(name):
        return None
    return name


def _club(sentence):
    """The club a sentence names, or None."""
    text = re.sub(rf'\b{_COUNTRY} and (?=[A-Z])', '', sentence)     # "back to France and ASVEL"
    patterns = _CLUB
    if not re.search(r'\b(?:also|till|until)\b', text):
        patterns = [*_CLUB, _PLAYED]
    for pattern in patterns:
        m = pattern.search(text)
        if m and (name := _clean(m.group(1))):
            return name
    return None


def _retired(sentence, season, dated):
    """The season of a retirement sentence: the one it names, else its date's, else the one before its bare year."""
    if season is not None:
        return season
    if dated:
        return dated[0]
    m = re.search(r'\b((?:19|20)\d\d)\b', sentence)
    return int(m.group(1)) - 1 if m else None


def _row(season, dated, club):
    """[season, month or 0, club]: the named season, else the date's. The date's month stays unless it is a
    November to May one that falls in another season than the named one."""
    if season is None:
        return [dated[0], dated[1], club]
    month = dated[1] if dated else 0
    if month and dated[0] != season and (month >= 11 or month <= 5):
        month = 0
    return [season, month, club]


def parse_bio(text):
    """(rows, retired) of a bio: rows are [season, month or 0, club] in season order, `retired` the season of its
    retirement line or None. A season the text names wins over the date's (see _row). A line without a date or with a
    garbled season is left out."""
    rows, retired = [], None
    text = text or ''
    for typo, fixed in _TYPOS:
        text = typo.sub(fixed, text)
    for sentence in _SENTENCES.split(text):
        sentence = ' '.join((sentence or '').split())
        if not sentence:
            continue
        season, garbled = _named_season(sentence)
        if garbled:
            continue
        dated = _month_date(sentence)
        if _RETIRED.search(sentence) and not _NOT_RETIRED.search(sentence):
            retired = _retired(sentence, season, dated) or retired
            continue
        if _NOT_STINT.search(sentence) or (season is None and dated is None):
            continue
        club = _club(sentence)
        if club:
            rows.append(_row(season, dated, club))
    rows.sort(key=lambda r: r[0])     # stable: within a season the text's order stands
    if retired is not None and rows and rows[-1][0] > retired:
        retired = None                # he came back
    return rows, retired


# ── Wikipedia ───────────────────────────────────────────────────────────

_KINDS = (('between two', 'el'), ('to a euroleague', 'in'), ('leaving a euroleague', 'out'), ('retirement', 'retired'))


def _template(match):
    parts = match.group(1).split('|')
    name = parts[0].strip().lower()
    args = [a.strip() for a in parts[1:] if '=' not in a]
    if name == 'dts':
        return ' '.join(args)
    if name == 'sortname':
        return ' '.join(args[:2])
    if name in ('center', 'nowrap', 'small', 'sort'):
        return args[-1] if args else ''
    return ''                                   # flags, references, notes


def _plain(wikitext):
    """The wikitext with references removed, links as their shown text and templates resolved."""
    text = re.sub(r'<!--.*?-->|<ref[^>]*/>|<ref[^>]*>.*?</ref>', '', wikitext, flags=re.S)
    link = re.compile(r'\[\[((?:(?!\[\[|\]\]).)*)\]\]', re.S)
    template = re.compile(r'\{\{((?:(?!\{\{|\}\}).)*)\}\}', re.S)
    changed = 1
    while changed:
        text, links = link.subn(
            lambda m: '' if re.match(r'\s*(?:File|Image):', m.group(1), re.I) else m.group(1).split('|')[-1], text)
        text, templates = template.subn(_template, text)
        changed = links + templates
    return text


def _cells(line):
    """[(attributes, value, is header)] of one table line that starts cells."""
    header = line.startswith('!')
    out = []
    for part in re.split(r'\|\||!!' if header else r'\|\|', line[1:]):
        attrs, sep, value = part.partition('|')
        out.append([attrs, value, header] if sep else ['', attrs, header])
    return out


def _table_rows(table):
    rows, cells = [], []
    for line in table.split('\n'):
        line = line.strip()
        if line.startswith(('|-', '|}', '{|')):
            if cells:
                rows.append(cells)
            cells = []
        elif line.startswith('|+'):
            continue
        elif line.startswith(('|', '!')):
            cells += _cells(line)
        elif cells:
            cells[-1][1] += '\n' + line         # a list inside a cell
    if cells:
        rows.append(cells)
    return rows


def _span(attrs, name):
    m = re.search(name + r'\s*=\s*"?\s*(\d+)', attrs)
    return int(m.group(1)) if m else 1


def _value(cell):
    text = re.sub(r'<br\s*/?>', ' ', cell)
    text = re.sub(r'<[^>]*>', '', text).replace("''", '').replace('&nbsp;', ' ')
    return ' '.join(re.sub(r'[\^†‡*]', ' ', text).split())


def _date(value, season, in_season):
    """'YYYY-MM-DD' of "June 13" or "13 June" in the article of `season`, '' when unreadable."""
    words = {w[:3].lower(): w for w in re.findall(r'[A-Za-z]+', value)}
    month = next((i for i, m in enumerate(('jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct',
                                           'nov', 'dec'), 1) if m in words), None)
    day = re.search(r'\b(\d{1,2})\b', value)
    if not month or not day:
        return ''
    year = season + 1 if month <= (8 if in_season else 3) else season
    try:
        return date(year, month, int(day.group(1))).isoformat()
    except ValueError:
        return ''


def _last_team(cell):
    """The club of a retirement row's list: the one with the latest year."""
    best, best_year = '', -1
    for line in cell.split('\n'):
        name = _value(re.sub(r'<small>.*?</small>|\(.*', '', line))
        year = max((int(y) for y in re.findall(r'\b(?:19|20)\d\d\b', line)), default=0)
        if name and year >= best_year:
            best, best_year = name, year
    return best


def _transaction(get, kind, season, in_season):
    """The stored row of a table row's cells, None without a player."""
    player = _value(get('player'))
    if not player:
        return None
    return {'date': _date(_value(get('date')), season, in_season), 'player': player,
            'from': _last_team(get('team')) if kind == 'retired' else _value(get('from')),
            'to': '' if kind == 'retired' else _value(get('to')), 'kind': kind}


def _parse_table(table, kind, season):
    out, cols, pending, in_season = [], None, {}, False
    for cells in _table_rows(table):
        if len(cells) == 1 and _span(cells[0][0], 'colspan') > 1:
            in_season = 'in-season' in cells[0][1].lower() or 'in season' in cells[0][1].lower()
            continue
        if cols is None:
            names = [_value(c[1]).lower() for c in cells]
            if 'date' in names:
                cols = {}
                for i, n in enumerate(names):
                    key = ('player' if n in ('player', 'name') else 'team' if 'team' in n else n)
                    cols.setdefault(key, i)
            continue
        grid, queue, col = {}, list(cells), 0
        while queue or any(c >= col for c in pending):
            if col in pending:
                left, grid[col] = pending[col]
                pending[col] = (left - 1, grid[col])
                if left == 1:
                    del pending[col]
                col += 1
                continue
            if not queue:
                col += 1
                continue
            attrs, value, _ = queue.pop(0)
            for _i in range(_span(attrs, 'colspan')):
                grid[col] = value
                if _span(attrs, 'rowspan') > 1:
                    pending[col] = (_span(attrs, 'rowspan') - 1, value)
                col += 1

        try:
            row = _transaction(lambda name: grid.get(cols.get(name), ''), kind, season, in_season)
        except (AttributeError, TypeError, ValueError) as e:
            print(f'WARNING Wikipedia {season}: a row skipped ({type(e).__name__}: {e})')
            continue
        if row:
            out.append(row)
    return out


def parse_wiki(wikitext):
    """[{date, player, from, to, kind}] of a season's transactions article; [] when it is not one."""
    year = re.search(r'for the (20\d\d)\b', _plain((wikitext or '').split('==', 1)[0]))
    if not year:
        return []
    season = int(year.group(1))
    parts = re.split(r'^(={2,})\s*(.*?)\s*\1\s*$', _plain(wikitext), flags=re.M)
    out = []
    for heading, body in zip(parts[2::3], parts[3::3]):
        kind = next((k for words, k in _KINDS if words in heading.lower()), None)
        if not kind:
            continue
        for table in re.findall(r'^\{\|.*?^\|\}', body, flags=re.M | re.S):
            out += _parse_table(table, kind, season)
    return out


# ── fetching ────────────────────────────────────────────────────────────

class Refused(Exception):
    """The site does not want this client: it is left alone."""


class _Empty:
    status_code, headers = 200, {}

    def raise_for_status(self):
        pass

    def json(self):
        return {}


class Polite:
    """A session that names a generic client, stops asking a site that refuses and reads a 404 as an empty answer."""

    def __init__(self, session):
        self.session = session
        self.hosts = set()

    def refused(self, url):
        return urlsplit(url).netloc in self.hosts

    def get(self, url, params=None, headers=None, timeout=None):
        if self.refused(url):
            raise Refused(urlsplit(url).netloc)
        r = self.session.get(url, params=params, headers={**(headers or {}), 'User-Agent': USER_AGENT},
                             timeout=timeout)
        if r.status_code == 404:
            return _Empty()
        page = 200 <= r.status_code < 300 and 'text/html' in r.headers.get('Content-Type', '')
        if r.status_code == 403 or page:
            self.hosts.add(urlsplit(url).netloc)
            print(f'WARNING {urlsplit(url).netloc} refuses (status {r.status_code}): left alone', flush=True)
            raise Refused(urlsplit(url).netloc)
        return r


def _get(web, url, params=None, budget=None):
    return None if web.refused(url) else fetch_coaches._get_json(web, url, params, budget)


def _read(path, default):
    if not os.path.exists(path):
        return default
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def _write(path, text):
    """Replace the file through a temporary one, so a killed run cannot leave it cut off; only when the text differs."""
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            if f.read() == text:
                return
    tmp = path + '.tmp'
    try:
        with open(tmp, 'w', encoding='utf-8', newline='') as f:
            f.write(text)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _compact(value):
    return json.dumps(value, separators=(',', ':'), ensure_ascii=False)


def _registration(r):
    """(player, [club code, club name, start, end, last team]) of a people-list row, None when it is not a player's."""
    code, club = (r.get('person') or {}).get('code'), r.get('club') or {}
    if r.get('type') != 'J' or not code or not club.get('code'):
        return None
    if not isinstance(code, str) or not isinstance(club['code'], str):
        raise TypeError('a code that is not text')
    return code, [club['code'], ' '.join((club.get('name') or '').split()), (r.get('startDate') or '')[:10],
                  (r.get('endDate') or '')[:10], ' '.join((r.get('lastTeam') or '').split())]


def _registrations(payload):
    """{player: [[club code, club name, start, end, last team]]} of a people list; ValueError when it is missing,
    cut off or holds no usable player. A malformed row is skipped."""
    rows = payload.get('data') if isinstance(payload, dict) else payload
    if not rows:
        raise ValueError('no list of people')
    if len(rows) >= ROSTER_LIMIT:
        raise ValueError(f'{ROSTER_LIMIT} or more people, the list is cut off')
    out = {}
    for r in rows:
        try:
            found = _registration(r)
        except (AttributeError, TypeError) as e:
            print(f'WARNING roster row skipped ({type(e).__name__}: {e})')
            continue
        if found and found[1] not in out.setdefault(found[0], []):
            out[found[0]].append(found[1])
    if not out:
        raise ValueError(f'no player among {len(rows)} rows')
    return {code: sorted(out[code], key=lambda e: (e[2], e[3], e[0])) for code in sorted(out)}


def _answers_empty(payload):
    """An answer that holds no people, as opposed to a failed request or one without the expected content."""
    rows = payload.get('data', []) if isinstance(payload, dict) else payload
    return payload is not None and rows == []


def fetch_rosters(season, folder, web, budget=None):
    """A list that cannot be read keeps the stored file. An EuroCup list that answers empty leaves the stored EuroCup
    part as it is (empty when there is no file yet), and the EuroLeague rosters are stored beside it."""
    path = os.path.join(folder, f'rosters_{season}.json')
    data = {}
    for comp in ('E', 'U'):
        url = ROSTER_URL.format(c=comp, season=season)
        payload = _get(web, url, {'personType': 'J', 'limit': ROSTER_LIMIT}, budget)
        try:
            data[comp] = _registrations(payload)
        except ValueError as e:
            print(f'WARNING rosters {comp}{season}: {e}; what is stored is kept')
            if comp == 'E' or not _answers_empty(payload):
                return
            data[comp] = _read(path, {}).get(comp, {})
        time.sleep(fetch_coaches.PAUSE)
    _write(path, _compact(data))


def fetch_wiki(seasons, folder, web, budget=None):
    seasons = [s for s in seasons if s >= FIRST_WIKI_SEASON]
    if not seasons:
        return
    titles = {s: f'List of {s}–{(s + 1) % 100:02d} EuroLeague transactions' for s in seasons}
    payload = _get(web, WIKI_URL, {'action': 'query', 'prop': 'revisions', 'rvprop': 'content', 'rvslots': 'main',
                                   'redirects': 1, 'format': 'json', 'formatversion': 2,
                                   'titles': '|'.join(titles.values())}, budget)
    pages = ((payload or {}).get('query') or {}).get('pages') or []
    for season in seasons:
        page = next((p for p in pages if str(season) + '–' in p.get('title', '') and p.get('revisions')), None)
        rows = parse_wiki(page['revisions'][0]['slots']['main']['content']) if page else []
        if not rows:
            print(f'WARNING Wikipedia {season}: no transactions read; file kept as it is')
            continue
        url = 'https://en.wikipedia.org/wiki/' + quote(page['title'].replace(' ', '_'))
        _write(os.path.join(folder, f'wiki_{season}.json'), _compact({'url': url, 'rows': rows}))


def players(cache_dir):
    """Codes of everyone in the box scores."""
    codes = set()
    for path in player_games.of_seasons(glob(os.path.join(cache_dir, 'player_games_*.csv')), ALL_SEASONS):
        codes.update(pd.read_csv(path, usecols=['player_id'], dtype=str)['player_id'].dropna().str.strip())
    return sorted(c for c in codes if c)


def recent_players(cache_dir, folder):
    """Codes of everyone in the box scores or on a roster of the current or the previous season."""
    codes = set()
    for season in (CURRENT_SEASON - 1, CURRENT_SEASON):
        path = os.path.join(cache_dir, f'player_games_{season}.csv')
        if os.path.exists(path):
            codes.update(pd.read_csv(path, usecols=['player_id'], dtype=str)['player_id'].dropna().str.strip())
        for part in _read(os.path.join(folder, f'rosters_{season}.json'), {}).values():
            codes.update(part)
    return codes


def bios_due(codes, bios, every, recent=()):
    """Whose bio to ask for: all without one, or (the default run) new players first, then the `recent` ones and then
    the rest, each longest ago first."""
    new = [c for c in codes if c not in bios]
    if every:
        return new
    today = date.today()
    old = sorted((c not in recent, bios[c]['at'], c) for c in codes
                 if c in bios and (today - date.fromisoformat(bios[c]['at'])).days > BIO_DAYS)
    return (new + [c for *_, c in old])[:BIO_LIMIT]


def _write_bios(path, bios):
    """One player a line, so a run changes only the lines it read."""
    lines = ',\n'.join(f'{_compact(c)}:{_compact(bios[c])}' for c in sorted(bios))
    _write(path, '{\n' + lines + '\n}\n')


def fetch_bios(cache_dir, folder, web, budget=None, every=False):
    path = os.path.join(folder, 'bios.json')
    bios = _read(path, {})
    today = date.today().isoformat()

    def ask(code):
        payload = _get(web, BIO_URL.format(code=code), budget=budget)
        time.sleep(fetch_coaches.PAUSE)
        return code, payload

    def save():
        if got:
            _write_bios(path, bios)

    due = bios_due(players(cache_dir), bios, every, recent_players(cache_dir, folder))
    pool = ThreadPoolExecutor(BIO_WORKERS) if every else None
    got = 0
    try:
        for code, payload in (pool.map if pool else map)(ask, due):
            if not isinstance(payload, dict):
                continue
            rows, retired = parse_bio(payload.get('bio'))
            old = bios.get(code)
            if old and not rows and retired is None:        # an emptied bio does not erase what it said
                rows, retired = old['rows'], old['retired']
            bios[code] = {'at': today, 'rows': rows, 'retired': retired}
            got += 1
            if got % FLUSH_EVERY == 0:
                save()
                print(f'  bios: {got}/{len(due)}', flush=True)
    finally:
        if pool:
            pool.shutdown(cancel_futures=True)
        save()
        print(f'bios: {got} of {len(due)} read, {len(bios)} stored', flush=True)


def load(cache_dir=CACHE_DIR):
    """{'rosters': {season: ...}, 'bios': {...}, 'wiki': {season: {url, rows}}} of the stored files."""
    folder = os.path.join(cache_dir, SUBDIR)

    def by_season(prefix):
        out = {}
        for path in glob(os.path.join(folder, f'{prefix}_*.json')):
            out[int(re.search(r'_(\d{4})\.json$', path).group(1))] = _read(path, {})
        return dict(sorted(out.items()))
    return {'rosters': by_season('rosters'), 'bios': _read(os.path.join(folder, 'bios.json'), {}),
            'wiki': by_season('wiki')}


def main(argv=None, cache_dir=CACHE_DIR, session=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--all', action='store_true', help='every season, and every bio not yet stored')
    args = ap.parse_args(argv)
    folder = os.path.join(cache_dir, SUBDIR)
    web = Polite(session or requests.Session())
    budget = fetch_coaches.Budget(None if args.all else RATE_WAIT)
    seasons = ALL_SEASONS if args.all else [CURRENT_SEASON]
    try:
        os.makedirs(folder, exist_ok=True)
        for season in seasons:
            fetch_rosters(season, folder, web, budget)
        fetch_wiki(seasons, folder, web, budget)
        fetch_bios(cache_dir, folder, web, budget, args.all)
    except fetch_coaches.BudgetSpent as e:
        print(f'fetch_transfers: stopped early, a site is limiting or failing requests ({e}). '
              'The next run gets the rest.', flush=True)
    except Exception as e:  # noqa: BLE001 - this step must never stop the refresh
        print(f'WARNING fetch_transfers: {type(e).__name__}: {e}; files kept as they are')
    return 0


if __name__ == '__main__':
    main()
