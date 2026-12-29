import json
import re

import pandas as pd

from rivalry_notes import (PRIORITY, build_rivalry_notes, current_teams, fmt_date, meetings, pair_notes,
                           player_facts, player_names, rank_facts, team_facts)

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
    assert 'EuroLeague' in f['text'] and 'since 2000-01' in f['text']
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
    assert 'have won all 3 EuroLeague meetings with {t:AAA} since 2000-01' in text
    assert 'never' not in text


def test_streak_snapped_after_run_of_four():
    games = frame(*[game(i, f'2026-12-0{i}', 'AAA', 'BBB', 70, 80) for i in (1, 2, 3, 4)],
                  game(5, '2026-12-11', 'AAA', 'BBB', 83, 76, season=2026))
    f = by_type(facts_for(games), 'streak_snapped')
    assert f['cites_last'] and f['date'] == '2026-12-11'
    assert '83-76' in f['text'] and 'Dec 11, 2026' in f['text'] and '4-game' in f['text']
    # a first win in the data is not "the first win since 2000-01" (that reads as a win in 2000-01)
    assert 'their first in 5 EuroLeague meetings with {t:BBB} since 2000-01' in f['text']


def test_streak_snapped_run_not_reaching_first_meeting_gives_previous_win_date():
    games = frame(game(0, '2019-01-01', 'AAA', 'BBB', 80, 70),
                  *[game(i, f'2020-02-0{i}', 'AAA', 'BBB', 70, 80) for i in (1, 2, 3, 4)],
                  game(5, '2020-03-01', 'AAA', 'BBB', 83, 76))
    text = by_type(facts_for(games), 'streak_snapped')['text']
    assert 'their first EuroLeague win over {t:BBB} since Jan 1, 2019' in text
    assert 'snapping a 4-game losing streak' in text


def test_streak_snapped_article():
    games = frame(game(0, '2019-01-01', 'AAA', 'BBB', 80, 70),
                  *[game(i, f'2020-{i:02d}-01', 'AAA', 'BBB', 70, 80) for i in range(1, 12)],
                  game(20, '2021-03-01', 'AAA', 'BBB', 83, 76))
    assert 'snapping an 11-game losing streak' in by_type(facts_for(games), 'streak_snapped')['text']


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
    assert fs[0]['text'] == '{t:AAA} have lost all 3 of their EuroLeague home games against {t:BBB} since 2000-01.'


def test_home_streak_left_out_when_the_overall_streak_covers_it():
    # BBB won the last 4 meetings; AAA's 3 home losses all fall inside that run
    games = frame(game(1, '2019-01-01', 'AAA', 'BBB', 80, 70), game(2, '2020-01-01', 'AAA', 'BBB', 70, 80),
                  game(3, '2020-02-01', 'BBB', 'AAA', 80, 70), game(4, '2020-03-01', 'AAA', 'BBB', 70, 80),
                  game(5, '2020-04-01', 'AAA', 'BBB', 70, 80))
    fs = facts_for(games)
    assert of_type(fs, 'streak_active') and of_type(fs, 'home_streak') == []


def test_home_streak_snapped_names_previous_home_win_date():
    # an away win on Jun 1, 2020 keeps the overall streak short, so only the home run is news
    games = frame(game(1, '2019-12-06', 'AAA', 'BBB', 90, 80),
                  *[game(i, f'2020-0{i}-01', 'AAA', 'BBB', 70, 80) for i in (2, 3, 4, 5)],
                  game(6, '2020-06-01', 'BBB', 'AAA', 70, 80),
                  game(7, '2026-12-11', 'AAA', 'BBB', 83, 76, season=2026))
    f = by_type(facts_for(games), 'home_streak')
    assert 'first EuroLeague home win' in f['text'] and 'Dec 6, 2019' in f['text'] and f['cites_last']
    assert '4 straight home losses' in f['text']


def test_home_streak_snapped_left_out_when_it_repeats_the_overall_one():
    # the previous home win was also the previous win overall: the streak_snapped fact says it all
    games = frame(game(1, '2019-12-06', 'AAA', 'BBB', 90, 80),
                  *[game(i, f'2020-0{i}-01', 'AAA', 'BBB', 70, 80) for i in (2, 3, 4, 5)],
                  game(7, '2026-12-11', 'AAA', 'BBB', 83, 76, season=2026))
    fs = facts_for(games)
    assert 'since Dec 6, 2019' in by_type(fs, 'streak_snapped')['text'] and of_type(fs, 'home_streak') == []


def test_home_streak_ignores_final_four_games():
    # three home losses, but one is a Final Four game with a nominal home flag -> only 2 count
    games = frame(game(1, '2020-01-01', 'AAA', 'BBB', 70, 80), game(2, '2020-02-01', 'AAA', 'BBB', 70, 80),
                  game(3, '2020-05-20', 'AAA', 'BBB', 70, 80, phase='FF'))
    assert of_type(facts_for(games), 'home_streak') == []


def test_margin_record_tie_takes_most_recent():
    games = frame(*[game(10 + i, f'2015-0{i}-01', 'AAA', 'BBB', 60, 55) for i in (1, 2, 3)], game(1, '2018-01-01', 'AAA', 'BBB', 100, 72), game(2, '2020-01-01', 'AAA', 'BBB', 90, 80),
                  game(3, '2021-03-17', 'BBB', 'AAA', 70, 98))
    f = by_type(facts_for(games), 'margin_record')
    assert 'Mar 17, 2021' in f['text'] and 'Jan 1, 2018' not in f['text'] and '28 points' in f['text']
    assert 'since 2000-01' in f['text'] and 'is tied for the widest margin' in f['text']
    games2 = frame(*[game(10 + i, f'2015-0{i}-01', 'AAA', 'BBB', 60, 55) for i in (1, 2, 3)], game(1, '2018-01-01', 'AAA', 'BBB', 100, 70), game(2, '2020-01-01', 'AAA', 'BBB', 90, 80),
                   game(3, '2021-03-17', 'BBB', 'AAA', 70, 98))
    assert 'is the widest margin (30 points)' in by_type(facts_for(games2), 'margin_record')['text']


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


