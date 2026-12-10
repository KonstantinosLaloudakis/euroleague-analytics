import pandas as pd

from round_hooks import (build_round_hooks, fetch_birthdays, latest_round, milestones, on_this_day,
                         played_recently, round_games, streaks)

COLS = ['season', 'gamecode', 'date', 'phase', 'round', 'team', 'opp', 'home', 'won', 'team_pts',
        'opp_pts', 'player_id', 'player_name', 'starter', 'minutes', 'pts', 'fg2m', 'fg2a', 'fg3m',
        'fg3a', 'ftm', 'fta', 'oreb', 'dreb', 'reb', 'ast', 'stl', 'tov', 'blk', 'blk_against',
        'pf', 'fd', 'pir', 'plus_minus']
S = 2026


def make_games(rows):
    base = {c: 0 for c in COLS}
    base.update(season=S, phase='RS', team='AAA', opp='BBB', player_id='001', player_name='Test Player')
    return pd.DataFrame([{**base, **r} for r in rows])[COLS]


def g(gc, date, rnd, **kw):
    return dict(gamecode=gc, date=date, round=rnd, **kw)


def filler(pid='900', team='AAA'):
    """A teammate present in every game, so team game lists exist."""
    return pid, team


def test_latest_round_uses_latest_date():
    df = make_games([g(1, '2026-01-01', 14), g(2, '2026-01-08', 15)])
    assert latest_round(df) == ('RS', 15)
    df = make_games([g(1, '2026-01-07', 15), g(2, '2026-01-09', 16)])
    assert latest_round(df) == ('RS', 16)


def test_latest_round_is_highest_round_even_with_later_makeup_game():
    # a postponed round-12 game is the newest game by date; the heading stays on round 15
    df = make_games([g(1, '2026-01-01', 14), g(2, '2026-01-08', 15), g(3, '2026-01-15', 12)])
    assert latest_round(df) == ('RS', 15)


def test_latest_round_games_are_everything_from_its_first_game():
    # round 15 was pre-played before some round-14 games: every game dated on/after
    # round 15's first game belongs to the latest round, including the round-14 and makeup ones
    rows = [g(1, '2026-01-01', 14, pts=0, player_id='001'),
            g(2, '2026-01-05', 15, pts=0, player_id='002', player_name='Pre'),
            g(3, '2026-01-09', 14, pts=0, player_id='003', player_name='Late14'),
            g(4, '2026-01-15', 12, pts=0, player_id='004', player_name='Makeup')]
    df = make_games(rows)
    assert latest_round(df) == ('RS', 15)
    assert list(round_games(df)['player_id']) == ['002', '003', '004']


def test_milestone_reached_in_makeup_game_counts():
    old = [dict(g(0, '2025-01-01', 1), season=2025, pts=990, player_id='001', player_name='Crosser')]
    new = [g(1, '2026-01-01', 14, pts=0, player_id='002'),
           g(2, '2026-01-08', 15, pts=0, player_id='002'),
           g(3, '2026-01-15', 12, pts=15, player_id='001', player_name='Crosser')]
    out = [m for m in milestones(make_games(old + new), S) if m['kind'] == 'reached']
    assert [(m['player_id'], m['value']) for m in out] == [('001', 1000)]


def test_reached_only_in_latest_round():
    prev = [g(1, '2026-01-01', 14, pts=0, player_id='001')]
    old = [dict(g(0, '2025-01-01', 1), season=2025, pts=990, player_id='001', player_name='Crosser'),
           dict(g(0, '2025-01-01', 1), season=2025, pts=990, player_id='002', player_name='Earlier'),
           g(1, '2026-01-01', 14, pts=15, player_id='002', player_name='Earlier')]
    new = [g(2, '2026-01-08', 15, pts=15, player_id='001', player_name='Crosser'),
           g(2, '2026-01-08', 15, pts=0, player_id='002', player_name='Earlier')]
    df = make_games(old + new)
    out = [m for m in milestones(df, S) if m['kind'] == 'reached' and m['stat'] == 'pts']
    assert [(m['player_id'], m['value'], m['gap']) for m in out] == [('001', 1000, 0)]


