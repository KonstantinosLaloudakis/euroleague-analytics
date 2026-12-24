"""The rules of the Transfers page on small hand-made leagues."""
from datetime import date, timedelta

import pandas as pd
import pytest

import projections as pr
import transfers as tr

OLY, PAN, ZAL = 'OLY', 'PAN', 'ZAL'


class League:
    """Games, rosters, bios and Wikipedia rows. A season is ten games a week apart from 1 October."""

    def __init__(self, current=2030):
        self.rows, self.rosters, self.bios, self.wiki, self.fixtures = [], {}, {}, {}, {}
        self.current = current
        self.names = {}

    def play(self, season, club, *players, games=range(10), pir=10, minutes=20):
        for i in games:
            day = (date(season, 10, 1) + timedelta(weeks=i)).isoformat()
            for p in (*players, f'{club}-fill'):
                self.rows.append({'season': season, 'gamecode': i * 1000 + sum(map(ord, club)), 'date': day,
                                  'team': club, 'player_id': p, 'player_name': self.names.get(p, f'{p}, X'),
                                  'minutes': minutes, 'pts': pir, 'reb': 3, 'ast': 2, 'pir': pir})

    def reg(self, season, player, club, comp='E', start=None, end=None, last='', name=None):
        season_rosters = self.rosters.setdefault(season, {'E': {}, 'U': {}})
        season_rosters[comp].setdefault(player, []).append(
            [club, name or tr.tc.EUROLEAGUE.get(club, (club,))[0], start or f'{season}-09-01',
             end or f'{season + 1}-06-30', last])

    def bio(self, player, *rows, retired=None):
        self.bios[player] = {'at': '2030-01-01', 'rows': [list(r) for r in rows], 'retired': retired}

    def row(self, season, player, frm, to, day=None, kind='el'):
        self.wiki.setdefault(season, {'url': 'u', 'rows': []})['rows'].append(
            {'date': day or f'{season}-07-01', 'player': player, 'from': frm, 'to': to, 'kind': kind})

    def pg(self):
        return pd.DataFrame(self.rows).drop_duplicates(['season', 'gamecode', 'team', 'player_id'])

    def sources(self):
        return {'rosters': self.rosters, 'bios': self.bios, 'wiki': self.wiki, 'fixtures': self.fixtures}

    def moves(self, **kwargs):
        return tr.moves(self.pg(), self.sources(), self.current, **kwargs)


def league(*clubs, seasons=(2009, 2010), **kwargs):
    """A league where every club plays each of the seasons."""
    lg = League(**kwargs)
    for s in seasons:
        for c in clubs:
            lg.play(s, c)
    return lg


def side(data, season, club, key):
    return data[season]['clubs'].get(club, {}).get(key, [])


def one(data, season, club, key, player):
    found = [r for r in side(data, season, club, key) if r['c'] == player]
    assert len(found) == 1, f'{player} {key} {club} {season}: {found}'
    return found[0]


def nobody(data, season, club, key, player):
    assert not [r for r in side(data, season, club, key) if r['c'] == player]


# ── Moves between EuroLeague clubs ───────────────────────────────────────────

def test_a_move_between_two_clubs_is_one_departure_and_one_arrival():
    lg = league(OLY, PAN)
    lg.play(2009, OLY, 'p')
    lg.play(2010, PAN, 'p')
    data = lg.moves()
    out = one(data, 2010, OLY, 'out', 'p')
    assert (out['k'], out['t'], out['tn'], out['ts'], out['w'], out['gp']) == ('el', PAN, None, None, None, 10)
    new = one(data, 2010, PAN, 'in', 'p')
    assert (new['k'], new['f'], new['fn'], new['via'], new['w']) == ('el', OLY, None, None, None)
    assert (new['gp'], new['mpg'], new['pts'], new['reb'], new['pir'], new['n']) == (10, 20, 10, 3, 10, 'p, X')
    nobody(data, 2010, PAN, 'out', 'p')


def test_two_clubs_in_one_season():
    lg = league(OLY, PAN, ZAL)
    lg.play(2009, ZAL, 'p')
    lg.play(2010, OLY, 'p', games=range(4))
    lg.play(2010, PAN, 'p', games=range(5, 10))
    data = lg.moves()
    assert one(data, 2010, OLY, 'in', 'p')['w'] is None
    out = one(data, 2010, OLY, 'out', 'p')
    assert (out['t'], out['w'], out['gp']) == (PAN, 'during', 4)
    new = one(data, 2010, PAN, 'in', 'p')
    assert (new['f'], new['w'], new['k'], new['gp']) == (OLY, 'during', 'el', 5)


def test_there_and_back_within_one_season():
    lg = league(OLY, PAN)
    lg.play(2009, OLY, 'p')
    lg.play(2010, OLY, 'p', games=range(3))
    lg.play(2010, PAN, 'p', games=range(3, 6))
    lg.play(2010, OLY, 'p', games=range(6, 10))
    data = lg.moves()
    assert (one(data, 2010, OLY, 'out', 'p')['t'], one(data, 2010, OLY, 'in', 'p')['f']) == (PAN, PAN)
    assert (one(data, 2010, PAN, 'in', 'p')['f'], one(data, 2010, PAN, 'out', 'p')['t']) == (OLY, OLY)


