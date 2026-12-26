"""The builder of the Next Round page: its statuses, what a game carries, and that trouble keeps the old file."""
import json
import os

import numpy as np
import pandas as pd
import pytest

import build_next_round as b
from season_config import CURRENT_SEASON

ROOT = os.path.join(os.path.dirname(__file__), '..')
TEAMS = [f'T{i:02d}' for i in range(12)]
MODEL = {s: {'b': 1.0, 'high': 1.0, 'low': -1.0} for s in ('threes', 'pace')}


def _season():
    """Two rounds: round 1 played, round 2 with its first game played."""
    games, played, remaining = {}, [], []
    for rnd in (1, 2):
        for i in range(6):
            gc = 10 * rnd + i
            h, a = (i, i + 6) if rnd == 1 else (i + 6, (i + 1) % 6)
            games[gc] = {'round': rnd, 'date': f'2026-10-0{rnd}', 'time': f'{18 + i % 3}:00',
                         'h': TEAMS[h], 'a': TEAMS[a]}
            if rnd == 1 or i == 0:
                played.append((h, a, 90, 70 + i))
            else:
                remaining.append((gc, h, a))
    data = {'teams': TEAMS, 'played': played, 'remaining': remaining, 'prior': np.zeros(12)}
    return data, games


def _dashboard(games, rnd=2):
    return {'oracle': {'round': rnd, 'predictions': [
        {'Round': rnd, 'Local': g['h'], 'Road': g['a'], 'HomeWinProb': 60.5, 'Margin': 2.5}
        for g in games.values() if g['round'] == rnd]}}


def _box(games, scored):
    rows = [{'gamecode': gc, 'date': g['date'], 'team': t, 'player_id': f'{t}-{p}', 'player_name': p, 'minutes': 25.0}
            for gc, g in games.items() if gc in scored for t in (g['h'], g['a']) for p in ('A', 'B')]
    return pd.DataFrame(rows)


def _payload(data, games, dashboard, box=None):
    if box is None:
        box = _box(games, [gc for gc, g in games.items() if g['round'] == 1] + [20])
    return b.payload(data, games, dashboard, 2, box, [], MODEL, {'check': True})


def test_a_round_half_played():
    data, games = _season()
    out = _payload(data, games, _dashboard(games))
    assert (out['status'], out['round'], out['season']) == ('open', 2, CURRENT_SEASON)
    assert out['league'] == {'threes': None, 'pace': None} and out['check'] == {'check': True}
    assert len(out['games']) == 6
    done = out['games'][-1]
    assert done == {'h': 'T06', 'a': 'T01', 'date': '2026-10-02', 'time': '18:00', 'gc': 20, 'score': [90, 70]}
    for g in out['games'][:-1]:
        assert (g['p'], g['m'], g['style'], g['out']) == (60.5, 2.5, {}, [])
        assert set(g['stakes']) == {'h', 'a'}
    assert any(s for g in out['games'][:-1] for s in g['stakes'].values())
    json.dumps(out, allow_nan=False)


def test_now_is_published_by_the_dashboard_with_the_simulation_as_fallback():
    data, games = _season()
    simulated = {g['gc']: g['stakes'] for g in _payload(data, games, _dashboard(games))['games'] if 'stakes' in g}
    gc, side, stake = next((gc, k, s) for gc, both in simulated.items() for k, s in both.items() if s)
    club = games[gc]['h' if side == 'h' else 'a']

    def now(teams):
        out = _payload(data, games, {**_dashboard(games), 'teams': teams})
        return next(g for g in out['games'] if g['gc'] == gc)['stakes'][side]
    row = {'team': club, 'top4_pct': 12.3, 'top6_pct': 45.6, 'top10_pct': 78.9}
    assert now([row]) == {**stake, 'now': row[f"top{stake['k']}_pct"]}      # only `now` changes
    assert now([{**row, 'team': 'XXX'}]) == stake                          # a club the dashboard lacks
    assert now([{'team': club, 'top4_pct': 0.0, 'top6_pct': 0.0, 'top10_pct': 0.0}]) == stake   # no Title Race run


