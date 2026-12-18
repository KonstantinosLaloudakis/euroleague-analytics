"""Per-season lineup and on/off files persist when a season's CSV is absent (as in CI)."""
import json
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import build_onoff
import calculate_lineups
import garbage_time
from lineup_utils import extract_stints_detailed, order_lineup_cols
from onoff import season_payload
from tests import test_lineup_orientation as orient
from tests import test_onoff_build as ob


def _onoff_2010():
    df = ob.make_game()
    stints = extract_stints_detailed(df, 'Lineup_AAA', 'Lineup_BBB')
    ids = {'P000001': 'A1, X', 'P000002': 'A2, X', 'P000011': 'B1, X'}
    return season_payload(2010, [(7, stints, ids)], {'A3, X': '000003'})


def test_onoff_index_keeps_unbuilt_seasons(tmp_path, monkeypatch):
    monkeypatch.setattr(garbage_time, 'model_wp', lambda: None)
    cache, out = tmp_path / 'cache', tmp_path / 'onoff'
    cache.mkdir()
    out.mkdir()
    build_onoff.write_if_changed(str(out / '2010.json'), _onoff_2010())
    before = (out / '2010.json').read_bytes()
    game = ob.make_game()
    game.insert(0, 'Gamecode', 7)
    game.to_csv(cache / 'pbp_lineups_2026.csv', index=False)

    build_onoff.main(cache_dir=str(cache), out_dir=str(out),
                     player_index=str(tmp_path / 'none.json'))

    assert (out / '2010.json').read_bytes() == before
    index = json.loads((out / 'index.json').read_text(encoding='utf-8'))
    assert index['seasons'] == [2010, 2026]
    assert '000001' in index['players'] and index['players']['000001'][0] == 2010


def test_lineups_split_per_season_keeps_unbuilt(tmp_path, monkeypatch):
    monkeypatch.setattr(garbage_time, 'model_wp', lambda: None)
    cache, out = tmp_path / 'cache', tmp_path / 'lineups'
    cache.mkdir()
    out.mkdir()
    monkeypatch.setattr(calculate_lineups, 'MIN_POSS_5', 0)
    monkeypatch.setattr(calculate_lineups, 'MIN_POSS_2', 0)
    (out / '2010.json').write_text('{"season":2010,"fiveman":[],"pairs":[]}', encoding='utf-8')
    before = (out / '2010.json').read_bytes()
    orient._game().to_csv(cache / 'pbp_lineups_2026.csv', index=False)

    calculate_lineups.main(cache_dir=str(cache), out_dir=str(out))

    assert (out / '2010.json').read_bytes() == before
    assert json.loads((out / 'index.json').read_text()) == {'seasons': [2010, 2026]}
    s26 = json.loads((out / '2026.json').read_text())
    assert s26['season'] == 2026 and s26['fiveman'] and s26['fiveman'][0]['season'] == 2026


def test_pre2024_orientation():
    pbp_path = os.path.join('data_cache', 'pbp_lineups_2008.csv')
    pg_path = os.path.join('data_cache', 'player_games_2008.csv')
    if not (os.path.exists(pbp_path) and os.path.exists(pg_path)):
        pytest.skip('2008 caches missing')
    assert not os.path.exists(os.path.join('data_cache', 'games_2008.csv'))
    pbp = pd.read_csv(pbp_path, low_memory=False)
    box = pd.read_csv(pg_path)
    checked = 0
    for gc, g in pbp.groupby('Gamecode'):
        cols = [c for c in g.columns if c.startswith('Lineup_') and g[c].notna().any()]
        if len(cols) != 2:
            continue
        b = box[(box['gamecode'] == gc)]
        homes = set(b.loc[b['home'].astype(str) == 'True', 'team'])
        if len(homes) != 1:
            continue
        col_a, _ = order_lineup_cols(g, cols, None)
        assert col_a == f'Lineup_{homes.pop()}', gc
        checked += 1
        if checked >= 5:
            break
    assert checked


# ── shot codes ────────────────────────────────────────────────────────────

