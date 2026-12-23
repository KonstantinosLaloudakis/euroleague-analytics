import json
import os

import numpy as np
import pytest

import build_projections as bp
from season_config import COMPLETED_SEASONS
from tests.test_build_clubs import coach_file, put, write

ROOT = os.path.join(os.path.dirname(__file__), '..')
PAST = list(range(2009, 2020))
TEAMS = ['AAA', 'BBB', 'CCC']
SQUAD = 4


def box(season, gc, team, opp, home, pts, opp_pts, players, phase='RS'):
    """One team's box score: the players' own numbers around their level; the team's shots on the first one."""
    rng = np.random.default_rng([season, gc, TEAMS.index(team)])
    out = []
    for i, code in enumerate(players):
        base = 4 + 3 * (sum(map(ord, code)) % 5) + (season + sum(map(ord, code))) % 3
        scored = int(base + rng.integers(0, 5))
        out.append(dict(
            {c: 0 for c in bp.clubs.USECOLS}, season=season, gamecode=gc, date=f'{season}-{10 + gc // 28:02d}-{1 + gc % 28:02d}',
            phase=phase, team=team, opp=opp, home=home, won=pts > opp_pts, team_pts=pts, opp_pts=opp_pts, starter=True,
            minutes=20.0 + int(rng.integers(0, 6)), player_id=code, player_name=f'{code}, P', pts=scored, reb=scored // 3,
            ast=scored // 4, pir=scored - 2, fg2m=20 if i == 0 else 0, fg2a=40 if i == 0 else 0,
            fta=10 if i == 0 else 0, ftm=8 if i == 0 else 0, oreb=10 if i == 0 else 0, dreb=20 if i == 0 else 0,
            tov=12 if i == 0 else 0))
    return out


def squads(season):
    return {t: [f'{t}{i}' for i in range(SQUAD)] for t in TEAMS}


def season_rows(season, rounds=4, champion=True, players=None):
    """`rounds` round robins (four games a team in each), and a Final Four that AAA wins."""
    players = players or squads(season)
    points = dict(zip(TEAMS, (90, 85, 80)))
    pairs = [(a, b) for a in TEAMS for b in TEAMS if a != b] * rounds
    games = [(a, b, points[a], points[b], 'RS') for a, b in pairs]
    if champion:
        games += [(a, b, 80, 75, 'FF') for a, b in (('AAA', 'BBB'), ('CCC', 'BBB'), ('AAA', 'CCC'))]
    return [row for gc, (a, b, x, y, phase) in enumerate(games, 1)
            for row in box(season, gc, a, b, True, x, y, players[a], phase)
            + box(season, gc, b, a, False, y, x, players[b], phase)]


def impact_file(root, season):
    put(root / 'docs' / 'data' / 'impact' / f'{season}.json',
        {'rows': [{'code': c, 'rapm': (i + season % 4) / 2 - 1, 'wins': 1.0, 'q': True}
                  for i, c in enumerate(p for t in TEAMS for p in squads(season)[t])]})


def season(root, s, **kw):
    rows = season_rows(s, **kw)
    write(root, s, rows)
    coach_file(root, s, max(r['gamecode'] for r in rows))
    impact_file(root, s)


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(bp, 'ALL_SEASONS', PAST + [2020])
    monkeypatch.setattr(bp, 'CURRENT_SEASON', 2020)
    (tmp_path / 'data_cache').mkdir()
    for s in PAST:
        season(tmp_path, s)
    put(tmp_path / 'data_cache' / 'birth_dates.json',
        {f'{t}{i}': {'name': '', 'birthDate': f'{1980 + 5 * i}-02-01T00:00:00'}
         for t in TEAMS for i in range(SQUAD) if f'{t}{i}' != 'CCC3'})
    return tmp_path


def path(root):
    return root / 'docs' / 'data' / 'projections.json'


def read(root):
    return json.loads(path(root).read_text(encoding='utf-8'))


def players(view):
    return {p['c']: p for p in view['players']}


def fixtures(root, left, played=0):
    """schedule_2020.json: `played` games already in the box scores and `left[team]` fixtures of each team still to play."""
    rows = [{'gamecode': f'E2020_{g}', 'round': 'RS', 'played': 'true', 'homecode': 'AAA', 'awaycode': 'BBB'}
            for g in range(1, played + 1)]
    rows += [{'gamecode': 'E2020_1', 'round': 'RS', 'played': 'true', 'homecode': t, 'awaycode': t} for t in TEAMS]
    rows += [{'gamecode': f'E2020_{100 * (i + 1) + n}', 'round': 'RS', 'played': 'false', 'homecode': t, 'awaycode': 'ZZZ'}
             for i, t in enumerate(TEAMS) for n in range(left.get(t, 0))]
    put(root / 'schedule_2020.json', rows)


