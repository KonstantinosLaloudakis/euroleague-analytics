import json
import os

import numpy as np
import pandas as pd

import build_impact as bi
from season_config import ALL_SEASONS

S1, S2 = ALL_SEASONS[-2], ALL_SEASONS[-1]
TEAMS = ['AAA', 'BBB', 'CCC', 'DDD']
BOX_COLS = ['season', 'gamecode', 'date', 'phase', 'round', 'team', 'opp', 'home', 'won', 'team_pts', 'opp_pts',
            'player_id', 'player_name', 'starter', 'minutes', 'pts', 'fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta',
            'oreb', 'dreb', 'reb', 'ast', 'stl', 'tov', 'blk', 'blk_against', 'pf', 'fd', 'pir', 'plus_minus']


def _roster(t):
    return [f'{TEAMS[t][0]}{i:02d}' for i in range(10)]


def _write_season(root, season, home_first, seed, traded=False, games=24):
    """Four 10-man rosters; gamecode 1 is AAA vs BBB with `home_first` at home."""
    rng = np.random.default_rng(seed)
    codes = [c for t in range(4) for c in _roster(t)]
    idx = {c: i for i, c in enumerate(codes)}
    st = {k: [] for k in ('g', 'ta', 'tb', 'a', 'b', 'pa', 'pb', 'poss', 'sec')}
    rows = []
    for g in range(1, games + 1):
        ta, tb = (0, 1) if g == 1 else (int(x) for x in rng.choice(4, 2, replace=False))
        home = ta if (g == 1 and home_first == 'AAA') or (g > 1 and g % 2) else tb
        if g == 1 and home_first == 'BBB':
            home = tb
        for _ in range(12):
            poss = float(rng.uniform(4, 14))
            st['g'].append(g)
            st['ta'].append(TEAMS[ta])
            st['tb'].append(TEAMS[tb])
            st['a'].append(sorted(idx[c] for c in rng.choice(_roster(ta), 5, replace=False)))
            st['b'].append(sorted(idx[c] for c in rng.choice(_roster(tb), 5, replace=False)))
            st['pa'].append(int(rng.integers(3, 20)))
            st['pb'].append(int(rng.integers(3, 20)))
            st['poss'].append(round(poss, 2))
            st['sec'].append(60)
        pts = {ta: int(rng.integers(70, 100)), tb: int(rng.integers(70, 100))}
        for t, o in ((ta, tb), (tb, ta)):
            for i, c in enumerate(_roster(t)):
                team = TEAMS[t]
                if traded and c == 'A00' and g in (1, 2):
                    team = 'BBB' if t == 0 else team
                m = 25.0 - i if team == TEAMS[t] else 10.0
                rows.append([season, g, '2025-10-01', 'RS', g, team, TEAMS[o], t == home, pts[t] > pts[o], pts[t],
                             pts[o], c, f'NAME {c}', i < 5, m, 10 + i, 3, 6, 1, 3, 2, 3, 1, 3, 4, 2, 1, 2, 0, 0, 2,
                             2, 8, 0])
    onoff = {'season': season, 'games': games, 'stats': [], 'players': [{'code': c, 'name': f'ONOFF {c}'} for c in codes],
             'stints': st, 'box': []}
    os.makedirs(os.path.join(root, 'onoff'), exist_ok=True)
    os.makedirs(os.path.join(root, 'cache'), exist_ok=True)
    with open(os.path.join(root, 'onoff', f'{season}.json'), 'w', encoding='utf-8') as f:
        json.dump(onoff, f)
    pd.DataFrame(rows, columns=BOX_COLS).to_csv(os.path.join(root, 'cache', f'player_games_{season}.csv'), index=False)


def _dirs(tmp_path):
    root = str(tmp_path)
    return dict(onoff_dir=os.path.join(root, 'onoff'), cache_dir=os.path.join(root, 'cache'),
                out_dir=os.path.join(root, 'impact'))


def _run_all(tmp_path, traded=False):
    _write_season(str(tmp_path), S1, 'AAA', 1, traded=traded)
    _write_season(str(tmp_path), S2, 'BBB', 2)
    d = _dirs(tmp_path)
    assert bi.main(['--all'], **d) == 0
    return d


def _load(d, name):
    with open(os.path.join(d['out_dir'], name), encoding='utf-8') as f:
        return json.load(f)


