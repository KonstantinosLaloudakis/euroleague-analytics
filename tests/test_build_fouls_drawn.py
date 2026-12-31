import json
import os

import pandas as pd
import pytest

import build_fouls_drawn as bfd
import fouls_drawn

# 2006 has box scores only; 2015 is the season being played
SEASONS = [2006, 2013, 2014, 2015]
PLAYERS = [('A1', 'AAA'), ('A2', 'AAA'), ('B1', 'BBB'), ('B2', 'BBB')]
DRAWN = {'A1': 6, 'A2': 2, 'B1': 4, 'B2': 3}
PBP_COLS = bfd.PBP_COLUMNS
INDEX_KEYS = ['seasons', 'all', 'open', *bfd.FIXED_KEYS, 'most', 'findings']


def write_box(root, season, gcs=range(1, 7), extra=0, minutes=30.0):
    pg = []
    for gc in gcs:
        for i, (code, team) in enumerate(PLAYERS):
            home = team == 'AAA'
            row = {c: 0 for c in bfd.coach_pages.USECOLS}
            row.update({'season': season, 'gamecode': gc, 'date': f'{season}-10-{gc:02d}', 'phase': 'RS', 'team': team,
                        'opp': 'BBB' if home else 'AAA', 'home': home, 'won': home, 'team_pts': 80, 'opp_pts': 70,
                        'starter': True, 'minutes': minutes, 'player_id': code, 'player_name': f'NAME, {code}',
                        'fd': DRAWN[code] + extra, 'pts': 10 + i, 'fg2a': 5 + i * i, 'fg3a': 3 + i % 2,
                        'fg3m': 1, 'ast': i, 'tov': 1 + i % 3, 'oreb': i % 2})
            pg.append(row)
    pd.DataFrame(pg).to_csv(root / f'player_games_{season}.csv', index=False)


def write_pbp(root, season, gcs=range(1, 7)):
    """Every drawn foul of `DRAWN`: of each player the first brings free throws, A1's second is an offensive foul."""
    rows = []
    for gc in gcs:
        clock = [600]

        def play(team, ptype, player='', tick=True):
            clock[0] -= tick
            rows.append((gc, team, f'P{player}' if player else '', 'NAME', ptype, 1, 1,
                         f'{clock[0] // 60:02d}:{clock[0] % 60:02d}', 0))
        for code, team in PLAYERS:
            other = 'BBB' if team == 'AAA' else 'AAA'
            for n in range(DRAWN[code]):
                if code == 'A1' and n == 1:
                    play(other, 'OF')
                    play(team, 'RV', code, tick=False)
                else:
                    play(team, 'RV', code)
                if n == 0:
                    play(team, 'FTM', code, tick=False)
    pd.DataFrame(rows, columns=PBP_COLS).to_csv(root / f'pbp_{season}.csv', index=False)


@pytest.fixture
def world(tmp_path, monkeypatch):
    for module in (bfd, bfd.btf, bfd.bps):
        monkeypatch.setattr(module, 'CURRENT_SEASON', 2015)
    monkeypatch.setattr(bfd, 'BOX_SEASONS', SEASONS)
    monkeypatch.setattr(bfd, 'pbp_source', lambda s: str(tmp_path / f'pbp_{s}.csv'))
    monkeypatch.setattr(fouls_drawn, 'CAREER_MINUTES', 100)
    for s in SEASONS:
        write_box(tmp_path, s)
        if s != 2006:
            write_pbp(tmp_path, s)
    return tmp_path


def run(world, *args):
    return bfd.main(['--out', str(world / 'out'), '--cache-dir', str(world), '--jobs', '1', *args])


def read(world, name):
    return json.loads((world / 'out' / name).read_text(encoding='utf-8'))


def files(world):
    return {n: (world / 'out' / n).read_bytes() for n in os.listdir(world / 'out')}


def stamps(world):
    return {n: ((world / 'out' / n).read_bytes(), os.stat(world / 'out' / n).st_mtime_ns)
            for n in os.listdir(world / 'out')}


def players(season):
    return {p['c']: p for p in season['players']}