def test_from_a_to_b_and_back_again():
    lg = league(OLY, PAN, seasons=(2009, 2010, 2011))
    lg.play(2009, OLY, 'p')
    lg.play(2010, PAN, 'p')
    lg.play(2011, OLY, 'p')
    data = lg.moves()
    assert one(data, 2011, OLY, 'in', 'p')['f'] == PAN
    assert one(data, 2011, PAN, 'out', 'p')['t'] == OLY


def test_registered_without_playing_leaves_the_season_after():
    lg = league(OLY, PAN, seasons=(2009, 2010, 2011))
    lg.play(2009, OLY, 'p')
    lg.reg(2010, 'p', OLY)
    lg.play(2011, PAN, 'p')
    data = lg.moves()
    nobody(data, 2010, OLY, 'out', 'p')
    out = one(data, 2011, OLY, 'out', 'p')
    assert (out['t'], out['gp']) == (PAN, 10)
    assert one(data, 2011, PAN, 'in', 'p')['f'] == OLY


def test_a_stayer_is_in_no_list():
    lg = league(OLY)
    lg.play(2009, OLY, 'p')
    lg.play(2010, OLY, 'p')
    data = lg.moves()
    assert not side(data, 2010, OLY, 'in') and not side(data, 2010, OLY, 'out')
    assert ('p', OLY) in data[2010]['stayed']


# ── Clubs new to the EuroLeague, and clubs that left ─────────────────────────

def new_club():
    lg = league(OLY)
    lg.play(2010, PAN, 'p')
    return lg


def test_a_new_clubs_eurocup_player_is_already_there():
    lg = new_club()
    lg.reg(2009, 'p', PAN, comp='U')
    data = lg.moves()
    there = one(data, 2010, PAN, 'there', 'p')
    assert (there['k'], there['f'], there['w']) == ('out', PAN, None)
    nobody(data, 2010, PAN, 'in', 'p')
    assert ('p', PAN) in data[2010]['stayed']


def test_a_new_clubs_player_from_a_named_other_club_arrived():
    lg = new_club()
    lg.bio('p', (2009, 0, 'Omega City'))
    new = one(lg.moves(), 2010, PAN, 'in', 'p')
    assert (new['k'], new['f'], new['fn']) == ('out', None, 'Omega City')


def test_a_new_clubs_player_nothing_is_known_about():
    data = new_club().moves()
    assert one(data, 2010, PAN, 'there', 'p')['k'] == 'unknown'
    nobody(data, 2010, PAN, 'in', 'p')
    assert ('p', PAN) not in data[2010]['stayed']


def test_an_arrival_with_no_source_is_not_known():
    lg = league(OLY)
    lg.play(2010, OLY, 'p')
    new = one(lg.moves(), 2010, OLY, 'in', 'p')
    assert (new['k'], new['f'], new['fn']) == ('unknown', None, None)


def test_the_clubs_own_second_team():
    lg = league(ZAL)
    lg.play(2010, ZAL, 'p')
    lg.reg(2010, 'p', ZAL, last='ZALGIRIS-2 KAUNAS')
    new = one(lg.moves(), 2010, ZAL, 'in', 'p')
    assert (new['k'], new['f'], new['fn'], new['w']) == ('own', None, None, None)


def test_the_own_club_as_last_team_says_nothing_for_an_old_club():
    lg = league(OLY)
    lg.play(2010, OLY, 'p')
    lg.reg(2010, 'p', OLY, last='OLYMPIACOS PIRAEUS')
    assert one(lg.moves(), 2010, OLY, 'in', 'p')['k'] == 'unknown'


def test_a_club_that_dropped_out():
    lg = league(OLY, PAN, seasons=(2009,))
    lg.play(2009, PAN, 'gone', 'stays')
    lg.play(2010, OLY, 'gone')
    lg.reg(2010, 'stays', PAN, comp='U')
    data = lg.moves()
    assert [(r['c'], r['t']) for r in data[2010]['left'][PAN] if r['c'] != f'{PAN}-fill'] == [('gone', OLY)]
    assert PAN not in data[2010]['clubs']


# ── Which source wins ────────────────────────────────────────────────────────

def arrival(lg):
    lg.play(2010, OLY, 'p')
    return one(lg.moves(), 2010, OLY, 'in', 'p')


def test_two_of_three_sources_agree():
    lg = league(OLY)
    lg.reg(2009, 'p', 'XXX', comp='U', name='Omega City')
    lg.reg(2010, 'p', OLY, last='Sigma Town')
    lg.bio('p', (2009, 0, 'Sigma Town'))
    assert arrival(lg)['fn'] == 'Sigma Town'


def test_the_eurocup_club_beats_the_roster_feed():
    lg = league(OLY)
    lg.reg(2009, 'p', 'XXX', comp='U', name='Omega City')
    lg.reg(2010, 'p', OLY, last='Sigma Town')
    assert arrival(lg)['fn'] == 'Omega City'


def test_a_later_dated_club_beats_the_eurocup_club():
    lg = league(OLY)
    lg.reg(2009, 'p', 'XXX', comp='U', name='Omega City')
    lg.bio('p', (2009, 1, 'Sigma Town'))
    assert arrival(lg)['fn'] == 'Sigma Town'


