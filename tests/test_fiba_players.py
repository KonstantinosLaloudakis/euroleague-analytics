"""FIBA's seasons (before 2000-01) in the player files: careers, records, Game Highs and the Game Finder's data."""
import glob
import json
import os
import re

import pandas as pd
import pytest

import build_game_highs
import fiba_files
import fiba_seasons
import player_games
import transfer_clubs
from build_player_pages import build
from fetch_player_career_stats import career_summary, normalize_name
from page_data import DATA_DIR
from player_pages import box_season_row, records_rankings
from season_config import FIBA_SEASONS, FIRST_BOX_SEASON, FIRST_SEASON

OLD = {f'E{s}' for s in FIBA_SEASONS}


# ── the committed files (these seasons are over, so their numbers cannot move) ──

def _data(*path):
    with open(os.path.join(DATA_DIR, *path), encoding='utf-8') as f:
        return json.load(f)


def _games(code):
    log = _data('players', f'{code}.json')
    return {int(s): [dict(zip(log['cols'], r)) for r in rows] for s, rows in log['seasons'].items()}


@pytest.fixture(scope='module')
def careers():
    """code -> career of every player with a season of FIBA's."""
    codes = sorted(set(fiba_seasons.load('data_cache', usecols=['player_id'])['player_id']))
    return {code: _data('careers', f'{code}.json') for code in codes}


def test_careers(careers):
    arlauckas = careers['F105071']
    old = [s for s in arlauckas['seasons'] if s['season_code'] in OLD]
    assert (sum(s['gp'] for s in old), sum(len(v) for y, v in _games('F105071').items() if y < FIRST_BOX_SEASON)) == (62, 62)
    assert arlauckas['career']['total_pts'] == pytest.approx(1293, abs=1)
    first = careers['ADG']['seasons'][-1]
    assert (first['season_code'], first['gp'], sum(g['pts'] for g in _games('ADG')[1999])) == ('E1999', 22, 300)
    bodiroga = [(s['season_code'], s.get('comp')) for s in careers['APN']['seasons']]
    assert {('E1997', None), ('E1998', None), ('E1999', None), ('E2000', 'S')} <= set(bodiroga)


def test_career_totals_equal_the_games(careers):
    totals = {'total_pts': 'pts', 'total_reb': 'reb', 'total_ast': 'ast', 'total_stl': 'stl'}
    for code, player in careers.items():
        rows = [s for s in player['seasons'] if s['season_code'] in OLD]
        games = [g for y, v in _games(code).items() if y < FIRST_BOX_SEASON for g in v]
        summary = career_summary(rows)
        for total, col in totals.items():
            have = [g[col] for g in games if g[col] is not None]
            assert summary[total] == (sum(have) if have else None), (code, total)
            if len(rows) == len(player['seasons']):     # of FIBA's seasons alone: the card adds up his games
                assert player['career'][total] == summary[total], (code, total)
        assert player['career'] == career_summary(player['seasons']), code


def test_a_club_carries_its_plain_name(careers):
    for code, player in careers.items():
        for s in player['seasons']:
            if s['season_code'] in OLD:
                plain = ' / '.join(map(transfer_clubs.team_name, s['team_code'].split(';')))
                assert s['team_name'] == plain, (code, s['season_code'])
    for row in _data('current', 'records.json')['season']['scoring']:
        if int(row[1][:4]) < FIRST_BOX_SEASON:
            assert row[3] == ' / '.join(map(transfer_clubs.team_name, row[2].split(';'))), row


def test_a_season_row_says_how_many_games_have_a_figure(careers):
    cols = {'ppg': 'pts', 'rpg': 'reb', 'oreb': 'oreb', 'dreb': 'dreb', 'apg': 'ast', 'spg': 'stl', 'tpg': 'tov',
            'fg2_made': 'fg2m'}
    for code, player in careers.items():
        games = _games(code)
        for s in player['seasons']:
            if s['season_code'] not in OLD:
                assert 'have' not in s, code
                continue
            mine = games[int(s['season_code'][1:])]
            for key, col in cols.items():
                n = sum(g[col] is not None for g in mine)
                assert (s[key] is None) == (n == 0), (code, key)
                assert s.get('have', {}).get(key) == (n if 0 < n < s['gp'] else None), (code, s['season_code'], key)


def test_a_new_player_does_not_take_a_name():
    index = _data('current', 'player_index.json')
    assert index['POPOVIC, PETAR'] == '007398' and index['#F109119'] == 'F109119'