def test_team_record_fresh_stats_by_one_club_make_one_fact():
    earlier = [game(i, f'2020-0{i}-01', 'AAA', 'BBB', 80, 78, fg3a={'AAA': 20, 'BBB': 20}, fg3m={'AAA': 8, 'BBB': 8})
               for i in range(1, 7)]
    last = game(9, '2021-01-01', 'AAA', 'BBB', 70, 60, fg3a={'AAA': 40, 'BBB': 20}, fg3m={'AAA': 15, 'BBB': 5})
    fresh = [x for x in facts_for(frame(*earlier, last)) if x['key'] == 'team_record_fresh']
    assert len(fresh) == 1
    assert ("{t:AAA}'s 40 three-point attempts and 15 three-pointers made on Jan 1, 2021 were each the most"
            in fresh[0]['text'])


def test_team_record_all_time_points_when_nothing_fresh():
    games = frame(*[game(10 + i, f'2015-0{i}-01', 'AAA', 'BBB', 60, 55) for i in (1, 2, 3)], game(1, '2018-01-01', 'AAA', 'BBB', 110, 90), game(2, '2020-01-01', 'AAA', 'BBB', 80, 70),
                  game(3, '2021-01-01', 'AAA', 'BBB', 85, 75))
    f = by_type(facts_for(games), 'team_record')
    assert f['key'] == 'team_record' and '110 points' in f['text'] and 'Jan 1, 2018' in f['text']
    assert not f['cites_last'] and 'were the most' in f['text']
    tie = frame(*[game(10 + i, f'2015-0{i}-01', 'AAA', 'BBB', 60, 55) for i in (1, 2, 3)], game(1, '2018-01-01', 'AAA', 'BBB', 110, 90), game(2, '2020-01-01', 'AAA', 'BBB', 80, 110),
                game(3, '2021-01-01', 'AAA', 'BBB', 85, 75))
    f = by_type(facts_for(tie), 'team_record')
    assert 'Jan 1, 2020' in f['text'] and 'were tied for the most' in f['text']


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
    assert 'have met twice at the EuroLeague Final Four' in f['text']
    assert 'since 2000-01' in f['text'] and '{t:AAA} 84-82' in f['text']


def test_big_games_final_when_both_won_semis():
    ff = ff_day(2012, '2013-05-01', '2013-05-03', [('AAA', 'CCC', 80, 70), ('BBB', 'DDD', 80, 70)],
                ('AAA', 'BBB', 70, 60))
    text = by_type(facts_for(frame(*ff)), 'big_games')['text']
    assert '2013 final' in text and 'semifinal' not in text


def test_big_games_playoff_series_result():
    po = [game(i, f'2012-04-0{i}', 'AAA', 'BBB', 80, 70, season=2011, phase='PO') for i in (1, 2, 3)] + \
         [game(i, f'2012-04-0{i}', 'AAA', 'BBB', 70, 80, season=2011, phase='PO') for i in (4, 5)]
    f = by_type(facts_for(frame(*po)), 'big_games')
    assert f['text'] == ('{t:AAA} and {t:BBB} have met once in the EuroLeague playoffs since 2000-01: '
                         '2011-12 ({t:AAA} won the series 3-2).')


def test_big_games_the_final_series_of_2000_01_is_called_the_final():
    po = [game(i, f'2001-05-0{i}', 'AAA', 'BBB', 80, 70, season=2000, phase='PO') for i in (1, 2, 3)]
    for rows, rnd in zip(po, (22, 23, 24)):
        for r in rows:
            r['round'] = rnd
    f = by_type(facts_for(frame(*po)), 'big_games')
    assert f['text'].endswith('playoffs since 2000-01: 2000-01 (final: {t:AAA} won the series 3-0).')
    for rows in po:
        for r in rows:
            r['round'] = 17      # a semifinal
    assert by_type(facts_for(frame(*po)), 'big_games')['text'].endswith(': 2000-01 ({t:AAA} won the series 3-0).')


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
    big = game(50, '2019-01-01', 'AAA', 'BBB', 100, 70)   # a 30-point margin: the margin record is written
    facts = facts_for(frame(*earlier, *po, *ff, big, last))
    assert len({f['type'] for f in facts}) >= 5
    for f in facts:
        assert 'EuroLeague' in f['text'] and '{t:AAA}' in f['text'] and '{t:BBB}' in f['text'], f
        assert 'since 2000-01' in f['text'] or f['type'] in ('streak_active', 'streak_snapped', 'home_streak')
        assert set(f) == {'type', 'key', 'text', 'players', 'date', 'cites_last', 'active', 'value'}


def test_big_games_final_when_away_team_won_semifinal():
    # BBB (away) wins its semifinal; its row comes second in the game. Pair then meets in the final.
    ff = ff_day(2012, '2013-05-01', '2013-05-03', [('AAA', 'CCC', 80, 70), ('DDD', 'BBB', 70, 80)],
                ('AAA', 'BBB', 70, 60))
    text = by_type(facts_for(frame(*ff)), 'big_games')['text']
    assert '2013 final' in text and 'third-place' not in text


# ---------------------------------------------------------------- player facts

