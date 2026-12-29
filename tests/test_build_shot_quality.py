import json
import os
import shutil

import numpy as np
import pandas as pd
import pytest

import build_shot_quality as bsq
import shot_zones
from season_config import ALL_SEASONS, CURRENT_SEASON

SEASONS = ALL_SEASONS[-3:]
TEAMS = ['AAA', 'BBB', 'CCC', 'DDD']
PAIRS = [(0, 1), (2, 3), (0, 2), (1, 3), (0, 3), (1, 2)]
GAMES = 40
SHOTS = 30
ACTIONS = ['2FGM', '2FGA', '3FGM', '3FGA']


def _pair(season, g):
    return PAIRS[(g - 1 + SEASONS.index(season)) % 6]


def _write_season(root, season, seed, traded=False):
    rng = np.random.default_rng(seed)
    shots, box = [], []
    for g in range(1, GAMES + 1):
        for t in _pair(season, g):
            for i in range(3):
                code = f'{TEAMS[t][0]}{i:02d}'
                team = TEAMS[t]
                if traded and code == 'A00' and g <= 12:
                    team = 'DDD'
                is_home = t == _pair(season, g)[0]
                won = is_home == (g % 2 == 0)
                box.append([season, g, '2025-10-01', 'RS', g, team, 'XXX', is_home, won, 80 if won else 70,
                            70 if won else 80, code, f'NAME {code}', True, 20.0, 2])
                for _ in range(SHOTS):
                    action = str(rng.choice(ACTIONS))
                    three = action.startswith('3')
                    d = rng.uniform(650, 800) if three else rng.uniform(20, 300)
                    ang = rng.uniform(-1.4, 1.4)
                    shots.append([season, 'RS', 1, g, team, f'P{code}', f'SHOT {code}', action,
                                  int(d * np.sin(ang)), int(d * np.cos(ang))])
    cols = ['season', 'gamecode', 'date', 'phase', 'round', 'team', 'opp', 'home', 'won', 'team_pts', 'opp_pts',
            'player_id', 'player_name', 'starter', 'minutes', 'ftm']
    os.makedirs(os.path.join(root, 'cache'), exist_ok=True)
    os.makedirs(os.path.join(root, 'data'), exist_ok=True)
    pd.DataFrame(box, columns=cols).to_csv(os.path.join(root, 'cache', f'player_games_{season}.csv'), index=False)
    pd.DataFrame(shots, columns=['Season', 'Phase', 'Round', 'Gamecode', 'TEAM', 'ID_PLAYER', 'PLAYER',
                                 'ID_ACTION', 'COORD_X', 'COORD_Y']
                 ).to_csv(os.path.join(root, 'data', f'shot_data_{season}_{season}.csv'), index=False)


def _dirs(tmp_path):
    root = str(tmp_path)
    return dict(root=root, cache_dir=os.path.join(root, 'cache'), out_dir=os.path.join(root, 'shots'))


def _run_all(tmp_path, traded=False):
    for i, s in enumerate(SEASONS):
        _write_season(str(tmp_path), s, i + 1, traded=traded and s == SEASONS[-1])
    d = _dirs(tmp_path)
    assert bsq.main(['--all'], **d) == 0
    return d


def _load(d, name):
    with open(os.path.join(d['out_dir'], name), encoding='utf-8') as f:
        return json.load(f)


def test_min_fga_current():
    assert bsq.min_fga_current(10) == 50
    assert bsq.min_fga_current(38) == 150
    assert bsq.min_fga_current(19) == 75


def test_opponent_keyed_by_season_and_gamecode(tmp_path):
    for i, s in enumerate(SEASONS[:2]):
        _write_season(str(tmp_path), s, i + 1)
    d = _dirs(tmp_path)
    for s in SEASONS[:2]:
        df = bsq.load_season(s, d['root'], d['cache_dir'])
        g1 = df[df['Gamecode'] == 1]
        a, b = (TEAMS[i] for i in _pair(s, 1))
        assert set(zip(g1['team'], g1['opp'])) == {(a, b), (b, a)}


