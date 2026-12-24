import json
from datetime import date, timedelta

import pytest
import requests

import fetch_coaches as fc
import fetch_transfers as ft
from season_config import CURRENT_SEASON
from tests.test_fetch_coaches import Resp

S = CURRENT_SEASON


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(fc.time, 'sleep', lambda s: None)
    monkeypatch.setattr(ft.time, 'sleep', lambda s: None)


# ── bios ────────────────────────────────────────────────────────────────

def test_bio_season_and_month_dates():
    text = ('Moved to France for the 2009-10 season, signed by CBM Gravelines-Dunkerque.'
            "In December'11 moved to Georgia, signed by BC Armia Tbilisi.")
    assert ft.parse_bio(text) == ([[2009, 0, 'CBM Gravelines-Dunkerque'], [2011, 12, 'BC Armia Tbilisi']], None)


@pytest.mark.parametrize('text, row', [
    ("In January '05 signed by X BC.", [2004, 1, 'X BC']),
    ('Signed for the remainder of the season by Benetton Basket Treviso.', None),
    ("In March'12, signed for the remainder of the season by Benetton Basket Treviso.",
     [2011, 3, 'Benetton Basket Treviso']),
    ('Signed for the remainder of the 2011-12 season by Benetton Basket Treviso.',
     [2011, 0, 'Benetton Basket Treviso']),
    ('Made his debut with Hyeres-Toulon during the 1991-92 season.', [1991, 0, 'Hyeres-Toulon']),
    ('Signed with Shanxi Loongs for the 2025-26 season.', [2025, 0, 'Shanxi Loongs']),
    ('Signed for the 2024-25 season by Chicago Bulls, also played with Windy City Bulls (G League).',
     [2024, 0, 'Chicago Bulls']),
    ('Signed for the 2024-25 season by Atlanta Hawks also played with College Park Skyhawks.',
     [2024, 0, 'Atlanta Hawks']),
    ('Signed for the 2009-10 season by BC Peristeri', [2009, 0, 'BC Peristeri']),
    ('Signed for the 2008-09 season by Spartak St. Petersburg.', [2008, 0, 'Spartak St. Petersburg']),
    ('Signed for the 2008-09 season by s.Oliver Wuerzburg.', [2008, 0, 's.Oliver Wuerzburg']),
    ('Signed for the 2014-15 season, by Indiana Pacers.', [2014, 0, 'Indiana Pacers']),
    ('Signed for the 2007-08 season to BC Khimki Moscow region.', [2007, 0, 'BC Khimki Moscow region']),
    ('Moved to Puerto Rico in May 2024, signed by Leones de Ponce. ', [2023, 5, 'Leones de Ponce']),
    ('Loaned for the 2000-01 season to Zaglebie Sosnowiec.', [2000, 0, 'Zaglebie Sosnowiec']),
    ('Back to WTK Anwil Wloclawek for the 2001-02 season.', [2001, 0, 'WTK Anwil Wloclawek']),
    ("In November'05 back to CSKA Moscow.", [2005, 11, 'CSKA Moscow']),
    ('Played with Centre Federal (France), during the 2010-11 and 2011-12 seasons.', [2010, 0, 'Centre Federal']),
    ('Moved to the United States, signed with the Detroit Pistons for the 2020-21 season and remained '
     'with the club through the 2023-24 season.', [2020, 0, 'Detroit Pistons']),
    ('Signed for the 2012-13 season by Real Madrid CF and loaned back to BC Zrinjski Mostar.',
     [2012, 0, 'BC Zrinjski Mostar']),
    ('Signed for the 2012-13 season by Toronto Raptors before the 2012-13 season.', [2012, 0, 'Toronto Raptors']),
    ('Signed for the 2024-25 season by Washington Wizards and Capital City Go-Go.',
     [2024, 0, 'Washington Wizards']),
    ('Signed for the 2014-15 season by Zorg and Zekerheid Leiden.', [2014, 0, 'Zorg and Zekerheid Leiden']),
    ('Returned to Mega Basket for the 2021-22 season and remained for two additional seasons.',
     [2021, 0, 'Mega Basket']),
    ('Moved to Panionios Athens for the 2025-26 season.', [2025, 0, 'Panionios Athens']),
    ('Moved to Ukraine for the 2012-13 season by Dnipro Dnipropetrovsk.', [2012, 0, 'Dnipro Dnipropetrovsk']),
    ('Signed for the 2016-17 season y TuS Urspringschule.', [2016, 0, 'TuS Urspringschule']),
    ("In November '07 signed Galatasaray Istanbul.", [2007, 11, 'Galatasaray Istanbul']),
    ("Traded on December'11 to Dallas Mavericks.", [2011, 12, 'Dallas Mavericks']),
    ('Made his debut during the 2008-09 season with Panionios BC Athens.', [2008, 0, 'Panionios BC Athens']),
    ('He came out of retirement and signed with Aris for the 2010-11 season.', [2010, 0, 'Aris']),
    ('Moved to Spain, joined Baskonia B for the 2024–25 season.', [2024, 0, 'Baskonia B']),
    ('Made his senior debut with Baskonia’s first team in February 2025.', [2024, 2, 'Baskonia']),
    ('Signed for the 2012-13 season by Virtus Bologna in Italy.', [2012, 0, 'Virtus Bologna']),
    ('Returned for the 2012-13 season to Spain with Manresa.', [2012, 0, 'Manresa']),
    ('SIgned for the 2020-21 season by UNICS Kazan.', [2020, 0, 'UNICS Kazan']),
    ("In March'97 signed byGolden State Warriors.", [1996, 3, 'Golden State Warriors']),
    ('Signed for Zalgiris Kaunas for the 2025-26 season.', [2025, 0, 'Zalgiris Kaunas']),
    ("In late March'12 signed again by Los Angeles D-Fenders.", [2011, 3, 'Los Angeles D-Fenders']),
    ('Played the 2000-01 season with Joventut Badalona.', [2000, 0, 'Joventut Badalona']),
    ('In July 2019, traded to with the Atlanta Hawks and remained with the club.', [2019, 7, 'Atlanta Hawks']),
    ('Made his debut with Valencia main team during the 2022-23 season.', [2022, 0, 'Valencia']),
    ('Made his debut with CSKA Moscow 2nd team during the 2011-12 season.', [2011, 0, 'CSKA Moscow 2nd team']),
    ('Signed by BC Partizan Belgrade junior team for the 2002-03 season.',
     [2002, 0, 'BC Partizan Belgrade junior team']),
    ('Moved to Brooklyn Nets for the 2016–17 season and played there through 2020–21.',
     [2016, 0, 'Brooklyn Nets']),
    ('In February, 2021 signed with the Los Angeles Lakers.', [2020, 2, 'Los Angeles Lakers']),
    ('Signed for the 2012-13 season by Crvena Zvezda Belgrade for.', [2012, 0, 'Crvena Zvezda Belgrade']),
    ('Signed for the 2012-13 season by CSKA Moscow starting with the youth team.', [2012, 0, 'CSKA Moscow']),
    ("In February'06 moved back to Israel, signedby Ramat Hasharon.", [2005, 2, 'Ramat Hasharon']),
    ('Moved to Turkey for the 2006-07 season, signed TED Ankara.', [2006, 0, 'TED Ankara']),
    ('Moved to the NBA for the 2023-24 season with the Oklahoma City Thunder.',
     [2023, 0, 'Oklahoma City Thunder']),
    ('Returned to Spain and San Pablo Burgos for the 2026-27 season.', [2026, 0, 'San Pablo Burgos']),
    ('Moved to Spain for the 2010-11 season, sgned By Cajasol Sevilla.', [2010, 0, 'Cajasol Sevilla']),
    ('In March 2021, returned to the United States and rejoined the San Antonio Spurs.',
     [2020, 3, 'San Antonio Spurs']),
    ('Moved to Greece for the 2004-05 season.', None),
    ("In January'12, signed by X BC for the remainder of the 2011-12 season.", [2011, 1, 'X BC']),
    ("In June'12 signed by X BC for the 2012-13 season.", [2012, 6, 'X BC']),
    ("In November'18 moved to Italy, signed by FIAT Turin for the remainder of the 2018-19 season.",
     [2018, 11, 'FIAT Turin']),
    ("In October'16, signed for the remainder of the 2015-16 season by Giessen 46ers.", [2015, 10, 'Giessen 46ers']),
    ("In January'12 signed by X BC for the 2012-13 season.", [2012, 0, 'X BC']),
    ("In November'12 signed by X BC for the 2011-12 season.", [2011, 0, 'X BC']),
    ('Made his debut with the main team during the 2010-11 season.', None),
    ('Made his debut with main team during the 2010-11 season.', None),
    ('Signed for the 2014-15 season by the espoirs team.', None),
    ('Made his senior debut with first team in February 2025.', None),
    ('Made his debut with the 2nd team during the 2010-11 season.', None),
])
def test_bio_sentences(text, row):
    assert ft.parse_bio(text) == ([row] if row else [], None)