def test_the_seven_players_without_a_page_have_one():
    index = _data('current', 'search_index.json')
    listed = {p['c'] for p in index['players']}
    for code in ('AYF', 'BZY', 'BZK', 'ANV', 'AOR', 'BPA', 'AGN'):
        assert code in listed and os.path.exists(os.path.join(DATA_DIR, 'careers', f'{code}.json')), code


def test_no_zero_for_missing(careers):
    for code, player in careers.items():
        for s in player['seasons']:
            if s['season_code'] in OLD:
                assert (s['pir'], s['bpg']) == (None, None), code
        for year, rows in _games(code).items():
            if year < FIRST_BOX_SEASON:
                assert all((g['pir'], g['pm'], g['blk'], g['st']) == (None, None, None, None) for g in rows), code
    for season in FIBA_SEASONS:
        for path in (('finder', f'{season}.json'), ('finder', 'teams', f'{season}.json')):
            file = _data(*path)
            columns = dict(zip(file['cols'], file['data']))
            for col in ('pir', 'pm', 'blk', 'st'):
                assert set(columns.get(col, [None])) == {None}, (path, col)


def test_finder_team_files_of_the_nineties():
    games = fiba_seasons.games('data_cache')
    for season in FIBA_SEASONS:
        file = _data('finder', 'teams', f'{season}.json')
        columns = dict(zip(file['cols'], file['data']))
        assert len(columns['gc']) == 2 * sum(g['season'] == season for g in games), season    # Partizan's two too
        short = {club for year, club in fiba_seasons.INCOMPLETE if year == season}
        for i, team in enumerate(columns['team']):
            assert columns['tp'][i] > 0
            if team in short:
                assert (columns['reb'][i], columns['ast'][i], columns['fg2m'][i]) == (None, None, None), (season, team)
        assert all(0 not in columns[c] for c in ('reb', 'ast', 'stl', 'tov', 'pf')), season
    index = _data('finder', 'index.json')
    assert index['seasons'][:len(FIBA_SEASONS)] == list(FIBA_SEASONS)
    assert {int(s): set(c) for s, c in index['incomplete'].items()} == {
        year: {c for y, c in fiba_seasons.INCOMPLETE if y == year} for year, _ in fiba_seasons.INCOMPLETE}


def test_highs():
    highs = _data('current', 'game_highs.json')
    # a later season's game can pass these, so only the lines of FIBA's seasons are read
    old = {stat: [r for r in highs[stat] if r['season'] < FIRST_BOX_SEASON] for stat in ('points', 'rebounds', 'steals')}
    top = old['points'][0]
    assert (top['player'], top['value'], top['season'], top['line']['pir']) == ('F105071', 63, 1995, None)
    assert [r['value'] for r in old['rebounds'][:2]] == [24, 24] and old['rebounds'][2]['value'] < 24
    assert {r['player_name'].split(',')[0] for r in old['rebounds'][:2]} == {'SABONIS', 'BINION'}
    assert [r['value'] for r in old['steals'][:2]] == [11, 10]
    assert [r['player_name'].split(',')[0] for r in old['steals'][:2]] == ['WEBB', 'PAPADAKOS']
    assert all(r['season'] >= FIRST_BOX_SEASON for stat in ('pir', 'blocks') for r in highs[stat])
    assert highs['seasons'][0] == FIBA_SEASONS[0]


def test_records_reach_back():
    assert _data('current', 'records.json')['first_season'] == FIBA_SEASONS[0]


# ── made-up data ─────────────────────────────────────────────────────────────

def _row(**kw):
    base = dict(season=FIRST_BOX_SEASON, gamecode=1, date=f'{FIRST_BOX_SEASON}-11-01', phase='RS', round=1, team='PAN',
                opp='BAR', home=True, won=True, team_pts=80, opp_pts=70, player_id='P1', player_name='DOE, JOHN',
                starter=True, minutes=20.5, pts=10, fg2m=3, fg2a=4, fg3m=0, fg3a=0, ftm=4, fta=4, oreb=1, dreb=2,
                reb=3, ast=2, stl=1, tov=1, blk=0, blk_against=0, pf=2, fd=1, pir=12, plus_minus=5)
    base.update(kw)
    return base


OLD_SEASON = FIBA_SEASONS[-1]


def _old_row(**kw):
    return _row(**{**dict(season=OLD_SEASON, date=f'{OLD_SEASON}-11-01', starter=None, blk=None, blk_against=None,
                          fd=None, pir=None, plus_minus=None), **kw})


