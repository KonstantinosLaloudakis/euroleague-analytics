import json
import os

import pandas as pd
import pytest

import build_home_court as bh
import fetch_game_info
import home_court as hc
from season_config import CURRENT_SEASON as NOW, FIRST_BOX_SEASON
from tests.test_build_clubs import coach_file, game, put, round_robin, write

SEASONS = [2016, 2017, 2018]
CURRENT = 2018


def info_file(root, season, n):
    rows = [[gc, 'Hall', 'H1', 9000, 1000 * gc, 25, 20, 20, 25, 20, 20, 20, 20] for gc in range(1, n + 1)]
    pd.DataFrame(rows, columns=fetch_game_info.COLUMNS).to_csv(
        fetch_game_info.path(season, str(root / 'data_cache')), index=False)


def season_files(root, season, rows):
    write(root, season, rows)
    coach_file(root, season, 10)
    info_file(root, season, len({r['gamecode'] for r in rows}))


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(bh, 'BOX_SEASONS', SEASONS)
    monkeypatch.setattr(bh, 'CURRENT_SEASON', CURRENT)
    (tmp_path / 'data_cache').mkdir()
    (tmp_path / 'docs' / 'data').mkdir(parents=True)
    for s in SEASONS:
        season_files(tmp_path, s, round_robin(s))
    put(tmp_path / 'docs' / 'data' / '2017' / '6.json', {})
    return tmp_path


def out(root):
    return root / 'docs' / 'data' / 'home_court.json'


def read(root):
    return json.loads(out(root).read_text(encoding='utf-8'))


def test_the_file(root):
    assert bh.main([]) == 0
    d = read(root)
    assert list(d) == ['current', 'first', 'no_crowds', 'rows', 'spans', 'sources', 'double', 'groups', 'abroad',
                       'clubs', 'crowds', 'largest', 'lede', 'parts']
    assert (d['current'], d['first'], d['no_crowds']) == (CURRENT, 2016, hc.NO_CROWDS)
    assert d['rows'][0] == {'s': 2016, 'n': 6, 'win': 50.0, 'v': 0.0, 'e': d['rows'][0]['e'], 'crowd': 3500,
                            'known': 100.0}
    assert list(d['spans']) == ['new', 'around'] and d['spans']['new']['n'] == 12
    assert [q['v'] for q in d['sources']['quarters']] == [5, 0, 0, 5]
    assert d['abroad']['n'] == 0 and d['parts']['abroad'] is None and d['parts']['closed'] is None
    # by crowd, then by date; 2017 has a Replay file for game 6, the season being played needs none
    assert [(r['c'], r['s'], r['crowd'], r.get('r')) for r in d['largest']] == [
        ('CCC', 2016, 6000, None), ('BBB', 2016, 4000, None), ('AAA', 2016, 2000, None)]
    assert d['crowds']['s'] == 2017      # no club has three home games in the season being played


def test_a_second_run_writes_nothing(root, capsys):
    bh.main([])
    before = os.stat(out(root)).st_mtime_ns
    capsys.readouterr()
    assert bh.main([]) == 0
    assert os.stat(out(root)).st_mtime_ns == before and 'unchanged' in capsys.readouterr().out


def test_results_come_from_the_box_scores_and_a_replay_page_is_noted(root):
    season_files(root, 2017, round_robin(2017) + game(2017, 7, 'AAA', 'BBB', 100, 50))
    put(root / 'docs' / 'data' / '2017' / '7.json', {})
    assert bh.main([]) == 0
    top = {r['c']: r for r in read(root)['largest']}
    assert (top['AAA']['o'], top['AAA']['hs'], top['AAA']['as'], top['AAA']['r']) == ('BBB', 100, 50, True)


@pytest.mark.parametrize('empty', [True, False])
def test_a_season_that_has_not_started(root, empty):
    (root / 'data_cache' / f'player_games_{CURRENT}.csv').unlink()
    if empty:
        write(root, CURRENT, [])
    assert bh.main([]) == 0
    d = read(root)
    assert d['current'] is None and [r['s'] for r in d['rows']] == SEASONS[:2] and d['crowds']['s'] == 2017


def test_a_missing_games_list_of_the_current_season_is_a_warning(root, capsys):
    (root / 'data_cache' / f'game_info_{CURRENT}.csv').unlink()
    assert bh.main([]) == 0
    out_ = capsys.readouterr().out
    assert 'WARNING' in out_ and 'games abroad are not recognised' in out_
    row = read(root)['rows'][-1]
    assert (row['s'], row['n'], row['crowd'], row['known']) == (CURRENT, 6, None, 0.0)


