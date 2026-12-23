"""WP replay data: incremental current-season PBP and partial preprocessing."""
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import fetch_all_seasons
import preprocess_wp_data
from season_config import ALL_SEASONS, COMPLETED_SEASONS


def test_schedule_lookup_and_phase_round():
    rows = [{'gamecode': 'E2026_7', 'round': 'RS', 'gameday': '3', 'played': 'true'},
            {'gamecode': 'E2026_390', 'round': 'PO', 'gameday': '41', 'played': 'true'}]
    lookup = fetch_all_seasons.schedule_lookup(rows)
    assert lookup == {7: ('RS', 3), 390: ('PO', 41)}
    df = pd.DataFrame({'Season': [2026], 'Gamecode': [390], 'PLAYTYPE': ['BP']})
    out = fetch_all_seasons.with_phase_round(df, 390, lookup)
    assert list(out.columns[:4]) == ['Season', 'Phase', 'Round', 'Gamecode']
    assert out['Round'].iloc[0] == 41 and out['Phase'].iloc[0] == 'PO'


def test_current_season_fetch_is_incremental(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'data_cache').mkdir()
    json.dump([{'gamecode': f'E2026_{g}', 'round': 'RS', 'gameday': '1', 'played': 'true'}
               for g in (1, 2)], open('schedule_2026.json', 'w'))
    pd.DataFrame({'Season': [2026], 'Phase': ['RS'], 'Round': [1], 'Gamecode': [1]}
                 ).to_csv('data_cache/pbp_2026.csv', index=False)

    class FakePBP:
        calls = []

        def get_game_play_by_play_data(self, season, gc):
            self.calls.append(gc)
            return pd.DataFrame({'Season': [season], 'Gamecode': [gc]})

    monkeypatch.setattr('incremental_fetch.time.sleep', lambda s: None)
    pbp = FakePBP()
    df, failed = fetch_all_seasons.fetch_current_season(2026, pbp, cache_dir='data_cache')
    # the new game first, then the cached one is refreshed (never fetched before = stalest)
    assert pbp.calls == [2, 1] and failed == []
    assert sorted(json.load(open('data_cache/pbp_2026_fetched.json'))) == ['1', '2']
    saved = pd.read_csv('data_cache/pbp_2026.csv')
    assert sorted(saved['Gamecode']) == [1, 2]
    assert saved.loc[saved['Gamecode'] == 2, 'Phase'].iloc[0] == 'RS'


def test_seasons_json_keeps_unprocessed_seasons(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    old = ALL_SEASONS[0]
    os.makedirs(f'docs/data/{old}')
    json.dump([{'gc': 1}, {'gc': 2}, {'gc': 3}], open(f'docs/data/{old}/games.json', 'w'))

    # reprocess only the latest season; its PBP cache is missing -> skipped
    preprocess_wp_data.main(['--seasons', str(ALL_SEASONS[-1])])
    seasons = json.load(open('docs/data/seasons.json'))
    assert seasons == [{'season': old, 'label': f'{old}-{str(old + 1)[-2:]}', 'count': 3}]


def test_seasons_arg_parsing():
    assert preprocess_wp_data.parse_args([]).seasons is None
    assert preprocess_wp_data.parse_args(['--seasons', '2025', '2026']).seasons == [2025, 2026]


def _shot_csv(rows):
    os.makedirs('data', exist_ok=True)
    pd.DataFrame([{'Gamecode': gc, 'TEAM': t, 'PLAYER': 'JONES, CHRIS', 'ID_ACTION': a, 'COORD_X': 10, 'COORD_Y': 20,
                   'MINUTE': m, 'CONSOLE': '05:00'} for gc, t, a, m in rows]
                 ).to_csv('data/shot_data_2026_2026.csv', index=False)
    preprocess_wp_data.season_shots.cache_clear()


def test_replay_shots_carry_the_period_they_were_taken_in(tmp_path, monkeypatch):
    # the shot feed has no PERIOD column, so every shot used to say Q1
    monkeypatch.chdir(tmp_path)
    minutes = [1, 10, 11, 20, 21, 30, 31, 40, 41, 45, 46, 51]
    _shot_csv([(7, 'ZAL', '3FGM', m) for m in minutes] + [(7, 'ZAL', 'FTM', 5), (8, 'ZAL', '2FGA', 5)])
    shots = preprocess_wp_data.extract_shot_data(2026, 7, 'ZAL', 'RED')
    assert [s['q'] for s in shots] == [1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 7]
    assert shots[0] == {'t': 'ZAL', 'n': 'Jones', 'x': 10.0, 'y': 20.0, 'm': 1, 'q': 1}


def test_a_rebuild_without_shot_data_keeps_the_shots_already_published(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    game_file = tmp_path / '7.json'
    assert preprocess_wp_data.published_shots(str(game_file)) == []
    game_file.write_text('{broken')
    assert preprocess_wp_data.published_shots(str(game_file)) == []
    old = [{'t': 'ZAL', 'n': 'Jones', 'x': 1.0, 'y': 2.0, 'm': 1, 'q': 2}]
    game_file.write_text(json.dumps({'adv': {'s': old}}))
    assert preprocess_wp_data.published_shots(str(game_file)) == old


def test_the_daily_replay_run_downloads_shots_before_building():
    root = os.path.join(os.path.dirname(__file__), '..')
    text = open(os.path.join(root, '.github', 'workflows', 'wp_replay_update.yml'), encoding='utf-8').read()
    assert 0 < text.index('actions/cache/restore') < text.index('python fetch_shot_data.py') \
        < text.index('python preprocess_wp_data.py')
    assert text.index('python fetch_shot_data.py') < text.index('actions/cache/save')


def test_both_copies_of_a_finished_seasons_shots_are_the_same():
    """Shot Quality reads the root file and Replay the one in data/; four games were once only in the first."""
    root = os.path.join(os.path.dirname(__file__), '..')

    def rows(*path):
        with open(os.path.join(root, *path), encoding='utf-8', newline=None) as f:
            return sorted(f)

    different = [s for s in COMPLETED_SEASONS
                 if rows(f'shot_data_{s}_{s}.csv') != rows('data', f'shot_data_{s}_{s}.csv')]
    assert different == []
