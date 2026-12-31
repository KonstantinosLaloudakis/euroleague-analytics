import json
import math
from pathlib import Path

import pandas as pd
import pytest

import league_history as lh
import team_totals

COLS = ('pts', 'fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta', 'oreb', 'dreb', 'reb', 'ast', 'stl', 'tov', 'blk', 'pf')
# (gamecode, phase, team, minutes of the five players, totals in COLS order)
GAMES = [
    (1, 'RS', 'AAA', [40, 40, 40, 30, 29], [80, 20, 40, 8, 20, 16, 20, 10, 20, 32, 18, 6, 12, 3, 20]),
    (1, 'RS', 'BBB', [40] * 5, [70, 22, 44, 4, 16, 14, 18, 8, 22, 30, 14, 4, 14, 1, 22]),
    (2, 'TS', 'AAA', [45] * 5, [90, 24, 46, 9, 24, 15, 22, 12, 24, 36, 20, 8, 16, 2, 24]),     # one overtime
    (2, 'TS', 'BBB', [45] * 5, [88, 21, 38, 10, 30, 16, 25, 6, 26, 34, 22, 5, 10, 4, 26]),
    (3, 'PO', 'AAA', [40] * 5, [150, 60, 61, 9, 9, 3, 3, 40, 40, 80, 50, 30, 1, 20, 40]),
    (3, 'PO', 'BBB', [40] * 5, [20, 1, 60, 1, 9, 0, 0, 0, 1, 1, 1, 1, 30, 0, 1]),
]
# the first game's fifth player of AAA played 29 minutes, the sixth 21: 200 in all
EXTRA = [(1, 'RS', 'AAA', 21)]


def season(s=2000, games=GAMES, extra=EXTRA):
    pg = [(s, gc, phase, team, f'{team}{i}', float(m), row[0]) for gc, phase, team, minutes, row in games
          for i, m in enumerate(minutes)]
    pg += [(s, gc, phase, team, f'{team}x', float(m), 80) for gc, phase, team, m in extra]
    totals = []
    for gc, _, team, _, row in games:
        v = dict(zip(COLS, row))
        totals.append((s, gc, team, *(v.get(c, 0) for c in team_totals.COLS)))
    return (pd.DataFrame(pg, columns=['season', 'gamecode', 'phase', 'team', 'player_id', 'minutes', 'team_pts']),
            pd.DataFrame(totals, columns=['season', 'gamecode', 'team'] + team_totals.COLS))


def rows(pg, totals, pace=(), current=2030):
    return lh.season_rows(pg, totals, list(pace), current)


# ── season rows ──

def test_every_number_of_a_season():
    [r] = rows(*season())
    # sums over the four RS and TS team-games; the PO game counts nowhere
    assert r == {
        's': 2000, 'gp': 2, 'pts': 82.0,
        'pace': 73.22,          # game 1: 72.36 possessions in 40 minutes; game 2: 83.34 in 45
        'ortg': 105.33076,        # 328 points, 258 + 0.44 * 85 - 36 + 52 = 311.4 possessions
        'fg2': 51.78571, 'fg3': 34.44444, 'ft': 71.76471, 'sh3': 34.88372, 'ftr': 32.94574,
        'reb': 33.0, 'ast': 18.5, 'astp': 62.71186, 'tov': 13.0, 'tovp': 16.69878, 'stl': 5.75, 'blk': 2.5, 'pf': 23.0,
        'n30': 4.75,            # 4 + 5 + 5 + 5, the player with exactly 30 among them
    }


def test_a_player_at_exactly_thirty_minutes_counts():
    pg, totals = season()
    pg.loc[pg['minutes'] == 30, 'minutes'] = 29.9
    assert rows(pg, totals)[0]['n30'] == 4.5


def test_seasons_come_oldest_first():
    a, b = season(2001), season(2000)
    assert [r['s'] for r in rows(pd.concat([a[0], b[0]]), pd.concat([a[1], b[1]]))] == [2000, 2001]


def test_pace_json_replaces_points_pace_and_rating():
    pace = [{'season': 2000, 'pace': 70.5, 'pts_per_game': 81.25, 'ortg': 110.0, 'games': 2}]
    [r] = rows(*season(), pace=pace)
    assert (r['pts'], r['pace'], r['ortg'], r['fg2']) == (81.25, 70.5, 110.0, 51.78571)


@pytest.mark.parametrize('games', [1, 3])
def test_pace_json_of_other_games_does_not_replace_those_of_the_season_being_played(games):
    pace = [{'season': 2000, 'pace': 70.5, 'pts_per_game': 81.25, 'ortg': 110.0, 'games': games}]
    [r] = rows(*season(), pace=pace, current=2000)
    assert (r['gp'], r['pts'], r['pace'], r['ortg']) == (2, 82.0, 73.22, 105.33076)


