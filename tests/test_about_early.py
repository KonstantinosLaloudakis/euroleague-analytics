"""About: the seasons before 2007-08, those of 1991-92 to 1999-2000, the Game Finder and the Greatest Teams odds check against the data."""
import json
import re
from pathlib import Path

import pandas as pd
import pytest

import clubs
import coach_pages
import fetch_suproleague
import fiba_seasons
import greatest_teams
import suproleague
import team_totals
from page_data import load_games
from player_games import FORFEITS
from season_config import (BOX_SEASONS, COMPLETED_BOX_SEASONS, CURRENT_SEASON, EARLY_SEASONS, FIBA_SEASONS,
                           FIRST_BOX_SEASON, FIRST_FIBA_SEASON, season_label)
from tests.test_since_texts import unexcused, unneeded

ROOT = Path(__file__).resolve().parents[1]
ABOUT = (ROOT / 'docs' / 'about.html').read_text(encoding='utf-8')


def section(name):
    html = ABOUT.split(f'<div class="about-section" id="{name}">')[1].split('<p class="about-back">')[0]
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', html).replace('&ndash;', '-').replace('&mdash;', '-').replace('&rsquo;', "'"))


@pytest.fixture(scope='module')
def box():
    pg, codes, _ = load_games(str(ROOT / 'data_cache'), BOX_SEASONS, CURRENT_SEASON, clubs.USECOLS)
    return pg, coach_pages.add_coaches(coach_pages.team_games(pg), codes)


def test_the_early_seasons_counts(box):
    pg, tg = box
    early = tg[tg['season'].isin(EARLY_SEASONS)]
    with_box = len(early[['season', 'gamecode']].drop_duplicates())
    players = set(pg[pg['season'].isin(EARLY_SEASONS)]['player_id'])
    later = set(pg[~pg['season'].isin(EARLY_SEASONS)]['player_id'])
    marked = pg[pg['season'].isin(EARLY_SEASONS)].groupby(['season', 'gamecode', 'team'])['starter'].sum()
    unknown = early[early['coach'].isna()].drop_duplicates(['season', 'gamecode']).groupby('season').size()
    real = early[(early['season'] == 2004) & (early['team'] == 'MAD')]
    text = section('early-seasons')
    for said in (f'{with_box:,} of the {with_box + len(FORFEITS):,} games',
                 f'{len(players):,} players played in these seasons, {len(players - later):,} of them in none since',
                 f'{int((5 - marked[marked < 5]).sum())} starters are missing, and {int((marked > 5).sum())} times',
                 f'In {int(unknown.sum())} games the league names no head coach',
                 f'2001-02 ({unknown[2001]}) and 2004-05 ({unknown[2004]})',
                 f'no known coach in {int(real["coach"].isna().sum())} of its {len(real)} games of 2004-05'):
        assert said in text, said


def test_the_finder_figures():
    """The player-games of the finished seasons in the Finder's files: the SuproLeague's and FIBA's too."""
    said = int(re.search(r'about ([\d,]+) player-games up to (\d{4}-\d{2})', section('game-finder'))[1].replace(',', ''))
    named = re.search(r'player-games up to (\d{4}-\d{2})', section('game-finder'))[1]
    if named != season_label(COMPLETED_BOX_SEASONS[-1]):
        pytest.skip('a later season is finished; About still names its period')
    rows = sum(len(json.loads((ROOT / 'docs' / 'data' / 'finder' / f'{s}.json').read_text(encoding='utf-8'))['data'][0])
               for s in FIBA_SEASONS + COMPLETED_BOX_SEASONS)
    assert said == round(rows, -4)