def test_a_roster_row_names_its_club_by_the_name_not_the_league_code():
    lg = league(OLY)
    lg.reg(2009, 'p', 'DYR', comp='U', name='BC Triumph Lyubertsy')
    new = arrival(lg)
    assert (new['f'], new['fn']) == (None, 'Triumph Lyubertsy')


def test_a_wikipedia_row_is_matched_by_name():
    lg = league(OLY)
    lg.names['p'] = 'SHÖRT, T.J.'
    lg.row(2010, 'T. J. Short', 'Omega City', 'Olympiacos', kind='in')
    assert arrival(lg)['fn'] == 'Omega City'


def test_two_players_of_one_name_are_matched_by_the_club_or_not_at_all():
    lg = league(OLY, PAN)
    lg.names.update(p='SMITH, JOHN', q='SMITH, JOHN')
    lg.play(2009, PAN, 'q')
    lg.play(2010, PAN, 'q')
    lg.row(2010, 'John Smith', 'Omega City', 'Olympiacos', kind='in')
    assert arrival(lg)['fn'] == 'Omega City'        # q had nothing to do with Olympiacos or Omega City

    lg = league(OLY)
    lg.names.update(p='SMITH, JOHN', q='SMITH, JOHN')
    lg.play(2010, OLY, 'q')
    lg.row(2010, 'John Smith', 'Omega City', 'Olympiacos', kind='in')
    assert arrival(lg)['k'] == 'unknown'


def test_a_fix_beats_everything(monkeypatch):
    lg = league(OLY, PAN)
    lg.play(2009, PAN, 'p')
    monkeypatch.setitem(tr.FIXES, (2010, 'p', 'from'), ('Sigma Town', 'https://example.org'))
    monkeypatch.setitem(tr.FIXES, (2010, 'p', 'to'), ('retired', 'https://example.org'))
    new = arrival(lg)
    assert (new['k'], new['f'], new['fn']) == ('out', None, 'Sigma Town')
    assert one(lg.moves(), 2010, PAN, 'out', 'p')['k'] == 'retired'


def test_a_via_fix_names_a_club_between_two_euroleague_clubs_on_both_sides(monkeypatch):
    lg = league(OLY, PAN)
    lg.play(2009, OLY, 'p')
    lg.play(2010, PAN, 'p')
    monkeypatch.setitem(tr.FIXES, (2010, 'p', 'via'), ('Sigma Town', 'https://example.org'))
    data = lg.moves()
    new, old = one(data, 2010, PAN, 'in', 'p'), one(data, 2010, OLY, 'out', 'p')
    assert (new['k'], new['f'], new['via']) == ('el', OLY, [None, 'Sigma Town'])
    assert (old['k'], old['t'], old['via']) == ('el', PAN, [None, 'Sigma Town'])


def test_via_between_two_euroleague_clubs_only_when_the_club_is_in_between():
    def moved(*rows):
        lg = league(OLY, PAN)
        lg.play(2009, PAN, 'p')
        lg.bio('p', *rows)
        return arrival(lg)

    assert moved((2008, 0, 'Sigma Town'), (2010, 0, 'Olympiacos'))['via'] is None
    new = moved((2010, 8, 'Sigma Town'), (2010, 9, 'Olympiacos'))
    assert (new['k'], new['f'], new['via']) == ('el', PAN, [None, 'Sigma Town'])


def test_disagreements_are_listed():
    lg = league(OLY, seasons=(2016, 2017))
    lg.play(2017, OLY, 'p')
    lg.reg(2016, 'p', 'XXX', comp='U', name='Omega City')
    lg.reg(2017, 'p', OLY, last='Sigma Town')
    found = []
    lg.moves(review=found)
    assert found == [{'season': 2017, 'player': 'p', 'n': 'p, X', 'min': 20.0, 'c': OLY, 'side': 'from',
                      'said': {'eurocup': 'Omega City', 'feed': 'Sigma Town'}, 'chose': 'Omega City'}]


# ── Where a departed player went ─────────────────────────────────────────────

def left(lg, season=2010):
    return one(lg.moves(), season, OLY, 'out', 'p')


def test_the_next_club_from_a_later_season_says_so():
    lg = league(OLY, seasons=(2009, 2010, 2011, 2012))
    lg.play(2009, OLY, 'p')
    lg.bio('p', (2009, 0, 'Olympiacos'), (2011, 0, 'Sigma Town'))
    out = left(lg)
    assert (out['k'], out['tn'], out['ts']) == ('out', 'Sigma Town', 2011)


def test_the_next_club_in_the_euroleague_two_seasons_later():
    lg = league(OLY, PAN, seasons=(2009, 2010, 2011))
    lg.play(2009, OLY, 'p')
    lg.play(2011, PAN, 'p')
    out = left(lg)
    assert (out['k'], out['t'], out['ts']) == ('el', PAN, 2011)


def test_retired_and_not_known():
    lg = league(OLY)
    lg.play(2009, OLY, 'p')
    assert (left(lg)['k'], left(lg)['t'], left(lg)['tn'], left(lg)['ts']) == ('unknown', None, None, None)
    lg.bio('p', retired=2009)
    assert left(lg)['k'] == 'retired'


def test_a_club_he_came_back_to_is_not_where_he_went():
    lg = league(OLY, seasons=(2009, 2010, 2011))
    lg.play(2009, OLY, 'p')
    lg.play(2011, OLY, 'p')
    assert left(lg)['k'] == 'unknown'


