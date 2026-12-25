"""Who arrived at and left each EuroLeague club, from and to where, and how signings turned out (pure functions).

Rules: superpowers/specs/2026-12-24-transfers-design.md. `pg` = player-games, `sources` = fetch_transfers.load()
(with `fixtures` = {season: clubs in the schedule} for the current one), seasons are start years.

A player is "with" a club at the end of a season when he played for it last, or is registered with it and has not left.
He arrives when he plays for a club he was not with the season before, and leaves it the first season he is no longer
with it. Box scores decide moves between EuroLeague clubs; for other clubs the sources vote (`vote`). Nothing is guessed:
without a source the club is unknown.

A move between two EuroLeague clubs keeps its two ends, and `via` = [code, name] of a club a source puts in between
(`clubs_between`): on the departure the first one, on the arrival the last one, else None. Rows: `moves`; the player's
list: `players`.
"""
import re
import unicodedata
from collections import namedtuple
from datetime import date

import numpy as np

import clubs
import projections as pr
import transfer_clubs as tc
from player_games import fix_code

FIRST = 2008                    # the first season with arrivals and departures
FIRST_REVIEW = 2016             # disagreements between sources are collected from here on
LATE_DAYS = 30                  # a debut later than this after the season's first game can be "during the season"
LATE_GAMES = 8                  # an undated debut after this many games of the club has an unknown timing
MIN_ROSTER = 8                  # this many registered players put a club in the current season
FULL_ROSTER = 12                # with a game played too: from here on a player missing from the roster has left
IN_SEASON = (11, 12, 1, 2, 3, 4, 5)         # bio months inside a season; June to September are summer dates
Z = 1.96
SURPRISES = 10

# (season, player, 'from' | 'to' | 'via') -> (club text, or 'retired' for 'to'; source URL): checked by hand, beats every
# source. 'via' = a club between two EuroLeague clubs: the arrival and the departure each look it up with their own season,
# the same one for a move straight from club to club.
# The checks behind them: superpowers/reports/2026-12-24-transfers-check.md.
FIXES = {
    (2011, '000753', 'to'): ('Houston Rockets',                                                     # Jaaber
                             'https://basketball.realgm.com/player/Ibrahim-Jaaber/Summary/1741'),
    (2012, '000753', 'from'): ('Houston Rockets',
                               'https://basketball.realgm.com/player/Ibrahim-Jaaber/Summary/1741'),
    (2011, 'BAE', 'from'): ('Spartak St Petersburg',                                                # Antic
                            'https://www.proballers.com/basketball/player/17680/pero-antic'),
    (2015, '004840', 'from'): ('Alaska Aces',                                                       # R. Travis
                               'https://sports.inquirer.net/186674/alaska-import-romeo-travis-beats-az-reid-for-'
                               'best-import-award'),
    (2021, '011302', 'from'): ('Houston Rockets',                                                   # Exum
                               'https://www.hoopsrumors.com/2021/12/dante-exum-close-to-joining-spanish-team.html'),
    (2022, '011286', 'via'): ('Los Angeles Lakers',                                               # Bacon
                                'https://www.hoopsrumors.com/2022/10/lakers-waive-bacon-mccoy-sign-harrison-'
                                'figueroa.html'),
    (2022, '004172', 'via'): ('Reggio Emilia',                                                  # M. Ponitka
                                  'https://basketnews.com/news-178306-mateusz-ponitka-officially-transfers-from-'
                                  'reggio-emilia-to-panathinaikos.html'),
}

# Which claim wins when no two sources agree, best first. A claim dated closer to the move than the EuroCup spell is
# CLOSER; SPELL = the EuroCup (or an unplayed EuroLeague) registration.
CLOSER, SPELL, FEED, WIKI, BIO = range(5)

# source: 'box', 'fix', 'eurocup', 'roster' (EuroLeague registration), 'feed', 'wiki' or 'bio'. `own` = the club's own
# youth or second team (then no code or name). `at` orders claims of one rank, the latest first.
Claim = namedtuple('Claim', 'source rank own code name at')


def claim(source, text, season, rank, own_of=None, at=''):
    """The club a source names, or None when the text names no club. `own_of` = the club he joined."""
    if own_of and tc.is_own(text, own_of):
        return Claim(source, rank, True, None, None, at)
    found = tc.club(text, season)
    return Claim(source, rank, False, found[0], found[1], at) if found else None


def key(c):
    """What makes two claims name the same club."""
    return 'own' if c.own else c.code or tc.fold(c.name)


def shown(c):
    return 'own ranks' if c.own else c.name


def vote(claims):
    """The club two sources agree on, else the best ranked claim (the latest of a rank); None without claims."""
    if not claims:
        return None
    named = {}
    for c in claims:
        named.setdefault(key(c), set()).add(c.source)
    agreed = [c for c in claims if len(named[key(c)]) > 1]
    pool = agreed or claims
    best = min(c.rank for c in pool)
    return max((c for c in pool if c.rank == best), key=lambda c: c.at)


# ── Dates ────────────────────────────────────────────────────────────────────

def season_month(month):
    """July = 1 ... June = 12, 0 = no month."""
    return (month - 7) % 12 + 1 if month else 0


def month_start(season, month):
    return f'{season if month >= 7 else season + 1}-{month:02d}-01'


def next_month_start(season, month):
    year = season if month >= 7 else season + 1
    return f'{year + month // 12}-{month % 12 + 1:02d}-01'


def days_between(a, b):
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


# ── Names ────────────────────────────────────────────────────────────────────