def _poss_with(codes):
    g = orient._game()
    rows = pd.DataFrame({
        'Gamecode': 5, 'NUMBEROFPLAY': range(100, 100 + len(codes)),
        'CODETEAM': 'HOM', 'PLAYER': None, 'PLAYTYPE': codes,
        'POINTS_A': None, 'POINTS_B': None,
        'Lineup_AWY': [str(orient.AWAY)] * len(codes),
        'Lineup_HOM': [str(orient.HOME)] * len(codes),
    })
    g = pd.concat([g, rows], ignore_index=True)
    ca, cb = order_lineup_cols(g, ['Lineup_AWY', 'Lineup_HOM'], 'HOM')
    from lineup_utils import extract_stints
    return sum(s['poss'] for s in extract_stints(g, ca, cb))


def test_all_shot_codes_count_as_possessions():
    base = _poss_with([])
    for code in ('2FGM', 'LAYUPMD', 'LAYUPATT', 'DUNK', '2FGAB', '3FGAB'):
        assert _poss_with([code]) - base == pytest.approx(1.0), code


def test_box_triples_new_shot_codes():
    from onoff import box_triples, STAT_INDEX
    idx = {'000001': 0}
    ev = [('P000001', c) for c in ('LAYUPMD', 'DUNK', 'LAYUPATT', '2FGAB', '3FGAB')]
    out = box_triples(ev, idx)
    got = {out[i + 1]: out[i + 2] for i in range(0, len(out), 3)}
    assert got[STAT_INDEX['2PM']] == 2
    assert got[STAT_INDEX['2PA']] == 4
    assert got[STAT_INDEX['3PA']] == 1
    assert STAT_INDEX['3PM'] not in got


@pytest.mark.parametrize('season', [2010, 2025])
def test_league_ortg_sane(season):
    path = os.path.join('docs', 'data', 'onoff', f'{season}.json')
    if not os.path.exists(path):
        pytest.skip('published on/off file missing')
    s = json.load(open(path, encoding='utf-8'))['stints']
    ortg = (sum(s['pa']) + sum(s['pb'])) / sum(s['poss']) * 100
    assert 95 <= ortg <= 125, ortg


# ── PBP source for the current season ─────────────────────────────────────

def _pbp(path, games):
    pd.DataFrame({'Gamecode': games, 'NUMBEROFPLAY': range(len(games))}).to_csv(path, index=False)


def test_current_season_reads_the_pbp_with_more_games(tmp_path, monkeypatch):
    import build_lineups
    cache, root = tmp_path / 'cache', tmp_path / 'root'
    cache.mkdir()
    root.mkdir()
    monkeypatch.setattr(build_lineups, 'CACHE_DIR', str(cache))
    monkeypatch.setattr(build_lineups, 'ROOT_DIR', str(root))
    s = build_lineups.CURRENT_SEASON
    _pbp(cache / f'pbp_{s}.csv', [1, 1, 2])
    _pbp(root / f'pbp_{s}.csv', [1, 2, 3])
    assert build_lineups.pbp_source(s) == str(root / f'pbp_{s}.csv')
    _pbp(root / f'pbp_{s}.csv', [1, 1])                      # root has fewer games
    assert build_lineups.pbp_source(s) == str(cache / f'pbp_{s}.csv')
    os.remove(cache / f'pbp_{s}.csv')                        # only root present
    assert build_lineups.pbp_source(s) == str(root / f'pbp_{s}.csv')


def test_past_season_ignores_root_pbp(tmp_path, monkeypatch):
    import build_lineups
    cache, root = tmp_path / 'cache', tmp_path / 'root'
    cache.mkdir()
    root.mkdir()
    monkeypatch.setattr(build_lineups, 'CACHE_DIR', str(cache))
    monkeypatch.setattr(build_lineups, 'ROOT_DIR', str(root))
    past = build_lineups.CURRENT_SEASON - 1
    _pbp(cache / f'pbp_{past}.csv', [1])
    _pbp(root / f'pbp_{past}.csv', [1, 2, 3])
    assert build_lineups.pbp_source(past) == str(cache / f'pbp_{past}.csv')