# ── Timing ───────────────────────────────────────────────────────────────────

def late(start=None):
    lg = league(OLY)
    lg.play(2010, OLY, 'p', games=range(8, 10))
    if start:
        lg.reg(2010, 'p', OLY, start=start)
    return one(lg.moves(), 2010, OLY, 'in', 'p')


def test_an_undated_first_game_after_the_eighth_is_unclear():
    assert late()['w'] == 'unclear'


def test_a_dated_signing_during_the_season():
    assert late(start='2010-11-20')['w'] == 'during'


def test_a_dated_signing_who_played_within_a_month_has_no_mark():
    lg = league(OLY)
    lg.play(2010, OLY, 'p', games=range(3, 10))
    lg.reg(2010, 'p', OLY, start='2010-10-15')
    assert one(lg.moves(), 2010, OLY, 'in', 'p')['w'] is None


def test_leaving_during_the_season_needs_a_date_and_is_not_listed_again():
    lg = league(OLY, seasons=(2009, 2010, 2011))
    lg.play(2010, OLY, 'p', games=range(4))
    lg.bio('p', (2010, 11, 'Sigma Town'))
    data = lg.moves()
    out = one(data, 2010, OLY, 'out', 'p')
    assert (out['w'], out['k'], out['tn'], out['gp']) == ('during', 'out', 'Sigma Town', 4)
    nobody(data, 2011, OLY, 'out', 'p')


def test_a_date_before_his_last_game_is_not_a_departure():
    lg = league(OLY, seasons=(2009, 2010, 2011))
    lg.play(2010, OLY, 'p')
    lg.bio('p', (2010, 11, 'Sigma Town'))
    data = lg.moves()
    nobody(data, 2010, OLY, 'out', 'p')
    assert one(data, 2011, OLY, 'out', 'p')['w'] is None


def test_annulled_games_still_count_as_playing_for_the_club():
    lg = league(OLY, 'CSK', seasons=(2021, 2022))
    lg.play(2021, 'CSK', 'p')
    lg.play(2022, OLY, 'p')
    data = lg.moves()
    assert one(data, 2022, OLY, 'in', 'p')['f'] == 'CSK'


# ── The current season ───────────────────────────────────────────────────────

def current():
    lg = league(OLY, seasons=(2009,), current=2010)
    lg.play(2009, OLY, 'stays', 'gone')
    return lg


def register(lg, n=12):
    """`n` players on the current roster, 'stays' among them and 'gone' not."""
    for p in ('stays', f'{OLY}-fill', *(f'r{i}' for i in range(n - 2))):
        lg.reg(2010, p, OLY)


def gone_from(lg):
    data = lg.moves()
    return [r['c'] for r in side(data, 2010, OLY, 'out')] if 2010 in data else []


def test_current_departures_come_from_the_roster_not_the_games():
    lg = current()
    lg.play(2010, OLY, games=range(2))
    register(lg)
    assert gone_from(lg) == ['gone']


def test_no_departures_while_a_club_has_no_roster():
    lg = current()
    assert 2010 not in lg.moves()
    lg.play(2010, OLY, games=range(2))
    lg.reg(2010, f'{OLY}-fill', OLY)        # a roster hardly begun
    assert not gone_from(lg)


@pytest.mark.parametrize('n', [8, 10, 11])
@pytest.mark.parametrize('rounds', [0, 1])
def test_a_half_filled_roster_makes_no_departures(n, rounds):
    lg = current()
    lg.play(2010, OLY, games=range(rounds))
    register(lg, n)
    assert not gone_from(lg)


def test_a_full_roster_before_the_first_game_makes_no_departures():
    lg = current()
    register(lg, 15)
    assert not gone_from(lg)


def test_before_the_roster_counts_a_known_next_club_or_retirement_is_still_a_departure():
    lg = current()
    register(lg, 9)
    lg.bio('gone', (2009, 0, 'Olympiacos'), (2010, 0, 'Sigma Town'))
    assert gone_from(lg) == ['gone']

    lg = current()
    register(lg, 9)
    lg.bio('gone', (2009, 0, 'Olympiacos'), retired=2010)
    data = lg.moves()
    assert one(data, 2010, OLY, 'out', 'gone')['k'] == 'retired'


def test_without_a_schedule_a_club_with_no_roster_yet_has_not_left():
    lg = league(OLY, PAN, seasons=(2009,), current=2010)
    lg.play(2009, PAN, 'p')
    register(lg)                            # only OLY's roster is in
    data = lg.moves()
    assert PAN in data[2010]['clubs'] and PAN not in data[2010]['left']
    nobody(data, 2010, PAN, 'out', 'p')


# ── One move, not two ────────────────────────────────────────────────────────

def darden(*rows):
    """Played for PAN in 2009 and first for OLY in 2010; a source dates his leaving PAN in the spring of 2009."""
    lg = league(OLY, PAN, seasons=(2009, 2010, 2011))
    lg.play(2009, PAN, 'p', games=range(4))
    lg.play(2010, OLY, 'p')
    lg.bio('p', (2009, 0, 'Panathinaikos'), *rows)
    return lg