def person(name):
    """'SHORT, T.J.' and 'T.J. Short' as one key: first name first, no case, accents or punctuation."""
    last, comma, first = name.partition(',')
    s = f'{first} {last}' if comma else name
    s = unicodedata.normalize('NFKD', s.replace('ı', 'i').replace('ł', 'l').replace('Ł', 'L'))
    s = re.sub(r"[.'’`]", '', s.encode('ascii', 'ignore').decode().lower())
    s = re.sub(r'[^a-z0-9]+', ' ', s).strip()
    words = re.sub(r'\b[a-z](?: [a-z]\b)+', lambda m: m.group().replace(' ', ''), s).split()    # "T. J." = "TJ"
    return ' '.join(w for w in words if w not in ('jr', 'sr', 'ii', 'iii', 'iv'))


def match_player(name, names, clubs_of, row_clubs):
    """The player a Wikipedia name stands for, or None: of those with the name, the only one, else the only one who had
    anything to do with a club of the row. Nobody of that name: the only one with the surname and a first name starting
    with the same three letters (Matt, Matthew) who had to do with a club of the row."""
    key_ = person(name)
    found = names.get(key_, set())
    if not found and ' ' in key_:
        first, last = key_.split()[0][:3], key_.split()[-1]
        found = {p for other, players_ in names.items() if other.split()[-1:] == [last] and other[:3] == first
                 for p in players_ if clubs_of.get(p, set()) & row_clubs}
    elif len(found) > 1:
        found = [p for p in found if clubs_of.get(p, set()) & row_clubs]
    return next(iter(found)) if len(found) == 1 else None


# ── What is known ────────────────────────────────────────────────────────────

def _stints(pg):
    """{season: {player: [[club, first date, last date]]}}: his runs of games with one club, in playing order."""
    out = {}
    g = pg.sort_values(['date', 'gamecode'], kind='stable')
    for season, player, team, day in zip(g['season'], g['player_id'], g['team'], g['date']):
        runs = out.setdefault(int(season), {}).setdefault(player, [])
        if runs and runs[-1][0] == team:
            runs[-1][2] = day
        else:
            runs.append([team, day, day])
    return out


def _entries(rosters, comp):
    """{season: {player: [(club code, club name, start, end, last team)]}} with the reviewed player codes."""
    out = {}
    for season, d in rosters.items():
        players = out.setdefault(int(season), {})
        for code, rows in d.get(comp, {}).items():
            players.setdefault(fix_code(season, code, ''), []).extend(tuple(r) for r in rows)
    return out


class Facts:
    """Everything the rules ask about, indexed by season and player."""

    def __init__(self, pg, sources, current):
        self.current = current
        self.stints = _stints(pg)
        self.E = _entries(sources['rosters'], 'E')
        self.U = _entries(sources['rosters'], 'U')
        self.bios = sources['bios']
        g = pg.drop_duplicates(['season', 'team', 'gamecode'])
        self.games = {(int(s), t): sorted(d) for (s, t), d in g.groupby(['season', 'team'])['date']}
        self.span = {int(s): (d.min(), d.max()) for s, d in pg.groupby('season')['date']}
        self.stats = pg.groupby(['season', 'player_id', 'team']).agg(
            gp=('gamecode', 'nunique'), mpg=('minutes', 'mean'), pts=('pts', 'mean'), reb=('reb', 'mean'),
            pir=('pir', 'mean')).to_dict('index')
        self.names = pg.sort_values(['date', 'gamecode'], kind='stable').groupby('player_id')['player_name'].last(
        ).to_dict()

        self.clubs = {}                 # season -> the clubs of the EuroLeague
        for season, team in self.games:
            self.clubs.setdefault(season, set()).add(team)
        entries = self.E.get(current, {})
        count = {}
        for rows in entries.values():
            for code in {r[0] for r in rows}:
                count[code] = count.get(code, 0) + 1
        self.rostered = {c for c, n in count.items() if n >= MIN_ROSTER}
        self.filled = {c for c, n in count.items() if n >= FULL_ROSTER and (current, c) in self.games}
        fixtures = set(sources.get('fixtures', {}).get(current, ()))
        if current in self.clubs or self.rostered or fixtures:
            # without a schedule nobody can be said to have left the EuroLeague
            stay = set() if fixtures else self.clubs.get(current - 1, set())
            self.clubs[current] = self.clubs.get(current, set()) | self.rostered | fixtures | stay
        self.wiki = self._match_wiki(sources['wiki'], pg)
        # `hold` and `also_registered` as they stood at the end of the season before the one being worked on
        self.held, self.registrations = {}, {}

    def _match_wiki(self, articles, pg):
        """{season: {player: [rows of that season's article]}}."""
        by_season = {int(s): g for s, g in pg.groupby('season')[['player_id', 'player_name', 'team']]}
        out = {}
        for season, article in articles.items():
            season = int(season)
            names, clubs_of = {}, {}
            for s in (season - 1, season):
                for comp in (self.E, self.U):           # registered without playing is a player too
                    for p, entries in comp.get(s, {}).items():
                        if p in self.names:
                            names.setdefault(person(self.names[p]), set()).add(p)
                            clubs_of.setdefault(p, set()).update(e[0] for e in entries)
                if s in by_season:
                    g = by_season[s]
                    for p, name, team in zip(g['player_id'], g['player_name'], g['team']):
                        names.setdefault(person(name), set()).add(p)
                        clubs_of.setdefault(p, set()).add(team)
            for row in article.get('rows', []):
                row_clubs = {c[0] for c in (tc.club(row.get(k, ''), season) for k in ('from', 'to')) if c and c[0]}
                player = match_player(row['player'], names, clubs_of, row_clubs)
                if player:
                    out.setdefault(season, {}).setdefault(player, []).append(row)
        return out

    def unfilled(self, season, club):
        """A current-season roster that may still be missing players: not being on it says nothing."""
        return season == self.current and club not in self.filled

    def played(self, season, player):
        return self.stints.get(season, {}).get(player, [])

    def entries(self, comp, season, player):
        return getattr(self, comp).get(season, {}).get(player, [])

    def registered(self, season, player, club):
        """On the club's EuroLeague or EuroCup roster."""
        return any(e[0] == club for comp in ('E', 'U') for e in self.entries(comp, season, player))

    def bio_rows(self, player):
        return self.bios.get(player, {}).get('rows', [])

    def wiki_rows(self, season, player):
        return self.wiki.get(season, {}).get(player, [])