def open_season(root, rounds, left=20):
    season(root, 2020, rounds=rounds, champion=False)
    fixtures(root, dict.fromkeys(TEAMS, left))


def rests(d):
    return {p['c']: [v[5:] for k, v in p['s'].items() if k != 'impact'] for p in d['now']['players']}


@pytest.mark.parametrize('empty', [False, True])
def test_before_the_first_game_there_is_only_next_season(root, empty):
    if empty:
        write(root, 2020, [])
    assert bp.main([]) == 0
    d = read(root)
    assert list(d) == ['stats', 'now', 'next', 'test'] and d['stats'] == ['impact', 'min', 'pts', 'reb', 'ast', 'pir']
    assert d['now'] is None and d['next']['season'] == 2020 and len(d['next']['players']) == 12
    p = d['next']['players'][0]
    assert list(p) == ['c', 'n', 't', 'age', 'ls', 'why', 's'] and (p['c'], p['t'], p['ls']) == ('AAA0', 'AAA', 2019)
    assert list(p['s']) == d['stats'] and all(len(v) == 4 and None not in v for v in p['s'].values())
    exp, lo, hi, last = p['s']['pts']
    assert 0 <= lo < exp < hi and last > 0
    assert [x['c'] for x in d['next']['players']] == sorted(x['c'] for x in d['next']['players'])


def test_after_a_few_games_there_is_no_rest_of_the_season_yet(root):
    open_season(root, 1)
    assert bp.main([]) == 0
    d = read(root)
    assert d['next'] is None and d['now']['season'] == 2020 and d['now']['over'] is False
    p = players(d['now'])['AAA0']
    assert list(p) == ['c', 'n', 't', 'age', 'gp', 'mpg', 'ls', 'why', 's'] and p['gp'] == 4 and p['mpg'] > 10
    for v in p['s'].values():
        assert len(v) == 8 and v[4] is not None and v[5:] == [None] * 3


def test_mid_season_the_rest_of_the_season_is_projected_but_not_for_impact(root):
    open_season(root, 2)
    assert bp.main([]) == 0
    s = players(read(root)['now'])['BBB1']['s']
    assert s['impact'][5:] == [None] * 3
    for stat in ('min', 'pts', 'reb', 'ast', 'pir'):
        exp, _, _, _, now, rest, low, high = s[stat]
        assert min(exp, now) - 0.1 <= rest <= max(exp, now) + 0.1 and low < rest < high


def test_no_rest_of_the_season_for_a_club_with_fewer_than_8_games_left(root):
    season(root, 2020, rounds=2, champion=False)
    fixtures(root, {'AAA': 8, 'BBB': 7})                        # CCC has none left
    assert bp.main([]) == 0
    for code, found in rests(read(root)).items():
        if code.startswith('AAA'):
            assert all(None not in r for r in found), code
        else:
            assert found == [[None] * 3] * 5, code


def test_a_fixture_already_in_the_box_scores_is_not_left_to_play(root):
    open_season(root, 2)
    rows = [{'gamecode': f'E2020_{g}', 'round': 'RS', 'played': 'false', 'homecode': 'AAA', 'awaycode': 'BBB'}
            for g in range(1, 13)]                              # the schedule lags behind the box scores
    put(root / 'schedule_2020.json', rows)
    assert bp.main([]) == 0
    assert all(found == [[None] * 3] * 5 for found in rests(read(root)).values())


@pytest.mark.parametrize('schedule', [None, [], '{', [{'gamecode': 'E2020_1', 'played': 'true'}],
                                      [{'gamecode': 'E2020_99', 'played': 'false', 'homecode': 'X', 'awaycode': 'Y'}] * 9])
def test_without_a_usable_schedule_nobody_has_a_rest_of_the_season(root, capsys, schedule):
    season(root, 2020, rounds=2, champion=False)
    if isinstance(schedule, str):
        (root / 'schedule_2020.json').write_text(schedule)
    elif schedule is not None:
        put(root / 'schedule_2020.json', schedule)
    assert bp.main([]) == 0
    d = read(root)
    assert all(found == [[None] * 3] * 5 for found in rests(d).values())
    assert all(None not in v[:5] for p in d['now']['players'] for k, v in p['s'].items() if k != 'impact')
    assert 'WARNING' in capsys.readouterr().out


