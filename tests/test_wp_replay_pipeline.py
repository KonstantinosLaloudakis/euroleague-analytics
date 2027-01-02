"""WP replay data: incremental current-season PBP and partial preprocessing."""
import json
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import fetch_all_seasons
import preprocess_wp_data
from pbp_order import in_play_order
from season_config import ALL_SEASONS, CURRENT_SEASON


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


def _game(rows):
    """Play-by-play rows (team, player id, player, play code) of one game, padded with spaces as the feed does."""
    return pd.DataFrame([{'Gamecode': 7, 'CODETEAM': f'{t} ', 'PLAYER_ID': f'{i}   ' if i else None,
                          'PLAYER': n or None, 'PLAYTYPE': f'{p} ', 'DORSAL': 5 if i.startswith('P') else None,
                          'PERIOD': 1, 'MARKERTIME': '05:00', 'POINTS_A': 0, 'POINTS_B': 0} for t, i, n, p in rows])


def _every_code():
    shooter = ['2FGM', 'LAYUPMD', 'DUNK', '3FGM', '2FGA', 'LAYUPATT', '2FGAB', '3FGA', '3FGAB', 'FTM', 'FTM', 'FTA',
               'O', 'D', 'D', 'AS', 'ST', 'FV', 'AG', 'AG', 'TO', 'RV', 'RV', 'RV', 'CM', 'OF']
    rows = [('AAA', 'P1', 'JONES, CARLIK', p) for p in shooter]
    rows += [('AAA', 'P2', 'JONES, TYRIQUE', p) for p in ('2FGM', 'CMT', 'CMU')]
    rows += [('BBB', 'P3', 'CARTER, JOSH', 'D'), ('BBB', 'P4', 'CARTER, JUSTIN', 'IN'),
             ('BBB', 'C1', 'COACH, THE', 'C'), ('BBB', 'C1', 'COACH, THE', 'TOUT'),   # no dorsal: not a player
             ('BBB', '', '', 'O'),                                                    # a team rebound
             ('AAA', 'X9', 'NOBODY, A', 'TO'), ('AAA', 'X9', 'NOBODY, A', 'O'),       # 2007-08: ids without a number
             ('BBB', 'P5', 'BENCH, FIGHT', 'CMD'), ('BBB', 'P5', 'BENCH, FIGHT', 'F')]   # fouled on the bench only
    return _game(rows)


def test_every_play_code_counts_in_box_score_and_impact():
    adv = preprocess_wp_data.extract_advanced_stats(_every_code(), 'AAA', 'BBB')
    lines = {p['n']: p for p in adv['b']}
    assert set(lines) == {'C. Jones', 'T. Jones', 'Jo. Carter', 'Ju. Carter'}
    assert lines['C. Jones'] == {'t': 'AAA', 'n': 'C. Jones', 'pts': 11, 'reb': 3, 'ast': 1, 'stl': 1, 'blk': 1,
                                 'to': 1, 'fgm': 4, 'fga': 9, 'fg3m': 1, 'fg3a': 3, 'ftm': 2, 'fta': 3,
                                 # 11+3+1+1+1+3 drawn - 5 missed - 1 missed FT - 1 TO - 2 blocked - 2 fouls
                                 'pir': 9}
    assert (lines['T. Jones']['pts'], lines['T. Jones']['pir']) == (2, 0)
    assert {p['n']: (p['p'], p['h'], p['t']) for p in adv['i']} == {
        'C. Jones': (11, 5, 'AAA'), 'T. Jones': (2, 0, 'AAA'), 'Jo. Carter': (0, 1, 'BBB')}


def test_every_play_code_counts_in_the_four_factors():
    factors = preprocess_wp_data.extract_advanced_stats(_every_code(), 'AAA', 'BBB')['f']
    # AAA: 10 shots, 5 made, 1 a three, 3 free throws, 1 turnover, 1 offensive rebound against 1 defensive
    assert factors[0] == {'t': 'AAA', 'eFG': 55.0, 'TOV': 8.1, 'ORB': 50.0, 'FTR': 30.0}
    assert factors[1] == {'t': 'BBB', 'eFG': 0, 'TOV': 0, 'ORB': 33.3, 'FTR': 0}