def names_club_of(text, season, c):
    """Does the text name the club of the claim?"""
    other = claim('bio', text, season, BIO) if c else None
    return bool(other) and key(other) == key(c)


def names_club(text, season, code):
    found = tc.club(text, season)
    return bool(found) and found[0] == code


# ── Leaving during a season ──────────────────────────────────────────────────

def later_move(f, season, player, club, c):
    """Is the date the source gives inside `season` only the move he makes the summer after? Yes when the club of the
    claim is the one he first plays or registers for in the EuroLeague the next season, and nothing puts him there or
    anywhere else before: no EuroCup registration from the date on, no other club's EuroLeague roster, and his club did
    not take him off its own roster before its last game."""
    if not c.code or season >= f.current:
        return False
    ends = [e[3] for e in f.entries('E', season, player) if e[0] == club]
    if ends and '' < max(ends) < f.games[(season, club)][-1]:
        return False
    if any(e[0] != club and (e[0] == c.code or e[2] > c.at) for e in f.entries('U', season, player)):
        return False
    if {e[0] for e in f.entries('E', season, player)} | {r[0] for r in f.played(season, player)} != {club}:
        return False
    runs = f.played(season + 1, player)
    if runs:
        return runs[0][0] == c.code
    return {e[0] for e in f.entries('E', season + 1, player)} == {c.code}


def leaving(f, season, player, club, last_game):
    """What dates his leaving `club` during `season`: (claims, retired, the date). `last_game` = his last one for the
    club in that season, None without one. A date counts from the season's start to the club's last game, when he played
    no game for the club after it; the move he only makes the summer after does not count (`later_move`)."""
    if (season, club) not in f.games:
        return [], False, None
    first, until = f.games[(season, club)][0], f.games[(season, club)][-1]
    if season == f.current:
        until = '9999'
    elif club in clubs.VOID.get(season, ()):        # expelled: its games ended before the season did
        until = f.span[season][1]
    claims, retired, dates = [], False, []
    rows = f.bio_rows(player)
    for i, (s, month, text) in enumerate(rows):
        if s != season or month not in IN_SEASON:
            continue
        start = month_start(season, month)
        back = any(r[0] <= season and names_club(r[2], r[0], club) for r in rows[i + 1:])
        if start > until or back or (last_game and last_game >= next_month_start(season, month)):
            continue
        c = claim('bio', text, season, BIO, at=start)
        if c and c.code != club and not tc.is_own(text, club):
            claims.append(c)
            dates.append(start)
    for row in f.wiki_rows(season, player):
        day = row['date']
        if not names_club(row['from'], season, club) or not first < day <= until or (last_game and last_game > day):
            continue
        if row['kind'] == 'retired':
            retired = True
            dates.append(day)
        else:
            c = claim('wiki', row['to'], season, WIKI, at=day)
            if c and c.code != club and not tc.is_own(row['to'], club):
                claims.append(c)
                dates.append(day)
    if claims and not retired and all(later_move(f, season, player, club, c) for c in claims):
        return [], False, None
    return claims, retired, min(dates) if dates else None


def has_left(f, season, player, club, last_game):
    return leaving(f, season, player, club, last_game)[2] is not None


def back_from(f, season, player, club):
    """Did he start `season` elsewhere and come back to `club`, his club of the season before too? The clubs in between,
    as the claims of the sources, [] when he was there all along: his first game is more than LATE_DAYS after the
    season's first, and the bio lists another club and then `club` again, or Wikipedia dates his coming from another
    club. A late first game alone can be an injury."""
    runs = f.played(season, player)
    if not runs or runs[0][0] != club or days_between(f.span[season][0], runs[0][1]) <= LATE_DAYS:
        return []
    rows = [(month, text) for s, month, text in f.bio_rows(player) if s == season]
    again = max((i for i, (_, text) in enumerate(rows) if names_club(text, season, club)), default=0)
    found = [claim('bio', text, season, BIO, own_of=club) for _, text in rows[:again]]
    found += [claim('wiki', row['from'], season, WIKI, own_of=club, at=row['date']) for row in f.wiki_rows(season, player)
              if row['kind'] != 'retired' and names_club(row['to'], season, club)
              and f.span[season][0] < row['date'] <= runs[0][1]]
    return [c for c in found if c and c.code != club and not c.own]


# ── Who is with whom ─────────────────────────────────────────────────────────

def hold(f, season, player, before):
    """{club: (season, games)} the clubs he has played for and is still with at the end of `season`; `before` = the same
    a season earlier."""
    runs = f.played(season, player)
    if runs:
        club, _, last_game = runs[-1]
        if has_left(f, season, player, club, last_game):
            return {}
        return {club: (season, f.stats[(season, player, club)]['gp'])}
    kept = {}
    for club, seen in before.items():
        if (f.unfilled(season, club) or f.registered(season, player, club)) and not has_left(f, season, player, club, None):
            kept[club] = seen
    return kept


def also_registered(f, season, player):
    """The clubs he is registered with at the end of `season` without playing for them: after having played elsewhere in
    the EuroLeague only a registration that starts after his last game counts."""
    runs = f.played(season, player)
    out = set()
    for comp in ('E', 'U'):
        for code, _, start, _, _ in f.entries(comp, season, player):
            if any(r[0] == code for r in runs) or (runs and start <= runs[-1][2]):
                continue
            if f.registered(season, player, code) and not has_left(f, season, player, code, None):
                out.add(code)
    return out