def pgame(gc, date, home, away, hpts, apts, players, season=2020, phase='RS'):
    """players: (team, id, name, pts) tuples; a one-game filler row per club keeps both clubs in the game."""
    rows = []
    fillers = [(t, f'fill{gc}{t}', 'FILL, ER', 0) for t in (home, away)]
    for team, pid, name, pts in list(players) + fillers:
        opp = away if team == home else home
        r = {c: 0 for c in COLS}
        r.update(season=season, gamecode=gc, date=date, phase=phase, round=1, team=team, opp=opp,
                 home=team == home, won=(hpts > apts) == (team == home), team_pts=hpts if team == home else apts,
                 opp_pts=apts if team == home else hpts, player_id=pid, player_name=name, pts=pts)
        rows.append(r)
    return rows


def pfacts(games, active=(), a='AAA', b='BBB'):
    return player_facts(games, meetings(games, a, b), a, b, set(active))


def solo_games(n, wins_for_b=None, pid='008811', start=1, a_name='A', b_name='B'):
    """n meetings, one per month; player `pid` plays for BBB except in the games listed in wins_for_b's
    complement; BBB wins every game. wins_for_b is unused (BBB always wins)."""
    return [pgame(start + i, f'2020-{i + 1:02d}-01', 'AAA', 'BBB', 70, 80, [('BBB', pid, 'FALL, MOUSTAPHA', 5)])
            for i in range(n)]


def test_perfect_record_needs_five_games():
    gs = [pgame(i, f'2020-0{i}-01', 'AAA', 'BBB', 70, 80, [('BBB', '008811', 'FALL, MOUSTAPHA', 5)])
          for i in range(1, 5)]
    gs.append(pgame(5, '2020-05-01', 'BBB', 'AAA', 70, 80, [('AAA', '008811', 'FALL, MOUSTAPHA', 5)]))
    f = by_type(pfacts(frame(*gs)), 'player_perfect')
    assert '5-0' in f['text'] and '(4-0 with {t:BBB}, 1-0 with {t:AAA})' in f['text']
    assert 'since 2000-01' in f['text'] and f['players'] == ['008811']
    assert f['key'] == 'player_perfect_past'   # not active
    assert by_type(pfacts(frame(*gs), active={'008811'}), 'player_perfect')['key'] == 'player_perfect'
    assert of_type(pfacts(frame(*gs[:4])), 'player_perfect') == []


def test_winless_record_is_perfect_too():
    gs = [pgame(i, f'2020-0{i}-01', 'AAA', 'BBB', 80, 70, [('BBB', '008811', 'FALL, MOUSTAPHA', 5)])
          for i in range(1, 6)]
    assert by_type(pfacts(frame(*gs)), 'player_perfect')['text'] == \
        '{p:008811} is 0-5 with {t:BBB} in EuroLeague games against {t:AAA} since 2000-01.'


def lost_then(n_losses, win_last=True):
    gs = [pgame(i + 1, f'2020-0{i + 1}-01', 'AAA', 'BBB', 80, 70, [('BBB', 'N1', 'NUNN, KENDRICK', 5)])
          for i in range(n_losses)]
    if win_last:
        gs.append(pgame(50, '2026-12-11', 'AAA', 'BBB', 70, 80, [('BBB', 'N1', 'NUNN, KENDRICK', 5)]))
    return gs


def test_first_win_after_four_losses_in_last_meeting():
    f = by_type(pfacts(frame(*lost_then(4))), 'player_first_win')
    assert f['cites_last'] and 'after 4 losses' in f['text'] and 'Dec 11, 2026' in f['text']
    assert 'won his first EuroLeague game for {t:BBB} against {t:AAA}' in f['text']
    assert f['value'] == 4


def test_first_win_counts_only_games_for_the_same_club():
    # four losses for AAA (games against BBB) do not make a win for BBB "his first against AAA"
    gs = [pgame(i + 1, f'2020-0{i + 1}-01', 'AAA', 'BBB', 70, 80, [('AAA', 'N1', 'NUNN, KENDRICK', 5)])
          for i in range(4)]
    gs.append(pgame(50, '2026-12-11', 'AAA', 'BBB', 70, 80, [('BBB', 'N1', 'NUNN, KENDRICK', 5)]))
    assert of_type(pfacts(frame(*gs)), 'player_first_win') == []


def test_first_win_and_breakout_skip_players_whose_games_reach_the_first_season():
    gs = lost_then(4)
    gs[0] = pgame(1, '2001-01-01', 'AAA', 'BBB', 80, 70, [('BBB', 'N1', 'NUNN, KENDRICK', 5)], season=2000)
    assert of_type(pfacts(frame(*gs)), 'player_first_win') == []
    # same games with a 20-point last meeting: a breakout without the first-season row, none with it
    gs[-1] = pgame(50, '2026-12-11', 'AAA', 'BBB', 70, 80, [('BBB', 'N1', 'NUNN, KENDRICK', 20)])
    assert of_type(pfacts(frame(*gs)), 'player_breakout') == []
    gs[0] = pgame(1, '2002-01-01', 'AAA', 'BBB', 80, 70, [('BBB', 'N1', 'NUNN, KENDRICK', 5)], season=2001)
    assert of_type(pfacts(frame(*gs)), 'player_breakout') != []


def test_no_first_win_after_three_losses():
    assert of_type(pfacts(frame(*lost_then(3))), 'player_first_win') == []


def test_no_first_win_when_he_already_won_or_lost_last():
    assert of_type(pfacts(frame(*lost_then(4, win_last=False))), 'player_first_win') == []
    gs = lost_then(4)
    gs.insert(0, pgame(60, '2019-01-01', 'AAA', 'BBB', 70, 80, [('BBB', 'N1', 'NUNN, KENDRICK', 5)]))
    assert of_type(pfacts(frame(*gs)), 'player_first_win') == []