def test_all_writes_every_season_careers_and_the_index(world):
    assert run(world, '--all') == 0
    assert sorted(os.listdir(world / 'out')) == ['2006.json', '2013.json', '2014.json', '2015.json',
                                                 'career.json', 'index.json']
    old, s = read(world, '2006.json'), read(world, '2014.json')
    assert players(old)['A1']['k'] is None and old['league']['ft'] is None
    assert players(s)['A1']['k'] == [6, 6, 24] and players(s)['A1']['fd'] == 36
    assert players(s)['A1']['exp'] is not None
    index = read(world, 'index.json')
    assert list(index) == INDEX_KEYS
    assert index['seasons'] == index['all'] == [2015, 2014, 2013, 2006] and index['open'] is True
    assert index['span'] == {'from': 2006, 'to': 2014}            # the season being played is in none
    assert index['fit']['n'] == 12 and set(index['findings']) <= {'lasts', 'role', 'kinds'}
    career = players(read(world, 'career.json'))['A1']
    assert (career['from'], career['to'], career['fd'], career['km']) == (2006, 2015, 144, 540.0)
    # the season being played is expected from the same fit
    assert players(read(world, '2015.json'))['A1']['exp'] == players(s)['A1']['exp']


def test_a_second_run_writes_nothing(world):
    run(world, '--all')
    before = stamps(world)
    assert run(world) == 0 and run(world, '--all') == 0
    assert stamps(world) == before


def test_a_default_run_touches_the_current_season_careers_and_index(world):
    run(world, '--all')
    index = read(world, 'index.json')
    index['fit']['b'][0] += 1
    index['top'] = {'n': 0, 'of': 99}
    (world / 'out' / 'index.json').write_text(json.dumps(index), encoding='utf-8')
    before = stamps(world)
    exp = players(read(world, '2015.json'))['A1']['exp']
    write_box(world, 2015, gcs=range(1, 8))
    write_pbp(world, 2015, gcs=range(1, 8))
    write_box(world, 2013, extra=5)                               # not read again
    assert run(world) == 0
    after = stamps(world)
    assert {n for n in after if after[n] != before[n]} == {'2015.json', 'career.json', 'index.json'}
    new = read(world, 'index.json')
    assert {k: new[k] for k in bfd.FIXED_KEYS} == {k: index[k] for k in bfd.FIXED_KEYS}
    assert players(read(world, '2015.json'))['A1']['exp'] == pytest.approx(exp + 1, abs=.011)
    career = players(read(world, 'career.json'))['A1']
    assert career['fd'] == 6 * (6 + 6 + 6 + 7)                    # three files on disk and the new one


def break_current(world, how):
    pbp = world / 'pbp_2015.csv'
    if how == 'no file':
        os.remove(pbp)
    elif how == 'empty file':
        pbp.write_text('', encoding='utf-8')
    elif how == 'no rows':
        pbp.write_text(','.join(PBP_COLS) + '\n', encoding='utf-8')
    elif how == 'no column':
        pd.read_csv(pbp).drop(columns='CODETEAM').to_csv(pbp, index=False)
    elif how == 'no box scores':
        os.remove(world / 'player_games_2015.csv')
    elif how == 'damaged box scores':
        (world / 'player_games_2015.csv').write_text('{', encoding='utf-8')
    elif how == 'cut play-by-play':
        write_pbp(world, 2015, gcs=(1,))
    else:
        write_box(world, 2015, gcs=range(1, 6))


@pytest.mark.parametrize('how, said', [
    ('no file', 'no play-by-play'), ('empty file', 'EmptyDataError'), ('no rows', 'no usable game'),
    ('no column', 'lacks CODETEAM'), ('no box scores', 'no box scores'), ('damaged box scores', 'box scores lack'),
    ('fewer games', '5 games, the file on disk has 6'),
    ('cut play-by-play', '5 of 6 games of the box scores have no play-by-play')])
def test_current_season_trouble_keeps_the_old_files(world, capsys, how, said):
    run(world, '--all')
    before = files(world)
    break_current(world, how)
    capsys.readouterr()
    for args in ((), ('--all',)):
        assert run(world, *args) == 0
        out = capsys.readouterr().out
        assert said in out and 'old files kept' in out
        assert files(world) == before


def stops_all(world, capsys, said):
    assert run(world, '--all') == 1
    err = capsys.readouterr().err
    assert 'nothing written' in err and said in err
    assert not (world / 'out').exists()


@pytest.mark.parametrize('missing, said', [('player_games_2006.csv', '2006: no box scores'),
                                           ('player_games_2013.csv', '2013: no box scores'),
                                           ('pbp_2013.csv', '2013: no play-by-play')])