def test_traded_player_one_row_teams_by_attempts(tmp_path):
    d = _run_all(tmp_path, traded=True)
    rows = [r for r in _load(d, f'{SEASONS[-1]}.json')['players'] if r['code'] == 'A00']
    assert len(rows) == 1
    assert rows[0]['team'] == 'AAA'
    assert rows[0]['teams'] == ['AAA', 'DDD']


def test_missing_current_season_exits_zero_writes_nothing(tmp_path):
    d = _dirs(tmp_path)
    assert bsq.main([], **d) == 0
    assert not os.path.exists(d['out_dir'])


def test_default_run_keeps_stored_constants(tmp_path, monkeypatch):
    d = _run_all(tmp_path)
    before = _load(d, 'index.json')['constants']

    def boom(*a, **k):
        raise AssertionError('pooled rates recomputed in the default run')
    monkeypatch.setattr(bsq, 'pooled_counts', boom)
    assert bsq.main([], **d) == 0
    after = _load(d, 'index.json')['constants']
    assert after['pooled_rates'] == before['pooled_rates']
    assert after['stability'] == before['stability']
    assert after['current_season'] == CURRENT_SEASON


def test_default_run_uses_stored_k(tmp_path, monkeypatch):
    d = _run_all(tmp_path)
    name = f'{CURRENT_SEASON}.json'
    before = _load(d, name)
    monkeypatch.setattr(bsq, 'PRIOR_K', 10_000)  # a code change to k must not leak into the CI run
    assert bsq.main([], **d) == 0
    assert _load(d, name) == before


def test_files_are_valid_json_without_nan(tmp_path):
    d = _run_all(tmp_path)
    for name in ('index.json', 'players.json', f'{SEASONS[-1]}.json'):
        with open(os.path.join(d['out_dir'], name), encoding='utf-8') as f:
            json.loads(f.read(), parse_constant=lambda c: pytest.fail(f'{c} in {name}'))


def test_players_json_threshold_and_rank_only_for_qualifiers(tmp_path):
    d = _run_all(tmp_path)
    players = _load(d, 'players.json')
    index = _load(d, 'index.json')
    assert players and all(p['fga'] >= 100 for p in players.values())
    ranked = [c for c, p in players.items() if p['rank'] is not None]
    assert ranked
    for c in ranked:
        assert players[c]['fga'] >= 1000 and len(players[c]['series']) >= 3
    assert {r['code'] for r in index['career']} <= set(ranked)
    assert sorted(players[c]['rank'] for c in ranked) == list(range(1, len(ranked) + 1))


def test_lists_top_100_ranked_by_pae(tmp_path):
    d = _run_all(tmp_path)
    index = _load(d, 'index.json')
    players = _load(d, 'players.json')
    assert len(index['career']) == sum(1 for p in players.values() if p['rank'] is not None)
    for key in ('career', 'seasons_best'):
        lst = index[key]
        assert 0 < len(lst) <= (len(index['career']) if key == 'career' else 100)
        pae = [r['pae'] for r in lst]
        assert pae == sorted(pae, reverse=True)
    q = [r['quality'] for r in index['quality_best']]
    assert q == sorted(q, reverse=True)
    assert index['seasons'] == SEASONS
    assert [r['season'] for r in index['league']] == SEASONS


def test_team_defence_mirrors_opponent_offence(tmp_path):
    d = _run_all(tmp_path)
    teams = _load(d, f'{SEASONS[-1]}.json')['teams']
    assert sum(t['def']['pts'] for t in teams) == sum(t['off']['pts'] for t in teams)
    assert sum(t['def']['fga'] for t in teams) == sum(t['off']['fga'] for t in teams)