def test_player_high_tie_takes_most_recent_and_needs_six_meetings():
    gs = [pgame(1, '2020-01-01', 'AAA', 'BBB', 70, 80, [('AAA', 'Q1', 'ONE, A', 30), ('BBB', 'Q2', 'TWO, B', 12)]),
          pgame(2, '2020-02-01', 'AAA', 'BBB', 70, 80, [('AAA', 'Q1', 'ONE, A', 10), ('BBB', 'Q2', 'TWO, B', 30)])]
    gs += [pgame(i, f'2020-0{i}-01', 'AAA', 'BBB', 70, 80, [('AAA', 'Q1', 'ONE, A', 10)]) for i in (3, 4, 5)]
    assert of_type(pfacts(frame(*gs)), 'player_high') == []
    gs.append(pgame(6, '2020-06-01', 'AAA', 'BBB', 70, 80, [('AAA', 'Q1', 'ONE, A', 10)]))
    f = by_type(pfacts(frame(*gs)), 'player_high')
    assert '{p:Q2}' in f['text'] and '30 points on Feb 1, 2020' in f['text'] and 'since 2000-01' in f['text']
    assert not f['cites_last']


def leader_games(n=10):
    # n meetings; before the last one: X 139, Y 135; the last meeting adds Y +8 -> 143
    xy = [('AAA', 'X', 'XX, X', 0), ('BBB', 'Y', 'YY, Y', 0)]
    gs = [pgame(1, '2020-01-01', 'AAA', 'BBB', 70, 80, [('AAA', 'X', 'XX, X', 139), ('BBB', 'Y', 'YY, Y', 135)])]
    gs += [pgame(i, f'2020-{i:02d}-01', 'AAA', 'BBB', 70, 80, xy) for i in range(2, n)]
    gs.append(pgame(n, '2026-12-11', 'AAA', 'BBB', 70, 80, [('AAA', 'X', 'XX, X', 0), ('BBB', 'Y', 'YY, Y', 8)]))
    return gs


def test_player_leader_and_pass_into_first_in_last_meeting():
    fs = [f for f in pfacts(frame(*leader_games())) if f['type'] == 'player_leader']
    # the move into 1st replaces the plain leader fact (same player, same news)
    assert [f['text'] for f in fs] == [
        'On Dec 11, 2026, {p:Y} moved past {p:X} into 1st place in points in EuroLeague games between '
        '{t:AAA} and {t:BBB} since 2000-01 (143 to 139).']
    assert fs[0]['key'] == 'player_leader_pass' and fs[0]['cites_last'] and fs[0]['players'] == ['Y', 'X']


def test_pass_only_when_fresh_and_ten_meetings():
    games = frame(*leader_games())
    m = meetings(games, 'AAA', 'BBB')
    stale = [f for f in player_facts(games, m, 'AAA', 'BBB', set(), fresh=False) if f['type'] == 'player_leader']
    assert [f['key'] for f in stale] == ['player_leader']
    assert stale[0]['text'] == ('{p:Y} has scored the most points in EuroLeague games between {t:AAA} and {t:BBB} '
                                'since 2000-01 (143).')
    short = [f['key'] for f in pfacts(frame(*leader_games(9))) if f['type'] == 'player_leader']
    assert short == ['player_leader']


def test_leader_needs_five_meetings():
    assert [f for f in pfacts(frame(*leader_games(5))) if f['type'] == 'player_leader']
    assert [f for f in pfacts(frame(*leader_games(4))) if f['type'] == 'player_leader'] == []


def test_leader_tie_wording():
    gs = leader_games(6)
    gs[-1] = pgame(6, '2026-12-11', 'AAA', 'BBB', 70, 80, [('AAA', 'X', 'XX, X', 0), ('BBB', 'Y', 'YY, Y', 4)])
    f = by_type(pfacts(frame(*gs)), 'player_leader')
    assert 'is tied for the most points' in f['text'] and '(139)' in f['text']


def test_pass_for_second_place():
    gs = leader_games()
    gs[0] = pgame(1, '2020-01-01', 'AAA', 'BBB', 70, 80,
                  [('AAA', 'X', 'XX, X', 139), ('BBB', 'Y', 'YY, Y', 135), ('AAA', 'Z', 'ZZ, Z', 200)])
    gs[1] = pgame(2, '2020-02-01', 'AAA', 'BBB', 70, 80,
                  [('AAA', 'X', 'XX, X', 0), ('BBB', 'Y', 'YY, Y', 0), ('AAA', 'Z', 'ZZ, Z', 0)])
    fs = [f for f in pfacts(frame(*gs)) if f['type'] == 'player_leader']
    assert any('{p:Y} moved past {p:X} into 2nd place' in f['text'] and '(143 to 139)' in f['text'] for f in fs)
    assert any('{p:Z} has scored the most points' in f['text'] for f in fs)


def test_pass_outside_top_five_is_ignored():
    gs = []
    pts = {f'T{i}': 100 - i for i in range(6)}          # six players ahead
    low = [('AAA', k, f'N, {k}', v) for k, v in pts.items()]
    gs.append(pgame(1, '2020-01-01', 'AAA', 'BBB', 70, 80, low + [('BBB', 'LO', 'LO, L', 10), ('BBB', 'LP', 'LP, L', 12)]))
    gs += [pgame(i, f'2020-{i:02d}-01', 'AAA', 'BBB', 70, 80, [('BBB', 'LO', 'LO, L', 0)]) for i in range(2, 10)]
    gs.append(pgame(10, '2026-12-11', 'AAA', 'BBB', 70, 80, [('BBB', 'LO', 'LO, L', 5)]))   # 15 passes LP 12
    assert [f for f in pfacts(frame(*gs)) if f['key'] == 'player_leader_pass'] == []