# ── The club before ──────────────────────────────────────────────────────────

def arrival_row(rows, season, club, late=True):
    """Index of the bio row that names his joining `club` for `season`, or None: the first of that season, else the last
    of the season before (he signed, did not play and may have been lent out) when no other club of that season follows
    it. Not `late`: of the season before only a June row, which is a signing for this one."""
    found = [i for i, (s, month, text) in enumerate(rows)
             if (s == season or s == season - 1 and (late or month == 6)) and names_club(text, s, club)]
    for i in found:
        if rows[i][0] == season:
            return i
    if found and all(s >= season or names_club(text, s, club) for s, _, text in rows[found[-1] + 1:]):
        return found[-1]
    return None


def known_elsewhere(f, player, after, season, c):
    """Was he with another club than the claimed one in a season between `after` and `season`?"""
    for s in range(after + 1, season):
        seen = {r[0] for r in f.played(s, player)}
        for comp in ('E', 'U'):
            for code, name, _, _, _ in f.entries(comp, s, player):
                found = tc.club(name, s)
                seen.add(found[0] or tc.fold(found[1]) if found else code)
        if seen and key(c) not in seen:
            return True
    return False


def bio_previous(f, season, player, club, spell_at, spell, returning):
    """The bio's club before he joined, or None. `returning` = the club was in the EuroLeague the season before, so a
    bio row that names it for that season or this one is part of the new spell, not the club before. It is closer to the
    move than the EuroCup spell (`spell_at` = its (season, month), `spell` = its claim) when the bio dates it later or
    lists it after the spell's club."""
    rows = f.bio_rows(player)
    i = arrival_row(rows, season, club, late=returning)     # for a new club an earlier row means he was there
    if i is None:       # the bio does not know of this arrival: only its latest news, and not old news
        earlier = [k for k, r in enumerate(rows) if season - 2 <= r[0] < season]
        k = earlier[-1] if earlier else -1
    else:
        k = i - 1
    while returning and k >= 0 and rows[k][0] >= season - 1 and names_club(rows[k][2], rows[k][0], club):
        k -= 1
    if k < 0 or (i is None and rows[k][0] < season - 2):
        return None
    s, month, text = rows[k]
    closer = spell_at is not None and ((s, season_month(month)) > spell_at or any(
        names_club_of(r[2], r[0], spell) for r in rows[:k]))
    c = claim('bio', text, s, CLOSER if closer else BIO, own_of=club, at=f'{s}-{season_month(month):02d}')
    if c is None or known_elsewhere(f, player, s, season, c):
        return None
    return c


def previous_claims(f, season, player, club, debut):
    """What the sources say about the club he was with before he first played for `club` in `season`."""
    claims = []
    end = f'{season + 1}-06-30'
    spells = [(season, e) for e in f.entries('U', season, player) if e[0] != club and e[2] < debut and e[3] < end]
    spells = spells or [(season - 1, e) for e in f.entries('U', season - 1, player)]
    spell_at, spell = None, None
    if spells:
        s, (_, name, start, _, _) = max(spells, key=lambda x: (x[1][3], x[1][2]))
        spell_at = (s, season_month(int(start[5:7])) if start else 0)
        spell = claim('eurocup', name, s, SPELL, own_of=club, at=start)
        claims.append(spell)
    for code, name, start, _, _ in f.entries('E', season - 1, player):
        if code != club and not any(r[0] == code for r in f.played(season - 1, player)):
            claims.append(claim('roster', name, season - 1, SPELL, own_of=club, at=start))
    for comp in ('E', 'U'):
        for code, _, start, _, last in f.entries(comp, season, player):
            if code == club:
                claims.append(claim('feed', last, season, FEED, own_of=club, at=start))
    for row in f.wiki_rows(season, player):
        if row['kind'] != 'retired' and names_club(row['to'], season, club):
            claims.append(claim('wiki', row['from'], season, CLOSER, own_of=club, at=row['date']))
    returning = club in f.clubs.get(season - 1, ())
    claims.append(bio_previous(f, season, player, club, spell_at, spell, returning))
    return [c for c in claims if c]


def known_before(f, season, player, before, c):
    """Was he with the club of `c` before his time at `before`? Then a source that only says he once came from there
    does not put it in between."""
    rows = f.bio_rows(player)
    at = max((i for i, (s, _, text) in enumerate(rows) if s <= season and names_club(text, s, before)), default=None)
    if at is not None and any(names_club_of(r[2], r[0], c) for r in rows[at + 1:] if r[0] <= season):
        return False
    if at is not None and any(names_club_of(r[2], r[0], c) for r in rows[:at]):
        return True
    for year in range(min(f.stints, default=season), season):
        if year < season - 1 and any(r[0] == c.code for r in f.played(year, player)):
            return True
        for code, name, start, _, _ in f.entries('U', year, player):
            spell = claim('eurocup', name, year, SPELL)
            if spell and key(spell) == key(c) and (year < season - 1 or start <= f'{year}-09-01'):
                return True
    return False


# Each collector yields (date, place in the bio, source, club text, season of the text)

