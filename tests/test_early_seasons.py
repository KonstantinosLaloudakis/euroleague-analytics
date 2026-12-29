"""The committed data of the seasons before play-by-play, held against itself and the league's final scores
(tests/fixtures/early_scores.json, written by check_early_seasons.py). Wins and losses against the official tables are
tests/test_final_standings.py."""
import glob
import json
import os

import pandas as pd
import pytest

import fetch_birth_dates
import player_games
from fetch_player_career_stats import OUT_FULL, normalize_name, since_first_season
from player_games import DTYPES, FORFEITS, NAMESAKES, SCORE_DIFFERENCES
from season_config import ALL_SEASONS, EARLY_SEASONS

ROOT = os.path.join(os.path.dirname(__file__), '..')
CACHE = os.path.join(ROOT, 'data_cache')
GAMES = {2000: 158, 2001: 275, 2002: 220, 2003: 220, 2004: 229, 2005: 231, 2006: 230}
CHAMPIONS = {2000: 'VIR', 2001: 'PAN', 2002: 'BAR', 2003: 'TEL', 2004: 'TEL', 2005: 'CSK', 2006: 'PAN'}
FINAL_2000 = range(22, 27)      # 2000-01 had no Final Four: the final was best of five, in these rounds


def _json(*path):
    with open(os.path.join(ROOT, *path), encoding='utf-8') as f:
        return json.load(f)


def _games(season):
    return pd.read_csv(os.path.join(CACHE, f'player_games_{season}.csv'), dtype=DTYPES)


def _played(season):
    """gamecode -> schedule row of the season's played games."""
    return {int(r['gamecode'].split('_')[-1]): r for r in _json('data_cache', f'schedule_{season}.json')
            if r['played'] == 'true'}


def _scores(season):
    return {int(gc): points for gc, points in _json('tests', 'fixtures', 'early_scores.json')[str(season)].items()}


def test_every_season_is_covered():
    assert sorted(GAMES) == sorted(CHAMPIONS) == EARLY_SEASONS
    assert {s for s, _ in FORFEITS | set(SCORE_DIFFERENCES)} <= set(EARLY_SEASONS)


@pytest.mark.parametrize('season', EARLY_SEASONS)
def test_every_played_game_has_its_box_score(season):
    played, pg = _played(season), _games(season)
    forfeits = {gc for s, gc in FORFEITS if s == season}
    assert len(played) == GAMES[season] and set(_scores(season)) == set(played)
    assert forfeits <= set(played)
    assert set(pg['gamecode']) == set(played) - forfeits
    assert pg['plus_minus'].isna().all()
    sides = pg.drop_duplicates(['gamecode', 'team'])
    assert sides.groupby('gamecode').size().eq(2).all()
    for gc, team, home in sides[['gamecode', 'team', 'home']].itertuples(index=False):
        assert team == played[gc]['homecode' if home else 'awaycode'], (season, gc)


@pytest.mark.parametrize('season', EARLY_SEASONS)
def test_the_points_add_up_to_the_final_score(season):
    scores, pg = _scores(season), _games(season)
    totals = _json('data_cache', f'team_totals_{season}.json')
    points = totals['cols'].index('pts')
    off = set()
    for (gc, team), side in pg.groupby(['gamecode', 'team']):
        final = scores[gc][0 if side['home'].iloc[0] else 1]
        assert set(side['team_pts']) == {final}, (season, gc, team)
        assert totals['games'][str(gc)][team][points] == final, (season, gc, team)
        if side['pts'].sum() != final:
            off.add(gc)
    assert off == {gc for s, gc in SCORE_DIFFERENCES if s == season}


@pytest.mark.parametrize('season', EARLY_SEASONS)
def test_the_champion_won_the_last_games(season):
    pg = _games(season).drop_duplicates(['gamecode', 'team'])
    if season == 2000:
        wins = pg[(pg['phase'] == 'PO') & pg['round'].isin(FINAL_2000) & pg['won']]['team'].value_counts()
        assert wins.to_dict() == {'VIR': 3, 'BAS': 2}
        champion = wins.idxmax()
    else:
        final = pg[pg['phase'] == 'FF'].sort_values(['date', 'gamecode'])
        champion = final[final['won'] & (final['gamecode'] == final['gamecode'].iloc[-1])]['team'].item()
    assert champion == CHAMPIONS[season]


def _names(seasons):
    """code -> the normalized names it has in the box scores of `seasons`."""
    files = player_games.of_seasons(glob.glob(os.path.join(CACHE, 'player_games_*.csv')), seasons)
    pairs = pd.concat([pd.read_csv(f, dtype=DTYPES, usecols=['player_id', 'player_name']) for f in files])
    names = {}
    for code, name in pairs.drop_duplicates().itertuples(index=False):
        names.setdefault(code, set()).add(normalize_name(name))
    return names


def test_a_new_player_with_a_known_name_is_another_person():
    """Without an entry in NAMESAKES the Careers page would add such a player's games to the other one's career."""
    old, later = _names(EARLY_SEASONS), _names(ALL_SEASONS)
    for code, p in since_first_season(_json(*OUT_FULL.split(os.sep))['players']).items():   # it holds early careers too
        later.setdefault(code, set()).add(normalize_name(p['name']))
    born = fetch_birth_dates.load(os.path.join(CACHE, 'birth_dates.json'))
    shared = [(code, other) for code in sorted(set(old) - set(later))
              for other, names in later.items() if other != code and names & old[code]]
    assert shared
    for code, other in shared:
        assert born.get(code) and born.get(other), (code, other)
        assert born[code] != born[other], (code, other)
        assert code in NAMESAKES, (code, other)


def test_an_early_name_under_two_codes_is_two_people():
    """Two codes of one name among the seasons before 2007-08 need birth dates that tell them apart."""
    old = _names(EARLY_SEASONS)
    born = fetch_birth_dates.load(os.path.join(CACHE, 'birth_dates.json'))
    pairs = [(a, b) for a in old for b in old if a < b and old[a] & old[b]]
    for a, b in pairs:       # none today
        assert born.get(a) and born.get(b) and born[a] != born[b], (a, b, old[a] & old[b])