def test_pace_json_of_the_same_games_replaces_them_in_the_season_being_played_too():
    pace = [{'season': 2000, 'pace': 70.5, 'pts_per_game': 81.25, 'ortg': 110.0, 'games': 2}]
    [r] = rows(*season(), pace=pace, current=2000)
    assert (r['pts'], r['pace'], r['ortg']) == (81.25, 70.5, 110.0)


def test_a_completed_season_takes_pace_json_although_it_lacks_a_game():
    pace = [{'season': 2000, 'pace': 70.5, 'pts_per_game': 81.25, 'ortg': 110.0, 'games': 1}]
    assert rows(*season(), pace=pace)[0]['pace'] == 70.5


def test_a_completed_season_that_pace_json_should_have_is_a_gap():
    with pytest.raises(ValueError, match='2007'):
        rows(*season(2007))


def test_the_season_being_played_keeps_the_formula_without_pace_json():
    assert rows(*season(2007), current=2007)[0]['pace'] == 73.22


def test_pace_json_alone_gives_no_row():
    pace = [{'season': 2020, 'pace': 70.0, 'pts_per_game': 80.0, 'ortg': 110.0}]
    assert [r['s'] for r in rows(*season(), pace=pace, current=2020)] == [2000]


def without(totals, gamecode, team):
    return totals[~((totals['gamecode'] == gamecode) & (totals['team'] == team))]


def test_a_team_game_without_totals_stops_a_completed_season():
    pg, totals = season()
    with pytest.raises(ValueError, match='2000 game 2'):
        rows(pg, without(totals, 2, 'BBB'))


@pytest.mark.parametrize('n, tail', [(5, '2000 game 5'), (7, '2000 game 5 and 2 more')])
def test_the_error_names_only_the_first_five_games(n, tail):
    values = [80, 20, 40, 8, 20, 16, 20, 10, 20, 30, 15, 5, 16, 2, 20]
    pg, _ = season(games=[(gc, 'RS', team, [40] * 5, values) for gc in range(1, n + 1) for team in ('AAA', 'BBB')], extra=())
    with pytest.raises(ValueError) as e:
        rows(pg, team_totals.frame([]))
    assert str(e.value).startswith('no team totals for 2000 game 1, ') and str(e.value).endswith(tail)


def test_a_team_game_without_totals_drops_the_game_in_the_season_being_played():
    pg, totals = season()
    [r] = rows(pg, without(totals, 2, 'BBB'), current=2000)
    assert (r['gp'], r['pts'], r['pace'], r['n30']) == (1, 75.0, 72.36, 4.5)


def test_the_season_being_played_without_any_totals_gives_no_row():
    pg, _ = season()
    assert rows(pg, team_totals.frame([]), current=2000) == []


def test_a_season_being_played_without_games_gives_no_row():
    pg, totals = season()
    assert [r['s'] for r in rows(pg, totals, current=2026)] == [2000]
    assert rows(pg[pg['phase'] == 'PO'], totals, current=2000) == []


# ── the split ──

def test_the_split_of_a_scoring_change():
    a = {'ortg': 100.0, 'pace': 70.0}
    assert lh.scoring_split(a, {'ortg': 110.0, 'pace': 70.0}) == 1
    assert lh.scoring_split(a, {'ortg': 100.0, 'pace': 75.0}) == 0
    there = lh.scoring_split(a, {'ortg': 110.0, 'pace': 75.0})
    swapped = lh.scoring_split(a, {'ortg': 100.0 * 75 / 70, 'pace': 70.0 * 1.1})
    assert there == pytest.approx(math.log(1.1) / math.log(1.1 * 75 / 70)) and swapped == pytest.approx(1 - there)


# ── the findings ──

def row(s, **values):
    return {'s': s, 'sh3': 30.0, 'pts': 80.0, 'pace': 72.0, 'ortg': 110.0, 'fg2': 52.0, 'ft': 75.0, 'tovp': 18.0,
            'ftr': 35.0, 'astp': 50.0, 'n30': 1.5, **values}


FIRST = row(2000, sh3=30.1, pts=81.3, pace=75.2, ortg=107.6, fg2=53.2, ft=72.0, tovp=19.5, ftr=40.8, astp=38.3, n30=2.2)
LOW = row(2010, sh3=32.6, pts=74.3, pace=70.5, ortg=104.3, fg2=50.9, ft=74.0, tovp=19.6, ftr=33.2, astp=51.1, n30=1.4)
LAST = row(2025, sh3=41.3, pts=86.2, pace=73.8, ortg=116.0, fg2=55.6, ft=78.0, tovp=16.8, ftr=30.8, astp=61.9, n30=0.7)
HISTORY = [FIRST, LOW, LAST]
KEYS = ['threes', 'scoring', 'pace', 'shooting', 'line', 'assists', 'stars']