def test_a_dated_departure_to_the_club_he_first_plays_for_later_is_that_later_move():
    data = darden((2009, 11, 'Olympiacos')).moves()
    nobody(data, 2009, PAN, 'out', 'p')
    out = one(data, 2010, PAN, 'out', 'p')
    assert (out['k'], out['t'], out['w']) == ('el', OLY, None)
    new = one(data, 2010, OLY, 'in', 'p')
    assert (new['k'], new['f'], new['w'], new['via']) == ('el', PAN, None, None)


def test_a_dated_departure_with_another_club_between_stays_two_moves():
    lg = darden((2009, 11, 'Olympiacos'))
    lg.reg(2009, 'p', 'XXX', comp='U', start='2009-12-01', name='Omega City')
    assert one(lg.moves(), 2009, PAN, 'out', 'p')['w'] == 'during'

    data = darden((2009, 11, 'Sigma Town'), (2010, 0, 'Olympiacos')).moves()
    assert one(data, 2009, PAN, 'out', 'p')['tn'] == 'Sigma Town'


def test_a_dated_departure_counts_when_the_club_took_him_off_its_roster_then():
    lg = darden((2009, 11, 'Olympiacos'))
    lg.reg(2009, 'p', PAN, end='2009-11-20')
    data = lg.moves()
    out = one(data, 2009, PAN, 'out', 'p')
    assert (out['t'], out['w']) == (OLY, 'during')
    nobody(data, 2010, PAN, 'out', 'p')
    assert one(data, 2010, OLY, 'in', 'p')['f'] == PAN


# ── Away at the start of a season and back during it ─────────────────────────

def boomerang(start='2010-11-20', games=range(8, 10)):
    """Played 2009 for PAN and again late in 2010."""
    lg = league(OLY, PAN)
    lg.play(2009, PAN, 'p')
    lg.play(2010, PAN, 'p', games=games)
    lg.reg(2010, 'p', PAN, start=start)
    return lg


def test_away_at_the_start_and_back_during_the_season_is_a_departure_and_an_arrival():
    lg = boomerang()
    lg.bio('p', (2009, 0, 'Panathinaikos'), (2010, 0, 'Sigma Town'), (2010, 1, 'Omega City'), (2010, 11, 'Panathinaikos'))
    data = lg.moves()
    out = one(data, 2010, PAN, 'out', 'p')
    assert (out['k'], out['tn'], out['w'], out['gp']) == ('out', 'Sigma Town', None, 10)
    new = one(data, 2010, PAN, 'in', 'p')
    assert (new['k'], new['fn'], new['w'], new['gp']) == ('out', 'Omega City', 'during', 2)


def test_wikipedia_alone_can_date_the_return_and_names_the_club_on_both_sides():
    lg = boomerang()
    lg.names['p'] = 'SMITH, JOHN'
    lg.play(2009, PAN, 'p')
    lg.play(2010, PAN, 'p', games=range(8, 10))
    lg.rows = [r for r in lg.rows if r['player_name'] != 'p, X']
    lg.row(2010, 'John Smith', 'Sigma Town', 'Panathinaikos', day='2010-11-18', kind='in')
    data = lg.moves()
    assert one(data, 2010, PAN, 'out', 'p')['tn'] == 'Sigma Town'
    assert one(data, 2010, PAN, 'in', 'p')['fn'] == 'Sigma Town'


@pytest.mark.parametrize('rows, games', [
    ([], range(8, 10)),                                                                    # no club named: an injury, say
    ([(2009, 0, 'Panathinaikos'), (2010, 0, 'Panathinaikos'), (2010, 11, 'Sigma Town')], range(8, 10)),   # left after it
    ([(2009, 0, 'Panathinaikos'), (2010, 0, 'Sigma Town'), (2010, 0, 'Panathinaikos')], range(10)),       # there from the start
])
def test_a_late_first_game_alone_is_no_return(rows, games):
    lg = boomerang(start='2010-09-01', games=games)
    if rows:
        lg.bio('p', *rows)
    data = lg.moves()
    nobody(data, 2010, PAN, 'in', 'p')
    assert not [r for r in side(data, 2010, PAN, 'out') if r['c'] == 'p' and r['w'] is None]


# ── How it turned out ────────────────────────────────────────────────────────

def history_league():
    """OLY, PAN and ZAL from 2009 to 2014; twelve regulars who stay, so a fit exists."""
    lg = league(OLY, PAN, ZAL, seasons=range(2009, 2015))
    for s in range(2009, 2015):
        for i in range(12):
            lg.play(s, OLY, f's{i}', pir=4 + i + (s + i) % 3)
    for s in range(2009, 2012):
        lg.play(s, PAN, 'mover', pir=12)
    lg.play(2012, OLY, 'mover', pir=7)
    lg.play(2013, OLY, 'mover', pir=8, games=range(5))
    lg.play(2013, PAN, 'mover', pir=8, games=range(5, 10))
    return lg


def compared(lg):
    data = lg.moves()
    return data, tr.compare(data, lg.pg(), {})


def test_the_projection_is_that_of_the_projections_page():
    lg = history_league()
    data, records = compared(lg)
    table = pr.season_table(lg.pg().sort_values(['season', 'date', 'gamecode'], kind='stable'), {})
    hist = pr.history(table, pr.league_average(table), {}, 'pir', 2014)
    r = hist[(hist['season'] == 2012) & (hist['player'] == 'mover')].iloc[0]
    row = one(data, 2012, OLY, 'in', 'mover')
    assert (row['p'], row['d']) == (round(r['p'], 1), round(7 - r['p'], 1))
    (rec,) = [x for x in records if x['c'] == 'mover']
    assert (rec['group'], rec['s'], rec['t'], rec['f'], rec['a']) == ('move', 2012, OLY, PAN, 7)
    assert rec['miss'] == 7 - r['p']
    assert {x['group'] for x in records} == {'move', 'stay'}