def test_home_keyed_by_season_and_gamecode(tmp_path):
    _write_season(str(tmp_path), S1, 'AAA', 1)
    _write_season(str(tmp_path), S2, 'BBB', 2)
    d = _dirs(tmp_path)
    st1, box1 = bi.load_season(S1, d['onoff_dir'], d['cache_dir'])
    st2, box2 = bi.load_season(S2, d['onoff_dir'], d['cache_dir'])
    homes = bi.home_by_game(pd.concat([box1, box2]))
    assert homes[(S1, 1)] == 'AAA' and homes[(S2, 1)] == 'BBB'
    assert st1[0]['home'] == 1 and st2[0]['home'] == -1   # game 1: AAA is side A in both seasons
    pooled = st1 + st2
    assert pooled[0]['home'] == 1 and pooled[len(st1)]['home'] == -1


def test_traded_player_lists_both_teams_most_minutes_first(tmp_path):
    d = _run_all(tmp_path, traded=True)
    row = next(r for r in _load(d, f'{S1}.json')['rows'] if r['code'] == 'A00')
    assert row['team'] == 'AAA' and row['teams'] == ['AAA', 'BBB']


def test_missing_current_season_exits_zero_and_writes_nothing(tmp_path):
    d = _dirs(tmp_path)
    assert bi.main([], **d) == 0
    assert not os.path.exists(d['out_dir'])


def test_window_sizes_at_start_of_history():
    assert bi.window_for(ALL_SEASONS[0]) == [ALL_SEASONS[0]] * 2
    assert bi.window_for(ALL_SEASONS[1]) == [ALL_SEASONS[0], ALL_SEASONS[1]]
    assert bi.window_for(ALL_SEASONS[5]) == [ALL_SEASONS[3], ALL_SEASONS[5]]


def test_wins3_is_sum_of_single_season_wins(tmp_path):
    d = _run_all(tmp_path)
    f1, f2 = _load(d, f'{S1}.json'), _load(d, f'{S2}.json')
    assert f2['window'] == [S1, S2]
    w1 = {r['code']: r['wins'] for r in f1['rows']}
    assert f2['rows']
    for r in f2['rows']:
        assert abs(r['wins3'] - round(r['wins'] + w1.get(r['code'], 0.0), 2)) < 0.011
    assert set(f2['rows'][0]) == {'code', 'name', 'team', 'teams', 'gp', 'min', 'poss', 'rapm', 'orapm', 'drapm',
                                  'basic', 'prior', 'wins', 'rapm3', 'orapm3', 'drapm3', 'poss3', 'wins3', 'q', 'q3'}


def test_default_run_rebuilds_current_season_from_existing_index(tmp_path):
    d = _run_all(tmp_path)
    before = _load(d, f'{S2}.json')
    assert bi.main([], **d) == 0
    assert _load(d, f'{S2}.json') == before
    assert _load(d, 'index.json')['constants']['current_season'] == S2


def test_current_season_threshold():
    assert bi.min_poss_current(10) == 150
    assert bi.min_poss_current(38) == 500
    assert bi.min_poss_current(19) == 250


def _row(code, season_wins, poss=800, q=True, rapm3=1.0, q3=True):
    return {'code': code, 'name': code, 'team': 'AAA', 'teams': ['AAA'], 'gp': 20, 'min': 400, 'poss': poss,
            'rapm': 1.0, 'orapm': 0.5, 'drapm': 0.5, 'basic': 1.0, 'prior': 0.0, 'wins': season_wins,
            'rapm3': rapm3, 'orapm3': 0.5, 'drapm3': 0.5, 'poss3': 2000, 'wins3': season_wins, 'q': q, 'q3': q3}


def test_index_lists_are_top_100_and_qualifying_only(tmp_path):
    out = str(tmp_path)
    for s in (S1, S2):
        rows = [_row(f'Q{i:03d}', i / 10) for i in range(150)]
        rows += [_row(f'N{i:03d}', 50.0, poss=100, q=False, q3=False) for i in range(5)]
        with open(os.path.join(out, f'{s}.json'), 'w') as f:
            json.dump({'season': s, 'window': [s - 1, s], 'rows': rows}, f)
    index, players = bi.build_index(out, {'current_season': S2})
    assert [len(index[k]) for k in ('career', 'seasons_best', 'peaks', 'windows_all')] == [0, 100, 100, 100]
    assert all(not c['code'].startswith('N') for k in ('seasons_best', 'peaks', 'windows_all') for c in index[k])
    assert len({p['code'] for p in index['peaks']}) == 100
    assert players['N000']['rank'] is None and players['N000']['peak3'] is None
    assert players['Q149']['series'][0]['q'] is True