def test_the_credit_to_the_team_alone():
    """Rebounds and turnovers of the official team totals that no player has."""
    frames = []
    for season in COMPLETED_BOX_SEASONS:
        data = json.loads((ROOT / 'docs' / 'data' / 'finder' / 'teams' / f'{season}.json').read_text(encoding='utf-8'))
        teams = pd.DataFrame(dict(zip(data['cols'], data['data']))).rename(columns={'gc': 'gamecode'})
        rows = pd.read_csv(ROOT / 'data_cache' / f'player_games_{season}.csv', usecols=['gamecode', 'team', 'reb', 'tov', 'stl'])
        own = rows.groupby(['gamecode', 'team'])[['reb', 'tov', 'stl']].sum()
        both = teams.set_index(['gamecode', 'team'])[['reb', 'tov', 'stl']].sub(own).dropna()
        frames.append(both.assign(season=season))
    more = pd.concat(frames)
    reb, tov = f"{more['reb'].mean():.1f}", f"{more['tov'].mean():.1f}"
    steals = f"{more[more['season'] <= 2008]['stl'].mean():.1f}"
    assert f'on average {reb} rebounds and {tov} turnovers a team a game' in section('game-finder')
    assert f'about {steals} steals as well' in section('game-finder')
    assert f'about {reb} and {tov} a game' in section('clubs')


def test_the_odds_check(box):
    text = section('greatest-teams')
    found = re.search(r'in the ([\d,]+) games from (\d{4}-\d{2}) to (\d{4}-\d{2}),', text)
    seasons = [s for s in COMPLETED_BOX_SEASONS if s not in greatest_teams.LEFT_OUT]
    assert found[2] == season_label(seasons[0])
    if found[3] != season_label(seasons[-1]):
        pytest.skip('a later season is finished; About still names its period')
    games, bands = greatest_teams.odds_check(box[1], seasons)
    assert found[1] == f'{games:,}'
    won = [str(w) for w, _ in bands]
    counts = [f'{n:,}' for _, n in bands]
    assert f"won {', '.join(won[:-1])} and {won[-1]} percent of the time" in text
    assert f"({', '.join(counts[:-1])} and {counts[-1]} games)" in text


def test_game_highs_says_that_early_steals_can_be_short():
    """The seasons are those of the Finder's note on steals credited to the team alone; the shares are the data's."""
    assert ("Up to 2008-09 the league credited some steals to the team and to no player, about 1 in 7 before 2007-08, so a "
            "player's steals and PIR in a game of those years can be too low.") in section('all-time-records')
    assert 'in the seasons up to 2008-09 about' in section('game-finder')
    assert ('about 1 steal in 7 of these seasons to the team and to no player, 1 in 11 in 2007-08 and 1 in 18 in 2008-09; '
            'none since.') in section('early-seasons')

    def one_in(seasons):
        teams = team_totals.frame(seasons)
        players = pd.concat([pd.read_csv(ROOT / 'data_cache' / f'player_games_{s}.csv', usecols=['season', 'gamecode', 'team', 'stl'])
                             for s in seasons]).groupby(['season', 'gamecode', 'team'], as_index=False)['stl'].sum()
        both = players.merge(teams, on=['season', 'gamecode', 'team'], suffixes=('', '_team'))
        lost = both['stl_team'].sum() - both['stl'].sum()
        return round(both['stl_team'].sum() / lost) if lost else None

    assert [one_in(s) for s in (list(EARLY_SEASONS), [2007], [2008], [2009])] == [7, 11, 18, None]


def test_about_tells_of_the_best_team_games():
    highs = section('all-time-records')
    for said in ('Players or Teams', 'all games, home or away', 'neutral ground, so they count only under All',
                 'team_highs.json', 'official team totals', 'Game Finder', 'annulled', 'overtimes'):
        assert said in highs
    clubs_text = section('clubs')
    assert 'Best team games' in clubs_text and 'the earliest, with the number of others' in clubs_text


def test_the_two_forfeits_are_the_ones_named():
    assert FORFEITS == {(2001, 264), (2003, 200)}
    text = section('early-seasons')
    assert 'Maccabi-Ulker in 2001-02 (2-0)' in text and 'Maccabi-Valencia in 2003-04 (20-0)' in text


