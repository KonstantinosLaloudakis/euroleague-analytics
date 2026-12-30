"""The SuproLeague in the player files: careers, records, Game Highs and the Game Finder's data."""
import json

import pandas as pd
import pytest

import build_game_highs
import fiba_files
import game_highs
import player_games
import suproleague
from build_player_pages import build
from fetch_player_career_stats import normalize_name
from page_data import DATA_DIR
from player_pages import records_rankings, season_count

S = suproleague.SEASON


# ── the committed files (2000-01 is over, so these numbers cannot move) ──────

def _data(*path):
    with open('/'.join((DATA_DIR.replace('\\', '/'),) + path), encoding='utf-8') as f:
        return json.load(f)


def _columns(file):
    return dict(zip(file['cols'], file['data']))


def test_bodiroga_career():
    player = _data('careers', 'APN.json')
    rows = [s for s in player['seasons'] if s['season_code'] == f'E{S}']
    assert [(s['comp'], s['team_code'], s['gp'], s['pir']) for s in rows] == [('S', 'PAN', 24, None)]
    log = _data('players', 'APN.json')
    games = [dict(zip(log['cols'], r)) for r in log['seasons'][str(S)]]
    assert sum(g['pts'] for g in games if g['gc'] > suproleague.AFTER) == 427
    assert rows[0]['ppg'] == round(427 / 24, 1)
    assert player['career']['total_pts'] == round(sum(s['tot']['ppg'] if 'tot' in s else s['ppg'] * s['gp']
                                                     for s in player['seasons']), 1)


def test_brkic_has_a_row_in_each_competition():
    player = _data('careers', 'AEV.json')
    rows = [s for s in player['seasons'] if s['season_code'] == f'E{S}']
    assert [(s.get('comp'), s['team_code'], s['gp']) for s in rows] == [('S', 'PAR', 1), (None, 'BUD', 4)]
    assert season_count(player['seasons']) == len(player['seasons']) - 1
    entry = next(p for p in _data('current', 'search_index.json')['players'] if p['c'] == 'AEV')
    assert entry['s'] == season_count(player['seasons'])


def test_no_missing_value_is_written_as_zero():
    after = suproleague.AFTER
    finder = _columns(_data('finder', f'{S}.json'))
    supro = [i for i, gc in enumerate(finder['gc']) if gc > after]
    assert len(supro) == len(suproleague.load('data_cache'))
    for col in ('pir', 'pm', 'st'):
        assert {finder[col][i] for i in supro} == {None}, col
    teams = _columns(_data('finder', 'teams', f'{S}.json'))
    supro = [i for i, gc in enumerate(teams['gc']) if gc > after]
    assert len(supro) == 2 * len(suproleague.games('data_cache'))
    assert {teams['pir'][i] for i in supro} == {None}
    siena = [i for i in supro if teams['team'][i] == 'SIE']
    for col in teams:
        if col in ('fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta', 'oreb', 'dreb', 'reb', 'ast', 'stl', 'tov', 'blk', 'pf'):
            assert {teams[col][i] for i in siena} == {None}, col
    assert all(teams['pf'][i] != 0 and teams['tp'][i] > 0 for i in supro)
    for code in set(suproleague.load('data_cache')['player_id']):
        log = _data('players', f'{code}.json')
        for row in log['seasons'][str(S)]:
            g = dict(zip(log['cols'], row))
            if g['gc'] > after:
                assert (g['pir'], g['pm'], g['st']) == (None, None, None), code
        for s in _data('careers', f'{code}.json')['seasons']:
            if s.get('comp') == 'S':
                assert s['pir'] is None, code


def test_overtime_of_the_broken_games_comes_from_the_file():
    teams = _columns(_data('finder', 'teams', f'{S}.json'))
    ot = {gc: o for gc, o in zip(teams['gc'], teams['ot'])}
    broken = {g['fiba']: (g['gamecode'], g['ot']) for g in suproleague.games('data_cache') if g['fiba'] in (3243, 3252, 3392)}
    assert [broken[f][1] for f in (3243, 3252, 3392)] == [1, 0, 0]
    assert all(ot[gc] == o for gc, o in broken.values())
    finder = _columns(_data('finder', f'{S}.json'))
    codes = {gc for gc, _ in broken.values()}
    assert {s for gc, s in zip(finder['gc'], finder['sec']) if gc in codes} == {None}


