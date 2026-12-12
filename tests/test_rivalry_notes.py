import pandas as pd

from rivalry_notes import fmt_date, meetings, team_facts

COLS = ['season', 'gamecode', 'date', 'phase', 'round', 'team', 'opp', 'home', 'won', 'team_pts',
        'opp_pts', 'player_id', 'player_name', 'starter', 'minutes', 'pts', 'fg2m', 'fg2a', 'fg3m',
        'fg3a', 'ftm', 'fta', 'oreb', 'dreb', 'reb', 'ast', 'stl', 'tov', 'blk', 'blk_against',
        'pf', 'fd', 'pir', 'plus_minus']


def game(gc, date, home, away, hpts, apts, season=2020, phase='RS', fg3a=None, fg3m=None):
    """Two player rows per team; fg3a/fg3m are {team: total} (split on the first row)."""
    fg3a, fg3m = fg3a or {}, fg3m or {}
    rows = []
    for team, opp, is_home, mine, theirs in ((home, away, True, hpts, apts), (away, home, False, apts, hpts)):
        for i in range(2):
            r = {c: 0 for c in COLS}
            r.update(season=season, gamecode=gc, date=date, phase=phase, round=1, team=team, opp=opp,
                     home=is_home, won=mine > theirs, team_pts=mine, opp_pts=theirs,
                     player_id=f'{team}{i}', player_name='X', fg3a=fg3a.get(team, 0) if i == 0 else 0,
                     fg3m=fg3m.get(team, 0) if i == 0 else 0)
            rows.append(r)
    return rows


def frame(*games):
    return pd.DataFrame([r for g in games for r in g])[COLS]


def facts_for(games, a='AAA', b='BBB'):
    return team_facts(meetings(games, a, b), games, a, b)


def by_type(facts, t):
    return [f for f in facts if f['type'] == t][0]


def of_type(facts, t):
    return [f for f in facts if f['type'] == t]


def lost_run(n, winner_home='BBB', loser='AAA', start=1, season=2015):
    """n games, each won by BBB, dated 2015-01-01.. (one per day)."""
    return [game(start + i, f'{season}-01-{i + 1:02d}', 'BBB' if i % 2 else 'AAA', 'AAA' if i % 2 else 'BBB',
                 70 if i % 2 else 80, 80 if i % 2 else 70, season=season) for i in range(n)]


def test_fmt_date():
    assert fmt_date('2026-12-11') == 'Dec 11, 2026'
    assert fmt_date('2021-02-05') == 'Feb 5, 2021'


def test_meetings_one_row_per_game_sorted():
    games = frame(game(3, '2020-03-01', 'AAA', 'BBB', 70, 77),
                  game(1, '2020-01-01', 'AAA', 'BBB', 80, 78),
                  game(2, '2020-02-01', 'BBB', 'AAA', 90, 79),
                  game(9, '2020-02-01', 'AAA', 'CCC', 90, 79))
    m = meetings(games, 'AAA', 'BBB')
    assert len(m) == 3
    assert list(m['winner']) == ['AAA', 'BBB', 'BBB']
    assert list(m['margin']) == [2, 11, 7]
    assert list(m['home']) == ['AAA', 'BBB', 'AAA']
    assert list(m['win_pts']) == [80, 90, 77]
    assert meetings(games, 'BBB', 'AAA')['winner'].tolist() == ['AAA', 'BBB', 'BBB']
    assert meetings(games, 'AAA', 'DDD').empty


def test_series_fact_names_leader_and_scope():
    games = frame(game(1, '2020-01-01', 'AAA', 'BBB', 70, 80), game(2, '2020-02-01', 'AAA', 'BBB', 70, 80),
                  game(3, '2020-03-01', 'AAA', 'BBB', 80, 70))
    f = by_type(facts_for(games), 'series')
    assert '{t:BBB}' in f['text'] and '{t:AAA}' in f['text'] and '2-1' in f['text']
    assert 'Euroleague' in f['text'] and 'since 2007-08' in f['text']
    assert f['key'] == 'series'