def test_bio_splits_sentences_without_a_space_or_full_stop():
    text = ('Signed for the 2011-12 season by CSKA MoscowSigned for the 2013-14 season by Malaga CB.'
            'Moved to France for the 2014-15 season, signed by Olympiacos B.C.Moved to Italy for the 2015-16 '
            'season, signed by Olimpia Milan.\nSigned for the 2016-17 season by Canton Charge, NBDL.')
    assert [r[2] for r in ft.parse_bio(text)[0]] == ['CSKA Moscow', 'Malaga CB', 'Olympiacos B.C.',
                                                     'Olimpia Milan', 'Canton Charge']


def test_bio_splits_at_typed_over_full_stops():
    text = ("In December'09 signed by CSKA Moscow..moved to Spain."
            "Signed for the 2010-11 season by Levitec Huesca.in January’11 moved to Netherlands, signed by Zwolle."
            "Signed for the 2012-13 season by BC Nizhny Novgorod.<in December'12 back to Italy.")
    assert [r[2] for r in ft.parse_bio(text)[0]] == ['CSKA Moscow', 'Levitec Huesca', 'Zwolle',
                                                     'BC Nizhny Novgorod']


def test_bio_lines_that_are_not_a_stint():
    text = ('Played college basketball at Purdue (2007-12).Grew up with Efes Pilsen junior team.'
            "He's still playing there.Played there also the 2013-14 championship."
            'Played with both teams also during the 2009-10 championship.'
            'Selected by the Orlando Magic in the 2014 NBA Draft.'
            'Assigned to the Windy City Bulls (G League) during the 2024-25 season.')
    assert ft.parse_bio(text) == ([], None)