def test_no_comparison_in_a_two_club_season():
    data, records = compared(history_league())
    assert one(data, 2013, PAN, 'in', 'mover')['p'] is None
    assert not [x for x in records if x['c'] == 'mover' and x['s'] == 2013]


def test_results_leave_out_the_open_season():
    _, records = compared(history_league())
    full, short = tr.results(records, None), tr.results(records, 2014)
    assert (full['first'], full['last']) == (2012, 2014) and short['last'] == 2013
    stay = full['groups']['stay']
    mean = sum(x['miss'] for x in records if x['group'] == 'stay') / stay['n']
    assert stay['mean'] == round(mean, 2) and stay['low'] < mean < stay['high'] and stay['miss'] > 0
    assert full['groups']['back'] == {'n': 0, 'mean': None, 'miss': None, 'low': None, 'high': None}
    assert full['above'] == []                                  # 'mover' fell short of a projection
    (short_of,) = full['below']
    assert list(short_of) == ['s', 'c', 'n', 'f', 'fn', 't', 'p', 'a', 'd']
    assert short_of['c'] == 'mover' and short_of['d'] < 0


def test_the_moves_of_each_player():
    lg = league(OLY, PAN)
    lg.play(2009, OLY, 'p')
    lg.play(2010, PAN, 'p', games=range(4))
    lg.play(2010, OLY, 'p', games=range(5, 10))
    got = tr.players(lg.moves())['p']
    assert got == [[2010, 'out', OLY, 'el', PAN, None, None, None, None], [2010, 'in', PAN, 'el', OLY, None, None, None, None],
                   [2010, 'out', PAN, 'el', OLY, None, 'during', None, None],
                   [2010, 'in', OLY, 'el', PAN, None, 'during', None, None]]


def test_the_players_list_keeps_the_season_of_a_later_next_club():
    row = {'k': 'out', 't': None, 'tn': 'Bilbao', 'ts': 2012, 'w': None, 'via': None}
    got = tr.players({2010: {'log': [('p', 'out', PAN, row)]}})['p']
    assert got == [[2010, 'out', PAN, 'out', None, 'Bilbao', None, None, 2012]]


def test_an_in_season_move_from_a_club_new_that_season_is_from_the_euroleague():
    lg = league(OLY)
    lg.play(2010, PAN, 'p', games=range(4))
    lg.play(2010, OLY, 'p', games=range(5, 10))
    assert one(lg.moves(), 2010, OLY, 'in', 'p')['k'] == 'el'


def test_a_eurocup_registration_with_the_club_means_he_was_there():
    lg = league(OLY, PAN)
    lg.reg(2009, 'p', OLY, comp='U')          # the club went on to the EuroCup that season
    lg.play(2010, OLY, 'p')
    data = lg.moves()
    nobody(data, 2010, OLY, 'in', 'p')
    assert ('p', OLY) in data[2010]['stayed']


def test_a_dated_departure_from_an_expelled_club_after_its_last_game():
    lg = league(OLY, seasons=(2021, 2022))
    lg.play(2021, OLY, games=range(30))                  # the season goes on into April
    lg.play(2021, 'CSK', 'p', games=range(3))
    lg.bio('p', (2021, 3, 'Sigma Town'))
    out = one(lg.moves(), 2021, 'CSK', 'out', 'p')
    assert (out['w'], out['tn']) == ('during', 'Sigma Town')


def test_via_a_club_dated_in_the_month_of_the_last_game():
    lg = league(OLY, PAN)
    lg.play(2009, PAN, 'p', games=range(4))         # last game on 22 October
    lg.bio('p', (2009, 10, 'Sigma Town'), (2010, 0, 'Olympiacos'))
    assert arrival(lg)['via'] == [None, 'Sigma Town']


def test_the_bios_order_dates_one_club_closer_than_a_spell_elsewhere():
    lg = league(OLY, seasons=(2009, 2010, 2011))
    lg.play(2009, OLY, 'p')
    lg.reg(2010, 'p', 'XXX', comp='U', start='2011-01-20', name='Omega City')
    lg.bio('p', (2009, 0, 'Olympiacos'), (2010, 0, 'Sigma Town'), (2010, 0, 'Omega City'))
    assert left(lg)['tn'] == 'Sigma Town'

    lg = league(OLY)
    lg.reg(2009, 'p', 'XXX', comp='U', name='Omega City')
    lg.bio('p', (2008, 0, 'Omega City'), (2009, 0, 'Sigma Town'), (2010, 0, 'Olympiacos'))
    assert arrival(lg)['fn'] == 'Sigma Town'


# ── A club in between two EuroLeague clubs ───────────────────────────────────

OMEGA, SIGMA = [None, 'Omega City'], [None, 'Sigma Town']
TELEKOM = [None, 'Turk Telekom']      # a club the table knows