def test_career_rank_counts_seasons_played_not_qualifying_seasons(tmp_path):
    def row(fga, q):
        return {'code': '000001', 'name': 'A, B', 'team': 'AAA', 'fga': fga, 'pts': fga, 'xpts': fga * 0.9,
                'quality': 0.9, 'making': 0.1, 'pae': fga * 0.1, 'q': q}
    for s in (2020, 2021, 2022):
        with open(tmp_path / f'{s}.json', 'w', encoding='utf-8') as f:
            json.dump({'players': [row(400, True)] if s == 2020 else [row(400, False)],
                       'league': {}}, f)
    constants = {'min_fga_career': 1000, 'min_seasons_career': 3}
    index, players = bsq.build_index(str(tmp_path), constants)
    assert players['000001']['rank'] == 1
    assert index['career'][0]['seasons'] == 3


def test_all_writes_games_files_and_win_b(tmp_path):
    d = _run_all(tmp_path)
    index = _load(d, 'index.json')
    assert index['constants']['win_b'] > 0
    assert isinstance(index['constants']['win_a'], float)
    assert index['constants']['win_fit']['a'] == index['constants']['win_a']
    assert index['constants']['win_fit']['n'] == GAMES * len(SEASONS)
    assert index['games_seasons'] == SEASONS
    for s in SEASONS:
        g = _load(d, os.path.join('games', f'{s}.json'))
        assert g['season'] == s and len(g['games']) == GAMES and g['skipped'] == 0
        assert all(0 <= r['p'] <= 1 for r in g['games'])
        assert g['standings'] and len(g['steals']) <= 25


def test_default_run_reuses_stored_win_b(tmp_path):
    d = _run_all(tmp_path)
    before = _load(d, 'index.json')['constants']
    path = os.path.join(d['out_dir'], 'games', f'{CURRENT_SEASON}.json')
    os.remove(path)
    assert bsq.main([], **d) == 0
    after = _load(d, 'index.json')['constants']
    assert after['win_b'] == before['win_b'] and after['win_a'] == before['win_a']
    assert after['win_fit'] == before['win_fit']
    assert os.path.exists(path)


@pytest.mark.parametrize('missing', ['win_b', 'win_a'])
def test_default_run_without_win_b_skips_games(tmp_path, capsys, missing):
    d = _run_all(tmp_path)
    index = _load(d, 'index.json')
    del index['constants'][missing]
    with open(os.path.join(d['out_dir'], 'index.json'), 'w', encoding='utf-8') as f:
        json.dump(index, f)
    shutil.rmtree(os.path.join(d['out_dir'], 'games'))
    capsys.readouterr()
    assert bsq.main([], **d) == 0
    assert 'no win_b' in capsys.readouterr().out
    assert not os.path.exists(os.path.join(d['out_dir'], 'games'))
    assert _load(d, 'index.json')['steals_all'] == []


def test_steals_all_spans_seasons(tmp_path):
    d = _run_all(tmp_path)
    steals = _load(d, 'index.json')['steals_all']
    assert {r['season'] for r in steals} == set(SEASONS)
    assert len(steals) <= 50
    xm = [r['xmargin'] for r in steals]
    assert xm == sorted(xm) and all(x < 0 for x in xm)


def test_games_flag_rewrites_games_files_only(tmp_path):
    d = _run_all(tmp_path)
    before = {s: _load(d, f'{s}.json') for s in SEASONS}
    index = _load(d, 'index.json')['constants']
    for s in SEASONS:
        os.remove(os.path.join(d['out_dir'], 'games', f'{s}.json'))
    assert bsq.main(['--games'], **d) == 0
    after = _load(d, 'index.json')['constants']
    assert {s: _load(d, f'{s}.json') for s in SEASONS} == before
    assert after == index and after['three_keep'] == 0.5
    for s in SEASONS:
        g = _load(d, os.path.join('games', f'{s}.json'))
        assert g['threes'] and g['three_pct'] > 0
        assert abs(sum(r['luck'] * r['gp'] for r in g['threes'])) < 0.05 * sum(r['gp'] for r in g['threes'])