def test_with_a_champion_the_season_is_over_and_next_season_opens(root):
    season(root, 2020)
    assert bp.main([]) == 0
    d = read(root)
    assert d['now']['over'] is True and d['next']['season'] == 2021 and d['test']['last'] == 2020
    assert all(v[5:] == [None] * 3 for p in d['now']['players'] for v in p['s'].values())
    assert players(d['next'])['AAA0']['ls'] == 2020


def test_newcomers_gaps_a_change_of_club_and_no_birth_date(root):
    mine = squads(2020)
    mine['AAA'] = ['AAA0', 'AAA1', 'AAA2', 'NEW0']
    for s in (2018, 2019):                                      # AAA3 is away for two seasons
        season(root, s, players={**squads(s), 'AAA': ['AAA0', 'AAA1', 'AAA2']})
    mine['AAA'].append('AAA3')
    rows = season_rows(2020, rounds=2, champion=False, players=mine)
    for r in rows:
        if r['player_id'] == 'BBB0' and r['gamecode'] > 6:      # moves to CCC, spelled differently there
            r.update(team='CCC', player_name='ŽŽŽ, B JR.')
    write(root, 2020, rows)
    coach_file(root, 2020, 12)
    assert bp.main([]) == 0
    now = read(root)['now']
    listed = players(now)
    assert now['none'] == [['NEW0', 'NEW0, P', 'AAA']] and 'NEW0' not in listed
    assert listed['AAA3']['ls'] == 2017
    assert (listed['BBB0']['t'], listed['BBB0']['n']) == ('CCC', 'ŽŽŽ, B JR.')
    assert listed['CCC3']['age'] is None
    assert not {'age', 'young'} & {w[0] for found in listed['CCC3']['why'].values() for w in found}


def test_a_missing_impact_file_leaves_impact_out_for_that_season(root, capsys):
    (root / 'docs' / 'data' / 'impact' / '2019.json').unlink()
    assert bp.main([]) == 0
    assert '2019.json' in capsys.readouterr().out
    s = players(read(root)['next'])['AAA0']['s']
    assert s['impact'][0] is not None and s['impact'][3] is None and None not in s['pts']


def test_a_last_season_far_from_the_usual_level_is_the_reason(root):
    put(root / 'docs' / 'data' / 'impact' / '2019.json',
        {'rows': [{'code': 'AAA0', 'rapm': 8.0, 'wins': 1.0, 'q': True},
                  {'code': 'BBB0', 'rapm': -8.0, 'wins': 1.0, 'q': True},
                  {'code': 'CCC0', 'rapm': 0.0, 'wins': 1.0, 'q': True}]})
    assert bp.main([]) == 0
    found = players(read(root)['next'])
    assert ['above'] in found['AAA0']['why']['impact'] and ['below'] in found['BBB0']['why']['impact']
    for stat in ('pts', 'reb'):                 # only impact was unusual, so no other stat says so
        assert not {('above',), ('below',)} & {tuple(w) for w in found['AAA0']['why'].get(stat, [])}
    for row in found.values():
        assert [s for s in bp.pr.STATS if s in row['why']] == list(row['why']) and all(row['why'].values())


def test_without_birth_dates_nobody_has_an_age(root, capsys):
    (root / 'data_cache' / 'birth_dates.json').unlink()
    assert bp.main([]) == 0 and 'birth_dates.json' in capsys.readouterr().out
    assert {p['age'] for p in read(root)['next']['players']} == {None}


def test_the_test_block(root):
    assert bp.main([]) == 0
    t = read(root)['test']
    assert (t['first'], t['last'], t['seasons']) == (2012, 2019, 8)
    assert list(t['stats']) == ['impact', 'min', 'pts', 'reb', 'ast', 'pir'] and list(t['rest']) == list(t['stats'])[1:]
    for s in t['stats'].values():
        assert s['of'] == 8 and 0 <= s['won'] <= 8 and 0 <= s['inside'] <= 1
    assert all(1 <= r['k'] <= 60 and r['of'] == 7 for r in t['rest'].values())
    assert t['misses']['season'] == 2019 and len(t['misses']['rows']) == 5
    errors = [abs(r[3] - r[4]) for r in t['misses']['rows']]
    assert errors == sorted(errors, reverse=True)


