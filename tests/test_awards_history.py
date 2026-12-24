"""The reviewed list of award winners: complete, well formed, and every code is the player or coach it says."""
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import pytest

import awards_history as ah
import season_config

ROOT = Path(__file__).resolve().parents[1]
NUMBERS_FROM = 2007
TEAMS = ('first', 'second')
SEASONS = [s for s in range(ah.FIRST, max(season_config.COMPLETED_SEASONS) + 1) if s not in ah.NOT_AWARDED]     # over, also before our data


def rows():
    return [(s, a, *w) for s, awards in ah.WINNERS.items() for a, ws in awards.items() for w in ws]


def fold(text):
    plain = unicodedata.normalize('NFD', text).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z]', '', plain.lower())


def stored_surname(stored):
    return fold(stored.partition(',')[0])


@lru_cache(maxsize=None)
def box(season):
    return pd.read_csv(ROOT / f'data_cache/player_games_{season}.csv',
                       usecols=['gamecode', 'team', 'home', 'player_id', 'player_name', 'minutes'],
                       dtype={'player_id': str})


@lru_cache(maxsize=None)
def coached(season):
    """{(coach code, club): stored name} for every coach with a game for the club."""
    games = json.loads((ROOT / f'data_cache/coaches_{season}.json').read_text(encoding='utf-8'))
    df = box(season)
    club = {(int(g), bool(h)): t for g, h, t in zip(df.gamecode, df.home, df.team)}
    return {(game['k' + side], club[int(gc), side == 'a']): game['c' + side]
            for gc, game in games.items() for side in 'ab' if (int(gc), side == 'a') in club}


def test_the_awards_and_their_order():
    assert list(ah.AWARDS.items()) == [
        ('mvp', 'MVP'), ('f4mvp', 'Final Four MVP'), ('first', 'All-EuroLeague First Team'),
        ('second', 'All-EuroLeague Second Team'), ('defender', 'Best Defender'), ('rising', 'Rising Star'),
        ('scorer', 'Top Scorer'), ('coach', 'Coach of the Year')]
    assert ah.FIRST == 2004 and ah.NOT_AWARDED == {2019}


def check_awards(season, awards):
    """A completed season has every award; any other one what the league has announced so far. In both, in the order of
    the awards."""
    complete = season in SEASONS
    assert list(awards) == [a for a in ah.AWARDS if complete or a in awards], season


def check_sizes(season, awards):
    for award, winners in awards.items():
        # 2006-07: a tie for point guard put six players in the First Team
        size = 6 if (season, award) == (2006, 'first') else 5 if award in TEAMS else 1
        assert len(winners) == size, (season, award)


def check_no_name_twice(season, awards):
    names = [fold(w[0]) for a in TEAMS for w in awards.get(a, [])]
    assert len(names) == len(set(names)), season


def test_every_finished_season_has_every_award():
    assert not ah.NOT_AWARDED & set(ah.WINNERS)
    assert set(SEASONS) <= set(ah.WINNERS)
    for season, awards in ah.WINNERS.items():
        check_awards(season, awards)


def test_one_winner_except_the_two_teams():
    for season, awards in ah.WINNERS.items():
        check_sizes(season, awards)


def test_nobody_is_in_a_seasons_teams_twice():
    for season, awards in ah.WINNERS.items():
        check_no_name_twice(season, awards)


def test_a_season_that_is_not_over_may_have_only_some_awards():
    running, over = max(season_config.COMPLETED_SEASONS) + 1, max(season_config.COMPLETED_SEASONS)
    someone = ('Some Name', 'X', 'AAA', 'https://example.org', True)
    for part in ({'scorer': [someone]}, {'mvp': [someone], 'second': [someone] + [('Other %s' % c, c, 'AAA', '', True) for c in 'ABCD']}):
        check_awards(running, part)
        check_no_name_twice(running, part)
        for season in (over, ah.FIRST):
            with pytest.raises(AssertionError):
                check_awards(season, part)
    check_sizes(running, {'scorer': [someone]})
    for wrong in ({'scorer': [someone], 'mvp': [someone]}, {'sixth': [someone]}):     # out of order, unknown
        with pytest.raises(AssertionError):
            check_awards(running, wrong)


def test_players_have_a_game_for_the_club_and_the_surname_of_their_code():
    for season, award, name, code, club, _, _ in rows():
        if award == 'coach' or season < NUMBERS_FROM:
            continue
        df = box(season)
        games = df[(df.player_id == code) & (df.team == club) & (df.minutes > 0)]
        assert len(games), (season, award, name, code, club)
        # a season can spell one code two ways (2009-10: McCalebb is also 'MC CALEEB, LESTER')
        assert any(fold(name).endswith(stored_surname(n)) for n in games.player_name.unique()), (season, award, name, code)


def test_coaches_have_a_game_for_the_club_and_the_surname_of_their_code():
    for season, award, name, code, club, _, _ in rows():
        if award != 'coach' or season < NUMBERS_FROM:
            continue
        stored = coached(season).get((code, club))
        assert stored, (season, name, code, club)
        assert fold(name).endswith(stored_surname(stored)), (season, name, code)


def test_codes_before_our_numbers_have_a_page():
    for season, award, name, code, *_ in rows():
        if season >= NUMBERS_FROM or code is None:
            continue
        page = ROOT / 'docs/data' / ('coaches' if award == 'coach' else 'careers') / f'{code}.json'
        data = json.loads(page.read_text(encoding='utf-8'))
        stored = data['name']
        # coach pages hold "First Last", career pages "SURNAME, FIRST"
        surname = fold(stored.split()[-1]) if award == 'coach' else stored_surname(stored)
        assert fold(name).endswith(surname), (season, award, name, code, stored)


def test_the_lavrinovic_brothers_keep_their_own_codes():
    codes = {(name, code) for _, _, name, code, *_ in rows() if name.endswith('Lavrinovic')}
    assert codes == {('Darjus Lavrinovic', 'BWK'), ('Ksystof Lavrinovic', 'BLH')}


def test_only_anthony_parker_has_no_page():
    assert {name for _, _, name, code, *_ in rows() if code is None} == {'Anthony Parker'}


def test_names_are_plain_first_last():
    for _, _, name, *_ in rows():
        assert name.isascii() and ',' not in name and len(name.split()) >= 2, name


def test_confirmed_means_a_source_other_than_wikipedia():
    for season, award, name, _, _, source, confirmed in rows():
        url = urlparse(source)
        assert url.scheme in ('http', 'https') and url.netloc, (season, award, name, source)
        assert confirmed is not url.netloc.endswith('wikipedia.org'), (season, award, name, source)
