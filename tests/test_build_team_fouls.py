import json
import os

import pandas as pd
import pytest

import build_team_fouls as bt
import team_fouls

PBP_COLS = bt.PBP_COLUMNS
# B commits five fouls (the fifth brings two free throws), A none
PLAYS = ([('BBB', 'CM')] * 4 + [('AAA', '2FGM'), ('BBB', '2FGA'), ('AAA', 'D'), ('BBB', 'CM'), ('AAA', 'RV'),
                                ('AAA', 'FTM'), ('AAA', 'FTM'), ('BBB', '2FGA')])
# B's fouls bring no free throws at all
NO_BONUS = [p for p in PLAYS if p[1] != 'FTM']
SEASONS = [2013, 2014, 2015]


def write_pbp(root, season, gcs=(1,), plays=PLAYS):
    rows = []
    for gc in gcs:
        for i, (team, ptype) in enumerate(plays):
            rows.append((gc, i, team, ptype, f'09:{59 - i:02d}', 2, 0, 1, 1, f'P{i}'))
    pd.DataFrame(rows, columns=PBP_COLS).to_csv(root / f'pbp_{season}.csv', index=False)


def write_box(root, season, gcs=(1,), final=False):
    pg = []
    for gc in gcs:
        for team, opp, home, pts, against in (('AAA', 'BBB', True, 4, 0), ('BBB', 'AAA', False, 0, 4)):
            row = {c: 0 for c in [*bt.bps.coach_pages.USECOLS, *bt.foul_targets.STYLE, 'reb']}
            row.update({'season': season, 'gamecode': gc, 'date': f'{season}-10-{gc:02d}', 'phase': 'RS', 'team': team,
                        'opp': opp, 'home': home, 'won': pts > against, 'team_pts': pts, 'opp_pts': against,
                        'starter': True, 'minutes': 200.0})
            pg += [{**row, 'player_id': f'{team[0]}{k}', 'fg2a': k, 'fg3a': 6 - k} for k in range(1, 6)]
    pd.DataFrame(pg).to_csv(root / f'player_games_{season}.csv', index=False)


def write_lineups(root, season, gcs=(1,), plays=PLAYS):
    """The play-by-play with the five of each team; every foul drawn is by A1 or B1."""
    rows = []
    for gc in gcs:
        for i, (team, ptype) in enumerate(plays):
            rows.append({'Gamecode': gc, 'CODETEAM': team, 'PLAYER_ID': f'P{team[0]}1', 'PLAYER': f'{team[0]}1, ONE',
                         'PLAYTYPE': ptype, 'PERIOD': 1, 'MARKERTIME': '09:00',
                         **{f'Lineup_{t}': str([f'{t[0]}{k}, ONE' for k in range(1, 6)]) for t in ('AAA', 'BBB')}})
    for t in 'AB':                          # a row of each player, for the codes
        rows += [{**rows[0], 'CODETEAM': t * 3, 'PLAYER_ID': f'P{t}{k}', 'PLAYER': f'{t}{k}, ONE', 'PLAYTYPE': 'AS'}
                 for k in range(1, 6)]
    pd.DataFrame(rows).to_csv(root / f'pbp_lineups_{season}.csv', index=False)