def _frame(rows):
    return pd.DataFrame(rows, columns=player_games.COLUMNS).astype(fiba_files.DTYPES)


def test_have_is_written_only_where_games_miss():
    for season, comp in ((OLD_SEASON, None), (OLD_SEASON, 'S'), (FIRST_BOX_SEASON, None)):
        whole = box_season_row(_frame([_row(season=season), _row(season=season, gamecode=2)]), season, {}, comp=comp)
        assert 'have' not in whole, (season, comp)
    rows = [_old_row(), _old_row(gamecode=2, reb=None, ast=None, stl=None, fg2m=None, fg2a=None),
            _old_row(gamecode=3, reb=8, ast=None, stl=None)]
    row = box_season_row(_frame(rows), OLD_SEASON, {})
    assert row['have'] == {'rpg': 2, 'apg': 1, 'spg': 1, 'fg2_made': 2, 'fg2_att': 2}
    assert (row['rpg'], row['apg'], row['pir'], row['bpg']) == (5.5, 2.0, None, None)
    assert row['tot'] == {'ppg': 30, 'rpg': 11, 'oreb': 3, 'dreb': 6, 'apg': 2, 'spg': 1, 'tpg': 3, 'fg2_made': 6,
                          'fg2_att': 8, 'fg3_made': 0, 'fg3_att': 0, 'ft_made': 12, 'ft_att': 12}
    assert box_season_row(_frame([_old_row(stl=None)]), OLD_SEASON, {})['tot'] == {
        'ppg': 10, 'rpg': 3, 'oreb': 1, 'dreb': 2, 'apg': 2, 'tpg': 1, 'fg2_made': 3, 'fg2_att': 4, 'fg3_made': 0,
        'fg3_att': 0, 'ft_made': 4, 'ft_att': 4}
    career = career_summary([row])
    assert (career['total_reb'], career['total_ast'], career['total_pts']) == (11.0, 2.0, 30.0)
    assert (career['rpg'], career['fg2_pct'], career['pir'], career['bpg']) == (5.5, 75.0, None, None)
    for season in (FIRST_BOX_SEASON, FIRST_BOX_SEASON + 10):
        league = box_season_row(_frame([_row(season=season), _row(season=season, reb=None)]), season, {})
        assert league['have'] == {'rpg': 1} and league['tot']['ppg'] == 20
    supro = box_season_row(_frame(rows), OLD_SEASON, {}, comp='S')
    assert supro['have'] == row['have'] and supro['tot'] == row['tot']


@pytest.mark.parametrize('season, comp', [(OLD_SEASON, 'S'), (FIRST_BOX_SEASON, None), (FIRST_BOX_SEASON + 10, None)])
def test_a_box_row_of_any_season_divides_by_the_games_with_the_figure(season, comp):
    rows = [_row(season=season), _row(season=season, gamecode=2, reb=None)]
    row = box_season_row(_frame(rows), season, {}, comp=comp)
    assert (row['rpg'], career_summary([row])['rpg']) == (3.0, 3.0)        # not 1.5


def test_a_total_is_the_sum_of_the_games_not_of_rounded_averages():
    rows = [_old_row(gamecode=n, ast=2 if n <= 3 else 1) for n in range(1, 26)]     # 28 assists, 1.12 a game
    row = box_season_row(_frame(rows), OLD_SEASON, {})
    assert (row['apg'], career_summary([row])['total_ast']) == (1.1, 28)


def test_career_percentages_count_only_what_the_games_have():
    rows = [_old_row(fg2m=1, fg2a=1), _old_row(gamecode=2, fg2m=2, fg2a=6, ftm=None, fta=None),
            _old_row(gamecode=3, fg2m=None, fg2a=None, ftm=1, fta=3)]
    career = career_summary([box_season_row(_frame(rows), OLD_SEASON, {})])
    assert (career['fg2_pct'], career['ft_pct']) == (42.9, 71.4)        # 3 of 7 and 5 of 7


def test_a_career_average_counts_the_games_that_have_the_figure():
    first = [_old_row(season=OLD_SEASON - 1, gamecode=n, reb=reb) for n, reb in enumerate((1, 1, 0, None), 1)]
    second = [_old_row(gamecode=n, reb=reb) for n, reb in enumerate((3, None), 1)]
    rows = [box_season_row(_frame(r), season, {}) for r, season in ((second, OLD_SEASON), (first, OLD_SEASON - 1))]
    assert [r['rpg'] for r in rows] == [3.0, 0.7]
    career = career_summary(rows)
    assert career['rpg'] == 1.2        # 5 in the 4 games with rebounds; the rounded rows give 1.3, all 6 games 0.8
    assert (career['bpg'], career['pir']) == (None, None)