def test_before_the_first_game():
    data, games = _season()
    data.update(played=[], remaining=[(gc, TEAMS.index(g['h']), TEAMS.index(g['a'])) for gc, g in games.items()])
    out = b.payload(data, games, _dashboard(games, rnd=1), 0, None, [], MODEL, {})
    assert out['status'] == 'open' and len(out['games']) == 6
    assert all(g['out'] == [] and g['style'] == {} for g in out['games'])


def test_waiting_without_a_forecast_of_an_unplayed_game():
    data, games = _season()
    for dashboard in ({}, {'oracle': None}, _dashboard(games, rnd=1)):      # round 1 is over
        out = _payload(data, games, dashboard)
        assert (out['status'], out['round'], out['games']) == ('waiting', None, [])


def test_the_regular_season_is_over():
    data, games = _season()
    data['remaining'] = []
    out = _payload(data, games, _dashboard(games))
    assert (out['status'], out['round'], out['games']) == ('over', None, [])


def test_absences_of_the_two_clubs_only_with_their_latest_results_in_the_box_scores():
    data, games = _season()
    box = _box(games, [10, 11, 12, 13, 14, 15, 20])
    # five games for the club before round 1 (box scores of another phase would do the same), then T07-B sits out
    extra = [{'gamecode': -n, 'date': f'2026-09-0{n}', 'team': 'T07', 'player_id': f'T07-{p}', 'player_name': p,
              'minutes': 25.0} for n in range(1, 6) for p in 'AB']
    box = pd.concat([box[~((box['player_id'] == 'T07-B') & (box['gamecode'] > 0))], pd.DataFrame(extra)])
    games_of = {(g['h'], g['a']): g for g in _payload(data, games, _dashboard(games), box)['games']}
    assert games_of['T07', 'T02']['out'] == [{'t': 'T07', 'c': 'T07-B', 'n': 'B', 'k': 1}]
    stale = box[~((box['team'] == 'T07') & (box['gamecode'] == 11))]        # its latest result is missing
    games_of = {(g['h'], g['a']): g for g in _payload(data, games, _dashboard(games), stale)['games']}
    assert games_of['T07', 'T02']['out'] == []


def test_games_played_without_box_scores_are_an_error():
    data, games = _season()
    with pytest.raises(FileNotFoundError):
        b.payload(data, games, _dashboard(games), 2, None, [], MODEL, {})


@pytest.mark.parametrize('fault', [OSError('gone'), ValueError('unreadable'), KeyError('oracle')])
def test_trouble_keeps_the_old_file(tmp_path, monkeypatch, capsys, fault):
    path = tmp_path / 'next_round.json'
    path.write_text('old', encoding='utf-8')

    def fail():
        raise fault
    monkeypatch.setattr(b, 'build', fail)
    assert b.main(['--out', str(path)]) == 0
    assert path.read_text(encoding='utf-8') == 'old'
    assert 'old file kept' in capsys.readouterr().out


def test_a_nan_keeps_the_old_file(tmp_path, monkeypatch):
    path = tmp_path / 'next_round.json'
    path.write_text('old', encoding='utf-8')
    monkeypatch.setattr(b, 'build', lambda: {'p': float('nan')})
    assert b.main(['--out', str(path)]) == 0
    assert path.read_text(encoding='utf-8') == 'old'


def test_no_inputs_of_the_simulation_keeps_the_old_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert b.main(['--out', 'next_round.json']) == 0
    assert not (tmp_path / 'next_round.json').exists()


def test_the_file_is_written_only_when_it_changes(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(b, 'build', lambda: {'status': 'waiting', 'round': None, 'games': []})
    path = str(tmp_path / 'next_round.json')
    b.main(['--out', path])
    b.main(['--out', path])
    assert capsys.readouterr().out.split('\n')[1].endswith('unchanged')


def test_the_committed_file():
    with open(os.path.join(ROOT, b.OUT_PATH), encoding='utf-8') as f:
        out = json.loads(f.read(), parse_constant=lambda c: pytest.fail(c))
    assert set(out) == {'season', 'round', 'status', 'games', 'league', 'check'}
    assert out['status'] in ('open', 'over', 'waiting')
    assert set(out['check']) == {'style', 'back'}
    for g in out['games']:
        assert ('score' in g) != ('p' in g)
        for side in (g.get('stakes') or {}).values():
            assert side is None or (side['k'] in (4, 6, 10) and side['win'] - side['loss'] >= 3)
