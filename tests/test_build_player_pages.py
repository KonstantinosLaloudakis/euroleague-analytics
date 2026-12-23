import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

import clubs
import player_games
from build_player_pages import api_team_names, build, smart_title
from fetch_player_career_stats import normalize_name
from season_config import CURRENT_SEASON


def _g(**kw):
    base = dict(season=2008, gamecode=1, date='2008-10-20', phase='RS', round=1, team='IST', opp='BAR',
                home=True, won=True, team_pts=80, opp_pts=70, player_id='P1', player_name='DOE, JOHN',
                starter=True, minutes=20.5, pts=10, fg2m=3, fg2a=4, fg3m=0, fg3a=0, ftm=1, fta=2, oreb=1,
                dreb=2, reb=3, ast=2, stl=1, tov=1, blk=0, blk_against=0, pf=2, fd=1, pir=12, plus_minus=5)
    base.update(kw)
    return base


SCHEDULE = [{'homecode': 'IST', 'hometeam': 'ANADOLU EFES ISTANBUL', 'awaycode': 'BAR', 'awayteam': 'FC BARCELONA'}]


def _setup(tmp_path, rows):
    cache = tmp_path / 'cache'
    cache.mkdir(exist_ok=True)
    pd.DataFrame([_g(**r) for r in rows], columns=player_games.COLUMNS).to_csv(
        cache / 'player_games_2008.csv', index=False)
    career = tmp_path / 'career.json'
    if not career.exists():
        career.write_text(json.dumps({
            'index': [{'code': 'P1', 'name': 'DOE, JOHN', 'current_team': 'IST', 'seasons': 1}],
            'players': {'P1': {'name': 'DOE, JOHN', 'image': None, 'position': '', 'nationality': '',
                               'seasons': [{'season': '2007-08', 'season_code': 'E2007', 'team_code': 'IST',
                                            'team_name': 'X', 'gp': 1, 'ppg': 1.0, 'rpg': 1.0,
                                            'oreb': 0.0, 'dreb': 0.0, 'apg': 1.0, 'spg': 0.0, 'bpg': 0.0,
                                            'tpg': 0.0, 'fg2_pct': None, 'fg3_pct': None, 'ft_pct': None,
                                            'pir': 1.0, 'fg2_made': 0.0, 'fg2_att': 0.0, 'fg3_made': 0.0,
                                            'fg3_att': 0.0, 'ft_made': 0.0, 'ft_att': 0.0}], 'career': {}}}}),
                          encoding='utf-8')
    return dict(players_dir=str(tmp_path / 'players'), career_path=str(career),
                index_path=str(tmp_path / 'index.json'), csv_glob=str(cache / 'player_games_*.csv'),
                schedule_loader=lambda s: SCHEDULE, search_path=str(tmp_path / 'search.json'),
                required_seasons=[2008], finder_dir=str(tmp_path / 'finder'),
                careers_dir=str(tmp_path / 'careers'), records_path=str(tmp_path / 'records.json'))


ROWS = [{}, {'player_id': 'P2', 'player_name': 'ROE, RICHARD'}]


def test_build_writes_game_files_and_fills_gaps(tmp_path):
    kw = _setup(tmp_path, ROWS)
    rep = build(**kw)
    assert os.path.exists(tmp_path / 'players' / 'P1.json') and os.path.exists(tmp_path / 'players' / 'P2.json')
    assert rep['files_written'] == 2 and rep['new_players'] == 1 and rep['gap_rows'] == 2
    career = json.loads((tmp_path / 'career.json').read_text(encoding='utf-8'))
    assert any(s['season_code'] == 'E2008' for s in career['players']['P1']['seasons'])
    assert career['players']['P2']['seasons'][0]['team_name'] == 'X'  # API name from P1's 2007 row beats the schedule
    assert [e['code'] for e in career['index']] == ['P1', 'P2']
    idx = json.loads((tmp_path / 'index.json').read_text(encoding='utf-8'))
    assert idx[normalize_name('ROE, RICHARD')] == 'P2'
    search = json.loads((tmp_path / 'search.json').read_text(encoding='utf-8'))
    assert 'P2' in {p['c'] for p in search['players']}