def test_an_unlisted_arena_is_a_warning_and_the_file_is_written(root, capsys):
    path = root / 'data_cache' / f'game_info_{CURRENT}.csv'
    table = pd.read_csv(path)
    table.loc[0, ['arena', 'arena_code']] = 'Far Hall', 'F1'          # AAA's first home game
    table.to_csv(path, index=False)
    assert bh.main([]) == 0
    assert ('WARNING AAA played at home in Far Hall for the first time: if that is in another country, add it to '
            'home_court.ABROAD, else to home_court.AT_HOME') in capsys.readouterr().out.splitlines()
    assert out(root).exists()


def stops(root, capsys, message, code=1):
    out(root).write_text('old', encoding='utf-8')
    assert bh.main([]) == code
    assert out(root).read_text(encoding='utf-8') == 'old'
    found = capsys.readouterr()
    assert message in found.out + found.err


def test_a_missing_completed_season_stops_the_build(root, capsys):
    (root / 'data_cache' / 'player_games_2016.csv').unlink()
    stops(root, capsys, 'player_games_2016.csv is missing')


def test_a_missing_games_list_of_a_completed_season_stops_the_build(root, capsys):
    (root / 'data_cache' / 'game_info_2017.csv').unlink()
    stops(root, capsys, 'game_info_2017.csv is missing')


@pytest.mark.parametrize('module', [bh.fiba_seasons, bh.suproleague])
def test_a_fiba_folder_without_its_crowds_stops_the_build(root, capsys, monkeypatch, module):
    rows = bh.pd.DataFrame(round_robin(1999))[bh.SCORES]
    if module is bh.fiba_seasons:
        monkeypatch.setattr(module, 'load', lambda *a, **k: rows)
    else:
        monkeypatch.setattr(bh, 'load_supro', lambda *a: (rows, None))
    stops(root, capsys, 'crowds.csv is missing')


def test_a_missing_games_list_of_the_current_season_keeps_the_old_file_once_it_has_a_champion(root, capsys):
    final_four = [r for gc, (a, b) in enumerate([('AAA', 'BBB'), ('CCC', 'DDD'), ('AAA', 'CCC')], 7)
                  for r in game(CURRENT, gc, a, b, 90, 80, 'FF')]
    season_files(root, CURRENT, round_robin(CURRENT) + final_four)
    (root / 'data_cache' / f'game_info_{CURRENT}.csv').unlink()
    stops(root, capsys, f'game_info_{CURRENT}.csv is missing', code=0)


def test_a_broken_games_list_of_a_completed_season_stops_the_build(root, capsys):
    (root / 'data_cache' / 'game_info_2016.csv').write_text('a,b\n', encoding='utf-8')
    stops(root, capsys, 'game_info_2016.csv')


def test_a_broken_current_season_keeps_the_old_file(root, capsys):
    (root / 'data_cache' / f'player_games_{CURRENT}.csv').write_text('{', encoding='utf-8')
    stops(root, capsys, f'player_games_{CURRENT}.csv', code=0)


def test_a_broken_games_list_of_the_current_season_keeps_the_old_file(root, capsys):
    (root / 'data_cache' / f'game_info_{CURRENT}.csv').write_text('a,b\n', encoding='utf-8')
    stops(root, capsys, f'game_info_{CURRENT}.csv', code=0)


@pytest.mark.parametrize('code', [1, None])
def test_an_odd_code_in_the_current_games_list_keeps_the_old_file(root, capsys, code):
    path = root / 'data_cache' / f'game_info_{CURRENT}.csv'
    table = pd.read_csv(path).astype({'gamecode': 'Int64'})
    table.loc[1, 'gamecode'] = code                 # game 1 twice, or a game without its code
    table.to_csv(path, index=False)
    stops(root, capsys, f'game_info_{CURRENT}.csv: a game without its code, or a code twice', code=0)


def drop_last_game(root, season):
    path = root / 'data_cache' / f'game_info_{season}.csv'
    pd.read_csv(path).iloc[:-1].to_csv(path, index=False)


def test_a_current_games_list_behind_the_box_scores_is_a_warning(root, capsys):
    drop_last_game(root, CURRENT)
    assert bh.main([]) == 0
    assert f"game_info_{CURRENT}.csv lacks 1 of the season's games in the box scores" in capsys.readouterr().out
    assert read(root)['rows'][-1]['known'] < 100