def test_player_games_needs_ten():
    assert of_type(pfacts(frame(*solo_games(9))), 'player_games') == []
    f = by_type(pfacts(frame(*solo_games(10))), 'player_games')
    assert '10 EuroLeague games' in f['text'] and 'since 2000-01' in f['text'] and f['value'] == 10
    assert 'the most of any player since 2000-01' in f['text']
    tied = [pgame(i + 1, f'2020-{i + 1:02d}-01', 'AAA', 'BBB', 70, 80,
                  [('BBB', '008811', 'FALL, MOUSTAPHA', 5), ('AAA', '0099', 'OTHER, A', 5)]) for i in range(10)]
    assert 'tied for the most of any player' in by_type(pfacts(frame(*tied)), 'player_games')['text']


def test_both_sides_prefers_active_and_lists_up_to_three():
    ids = ['A1', 'A2', 'A3', 'A4']
    gs = []
    for i, pid in enumerate(ids):
        gs.append(pgame(2 * i + 1, f'2020-0{i + 1}-01', 'AAA', 'BBB', 70, 80, [('AAA', pid, f'N{i}, P', 1)]))
        gs.append(pgame(2 * i + 2, f'2020-0{i + 1}-02', 'AAA', 'BBB', 70, 80, [('BBB', pid, f'N{i}, P', 1)]))
    f = by_type(pfacts(frame(*gs), active={'A2', 'A3', 'A4'}), 'both_sides')
    assert f['players'] == ['A2', 'A3', 'A4'] and f['active'] and 'for both clubs' in f['text']
    assert '{p:A1}' not in f['text']
    assert '{p:A2}, {p:A3} and {p:A4} are among the 4 players who have played for both clubs' in f['text']
    two = by_type(pfacts(frame(*gs[:4])), 'both_sides')['text']
    assert two.startswith('{p:A1} and {p:A2} have played for both clubs in EuroLeague games')
    assert not by_type(pfacts(frame(*gs)), 'both_sides')['active']


def test_breakout_needs_three_earlier_games_and_15_points():
    def run(earlier, last_pts):
        gs = [pgame(i + 1, f'2020-0{i + 1}-01', 'AAA', 'BBB', 70, 80, [('BBB', 'F1', 'FOURNIER, EVAN', p)])
              for i, p in enumerate(earlier)]
        gs.append(pgame(50, '2026-12-11', 'AAA', 'BBB', 70, 80, [('BBB', 'F1', 'FOURNIER, EVAN', last_pts)]))
        return of_type(pfacts(frame(*gs)), 'player_breakout')
    f = run([2, 5, 2, 5], 21)[0]
    assert f['cites_last'] and f['text'] == ("{p:F1}'s 21 points on Dec 11, 2026 were more than he had scored in "
                                             "his previous 4 EuroLeague games between {t:AAA} and {t:BBB} "
                                             "combined (14).")
    assert run([2, 5, 2], 21) != [] and run([2, 5], 21) == []
    assert run([2, 5, 2, 5], 14) == []
    assert run([2, 5, 22, 5], 21) == []
    # a new high that only edges the old one is left out; doubling it is a fact
    assert run([20, 5, 2, 5], 21) == []
    assert 'doubled his previous high of 10 in EuroLeague games' in run([10, 5, 6, 5], 20)[0]['text']
    assert 'more than doubled his previous high of 9' in run([9, 5, 6, 5], 19)[0]['text']


def test_player_names_uses_latest_row():
    gs = [pgame(1, '2020-01-01', 'AAA', 'BBB', 70, 80, [('BBB', 'P0042', 'OLD, NAME', 5)]),
          pgame(2, '2021-01-01', 'AAA', 'BBB', 70, 80, [('BBB', '0042', 'NEW, NAME', 5)])]
    assert player_names(frame(*gs), ['P0042']) == {'0042': 'NEW, NAME'}
    assert player_names(frame(*gs), ['zzz']) == {}


def test_player_ids_are_normalized():
    gs = [pgame(i, f'2020-0{i}-01', 'AAA', 'BBB', 70, 80, [('BBB', 'P0042', 'X, Y', 5)]) for i in range(1, 6)]
    f = by_type(pfacts(frame(*gs), active={'P0042'}), 'player_perfect')
    assert f['players'] == ['0042'] and f['active']


def test_no_player_facts_without_meetings():
    gs = [pgame(1, '2020-01-01', 'AAA', 'CCC', 70, 80, [('AAA', 'P1', 'X, Y', 5)])]
    assert pfacts(frame(*gs)) == []


def test_every_player_fact_has_scope():
    gs = leader_games() + [pgame(10 + i, f'2021-0{i}-01', 'AAA', 'BBB', 70, 80,
                                 [('BBB', 'Y', 'YY, Y', 3), ('AAA', 'Y', 'YY, Y', 3)]) for i in range(1, 9)]
    gs += lost_then(4)
    fs = pfacts(frame(*gs), active={'Y'})
    assert len({f['type'] for f in fs}) >= 5
    for f in fs:
        assert 'EuroLeague' in f['text'] and '{t:AAA}' in f['text'] and '{t:BBB}' in f['text'], f
        if f['type'] in ('player_high', 'player_leader', 'player_games', 'player_perfect', 'both_sides'):
            assert 'since 2000-01' in f['text'], f
        assert set(f) == {'type', 'key', 'text', 'players', 'date', 'cites_last', 'active', 'value'}