def test_build_is_idempotent(tmp_path):
    kw = _setup(tmp_path, ROWS)
    build(**kw)
    before = [(tmp_path / n).read_bytes() for n in ('career.json', 'index.json', 'search.json')]
    rep = build(**kw)
    assert rep['files_written'] == 0 and rep['gap_rows'] == 2  # rows are re-derived every build
    assert before == [(tmp_path / n).read_bytes() for n in ('career.json', 'index.json', 'search.json')]


def test_build_skips_unchanged_files(tmp_path):
    kw = _setup(tmp_path, ROWS)
    build(**kw)
    p = tmp_path / 'players' / 'P1.json'
    os.utime(p, (1_000_000, 1_000_000))
    build(**kw)
    assert p.stat().st_mtime == 1_000_000


def test_build_reports_unknown_phase(tmp_path):
    kw = _setup(tmp_path, [{'phase': 'XX'}])
    assert 'XX' in build(**kw)['unknown_phases']


def test_build_applies_alias(tmp_path):
    kw = _setup(tmp_path, [{'player_id': 'P9', 'player_name': 'Doe, John'}])
    rep = build(**kw)
    assert rep['aliases'] == {'P9': 'P1'} and rep['new_players'] == 0
    assert os.path.exists(tmp_path / 'players' / 'P1.json')
    assert not os.path.exists(tmp_path / 'players' / 'P9.json')


def test_api_name_wins_over_schedule(tmp_path):
    kw = _setup(tmp_path, ROWS)
    career = json.loads((tmp_path / 'career.json').read_text(encoding='utf-8'))
    career['players']['P1']['seasons'][0]['team_name'] = 'Official Istanbul'
    (tmp_path / 'career.json').write_text(json.dumps(career), encoding='utf-8')
    build(**kw)
    career = json.loads((tmp_path / 'career.json').read_text(encoding='utf-8'))
    assert career['players']['P2']['seasons'][0]['team_name'] == 'Official Istanbul'


def test_smart_title_keeps_acronyms():
    assert smart_title('CSKA MOSCOW') == 'CSKA Moscow'
    assert smart_title('AJ MILANO') == 'AJ Milano'
    assert smart_title('KK CRVENA ZVEZDA') == 'KK Crvena Zvezda'
    assert smart_title('FC BARCELONA') == 'FC Barcelona'


def test_api_team_names_ignores_joined_box_and_prefers_latest():
    def row(sc, tc, tn, **kw):
        return dict(season_code=sc, team_code=tc, team_name=tn, **kw)
    players = {'A': {'seasons': [row('E2010', 'IST', 'Old'), row('E2012', 'IST', 'New'),
                                 row('E2012', 'IST;LIE', 'Old / New'), row('E2013', 'BAR', 'Box', source='box')]}}
    assert api_team_names(players) == {'IST': 'New'}


def _read(tmp_path):
    return [(tmp_path / n).read_bytes() for n in ('career.json', 'index.json', 'search.json')]


def test_build_is_byte_identical_from_fresh_or_filled_career(tmp_path):
    kw = _setup(tmp_path, ROWS)
    fresh = (tmp_path / 'career.json').read_bytes()
    build(**kw)
    a = _read(tmp_path)
    build(**kw)
    assert _read(tmp_path) == a
    (tmp_path / 'career.json').write_bytes(fresh)
    build(**kw)
    assert _read(tmp_path) == a


def test_build_rederives_box_row_when_games_change(tmp_path):
    kw = _setup(tmp_path, ROWS)
    build(**kw)
    _setup(tmp_path, [{}, {'player_id': 'P2', 'player_name': 'ROE, RICHARD', 'pts': 30}])
    build(**kw)
    career = json.loads((tmp_path / 'career.json').read_text(encoding='utf-8'))
    assert career['players']['P2']['seasons'][0]['ppg'] == 30.0