def test_a_finished_games_list_behind_the_box_scores_stops_the_build(root, capsys):
    drop_last_game(root, 2017)
    stops(root, capsys, "game_info_2017.csv lacks 1 of the season's games in the box scores")


def test_a_lagging_list_of_a_season_just_finished_keeps_the_old_file(root, capsys):
    final_four = [r for gc, (a, b) in enumerate([('AAA', 'BBB'), ('CCC', 'DDD'), ('AAA', 'CCC')], 7)
                  for r in game(CURRENT, gc, a, b, 90, 80, 'FF')]
    season_files(root, CURRENT, round_robin(CURRENT) + final_four)
    drop_last_game(root, CURRENT)
    # code 0: a failed games list on the night of the final must not hold back the whole site's update
    stops(root, capsys, f"game_info_{CURRENT}.csv lacks 1 of the season's games", code=0)


def test_an_older_list_behind_is_not_forgiven_along_with_the_season_just_finished(root, capsys):
    final_four = [r for gc, (a, b) in enumerate([('AAA', 'BBB'), ('CCC', 'DDD'), ('AAA', 'CCC')], 7)
                  for r in game(CURRENT, gc, a, b, 90, 80, 'FF')]
    season_files(root, CURRENT, round_robin(CURRENT) + final_four)
    drop_last_game(root, CURRENT)
    drop_last_game(root, 2017)
    stops(root, capsys, "game_info_2017.csv lacks 1 of the season's games")


def test_box_scores_behind_the_schedule_keep_the_old_file(root, capsys):
    put(root / f'schedule_{CURRENT}.json', [{'played': 'true'}] * 9)
    stops(root, capsys, f'WARNING {CURRENT}', code=0)


def test_a_broken_fiba_folder_stops_the_build(root, capsys):
    (root / 'data_cache' / 'fiba').mkdir()
    stops(root, capsys, 'games.json')


# ── the real files ──

ROOT = os.path.join(os.path.dirname(__file__), '..')
CACHE, DATA = os.path.join(ROOT, 'data_cache'), os.path.join(ROOT, 'docs', 'data')
# The reference figures are of this day: the seasons before PINNED_CURRENT and its games to DAY. Later rounds and seasons
# change the games abroad, the clubs and the averages over seasons, so they are left out here.
PINNED_CURRENT, DAY = 2026, '2026-12-31'


@pytest.fixture(scope='module')
def real():
    loaded = bh.load(CACHE)
    if not loaded:
        pytest.skip(f'the box scores of {NOW} are behind its schedule, so nothing is loaded')
    return loaded


def pinned(games, box, info, *_):
    games = games[(games['season'] <= PINNED_CURRENT) & (games['date'] <= DAY)]
    return json.loads(json.dumps(bh.build(games, box, info, PINNED_CURRENT, lambda s, g: True)))


@pytest.fixture(scope='module')
def payload(real):
    return pinned(*real)


def to(figure, decimals):
    """A figure of the reference, given with `decimals`: the file's more exact one is within half of the last one."""
    return pytest.approx(figure, abs=.51 * 10 ** -decimals)


def test_the_real_file(payload):
    rows = {(r['s'], r.get('comp')): r for r in payload['rows']}
    for key, n, win, v, crowd in [((1991, None), 91, 58.2, 3.14, 4746), ((2000, 'S'), 180, 66.1, 4.31, 3628),
                                  ((2005, None), 216, 64.4, 4.38, None), ((2020, None), 306, 55.2, 2.93, 1944),
                                  ((2025, None), 343, 64.4, 3.53, 9536)]:
        r = rows[key]
        assert (r['n'], r['crowd']) == (n, crowd), key
        assert (r['win'], r['v']) == (to(win, 1), to(v, 2)), key
    s = payload['spans']
    assert (s['old']['n'], s['new']['n'], s['closed']['n'], s['around']['n']) == (1281, 5757, 306, 2196)
    assert [s[k]['v'] for k in ('old', 'new', 'around')] == [to(x, 2) for x in (5.11, 3.92, 3.77)]
    assert [payload['sources'][k]['v'] for k in ('two', 'three', 'ft')] == [to(x, 2) for x in (1.85, 0.95, 1.11)]
    assert payload['double']['v'] == pytest.approx(-0.55, abs=.02)
    assert [g['win'] for g in payload['groups']] == [to(x, 1) for x in (69.4, 69.5, 64.7, 53.9, 47.4)]
    assert (payload['abroad']['n'], payload['abroad']['w']) == (137, 82)
    clubs = {c['c']: (c['v'], c['e']) for c in payload['clubs']}
    assert [c for c, (v, e) in clubs.items() if abs(v) > e] == ['BAS', 'CSK'] and len(clubs) == 29
    for code, v, e in [('BAS', 2.36, 1.73), ('CSK', -2.05, 1.84), ('CIB', 1.70, 2.55)]:
        assert clubs[code] == (to(v, 2), to(e, 2)), code
    assert payload['largest'][0]['crowd'] == 22567