def test_series_tied_wording():
    games = frame(game(1, '2020-01-01', 'AAA', 'BBB', 70, 80), game(2, '2020-02-01', 'AAA', 'BBB', 80, 70))
    assert 'tied 1-1' in by_type(facts_for(games), 'series')['text']


def test_no_facts_without_meetings():
    games = frame(game(1, '2020-01-01', 'AAA', 'CCC', 70, 80))
    assert facts_for(games) == []


def test_streak_active_needs_three():
    # AAA wins first, then BBB wins 3 (5 meetings so it is not "every")
    base = [game(1, '2020-01-01', 'AAA', 'BBB', 80, 70), game(2, '2020-01-08', 'AAA', 'BBB', 80, 70)]
    three = frame(*base, *[game(3 + i, f'2020-02-0{i + 1}', 'AAA', 'BBB', 70, 80) for i in range(3)])
    f = by_type(facts_for(three), 'streak_active')
    assert '3 straight' in f['text'] and '{t:BBB}' in f['text'] and 'since Feb 1, 2020' in f['text']
    two = frame(*base, *[game(3 + i, f'2020-02-0{i + 1}', 'AAA', 'BBB', 70, 80) for i in range(2)])
    assert of_type(facts_for(two), 'streak_active') == []


def test_streak_active_covering_every_meeting_says_every_meeting_since():
    games = frame(*[game(i, f'2020-02-0{i}', 'AAA', 'BBB', 70, 80) for i in (1, 2, 3)])
    text = by_type(facts_for(games), 'streak_active')['text']
    assert 'every Euroleague meeting since 2007-08' in text
    assert 'never' not in text


def test_streak_snapped_after_run_of_four():
    games = frame(*[game(i, f'2026-12-0{i}', 'AAA', 'BBB', 70, 80) for i in (1, 2, 3, 4)],
                  game(5, '2026-12-11', 'AAA', 'BBB', 83, 76, season=2026))
    f = by_type(facts_for(games), 'streak_snapped')
    assert f['cites_last'] and f['date'] == '2026-12-11'
    assert '83-76' in f['text'] and 'Dec 11, 2026' in f['text'] and '4-game' in f['text']
    assert 'every earlier meeting since 2007-08' in f['text']


def test_streak_snapped_run_not_reaching_first_meeting_gives_start_date():
    games = frame(game(0, '2019-01-01', 'AAA', 'BBB', 80, 70),
                  *[game(i, f'2020-02-0{i}', 'AAA', 'BBB', 70, 80) for i in (1, 2, 3, 4)],
                  game(5, '2020-03-01', 'AAA', 'BBB', 83, 76))
    text = by_type(facts_for(games), 'streak_snapped')['text']
    assert '(since Feb 1, 2020)' in text


def test_no_streak_snapped_after_run_of_three():
    games = frame(*[game(i, f'2020-02-0{i}', 'AAA', 'BBB', 70, 80) for i in (1, 2, 3)],
                  game(5, '2020-03-01', 'AAA', 'BBB', 83, 76))
    assert of_type(facts_for(games), 'streak_snapped') == []


def test_home_streak_active_three_home_losses():
    # AAA is home in all three and loses each; BBB wins at AAA
    games = frame(game(1, '2020-01-01', 'AAA', 'BBB', 70, 80), game(2, '2020-02-01', 'AAA', 'BBB', 70, 80),
                  game(3, '2020-03-01', 'AAA', 'BBB', 70, 80), game(4, '2020-04-01', 'BBB', 'AAA', 70, 80))
    fs = of_type(facts_for(games), 'home_streak')
    assert len(fs) == 1
    assert '{t:AAA}' in fs[0]['text'] and 'every Euroleague home game' in fs[0]['text'] and '3 games' in fs[0]['text']


def test_home_streak_snapped_names_previous_home_win_date():
    games = frame(game(1, '2019-12-06', 'AAA', 'BBB', 90, 80),
                  *[game(i, f'2020-0{i}-01', 'AAA', 'BBB', 70, 80) for i in (2, 3, 4, 5)],
                  game(7, '2026-12-11', 'AAA', 'BBB', 83, 76, season=2026))
    f = by_type(facts_for(games), 'home_streak')
    assert 'first Euroleague home win' in f['text'] and 'Dec 6, 2019' in f['text'] and f['cites_last']
    assert '4 straight home losses' in f['text']