def test_bio_bad_season_drops_only_that_line():
    text = ('Signed for the 2081-19 season by A Club.Signed for the 201314 season by B Club.'
            'Signed for the 2019-20 season by C Club.')
    assert ft.parse_bio(text) == ([[2019, 0, 'C Club']], None)


def test_bio_rows_are_in_season_order():
    text = ('Signed for the 2019-20 season by B Club.Signed for the 2015-16 season by A Club.')
    assert [r[0] for r in ft.parse_bio(text)[0]] == [2015, 2019]


@pytest.mark.parametrize('text, season', [
    ('Retired from basketball after the 2020-21 season.', 2020),
    ('Played there till the 2022-23 championship.2023-Retired', 2022),
    ('Retired from playing in June 2019.', 2018),
    ('He retired from the national team in 2019.', None),
])
def test_bio_retirement(text, season):
    assert ft.parse_bio(text) == ([], season)


@pytest.mark.parametrize('text', ['', None, '   '])
def test_bio_empty(text):
    assert ft.parse_bio(text) == ([], None)


# ── Wikipedia ───────────────────────────────────────────────────────────

ARTICLE = '''This is a list of all personnel changes for the 2025 [[EuroLeague]] off-season.

==Retirements==
{|class="wikitable"
|-
! style="width:100px"|Date || Name || EuroLeague Team(s) and played (years) || Age || Ref.
|-
| align="center"| {{dts|June 22}}
| align="center"| {{bkicon|FRA}} {{sortname|Nando|de Colo}}
|
* {{bkaicon|TUR}} [[Fenerbahçe S.K. (basketball)|Fenerbahçe]] <small>(2019–2022, 2025)</small>
* {{bkaicon|FRA}} [[ASVEL Basket|ASVEL]] <small>(2022–2024)</small>
| align=center|38
| <ref>{{cite web|title=Retires|url=x}}</ref>
|}

==Player movements==
===Between two EuroLeague teams===
{| class="wikitable sortable"
|-
! width=100 | Date
! width=190 | Player
! style="width:200px;"|  From
! style="width:200px;"|  To
! Ref.
|-
! colspan="5"|Off-season
|-
|rowspan=2| {{center|{{dts|June 25}}}} || {{flagicon|ARG}} {{bkaicon|ITA}} [[Luca Vildoza]]^ || {{bkaicon|GRE}} [[Olympiacos B.C.|Olympiacos]] || {{bkaicon|ITA}} [[Virtus Bologna]] || <ref name="a" />
|-
| style=" background:#cfc;"| {{bkicon|USA}} [[Mike Scott (basketball, born 1988)|Mike Scott]] || [[BC Žalgiris|Žalgiris]] || [[KK Partizan|Partizan]] || <ref>{{cite web|a=b}}</ref>
|-
! colspan="5"|In-season
|-
| {{center|{{dts|April 2}}}} || Plain Name || [[A Club]] || [[B|C Club]] ||
|}
===To a EuroLeague team===
{| class="wikitable"
|-
| <sup>*</sup>
| Denotes rookie players
|}
{| class="wikitable sortable"
|-
! Date !! Player !! From !! To !! Ref.
|-
| {{center|{{dts|January 3}}}} || [[In Player]] || [[Paris Basketball|Paris]] || [[Panathinaikos B.C.|Panathinaikos]] ||
|}
===Contract extensions===
{| class="wikitable"
|-
! Date !! Player !! From !! To
|-
| {{dts|June 1}} || [[Stays]] || [[X]] || [[X]]
|}
===Leaving a EuroLeague team===
{| class="wikitable"
|-
! Date !! Player !! From !! To !! Ref.
|-
|align=center|August 7|| [[Out Player]] || [[Anadolu Efes S.K.|Anadolu Efes]] || || <ref>x</ref>
|}
==References==
'''