def _career(total_pts, season_games, avg_pts, extra=()):
    """Past season row with total minus season points, then season games."""
    rows = [dict(g(0, '2025-01-01', 1), season=2025, pts=total_pts - avg_pts * season_games)]
    rows += [g(i + 1, f'2026-01-{i + 1:02d}', i + 1, pts=avg_pts) for i in range(season_games)]
    return rows + list(extra)


def test_upcoming_needs_gap_within_average():
    up = milestones(make_games(_career(3988, 10, 14)), S)
    pts = [m for m in up if m['stat'] == 'pts']
    assert [(m['kind'], m['value'], m['gap']) for m in pts] == [('upcoming', 4000, 12)]
    far = milestones(make_games(_career(3950, 10, 14)), S)
    assert not [m for m in far if m['stat'] == 'pts']
    gp = milestones(make_games(
        [dict(g(0, '2025-01-01', 1), season=2025)] * 198 + [g(1, '2026-01-01', 1)]), S)
    assert [(m['stat'], m['gap']) for m in gp] == [('gp', 1)]
    gp = milestones(make_games(
        [dict(g(0, '2025-01-01', 1), season=2025)] * 197 + [g(1, '2026-01-01', 1)]), S)
    assert gp == []


def _team_rows(player_games):
    """player_games: gamecodes our player appeared in; teammate plays 1..4."""
    rows = []
    for gc in (1, 2, 3, 4):
        rows.append(g(gc, f'2026-01-{gc:02d}', gc, player_id='900', player_name='Mate'))
        if gc in player_games:
            rows.append(g(gc, f'2026-01-{gc:02d}', gc, pts=14, player_id='001', player_name='Star'))
    return rows


def test_upcoming_needs_played_recently():
    def hit(games):
        past = dict(g(0, '2025-01-01', 1), season=2025, pts=3988 - 14 * len(games),
                    player_id='001', player_name='Star')
        out = milestones(make_games([past] + _team_rows(games)), S)
        return [m for m in out if m['player_id'] == '001' and m['stat'] == 'pts']
    assert hit({1, 2, 3, 4}) and hit({3})
    assert not hit({1, 2})
    cur = make_games(_team_rows({1, 2}))
    assert not played_recently(cur, '001')


def test_traded_player_uses_current_team():
    star = dict(player_id='001', player_name='Star')
    rows = [g(1, '2026-01-01', 1, team='AAA', **star),
            g(3, '2026-01-03', 3, team='BBB', **star),
            g(4, '2026-01-04', 4, team='BBB', player_id='901'),
            g(5, '2026-01-05', 5, team='AAA', player_id='900'),
            g(6, '2026-01-06', 6, team='AAA', player_id='900')]
    # BBB's last two games are 3 and 4 and he is in 3; AAA played twice since
    assert played_recently(make_games(rows), '001')
    rows.append(g(7, '2026-01-07', 7, team='BBB', player_id='901'))
    assert not played_recently(make_games(rows), '001')


def test_one_line_per_player_and_ordering():
    # "Both" reaches 500 assists and, with 4 threes a game, is 1 three from 500: only the reached line
    rows = [dict(g(0, '2025-01-01', 1), season=2025, ast=495, fg3m=495, player_id='001', player_name='Both'),
            g(1, '2026-01-01', 1, ast=5, fg3m=4, player_id='001', player_name='Both')]
    # (gap to 4,000, season average): ratios 0.4, 0.8, 1.0 but raw gaps 12, 8, 5
    for pid, name, gap, avg in (('100', 'Far', 12, 30), ('101', 'Mid', 8, 10), ('102', 'Close', 5, 5)):
        rows += [dict(g(0, '2025-01-01', 1), season=2025, pts=4000 - gap - avg, player_id=pid,
                      player_name=name),
                 g(1, '2026-01-01', 1, pts=avg, player_id=pid, player_name=name)]
    out = milestones(make_games(rows), S, limit=5)
    assert [m['player_id'] for m in out].count('001') == 1
    assert (out[0]['kind'], out[0]['player_id'], out[0]['stat'], out[0]['value']) == ('reached', '001', 'ast', 500)
    assert [(m['kind'], m['name']) for m in out[1:]] == [('upcoming', n) for n in ('Far', 'Mid', 'Close')]
    assert len(milestones(make_games(rows), S, limit=2)) == 2