def write_coaches(root, season, gcs=(1,), home='ONE'):
    entries = {str(gc): {'ka': home, 'ca': 'ALPHA, ADA', 'kb': 'TWO', 'cb': 'BETA, BOB'} for gc in gcs}
    (root / f'coaches_{season}.json').write_text(json.dumps(entries), encoding='utf-8')


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Three seasons of one game each, the last one current."""
    for module in (bt, bt.bps):
        monkeypatch.setattr(module, 'CURRENT_SEASON', 2015)
    monkeypatch.setattr(bt, 'ALL_SEASONS', SEASONS)
    monkeypatch.setattr(bt, 'pbp_source', lambda s: str(tmp_path / f'pbp_{s}.csv'))
    monkeypatch.setattr(bt.garbage_time, 'model_wp', lambda: None)
    for s in SEASONS:
        write_pbp(tmp_path, s)
        write_box(tmp_path, s)
        write_coaches(tmp_path, s)
        write_lineups(tmp_path, s)
    return tmp_path


def run(world, *args):
    return bt.main(['--out', str(world / 'out'), '--cache-dir', str(world), '--jobs', '1', *args])


def read(world, name):
    return json.loads((world / 'out' / name).read_text(encoding='utf-8'))


def files(world):
    return {n: (world / 'out' / n).read_bytes() for n in os.listdir(world / 'out')}


def test_all_writes_every_season_and_the_index(world):
    assert run(world, '--all') == 0
    assert sorted(os.listdir(world / 'out')) == ['2013.json', '2014.json', '2015.json', 'index.json']
    s = read(world, '2014.json')
    assert list(s) == ['season', 'games', 'teams'] and (s['season'], s['games']) == (2014, 1)
    assert s['teams']['BBB'] == {'g': 1, 'fouls': 5.0, 'd': 1.0, 'e': 0.0, 'net': -1.0, 'ci': None}
    index = read(world, 'index.json')
    assert list(index) == ['seasons', 'open', *team_fouls.FIXED_KEYS, 'lede', 'parts']
    assert index['seasons'] == [2015, 2014, 2013] and index['open'] is True
    assert index['span'] == {'from': 2013, 'to': 2014, 'games': 2}        # the season being played is in none
    assert index['fts'][4] == {'k': 5, 'n': 2, 'share': 100.0}
    assert list(index['parts']) == ['price', 'value', 'target', 'size', 'habit']
    assert index['target']['n'] == 2 and [s['k'] for s in index['target']['share']] == [4]    # A drew the fifth in both


def test_a_second_run_changes_nothing(world):
    run(world, '--all')
    before = {n: ((world / 'out' / n).read_bytes(), os.stat(world / 'out' / n).st_mtime_ns)
              for n in os.listdir(world / 'out')}
    assert run(world, '--all') == 0 and run(world) == 0
    assert before == {n: ((world / 'out' / n).read_bytes(), os.stat(world / 'out' / n).st_mtime_ns) for n in before}


def test_a_default_run_keeps_the_fixed_figures_of_the_index_on_disk(world):
    run(world, '--all')
    index = read(world, 'index.json')
    index['line'] = 9.9
    (world / 'out' / 'index.json').write_text(json.dumps(index), encoding='utf-8')
    old = (world / 'out' / '2013.json').read_bytes()
    write_pbp(world, 2015, gcs=(1, 2))
    write_box(world, 2015, gcs=(1, 2))
    write_pbp(world, 2013, plays=NO_BONUS)                # not read again
    assert run(world) == 0
    assert (world / 'out' / '2013.json').read_bytes() == old
    assert read(world, '2015.json')['games'] == 2
    new = read(world, 'index.json')
    assert new['line'] == 9.9 and new['span'] == index['span']


@pytest.mark.parametrize('text', ['{', '{"seasons": []}', '[]', None])
def test_an_index_that_cannot_be_read_is_left_for_all_to_repair(world, capsys, text):
    """Empty figures written over it would look like an index in order."""
    run(world, '--all')
    index = world / 'out' / 'index.json'
    if text is None:
        os.remove(index)
    else:
        index.write_text(text, encoding='utf-8')
    (world / 'out' / '2015.json').unlink()
    capsys.readouterr()
    assert run(world) == 0
    assert 'build_team_fouls.py --all' in capsys.readouterr().out
    assert read(world, '2015.json')['games'] == 1
    assert not index.exists() if text is None else index.read_text(encoding='utf-8') == text
    assert run(world, '--all') == 0 and read(world, 'index.json')['span']['games'] == 2


def test_the_first_run_writes_an_index_without_fixed_figures(world, capsys):
    assert run(world) == 0
    index = read(world, 'index.json')
    assert index['seasons'] == [2015]
    assert index['span'] is None and index['coaches'] == [] and index['lede'] is None
    assert '--all' in capsys.readouterr().out


def break_current(world, how):
    path = world / 'pbp_2015.csv'
    if how == 'no file':
        os.remove(path)
    elif how == 'empty file':
        path.write_text('', encoding='utf-8')
    elif how == 'no rows':
        path.write_text(','.join(PBP_COLS) + '\n', encoding='utf-8')
    elif how == 'no column':
        pd.read_csv(path).drop(columns='CODETEAM').to_csv(path, index=False)
    else:
        os.remove(world / 'player_games_2015.csv')


@pytest.mark.parametrize('how, said', [('no file', 'no play-by-play'), ('empty file', 'EmptyDataError'),
                                       ('no rows', 'no usable game'), ('no column', 'lacks CODETEAM'),
                                       ('no box scores', 'no box scores')])
def test_current_season_trouble_keeps_the_old_files(world, capsys, how, said):
    run(world, '--all')
    before = files(world)
    break_current(world, how)
    assert run(world) == 0
    out = capsys.readouterr().out
    assert said in out and 'old files kept' in out
    assert files(world) == before
    assert run(world, '--all') == 0
    assert files(world) == before


@pytest.mark.parametrize('missing', ['pbp_2013.csv', 'player_games_2013.csv', 'coaches_2013.json',
                                     'pbp_lineups_2013.csv'])
def test_a_finished_season_without_data_stops_all(world, capsys, missing):
    os.remove(world / missing)
    assert run(world, '--all') == 1
    assert 'nothing written' in capsys.readouterr().err
    assert not (world / 'out').exists()


@pytest.mark.parametrize('column, said', [('MARKERTIME', 'lineups lack MARKERTIME'), ('PLAYTYPE', 'lineups lack PLAYTYPE')])
def test_lineups_that_cannot_be_used_stop_all(world, capsys, column, said):
    path = world / 'pbp_lineups_2014.csv'
    pd.read_csv(path).drop(columns=column).to_csv(path, index=False)
    assert run(world, '--all') == 1
    assert said in capsys.readouterr().err and not (world / 'out').exists()


def test_the_nightly_run_needs_no_lineups_and_keeps_who_is_fouled(world):
    run(world, '--all')
    target = read(world, 'index.json')['target']
    for s in SEASONS:
        os.remove(world / f'pbp_lineups_{s}.csv')
    assert run(world) == 0 and read(world, 'index.json')['target'] == target


def test_lineups_count_only_the_games_of_the_season(world):
    write_lineups(world, 2014, gcs=(1, 9))
    assert run(world, '--all') == 0 and read(world, 'index.json')['target']['n'] == 2


def test_games_without_lineups_are_noted(world, capsys):
    two_games(world, 2014)
    assert run(world, '--all') == 0
    assert '2014: games of the play-by-play without lineups: 1' in capsys.readouterr().out


def test_a_season_whose_fifth_foul_brings_no_more_stops_the_build(world, capsys):
    write_pbp(world, 2014, plays=NO_BONUS)
    assert run(world, '--all') == 1
    assert '2014' in capsys.readouterr().err and not (world / 'out').exists()


def test_the_open_season_is_not_stopped_by_it(world):
    write_pbp(world, 2015, plays=NO_BONUS)
    assert run(world, '--all') == 0


def test_no_season_being_played(world, monkeypatch):
    run(world, '--all')
    for module in (bt, bt.bps):
        monkeypatch.setattr(module, 'CURRENT_SEASON', 2016)       # before its first game
    assert run(world) == 0
    index = read(world, 'index.json')
    assert index['open'] is False and index['seasons'][0] == 2015


def test_a_game_without_a_coach(world, monkeypatch):
    monkeypatch.setattr(team_fouls, 'MIN_STINT', 1)
    monkeypatch.setattr(team_fouls, 'MIN_COACH', 1)
    write_coaches(world, 2013, home='')
    write_coaches(world, 2014, gcs=(9,))                  # this game is not listed
    assert run(world, '--all') == 0
    found = bt.build_season(2014, str(world))
    assert found['record']['teams']['coach'].isna().all()
    assert read(world, 'index.json')['span']['games'] == 2


def test_an_annulled_game_is_left_out(world, monkeypatch):
    write_pbp(world, 2014, gcs=(1, 2))
    write_box(world, 2014, gcs=(1, 2))
    monkeypatch.setattr(bt.clubs, 'is_void', lambda s, a, b: s == 2013)
    assert bt.build_season(2014, str(world))['payload']['games'] == 2
    assert bt.build_season(2013, str(world)) == 'no usable game'


def two_games(world, season):
    write_pbp(world, season, gcs=(1, 2))
    write_box(world, season, gcs=(1, 2))
    write_coaches(world, season, gcs=(1, 2))


@pytest.mark.parametrize('args', [(), ('--all',)])
def test_a_partial_play_by_play_keeps_the_fuller_file(world, capsys, args):
    two_games(world, 2015)
    run(world, '--all')
    before = files(world)
    write_pbp(world, 2015)
    assert run(world, *args) == 0
    out = capsys.readouterr().out
    assert '2015: games of the box scores without play-by-play: 1' in out and 'old files kept' in out
    assert files(world) == before


def test_a_finished_season_with_fewer_games_than_on_disk_stops_all(world, capsys):
    two_games(world, 2014)
    run(world, '--all')
    before = files(world)
    write_pbp(world, 2014)
    assert run(world, '--all') == 1
    assert 'nothing written' in capsys.readouterr().err and files(world) == before


def test_a_game_without_play_by_play_is_noted_and_an_annulled_one_is_not(world, capsys, monkeypatch):
    write_box(world, 2014, gcs=(1, 2))
    assert run(world, '--all') == 0
    assert '2014: games of the box scores without play-by-play: 1' in capsys.readouterr().out
    monkeypatch.setattr(bt.clubs, 'is_void', lambda s, a, b: False)
    write_box(world, 2014, gcs=(1,))
    assert run(world, '--all') == 0
    assert 'without play-by-play' not in capsys.readouterr().out
    write_box(world, 2014, gcs=(1, 2))
    write_pbp(world, 2014, gcs=(1,))
    monkeypatch.setattr(bt.clubs, 'is_void', lambda s, a, b: s == 2014)
    assert bt.build_season(2014, str(world)) == 'no usable game'


def test_a_game_without_a_home_flag_counts_without_coaches(world):
    path = world / 'player_games_2014.csv'
    pd.read_csv(path).assign(home=False).to_csv(path, index=False)
    found = bt.build_season(2014, str(world))
    assert found['payload']['games'] == 1 and found['payload']['teams']['BBB']['fouls'] == 5
    assert found['record']['teams']['coach'].isna().all()
    assert found['notes'] == ['2014: game 1 has no home team in the box scores, left without coaches']


def finish(monkeypatch):
    monkeypatch.setattr(bt.clubs, 'open_season', lambda tg, current: None)


def test_trouble_in_a_finished_current_season_stops_all(world, capsys, monkeypatch):
    run(world, '--all')
    before = files(world)
    finish(monkeypatch)
    os.remove(world / 'pbp_2015.csv')
    assert run(world, '--all') == 1
    assert 'nothing written' in capsys.readouterr().err and files(world) == before
    assert run(world) == 0                  # the nightly run goes on


@pytest.mark.parametrize('to, code', [(2015, 1), (2014, 0)])
def test_unreadable_box_scores_and_the_span_on_disk(world, to, code):
    run(world, '--all')
    index = read(world, 'index.json')
    index['span']['to'] = to
    (world / 'out' / 'index.json').write_text(json.dumps(index), encoding='utf-8')
    (world / 'player_games_2015.csv').write_text('{', encoding='utf-8')
    assert run(world, '--all') == code


# ── the real files ──

ROOT = os.path.join(os.path.dirname(__file__), '..')
DATA = os.path.join(ROOT, 'docs', 'data', 'team_fouls')


def load(name):
    with open(os.path.join(DATA, name), encoding='utf-8') as f:
        return json.load(f)


@pytest.fixture(scope='module')
def index():
    return load('index.json')


@pytest.fixture(scope='module')
def season():
    return lambda s: load(f'{s}.json')


def test_the_real_files(index, season):
    if index['span']['to'] == 2025:             # the seasons finished on 2026-12-31; a later --all moves these
        assert index['span']['games'] == 4970
        assert [f['share'] for f in index['fts']] == [23.4, 24.1, 24.5, 24.6, 86.1, 88.4, 89.2]
        assert index['line'] == 6.96
        assert [v['pts'] for v in index['value']] == [1.079, 1.107, 1.105, 1.108, 1.167, 1.139, 1.121, 1.118]
        assert index['limit'] == {'v': .052, 'e': .008}
        assert [s['v'] for s in index['steps']][2:4] == [.008, .062]
        assert (index['reach']['all'], index['reach']['left']) == (61.7, 164)
        assert (index['spread']['lo'], index['spread']['hi']) == (-7.71, 6.40)
        assert index['high'][0] == {'s': 2014, 'c': 'GAL', 'net': 11.2}
        assert index['low'][0] == {'s': 2007, 'c': 'LJU', 'net': -15.0}
        assert len(index['coaches']) == 25 and index['carry']['club']['pairs'] == 156
        target = index['target']
        three, four = target['share'][3], target['share'][4]
        assert [three['Guard'], four['Guard'], three['Center'], four['Center']] == [45.3, 41.5, 25.5, 28.6] and target['n'] == 171207
        assert target['steps'][3]['Guard'] == {'v': -4.6, 'e': .9} and target['steps'][3]['Center'] == {'v': 3.5, 'e': .8}
    last = season(2025)['teams']
    assert (last['OLY']['net'], last['ASV']['net']) == (6.28, -6.34)
    assert sorted(c for c, t in last.items() if t.get('beyond')) == ['ASV', 'HTA', 'MAD', 'MUN', 'OLY', 'TEL', 'ULK']


def test_the_committed_sentences_are_those_of_the_figures(index):
    found = team_fouls.findings(index)
    assert (index['lede'], index['parts']) == (found['lede'], found['parts'])
    assert all(index['parts'].values())


def test_the_committed_teams_balance_out(index, season):
    """What one team is ahead by, others are behind by."""
    # `net` is rounded to two decimals, so each team's product can be off by 0.005 a game
    for s in index['seasons']:
        teams = season(s)['teams']
        assert sum(t['net'] * t['g'] for t in teams.values()) == pytest.approx(0, abs=.005 * sum(t['g'] for t in teams.values()))