def pan_to_oly(games=range(10)):
    """'p' played for PAN in 2009 and for OLY in 2010."""
    lg = league(OLY, PAN)
    lg.play(2009, PAN, 'p')
    lg.play(2010, OLY, 'p', games=games)
    return lg


def both_sides(lg):
    """(via of the OUT row, via of the IN row)."""
    data = lg.moves()
    return one(data, 2010, PAN, 'out', 'p')['via'], one(data, 2010, OLY, 'in', 'p')['via']


def test_via_on_both_sides_when_wikipedia_the_feed_and_the_bio_name_a_club():
    lg = pan_to_oly(games=range(8, 10))
    lg.row(2010, 'X p', 'Panathinaikos', 'Omega City', day='2010-08-17')
    lg.row(2010, 'X p', 'Omega City', 'Olympiacos', day='2010-11-21')
    lg.reg(2010, 'p', OLY, start='2010-11-24', last='Omega City')
    lg.bio('p', (2009, 0, 'Panathinaikos'), (2010, 0, 'Omega City'), (2010, 12, 'Olympiacos'))
    assert both_sides(lg) == (OMEGA, OMEGA)
    moves = tr.players(lg.moves())['p']
    assert moves == [[2010, 'out', PAN, 'el', OLY, None, None, OMEGA, None],
                     [2010, 'in', OLY, 'el', PAN, None, 'during', OMEGA, None]]


def test_via_a_club_the_bio_lists_without_a_month():
    lg = pan_to_oly()
    lg.bio('p', (2009, 0, 'Panathinaikos'), (2010, 0, 'Omega City'), (2010, 11, 'Olympiacos'))
    assert both_sides(lg) == (OMEGA, OMEGA)


def test_via_a_eurocup_spell_of_the_same_season():
    lg = pan_to_oly()
    lg.reg(2010, 'p', 'XXX', comp='U', name='Omega City')
    lg.reg(2010, 'p', OLY)
    assert both_sides(lg) == (OMEGA, OMEGA)


def test_a_last_team_alone_makes_no_via():
    lg = pan_to_oly()                       # undated: it may be the club he was at long before
    lg.reg(2010, 'p', OLY, last='Turk Telekom')
    assert both_sides(lg) == (None, None)


def test_no_via_from_a_wikipedia_from_with_a_name_the_table_does_not_know():
    lg = pan_to_oly()                       # more likely the club he left, under a sponsor's name
    lg.row(2010, 'X p', 'Sigma Town', 'Olympiacos', day='2010-09-02')
    assert both_sides(lg) == (None, None)


def test_a_last_team_from_before_the_first_club_is_not_in_between():
    lg = pan_to_oly()
    lg.reg(2010, 'p', OLY, last='Turk Telekom')
    lg.bio('p', (2008, 0, 'Turk Telekom'), (2009, 0, 'Panathinaikos'), (2010, 0, 'Olympiacos'))
    assert both_sides(lg) == (None, None)


def test_two_clubs_in_between_the_first_on_the_way_out_the_last_on_the_way_in():
    lg = pan_to_oly()
    lg.bio('p', (2009, 0, 'Panathinaikos'), (2010, 0, 'Omega City'), (2010, 0, 'Sigma Town'), (2010, 0, 'Olympiacos'))
    assert both_sides(lg) == (OMEGA, SIGMA)
    lg = pan_to_oly()
    lg.row(2010, 'X p', 'Panathinaikos', 'Omega City', day='2010-07-10')
    lg.row(2010, 'X p', 'Turk Telekom', 'Olympiacos', day='2010-09-10')
    assert both_sides(lg) == (OMEGA, TELEKOM)


def test_no_via_from_a_bio_that_lists_nothing_in_between():
    lg = pan_to_oly()
    lg.bio('p', (2008, 0, 'Omega City'), (2009, 0, 'Panathinaikos'), (2010, 0, 'Olympiacos'))
    assert both_sides(lg) == (None, None)


def test_a_loan_and_a_return_do_not_hide_the_club():
    lg = league(OLY, seasons=(2009, 2010, 2011))
    lg.play(2009, OLY, 'p')
    lg.play(2011, OLY, 'p')
    lg.bio('p', (2009, 0, 'Olympiacos'), (2010, 0, 'Omega City'), (2010, 5, 'Olympiacos'))
    data = lg.moves()
    assert one(data, 2010, OLY, 'out', 'p')['tn'] == 'Omega City'
    assert one(data, 2011, OLY, 'in', 'p')['fn'] == 'Omega City'


def test_a_new_clubs_player_the_bio_has_there_the_season_before_was_already_there():
    lg = new_club()
    lg.bio('p', (2008, 0, 'Omega City'), (2009, 0, 'Panathinaikos'))
    assert one(lg.moves(), 2010, PAN, 'there', 'p')['f'] == PAN


# ── Wikipedia rows the first pass missed ─────────────────────────────────────

def test_a_wikipedia_short_first_name_matches_with_the_surname_and_a_club_of_the_row():
    lg = league(OLY)
    lg.names['p'] = 'COSTELLO, MATTHEW'
    lg.play(2009, OLY, 'p')
    lg.row(2010, 'Matt Costello', 'Olympiacos', 'Omega City', day='2010-07-13', kind='out')
    assert left(lg)['tn'] == 'Omega City'