def _run(values, key='pir', start=1, **extra):
    rows = []
    for i, v in enumerate(values):
        if v is None:
            continue
        rows.append(g(start + i, f'2026-02-{start + i:02d}', start + i, **{key: v}, **extra))
    return rows


def test_streak_counts_played_games_only():
    df = make_games(_run([16, 17, None, 18, 15, 20]))
    out = streaks(df)
    assert [(s['type'], s['length']) for s in out] == [('pir15', 5)]
    df = make_games(_run([16, 17, None, 18, 15, 20, 10]))
    assert streaks(df) == []


def test_streak_minimums_and_ratio():
    assert streaks(make_games(_run([1] * 7, key='fg3m'))) == []
    assert [s['type'] for s in streaks(make_games(_run([1] * 8, key='fg3m')))] == ['three']
    df = make_games(_run([12] * 6 + [22] * 4, key='pts'))
    out = streaks(df)
    assert [(s['type'], s['length']) for s in out] == [('pts20', 4)]


def test_streak_requires_latest_round_game():
    rows = _run([20, 20, 20], key='pts') + [
        g(9, '2026-03-01', 9, player_id='900', player_name='Other')]
    assert streaks(make_games(rows)) == []


def test_all_season_flag():
    df = make_games(_run([1] * 15, key='fg3m'))
    assert streaks(df)[0]['all_season'] is True
    df = make_games(_run([0] + [1] * 15, key='fg3m'))
    assert streaks(df)[0]['all_season'] is False


def test_double_double():
    df = make_games(_run([12] * 3, key='pts', reb=10, ast=3))
    assert [s['type'] for s in streaks(df)] == ['dd']
    df = make_games(_run([25] * 3, key='pts', reb=9, ast=9))
    assert [s['type'] for s in streaks(df)] == ['pts20']


def test_build_round_hooks_shape():
    out = build_round_hooks(make_games(_run([20, 20, 20], key='pts')), S)
    assert set(out) == {'season', 'phase', 'round', 'milestones', 'streaks'}
    assert (out['phase'], out['round']) == ('RS', 3)
    empty = pd.DataFrame(columns=COLS)
    assert build_round_hooks(empty, S)['streaks'] == []


# ---- On this day ----

def test_on_this_day_keys_and_ranking():
    games = make_games([
        g('1', '2019-12-10', 1, player_id='001', player_name='A', pir=39, pts=10),
        g('2', '2021-12-10', 1, player_id='002', player_name='B', pir=49, pts=5),
        g('3', '2022-12-10', 1, player_id='003', player_name='C', pir=20, pts=11),
        g('4', '2023-12-10', 1, player_id='004', player_name='D', pir=20, pts=15),
        g('5', '2023-12-11', 1, player_id='005', player_name='E', pir=90, pts=40),
    ])
    out = on_this_day(games, [])
    assert len(out) == 366 and '02-29' in out
    assert out['02-29'] == {'games': [], 'birthdays': []}
    day = out['12-10']['games']
    assert [x['pir'] for x in day] == [49, 39, 20, 20]
    assert [x['pts'] for x in day[2:]] == [15, 11]
    assert set(day[0]) == {'year', 'season', 'gamecode', 'player_id', 'name', 'team', 'opp',
                           'pts', 'reb', 'ast', 'pir', 'team_pts', 'opp_pts'}
    assert day[0]['year'] == 2021 and day[0]['name'] == 'B'