def test_a_total_nobody_counted_is_not_zero():
    row = box_season_row(_frame([_old_row(stl=None)]), OLD_SEASON, {})
    assert career_summary([row])['total_stl'] is None


def test_record_averages_count_the_games_with_the_figure():
    def season(code, gp, spg, **kw):
        return dict(season=f'{code[1:]}-0', season_code=code, team_code='PAN', team_name='P', gp=gp, ppg=1.0, rpg=1.0,
                    apg=1.0, spg=spg, pir=None, fg2_pct=50.0, **kw)

    def player(*seasons):
        return {'name': 'X', 'seasons': list(seasons), 'career': career_summary([
            {**s, **dict.fromkeys(('oreb', 'dreb', 'bpg', 'tpg', 'fg3_pct', 'ft_pct', 'fg2_made', 'fg2_att',
                                   'fg3_made', 'fg3_att', 'ft_made', 'ft_att'))} for s in seasons])}
    players = {'A': player(season('E1999', 120, 3.0, have={'spg': 20})),
               'B': player(season('E2001', 110, 1.0))}
    out = records_rankings(players)
    assert out['career']['100']['defense']['avg'] == [['B', 1.0]]
    assert out['career']['0']['defense']['avg'] == [['A', 3.0, 20], ['B', 1.0]]
    assert out['career']['100']['defense']['career'] == [['B', 110], ['A', 60]]
    assert out['season']['defense'] == [['A', '1999-0', 'PAN', 'P', 20, 3.0], ['B', '2001-0', 'PAN', 'P', 110, 1.0]]


def _write_fiba(cache, rows, people, games):
    folder = cache / fiba_seasons.FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'games.json').write_text(json.dumps(games), encoding='utf-8')
    pd.DataFrame(rows, columns=player_games.COLUMNS).to_csv(folder / 'player_games.csv', index=False)
    (folder / 'people.json').write_text(json.dumps(
        {code: dict(fiba=1, name=name, born=None, known=known) for code, name, known in people}), encoding='utf-8')


def _game(gamecode, home='PAN', away='BAR'):
    return dict(season=OLD_SEASON, gamecode=gamecode, fiba=gamecode, date=f'{OLD_SEASON}-11-0{gamecode}', phase='RS',
                round=gamecode, home=home, away=away, score=[80, 70], ot=0, group='A')


LEAGUE = [_row(), _row(player_id='P2', player_name='ROE, RICHARD', team='BAR', opp='PAN', home=False, won=False,
                        team_pts=70, opp_pts=80)]
OLD_ROWS = [
    _old_row(),                                                         # P1 has a page: an earlier season
    _old_row(player_id='F7', player_name='ROE, RICHARD', pts=40),       # a namesake, new
    _old_row(player_id='F8', player_name='NEW, MAN', pts=20),
    _old_row(player_id='F8', player_name='NEW, MAN', team='BAR', opp='PAN', gamecode=2),
]
PLACEHOLDERS = [_old_row(gamecode=3, team=t, opp=o, home=h, won=h, team_pts=p, opp_pts=q, player_id=None,
                         player_name=None, minutes=None, **dict.fromkeys(
                             ('pts', 'fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta', 'oreb', 'dreb', 'reb', 'ast', 'stl',
                              'tov', 'pf')))
                for t, o, h, p, q in (('PAN', 'BAR', True, 80, 70), ('BAR', 'PAN', False, 70, 80))]
PEOPLE = [('P1', 'DOE, JOHN', True), ('F7', 'ROE, RICHARD', False), ('F8', 'NEW, MAN', False)]


def _build(root, old, players=None):
    cache = root / 'cache'
    cache.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(LEAGUE, columns=player_games.COLUMNS).to_csv(cache / f'player_games_{FIRST_BOX_SEASON}.csv',
                                                              index=False)
    if old:
        _write_fiba(cache, OLD_ROWS + PLACEHOLDERS, PEOPLE, [_game(1), _game(2, 'BAR', 'PAN'), _game(3)])
    career = root / 'career.json'
    career.write_text(json.dumps({'index': [], 'players': players or {}}), encoding='utf-8')
    report = build(players_dir=str(root / 'players'), career_path=str(career), index_path=str(root / 'index.json'),
                   csv_glob=str(cache / 'player_games_*.csv'), schedule_loader=lambda s: [],
                   search_path=str(root / 'search.json'), required_seasons=[FIRST_BOX_SEASON],
                   finder_dir=str(root / 'finder'), careers_dir=str(root / 'careers'),
                   records_path=str(root / 'records.json'), totals_loader=lambda s: {})
    assert not report['error'] and not report['summed_games'].get(OLD_SEASON)
    return report