def test_a_short_first_name_that_fits_two_players_or_no_club_of_the_row_is_no_match():
    lg = league(OLY)
    lg.names.update({'p': 'COSTELLO, MATTHEW', 'q': 'COSTELLO, MATTIAS'})
    lg.play(2009, OLY, 'p', 'q')
    lg.row(2010, 'Matt Costello', 'Olympiacos', 'Omega City', day='2010-07-13', kind='out')
    assert left(lg)['k'] == 'unknown'

    lg = league(OLY)
    lg.names['p'] = 'COSTELLO, MATTHEW'
    lg.play(2009, OLY, 'p')
    lg.row(2010, 'Matt Costello', 'Sigma Town', 'Omega City', day='2010-07-13', kind='out')
    assert left(lg)['k'] == 'unknown'


def test_a_wikipedia_row_of_a_player_who_was_only_registered():
    lg = league(OLY, seasons=(2009, 2010, 2011))
    lg.play(2009, OLY, 'p')
    lg.reg(2010, 'p', OLY)
    lg.row(2011, 'X p', 'Olympiacos', 'Omega City', day='2011-07-13', kind='out')
    assert one(lg.moves(), 2011, OLY, 'out', 'p')['tn'] == 'Omega City'


def test_a_summer_move_on_the_season_befores_article():
    lg = league(OLY)
    lg.play(2009, OLY, 'p')
    lg.row(2009, 'X p', 'Olympiacos', 'Omega City', day='2010-05-20', kind='out')
    assert left(lg)['tn'] == 'Omega City'


def test_a_eurocup_registration_at_the_new_club_confirms_the_move_during_the_season():
    lg = darden((2009, 11, 'Olympiacos'))
    lg.reg(2009, 'p', OLY, comp='U', start='2009-11-15')
    assert one(lg.moves(), 2009, PAN, 'out', 'p')['w'] == 'during'


def test_a_club_he_first_plays_for_two_seasons_later_is_not_that_move():
    lg = league(OLY, PAN, seasons=(2009, 2010, 2011))
    lg.play(2009, PAN, 'p', games=range(4))
    lg.play(2011, OLY, 'p')
    lg.bio('p', (2009, 0, 'Panathinaikos'), (2009, 11, 'Olympiacos'))
    assert one(lg.moves(), 2009, PAN, 'out', 'p')['w'] == 'during'


# ── Clubs the site does not know yet ─────────────────────────────────────────

def test_a_code_the_site_has_no_name_for_does_not_stop_the_build():
    assert tr.tc.team_name('ZZX') == 'ZZX'
    lg = league(OLY, 'ZZX')
    lg.play(2009, 'ZZX', 'p')
    lg.play(2010, OLY, 'p')
    lg.play(2009, OLY, 'q')
    lg.play(2010, 'ZZX', 'q')
    data = lg.moves()
    assert one(data, 2010, OLY, 'in', 'p')['f'] == 'ZZX'
    assert one(data, 2010, OLY, 'out', 'q')['t'] == 'ZZX'


def test_a_new_clubs_own_roster_name_is_the_club_itself():
    lg = league(OLY)
    for p in ('a', 'b'):
        lg.play(2010, 'ZZX', p)
        lg.reg(2010, p, 'ZZX', name='Zzyx Istanbul', last='ZZYX ISTANBUL')
    lg.bio('b', (2009, 0, 'Zzyx Istanbul'), (2010, 0, 'Zzyx Istanbul'))
    data = lg.moves()
    assert not side(data, 2010, 'ZZX', 'in')
    assert [(r['c'], r['f']) for r in side(data, 2010, 'ZZX', 'there') if 'fill' not in r['c']] == [('a', 'ZZX'), ('b', 'ZZX')]
    assert tr.tc.club('Zzyx Istanbul') == (None, 'Zzyx Istanbul')       # nothing is remembered after the run


def test_a_known_clubs_name_on_an_unknown_code_is_that_club_for_the_run():
    lg = league(OLY)
    lg.play(2010, 'ZZX', 'a')
    lg.reg(2010, 'a', 'ZZX', name='Hapoel Holon', last='HAPOEL HOLON')
    assert one(lg.moves(), 2010, 'ZZX', 'there', 'a')['f'] == 'ZZX'
    assert tr.tc.club('Hapoel Holon')[0] is None


# ── A later next club ────────────────────────────────────────────────────────

def test_a_source_of_the_later_season_before_the_box_scores_club_wins():
    lg = league(OLY, PAN, seasons=(2009, 2010, 2011))
    lg.play(2009, PAN, 'p')
    lg.play(2011, OLY, 'p', games=range(5, 10))
    lg.bio('p', (2009, 0, 'Panathinaikos'), (2011, 0, 'Omega City'), (2011, 11, 'Olympiacos'))
    lg.reg(2011, 'p', 'XXX', comp='U', name='Omega City')
    lg.reg(2011, 'p', OLY)
    data = lg.moves()
    out = one(data, 2010, PAN, 'out', 'p')
    assert (out['k'], out['t'], out['tn'], out['ts']) == ('out', None, 'Omega City', 2011)
    assert one(data, 2011, OLY, 'in', 'p')['fn'] == 'Omega City'


def test_a_long_unknown_club_name_is_cut():
    name = 'Sportsclub of the very long municipal basketball association of Omega City and its surroundings'
    assert len(tr.tc.club(name)[1]) <= 60 and tr.tc.club(name)[1].endswith('…')