def row(day, player, frm, to, kind):
    return {'date': day, 'player': player, 'from': frm, 'to': to, 'kind': kind}


def test_wiki_rows():
    assert ft.parse_wiki(ARTICLE) == [
        row('2025-06-22', 'Nando de Colo', 'Fenerbahçe', '', 'retired'),
        row('2025-06-25', 'Luca Vildoza', 'Olympiacos', 'Virtus Bologna', 'el'),
        row('2025-06-25', 'Mike Scott', 'Žalgiris', 'Partizan', 'el'),
        row('2026-04-02', 'Plain Name', 'A Club', 'C Club', 'el'),
        row('2026-01-03', 'In Player', 'Paris', 'Panathinaikos', 'in'),
        row('2025-08-07', 'Out Player', 'Anadolu Efes', '', 'out'),
    ]


def test_wiki_without_a_year_or_text():
    assert ft.parse_wiki('') == [] and ft.parse_wiki(None) == []


# ── fetching ────────────────────────────────────────────────────────────

def member(code, club='AAA', start='2026-07-01T00:00:00', last='OLD CLUB', kind='J'):
    return {'person': {'code': code, 'name': 'X'}, 'type': kind, 'startDate': start, 'endDate': None,
            'lastTeam': last, 'club': {'code': club, 'name': f'{club} Club'}}


def wiki_payload(season=S, text=ARTICLE):
    title = f'List of {season}–{(season + 1) % 100:02d} EuroLeague transactions'
    return {'query': {'pages': [{'title': title, 'revisions': [{'slots': {'main': {'content': text}}}]}]}}


class Web:
    """A fake session: routes by address; a value may be a payload, a Resp or a function."""
    def __init__(self, roster=None, bio=None, wiki=None):
        self.roster = {'data': [member('001')]} if roster is None else roster
        self.bio = {'bio': 'Signed for the 2019-20 season by C Club.'} if bio is None else bio
        self.wiki = wiki_payload() if wiki is None else wiki
        self.urls = []

    def get(self, url, params=None, **kw):
        self.urls.append(url)
        value = self.wiki if 'wikipedia' in url else self.bio if url.endswith('/bio') else self.roster
        if callable(value):
            value = value(url)
        return value if isinstance(value, Resp) else Resp(value)

    def bios(self):
        return [u.split('/')[-2] for u in self.urls if u.endswith('/bio')]