def test_the_suproleague_figures():
    games = suproleague.games(str(ROOT / 'data_cache'))
    rows = suproleague.load(str(ROOT / 'data_cache'))
    people = suproleague.people(str(ROOT / 'data_cache'))
    clubs_there = set(rows['team'])
    league = {r['c'] for r in json.loads((ROOT / 'docs' / 'data' / 'clubs' / 'index.json').read_text(encoding='utf-8'))['clubs']}
    only_there = [c for c in clubs_there if not (ROOT / 'docs' / 'data' / 'clubs' / c / f'{CURRENT_SEASON}.json').exists()
                  and len(json.loads((ROOT / 'docs' / 'data' / 'clubs' / f'{c}.json').read_text(encoding='utf-8'))['seasons']) == 1]
    assert clubs_there <= league
    minutes = rows.groupby('gamecode')['minutes'].count()
    broken = set(minutes[minutes == 0].index)
    lines = int((rows['minutes'].isna() & ~rows['gamecode'].isin(broken)).sum())
    fouls = rows.groupby(['gamecode', 'team'])['pf'].count()
    other_birth = sum('The league has him born' in p.get('why', '') for p in people.values())
    text = section('early-seasons')
    for said in (f'all {len(games)} games of its {len(clubs_there)} clubs',
                 f'{len(only_there)} of those clubs have no other season here',
                 f"{rows['player_id'].nunique()} players, {sum(not p['known'] for p in people.values())} of them with no "
                 f'EuroLeague game since {season_label(FIRST_BOX_SEASON)}',
                 f'missing for {len(broken)} games and for {lines} players’ lines in other games'.replace('’', "'"),
                 f'in {int((fouls == 0).sum())} games of a team',
                 f"in {len(suproleague.INCOMPLETE)} of Siena's games",
                 f'For {other_birth} of them the league has another birth date'):
        assert said in text, said


def test_the_fiba_credit():
    assert 'SuproLeague statistics: FIBA' in section('early-seasons')
    url = fetch_suproleague.BASE + fetch_suproleague.EDITION
    assert ABOUT.count(f'href="{url}"') >= 2            # the early seasons and Data Sources
    js = (ROOT / 'docs' / 'constants.js').read_text(encoding='utf-8')
    assert f"FIBA_HISTORY = '{fetch_suproleague.BASE}'" in js and f"FIBA_HISTORY + '{fetch_suproleague.EDITION}'" in js
    assert 'No scraping is involved' not in ABOUT


@pytest.fixture(scope='module')
def nineties():
    cache = str(ROOT / 'data_cache')
    return (pd.DataFrame(fiba_seasons.games(cache)), fiba_seasons.load(cache, placeholders=True),
            fiba_seasons.people(cache))


@pytest.fixture(scope='module')
def later_players(box):
    return set(box[0]['player_id']) | set(suproleague.load(str(ROOT / 'data_cache'))['player_id'])


def test_the_nineties_size(nineties, later_players):
    games, rows, people = nineties
    players = set(rows['player_id'].dropna())
    clubs_there = set(games['home']) | set(games['away'])
    only_there = [c for c in clubs_there
                  if all(r['season'] < FIRST_BOX_SEASON for r in
                         json.loads((ROOT / 'docs' / 'data' / 'clubs' / f'{c}.json').read_text(encoding='utf-8'))['seasons'])]
    other_birth = sum('The league has him born' in people[c].get('why', '') for c in players & later_players)
    text = section('nineties')
    for said in (f'{len(games):,} games of {len(clubs_there)} clubs',
                 f'{len(only_there)} of them with no season here after 1999-2000',
                 f'{len(players):,} players, {len(players - later_players)} of them with no game here after 1999-2000',
                 f'For {other_birth} of the matched players the league has another birth date'):
        assert said in text, said


