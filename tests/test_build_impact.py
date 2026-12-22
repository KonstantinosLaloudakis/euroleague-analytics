import json
import os

import numpy as np
import pandas as pd

import build_impact as bi
import impact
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
    """The box model of every fit_rapm call, in order."""
    import impact
    calls = []
    real = impact.fit_rapm

    def spy(stints, box, model=None):
        calls.append(model)
        return real(stints, box, model)
    monkeypatch.setattr(impact, 'fit_rapm', spy)
    return calls


def _bytes(d):
    out = {}
    for name in os.listdir(d['out_dir']):
        with open(os.path.join(d['out_dir'], name), 'rb') as f:
            out[name] = f.read()
    return out


def test_all_stores_the_model_and_every_fit_uses_it(tmp_path, monkeypatch):
    import impact
    calls = _spy_fit(monkeypatch)
    d = _run_all(tmp_path)
    constants = _load(d, 'index.json')['constants']
    model = constants['box_model']
    assert model['features'] == impact.FEATURES and any(model['o']) and any(model['d'])
    assert constants['alpha_player'] == impact.ALPHA_PLAYER and constants['alpha_team'] == impact.ALPHA_TEAM
    assert constants['prior_weight'] == impact.PRIOR_WEIGHT and 'alpha' not in constants
    assert len(calls) == 3 and all(m == model for m in calls)      # two seasons and one window
    for r in _load(d, f'{S2}.json')['rows']:
        assert abs(r['rapm'] - r['orapm'] - r['drapm']) < 0.02
    assert any(r['prior'] for r in _load(d, f'{S2}.json')['rows'])
    calls.clear()
    assert bi.main([], **d) == 0
    assert len(calls) == 2 and all(m == model for m in calls)


def test_default_run_after_all_and_a_second_all_change_no_file(tmp_path):
    d = _run_all(tmp_path)
    before = _bytes(d)
    assert bi.main([], **d) == 0
    assert _bytes(d) == before
    assert bi.main(['--all'], **d) == 0
    assert _bytes(d) == before


def test_current_season_never_enters_the_weights(tmp_path):
    d = _run_all(tmp_path)
    before, rows = _load(d, 'index.json')['constants']['box_model'], _load(d, f'{S2}.json')['rows']
    _write_season(str(tmp_path), S2, 'BBB', 99, games=30)
    assert bi.main(['--all'], **d) == 0
    assert _load(d, 'index.json')['constants']['box_model'] == before
    assert _load(d, f'{S2}.json')['rows'] != rows


def test_default_run_without_a_usable_box_model_runs_all(tmp_path, monkeypatch):
    d = _run_all(tmp_path)
    before = _bytes(d)
    for damage in ('missing', 'other features'):
        idx = _load(d, 'index.json')
        if damage == 'missing':
            del idx['constants']['box_model']
        else:
            idx['constants']['box_model']['features'] = ['pts']
        with open(os.path.join(d['out_dir'], 'index.json'), 'w') as f:
            json.dump(idx, f)
        assert bi.stored_constants(d['out_dir']) is None
        assert bi.main([], **d) == 0
        assert _bytes(d) == before


def test_calculate_rapm_gives_the_ratings_of_the_season_file(tmp_path, monkeypatch):
    import calculate_rapm
    monkeypatch.setenv('EUROLEAGUE_ROUND_SUFFIX', '')
    d = _run_all(tmp_path)
    assert bi.main([], **d) == 0
    out = tmp_path / 'out'
    out.mkdir()
    kw = dict(onoff_dir=d['onoff_dir'], cache_dir=d['cache_dir'], out_dir=str(out))
    assert calculate_rapm.main(impact_dir=d['out_dir'], **kw) == 0
    got = {r['code']: r for r in json.loads((out / 'rapm_ratings.json').read_text(encoding='utf-8'))}
    want = {r['code']: r for r in _load(d, f'{S2}.json')['rows']}
    assert len(got) == 40
    for code, r in got.items():
        w = want[code]
        assert [r['RAPM'], r['ORAPM'], r['DRAPM'], r['RAPM_basic'], r['prior']] == \
            [w['rapm'], w['orapm'], w['drapm'], w['basic'], w['prior']]
    calls = _spy_fit(monkeypatch)
    assert calculate_rapm.main(impact_dir=str(tmp_path / 'nope'), **kw) == 0
    assert calls == [None]
    rows = json.loads((out / 'rapm_ratings.json').read_text(encoding='utf-8'))
    assert rows and all(r['prior'] == 0 for r in rows)