def box_scores(cache, codes):
    (cache / f'player_games_{S}.csv').write_text(
        'player_id,player_name\n' + ''.join(f'{c},X\n' for c in codes), encoding='utf-8')


@pytest.fixture
def cache(tmp_path):
    box_scores(tmp_path, ['001'])
    return tmp_path


def read(cache, name):
    return json.loads((cache / 'transfers' / name).read_text(encoding='utf-8'))


def test_main_writes_the_three_files(cache):
    web = Web()
    assert ft.main([], str(cache), web) == 0
    assert read(cache, f'rosters_{S}.json') == {
        'E': {'001': [['AAA', 'AAA Club', '2026-07-01', '', 'OLD CLUB']]},
        'U': {'001': [['AAA', 'AAA Club', '2026-07-01', '', 'OLD CLUB']]}}
    assert read(cache, 'bios.json') == {
        '001': {'at': date.today().isoformat(), 'rows': [[2019, 0, 'C Club']], 'retired': None}}
    wiki = read(cache, f'wiki_{S}.json')
    assert wiki['url'].startswith('https://en.wikipedia.org/wiki/List_of_') and len(wiki['rows']) == 6
    loaded = ft.load(str(cache))
    assert set(loaded['rosters']) == {S} and set(loaded['wiki']) == {S} and '001' in loaded['bios']


def test_default_run_touches_only_the_current_season(cache):
    web = Web()
    ft.main([], str(cache), web)
    rosters = [u for u in web.urls if u.endswith('/people')]
    assert [u.split('/seasons/')[1] for u in rosters] == [f'E{S}/people', f'U{S}/people']
    assert sum('wikipedia' in u for u in web.urls) == 1


def test_all_asks_for_every_season_and_only_the_missing_bios(cache):
    box_scores(cache, ['001', '002'])
    (cache / 'transfers').mkdir()
    (cache / 'transfers' / 'bios.json').write_text(
        json.dumps({'001': {'at': '2000-01-01', 'rows': [], 'retired': None}}), encoding='utf-8')
    web = Web()
    ft.main(['--all'], str(cache), web)
    assert sum(u.endswith('/people') for u in web.urls) == 2 * (S - 2007 + 1)
    assert web.bios() == ['002']


def test_only_players_are_kept(cache):
    web = Web(roster={'data': [member('001'), member('999', kind='E')]})
    ft.main([], str(cache), web)
    assert set(read(cache, f'rosters_{S}.json')['E']) == {'001'}


@pytest.mark.parametrize('broken', [
    {'roster': Resp(None, 500)}, {'roster': {'data': []}}, {'roster': {'data': [member('1')] * 2000}},
    {'wiki': Resp(None, 500)}, {'wiki': {'query': {'pages': [{'title': 'List of x', 'missing': True}]}}},
    {'wiki': wiki_payload(text='vandalised')},
    {'bio': Resp(None, 500)}, {'bio': Resp(None, 403)},
    {'roster': {'data': [member('001', kind='E')]}}, {'roster': {'data': [member(None)]}},
    {'roster': {'data': [member('001', club=None)]}},
])
def test_a_failed_request_keeps_the_old_file(cache, broken):
    ft.main([], str(cache), Web())
    stale = {'001': {'at': '2000-01-01', 'rows': [[2001, 0, 'Old']], 'retired': None}}
    (cache / 'transfers' / 'bios.json').write_text(json.dumps(stale), encoding='utf-8')
    before = {p.name: p.read_bytes() for p in (cache / 'transfers').iterdir()}
    assert ft.main([], str(cache), Web(**{'bio': Resp(None, 500), **broken})) == 0
    assert {p.name: p.read_bytes() for p in (cache / 'transfers').iterdir()} == before


def test_a_refusing_host_is_left_alone(cache):
    box_scores(cache, [f'{i:03d}' for i in range(20)])
    web = Web(bio=Resp(None, 403), roster=Resp(None, 403))
    assert ft.main([], str(cache), web) == 0
    assert len([u for u in web.urls if 'wikipedia' not in u]) == 1