def test_the_nineties_formats(nineties):
    games = nineties[0]
    sizes = {s: len(set(g['home']) | set(g['away'])) for s, g in games.groupby('season')}
    groups = {s: g[g['phase'] == 'RS'].groupby('round')['group'].nunique().unique().tolist() for s, g in games.groupby('season')}
    early, late = FIBA_SEASONS[:5], FIBA_SEASONS[5:]
    assert [sizes[s] for s in early] == [16, 15, 16, 16, 16] and all(sizes[s] == 24 for s in late)
    assert all(groups[s] == [2] for s in early) and all(groups[s] == [4] for s in late)
    # four games of each Final Four: two semifinals, the third place and the final
    assert (games[games['phase'] == 'FF'].groupby('season').size() == 4).all()
    text = section('nineties')
    for said in ('16 clubs (15 in 1992-93) in two groups', '24 clubs in four groups of six', 'counts all its 16 group games'):
        assert said in text, said


def test_the_nineties_missing_figures(nineties):
    _, rows, _ = nineties
    played = rows[rows['player_id'].notna()]
    for column in ('pir', 'plus_minus', 'starter', 'blk'):
        assert played[column].isna().all(), column
    team = played.groupby(['season', 'gamecode', 'team'])
    no_minutes = int((team['minutes'].count() == 0).sum())
    lost_shots = int((played['pts'].notna() & played['fg2m'].isna()).sum())
    no_split = int(((team['oreb'].count() == 0) & (team['reb'].sum() > 0)).sum())
    text = section('nineties')
    assert f'In {no_minutes} cases, a whole team has no minutes in a game.' in text
    assert f'In {lost_shots} player box scores the shots do not add up to the points.' in text
    # the games without any offensive rebound, and those whose rebounds were taken out, keep no split
    assert f'{no_split} times, a team had no offensive rebound at all' in text


def test_the_figures_taken_out(nineties):
    """No published team-game breaks a limit About names. A game whose rebounds were taken out has none for both
    teams, so that count can be read from the files; assists and steals taken out look like those never noted, so
    theirs can only be bounded."""
    games, rows, _ = nineties
    played = rows[rows['player_id'].notna()]
    team = played.groupby(['season', 'gamecode', 'team'])
    teams = team[['ast', 'stl', 'tov', 'fg2m', 'fg3m', 'reb']].sum(min_count=1)
    empty = teams['reb'].isna().groupby(level=['season', 'gamecode']).sum()
    text = section('nineties')
    assert f'{int((empty == 2).sum())} games where the two teams together have at least 6 more rebounds' in text
    said = {what: int(re.search(rf'(\d+) times, a team had over {limit} more {what}', text)[1])
            for what, limit in (('assists', 3), ('steals', 5))}
    assert 0 < said['assists'] <= (team['ast'].count() == 0).sum() and 0 < said['steals'] <= (team['stl'].count() == 0).sum()
    assert not (teams['ast'] - teams['fg2m'] - teams['fg3m'] > 3).any()
    other = teams.reset_index().merge(teams.reset_index(), on=['season', 'gamecode'], suffixes=('', '_opp'))
    other = other[other['team'] != other['team_opp']]
    assert not (other['stl'] - other['tov_opp'] > 5).any()


def test_the_missing_players(nineties):
    games, rows, _ = nineties
    empty = rows[rows['player_id'].isna()]
    team = rows[rows['player_id'].notna()].groupby(['season', 'gamecode', 'team'])[['pts', 'team_pts']].agg(
        {'pts': 'sum', 'team_pts': 'first'}).reset_index()
    short = team[team['pts'] < team['team_pts']]
    short = short.groupby(['season', 'team']).size()
    short = short[short.index.isin(fiba_seasons.INCOMPLETE)]
    names = {'ARI': 'Aris', 'DHE': 'Den Helder', 'PAN': 'Panathinaikos', 'OLY': 'Olympiacos', 'BAR': 'Barcelona',
             'PAO': 'PAOK', 'AEK': 'AEK', 'VIR': 'Virtus Bologna'}
    text = section('nineties')
    assert len(short) == len(fiba_seasons.INCOMPLETE) == 8
    assert f'fall short of the final score in {int(short.sum())} games of a team' in text
    for (season, club), n in short.items():
        label = f'{names[club]} {season_label(season)} ({n}'
        assert label in text, label
    assert set(empty['team']) == {'PAR', 'ANT', 'VIR'} and len(empty) == 4
    assert 'Two games of Partizan in 1991-92, against Antwerp and against Virtus Bologna' in text