def part(key, history=HISTORY):
    return lh.findings(history)['parts'][key]


def changed(**values):
    """HISTORY with other numbers in the last season."""
    return [FIRST, LOW, {**LAST, **values}]


def test_all_seven_parts_have_a_title_a_text_and_a_note_or_none():
    found = lh.findings(HISTORY)
    assert list(found) == ['lede', 'parts'] and list(found['parts']) == KEYS
    assert all(list(p) == ['title', 'text', 'note'] + ['card'] * (key == 'threes') for key, p in found['parts'].items())


def test_threes():
    assert part('threes')['title'] == 'The three-point era'
    assert part('threes')['text'] == 'Threes grew from 30.1% of all shots in 2000-01 to 41.3% in 2025-26.'
    p = part('threes', changed(sh3=30.14))          # the shown numbers are level
    assert (p['title'], p['text']) == ('Threes', 'Threes, share of all shots: 30.1% in 2000-01, 30.1% in 2025-26.')


def line_history(before, after, *later):
    return [FIRST, row(2009, sh3=before), row(2010, sh3=after)] + [row(2011 + i, sh3=v) for i, v in enumerate(later)]


MOVED = 'The three-point line moved from 6.25 m to 6.75 m for 2010-11.'


def test_the_note_on_the_line():
    assert part('threes', line_history(36.6, 32.6, 35.0, 36.6, 36.7, 41.0))['note'] == (
        MOVED + ' Threes fell from 36.6% to 32.6% of shots that season and were back above the old level in 2013-14.')
    assert part('threes', line_history(36.6, 32.6, 36.6))['note'] == MOVED       # not above yet
    assert part('threes', line_history(32.6, 36.6, 41.0))['note'] == MOVED       # no fall
    assert part('threes', [FIRST])['note'] == MOVED
    assert part('threes', changed(sh3=20.0))['note'] == MOVED                     # the note stays on a neutral part


def test_scoring():
    p = part('scoring')
    assert p['title'] == 'Scoring: down, then up'
    assert p['text'] == ('Teams scored 81.3 points a game in 2000-01, 74.3 in 2010-11, the fewest of any completed season, '
                         'and 86.2 in 2025-26.')
    assert p['note'] == 'About 70% of the rise since 2010-11 is better scoring per possession; the rest is more possessions.'
    p = part('scoring', [FIRST, {**LOW, 'pts': 90.0}, LAST])            # the first season is the lowest
    assert (p['title'], p['text'], p['note']) == ('Scoring', 'Points a team a game: 81.3 in 2000-01, 86.2 in 2025-26.', None)
    assert part('scoring', changed(pts=74.3))['title'] == 'Scoring'      # level with the low is no rise


@pytest.mark.parametrize('values', [{'ortg': 116.0, 'pace': 70.6}, {'ortg': 104.4, 'pace': 80.0},
                                    {'ortg': 100.0, 'pace': 80.0}, {'ortg': 104.3, 'pace': 70.5}])
def test_no_split_note_when_one_side_did_nearly_all(values):
    p = part('scoring', changed(**values))
    assert p['title'] == 'Scoring: down, then up' and p['note'] is None


def test_pace():
    assert part('pace') == {
        'title': 'Slower, then faster again', 'note': None,
        'text': 'Teams had 75.2 possessions per 40 minutes in 2000-01, 70.5 in 2010-11, the fewest of any completed season, '
                'and 73.8 in 2025-26.'}
    p = part('pace', changed(pace=70.0))
    assert (p['title'], p['text']) == ('Pace', 'Possessions per 40 minutes: 75.2 in 2000-01, 70.0 in 2025-26.')


def test_shooting():
    assert part('shooting') == {
        'title': 'Better shooting, fewer mistakes', 'note': None,
        'text': 'Two-pointers went in 53.2% of the time in 2000-01 and 55.6% in 2025-26, free throws 72.0% and 78.0%. '
                'Turnovers fell from 19.5 to 16.8 per 100 possessions.'}


@pytest.mark.parametrize('values', [{'fg2': 53.2}, {'ft': 72.0}, {'tovp': 19.5}])
def test_shooting_needs_all_three(values):
    p = part('shooting', changed(**values))
    n = {**LAST, **values}
    assert p['title'] == 'Shooting and turnovers'
    assert p['text'] == (f"Two-point percentage: 53.2% in 2000-01, {n['fg2']:.1f}% in 2025-26. "
                         f"Free-throw percentage: 72.0% in 2000-01, {n['ft']:.1f}% in 2025-26. "
                         f"Turnovers per 100 possessions: 19.5 in 2000-01, {n['tovp']:.1f} in 2025-26.")