def test_a_browser_check_counts_as_a_refusal(cache):
    web = Web(roster=Resp('<html>', 200, {'Content-Type': 'text/html; charset=utf-8'}))
    assert ft.main([], str(cache), web) == 0
    assert len([u for u in web.urls if 'wikipedia' not in u]) == 1


def test_a_player_without_a_bio_is_not_asked_again_at_once(cache):
    web = Web(bio=Resp(None, 404))
    ft.main([], str(cache), web)
    assert read(cache, 'bios.json')['001']['rows'] == [] and web.bios() == ['001']


def test_a_spent_budget_stops_cleanly(cache):
    web = Web(roster=Resp(None, 429, {'Retry-After': '600'}))
    assert ft.main([], str(cache), web) == 0
    assert len(web.urls) == 1
    assert not (cache / 'transfers' / f'rosters_{S}.json').exists()


def test_bio_limit_new_players_first_then_the_oldest(cache):
    codes = [f'{i:03d}' for i in range(100)]
    box_scores(cache, codes)
    day = lambda n: (date.today() - timedelta(days=n)).isoformat()
    old = {c: {'at': day(100), 'rows': [], 'retired': None} for c in codes[:50]}
    old['000']['at'] = day(200)
    old['001']['at'] = day(14)       # not over 14 days
    (cache / 'transfers').mkdir()
    (cache / 'transfers' / 'bios.json').write_text(json.dumps(old), encoding='utf-8')
    web = Web()
    ft.main([], str(cache), web)
    asked = web.bios()
    assert ft.BIO_LIMIT == 60 and len(asked) == 60
    assert set(asked[:50]) == set(codes[50:]) and asked[50] == '000' and '001' not in asked


def test_an_unchanged_file_is_not_rewritten(cache):
    ft.main([], str(cache), Web())
    stamps = {p.name: p.stat().st_mtime_ns for p in (cache / 'transfers').iterdir()}
    ft.main([], str(cache), Web())
    assert {p.name: p.stat().st_mtime_ns for p in (cache / 'transfers').iterdir()} == stamps


def test_a_network_error_never_raises(cache):
    class Down:
        def get(self, *a, **k):
            raise requests.ConnectionError('down')
    assert ft.main([], str(cache), Down()) == 0


def test_requests_name_a_generic_client(cache):
    seen = []

    class Named(Web):
        def get(self, url, params=None, headers=None, **kw):
            seen.append(headers['User-Agent'])
            return super().get(url, params)
    ft.main([], str(cache), Named())
    assert seen and set(seen) == {'stats-client/1.0'}


def test_bios_are_stored_one_player_a_line(cache):
    box_scores(cache, ['002', '001', '003'])
    ft.main([], str(cache), Web())
    path = cache / 'transfers' / 'bios.json'
    lines = path.read_text(encoding='utf-8').splitlines()
    assert lines[0] == '{' and lines[-1] == '}'
    assert [line.split(':')[0] for line in lines[1:-1]] == ['"001"', '"002"', '"003"']
    bios = read(cache, 'bios.json')
    bios['002']['at'] = '2000-01-01'
    path.write_text(json.dumps(bios), encoding='utf-8')
    ft.main([], str(cache), Web(bio={'bio': 'Signed for the 2020-21 season by D Club.'}))
    after = path.read_text(encoding='utf-8').splitlines()
    assert len(after) == len(lines)
    assert [i for i, (a, b) in enumerate(zip(lines, after)) if a != b] == [2]

HTML = {'Content-Type': 'text/html; charset=utf-8'}


def test_an_html_404_is_one_player_without_a_bio(cache):
    box_scores(cache, ['001', '002'])
    web = Web(bio=lambda url: Resp('<html>', 404, HTML) if '/001/' in url else {'bio': ''})
    assert ft.main([], str(cache), web) == 0
    assert web.bios() == ['001', '002']
    assert set(read(cache, 'bios.json')) == {'001', '002'}