def test_home_streak_ignores_final_four_games():
    # three home losses, but one is a Final Four game with a nominal home flag -> only 2 count
    games = frame(game(1, '2020-01-01', 'AAA', 'BBB', 70, 80), game(2, '2020-02-01', 'AAA', 'BBB', 70, 80),
                  game(3, '2020-05-20', 'AAA', 'BBB', 70, 80, phase='FF'))
    assert of_type(facts_for(games), 'home_streak') == []


def test_margin_record_tie_takes_most_recent():
    games = frame(game(1, '2018-01-01', 'AAA', 'BBB', 100, 72), game(2, '2020-01-01', 'AAA', 'BBB', 90, 80),
                  game(3, '2021-03-17', 'BBB', 'AAA', 70, 98))
    f = by_type(facts_for(games), 'margin_record')
    assert 'Mar 17, 2021' in f['text'] and 'Jan 1, 2018' not in f['text'] and '28 points' in f['text']
    assert 'since 2007-08' in f['text']


def test_records_need_three_meetings():
    games = frame(game(1, '2020-01-01', 'AAA', 'BBB', 100, 72), game(2, '2020-02-01', 'AAA', 'BBB', 90, 80))
    fs = facts_for(games)
    assert of_type(fs, 'margin_record') == [] and of_type(fs, 'team_record') == []


def test_team_record_fresh_when_last_meeting_sets_3pa_high():
    earlier = [game(i, f'2020-0{i}-01', 'AAA', 'BBB', 80, 78, fg3a={'AAA': 30 + i, 'BBB': 20}) for i in range(1, 7)]
    # max earlier is 36 -> make last 40 for AAA; lower points than the all-time points high
    last = game(9, '2021-01-01', 'AAA', 'BBB', 70, 60, fg3a={'AAA': 40, 'BBB': 20})
    facts = facts_for(frame(*earlier, last))
    f = [x for x in facts if x['key'] == 'team_record_fresh'][0]
    assert '40 three-point attempts' in f['text'] and f['cites_last'] and 'Jan 1, 2021' in f['text']
    assert f['type'] == 'team_record' and '{t:BBB}' in f['text']


def test_team_record_not_fresh_with_fewer_than_five_earlier_meetings():
    earlier = [game(i, f'2020-0{i}-01', 'AAA', 'BBB', 80, 78, fg3a={'AAA': 10, 'BBB': 10}) for i in range(1, 5)]
    last = game(9, '2021-01-01', 'AAA', 'BBB', 70, 60, fg3a={'AAA': 40, 'BBB': 20})
    assert not [x for x in facts_for(frame(*earlier, last)) if x['key'] == 'team_record_fresh']


def test_team_record_fresh_needs_to_beat_the_other_club_too():
    earlier = [game(i, f'2020-0{i}-01', 'AAA', 'BBB', 80, 78, fg3a={'AAA': 10, 'BBB': 10}) for i in range(1, 7)]
    last = game(9, '2021-01-01', 'AAA', 'BBB', 70, 60, fg3a={'AAA': 40, 'BBB': 45})
    texts = [x['text'] for x in facts_for(frame(*earlier, last)) if x['key'] == 'team_record_fresh']
    assert len(texts) == 1 and '45 three-point attempts' in texts[0]


def test_team_record_all_time_points_when_nothing_fresh():
    games = frame(game(1, '2018-01-01', 'AAA', 'BBB', 110, 90), game(2, '2020-01-01', 'AAA', 'BBB', 80, 70),
                  game(3, '2021-01-01', 'AAA', 'BBB', 85, 75))
    f = by_type(facts_for(games), 'team_record')
    assert f['key'] == 'team_record' and '110 points' in f['text'] and 'Jan 1, 2018' in f['text']
    assert not f['cites_last']


def ff_day(season, d1, d2, semis, final):
    """semis: [(home, away, hpts, apts)] on d1; final: (home, away, hpts, apts) on d2."""
    gs = [game(season * 10 + i, d1, *s, season=season, phase='FF') for i, s in enumerate(semis)]
    gs.append(game(season * 10 + 9, d2, *final, season=season, phase='FF'))
    return gs