def bio_between(f, season, player, before, club, after, debut):
    """The rows the bio lists between the club left and the club joined, or dates between the two games."""
    rows = f.bio_rows(player)
    joined = arrival_row(rows, season, club)
    end = len(rows) if joined is None else joined          # no row of the arrival: every row may be in between
    left = max((k for k, (s, _, text) in enumerate(rows[:end]) if s <= season and names_club(text, s, before)),
               default=None)
    latest = ''
    for k, (s, month, text) in enumerate(rows[:end]):
        dated = month and month != 6
        day = month_start(s, month) if dated else f'{s}-07-01'
        if s < season - 1 or day > debut or (dated and next_month_start(s, month) <= after):
            continue
        after_left = left is not None and k > left
        listed = joined is not None and (after_left if left is not None else s == season)
        if listed or (dated and (left is None or after_left)):
            latest = max(latest, day)
            yield latest, k, 'bio', text, s


def wiki_between(f, season, player, before, club, after, debut):
    """Moves dated between the two games: where to, and where from of the move to the club joined. A "from" must name a
    club the table knows (an unknown spelling is more likely the club he left, under a sponsor's name) and not one he
    was with before the club left."""
    for year in (season - 1, season):
        for row in f.wiki_rows(year, player):
            if row['kind'] == 'retired' or not after < row['date'] <= debut:
                continue
            if row['date'] < debut:
                yield row['date'], 0, 'wiki', row['to'], season
            c = claim('wiki', row['from'], season, CLOSER)
            if (names_club(row['to'], season, club) and c and not tc.unknown([row['from']])
                    and not known_before(f, season, player, before, c)):
                yield row['date'], 0, 'wiki', row['from'], season


def eurocup_between(f, season, player, club, after, debut):
    """EuroCup registrations that start between the two games, in this season only before he signed for the club."""
    signed = [e[2] for e in f.entries('E', season, player) if e[0] == club and e[2] > after]
    for year in (season - 1, season):
        for _, name, start, _, _ in f.entries('U', year, player):
            if after < start < debut and (year < season or not signed or start <= min(signed)):
                yield start, 0, 'eurocup', name, year


def clubs_between(f, season, player, before, club, after, debut):
    """(first, last) [code, name] of the clubs the sources put between his last game for `before` (`after`) and his first
    one for `club` (`debut`), (None, None) without one. Only dated sources count: the bio (its season and order),
    Wikipedia and EuroCup registrations. The undated last team of a registration does not."""
    found = []
    for day, place, source, text, year in [*bio_between(f, season, player, before, club, after, debut),
                                           *wiki_between(f, season, player, before, club, after, debut),
                                           *eurocup_between(f, season, player, club, after, debut)]:
        c = claim(source, text, year, CLOSER, own_of=club)
        if c and not c.own and c.code not in (before, club) and not tc.is_own(text, before):
            found.append((day, place, c))
    if not found:
        return None, None
    first, last = (pick(found, key=lambda x: x[:2])[2] for pick in (min, max))
    return [first.code, first.name], [last.code, last.name]


# ── Arrivals ─────────────────────────────────────────────────────────────────

def arrival_mark(f, season, player, club, debut):
    """'during', 'unclear' or None for an arrival from outside the season's EuroLeague moves."""
    first = f.span[season][0]
    starts = [e[2] for e in f.entries('E', season, player) if e[0] == club and e[2]]
    dated = bool(starts) and min(starts) > first
    dated = dated or any(s == season and month in IN_SEASON and names_club(text, s, club)
                         for s, month, text in f.bio_rows(player))
    dated = dated or any(row['date'] > first and names_club(row['to'], season, club)
                         for row in f.wiki_rows(season, player))
    if dated:
        return 'during' if days_between(first, debut) > LATE_DAYS else None
    return 'unclear' if sum(d < debut for d in f.games[(season, club)]) >= LATE_GAMES else None


def note(f, review, season, player, club, side, claims, chosen):
    """Keep a disagreement between sources for the review."""
    if review is None or season < FIRST_REVIEW or len({key(c) for c in claims}) < 2:
        return
    stats = f.stats.get((season, player, club)) or f.stats.get((season - 1, player, club)) or {}
    review.append({'season': season, 'player': player, 'n': f.names.get(player, player),
                   'min': round(float(stats.get('mpg', 0)), 1), 'c': club, 'side': side,
                   'said': {c.source: shown(c) for c in claims}, 'chose': shown(chosen)})


def fix_claim(season, player, side, club=None):
    """The reviewed correction as a claim; 'retired', or None without one."""
    if (season, player, side) not in FIXES:
        return None
    text = FIXES[(season, player, side)][0]
    return 'retired' if text == 'retired' else claim('fix', text, season, CLOSER, own_of=club)


def via_fix(season, player, club):
    """[code, name] of the reviewed club between, or None."""
    c = fix_claim(season, player, 'via', club)
    return [c.code, c.name] if c else None


def from_fields(f, season, chosen):
    """(k, f, fn) of the club a player came from."""
    if chosen.own:
        return 'own', None, None
    el = chosen.source in ('box', 'roster', 'fix') and chosen.code in f.clubs.get(season - 1, ())
    return 'el' if el else 'out', chosen.code, None if chosen.code else chosen.name


