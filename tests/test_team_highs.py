"""Tests for team_highs.py and build_team_highs.py (the best single games of teams)."""
import json
import os

import pytest

import build_team_highs as bth
import game_highs
import suproleague
import team_highs
from pbp_games import rank_by
from season_config import COMPLETED_SEASONS, CURRENT_SEASON

COLS = ['gc', 'date', 'ph', 'rd', 'team', 'opp', 'home', 'won', 'tp', 'op', 'ot', 'reb', 'ast', 'fg3m', 'stl', 'blk',
        'pir']


def row(season=2003, gc=1, team='HOM', opp='AWY', home=1, tp=80, op=70, ph='RS', date=None, **kw):
    return {**dict.fromkeys(COLS), 'season': season, 'gc': gc, 'date': date or f'{season}-11-01', 'ph': ph, 'rd': 4,
            'team': team, 'opp': opp, 'home': home, 'won': int(tp > op), 'tp': tp, 'op': op, 'ot': 0, **kw}


def game(season=2003, gc=1, tp=80, op=70, ph='RS', home_stats=(), away_stats=(), **kw):
    """Both teams' rows of one game."""
    return [row(season, gc, tp=tp, op=op, ph=ph, **dict(home_stats), **kw),
            row(season, gc, 'AWY', 'HOM', home=0, tp=op, op=tp, ph=ph, **dict(away_stats), **kw)]


def build(rows, **kw):
    return team_highs.build_output(rows, 2003, lambda season, gamecode: False, **kw)


def finder(root, seasons, listed=None):
    """Finder files of `seasons` ({season: rows}); the index lists `listed`."""
    teams = root / 'finder' / 'teams'
    teams.mkdir(parents=True)
    for season, rows in seasons.items():
        (teams / f'{season}.json').write_text(json.dumps(
            {'season': season, 'cols': COLS, 'data': [[r[c] for r in rows] for c in COLS]}), encoding='utf-8')
    (root / 'finder' / 'index.json').write_text(
        json.dumps({'seasons': sorted(seasons) if listed is None else listed}), encoding='utf-8')


# ── load, at ──

def test_load_reads_the_listed_seasons_only(tmp_path):
    finder(tmp_path, {2001: game(2001, ast=5), 2002: game(2002)}, listed=[2001])
    rows = team_highs.load(str(tmp_path))
    assert rows == game(2001, ast=5)


def test_load_names_a_missing_season(tmp_path):
    finder(tmp_path, {2001: game(2001)}, listed=[2001, 2002])
    with pytest.raises(ValueError, match='2002'):
        team_highs.load(str(tmp_path))


@pytest.mark.parametrize('broken', ['index.json', 'teams/2001.json'])
def test_load_refuses_an_unreadable_file(tmp_path, broken):
    finder(tmp_path, {2001: game(2001)})
    (tmp_path / 'finder' / broken).write_text('{', encoding='utf-8')
    with pytest.raises(ValueError, match=os.path.basename(broken)):
        team_highs.load(str(tmp_path))


def test_load_without_the_finder_folder(tmp_path):
    with pytest.raises(ValueError, match='index.json'):
        team_highs.load(str(tmp_path))


def test_home_and_away_leave_out_the_final_four():
    rows = game(gc=1) + game(gc=2, ph='FF')
    assert [(r['gc'], r['team']) for r in team_highs.at(rows, 'home')] == [(1, 'HOM')]
    assert [(r['gc'], r['team']) for r in team_highs.at(rows, 'away')] == [(1, 'AWY')]
    assert team_highs.at(rows, 'all') == rows


# ── build_output ──

def test_ties_share_a_rank_newest_first_and_missing_figures_are_skipped():
    rows = (game(2001, 1, home_stats=dict(ast=30)) + game(2002, 2, home_stats=dict(ast=30)) +
            game(2003, 3, home_stats=dict(ast=20), away_stats=dict(ast=0)))
    out = build(rows)
    assert [(r['season'], r['value'], r['rank'], r['tied']) for r in out['all']['assists']] == \
        [(2002, 30, 1, True), (2001, 30, 1, True), (2003, 20, 3, False)]
    assert out['all']['blocks'] == []
    assert list(out) == ['generated', 'seasons', 'current_season', 'games_scanned', *team_highs.VENUES]
    assert all(list(out[v]) == list(game_highs.STATS) for v in team_highs.VENUES)


def test_a_row():
    rows = game(2003, 7, tp=134, op=124, ot=3, home_stats=dict(reb=40, pir=150))
    top = team_highs.build_output(rows, 2003, lambda season, gamecode: True)['all']['points'][0]
    assert top == {
        'rank': 1, 'tied': False, 'season': 2003, 'phase': 'RS', 'round': 4, 'gamecode': 7, 'team': 'HOM',
        'opp': 'AWY', 'home': True, 'won': True, 'final': '134-124', 'ot': 3,
        'line': {'points': 134, 'rebounds': 40, 'assists': None, 'threes': None, 'steals': None, 'blocks': None,
                 'pir': 150},
        'value': 134, 'season_label': '2003-04', 'has_replay': True}
    assert type(top['ot']) is int and top['home'] is True


def test_each_venue_ranks_its_own_rows():
    out = build(game(gc=1, tp=80, op=90) + game(gc=2, tp=100, op=95, ph='FF'))
    assert [r['value'] for r in out['all']['points']] == [100, 95, 90, 80]
    assert [r['value'] for r in out['home']['points']] == [80]
    assert [r['value'] for r in out['away']['points']] == [90]