def test_21_rebounds_are_on_the_list():
    rows = [r for r in _data('current', 'game_highs.json')['rebounds'] if r['player'] == 'APD' and r['season'] == S]
    assert [(r['value'], r['comp'], r['line']['pir']) for r in rows][:1] == [(21, 'S', None)]
    assert all(r.get('comp') != 'S' for r in _data('current', 'game_highs.json')['pir'])


def test_records_name_the_players_with_a_supro_season():
    records = _data('current', 'records.json')
    assert records['suproleague'] and set(records['suproleague']) <= set(records['players'])
    for code in records['players']:
        has = any(s.get('comp') == 'S' for s in _data('careers', f'{code}.json')['seasons'])
        assert has == (code in records['suproleague']), code


# ── made-up data ─────────────────────────────────────────────────────────────

def _row(**kw):
    base = dict(season=S, gamecode=1, date=f'{S}-11-01', phase='RS', round=1, team='PAN', opp='BAR', home=True,
                won=True, team_pts=80, opp_pts=70, player_id='P1', player_name='DOE, JOHN', starter=True,
                minutes=20.5, pts=10, fg2m=3, fg2a=4, fg3m=0, fg3a=0, ftm=4, fta=4, oreb=1, dreb=2, reb=3, ast=2,
                stl=1, tov=1, blk=0, blk_against=0, pf=2, fd=1, pir=12, plus_minus=5)
    base.update(kw)
    return base


def _supro_row(**kw):
    return _row(**{**dict(gamecode=1001, team='TEL', opp='SIE', starter=None, blk_against=None, fd=None, pir=None,
                          plus_minus=None), **kw})


def _write_supro(cache, rows, people):
    folder = cache / suproleague.FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    codes = sorted({r['gamecode'] for r in rows})
    games = [dict(gamecode=gc, fiba=gc, date=f'{S}-12-0{i + 1}', phase='RS', round=i + 1, home='TEL', away='SIE',
                  score=[80, 70], ot=0, group='A') for i, gc in enumerate(codes)]
    (folder / 'games.json').write_text(json.dumps(games), encoding='utf-8')
    pd.DataFrame(rows, columns=player_games.COLUMNS).to_csv(folder / 'player_games.csv', index=False)
    (folder / 'people.json').write_text(json.dumps(
        {code: dict(fiba=1, name=name, born=None, known=known) for code, name, known in people}), encoding='utf-8')


LEAGUE = [_row(), _row(player_id='P2', player_name='ROE, RICHARD', team='BAR', opp='PAN')]
SUPRO_ROWS = [
    _supro_row(date=f'{S}-12-01'),                                                  # P1, known: a second 2000-01 row
    _supro_row(player_id='F7', player_name='DOE, JOHN', pts=20, ftm=14, fta=14),    # a namesake, new
    _supro_row(player_id='F8', player_name='NEW, MAN', minutes=None, pf=None),
    _supro_row(gamecode=1002, player_id='F8', player_name='NEW, MAN', minutes=30.0, pf=None),
]
PEOPLE = [('P1', 'DOE, JOHN', True), ('F7', 'DOE, JOHN', False), ('F8', 'NEW, MAN', False)]


def _build(root, supro):
    cache = root / 'cache'
    cache.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(LEAGUE, columns=player_games.COLUMNS).to_csv(cache / f'player_games_{S}.csv', index=False)
    if supro:
        _write_supro(cache, SUPRO_ROWS, PEOPLE)
    career = root / 'career.json'
    career.write_text(json.dumps({'index': [], 'players': {}}), encoding='utf-8')
    report = build(players_dir=str(root / 'players'), career_path=str(career), index_path=str(root / 'index.json'),
                   csv_glob=str(cache / 'player_games_*.csv'), schedule_loader=lambda s: [],
                   search_path=str(root / 'search.json'), required_seasons=[S], finder_dir=str(root / 'finder'),
                   careers_dir=str(root / 'careers'), records_path=str(root / 'records.json'),
                   totals_loader=lambda s: {})
    assert not report['error']
    return report


