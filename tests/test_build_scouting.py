"""build_scouting.py: the Scouting Report's files."""
import json
import os

import numpy as np
import pandas as pd
import pytest

import build_scouting as bs
import scouting
from tests.test_build_clubs import coach_file, put, write

ROOT = os.path.join(os.path.dirname(__file__), '..')


# ── The page's files ─────────────────────────────────────────────────────────

PAST = list(range(2009, 2020))
OPEN = 2020
TEAMS = ['AAA', 'BBB', 'CCC']


def squads(season):
    """Five players a club; the first two go to the next club every season."""
    base = {t: [f'{t}{i}' for i in range(5)] for t in TEAMS}
    turn = season % len(TEAMS)
    out = {t: base[t][2:] for t in TEAMS}
    for i, t in enumerate(TEAMS):
        out[TEAMS[(i + turn) % len(TEAMS)]] += base[t][:2]
    return out


def box(season, gc, team, opp, home, players):
    rng = np.random.default_rng([season, gc, TEAMS.index(team)])
    out = []
    for code in players:
        level = 1 + sum(map(ord, code)) % 3
        twos, threes, ft = int(level + rng.integers(2, 5)), int(rng.integers(0, 4)), int(rng.integers(0, 4))
        out.append(dict(
            {c: 0 for c in bs.clubs.USECOLS}, season=season, gamecode=gc, date=f'{season}-10-{gc:02d}', phase='RS',
            team=team, opp=opp, home=home, won=home, team_pts=80 if home else 70, opp_pts=70 if home else 80,
            starter=True, minutes=24.0 + int(rng.integers(0, 6)), player_id=code, player_name=f'{code}, P',
            fg2m=twos, fg2a=twos + 3, fg3m=threes // 2, fg3a=threes + 2, ftm=ft, fta=ft + 1,
            pts=2 * twos + 3 * (threes // 2) + ft, oreb=level, dreb=2 * level, reb=3 * level,
            ast=int(rng.integers(0, 5)), tov=int(rng.integers(0, 3))))
    return out


def season_rows(season, rounds=3, champion=True, players=None):
    """`rounds` round robins (four games a team in each), and a Final Four that AAA wins."""
    players = players or squads(season)
    games = [(a, b, 'RS') for a in TEAMS for b in TEAMS if a != b] * rounds
    if champion:
        games += [(a, b, 'FF') for a, b in (('AAA', 'BBB'), ('CCC', 'BBB'), ('AAA', 'CCC'))]
    rows = []
    for gc, (a, b, phase) in enumerate(games, 1):
        game = box(season, gc, a, b, True, players[a]) + box(season, gc, b, a, False, players[b])
        rows += [{**r, 'phase': phase} for r in game]
    return rows


def season(root, s, **kw):
    rows = season_rows(s, **kw)
    write(root, s, rows)
    coach_file(root, s, max(r['gamecode'] for r in rows))
    codes = sorted({r['player_id'] for r in rows})
    put(root / 'data_cache' / f'roles_{s}.json', {c: [30, 60] for c in codes})
    shots = [(f'P{c}   ', action, x, y) for c in codes for action, x, y in
             (('2FGM', 10, 20), ('3FGA', -700, 100), ('LAYUPMD', 0, 30), ('FTM', -1, -1), ('2FGA', 0, 0))]
    (root / 'data').mkdir(exist_ok=True)
    pd.DataFrame(shots, columns=['ID_PLAYER', 'ID_ACTION', 'COORD_X', 'COORD_Y']).to_csv(
        root / 'data' / f'shot_data_{s}_{s}.csv', index=False)


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(bs, 'ALL_SEASONS', PAST + [OPEN])
    monkeypatch.setattr(bs, 'CURRENT_SEASON', OPEN)
    (tmp_path / 'data_cache').mkdir()
    for s in PAST:
        season(tmp_path, s)
    season(tmp_path, OPEN, champion=False)
    put(tmp_path / 'data_cache' / 'birth_dates.json', {'AAA0': {'name': '', 'birthDate': '1995-02-01T00:00:00'}})
    return tmp_path


def out(root):
    return root / 'docs' / 'data' / 'scouting'


def read(root, name='index.json'):
    return json.loads((out(root) / name).read_text(encoding='utf-8'))


def files(root):
    return {p.name: p.stat().st_mtime_ns for p in out(root).glob('*.json')}


def test_the_files(root):
    assert bs.main([]) == 0
    index = read(root)
    assert list(index) == ['season', 'over', 'players', 'clubs', 'sd', 'lasting', 'after']
    assert index['season'] == OPEN and index['over'] is False and len(index['players']) == 15
    p = index['players'][0]
    assert list(p) == ['c', 'n', 't', 'age', 's', 'gp', 'mpg', 'pts', 'v', 'p', 'l']
    assert (p['c'], p['n'], p['age'], p['s'], p['gp']) == ('AAA0', 'AAA0, P', 25, OPEN, 12)
    assert list(p['v']) == ['asd', 'used', 'f3', 'efg', 'ftr'] and p['v']['asd'] == 0.5
    assert list(p['p']) == ['tov', 'oreb', 'dreb'] and all(0 <= x <= 1 for x in p['p'].values())
    assert p['l']['s'] == OPEN and list(p['l']['v']) == list(scouting.LASTING)
    assert set(index['clubs']) == set(TEAMS)
    stats = index['clubs']['AAA']
    assert list(stats) == ['fg3_rate', 'efg', 'tov_rate', 'oreb_rate', 'dreb_rate', 'fta_rate', 'gp']
    assert stats['gp'] == 12
    assert not any('tm' in x for x in index['players'])     # nobody played for two clubs
    assert stats['efg'][1] in (1, 2, 3) and stats['efg'][2] == 3
    assert list(index['sd']) == ['asd', 'used', 'f3'] and index['sd']['used'] > 0 and index['sd']['f3'] >= 0
    # numbers without a range only for a player without a qualifying season
    assert all(('b' in x) == (x['l'] is None) for x in index['players'])
    assert index['lasting']
    for r in index['lasting']:
        assert list(r) == ['k', 'a', 'b', 'lo', 'hi', 'n', 'inside', 'checked', 'quarters', 'r', 'stayed'] + (
            ['scaled'] if r['k'] in scouting.SCALED else [])
    assert len(index['after']) == 8 and all(list(r) == ['when', 'group', 'kind', 'n', 'less', 'min', 'pts']
                                            for r in index['after'])
    mine = read(root, 'AAA0.json')
    assert list(mine) == ['c', 'seasons'] and [s['s'] for s in mine['seasons']] == PAST + [OPEN]
    s = mine['seasons'][0]
    assert list(s) == ['s', 't', 'gp', 'mpg', 'asd', 'lg', 'shots']
    first = next(t for t, codes in squads(PAST[0]).items() if 'AAA0' in codes)
    assert s['t'] == [first] and s['asd'] == [30, 60] and s['lg'] == 0.5
    # free throws and shots without a place are not on the map
    assert s['shots'] == [[10, 20, 1], [-700, 100, 0], [0, 30, 1]]


def test_two_clubs_in_the_season_of_his_numbers(root):
    rows = season_rows(OPEN, champion=False)
    # AAA0 plays his first games for the club he is at, the rest for the next one
    mine = sorted((r for r in rows if r['player_id'] == 'AAA0'), key=lambda r: r['gamecode'])
    first = mine[0]['team']
    other = next(t for t in TEAMS if t != first)
    for r in mine[6:]:
        r['team'], r['opp'] = other, first
    write(root, OPEN, rows)
    assert bs.main([]) == 0
    players = {p['c']: p for p in read(root)['players']}
    assert (players['AAA0']['t'], players['AAA0']['tm']) == (other, [first, other])
    assert [c for c, p in players.items() if 'tm' in p] == ['AAA0']


def test_the_turnover_place_is_the_share_he_turns_it_over_less_than():
    players = pd.DataFrame({'player': ['few', 'some', 'many'], 'tov': [0.1, 0.2, 0.3], 'oreb': [0.1, 0.2, 0.3],
                            'dreb': [0.1, 0.2, 0.3]})
    got = bs.places(players)
    # turnovers: fewer is ahead of more players; rebounds: more is
    assert [got[p]['tov'] for p in ('few', 'some', 'many')] == [1.0, 0.5, 0.0]
    assert [got[p]['oreb'] for p in ('few', 'some', 'many')] == [0.0, 0.5, 1.0]


def test_a_second_run_changes_nothing_and_an_unlisted_player_loses_his_file(root, capsys):
    put(out(root) / 'GONE.json', {})
    assert bs.main([]) == 0
    first = files(root)
    assert 'GONE.json' not in first and len(first) == 16
    assert bs.main([]) == 0 and files(root) == first
    mine = squads(OPEN)
    mine['AAA'] = mine['AAA'][:-1]
    season(root, OPEN, champion=False, players=mine)
    assert bs.main([]) == 0
    assert set(first) - set(files(root)) == {f"{squads(OPEN)['AAA'][-1]}.json"}


@pytest.mark.parametrize('empty', [False, True])
def test_without_games_of_the_current_season_the_page_stays_on_the_last(root, empty):
    (root / 'data_cache' / f'player_games_{OPEN}.csv').unlink()
    (root / 'data_cache' / f'roles_{OPEN}.json').unlink()
    if empty:
        write(root, OPEN, [])
    assert bs.main([]) == 0
    index = read(root)
    assert index['season'] == 2019 and index['over'] is True and index['players']


@pytest.mark.parametrize('name', ['player_games_2012.csv', 'roles_2012.json'])
@pytest.mark.parametrize('broken', [False, True])
def test_a_completed_season_that_cannot_be_read_stops_the_run(root, name, broken):
    path = root / 'data_cache' / name
    path.write_text('{') if broken else path.unlink()
    assert bs.main([]) == 1
    assert not out(root).exists()


# a missing box score file of the current season is not trouble: it is a season without games
@pytest.mark.parametrize('name, broken', [('player_games_2020.csv', True), ('roles_2020.json', True),
                                          ('roles_2020.json', False)])
def test_trouble_with_the_current_season_keeps_the_old_files(root, name, broken):
    assert bs.main([]) == 0
    first = files(root)
    path = root / 'data_cache' / name
    path.write_text('{') if broken else path.unlink()
    assert bs.main([]) == 0 and files(root) == first


def test_the_assisted_baskets_are_counted_before_the_page(root):
    pd.DataFrame([(1, 'AAA', 'PAAA0', '2FGM'), (1, 'AAA', 'PAAA1', 'AS')], columns=bs.PBP_COLUMNS).to_csv(
        root / 'data_cache' / f'pbp_{OPEN}.csv', index=False)
    assert bs.main([]) == 0
    assert read(root, 'AAA0.json')['seasons'][-1]['asd'] == [1, 1]


def test_play_by_play_of_a_completed_season_that_cannot_be_read(root):
    # --all reads every season; none has play-by-play here
    assert bs.main(['--all']) == 1
    assert not out(root).exists()


def test_a_season_without_shots_only_warns(root, capsys):
    (root / 'data' / 'shot_data_2009_2009.csv').unlink()
    assert bs.main([]) == 0
    seasons = read(root, 'AAA0.json')['seasons']
    assert seasons[0]['shots'] == [] and seasons[1]['shots']
    assert 'shot_data_2009_2009.csv' in capsys.readouterr().out


# ── The committed files ──────────────────────────────────────────────────────

DATA = os.path.join(ROOT, 'docs', 'data', 'scouting')


@pytest.fixture(scope='module')
def committed():
    with open(os.path.join(DATA, 'index.json'), encoding='utf-8') as f:
        return json.load(f)


def test_every_listed_player_has_a_file(committed):
    assert committed['players']
    assert {f"{p['c']}.json" for p in committed['players']} | {'index.json'} == set(os.listdir(DATA))


def test_lasting_rows_are_the_checked_ones(committed):
    assert committed['lasting'] and all(0.70 <= r['inside'] <= 0.90 for r in committed['lasting'])


def test_the_wider_ranges_hold_in_every_quarter(committed):
    rows = {r['k']: r for r in committed['lasting']}
    for k in ('ast36', 'reb36'):
        assert rows[k]['scaled'] is True and min(rows[k]['quarters']) >= 0.65, (k, rows[k]['quarters'])


def test_loyd_after_19_games(committed):
    loyd = next((p for p in committed['players'] if p['c'] == '009754'), None)
    # the numbers of the written report; they move with every later game
    if committed['season'] != 2026 or loyd is None or loyd['gp'] != 19:
        pytest.skip('not Loyd after 19 games of 2026-27')
    assert (round(loyd['v']['asd'], 2), round(loyd['v']['f3'], 2)) == (0.68, 0.61)


def test_regulars_who_moved_during_a_season_all_scored_less(committed):
    row = next(r for r in committed['after'] if (r['when'], r['group'], r['kind']) == ('during', 'high', 'moved'))
    assert row['n'] >= 17
    last = committed['season'] if committed['over'] else committed['season'] - 1
    if last == 2025:
        assert row['n'] == row['less'] == 17