def test_on_this_day_scores():
    games = make_games([
        g('1', '2019-12-10', 1, player_id='001', pir=30, team_pts=98, opp_pts=89),
        g('2', '2020-12-10', 1, player_id='002', pir=20, team_pts=pd.NA, opp_pts=80)])
    games['team_pts'] = games['team_pts'].astype('Int64')
    games['opp_pts'] = games['opp_pts'].astype('Int64')
    day = on_this_day(games, [])['12-10']['games']
    assert (day[0]['team_pts'], day[0]['opp_pts']) == (98, 89)
    assert type(day[0]['team_pts']) is int and type(day[0]['opp_pts']) is int
    assert (day[1]['team_pts'], day[1]['opp_pts']) == (None, 80)


def test_milestone_has_step():
    reached = [m for m in milestones(make_games(
        [dict(g(0, '2025-01-01', 1), season=2025, pts=990), g(1, '2026-01-01', 1, pts=15)]), S)
        if m['kind'] == 'reached']
    assert reached[0]['stat'] == 'pts' and reached[0]['step'] == 1000
    up = [m for m in milestones(make_games(
        [dict(g(0, '2025-01-01', 1), season=2025, fg3m=95), g(1, '2026-01-01', 1, fg3m=3)]), S)
        if m['kind'] == 'upcoming' and m['stat'] == 'fg3m']
    assert up and up[0]['step'] == 100


def test_on_this_day_per_day_cap():
    games = make_games([g(str(i), '2019-12-10', 1, player_id=str(i), pir=i) for i in range(10)])
    assert len(on_this_day(games, [])['12-10']['games']) == 3


def test_on_this_day_keeps_earlier_years_when_build_year_games_dominate():
    rows = [g(str(i), '2026-12-10', 1, player_id=f'n{i}', pir=100 + i) for i in range(5)]
    rows += [g(str(50 + i), f'201{i}-12-10', 1, player_id=f'o{i}', pir=10 + i) for i in range(3)]
    day = on_this_day(make_games(rows), [])['12-10']['games']
    assert sorted(x['year'] for x in day if x['year'] < 2026) == [2010, 2011, 2012]
    assert len([x for x in day if x['year'] >= 2026]) == 3


def test_on_this_day_birthdays():
    out = on_this_day(make_games([g('1', '2019-12-10', 1)]), [
        {'player_id': '2', 'name': 'Younger', 'birth_date': '1992-12-10'},
        {'player_id': '1', 'name': 'Older', 'birth_date': '1986-12-10'},
        {'player_id': '3', 'name': 'Leap', 'birth_date': '1996-02-29'},
    ])
    assert out['12-10']['birthdays'] == [
        {'player_id': '1', 'name': 'Older', 'year': 1986},
        {'player_id': '2', 'name': 'Younger', 'year': 1992}]
    assert out['02-29']['birthdays'][0]['name'] == 'Leap'


class FakeResp:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


def test_fetch_birthdays_parses_and_caches(tmp_path):
    cache = tmp_path / 'roster.json'
    payload = {'data': [
        {'person': {'code': '006590', 'name': 'BEAUBOIS, RODRIGUE', 'birthDate': '1988-02-24T00:00:00'}},
        {'person': {'code': '000001', 'name': 'NO DATE', 'birthDate': None}}]}
    seen = {}

    def get(url, timeout):
        seen['url'] = url
        return FakeResp(payload)

    out = fetch_birthdays(2026, str(cache), get=get)
    assert out == [{'player_id': '006590', 'name': 'BEAUBOIS, RODRIGUE', 'birth_date': '1988-02-24'}]
    assert cache.exists()
    assert 'seasons/E2026/people?personType=J' in seen['url']


def test_fetch_birthdays_empty_response_keeps_cache(tmp_path):
    cache = tmp_path / 'roster.json'
    good = '[{"player_id": "1", "name": "X", "birth_date": "1990-01-01"}]'
    cache.write_text(good, encoding='utf-8')
    out = fetch_birthdays(2026, str(cache), get=lambda u, timeout: FakeResp({'data': []}))
    assert out[0]['player_id'] == '1'
    assert cache.read_text(encoding='utf-8') == good