def test_line():
    assert part('line') == {'title': 'Fewer trips to the line', 'note': None,
                            'text': 'Teams tried 40.8 free throws per 100 shots in 2000-01 and 30.8 in 2025-26.'}
    p = part('line', changed(ftr=41.0))
    assert (p['title'], p['text']) == ('Free throws',
                                       'Free throws tried per 100 shots: 40.8 in 2000-01, 41.0 in 2025-26.')


def test_assists():
    assert part('assists') == {
        'title': 'More baskets come from a pass', 'text': '38.3% of baskets came with an assist in 2000-01, 61.9% in 2025-26.',
        'note': 'Part of the rise may come from scorers giving assists more freely. The box scores cannot tell the two apart.'}
    assert part('assists', changed(astp=38.3)) == {
        'title': 'Assists', 'text': 'Baskets with an assist: 38.3% in 2000-01, 38.3% in 2025-26.', 'note': None}


def test_stars():
    assert part('stars') == {'title': 'Stars play less', 'note': None,
                             'text': 'A team had 2.2 players a game with 30 minutes or more in 2000-01, and 0.7 in 2025-26.'}
    p = part('stars', changed(n30=2.2))
    assert (p['title'], p['text']) == ('Long minutes',
                                       'Players a team a game with 30 minutes or more: 2.2 in 2000-01, 2.2 in 2025-26.')


def test_the_lede():
    assert lh.findings(HISTORY)['lede'] == ('From 2000-01 to 2025-26, threes went from 30.1% to 41.3% of all shots, and '
                                            'baskets with an assist from 38.3% to 61.9%.')
    for values in ({'sh3': 30.0}, {'astp': 30.0}):
        assert lh.findings(changed(**values))['lede'] == 'League averages of every EuroLeague season since 2000-01.'


def test_a_single_completed_season_is_neutral_everywhere():
    found = lh.findings([FIRST])
    assert [p['title'] for p in found['parts'].values()] == [
        'Threes', 'Scoring', 'Pace', 'Shooting and turnovers', 'Free throws', 'Assists', 'Long minutes']
    assert found['lede'] == 'League averages of every EuroLeague season since 2000-01.'
    assert found['parts']['pace']['text'] == 'Possessions per 40 minutes: 75.2 in 2000-01, 75.2 in 2000-01.'
    assert found['parts']['scoring']['note'] is None and found['parts']['assists']['note'] is None


def test_a_pace_just_under_a_tie_is_not_rounded_twice():
    # 25 games, 3762.48 possessions of 50 team-games: 75.2496 a game, which 3 decimals would turn into 75.25 and "75.3"
    games = []
    for gc in range(1, 26):
        for i, team in enumerate(('AAA', 'BBB')):
            n = 2 * (gc - 1) + i
            values = [80, 20, 40, 8, 20, 16, 37 if n == 0 else 20, 10, 20, 30, 15, 5, 17 if n < 15 else 16, 2, 20]
            games.append((gc, 'RS', team, [40] * 5, values))
    found = rows(*season(games=games, extra=()))
    assert found[0]['pace'] == 75.2496
    assert lh.findings(found)['parts']['pace']['text'] == 'Possessions per 40 minutes: 75.2 in 2000-01, 75.2 in 2000-01.'


def test_every_note_of_the_published_file_fits_two_lines_of_a_picture():
    found = json.loads((Path(__file__).resolve().parents[1] / 'docs' / 'data' / 'league_history.json').read_text(encoding='utf-8'))
    for key, p in found['parts'].items():
        assert len(p.get('card') or p['note'] or '') <= 185, key


def test_the_note_of_the_picture_of_the_threes_says_the_move_and_the_fall():
    def card(shares):
        found = lh.findings([{**FIRST, 's': s, 'sh3': v} for s, v in shares])
        return found['parts']['threes']['card']

    moved = 'The three-point line moved to 6.75 m for 2010-11'
    assert card([(2009, 36.649), (2010, 32.6), (2015, 37.0)]) == moved + ': threes fell from 36.6% to 32.6% of shots.'
    assert card([(2009, 36.6), (2010, 32.6)]) == moved + ': threes fell from 36.6% to 32.6% of shots.'
    assert card([(2009, 30.0), (2010, 32.6)]) == moved + '.'
    assert card([(2000, 30.0)]) == moved + '.'