def test_a_finished_season_without_data_stops_all(world, capsys, missing, said):
    os.remove(world / missing)
    stops_all(world, capsys, said)


def test_an_empty_box_score_file_is_no_box_scores(world, capsys):
    path = world / 'player_games_2013.csv'
    path.write_text(path.read_text(encoding='utf-8').splitlines()[0] + '\n', encoding='utf-8')
    stops_all(world, capsys, '2013: no box scores')


def test_box_scores_and_play_by_play_apart_stop_all(world, capsys):
    write_box(world, 2013, extra=1)
    stops_all(world, capsys, '2013: 114 fouls drawn in the box scores, 90 in the play-by-play')


def test_more_offensive_fouls_drawn_than_offensive_fouls_stops_all(world, capsys, monkeypatch):
    real = fouls_drawn.game_kinds

    def inflated(plays):
        out = real(plays)
        if plays['Gamecode'].iloc[0] == 1 and 'A2' in out:
            drawn, ft, off = out['A2']
            out['A2'] = (drawn, ft, off + 1)
        return out
    monkeypatch.setattr(fouls_drawn, 'game_kinds', inflated)
    stops_all(world, capsys, 'offensive fouls drawn')


def test_a_finished_season_with_fewer_games_than_on_disk_stops_all(world, capsys):
    run(world, '--all')
    before = files(world)
    write_box(world, 2014, gcs=range(1, 6))
    assert run(world, '--all') == 1
    assert 'nothing written' in capsys.readouterr().err and files(world) == before


def test_a_missing_game_blanks_the_kinds_of_its_players_only(world, capsys):
    run(world, '--all')
    path = world / 'player_games_2015.csv'
    box = pd.read_csv(path)
    box[(box['gamecode'] != 6) | box['player_id'].isin(['A1', 'B1'])].to_csv(path, index=False)
    write_pbp(world, 2015, gcs=range(1, 6))
    capsys.readouterr()
    assert run(world) == 0
    out = capsys.readouterr().out
    assert '2015: games of the box scores without play-by-play: 1' in out and 'old files kept' not in out
    built = players(read(world, '2015.json'))
    assert built['A1']['k'] is None and built['B1']['k'] is None
    assert sum(built['A2']['k']) == built['A2']['fd'] == 10 and sum(built['B2']['k']) == built['B2']['fd']


def test_two_games_without_play_by_play_are_still_built(world):
    write_pbp(world, 2015, gcs=range(1, 5))
    assert run(world, '--all') == 0
    assert players(read(world, '2015.json'))['A1']['fd'] == 36


def test_no_listed_player_yet(world):
    run(world, '--all')
    os.remove(world / 'out' / '2015.json')
    write_box(world, 2015, gcs=(1,))
    write_pbp(world, 2015, gcs=(1,))
    assert run(world) == 0
    index = read(world, 'index.json')
    assert index['all'] == [2015, 2014, 2013, 2006] and index['seasons'] == [2014, 2013, 2006]
    assert index['open'] is True
    assert players(read(world, '2015.json'))['A1']['exp'] is None


def test_the_first_run_writes_an_index_without_fixed_figures(world, capsys):
    assert run(world) == 0
    index = read(world, 'index.json')
    assert index['all'] == [2015] and index['findings'] == {}
    assert all(index[k] is None for k in bfd.FIXED_KEYS)
    assert '--all' in capsys.readouterr().out
    assert players(read(world, '2015.json'))['A1']['exp'] is None


@pytest.mark.parametrize('text', ['{', '[]', '{"seasons": []}'])
def test_an_index_that_cannot_be_read_is_left_for_all_to_repair(world, capsys, text):
    run(world, '--all')
    index = world / 'out' / 'index.json'
    index.write_text(text, encoding='utf-8')
    before = stamps(world)
    write_box(world, 2015, gcs=range(1, 8))         # a new round, not written either
    write_pbp(world, 2015, gcs=range(1, 8))
    capsys.readouterr()
    assert run(world) == 0
    out = capsys.readouterr().out
    assert 'nothing written' in out and 'build_fouls_drawn.py --all' in out
    assert stamps(world) == before
    assert run(world, '--all') == 0 and read(world, 'index.json')['fit']['n'] == 12