def test_first_game_of_a_season_is_rated(tmp_path):
    _write_season(str(tmp_path), S1, 'AAA', 1)
    _write_season(str(tmp_path), S2, 'BBB', 2, games=1)
    d = _dirs(tmp_path)
    assert bi.main(['--all'], **d) == 0
    before = _bytes(d)
    assert bi.main([], **d) == 0
    assert _bytes(d) == before
    rows = _load(d, f'{S2}.json')['rows']
    assert len(rows) == 20 and all(np.isfinite(r['rapm']) and np.isfinite(r['rapm3']) for r in rows)


def test_stints_carry_their_gamecode(tmp_path):
    _write_season(str(tmp_path), S1, 'AAA', 1)
    d = _dirs(tmp_path)
    stints, box = bi.load_season(S1, d['onoff_dir'], d['cache_dir'])
    assert {s['g'] for s in stints} == set(box['gamecode']) == set(range(1, 25))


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


def test_committed_index_was_built_with_the_current_features_and_settings():
    # None means someone changed impact.py without `build_impact.py --all`: CI would rebuild every season.
    constants = bi.stored_constants(os.path.join(os.path.dirname(__file__), '..', 'docs', 'data', 'impact'))
    assert constants is not None and constants['box_model'] is not None


def test_changed_settings_make_the_stored_constants_unusable(tmp_path, monkeypatch):
    constants = {**impact.SETTINGS, 'box_model': {'features': impact.FEATURES}}
    (tmp_path / 'index.json').write_text(json.dumps({'constants': constants}), encoding='utf-8')
    assert bi.stored_constants(str(tmp_path)) == constants
    for key in impact.SETTINGS:
        with monkeypatch.context() as m:
            m.setitem(impact.SETTINGS, key, -1)
            assert bi.stored_constants(str(tmp_path)) is None


def test_three_season_rating_needs_possessions_in_its_last_season():
    constants = {**{k: 1 for k in ('replacement', 'points_per_win')}, 'current_season': S2 + 1, 'min_poss_current': 0,
                 'min_poss_last_current': 40, 'min_poss_season': 500, 'min_poss_3': 1500, 'min_poss_last': 100}
    def frame(poss):
        cols = ('rapm', 'orapm', 'drapm', 'rapm_basic', 'prior')
        return pd.DataFrame([{'code': c, 'poss': p, **{k: 0.0 for k in cols}} for c, p in poss.items()])
    box = pd.DataFrame([dict(player_id=c, player_name=c, team='AAA', gamecode=1, minutes=5.0, date='2020-10-01')
                        for c in ('LOW', 'EDGE')])
    single, window = frame({'LOW': 99, 'EDGE': 100}), frame({'LOW': 2000, 'EDGE': 2000})
    rows = {r['code']: r for r in bi.season_rows(S2, single, window, {}, box, constants)}
    assert not rows['LOW']['q3'] and rows['EDGE']['q3']
    # the current season's floor is scaled by games played
    rows = {r['code']: r for r in bi.season_rows(S2 + 1, single, window, {}, box, constants)}
    assert rows['LOW']['q3']
    assert (bi.min_poss_last_current(0), bi.min_poss_last_current(19), bi.min_poss_last_current(40)) == (0, 50, 100)