def test_an_html_502_is_retried_and_does_not_drop_the_host(cache):
    web = Web(roster=Resp('<html>', 502, HTML))
    assert ft.main([], str(cache), web) == 0
    assert sum(u.endswith('/people') for u in web.urls) == fc.TRIES       # the first list, then the file is kept
    assert web.bios() == ['001']


def test_a_killed_write_keeps_the_old_file(cache, monkeypatch):
    ft.main([], str(cache), Web())
    before = {p.name: p.read_bytes() for p in (cache / 'transfers').iterdir()}

    def killed(*a):
        raise OSError('killed')
    monkeypatch.setattr(ft.os, 'replace', killed)
    assert ft.main([], str(cache), Web(roster={'data': [member('002')]})) == 0
    assert {p.name: p.read_bytes() for p in (cache / 'transfers').iterdir()} == before


def test_a_malformed_roster_row_is_skipped(cache):
    bad = ['nonsense', {'type': 'J', 'person': 'x'}, {**member('003'), 'lastTeam': 7}, member(5)]
    ft.main([], str(cache), Web(roster={'data': [*bad, member('001')]}))
    assert set(read(cache, f'rosters_{S}.json')['E']) == {'001'}


def test_a_malformed_article_row_is_skipped(monkeypatch):
    real = ft._date

    def date_of(value, *a):
        if 'April 2' in value:
            raise ValueError('bad row')
        return real(value, *a)
    monkeypatch.setattr(ft, '_date', date_of)
    assert [r['player'] for r in ft.parse_wiki(ARTICLE)] == [
        'Nando de Colo', 'Luca Vildoza', 'Mike Scott', 'In Player', 'Out Player']


# ── the nightly run's order, budget and half answers ────────────────────

def test_bios_of_recent_players_come_before_older_ones(cache):
    codes = [f'{i:03d}' for i in range(100)]
    box_scores(cache, [])
    (cache / f'player_games_{S - 9}.csv').write_text(
        'player_id,player_name\n' + ''.join(f'{c},X\n' for c in codes), encoding='utf-8')
    (cache / f'player_games_{S - 1}.csv').write_text('player_id,player_name\n090,X\n', encoding='utf-8')
    day = (date.today() - timedelta(days=100)).isoformat()
    (cache / 'transfers').mkdir()
    (cache / 'transfers' / 'bios.json').write_text(
        json.dumps({c: {'at': day, 'rows': [], 'retired': None} for c in codes if c != '095'}), encoding='utf-8')
    web = Web(roster={'data': [member('091')]})
    ft.main([], str(cache), web)
    asked = web.bios()
    assert len(asked) == ft.BIO_LIMIT
    assert asked[:4] == ['095', '090', '091', '000']     # new, then this or last season's, then by age


def test_the_nightly_run_waits_90_seconds_at_most(cache, monkeypatch):
    waited = []
    monkeypatch.setattr(ft.fetch_coaches.time, 'sleep', waited.append)
    web = Web(roster=Resp(None, 429, {'Retry-After': '95'}))
    assert ft.main([], str(cache), web) == 0
    assert ft.RATE_WAIT == 90 and len(web.urls) == 1 and not waited


def half(empty='U'):
    return lambda url: {'data': [] if f'/{empty}{S}/' in url else [member('001')]}


def test_an_empty_eurocup_list_still_stores_a_first_euroleague_roster(cache):
    ft.main([], str(cache), Web(roster=half()))
    stored = read(cache, f'rosters_{S}.json')
    assert set(stored['E']) == {'001'} and stored['U'] == {}


def test_a_failed_eurocup_request_or_an_empty_euroleague_list_stores_no_first_roster(cache):
    ft.main([], str(cache), Web(roster=lambda url: Resp(None, 500) if f'/U{S}/' in url else {'data': [member('001')]}))
    ft.main([], str(cache), Web(roster=half('E')))
    assert not (cache / 'transfers' / f'rosters_{S}.json').exists()


def test_an_empty_part_never_replaces_a_stored_one(cache):
    ft.main([], str(cache), Web())
    ft.main([], str(cache), Web(roster=lambda url: {'data': [] if f'/U{S}/' in url else [member('002')]}))
    stored = read(cache, f'rosters_{S}.json')
    assert set(stored['E']) == {'002'} and set(stored['U']) == {'001'}