def test_a_part_that_fails_is_named(capsys):
    game = _every_code().drop(columns=['PLAYER_ID'])
    assert preprocess_wp_data.extract_advanced_stats(game, 'AAA', 'BBB')['b'] == []
    assert 'game 7: box score' in capsys.readouterr().out


@pytest.mark.parametrize('season', [2007, 2010, 2016, CURRENT_SEASON])    # one game of each kind of feed
def test_box_score_equals_the_official_one(season):
    root = os.path.join(os.path.dirname(__file__), '..', 'data_cache')
    pbp, box = (os.path.join(root, f'{name}_{season}.csv') for name in ('pbp', 'player_games'))
    if not (os.path.exists(pbp) and os.path.exists(box)):
        pytest.skip('no cached season')
    df, official = pd.read_csv(pbp, low_memory=False), pd.read_csv(box)
    game = in_play_order(df[df['Gamecode'] == 1])
    official = official[official['gamecode'] == 1]
    teams = [t.strip() for t in official['team'].unique()]
    ours = preprocess_wp_data.extract_advanced_stats(game, *teams)['b']
    keys = ('pts', 'reb', 'ast', 'stl', 'blk', 'to', 'fgm', 'fga', 'fg3m', 'fg3a', 'ftm', 'fta', 'pir')
    theirs = official.assign(to=official['tov'], fgm=official['fg2m'] + official['fg3m'], fga=official['fg2a'] + official['fg3a'])
    played = lambda lines: sorted(x for x in lines if any(x[1:]))
    assert played((p['t'].strip(), *(p[k] for k in keys)) for p in ours) == played(
        (r['team'], *(int(r[k]) for k in keys)) for r in theirs.to_dict('records'))


def test_shots_carry_the_name_the_box_score_shows(tmp_path, monkeypatch):
    labels = preprocess_wp_data.shot_labels(_every_code(), 'AAA', 'BBB')
    assert (labels['P1'], labels['P2']) == ('C. Jones', 'T. Jones')
    monkeypatch.chdir(tmp_path)
    os.makedirs('data')
    pd.DataFrame([{'Gamecode': 7, 'TEAM': 'AAA', 'ID_PLAYER': i, 'PLAYER': 'JONES, X', 'ID_ACTION': '2FGM',
                   'COORD_X': 1, 'COORD_Y': 2, 'MINUTE': 1} for i in ('P1   ', 'P2', 'P99')]
                 ).to_csv('data/shot_data_2026_2026.csv', index=False)
    preprocess_wp_data.season_shots.cache_clear()
    shots = preprocess_wp_data.extract_shot_data(2026, 7, 'AAA', 'BBB', labels)
    assert [s['n'] for s in shots] == ['C. Jones', 'T. Jones', 'Jones']     # no box line: the surname
    preprocess_wp_data.season_shots.cache_clear()


def test_the_game_file_has_no_lineups_of_its_own():
    assert set(preprocess_wp_data.extract_advanced_stats(_every_code(), 'AAA', 'BBB')) == {'q', 'i', 'f', 'b'}


@pytest.mark.parametrize('code, made', [('2FGM', 1), ('LAYUPMD', 1), ('DUNK', 1), ('3FGM', 1), ('2FGA', 0), ('LAYUPATT', 0),
                                        ('2FGAB', 0), ('3FGA', 0), ('3FGAB', 0), ('FTM', None), ('FTA', None)])
def test_the_shot_chart_has_every_field_goal_code_and_no_free_throw(tmp_path, monkeypatch, code, made):
    monkeypatch.chdir(tmp_path)
    _shot_csv([(7, 'ZAL', f'{code}   ', 5)])        # the feed pads its codes
    shots = preprocess_wp_data.extract_shot_data(2026, 7, 'ZAL', 'RED')
    assert [s['m'] for s in shots] == ([] if made is None else [made])
    preprocess_wp_data.season_shots.cache_clear()


def test_kept_shots_lose_the_spaces_around_their_names(tmp_path):
    game_file = tmp_path / '7.json'
    game_file.write_text(json.dumps({'adv': {'s': [{'t': 'ZAL', 'n': 'Alston Jr. ', 'x': 1.0, 'y': 2.0, 'm': 1, 'q': 2}]}}))
    assert preprocess_wp_data.published_shots(str(game_file))[0]['n'] == 'Alston Jr.'
