"""The builder of the Next Round page: its statuses, what a game carries, and that trouble keeps the old file."""
import json
import os

import numpy as np
import pandas as pd
import pytest

import build_next_round as b
import next_round as nr
from season_config import CURRENT_SEASON
from simulate_monte_carlo import simulate_season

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


def test_each_game_is_split_by_its_own_result_in_the_seeded_simulation():
    data, games = _season()
    seed, margins = 12345, []
    ranks, _ = simulate_season(len(TEAMS), data['played'], [(h, a) for _, h, a in data['remaining']], data['prior'],
                               b.SIMULATIONS, np.random.default_rng(seed), margins=margins)
    expected = {gc: nr.game_stakes(ranks, m, h, a) for (gc, h, a), m in zip(data['remaining'], margins)}
    out = b.payload(data, games, _dashboard(games), seed, _box(games, [10]), [], MODEL, {})
    assert {g['gc']: g['stakes'] for g in out['games'] if 'stakes' in g} == expected


@pytest.mark.parametrize('suffix, seed', [('_R7', 7), (None, 3)])
def test_the_seed_is_the_round_of_title_race_else_the_dashboards(monkeypatch, suffix, seed):
    data, games = _season()
    monkeypatch.delenv('EUROLEAGUE_ROUND_SUFFIX', raising=False)
    if suffix:
        monkeypatch.setenv('EUROLEAGUE_ROUND_SUFFIX', suffix)
    _patch_loaders(monkeypatch, data, games, {'season': CURRENT_SEASON, 'round': 3})
    monkeypatch.setattr(b, 'payload', lambda data, games, dashboard, seed, *rest: seed)
    assert b.build() == seed


def test_a_dashboard_of_another_season_is_refused(monkeypatch):
    data, games = _season()
    _patch_loaders(monkeypatch, data, games, {'season': CURRENT_SEASON - 1, 'round': 3})
    monkeypatch.setattr(b, 'payload', lambda *args: {})
    with pytest.raises(ValueError, match='dashboard'):
        b.build()


def _patch_loaders(monkeypatch, data, games, dashboard):
    for name, value in (('load_season', data), ('_json', dashboard), ('schedule', games), ('box_scores', None),
                        ('finder_games', []), ('past_check', (MODEL, {}))):
        monkeypatch.setattr(b, name, lambda *args, value=value: value)


def test_box_scores_of_the_regular_season_and_top_six_only(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'data_cache').mkdir()
    rows = [{**dict.fromkeys(b.BOX_COLUMNS, 1), 'phase': phase} for phase in ('RS', 'TS', 'PI', 'PO', 'FF')]
    pd.DataFrame(rows).to_csv(tmp_path / 'data_cache' / f'player_games_{CURRENT_SEASON}.csv', index=False)
    assert list(b.box_scores(CURRENT_SEASON)['phase']) == ['RS', 'TS']


def test_now_is_published_by_the_dashboard_with_the_simulation_as_fallback():
    data, games = _season()
    simulated = {g['gc']: g['stakes'] for g in _payload(data, games, _dashboard(games))['games'] if 'stakes' in g}
    gc, side, stake = next((gc, k, s) for gc, both in simulated.items() for k, s in both.items() if s)
    club = games[gc]['h' if side == 'h' else 'a']

    def now(teams):
        out = _payload(data, games, {**_dashboard(games), 'teams': teams})
        return next(g for g in out['games'] if g['gc'] == gc)['stakes'][side]
    row = {'team': club, 'top4_pct': 12.3, 'top6_pct': 45.6, 'top10_pct': 78.9, 'seed_distribution': _seeds(2.5, 8.0)}
    published = {1: 2.5, 4: 12.3, 6: 45.6, 8: 58.5, 10: 78.9}
    assert now([row]) == {**stake, 'now': published[stake['k']]}            # only `now` changes
    assert now([{**row, 'team': 'XXX'}]) == stake                          # a club the dashboard lacks
    assert now([{'team': club, 'top4_pct': 0.0, 'top6_pct': 0.0, 'top10_pct': 0.0}]) == stake   # no Title Race run


def _seeds(first, each):
    """A seed distribution as dashboard.json holds it: `first` for position 1, `each` for positions 2 to 8."""
    return {'1': first, **{str(p): each for p in range(2, 9)}, '9': 5.0, '10': 4.0}