def _read(root, name):
    return json.loads((root / name).read_text(encoding='utf-8'))


def test_build_with_the_folder(tmp_path):
    _build(tmp_path, True)
    index = _read(tmp_path, 'index.json')
    assert index[normalize_name('ROE, RICHARD')] == 'P2' and index['#F7'] == 'F7'
    assert index[normalize_name('NEW, MAN')] == 'F8'
    assert [s['season_code'] for s in _read(tmp_path, 'careers/P1.json')['seasons']] == [
        f'E{FIRST_BOX_SEASON}', f'E{OLD_SEASON}']
    teams = _read(tmp_path, f'finder/teams/{OLD_SEASON}.json')
    columns = dict(zip(teams['cols'], teams['data']))
    at = {(gc, team): i for i, (gc, team) in enumerate(zip(columns['gc'], columns['team']))}
    assert columns['tp'][at[3, 'PAN']] == 80 and columns['reb'][at[3, 'PAN']] is None
    assert columns['reb'][at[1, 'PAN']] == 9 and columns['blk'][at[1, 'PAN']] is None
    finder = _read(tmp_path, f'finder/{OLD_SEASON}.json')
    assert len(finder['data'][0]) == len(OLD_ROWS)


def test_build_names_a_club_of_fibas_seasons_without_its_sponsor(tmp_path):
    later = box_season_row(_frame([_row(season=FIRST_SEASON)]), FIRST_SEASON, {'PAN': 'Panathinaikos Sponsor Athens'})
    del later['source']                                     # a row of the league's season stats
    _build(tmp_path, True, {'P1': {'name': 'DOE, JOHN', 'seasons': [later], 'career': career_summary([later])}})
    names = {s['season_code']: s['team_name'] for s in _read(tmp_path, 'careers/P1.json')['seasons']}
    assert names[f'E{OLD_SEASON}'] == 'Panathinaikos'
    assert names[f'E{FIRST_BOX_SEASON}'] == names[f'E{FIRST_SEASON}'] == 'Panathinaikos Sponsor Athens'


def test_build_without_the_folder(tmp_path):
    _build(tmp_path, False)
    for path in tmp_path.rglob('*.json'):
        text = path.read_text(encoding='utf-8')
        assert '"have"' not in text and '"incomplete"' not in text, path.name
        assert not re.search(r'"E1\d{3}"|F7|F8', text), path.name
    assert _read(tmp_path, 'finder/index.json')['seasons'] == [FIRST_BOX_SEASON]


def test_build_game_highs_reads_the_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(build_game_highs, 'BOX_SEASONS', [FIRST_BOX_SEASON])
    monkeypatch.setattr(build_game_highs, 'CURRENT_SEASON', FIRST_BOX_SEASON + 1)
    cache = tmp_path / 'cache'
    cache.mkdir()
    pd.DataFrame(LEAGUE, columns=player_games.COLUMNS).to_csv(cache / f'player_games_{FIRST_BOX_SEASON}.csv',
                                                              index=False)
    from tests.test_build_clubs import coach_file
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'data_cache').mkdir()
    coach_file(tmp_path, FIRST_BOX_SEASON)
    (tmp_path / 'data_cache' / f'coaches_{FIRST_BOX_SEASON}.json').replace(cache / f'coaches_{FIRST_BOX_SEASON}.json')
    args = ['--cache-dir', str(cache), '--data-dir', str(tmp_path / 'data'), '--out', str(tmp_path / 'highs.json')]
    _write_fiba(cache, OLD_ROWS + PLACEHOLDERS, PEOPLE, [_game(1), _game(2, 'BAR', 'PAN'), _game(3)])
    assert build_game_highs.main(args) == 0
    top = _read(tmp_path, 'highs.json')['points'][0]
    assert (top['player'], top['value'], top['season']) == ('F7', 40, OLD_SEASON)
    assert (top['line']['pir'], top['line']['blocks'], 'comp' in top) == (None, None, False)