def arrival(f, season, player, club, index, review):
    """('in' or 'there', row fields) of the `index`-th run of games of `season` at a club he was not with."""
    runs = f.played(season, player)
    debut = runs[index][1]
    new = club not in f.clubs.get(season - 1, ())
    before, after, claims = None, None, []
    if index:
        before, after = runs[index - 1][0], runs[index - 1][2]
    else:
        earlier = f.played(season - 1, player)
        if earlier and earlier[-1][0] != club:
            before, after = earlier[-1][0], earlier[-1][2]
        elif not earlier:       # registered without playing: still with the club he played for before that
            held = [c for c in f.held.get(player, {}) if c != club and c in f.clubs.get(season - 1, ())]
            if held:
                before, after = held[0], f'{season}-06-30'
        claims = previous_claims(f, season, player, club, debut)

    via = None
    chosen = fix_claim(season, player, 'from', club) if not index else None
    if chosen is None and before:
        chosen = Claim('box', CLOSER, False, before, tc.team_name(before), '')
        via = via_fix(season, player, club) or clubs_between(f, season, player, before, club, after, debut)[1]
        note(f, review, season, player, club, 'from', [chosen, *claims], chosen)
    elif chosen is None:
        claims = claims if new else [c for c in claims if c.own or c.code != club]
        chosen = vote(claims)
        if chosen:
            note(f, review, season, player, club, 'from', claims, chosen)

    w = 'during' if index else None
    if chosen is None:
        k, code, name = 'unknown', None, None
        kind = 'there' if new else 'in'
    else:
        k, code, name = from_fields(f, season, chosen)
        k = 'el' if index else k        # within a season the box scores show both clubs in the EuroLeague
        kind = 'there' if new and code == club else 'in'
    if not index and kind == 'in' and k != 'own':
        w = arrival_mark(f, season, player, club, debut)
    return kind, {'k': k, 'f': code, 'fn': name, 'via': via, 'w': w}


# ── The club after ───────────────────────────────────────────────────────────

def late_rows(f, season, player, club):
    """The rows of `season`'s Wikipedia article dated after the club's last game of it: summer moves already."""
    games = f.games.get((season, club))
    if not games or season >= f.current:
        return []
    until = f.span[season][1] if club in clubs.VOID.get(season, ()) else games[-1]
    return [row for row in f.wiki_rows(season, player) if row['date'] > until]


def next_claims(f, season, year, player, club, gone):
    """What the sources say about where he was in `year`, after leaving `club` in `season`. `gone` = None for a summer
    departure, else `leaving` of the season."""
    claims = []
    summer = gone is None
    spell_at = None
    for code, name, start, end, _ in f.entries('U', year, player):
        if year == season and not summer and not (start >= gone[2] or end > gone[2] and code != club):
            continue
        claims.append(claim('eurocup', name, year, SPELL, at=start))
        spell_at = start if spell_at is None else min(spell_at, start)
    played = {r[0] for r in f.played(year, player)}
    for code, name, start, _, _ in f.entries('E', year, player):
        if code != club and code not in played and code in f.clubs.get(year, ()):
            claims.append(claim('roster', name, year, SPELL, at=start))
    if year == season:
        if summer:
            for row in [*late_rows(f, season - 1, player, club), *f.wiki_rows(season, player)]:
                if row['kind'] != 'retired' and names_club(row['from'], season, club):
                    closer = spell_at is not None and row['date'] < spell_at
                    claims.append(claim('wiki', row['to'], season, CLOSER if closer else WIKI, at=row['date']))
        else:
            claims.extend(gone[0])
    claims = [c for c in claims if c]
    if not (year == season and not summer):
        claims.extend(bio_next(f, season, year, player, club, [c for c in claims if c.rank == SPELL]))
    return claims


def bio_next(f, season, year, player, club, spells):
    """The first club the bio names in `year` after his time at `club`: [claim] or []. A later row naming `club` is a
    return: in the season he left it is passed over, in a later one it ends the search. The claim is closer to the move
    than a EuroCup or EuroLeague spell (`spells`) when the bio dates it before the spell's start or lists the spell's
    club after it."""
    rows = f.bio_rows(player)
    at = max((i for i, (s, _, text) in enumerate(rows) if s < season and names_club(text, s, club)), default=None)
    for i, (s, month, text) in enumerate(rows):
        if at is not None and i <= at:
            continue
        early = year == season and s == season - 1 and (month == 6 or (at is not None and month in (0, 1, 2, 3, 4, 5)))
        if (s != year and not early) or (year == season and names_club(text, s, club)):
            continue
        closer = any((month and c.at and month_start(s, month) < c.at[:7]) or any(
            names_club_of(r[2], r[0], c) for r in rows[i + 1:]) for c in spells)
        c = claim('bio', text, s, CLOSER if closer else BIO, at=f'{s}-{season_month(month):02d}')
        return [c] if c else []
    return []


def retired(f, season, player, club):
    """Retired when he left in `season`, as far as the bio or Wikipedia say."""
    if f.bios.get(player, {}).get('retired') in (season - 1, season):
        return True
    return any(row['kind'] == 'retired' and names_club(row['from'], season, club)
               for row in f.wiki_rows(season, player))


def departure(f, season, player, club, gone, review):
    """{k, t, tn, ts, via} of where he went after leaving `club` in `season`."""
    def found(k, t=None, tn=None, year=season, via=None):
        return {'k': k, 't': t, 'tn': tn, 'ts': year if year > season else None, 'via': via}

    def of(c, year):
        el = c.source in ('box', 'roster', 'fix') and c.code in f.clubs.get(year, ())
        return found('el' if el else 'out', c.code, None if c.code else c.name, year)

    fixed = fix_claim(season, player, 'to')
    if fixed:
        return found('retired') if fixed == 'retired' else of(fixed, season)
    runs = f.played(season, player)
    if gone is None and runs and runs[0][0] != club:       # straight to another EuroLeague club
        to, debut = runs[0][0], runs[0][1]
        last = f.played(season - 1, player)
        after = last[-1][2] if last and last[-1][0] == club else f'{season}-06-30'
        via = via_fix(season, player, to) or clubs_between(f, season, player, club, to, after, debut)[0]
        return found('el', to, via=via)

    for year in range(season, f.current + 1):
        later = f.played(year, player) if year > season else []
        if later and later[0][0] == club:
            break
        if later:
            return of(Claim('box', CLOSER, False, later[0][0], tc.team_name(later[0][0]), ''), year)
        claims = next_claims(f, season, year, player, club, gone)
        if year > season and any(c.code == club for c in claims):
            break
        claims = [c for c in claims if c.code != club]
        chosen = vote(claims)
        if chosen:
            note(f, review, year, player, club, 'to', claims, chosen)
            return of(chosen, year)
        if year == season and ((gone and gone[1]) or retired(f, season, player, club)):
            return found('retired')
        between = back_from(f, season, player, club) if year == season and gone is None else []
        if between:
            return of(between[0], year)
    return found('unknown')