def test_a_damaged_older_season_file_keeps_careers_and_index(world, capsys):
    run(world, '--all')
    (world / 'out' / '2013.json').write_text('{', encoding='utf-8')
    before = {n: files(world)[n] for n in ('career.json', 'index.json')}
    capsys.readouterr()
    assert run(world) == 0
    assert 'build_fouls_drawn.py --all' in capsys.readouterr().out
    assert {n: files(world)[n] for n in before} == before


def test_no_season_being_played(world, monkeypatch):
    run(world, '--all')
    for module in (bfd, bfd.btf, bfd.bps):
        monkeypatch.setattr(module, 'CURRENT_SEASON', 2016)       # before its first game
    assert run(world) == 0
    index = read(world, 'index.json')
    assert index['open'] is False and index['all'][0] == 2015


def test_the_most_fouled_careers_of_the_index_are_of_finished_seasons(world):
    run(world, '--all')
    most = read(world, 'index.json')['most']
    assert [p['c'] for p in most['players']] == ['A1', 'B1', 'B2', 'A2'] and most['min'] == 100
    assert most['players'][0] == {'c': 'A1', 'n': 'NAME, A1', 'v': 8.0}
    assert most['avg'] == 5.0
    # the season being played changes nothing, however far above everybody
    write_box(world, 2015, gcs=range(1, 8), extra=50)
    write_pbp(world, 2015, gcs=range(1, 8))
    assert run(world) == 0
    assert players(read(world, '2015.json'))['A1']['fd'] == 392
    assert read(world, 'index.json')['most'] == most


def test_an_index_without_most_is_completed_by_the_default_run(world):
    run(world, '--all')
    path = world / 'out' / 'index.json'
    index = read(world, 'index.json')
    most = index.pop('most')
    path.write_text(json.dumps(index), encoding='utf-8')
    assert run(world) == 0
    assert read(world, 'index.json')['most'] == most


def test_no_most_without_fixed_figures(world):
    assert run(world) == 0
    assert read(world, 'index.json')['most'] is None


# ── the real files ──

ROOT = os.path.join(os.path.dirname(__file__), '..')
DATA = os.path.join(ROOT, 'docs', 'data', 'fouls_drawn')


def load(name):
    with open(os.path.join(DATA, name), encoding='utf-8') as f:
        return json.load(f)


@pytest.fixture(scope='module')
def index():
    return load('index.json')


@pytest.fixture(scope='module')
def seasons(index):
    return {s: load(f'{s}.json') for s in index['all']}


def test_the_real_kinds_add_up(seasons):
    for s, season in seasons.items():
        known = [p for p in season['players'] if p['k'] is not None]
        assert bool(known) == (s >= bfd.FIRST_SEASON), s
        assert all(sum(p['k']) == p['fd'] and min(p['k']) >= 0 for p in known), s
        if sum(p['fd'] for p in known) >= 5000:       # a season's first rounds swing further
            share = sum(p['k'][0] for p in known) / sum(p['fd'] for p in known)
            assert .43 <= share <= .53, (s, share)
    for p in load('career.json')['players']:
        if p['k'] is not None:
            assert min(p['k']) >= 0 and sum(p['k']) <= p['fd'], p['c']
            assert p['km'] < p['m'] or sum(p['k']) == p['fd'], p['c']


def test_the_real_offensive_fouls_drawn_never_exceed_the_offensive_fouls(seasons):
    """Against the cached play-by-play of the finished seasons."""
    checked = 0
    for s, season in seasons.items():
        path = os.path.join(ROOT, 'data_cache', f'pbp_{s}.csv')
        if s < bfd.FIRST_SEASON or s >= bfd.CURRENT_SEASON or not os.path.exists(path):
            continue
        ofs = int((pd.read_csv(path, usecols=['PLAYTYPE'])['PLAYTYPE'].astype(str).str.strip() == 'OF').sum())
        assert sum(p['k'][1] for p in season['players'] if p['k'] is not None) <= ofs, s
        checked += 1
    assert checked


def test_the_real_listed_players(seasons):
    assert sum(p['l'] for p in seasons[2025]['players']) == 180
    assert len(load('career.json')['players']) >= 400         # every round adds some


def test_the_committed_index_fits_its_figures_and_files(index, seasons):
    assert index['findings'] == fouls_drawn.findings(index)
    assert index['all'] == sorted(seasons, reverse=True)
    assert index['seasons'] == [s for s in index['all'] if any(p['l'] for p in seasons[s]['players'])]
    assert index['most'] == fouls_drawn.most([s for y, s in seasons.items() if y <= index['span']['to']])