def test_games_flag_without_an_index_writes_nothing(tmp_path, capsys):
    d = _dirs(tmp_path)
    assert bsq.main(['--games'], **d) == 1
    assert 'nothing written' in capsys.readouterr().out


def test_default_run_writes_luck_and_keeps_the_carry_over(tmp_path):
    d = _run_all(tmp_path)
    before = _load(d, 'index.json')['constants']['making_carry']
    os.remove(os.path.join(d['out_dir'], 'games', f'{CURRENT_SEASON}.json'))
    assert bsq.main([], **d) == 0
    assert _load(d, 'index.json')['constants']['making_carry'] == before
    assert _load(d, os.path.join('games', f'{CURRENT_SEASON}.json'))['threes']


def _snapshot(d):
    out = {}
    for base, _, names in os.walk(d['out_dir']):
        for name in names:
            with open(os.path.join(base, name), 'rb') as f:
                out[os.path.relpath(os.path.join(base, name), d['out_dir'])] = f.read()
    return out


def _without_luck(obj):
    if isinstance(obj, dict):
        return {k: _without_luck(v) for k, v in obj.items() if k not in ('var', 'beyond', 'chance')}
    return [_without_luck(v) for v in obj] if isinstance(obj, list) else obj


def test_luck_fields_in_season_index_and_players_files(tmp_path, monkeypatch):
    monkeypatch.setattr(bsq, 'MIN_FGA_CAREER', 300)
    d = _run_all(tmp_path)
    rows = _load(d, f'{SEASONS[0]}.json')['players']
    assert all(r['var'] > 0 for r in rows)
    index = _load(d, 'index.json')
    assert index['career']
    for c in index['career']:
        seasons = [r for s in SEASONS for r in _load(d, f'{s}.json')['players'] if r['code'] == c['code']]
        assert c['var'] == pytest.approx(sum(r['var'] for r in seasons), abs=0.002)
    assert not any({'var', 'beyond'} & set(r) for r in index['seasons_best'] + index['quality_best'])
    done = {s: _load(d, f'{s}.json')['players'] for s in SEASONS if s != CURRENT_SEASON}
    assert index['chance'] == bsq.sq.chance_summary(done)


def test_only_players_in_the_list_are_marked(tmp_path, monkeypatch):
    monkeypatch.setattr(bsq, 'MIN_FGA_CAREER', 300)
    monkeypatch.setattr(bsq.sq, 'mark_beyond', lambda rows: [r.update(beyond=True) for r in rows] and None)
    monkeypatch.setattr(bsq, 'MIN_FGA_SEASON', 10_000)   # nobody qualifies in a finished season
    d = _run_all(tmp_path)
    assert not any('beyond' in r for r in _load(d, f'{SEASONS[0]}.json')['players'])
    ranked = {c['code'] for c in _load(d, 'index.json')['career']}
    players = _load(d, 'players.json')
    assert ranked and {c for c, p in players.items() if p.get('beyond')} == ranked


def test_seasons_flag_only_adds_the_luck_fields(tmp_path, monkeypatch):
    d = _run_all(tmp_path)
    new = _snapshot(d)
    for name, raw in new.items():
        with open(os.path.join(d['out_dir'], name), 'w', encoding='utf-8', newline='') as f:
            json.dump(_without_luck(json.loads(raw)), f, separators=(',', ':'), ensure_ascii=False)
    old = _snapshot(d)
    assert old != new

    def boom(*a, **k):
        raise AssertionError('pooled rates recomputed')
    monkeypatch.setattr(bsq, 'pooled_counts', boom)
    assert bsq.main(['--seasons'], **d) == 0
    after = _snapshot(d)
    assert after == new
    for name in old:
        assert _without_luck(json.loads(after[name])) == json.loads(old[name])
    assert bsq.main(['--seasons'], **d) == 0
    assert _snapshot(d) == after
    assert bsq.main([], **d) == 0
    assert _snapshot(d) == after


