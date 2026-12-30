"""About: the seasons before 2007-08, the Game Finder and the Greatest Teams odds check against the data."""
import json
import re
from pathlib import Path

import pandas as pd
import pytest

import clubs
import coach_pages
import fetch_suproleague
import greatest_teams
import suproleague
from page_data import load_games
from player_games import FORFEITS
from season_config import BOX_SEASONS, COMPLETED_BOX_SEASONS, CURRENT_SEASON, EARLY_SEASONS, season_label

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


def test_the_finder_figures(box):
    pg, _ = box
    said = int(re.search(r'about ([\d,]+) player-games up to (\d{4}-\d{2})', section('game-finder'))[1].replace(',', ''))
    named = re.search(r'player-games up to (\d{4}-\d{2})', section('game-finder'))[1]
    if named != season_label(COMPLETED_BOX_SEASONS[-1]):
        pytest.skip('a later season is finished; About still names its period')
    assert said == round(int(pg['season'].isin(COMPLETED_BOX_SEASONS).sum()), -4)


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
    """The seasons are those of the Finder's note on steals credited to the team alone."""
    assert ('Up to 2008-09 the league credited some steals to the team and to no player, so a few steals games of those '
            'years may be too low.') in section('all-time-records')
    assert 'in the seasons up to 2008-09 about' in section('game-finder')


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
    text = section('early-seasons')
    for said in (f'all {len(games)} games of its {len(clubs_there)} clubs',
                 f'{len(only_there)} of those clubs have no other season here',
                 f"{rows['player_id'].nunique()} players, {sum(not p['known'] for p in people.values())} of them new to this site",
                 f'missing for {len(broken)} games and for {lines} players’ lines in other games'.replace('’', "'"),
                 f'in {int((fouls == 0).sum())} games of a team',
                 f"in {len(suproleague.INCOMPLETE)} of Siena's games",
                 f'For {len(fetch_suproleague.OTHER_BIRTH_DATE)} of them FIBA has another birth date'):
        assert said in text, said


def test_the_fiba_credit():
    assert 'SuproLeague statistics: FIBA' in section('early-seasons')
    url = fetch_suproleague.BASE + fetch_suproleague.EDITION
    assert ABOUT.count(f'href="{url}"') >= 2            # the early seasons and Data Sources
    js = (ROOT / 'docs' / 'constants.js').read_text(encoding='utf-8')
    assert f"FIBA_HISTORY = '{fetch_suproleague.BASE}'" in js and f"FIBA_HISTORY + '{fetch_suproleague.EDITION}'" in js
    assert 'No scraping is involved' not in ABOUT