# ── All moves ────────────────────────────────────────────────────────────────

def _stats_row(f, season, player, club, fields):
    s = f.stats[(season, player, club)]
    return {'c': player, 'n': f.names[player], 'gp': int(s['gp']), 'mpg': round(float(s['mpg']), 1),
            'pts': round(float(s['pts']), 1), 'reb': round(float(s['reb']), 1), 'pir': round(float(s['pir']), 1),
            **fields, 'p': None, 'd': None}


def _add(data, club, kind, row):
    """File a row under its season: arrivals and players already there under the club, departures under the club or,
    when it is not in the season, under `left`."""
    if kind == 'left':
        data['left'].setdefault(club, []).append(row)
    else:
        data['clubs'][club][kind].append(row)


def _player_season(f, data, season, player, review):
    """One player's arrivals and departures of one season."""
    now, previous = f.clubs[season], f.clubs.get(season - 1, set())
    runs = f.played(season, player)
    held = f.held.get(player, {})
    with_before = set(held) | f.registrations.get(player, set())
    away = bool(runs) and runs[0][0] in held and bool(back_from(f, season, player, runs[0][0]))

    def out(club, gp, gone, w, unsure=False):
        """`unsure` = only his absence from an unfilled roster says so: listed with a next club or retirement."""
        where = 'out' if club in now else 'left'
        fields = departure(f, season, player, club, gone, review)
        if fields['k'] == 'unknown' and (unsure or where == 'left' and season == f.current):
            return
        row = {'c': player, 'n': f.names[player], 'gp': int(gp), **fields, 'w': w}
        _add(data, club, where, row)
        data['log'].append((player, 'out', club, row))

    def join(club, index):
        kind, fields = arrival(f, season, player, club, index, review)
        row = _stats_row(f, season, player, club, fields)
        _add(data, club, kind, row)
        if kind == 'in':
            data['log'].append((player, 'in', club, row))
        elif fields['k'] != 'unknown':
            data['stayed'].add((player, club))

    for club, (_, gp) in held.items():          # summer departures
        if club not in now and club not in previous:
            continue
        if runs:
            gone, unsure = runs[0][0] != club or away, False
        else:
            gone, unsure = not f.registered(season, player, club), f.unfilled(season, club)
        if gone:
            out(club, gp, None, None, unsure)

    for i, (club, _, last_game) in enumerate(runs):
        if i or club not in with_before or away:
            join(club, i)
        elif club not in previous:              # the club is back in the EuroLeague, he was there all along
            row = _stats_row(f, season, player, club, {'k': 'out', 'f': club, 'fn': None, 'via': None, 'w': None})
            _add(data, club, 'there', row)
            data['stayed'].add((player, club))
        else:
            data['stayed'].add((player, club))
        if i + 1 < len(runs):
            to, debut = runs[i + 1][0], runs[i + 1][1]
            via = clubs_between(f, season, player, club, to, last_game, debut)[0]
            row = {'c': player, 'n': f.names[player], 'gp': int(f.stats[(season, player, club)]['gp']),
                   'k': 'el', 't': to, 'tn': None, 'ts': None, 'via': via, 'w': 'during'}
            _add(data, club, 'out', row)
            data['log'].append((player, 'out', club, row))

    # leaving during the season, as a source dates it
    if runs:
        with_now = {runs[-1][0]: (f.stats[(season, player, runs[-1][0])]['gp'], runs[-1][2])}
    else:
        with_now = {c: (gp, None) for c, (_, gp) in held.items() if c in now and f.registered(season, player, c)}
    for club, (gp, last_game) in with_now.items():
        gone = leaving(f, season, player, club, last_game)
        if gone[2] is not None and (last_game or club in held):
            out(club, gp, gone, 'during')


def roster_names(sources):
    """{folded name: code} of the clubs the table does not list, as their own EuroLeague roster rows name them."""
    out = {}
    for season in sorted(sources['rosters'], key=int):
        for rows in sources['rosters'][season].get('E', {}).values():
            for code, name, *_ in rows:
                if code not in tc.EUROLEAGUE and tc.fold(name):
                    out[tc.fold(name)] = code
    return out


def moves(pg, sources, current, review=None):
    """{season: {'clubs': {code: {'in', 'out', 'there'}}, 'left': {code: [out]}, 'stayed': {(player, club)}, 'new':
    {clubs that were not in the season before},
    'log': [(player, 'in' | 'out', club, row)]}} from FIRST on. An arrival or `there` row is {c, n, gp, mpg, pts, reb,
    pir, k, f, fn, via, w, p, d}, a departure {c, n, gp, k, t, tn, ts, via, w}. Players without a name (never played a EuroLeague game)
    are not listed. `review` = a list to collect the disagreements between sources in. A club the table of names does
    not list is also known by the name its own roster rows carry."""
    with tc.also(roster_names(sources)):
        return _moves(pg, sources, current, review)


def _moves(pg, sources, current, review):
    f = Facts(pg, sources, current)
    out = {}
    for season in range(min(f.stints, default=FIRST), current + 1):
        players = set(f.stints.get(season, {})) | set(f.held) | set(f.E.get(season, {})) | set(f.U.get(season, {}))
        players = sorted(p for p in players if p in f.names)
        if season >= FIRST and season in f.clubs:
            data = {'clubs': {c: {'in': [], 'out': [], 'there': []} for c in sorted(f.clubs[season])}, 'left': {},
                    'stayed': set(), 'log': [], 'new': f.clubs[season] - f.clubs.get(season - 1, set())}
            for player in players:
                _player_season(f, data, season, player, review)
            out[season] = data
        held = {p: hold(f, season, p, f.held.get(p, {})) for p in players}
        f.registrations = {p: also_registered(f, season, p) for p in players}
        f.held = {p: h for p, h in held.items() if h}
    agree_later(f, out)
    return out