# ---------------------------------------------------------------- ranking and pair notes

def rf(ftype, text='t', key=None, players=(), cites_last=False, active=False, value=0, date='2020-01-01'):
    return {'type': ftype, 'key': key or ftype, 'text': text, 'players': list(players), 'date': date,
            'cites_last': cites_last, 'active': active, 'value': float(value)}


def test_rank_puts_fresh_first_then_priority():
    facts = [rf('series', 'a'), rf('streak_snapped', 'b'), rf('margin_record', 'c', cites_last=True),
             rf('big_games', 'd')]
    out = rank_facts(facts, fresh=True)
    assert [f['text'] for f in out] == ['c', 'b', 'd', 'a']
    assert [f['fresh'] for f in out] == [True, False, False, False]
    assert set(out[0]) == {'type', 'text', 'fresh'}
    assert not any(f['fresh'] for f in rank_facts(facts, fresh=False))
    assert [f['text'] for f in rank_facts(facts, fresh=False)] == ['b', 'd', 'c', 'a']


def test_rank_fresh_team_record_uses_key_priority():
    facts = [rf('team_record', 'old', key='team_record'),
             rf('team_record', 'new', key='team_record_fresh', cites_last=True),
             rf('big_games', 'bg'), rf('series', 's'), rf('streak_active', 'st', cites_last=True)]
    assert [f['text'] for f in rank_facts(facts, fresh=True)][:2] == ['st', 'new']
    assert PRIORITY.index('team_record_fresh') < PRIORITY.index('big_games')
    # once the round has passed, a record set in the last meeting is just an all-time record
    assert [f['text'] for f in rank_facts(facts, fresh=False)] == ['st', 'bg', 's', 'new', 'old']


def test_rank_pass_and_retired_perfect_keys():
    facts = [rf('player_high', 'h'), rf('player_perfect', 'past', key='player_perfect_past'),
             rf('margin_record', 'm'), rf('player_leader', 'pass', key='player_leader_pass'),
             rf('player_perfect', 'now', active=True), rf('streak_active', 's')]
    assert [f['text'] for f in rank_facts(facts, False)] == ['s', 'now', 'pass', 'h', 'past', 'm']


def test_rank_within_type_active_then_value_then_date_then_text():
    facts = [rf('player_high', 'z', players=['1'], value=5), rf('player_high', 'a', players=['2'], active=True,
                                                                  value=1)]
    assert [f['text'] for f in rank_facts(facts, False)] == ['a', 'z']
    facts = [rf('big_games', 'x', value=1, date=None), rf('big_games', 'y', value=1, date='2019-01-01'),
             rf('big_games', 'w', value=1, date='2020-01-01'), rf('big_games', 'v', value=2, date='2000-01-01')]
    assert [f['text'] for f in rank_facts(facts, False)] == ['v', 'w', 'y', 'x']


def test_rank_caps_at_eight():
    facts = [rf('big_games', f't{i}', value=i) for i in range(12)]
    assert len(rank_facts(facts, False)) == 8
    assert len(rank_facts(facts, False, cap=3)) == 3


def test_rank_caps_two_per_player_type():
    facts = [rf('player_high', f'h{i}', players=[str(i)], value=10 - i) for i in range(4)]
    facts.append(rf('big_games', 'bg'))
    facts.append(rf('big_games', 'bg2', value=-1))
    out = rank_facts(facts, False)
    assert [f['text'] for f in out].count('bg') == 1 and 'bg2' in [f['text'] for f in out]
    assert len([f for f in out if f['type'] == 'player_high']) == 2


def test_rank_caps_two_facts_per_player():
    facts = [rf('player_perfect', 'p', players=['9']), rf('both_sides', 'b', players=['9', '8']),
             rf('player_games', 'g', players=['9'])]
    out = rank_facts(facts, False)
    assert [f['text'] for f in out] == ['p', 'g']
    # the skipped fact (both_sides) does not consume player 8's quota
    facts.append(rf('player_breakout', 'o', players=['8']))
    assert [f['text'] for f in rank_facts(facts, False)] == ['p', 'g', 'o']


def test_rank_is_deterministic_on_ties():
    facts = [rf('big_games', t) for t in ('c', 'a', 'b')]
    first = rank_facts(facts, False)
    assert [f['text'] for f in first] == ['a', 'b', 'c']
    assert rank_facts(list(reversed(facts)), False) == first


def rounds(games, mapping):
    """Set round per gamecode on a frame."""
    games = games.copy()
    games['round'] = games['gamecode'].map(mapping)
    return games


def test_pair_notes_fresh_only_when_last_meeting_in_latest_round():
    old = [game(20 + i, f'2015-0{i}-01', 'AAA', 'BBB', 80, 70, season=2014) for i in (1, 2, 3)]
    games = frame(*old,
                  game(1, '2026-10-01', 'AAA', 'BBB', 80, 70, season=2026),
                  game(2, '2026-11-01', 'AAA', 'BBB', 80, 70, season=2026),
                  game(3, '2026-12-01', 'AAA', 'BBB', 80, 70, season=2026),
                  game(4, '2026-12-11', 'CCC', 'DDD', 80, 70, season=2026))
    games = rounds(games, {1: 5, 2: 10, 3: 15, 4: 16, 21: 1, 22: 1, 23: 1})
    entry, _ = pair_notes(games, 'AAA', 'BBB', 2026, set())
    assert entry['meetings'] == 6 and entry['wins'] == {'AAA': 6, 'BBB': 0}
    assert entry['facts'] and not any(f['fresh'] for f in entry['facts'])
    # same pair meeting in the latest round: its last-meeting facts are fresh
    games2 = frame(*old,
                   game(1, '2026-10-01', 'AAA', 'BBB', 80, 70, season=2026),
                   game(2, '2026-11-01', 'AAA', 'BBB', 80, 70, season=2026),
                   game(3, '2026-12-11', 'AAA', 'BBB', 80, 70, season=2026))
    games2 = rounds(games2, {1: 5, 2: 10, 3: 16, 21: 1, 22: 1, 23: 1})
    entry2, _ = pair_notes(games2, 'AAA', 'BBB', 2026, set())
    assert any(f['fresh'] for f in entry2['facts'])