def test_build_drops_box_only_player_missing_from_csvs(tmp_path):
    kw = _setup(tmp_path, ROWS)
    build(**kw)
    _setup(tmp_path, [{}])
    build(**kw)
    career = json.loads((tmp_path / 'career.json').read_text(encoding='utf-8'))
    assert 'P2' not in career['players'] and [e['code'] for e in career['index']] == ['P1']
    assert normalize_name('ROE, RICHARD') not in json.loads((tmp_path / 'index.json').read_text(encoding='utf-8'))
    search = json.loads((tmp_path / 'search.json').read_text(encoding='utf-8'))
    assert 'P2' not in {p['c'] for p in search['players']}


_SCRIPT = (
    "import json, sys\n"
    "from build_player_pages import build\n"
    "kw = json.loads(sys.argv[1])\n"
    "build(schedule_loader=lambda s: json.loads(sys.argv[2]), **kw)\n"
)


def test_build_output_is_independent_of_hash_seed(tmp_path):
    rows = [{}, {'player_id': 'P2', 'player_name': 'ROE, RICHARD'},
            {'player_id': 'P3', 'player_name': 'ROE, RICHARD'}, {'player_id': 'P4', 'player_name': 'ABE, AL'}]
    kw = _setup(tmp_path, rows)
    fresh = (tmp_path / 'career.json').read_bytes()
    kw_json = json.dumps({k: v for k, v in kw.items() if k != 'schedule_loader'})
    root = Path(__file__).resolve().parent.parent
    outputs = []
    for seed in ('1', '2', '3'):
        (tmp_path / 'career.json').write_bytes(fresh)
        env = dict(os.environ, PYTHONHASHSEED=seed)
        subprocess.run([sys.executable, '-c', _SCRIPT, kw_json, json.dumps(SCHEDULE)], cwd=root, env=env,
                       check=True)
        outputs.append(_read(tmp_path))
    assert outputs[0] == outputs[1] == outputs[2]


def test_build_aborts_without_writing_when_required_season_csv_missing(tmp_path):
    kw = _setup(tmp_path, ROWS)
    before = (tmp_path / 'career.json').read_bytes()
    rep = build(**dict(kw, required_seasons=[2008, 2007]))
    assert rep['error'] and rep['missing_seasons'] == [2007]
    assert (tmp_path / 'career.json').read_bytes() == before
    assert not (tmp_path / 'players').exists()
    assert not (tmp_path / 'index.json').exists() and not (tmp_path / 'search.json').exists()


def test_build_reports_names_taken_over_by_box_only_player(tmp_path):
    kw = _setup(tmp_path, [{'player_id': 'P5', 'player_name': 'ROE, RICHARD'}])
    career = json.loads((tmp_path / 'career.json').read_text(encoding='utf-8'))
    p1 = career['players']['P1']
    career['players']['A1'] = dict(p1, name='ROE, RICHARD')
    career['players']['A2'] = dict(p1, name='Roe, Richard')
    (tmp_path / 'career.json').write_text(json.dumps(career), encoding='utf-8')
    rep = build(**kw)
    assert rep['taken_over_names'] == [normalize_name('ROE, RICHARD')]


def test_build_writes_finder_files(tmp_path):
    kw = _setup(tmp_path, ROWS)
    rep = build(**kw)
    fdir = tmp_path / 'finder'
    season = json.loads((fdir / '2008.json').read_text(encoding='utf-8'))
    assert season['season'] == 2008 and len(season['data'][0]) == 2
    players = json.loads((fdir / 'players.json').read_text(encoding='utf-8'))
    assert players == {'P1': 'DOE, JOHN', 'P2': 'ROE, RICHARD'}
    index = json.loads((fdir / 'index.json').read_text(encoding='utf-8'))
    assert index['seasons'] == [2008] and index['teams'] == ['BAR', 'IST']   # team and opp codes
    assert index['current'] == CURRENT_SEASON
    teams = json.loads((fdir / 'teams' / '2008.json').read_text(encoding='utf-8'))
    assert teams['season'] == 2008 and teams['data'][teams['cols'].index('team')] == ['IST']
    assert rep['finder_written'] == 4