def _read(root, name):
    return json.loads((root / name).read_text(encoding='utf-8'))


@pytest.fixture
def both(tmp_path):
    _build(tmp_path / 'with', True)
    _build(tmp_path / 'without', False)
    return tmp_path / 'with', tmp_path / 'without'


def test_new_player_with_a_name_already_on_the_site(both):
    root, _ = both
    assert _read(root, 'players/F7.json')['seasons'][str(S)][0][0] == 1001
    index = _read(root, 'index.json')
    assert index[normalize_name('DOE, JOHN')] == 'P1' and index['#F7'] == 'F7'
    assert index[normalize_name('NEW, MAN')] == 'F8'
    assert [len(_read(root, f'careers/{c}.json')['seasons']) for c in ('P1', 'F7')] == [2, 1]


def test_a_supro_row_and_its_averages(both):
    root, _ = both
    rows = _read(root, 'careers/P1.json')['seasons']
    assert [(s['season_code'], s.get('comp'), s['team_code'], s['pir']) for s in rows] == [
        (f'E{S}', 'S', 'TEL', None), (f'E{S}', None, 'PAN', 12.0)]
    career = _read(root, 'careers/P1.json')['career']
    assert (career['gp'], career['pir']) == (2, 12.0)          # the average leaves the season without PIR out
    assert _read(root, 'careers/F8.json')['career']['pir'] is None
    assert [p['s'] for p in _read(root, 'search.json')['players'] if p['c'] == 'P1'] == [1]
    teams = _columns(_read(root, f'finder/teams/{S}.json'))
    at = {(gc, team): i for i, (gc, team) in enumerate(zip(teams['gc'], teams['team']))}
    assert teams['pir'][at[1001, 'TEL']] is None and teams['tp'][at[1001, 'TEL']] == 80
    assert teams['reb'][at[1001, 'TEL']] == 9 and teams['pf'][at[1002, 'TEL']] is None
    assert teams['reb'][at[1, 'PAN']] == 3 and teams['pir'][at[1, 'PAN']] == 12


def test_minutes_average_leaves_out_the_broken_games(both):
    root, _ = both
    finder = _columns(_read(root, f'finder/{S}.json'))
    assert [s for p, s in zip(finder['p'], finder['sec']) if p == 'F8'] == [None, 1800]


def test_build_without_the_folder(both):
    root, plain = both
    for path in plain.rglob('*.json'):
        text = path.read_text(encoding='utf-8')
        assert '"comp"' not in text and '"suproleague"' not in text and 'F7' not in text and 'F8' not in text, path.name
    for name in ('players/P2.json', 'careers/P2.json'):
        assert (plain / name).read_bytes() == (root / name).read_bytes(), name


def test_season_count_takes_two_competitions_of_one_season_for_one():
    a, b = {'season_code': 'E2000'}, {'season_code': 'E2000', 'comp': 'S'}
    assert season_count([b, a]) == 1 and season_count([b]) == 1 and season_count([a, dict(a)]) == 2


def test_records_mark_supro_seasons():
    def season(code, ppg, **kw):
        return dict(season=f'{code[1:]}-0', season_code=code, team_code='PAN', team_name='P', gp=20, ppg=ppg, rpg=1.0, apg=1.0,
                    spg=1.0, pir=None, **kw)
    players = {'A': {'name': 'A', 'career': {'gp': 20, 'total_pts': 400.0}, 'seasons': [season('E2000', 20.0, comp='S')]},
               'B': {'name': 'B', 'career': {'gp': 20, 'total_pts': 200.0}, 'seasons': [season('E2001', 10.0)]}}
    out = records_rankings(players)
    assert out['suproleague'] == ['A']
    assert out['season']['scoring'] == [['A', '2000-0', 'PAN', 'P', 20, 20.0, 'S'], ['B', '2001-0', 'PAN', 'P', 20, 10.0]]
    assert 'suproleague' not in records_rankings({'B': players['B']})