def test_pair_notes_not_fresh_before_round_one():
    games = frame(game(1, '2020-01-01', 'AAA', 'BBB', 80, 70, season=2025),
                  game(2, '2020-02-01', 'AAA', 'BBB', 80, 70, season=2025),
                  game(3, '2020-03-01', 'AAA', 'BBB', 80, 70, season=2025, phase='FF'))
    entry, _ = pair_notes(games, 'AAA', 'BBB', 2026, set())
    assert entry['facts'] and not any(f['fresh'] for f in entry['facts'])


def test_pair_notes_last_is_json_native():
    games = frame(game(1, '2026-10-01', 'AAA', 'BBB', 80, 70, season=2026),
                  game(2, '2026-12-11', 'BBB', 'AAA', 80, 70, season=2026))
    games['round'] = games['round'].astype('Int64')
    entry, ids = pair_notes(games, 'AAA', 'BBB', 2026, set())
    assert entry['last'] == {'date': '2026-12-11', 'season': 2026, 'round': 1, 'phase': 'RS', 'home': 'BBB',
                             'away': 'AAA', 'home_pts': 80, 'away_pts': 70}
    json.dumps(entry)
    assert isinstance(ids, set)
    for f in entry['facts']:
        assert set(f) == {'type', 'text', 'fresh'}


def test_pair_with_no_meetings():
    games = frame(game(1, '2026-10-01', 'AAA', 'CCC', 80, 70, season=2026))
    entry, ids = pair_notes(games, 'AAA', 'BBB', 2026, set())
    assert entry == {'meetings': 0, 'wins': {'AAA': 0, 'BBB': 0}, 'last': None, 'facts': []}
    assert ids == set()


def test_pair_with_two_meetings_has_few_facts():
    games = frame(game(1, '2020-01-01', 'AAA', 'BBB', 80, 70), game(2, '2020-02-01', 'BBB', 'AAA', 80, 70))
    entry, _ = pair_notes(games, 'AAA', 'BBB', 2026, set())
    assert 1 <= len(entry['facts']) <= 3
    assert {f['type'] for f in entry['facts']} <= {'series', 'big_games'}
    assert not any(f['type'] in ('team_record', 'margin_record') for f in entry['facts'])


def test_current_teams_falls_back_to_schedule(tmp_path):
    sched = tmp_path / 's.json'
    sched.write_text(json.dumps([{'homecode': 'ZZZ', 'awaycode': 'AAA'}, {'homecode': 'BBB', 'awaycode': 'ZZZ'}]))
    games = frame(game(1, '2025-10-01', 'AAA', 'CCC', 80, 70, season=2025))
    assert current_teams(games, 2026, str(sched)) == ['AAA', 'BBB', 'ZZZ']
    games2 = frame(game(1, '2026-10-01', 'QQQ', 'CCC', 80, 70, season=2026))
    assert current_teams(games2, 2026, str(sched)) == ['AAA', 'BBB', 'CCC', 'QQQ', 'ZZZ']


def test_build_has_every_pair_and_referenced_players():
    g = []
    gc = 1
    for i, (h, a) in enumerate([('AAA', 'BBB'), ('BBB', 'AAA'), ('AAA', 'CCC'), ('AAA', 'BBB'), ('BBB', 'AAA'),
                                ('AAA', 'BBB'), ('BBB', 'AAA')]):
        g.append(game(gc, f'2026-10-{gc:02d}', h, a, 80, 70, season=2026))
        gc += 1
    games = frame(*g)
    games['pts'] = 7
    out = build_rivalry_notes(games, 2026, ['AAA', 'BBB', 'CCC'])
    assert set(out['pairs']) == {'AAA-BBB', 'AAA-CCC', 'BBB-CCC'}
    assert out['season'] == 2026 and out['since'] == '2000-01'
    assert out['pairs']['BBB-CCC']['meetings'] == 0
    cited = {p for pair in out['pairs'].values() for f in pair['facts'] for p in re.findall(r'\{p:([^}]+)\}', f['text'])}
    assert cited and cited <= set(out['players'])
    assert set(out['players']) == cited
    json.dumps(out)


# ---------------------------------------------------------------- final-review fixes

def _po_series(season, results):
    """results: list of True (AAA wins) / False (BBB wins), one playoff game each."""
    return [game(100 + i, f'{season + 1}-04-{i + 1:02d}', 'AAA', 'BBB', 80 if w else 70, 70 if w else 80,
                 season=season, phase='PO') for i, w in enumerate(results)]


def _po_text(results, season, current=2026):
    games = frame(*_po_series(season, results))
    m = meetings(games, 'AAA', 'BBB')
    from rivalry_notes import _big_game_facts
    return by_type(_big_game_facts(m, games, 'AAA', 'BBB', current), 'big_games')['text']


def test_unfinished_current_series_is_not_reported_as_won():
    t = _po_text([True, True, False], 2026)
    assert '{t:AAA} lead the series 2-1' in t and 'won the series' not in t
    assert 'EuroLeague' in t and '{t:BBB}' in t and 'since 2000-01' in t