def test_only_a_suproleague_game_has_a_comp():
    rows = (game(suproleague.SEASON, suproleague.AFTER + 1, tp=90) + game(suproleague.SEASON, 1) +
            game(suproleague.SEASON + 1, suproleague.AFTER + 1))
    found = {(r['season'], r['gamecode']): r.get('comp') for r in build(rows)['all']['points']}
    assert found == {(suproleague.SEASON, suproleague.AFTER + 1): suproleague.COMP, (suproleague.SEASON, 1): None,
                     (suproleague.SEASON + 1, suproleague.AFTER + 1): None}


def test_games_scanned_counts_games_not_team_rows():
    out = build(game(2001, 1) + game(2002, 1) + game(2002, 2))
    assert (out['games_scanned'], out['seasons']) == (3, [2001, 2002])


# ── club_bests ──

def test_a_clubs_best_is_the_earliest_on_a_tie():
    rows = (game(2003, 5, date='2003-12-01', home_stats=dict(ast=30)) +
            game(2002, 9, tp=85, op=84, ot=2, home_stats=dict(ast=30)) +
            game(2003, 6, date='2003-12-08', home_stats=dict(ast=29)))
    best = team_highs.club_bests(rows)['HOM']['all']['ast']
    assert best == {'v': 30, 'n': 2, 'season': 2002, 'gamecode': 9, 'date': '2002-11-01', 'opp': 'AWY', 'home': True,
                    'score': [85, 84], 'ot': 2}


def test_a_stat_without_a_figure_is_left_out():
    bests = team_highs.club_bests(game(gc=1, home_stats=dict(blk=0, ast=3)) + game(gc=2, home_stats=dict(blk=0)))
    assert set(bests) == {'HOM', 'AWY'}
    assert set(bests['HOM']['all']) == {'pts', 'ast'}
    assert set(bests['AWY']['all']) == {'pts'}
    assert bests['AWY']['home'] == {} and set(bests['AWY']['away']) == {'pts'}


def test_a_club_with_only_final_four_games():
    bests = team_highs.club_bests(game(ph='FF'))['HOM']
    assert bests['home'] == {} and bests['away'] == {} and bests['all']['pts']['v'] == 80


# ── build_team_highs.py ──

def test_the_file(tmp_path):
    finder(tmp_path, {2001: game(2001)})
    assert bth.main(['--data-dir', str(tmp_path)]) == 0
    path = tmp_path / 'current' / 'team_highs.json'
    d = json.loads(path.read_text(encoding='utf-8'))
    assert (d['games_scanned'], d['seasons'], d['current_season']) == (1, [2001, 2001], CURRENT_SEASON)
    path.write_text(json.dumps({**d, 'generated': '2000-01-01'}), encoding='utf-8')
    assert bth.main(['--data-dir', str(tmp_path)]) == 0
    assert json.loads(path.read_text(encoding='utf-8'))['generated'] == '2000-01-01'


def test_a_missing_season_writes_nothing(tmp_path, capsys):
    finder(tmp_path, {2001: game(2001)}, listed=[2001, 2002])
    out = tmp_path / 'out.json'
    assert bth.main(['--data-dir', str(tmp_path), '--out', str(out)]) == 1
    err = capsys.readouterr().err
    assert not out.exists() and err.startswith('build_team_highs: ') and '2002' in err and 'nothing written' in err


# ── the real files ──

DATA = os.path.join(os.path.dirname(__file__), '..', 'docs', 'data')


@pytest.fixture(scope='module')
def real():
    with open(os.path.join(DATA, 'current', 'team_highs.json'), encoding='utf-8') as f:
        return json.load(f)


@pytest.fixture(scope='module')
def finished():
    """The Finder's team rows of every season but the one being played."""
    return [r for r in team_highs.load(DATA) if r['season'] != CURRENT_SEASON]


def test_the_lists_are_the_top_of_the_finder_files(real, finished):
    """Without the season being played, whose Finder file can be newer than the committed lists."""
    for venue in team_highs.VENUES:
        rows_at = team_highs.at(finished, venue)
        for stat, col in team_highs.COLUMNS.items():
            listed = real[venue][stat]
            assert len(listed) == 25, (venue, stat)
            rows = [r for r in listed if r['season'] != CURRENT_SEASON]
            top = rank_by([{**r, 'gamecode': r['gc'], 'value': r[col]} for r in rows_at
                           if r[col] is not None], 'value', limit=len(rows))
            assert [(r['season'], r['gamecode'], r['team'], r['value']) for r in rows] == \
                [(r['season'], r['gamecode'], r['team'], r['value']) for r in top], (venue, stat)
            assert listed[0]['value'] >= max(r[col] for r in rows_at if r[col] is not None), (venue, stat)


def test_the_replay_links_of_finished_seasons_have_their_files(real):
    rows = [r for venue in team_highs.VENUES for listed in real[venue].values() for r in listed
            if r['season'] in COMPLETED_SEASONS and r['has_replay']]
    assert rows
    for r in rows:
        assert os.path.exists(os.path.join(DATA, str(r['season']), f"{r['gamecode']}.json")), r


def test_known_records(real):
    """Finished seasons."""
    assert any((r['value'], r['team'], r['opp'], r['season']) == (41, 'PAU', 'CTU', 1993)
               for r in real['all']['assists'])
    assert any((r['value'], r['team'], r['opp'], r['season'], r['ot']) == (134, 'BAR', 'BAS', 2025, 3)
               for r in real['all']['points'])