def test_fetch_birthdays_falls_back(tmp_path):
    cache = tmp_path / 'roster.json'

    def boom(url, timeout):
        raise RuntimeError('offline')

    assert fetch_birthdays(2026, str(cache), get=boom) == []
    cache.write_text('[{"player_id": "1", "name": "X", "birth_date": "1990-01-01"}]', encoding='utf-8')
    assert fetch_birthdays(2026, str(cache), get=boom)[0]['player_id'] == '1'
    assert fetch_birthdays(2026, str(cache), get=lambda u, timeout: FakeResp({'oops': 1}))[0]['name'] == 'X'


def test_fetch_birthdays_normalizes_code_and_bad_cache(tmp_path):
    cache = tmp_path / 'roster.json'
    payload = {'data': [{'person': {'code': 'P006590', 'name': 'X', 'birthDate': '1988-02-24T00:00:00'}}]}
    assert fetch_birthdays(2026, str(cache), get=lambda u, timeout: FakeResp(payload))[0]['player_id'] == '006590'
    cache.write_text('{"not": "a list"}', encoding='utf-8')

    def boom(url, timeout):
        raise RuntimeError('offline')

    assert fetch_birthdays(2026, str(cache), get=boom) == []


def _reached_row(pid, name, stat, before, add):
    """Past-season row at `before` of stat, then a latest-round game adding `add`."""
    if stat == 'gp':
        return ([dict(g(0, '2025-01-01', 1), season=2025, player_id=pid, player_name=name)] * before
                + [g(1, '2026-01-01', 1, player_id=pid, player_name=name)] * add)
    return [dict(g(0, '2025-01-01', 1), season=2025, player_id=pid, player_name=name, **{stat: before}),
            g(1, '2026-01-01', 1, player_id=pid, player_name=name, **{stat: add})]


def _near_row(pid, name, gap=5, avg=10):
    return [dict(g(0, '2025-01-01', 1), season=2025, pts=4000 - gap - avg, player_id=pid, player_name=name),
            g(1, '2026-01-01', 1, pts=avg, player_id=pid, player_name=name)]


def test_reached_capped_at_three_when_upcoming_exist_and_stat_priority():
    rows = (_reached_row('001', 'Gp', 'gp', 199, 1)
            + _reached_row('002', 'Pts', 'pts', 990, 15)
            + _reached_row('003', 'Ast', 'ast', 495, 6)
            + _reached_row('004', 'Reb', 'reb', 495, 6))
    for i in range(3):
        rows += _near_row(f'10{i}', f'Near{i}', gap=5 + i)
    out = milestones(make_games(rows), S, limit=5)
    assert [(m['kind'], m['stat']) for m in out] == [
        ('reached', 'pts'), ('reached', 'ast'), ('reached', 'reb'),
        ('upcoming', 'pts'), ('upcoming', 'pts')]
    assert 'gp' not in [m['stat'] for m in out]


def test_reached_fills_all_lines_without_upcoming():
    rows = []
    for i in range(6):
        rows += _reached_row(f'00{i}', f'Name{i}', 'pts', 990, 15)
    out = milestones(make_games(rows), S, limit=5)
    assert [m['kind'] for m in out] == ['reached'] * 5


def test_streaks_at_most_two_lines_per_type():
    rows = []
    for i in range(4):
        rows += [dict(r, player_id=f'10{i}', player_name=f'Three{i}')
                 for r in _run([1] * 12, key='fg3m')]
    rows += [dict(r, player_id='200', player_name='Pir') for r in _run([20] * 5, key='pir', start=8)]
    rows += [dict(r, player_id='201', player_name='Ten') for r in _run([12] * 8, key='pts', start=5)]
    out = streaks(make_games(rows))
    types = [s['type'] for s in out]
    assert types.count('three') == 2
    assert 'pir15' in types and 'pts10' in types