def test_highs_rank_supro_games():
    league = pd.DataFrame(LEAGUE, columns=player_games.COLUMNS).astype(player_games.DTYPES)
    supro = pd.DataFrame(SUPRO_ROWS, columns=player_games.COLUMNS).astype(fiba_files.DTYPES)
    supro['ot'] = 1
    lines = game_highs.lines(league) + game_highs.lines(supro, comp='S')
    out = game_highs.build_output(lines, S + 1, lambda s, gc: False)
    assert [(r['player'], r['value'], r.get('comp'), r['ot']) for r in out['points'][:2]] == [
        ('F7', 20, 'S', True), ('F8', 10, 'S', True)]
    assert {r.get('comp') for r in out['pir']} == {None} and len(out['pir']) == 2
    assert out['points'][0]['line']['pir'] is None and out['games_scanned'] == 3


def test_build_game_highs_reads_the_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(build_game_highs, 'BOX_SEASONS', [S])
    monkeypatch.setattr(build_game_highs, 'CURRENT_SEASON', S + 1)
    cache = tmp_path / 'cache'
    cache.mkdir()
    pd.DataFrame(LEAGUE, columns=player_games.COLUMNS).to_csv(cache / f'player_games_{S}.csv', index=False)
    from tests.test_build_clubs import coach_file
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'data_cache').mkdir()
    coach_file(tmp_path, S)
    (tmp_path / 'data_cache' / f'coaches_{S}.json').replace(cache / f'coaches_{S}.json')
    args = ['--cache-dir', str(cache), '--data-dir', str(tmp_path / 'data'), '--out', str(tmp_path / 'highs.json')]
    assert build_game_highs.main(args) == 0
    assert 'comp' not in (tmp_path / 'highs.json').read_text(encoding='utf-8')
    _write_supro(cache, SUPRO_ROWS, PEOPLE)
    assert build_game_highs.main(args) == 0
    assert _read(tmp_path, 'highs.json')['points'][0]['player'] == 'F7'


def test_one_rule_tells_a_supro_game_for_one_row_and_for_a_table():
    table = pd.DataFrame({'season': [S, S, S + 1], 'gamecode': [suproleague.AFTER, suproleague.AFTER + 1,
                                                              suproleague.AFTER + 1]})
    assert suproleague.supro_rows(table).tolist() == [False, True, False]
    assert [bool(suproleague.is_supro(s, gc)) for s, gc in zip(table['season'], table['gamecode'])] == [False, True, False]


def test_only_a_supro_row_may_lack_a_stat():
    league = pd.DataFrame([_row(pir=None)], columns=player_games.COLUMNS).astype(player_games.DTYPES)
    with pytest.raises((ValueError, TypeError)):
        game_highs.lines(league)


def test_the_games_beside_a_career_pir_are_those_that_have_it():
    def season(code, gp, pir, **kw):
        return dict(season=f'{code[1:]}-0', season_code=code, team_code='PAN', team_name='P', gp=gp, ppg=1.0, rpg=1.0,
                    apg=1.0, spg=1.0, pir=pir, fg2_pct=50.0, **kw)

    def player(*seasons, pir):
        return {'name': 'X', 'seasons': list(seasons),
                'career': {'gp': sum(s['gp'] for s in seasons), 'pir': pir, 'fg2_pct': 50.0}}
    players = {'A': player(season('E2000', 30, None, comp='S'), season('E2001', 80, 10.0), pir=10.0),
               'B': player(season('E2001', 110, 9.0), pir=9.0)}
    lists = records_rankings(players)['career']
    assert lists['0']['efficiency']['career'] == [['A', 10.0, 80], ['B', 9.0]]
    assert lists['100']['efficiency']['career'] == [['B', 9.0]]          # 100 games with a PIR
    assert lists['100']['efficiency']['avg'] == [['A', 50.0], ['B', 50.0]]   # 2P%: every game counts


def test_the_committed_career_pir_list_counts_games_with_pir():
    records = _data('current', 'records.json')
    for minimum, lists in records['career'].items():
        for code, _, *gp in lists['efficiency']['career']:
            seasons = _data('careers', f'{code}.json')['seasons']
            have = sum(s['gp'] for s in seasons if s['pir'] is not None)
            assert (gp[0] if gp else records['players'][code][2]) == have >= int(minimum), code