def test_the_clubs_of_the_league_alone(real):
    games = real[0]
    rows = hc.club_edges(games[(games['season'] >= FIRST_BOX_SEASON) & (games['season'] < PINNED_CURRENT)])
    clubs = {c['c']: (c['v'], c['e']) for c in rows}
    assert len(clubs) == 25
    for code, v, e in [('BAS', 2.23, 1.76), ('CIB', 5.04, 3.32), ('CSK', -3.04, 2.02)]:
        assert clubs[code] == (to(v, 2), to(e, 2)), code


@pytest.mark.parametrize('season', [2023, 2024, 2025])
def test_a_move_abroad_would_have_been_named(real, monkeypatch, season):
    """Each season replayed as the one being played, as if nobody had listed the games abroad."""
    games = real[0]
    games = games[games['season'] <= season]
    mine = games[(games['season'] == season) & games['abroad'] & (games['phase'] != 'FF')]
    before = games[games['season'] < season]
    moved_ = {(r.home, r.arena) for r in mine.itertuples()
              if not ((before['home'] == r.home) & ((before['arena'] == r.arena)
                                                    | (before['arena_code'] == r.arena_code))).any()}
    monkeypatch.setattr(hc, 'ABROAD', [])
    assert moved_ and moved_ <= set(hc.unlisted(games.assign(abroad=False)))


def test_every_arena_abroad_since_then_is_new_in_one_of_those_seasons(real, monkeypatch):
    games = real[0][real[0]['date'] <= DAY]
    listed = games[games['abroad'] & (games['season'] >= hc.ABROAD_SINCE) & (games['phase'] != 'FF')]
    monkeypatch.setattr(hc, 'ABROAD', [])
    named = {pair for s in range(hc.ABROAD_SINCE, PINNED_CURRENT + 1) for pair in hc.unlisted(games[games['season'] <= s])}
    assert set(zip(listed['home'], listed['arena'])) <= named


def test_todays_files_give_no_warning(real):
    """Up to the day the arenas were checked: a newcomer's own hall must not fail every night. The builder's warning
    in the log is for those."""
    games = real[0]
    assert hc.unlisted(games[games['date'] <= DAY]) == []


def test_the_stored_games_lists_are_not_behind(capsys):
    if not bh.load(CACHE):
        pytest.skip(f'the box scores of {NOW} are behind its schedule')
    assert 'lacks' not in capsys.readouterr().out


def test_the_slips_are_games_of_the_league(real):
    games = real[0]
    found = games[[key in hc.SLIPS for key in zip(games['season'], games['gamecode'])]]
    assert sorted(found['home']) == ['AVE', 'CSK', 'CSK', 'MAL', 'PAN', 'ROM'] and not found['abroad'].any()


def test_without_fiba_it_starts_with_the_league(monkeypatch):
    monkeypatch.setattr(bh.fiba_seasons, 'load', lambda *a, **k: None)
    monkeypatch.setattr(bh, 'load_supro', lambda *a: None)
    loaded = bh.load(CACHE)
    if not loaded:
        pytest.skip(f'the box scores of {NOW} are behind its schedule')
    d = pinned(*loaded)
    assert d['first'] == 2000 and 'old' not in d['spans']
    assert '1990s' not in d['parts']['worth']['text'] and all(d['parts'].values())


def test_the_committed_file_is_that_of_the_data(payload):
    """Of the seasons before PINNED_CURRENT; what later games change is only checked against the file's own sentences."""
    with open(os.path.join(DATA, 'home_court.json'), encoding='utf-8') as f:
        committed = json.load(f)
    found = hc.findings(committed)
    assert (committed['lede'], committed['parts']) == (found['lede'], found['parts'])

    def finished(rows):
        return [r for r in rows if r['s'] < PINNED_CURRENT]

    assert finished(committed['rows']) == finished(payload['rows'])
    # the season before: after a rollover, until the file is rebuilt
    assert committed['current'] in (None, NOW - 1, NOW) and committed['rows'][-1]['s'] <= NOW