def test_unfinished_current_series_tied():
    t = _po_text([True, False], 2026)
    assert 'the series is tied 1-1' in t and 'split' not in t and 'won the series' not in t


def test_decided_current_series_is_a_win():
    assert '{t:AAA} won the series 3-1' in _po_text([True, True, False, True], 2026)


def test_past_series_unaffected_by_current_season():
    assert '{t:AAA} won the series 2-1' in _po_text([True, True, False], 2025)
    assert 'split 1-1' in _po_text([True, False], 2025)


def test_record_thresholds_are_six_meetings():
    from rivalry_notes import MIN_RECORD_MEETINGS, MIN_HIGH_MEETINGS
    assert MIN_RECORD_MEETINGS == 6 and MIN_HIGH_MEETINGS == 6


def test_margin_record_needs_margin_of_fifteen():
    def six(margin):
        return frame(*[game(i, f'2020-0{i}-01', 'AAA', 'BBB', 70 + margin, 70) for i in range(1, 7)])
    assert of_type(facts_for(six(14)), 'margin_record') == []
    assert len(of_type(facts_for(six(15)), 'margin_record')) == 1


def test_five_meetings_have_no_record_facts():
    games = frame(*[game(i, f'2020-0{i}-01', 'AAA', 'BBB', 100, 60) for i in range(1, 6)])
    fs = facts_for(games)
    assert of_type(fs, 'margin_record') == [] and of_type(fs, 'team_record') == []


def test_current_teams_unions_schedule_with_games(tmp_path):
    sched = tmp_path / 's.json'
    sched.write_text(json.dumps([{'homecode': 'ZZZ', 'awaycode': 'AAA'}]))
    games = frame(game(1, '2026-10-01', 'QQQ', 'CCC', 80, 70, season=2026))
    assert current_teams(games, 2026, str(sched)) == ['AAA', 'CCC', 'QQQ', 'ZZZ']
    assert current_teams(games, 2026, str(tmp_path / 'missing.json')) == ['CCC', 'QQQ']


def test_winless_perfect_ranks_below_big_games():
    assert PRIORITY.index('big_games') < PRIORITY.index('player_perfect_winless')
    assert PRIORITY.index('player_perfect') < PRIORITY.index('home_streak')


def test_winless_perfect_fact_key():
    gs = [pgame(i, f'2020-0{i}-01', 'AAA', 'BBB', 80, 70, [('BBB', '008811', 'FALL, MOUSTAPHA', 5)])
          for i in range(1, 6)]
    f = by_type(pfacts(frame(*gs), active={'008811'}), 'player_perfect')
    assert f['key'] == 'player_perfect_winless' and f['type'] == 'player_perfect'
    gs2 = [pgame(i, f'2020-0{i}-01', 'AAA', 'BBB', 70, 80, [('BBB', '008811', 'FALL, MOUSTAPHA', 5)])
           for i in range(1, 6)]
    assert by_type(pfacts(frame(*gs2), active={'008811'}), 'player_perfect')['key'] == 'player_perfect'


# ── the SuproLeague of 2000-01 (game codes above 1000) ───────────────────────

def supro_game(gc, date, home, away, hpts, apts, phase='RS'):
    return game(1000 + gc, date, home, away, hpts, apts, season=2000, phase=phase)


def test_first_win_since_a_supro_win_is_not_called_a_euroleague_one():
    games = frame(supro_game(1, '2000-11-01', 'AAA', 'BBB', 80, 70),
                  *[game(i, f'2002-02-0{i}', 'AAA', 'BBB', 70, 80, season=2001) for i in (1, 2, 3, 4)],
                  game(5, '2002-03-01', 'AAA', 'BBB', 83, 76, season=2001))
    facts = facts_for(games)
    text = by_type(facts, 'streak_snapped')['text']
    assert 'their first win over {t:BBB} since a SuproLeague win on Nov 1, 2000' in text
    assert 'EuroLeague win' not in text


def test_first_home_win_since_a_supro_win_is_not_called_a_euroleague_one():
    games = frame(supro_game(1, '2000-11-01', 'AAA', 'BBB', 80, 70),
                  *[game(i, f'2002-02-0{i}', 'AAA', 'BBB', 70, 80, season=2001) for i in (1, 2, 3, 4)],
                  game(5, '2002-02-10', 'BBB', 'AAA', 70, 80, season=2001),
                  game(6, '2002-03-01', 'AAA', 'BBB', 83, 76, season=2001))
    text = by_type(facts_for(games), 'home_streak')['text']
    assert 'their first home win over {t:BBB} since a SuproLeague win on Nov 1, 2000, after 4' in text


def test_final_four_meetings_of_both_competitions_do_not_read_as_one_event():
    games = frame(supro_game(1, '2001-05-13', 'AAA', 'BBB', 80, 70, phase='FF'),
                  game(9, '2006-04-30', 'AAA', 'BBB', 70, 80, season=2005, phase='FF'))
    text = by_type(facts_for(games), 'big_games')['text']
    assert 'have met twice at the Final Four (EuroLeague and SuproLeague) since 2000-01: ' in text


def test_supro_only_big_games_name_the_competition_once():
    po = [supro_game(i, f'2001-04-0{i}', 'AAA', 'BBB', 80, 70, phase='PO') for i in (1, 2)]
    text = by_type(facts_for(frame(*po)), 'big_games')['text']
    assert text.count('SuproLeague') == 1, text
    assert "have met once in the playoffs since 2000-01, in that season's SuproLeague ({t:AAA} " in text
    ff = supro_game(1, '2001-05-13', 'AAA', 'BBB', 80, 70, phase='FF')
    text = by_type(facts_for(frame(ff)), 'big_games')['text']
    assert text.count('SuproLeague') == 1, text