def test_big_games_final_four_names_rounds():
    # 2008: AAA beats BBB in a semifinal; 2024: both lose semis to others, meet on day 2 -> third-place game
    ff08 = ff_day(2008, '2009-05-01', '2009-05-03', [('AAA', 'BBB', 84, 82), ('CCC', 'DDD', 70, 60)],
                  ('AAA', 'CCC', 70, 60))
    ff24 = ff_day(2024, '2025-05-23', '2025-05-25', [('CCC', 'AAA', 80, 70), ('DDD', 'BBB', 80, 70)],
                  ('BBB', 'AAA', 93, 97))
    games = frame(*ff08, *ff24)
    f = by_type(facts_for(games), 'big_games')
    assert '2009 semifinal' in f['text'] and '2025 third-place game' in f['text'] and 'Final Four' in f['text']
    assert 'since 2007-08' in f['text'] and '{t:AAA} 84-82' in f['text']


def test_big_games_final_when_both_won_semis():
    ff = ff_day(2012, '2013-05-01', '2013-05-03', [('AAA', 'CCC', 80, 70), ('BBB', 'DDD', 80, 70)],
                ('AAA', 'BBB', 70, 60))
    text = by_type(facts_for(frame(*ff)), 'big_games')['text']
    assert '2013 final' in text and 'semifinal' not in text


def test_big_games_playoff_series_result():
    po = [game(i, f'2012-04-0{i}', 'AAA', 'BBB', 80, 70, season=2011, phase='PO') for i in (1, 2, 3)] + \
         [game(i, f'2012-04-0{i}', 'AAA', 'BBB', 70, 80, season=2011, phase='PO') for i in (4, 5)]
    f = by_type(facts_for(frame(*po)), 'big_games')
    assert '2011-12 playoffs' in f['text'] and '{t:AAA} won 3-2' in f['text'] and 'since 2007-08' in f['text']


def test_play_in_is_not_a_big_game():
    games = frame(game(1, '2024-04-10', 'AAA', 'BBB', 80, 70, season=2023, phase='PI'),
                  game(2, '2024-12-01', 'AAA', 'BBB', 80, 70, season=2024))
    fs = facts_for(games)
    assert of_type(fs, 'big_games') == []
    assert '2-0' in by_type(fs, 'series')['text']


def test_every_team_fact_has_scope():
    earlier = [game(i, f'2020-0{i}-01', 'AAA', 'BBB', 80, 78, fg3a={'AAA': 30 + i, 'BBB': 20}) for i in range(1, 7)]
    po = [game(20 + i, f'2012-04-0{i}', 'AAA', 'BBB', 80, 70, season=2011, phase='PO') for i in (1, 2, 3)]
    ff = ff_day(2008, '2009-05-01', '2009-05-03', [('AAA', 'BBB', 84, 82), ('CCC', 'DDD', 70, 60)],
                ('AAA', 'CCC', 70, 60))
    last = game(99, '2021-01-01', 'AAA', 'BBB', 70, 60, fg3a={'AAA': 40, 'BBB': 20})
    facts = facts_for(frame(*earlier, *po, *ff, last))
    assert len({f['type'] for f in facts}) >= 5
    for f in facts:
        assert 'Euroleague' in f['text'] and '{t:AAA}' in f['text'] and '{t:BBB}' in f['text'], f
        assert 'since 2007-08' in f['text'] or f['type'] in ('streak_active', 'streak_snapped', 'home_streak')
        assert set(f) == {'type', 'key', 'text', 'players', 'date', 'cites_last', 'active', 'value'}


def test_big_games_final_when_away_team_won_semifinal():
    # BBB (away) wins its semifinal; its row comes second in the game. Pair then meets in the final.
    ff = ff_day(2012, '2013-05-01', '2013-05-03', [('AAA', 'CCC', 80, 70), ('DDD', 'BBB', 70, 80)],
                ('AAA', 'BBB', 70, 60))
    text = by_type(facts_for(frame(*ff)), 'big_games')['text']
    assert '2013 final' in text and 'third-place' not in text