def agree_later(f, data):
    """A departure whose next club is taken from a later season's box scores (`ts`): when the arrival there says he
    came from another club, one he was not at before the club he left, that club is where he went first."""
    for season, d in data.items():
        for player, side, club, row in d['log']:
            if side != 'out' or not row['ts'] or fix_claim(season, player, 'to'):
                continue
            new = next((r for p, s, c, r in data.get(row['ts'], {}).get('log', ())
                        if (p, s, c) == (player, 'in', row['t'])), None)
            if not new or new['k'] in ('own', 'unknown') or new['f'] == club:
                continue
            came = Claim('arrival', CLOSER, False, new['f'], new['fn'] or tc.team_name(new['f']), '')
            if not known_before(f, row['ts'], player, club, came):
                row.update(k=new['k'], t=new['f'], tn=new['fn'], via=None)


def players(data):
    """{player: [[season, 'in' | 'out', club, k, other club's code, other club's name, w, via, ts]]}, oldest first;
    `via` = [code, name] of a club in between, or None; `ts` = as on a departure row, None on arrivals."""
    out = {}
    for season in sorted(data):
        for player, side, club, row in sorted(data[season]['log'], key=lambda x: x[3]['w'] == 'during'):
            code, name = ('f', 'fn') if side == 'in' else ('t', 'tn')
            out.setdefault(player, []).append([season, side, club, row['k'], row[code], row[name], row['w'], row['via'], row.get('ts')])
    return out


# ── How it turned out ────────────────────────────────────────────────────────

def compare(data, pg, born):
    """Fill `p` (projected PIR) and `d` (actual minus projected) of the summer arrivals who have a projection and
    projections.REGULAR_GAMES games at REGULAR_MINUTES for the club, and return what the results are made of: every such
    arrival and stayer of a season with one club, [{s, c, n, group, f, fn, t, p, a, miss}]."""
    pg = pg.sort_values(['season', 'date', 'gamecode'], kind='stable')
    table = pr.season_table(pg, {})
    hist = pr.history(table, pr.league_average(table), born, 'pir', int(table['season'].max()))
    projected = {(int(r.season), r.player): float(r.p) for r in hist.itertuples()}
    runs = _stints(pg)
    stats = pg.groupby(['season', 'player_id', 'team']).agg(
        gp=('gamecode', 'nunique'), mpg=('minutes', 'mean'), pir=('pir', 'mean')).to_dict('index')
    names = pg.groupby('player_id')['player_name'].last().to_dict()

    def comparison(season, player, club):
        s = stats[(season, player, club)]
        p = projected.get((season, player))
        if p is None or s['gp'] < pr.REGULAR_GAMES or s['mpg'] < pr.REGULAR_MINUTES:
            return None
        return p, float(s['pir'])

    records = []

    def record(season, player, club, group, found, f=None, fn=None):
        p, actual = found
        if len(runs[season][player]) == 1:
            records.append({'s': season, 'c': player, 'n': names[player], 'group': group, 'f': f, 'fn': fn, 't': club,
                            'p': p, 'a': actual, 'miss': actual - p})

    for season, d in data.items():
        for club, lists in d['clubs'].items():
            for row in lists['in']:
                found = comparison(season, row['c'], club) if row['w'] is None and row['k'] != 'own' else None
                if found:
                    row['p'], row['d'] = round(found[0], 1), round(found[1] - found[0], 1) + 0.0
                    record(season, row['c'], club, 'move' if row['k'] == 'el' else 'back', found, row['f'], row['fn'])
        for player, club in sorted(d['stayed']):
            found = comparison(season, player, club)
            if found:
                record(season, player, club, 'stay', found)
    return records


def _group(misses):
    """How a group did against its projections; `low` and `high` = the 95% interval of the mean."""
    n = len(misses)
    if not n:
        return {'n': 0, 'mean': None, 'miss': None, 'low': None, 'high': None}
    mean = float(np.mean(misses))
    half = Z * float(np.std(misses, ddof=1)) / n ** 0.5 if n > 1 else None
    return {'n': n, 'mean': round(mean, 2) + 0.0, 'miss': round(float(np.mean(np.abs(misses))), 2),
            'low': None if half is None else round(mean - half, 2) + 0.0,
            'high': None if half is None else round(mean + half, 2) + 0.0}


def results(records, open_season):
    """The payload of results.json from `compare`, finished seasons only."""
    done = [r for r in records if r['s'] != open_season]
    signed = [r for r in done if r['group'] != 'stay']

    def rows(ordered):
        return [{**{k: r[k] for k in ('s', 'c', 'n', 'f', 'fn', 't')}, 'p': round(r['p'], 1), 'a': round(r['a'], 1),
                 'd': round(r['miss'], 1) + 0.0} for r in ordered[:SURPRISES]]

    seasons = [r['s'] for r in done]
    return {'first': min(seasons, default=None), 'last': max(seasons, default=None),
            'groups': {g: _group([r['miss'] for r in done if r['group'] == g]) for g in ('move', 'stay', 'back')},
            'above': rows(sorted((r for r in signed if r['miss'] > 0), key=lambda r: (-r['miss'], r['s'], r['c']))),
            'below': rows(sorted((r for r in signed if r['miss'] < 0), key=lambda r: (r['miss'], r['s'], r['c'])))}