def test_published_first_place_and_top_eight_come_from_the_seed_distribution():
    row = {'team': 'AAA', 'top4_pct': 12.3, 'top6_pct': 45.6, 'top10_pct': 78.9}

    def of(**more):
        return b.published_chances({'teams': [{**row, **more}]})['AAA']
    assert of(seed_distribution=_seeds(2.5, 0.1)) == {1: 2.5, 4: 12.3, 6: 45.6, 8: 3.2, 10: 78.9}
    assert of(seed_distribution=_seeds(30.0, 10.1))[8] == 100.0              # rounded parts may add up to more
    for missing in ({}, {'seed_distribution': {}}, {'seed_distribution': None}):
        assert (of(**missing)[1], of(**missing)[8], of(**missing)[4]) == (None, None, 12.3)
    part = {k: v for k, v in _seeds(2.5, 0.1).items() if k != '5'}
    assert (of(seed_distribution=part)[1], of(seed_distribution=part)[8]) == (2.5, None)     # a missing place is not a zero
    no_run = {'team': 'AAA', 'top4_pct': 0.0, 'top6_pct': 0.0, 'top10_pct': 0.0, 'seed_distribution': _seeds(1.0, 1.0)}
    assert b.published_chances({'teams': [no_run]}) == {}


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


def test_the_regular_season_is_over_once_every_game_has_its_score():
    data, games = _season()
    data['played'] += [(h, a, 80, 70) for _, h, a in data['remaining']]
    data['remaining'] = []
    out = _payload(data, games, _dashboard(games))
    assert (out['status'], out['round'], out['games']) == ('over', None, [])
    data['played'].pop()                                    # played by the schedule, its score still missing
    out = _payload(data, games, _dashboard(games))
    assert (out['status'], out['games']) == ('waiting', [])


def test_a_played_game_without_its_score_must_be_in_the_box_scores_too():
    data, games = _season()
    # T07 has six earlier games; one of its two players sat out the last of them and both games of the season
    extra = [{'gamecode': -n, 'date': f'2026-09-0{n}', 'team': 'T07', 'player_id': f'T07-{p}', 'player_name': p,
              'minutes': 25.0} for n in range(1, 7) for p in 'AB' if (n, p) != (6, 'B')]
    box = _box(games, [10, 11, 12, 13, 14, 15, 20])
    box = pd.concat([box[box['player_id'] != 'T07-B'], pd.DataFrame(extra)])
    data['played'] = [g for g in data['played'] if (g[0], g[1]) != (1, 7)]      # game 11 (T01-T07): no score yet

    def out_of(box):
        games_of = {(g['h'], g['a']): g for g in _payload(data, games, _dashboard(games), box)['games']}
        return games_of['T07', 'T02']['out']
    assert [p['c'] for p in out_of(box)] == ['T07-B']
    assert out_of(box[~((box['team'] == 'T07') & (box['gamecode'] == 11))]) == []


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
            assert side is None or (side['k'] in (1, 4, 6, 8, 10) and side['win'] - side['loss'] >= 3)


def test_the_schedule_as_the_league_writes_it(tmp_path, monkeypatch):
    item = ('<item><gameday>{}</gameday><round>{}</round><date>{}</date><startime>{}</startime><gamecode>E{}_{}</gamecode>'
            '<hometeam>{}</hometeam><awayteam>{}</awayteam><played>{}</played></item>')
    rows = [item.format(19, 'RS', 'Dec 18, 2026', '20:15', CURRENT_SEASON, 181, 'PANATHINAIKOS AKTOR ATHENS', 'PARIS BASKETBALL', 'true'),
            item.format(20, 'RS', 'Jan 02, 2027', '19:00', CURRENT_SEASON, 194, 'BESIKTAS FUZUL ISTANBUL', 'VALENCIA BASKET', 'false')]
    (tmp_path / f'official_schedule_{CURRENT_SEASON}.xml').write_text(f'<schedule>{"".join(rows)}</schedule>', encoding='utf-8')
    monkeypatch.chdir(tmp_path)
    assert b.schedule() == {181: {'round': 19, 'date': '2026-12-18', 'time': '20:15', 'h': 'PAN', 'a': 'PRS'},
                            194: {'round': 20, 'date': '2027-01-02', 'time': '19:00', 'h': 'BES', 'a': 'PAM'}}


def test_what_to_expect_from_the_games_of_this_season():
    data, games = _season()
    cols = ['gc', 'date', 'ph', 'team', 'home', 'ot', 'fg2a', 'fg3a', 'fta', 'oreb', 'tov']
    rows = []
    for day in range(1, 9):     # eight games each before round 2: T07 and T02 shoot 60% threes, T00 and T01 20%
        for gc, home, away, threes in ((day, 'T07', 'T02', 36), (100 + day, 'T00', 'T01', 12)):
            for team, at_home in ((home, 1), (away, 0)):
                rows.append([gc, f'2026-09-0{day}', 'RS', team, at_home, 0, 60 - threes, threes, 20, 10, 12])
    current = nr.style_games(cols, [list(c) for c in zip(*rows)])
    out = b.payload(data, games, _dashboard(games), 2, _box(games, [10]), current, MODEL, {})
    style = {(g['h'], g['a']): g['style'] for g in out['games'] if 'style' in g}
    assert out['league']['threes'] == 40.0
    assert style.pop(('T07', 'T02')) == {'threes': [80.0, 1]}
    assert set(map(str, style.values())) == {'{}'}
