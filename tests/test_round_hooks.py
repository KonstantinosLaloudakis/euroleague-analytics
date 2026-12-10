import pandas as pd

from round_hooks import build_round_hooks, latest_round, milestones, played_recently, streaks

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