def test_finder_index_has_team_names(tmp_path):
    kw = _setup(tmp_path, ROWS)
    build(**kw)
    index = json.loads((tmp_path / 'finder' / 'index.json').read_text(encoding='utf-8'))
    # IST has an API season row (name 'X', wins); BAR only appears in the schedule
    assert index['names'] == {'BAR': smart_title('FC BARCELONA'), 'IST': 'X'}
    assert list(index['names']) == sorted(index['names'])


def test_finder_uses_aliased_codes(tmp_path):
    kw = _setup(tmp_path, [{'player_id': 'P9', 'player_name': 'Doe, John'}])
    build(**kw)
    fdir = tmp_path / 'finder'
    season = json.loads((fdir / '2008.json').read_text(encoding='utf-8'))
    assert season['data'][season['cols'].index('p')] == ['P1']
    assert 'P9' not in (fdir / '2008.json').read_text(encoding='utf-8')
    players = json.loads((fdir / 'players.json').read_text(encoding='utf-8'))
    assert 'P9' not in players and players['P1'] == 'DOE, JOHN'


def test_finder_files_are_byte_identical_on_rerun(tmp_path):
    kw = _setup(tmp_path, ROWS)
    build(**kw)
    def files():
        return {p.relative_to(tmp_path).as_posix(): p.read_bytes() for p in (tmp_path / 'finder').rglob('*.json')}
    before = files()
    assert 'finder/teams/2008.json' in before
    rep = build(**kw)
    assert files() == before
    assert rep['finder_written'] == 0 and rep['finder_unchanged'] == 4


def test_finder_not_written_when_required_csv_missing(tmp_path):
    kw = _setup(tmp_path, ROWS)
    kw['required_seasons'] = [2008, 2009]
    build(**kw)
    assert not (tmp_path / 'finder').exists()


def test_build_writes_one_career_file_per_player_and_prunes_stale(tmp_path):
    kw = _setup(tmp_path, ROWS)
    careers = tmp_path / 'careers'
    careers.mkdir()
    (careers / 'GONE.json').write_text('{}', encoding='utf-8')
    (careers / 'notes.txt').write_text('keep', encoding='utf-8')
    rep = build(**kw)
    career = json.loads((tmp_path / 'career.json').read_text(encoding='utf-8'))
    assert sorted(p.name for p in careers.glob('*.json')) == ['P1.json', 'P2.json']
    assert (careers / 'notes.txt').exists()
    for code in ('P1', 'P2'):
        assert json.loads((careers / f'{code}.json').read_text(encoding='utf-8')) == career['players'][code]
    assert rep['careers_written'] == 2 and rep['careers_removed'] == 1
    rep2 = build(**kw)
    assert rep2['careers_written'] == 0 and rep2['careers_unchanged'] == 2


def test_build_writes_records_file(tmp_path):
    kw = _setup(tmp_path, ROWS)
    build(**kw)
    rec = json.loads((tmp_path / 'records.json').read_text(encoding='utf-8'))
    assert rec['min_gp_options'] == [0, 50, 100, 200] and 'P1' in rec['players']


def test_finder_index_lists_the_annulled_games(tmp_path):
    kw = _setup(tmp_path, ROWS)
    build(**kw)
    index = json.loads((tmp_path / 'finder' / 'index.json').read_text(encoding='utf-8'))
    assert index['annulled'] == {str(s): sorted(codes) for s, codes in clubs.VOID.items()}
    assert index['annulled']['2021'] == ['CSK', 'DYR', 'UNK']