def test_a_second_run_rewrites_nothing_and_the_bytes_are_the_same(root, capsys):
    open_season(root, 2)
    assert bp.main([]) == 0
    before, written = path(root).read_bytes(), path(root).stat().st_mtime_ns
    capsys.readouterr()
    assert bp.main([]) == 0 and path(root).stat().st_mtime_ns == written
    assert 'unchanged' in capsys.readouterr().out
    path(root).unlink()
    assert bp.main([]) == 0 and path(root).read_bytes() == before


@pytest.mark.parametrize('broken', ['player_games_2018.csv', 'coaches_2018.json'])
def test_a_completed_season_without_data_is_an_error(root, capsys, broken):
    (root / 'data_cache' / broken).unlink()
    assert bp.main([]) == 1 and not path(root).exists()
    err = capsys.readouterr().err
    assert '2018' in err and 'nothing written' in err


@pytest.mark.parametrize('trouble', ['lost', 'behind', 'unreadable', 'phase'])
def test_trouble_with_the_current_season_keeps_the_old_file(root, capsys, trouble):
    open_season(root, 2)
    fixtures(root, dict.fromkeys(TEAMS, 20), played=12)
    assert bp.main([]) == 0
    before = path(root).read_bytes()
    current = root / 'data_cache' / 'player_games_2020.csv'
    if trouble == 'lost':
        current.unlink()
    elif trouble == 'behind':
        write(root, 2020, season_rows(2020, rounds=1, champion=False))
    elif trouble == 'unreadable':
        current.write_text('')
    else:
        write(root, 2020, [{**r, 'phase': 'XX'} for r in season_rows(2020, rounds=2, champion=False)])
    assert bp.main([]) == 0 and path(root).read_bytes() == before
    out = capsys.readouterr()
    assert '2020' in out.out + out.err


# ── the real caches, completed seasons only ──

@pytest.fixture(scope='module')
def real(tmp_path_factory):
    out = tmp_path_factory.mktemp('projections') / 'projections.json'
    with pytest.MonkeyPatch.context() as mp:
        mp.chdir(ROOT)
        mp.setattr(bp, 'ALL_SEASONS', [s for s in COMPLETED_SEASONS if s <= 2025])
        mp.setattr(bp, 'CURRENT_SEASON', 2025)
        assert bp.main(['--out', str(out)]) == 0
    return json.loads(out.read_text(encoding='utf-8'))['test']


# improvement over "same as last year" (spec), how far off it may be, seasons the projection must win
PUBLISHED = {'impact': (14, 2, 13), 'min': (11, 2, 13), 'pts': (10, 2, 13), 'reb': (11, 2, 13), 'ast': (5, 4, 9),
             'pir': (11, 2, 13)}


@pytest.mark.parametrize('stat', PUBLISHED)
def test_on_past_seasons_the_projections_do_what_the_design_says(real, stat):
    gain, off, won = PUBLISHED[stat]
    s = real['stats'][stat]
    assert 100 * (1 - s['proj'] / s['same']) == pytest.approx(gain, abs=off)
    assert s['of'] == 14 and s['won'] >= won and 0.76 <= s['inside'] <= 0.86


def test_on_past_seasons_the_rest_of_the_season_beats_the_average_so_far(real):
    for stat, r in real['rest'].items():
        assert r['mix'] < r['now'] and r['of'] >= 10 and 0.76 <= r['inside'] <= 0.86, stat
    assert {s: r['k'] for s, r in real['rest'].items()} == pytest.approx(
        {'min': 5, 'pts': 6, 'reb': 8, 'ast': 6, 'pir': 8}, abs=2)


# ── the committed file ──

def test_the_committed_file_is_small_and_in_order():
    built = os.path.join(ROOT, 'docs', 'data', 'projections.json')
    with open(built, encoding='utf-8') as f:
        d = json.load(f)
    assert os.path.getsize(built) < 250_000
    for view in (d['now'], d['next']):
        if view:
            codes = [p['c'] for p in view['players']]
            assert codes == sorted(codes) and len(codes) == len(set(codes))
    if d['next']:
        assert len(d['next']['players']) > 100
    if d['now'] and d['now']['over']:      # an open season can hold few players after its first games
        assert len(d['now']['players']) > 100