def test_the_nineties_credit_and_name():
    text = section('nineties')
    assert '1991-92 to 1999-2000: statistics by FIBA.' in text
    assert f'href="{fetch_suproleague.BASE}{fiba_seasons.FIRST_EDITION}"' in ABOUT
    assert 'European League until 1995-96 and the EuroLeague from 1996-97' in text
    assert 'The official all-time lists start in 2000-01' in text


# Every place where About still counts from 2000-01: a piece of the text around it, and why it stays.
OLD_ABOUT = re.compile(r'(?:since|from|starts? in|begins? in|back to) (?:the )?(?:SuproLeague of )?2000(?:(?:-|/)(?:20)?01)?(?!\d)'
                       r'|2000(?:-|/)(?:20)?01 on(?:wards)?\b', re.I)
KEPT_ABOUT = {
    'any head coach since 2000-01': 'FIBA names no coaches',
    'every head coach since 2000-01': 'FIBA names no coaches',
    'head coach with a EuroLeague game since 2000-01': 'FIBA names no coaches',
    'changed since 2000-01': 'the league averages, and the coaching styles beside them',
    "league's averages in every season since 2000-01": 'the league averages',
    'Over the completed seasons from 2000-01': 'the league averages',
    'players, 109 of them with no EuroLeague game since 2000-01': 'the SuproLeague section: its players without a league game',
    'with the seasons since 2000-01': 'one season\'s page from 2001-02 on compares with those',
    'lists start in 2000-01': 'the official all-time lists',
    'blocks count since 2000-01': 'FIBA counted blocks in too few games',
    'turnovers a team a game since 2000-01': "the league's official team totals",
    'breakdown covers the seasons since 2000-01': "Home Court splits the points of the league's own seasons only",
    'Since 2000-01 only: group-stage games': "Home Court's comparison of crowds leaves FIBA's seasons out",
    "league's list of games since 2000-01": "Home Court: the league's list of arenas and crowds starts there",
    'Since 2000-01 alone': "Home Court: the clubs once more without FIBA's seasons, beside those of all seasons",
    'every season since 2000-01 and whole careers': "Fouls Drawn: FIBA's box scores have no fouls drawn",
    'season by season since 2000-01 and over whole careers': "Fouls Drawn: FIBA's box scores have no fouls drawn",
    'Limits From 2000-01': "Fouls Drawn: the limit that says so",
}


@pytest.mark.skipif(FIRST_FIBA_SEASON >= FIRST_BOX_SEASON, reason='without FIBA\'s seasons the data starts in 2000-01')
def test_every_since_2000_in_about_has_a_reason():
    text = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', ABOUT).replace('&ndash;', '-').replace('&rsquo;', "'"))
    assert [text[max(m.start() - 60, 0):m.end() + 3] for m in unexcused(text, OLD_ABOUT, KEPT_ABOUT)] == []
    assert unneeded([text], OLD_ABOUT, list(KEPT_ABOUT)) == []


@pytest.mark.parametrize('sentence', [
    'Every EuroLeague game since 2000-01. ', 'The records go back to 2000-01.', 'The Finder covers 2000-01 on.',
    'every player since 2000/01', 'It covers 2000-01 onwards.', 'The data begin in 2000-01.',
    'every game since the SuproLeague of 2000-01', 'Since 2000, every game counts', 'from the 2000-2001 season'])
def test_a_later_first_season_in_about_is_seen(sentence):
    assert unexcused(sentence, OLD_ABOUT, KEPT_ABOUT)