def test_career_needs_three_qualifying_seasons(tmp_path):
    out = str(tmp_path)
    for s in (S1, S2, S2 + 1):
        with open(os.path.join(out, f'{s}.json'), 'w') as f:
            json.dump({'season': s, 'window': [s - 1, s],
                       'rows': [_row('AAA1', 2.0), _row('BBB1', 1.0, q=(s != S1))]}, f)
    index, players = bi.build_index(out, {})
    assert [c['code'] for c in index['career']] == ['AAA1']
    assert index['career'][0]['wins'] == 6.0 and index['career'][0]['seasons'] == 3
    assert players['AAA1']['rank'] == 1 and players['BBB1']['rank'] is None
    assert players['BBB1']['wins'] == 3.0


def test_gp_max_counts_regular_season_only_and_threshold_is_capped():
    rows = [{'gamecode': g, 'team': t, 'phase': 'RS' if g <= 38 else 'PO'} for g in range(1, 44) for t in ('AAA', 'BBB')]
    assert bi._gp_max(pd.DataFrame(rows)) == 38
    assert bi.min_poss_current(bi._gp_max(pd.DataFrame(rows))) == 500
    assert bi.min_poss_current(45) == 500


def _spy_fit(monkeypatch):
    import impact
    calls = []
    real = impact.fit_rapm

    def spy(stints, feats, alpha=None):
        calls.append(alpha)
        return real(stints, feats, alpha=alpha)
    monkeypatch.setattr(impact, 'fit_rapm', spy)
    return calls


def test_modal_alpha_ties_go_to_the_larger():
    assert bi.modal_alpha([1000, 5000, 5000, 1000, 100]) == 5000
    assert bi.modal_alpha([1000, 1000, 5000]) == 1000


def test_all_stores_one_alpha_and_default_run_uses_it(tmp_path, monkeypatch):
    calls = _spy_fit(monkeypatch)
    d = _run_all(tmp_path)
    alpha = _load(d, 'index.json')['constants']['alpha']
    n = 2
    assert calls[:n] == [None] * n and all(a == alpha for a in calls[n:]) and len(calls) > n
    for r in _load(d, f'{S2}.json')['rows']:
        assert abs(r['rapm'] - r['orapm'] - r['drapm']) < 0.02
    calls.clear()
    assert bi.main([], **d) == 0
    assert calls and all(a == alpha for a in calls)


def test_default_run_without_stored_alpha_runs_all(tmp_path, monkeypatch):
    d = _run_all(tmp_path)
    idx = _load(d, 'index.json')
    del idx['constants']['alpha']
    with open(os.path.join(d['out_dir'], 'index.json'), 'w') as f:
        json.dump(idx, f)
    calls = _spy_fit(monkeypatch)
    assert bi.main([], **d) == 0
    assert None in calls and _load(d, 'index.json')['constants']['alpha'] is not None


def test_calculate_rapm_uses_stored_alpha_and_falls_back_to_none(tmp_path, monkeypatch):
    import calculate_rapm
    d = _run_all(tmp_path)
    alpha = _load(d, 'index.json')['constants']['alpha']
    out = tmp_path / 'out'
    out.mkdir()
    calls = _spy_fit(monkeypatch)
    kw = dict(onoff_dir=d['onoff_dir'], cache_dir=d['cache_dir'], out_dir=str(out))
    assert calculate_rapm.main(impact_dir=d['out_dir'], **kw) == 0
    assert calls == [alpha]
    calls.clear()
    assert calculate_rapm.main(impact_dir=str(tmp_path / 'nope'), **kw) == 0
    assert calls == [None]


def test_window_start_is_the_players_first_season_in_the_window(tmp_path):
    out = str(tmp_path)
    for s in (S1, S2):
        rows = [_row('LONG', 1.0)] + ([_row('NEW', 1.0)] if s == S2 else [])
        with open(os.path.join(out, f'{s}.json'), 'w') as f:
            json.dump({'season': s, 'window': [S1 - 1, s], 'rows': rows}, f)
    index, players = bi.build_index(out, {})
    start = {(w['code'], w['season']): w['start'] for w in index['windows_all']}
    assert start[('LONG', S1)] == S1 and start[('LONG', S2)] == S1
    assert start[('NEW', S2)] == S2
    assert players['NEW']['peak3']['start'] == S2


def test_current_season_without_stints_writes_nothing(tmp_path):
    d = _run_all(tmp_path)
    path = os.path.join(d['onoff_dir'], f'{S2}.json')
    with open(path, encoding='utf-8') as f:
        onoff = json.load(f)
    onoff['stints'] = {k: [] for k in onoff['stints']}
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(onoff, f)
    before = {n: _load(d, n) for n in os.listdir(d['out_dir'])}
    assert bi.main([], **d) == 0
    assert {n: _load(d, n) for n in os.listdir(d['out_dir'])} == before