def test_seasons_flag_without_an_index_writes_nothing(tmp_path, capsys):
    d = _dirs(tmp_path)
    assert bsq.main(['--seasons'], **d) == 1
    assert 'nothing written' in capsys.readouterr().out
    assert not os.path.exists(d['out_dir'])


def test_a_season_file_without_var_does_not_break_the_build(tmp_path, monkeypatch):
    monkeypatch.setattr(bsq, 'MIN_FGA_CAREER', 300)
    d = _run_all(tmp_path)
    old = _load(d, f'{SEASONS[0]}.json')
    with open(os.path.join(d['out_dir'], f'{SEASONS[0]}.json'), 'w', encoding='utf-8') as f:
        json.dump(_without_luck(old), f)
    assert bsq.main([], **d) == 0
    index = _load(d, 'index.json')
    codes = {r['code'] for r in old['players']}
    for c in index['career']:
        if c['code'] in codes:
            assert 'var' not in c and 'beyond' not in c
    assert index['chance']['fade']['n'] == 0 and index['chance']['again']['n'] == 0


def test_all_writes_the_zone_files(tmp_path):
    d = _run_all(tmp_path)
    for s in SEASONS:
        z, main = _load(d, f'zones/{s}.json'), _load(d, f'{s}.json')
        assert sum(n for n, _ in z['league'].values()) + z['left_out'][0] == main['league']['fga']
    assert set(_load(d, 'zones/career.json')['lists']) == set(shot_zones.ZONES)


def test_zones_flag_writes_only_the_zone_files(tmp_path):
    d = _run_all(tmp_path)
    new = _snapshot(d)
    shutil.rmtree(os.path.join(d['out_dir'], 'zones'))
    os.remove(os.path.join(d['out_dir'], 'index.json'))     # the zone files need no stored rates
    before = _snapshot(d)
    assert bsq.main(['--zones'], **d) == 0
    after = _snapshot(d)
    assert {name: raw for name, raw in after.items() if not name.startswith('zones')} == before
    assert after == {**before, **{name: raw for name, raw in new.items() if name.startswith('zones')}}


def test_default_run_writes_this_season_and_the_careers(tmp_path):
    d = _run_all(tmp_path)
    new = _snapshot(d)
    for name in (f'{CURRENT_SEASON}.json', 'career.json'):
        os.remove(os.path.join(d['out_dir'], 'zones', name))
    assert bsq.main([], **d) == 0
    assert _snapshot(d) == new


def test_careers_stay_when_a_season_file_is_missing(tmp_path, capsys):
    d = _run_all(tmp_path)
    os.remove(os.path.join(d['out_dir'], 'zones', f'{SEASONS[0]}.json'))
    career = os.path.join(d['out_dir'], 'zones', 'career.json')
    with open(career, 'w', encoding='utf-8') as f:
        f.write('yesterday')
    capsys.readouterr()
    assert bsq.main([], **d) == 0
    assert str(SEASONS[0]) in capsys.readouterr().out
    with open(career, encoding='utf-8') as f:
        assert f.read() == 'yesterday'


def test_the_season_being_played_has_a_scaled_minimum(tmp_path):
    d = _run_all(tmp_path)
    gp_max = bsq.load_season(CURRENT_SEASON, d['root'], d['cache_dir']).attrs['gp_max']
    floor = bsq.min_fga_current(gp_max)
    assert floor < bsq.MIN_FGA_SEASON
    assert _load(d, f'zones/{CURRENT_SEASON}.json')['min'] == shot_zones.season_min(floor)
    assert _load(d, f'zones/{SEASONS[0]}.json')['min'] == shot_zones.MIN_SEASON
