import json
import os
import re

import pandas as pd
import pytest

import build_clubs
import build_seasons as bs
import clubs
from season_config import COMPLETED_SEASONS
from tests.test_build_clubs import coach_file, game, put, schedule, write
from tests.test_build_league_history import totals

DATA = os.path.join(os.path.dirname(__file__), '..', 'docs', 'data')
POINTS = {'AAA': 90, 'BBB': 85, 'CCC': 80, 'DDD': 70}
SEMIS = [('AAA', 'CCC', 90, 80), ('DDD', 'BBB', 70, 85)]
LAST = [('CCC', 'DDD', 80, 70), ('AAA', 'BBB', 90, 85)]     # third place, final
KEYS = ['season', 'status', 'prev', 'next', 'format', 'champion', 'runner_up', 'final', 'summary', 'standings', 'series',
        'ratings', 'min_gp', 'leaders', 'best_games', 'trend', 'notes']


def regular(season):
    """Games 1 to 12: AAA scores 90 in every game, BBB 85, CCC 80, DDD 70."""
    pairs = [(a, b) for a in POINTS for b in POINTS if a != b]
    return [r for gc, (a, b) in enumerate(pairs, 1) for r in game(season, gc, a, b, POINTS[a], POINTS[b])]


def after(season, games, first=13, phase='FF'):
    return [r for gc, g in enumerate(games, first) for r in game(season, gc, *g, phase=phase)]


def single(slot, home, away, a, b, gc):
    """An entry of docs/data/series/{S}.json with one game."""
    winner = home if a > b else away
    return {'id': slot, 'round': slot.rstrip('12'), 'label': slot.title(), 'format': 'single_game', 'high_seed': {'team': home},
            'low_seed': {'team': away}, 'wins': {'high': int(a > b), 'low': int(b > a)}, 'winner': winner,
            'games': [{'date': f'2018-10-{gc}', 'home': home, 'away': away, 'home_score': a, 'away_score': b, 'gamecode': gc}]}


def quarterfinal(slot, home, away, wins, winner):
    return {'id': slot, 'round': 'qf', 'label': f'Quarterfinal {slot[2:]}', 'format': 'best_of_5', 'high_seed': {'team': home},
            'low_seed': {'team': away}, 'wins': {'high': wins[0], 'low': wins[1]}, 'winner': winner, 'games': [{'gamecode': 99}]}


FINAL_FOUR = {'final': single('final', *LAST[1], 16), 'third': single('third', *LAST[0], 15),
              'sf2': single('sf2', *SEMIS[1], 14), 'sf1': single('sf1', *SEMIS[0], 13)}


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for module in (bs, build_clubs):
        monkeypatch.setattr(module, 'BOX_SEASONS', [2016, 2017, 2018, 2020])
        monkeypatch.setattr(module, 'CURRENT_SEASON', 2020)
    (tmp_path / 'data_cache').mkdir()
    data = tmp_path / 'docs' / 'data'
    for s in (2016, 2017, 2018):
        write(tmp_path, s, regular(s) + after(s, SEMIS + LAST))
        put(data / 'series' / f'{s}.json', {'season': s, 'series': FINAL_FOUR})
    write(tmp_path, 2020, regular(2020))
    for s in (2016, 2017, 2018, 2020):
        coach_file(tmp_path, s, 16)
        totals(tmp_path, s, regular(s) + (after(s, SEMIS + LAST) if s != 2020 else []))
        put(data / 'impact' / f'{s}.json', {'rows': [{'code': 'BBB0', 'rapm': 4.5, 'wins': 1.25, 'q': True}]})
    put(tmp_path / 'data_cache' / 'final_standings.json', {str(s): {'RS': [
        {'group': 'Regular Season', 'pos': i, 'code': t, 'w': 8 - 2 * i, 'l': 2 * i - 2} for i, t in enumerate(POINTS, 1)]}
        for s in (2016, 2017, 2018)})
    put(tmp_path / 'standings_2020.json', {'season': 2020, 'rounds': {
        '9': [{'code': 'AAA', 'position': 1, 'wins': 1, 'losses': 0}],
        '12': [{'code': t, 'position': i, 'wins': 8 - 2 * i, 'losses': 2 * i - 2} for i, t in enumerate(POINTS, 1)]}})
    put(data / 'current' / 'pace.json', {'league': [{'season': s, 'pace': 70.0 + s % 10, 'pts_per_game': 80.0}
                                                    for s in (2016, 2017, 2018, 2020)]})
    put(data / '2018' / '16.json', {})
    return tmp_path


def out(root):
    return root / 'docs' / 'data' / 'season_pages'


def read(root, name):
    return json.loads((out(root) / f'{name}.json').read_text(encoding='utf-8'))


def files(root):
    return {str(p.relative_to(out(root))): p.stat().st_mtime_ns for p in out(root).rglob('*.json')}


def test_writes_every_file_once_and_removes_stale_ones(root, capsys):
    put(out(root) / '2011.json', {})
    assert bs.main([]) == 0
    first = files(root)
    assert set(first) == {'index.json', '2016.json', '2017.json', '2018.json', '2020.json'}
    assert bs.main([]) == 0 and files(root) == first
    text = capsys.readouterr().out
    assert '5 file(s) changed, 1 removed' in text and '0 file(s) changed, 0 removed' in text and 'WARNING' not in text


def test_an_early_season_has_no_impact_leaders_and_no_warning(root, monkeypatch, capsys):
    for module in (bs, build_clubs):
        monkeypatch.setattr(module, 'BOX_SEASONS', [2006, 2016, 2020])
    write(root, 2006, regular(2006) + after(2006, SEMIS + LAST))
    coach_file(root, 2006, 16)
    totals(root, 2006, regular(2006) + after(2006, SEMIS + LAST))
    put(root / 'docs' / 'data' / 'series' / '2006.json', {'season': 2006, 'series': FINAL_FOUR})
    table = json.loads((root / 'data_cache' / 'final_standings.json').read_text(encoding='utf-8'))
    put(root / 'data_cache' / 'final_standings.json', {**table, '2006': table['2016']})
    assert bs.main([]) == 0
    page = read(root, 2006)
    assert page['leaders']['impact'] == [] and 'impact' not in capsys.readouterr().out
    assert page['trend']['pace'] == {'v': None, 'prev': None, 'diff': None}
    assert page['trend']['pts']['v'] == 81.25         # the regular season alone: (90 + 85 + 80 + 70) / 4


def test_index(root):
    assert bs.main([]) == 0
    index = read(root, 'index')
    assert list(index) == ['season', 'current', 'seasons'] and (index['season'], index['current']) == (2020, 2020)
    assert [r['season'] for r in index['seasons']] == [2020, 2018, 2017, 2016]
    assert index['seasons'][1] == {
        'season': 2018, 'status': 'done', 'champion': 'AAA', 'runner_up': 'BBB', 'score': [90, 85], 'teams': 4, 'games': 16,
        'scorer': {'code': 'AAA0', 'name': 'AAA, P0', 'team': 'AAA', 'v': 60.0},
        'top': {'code': 'AAA', 'rating': read(root, 2018)['ratings'][0]['rating']}}
    now = index['seasons'][0]
    assert (now['status'], now['champion'], now['score'], now['games']) == ('playing', None, None, 12)


def test_a_completed_season(root):
    assert bs.main([]) == 0
    page = read(root, 2018)
    assert list(page) == KEYS
    assert (page['season'], page['status'], page['prev'], page['next']) == (2018, 'done', 2017, 2020)
    assert (page['champion'], page['runner_up'], page['min_gp'], page['notes']) == ('AAA', 'BBB', 4, [])
    assert page['final'] == {'winner': 'AAA', 'loser': 'BBB', 'score': [90, 85], 'date': '2018-10-16', 'gamecode': 16, 'ot': 0,
                             'replay': True}
    assert page['format'] == {'teams': 4, 'groups': 1, 'top16': False, 'playin': False, 'qf': None, 'final_four': True}
    assert page['summary'][0]['text'] == '{t:AAA} won the title, beating {t:BBB} 90-85 in the final.'
    table = page['standings']['RS'][0]
    assert table['group'] is None and [(r['code'], r['w'], r['l'], r['finish']) for r in table['rows']] == [
        ('AAA', 6, 0, 'title'), ('BBB', 4, 2, 'final'), ('CCC', 2, 4, 'ff'), ('DDD', 0, 6, 'ff')]
    assert [(r['code'], r['rank'], r['w'], r['l'], r['finish']) for r in page['ratings']] == [
        ('AAA', 1, 8, 0, 'title'), ('BBB', 2, 5, 3, 'final'), ('CCC', 3, 3, 5, 'ff'), ('DDD', 4, 0, 8, 'ff')]
    assert list(page['ratings'][0]) == ['code', 'rating', 'rank', 'w', 'l', 'finish']
    assert page['ratings'][0]['rating'] == table['rows'][0]['rating'] == round(table['rows'][0]['rating'], 2)
    assert page['leaders']['pts'][0]['code'] == 'AAA0' and [r['v'] for r in page['leaders']['impact']] == [4.5]
    assert {g['gamecode']: g['replay'] for g in page['best_games']['pts']} == {
        g['gamecode']: g['gamecode'] == 16 for g in page['best_games']['pts']}
    assert page['trend']['pace'] == {'v': 78.0, 'prev': 77.0, 'diff': 1.0}
    assert read(root, 2016)['prev'] is None and read(root, 2016)['trend']['pace']['prev'] is None


def test_a_best_game_of_a_completed_season_with_a_replay_file_links_to_it(root):
    put(root / 'docs' / 'data' / '2018' / '1.json', {})
    assert bs.main([]) == 0
    games = [g for found in read(root, 2018)['best_games'].values() for g in found]
    assert {g['replay'] for g in games if g['gamecode'] == 1} == {True}
    assert {g['replay'] for g in games if g['gamecode'] not in (1, 16)} == {False}


def test_a_series_without_a_label_gets_one_and_a_warning(root, capsys):
    entries = {k: {x: y for x, y in e.items() if x != 'label'} for k, e in FINAL_FOUR.items()}
    for s in (2018, 2020):
        put(root / 'docs' / 'data' / 'series' / f'{s}.json', {'season': s, 'series': entries})
    write(root, 2020, regular(2020) + after(2020, SEMIS + LAST))
    assert bs.main([]) == 0
    assert [e['label'] for e in read(root, 2020)['series']] == ['Semifinal', 'Semifinal', 'Third-place game', 'Final']
    text = capsys.readouterr().out
    assert 'WARNING 2020: a playoff series without a label' in text and 'WARNING 2018: a playoff series without a label' in text


def test_between_the_playin_and_the_quarterfinals_the_format_says_so(root):
    write(root, 2020, regular(2020) + after(2020, [('CCC', 'DDD', 80, 70)], 13, 'PI'))
    assert bs.main([]) == 0
    page = read(root, 2020)
    assert page['format']['playin'] is True and [e['round'] for e in page['series']] == ['pi']


def test_series_lines_in_playing_order_with_the_ids_of_the_series_page(root):
    qf = {'qf2': quarterfinal('qf2', 'BBB', 'EEE', (3, 1), 'BBB'), 'qf1': quarterfinal('qf1', 'AAA', 'FFF', (2, 2), None)}
    data = root / 'docs' / 'data'
    put(data / 'series' / '2018.json', {'season': 2018, 'series': {**FINAL_FOUR, **qf}})
    write(root, 2018, regular(2018) + after(2018, SEMIS + LAST) + after(2018, [('CCC', 'DDD', 80, 70)], 17, 'PI'))
    assert bs.main([]) == 0
    page = read(root, 2018)
    assert [e['id'] for e in page['series']] == [None, 'qf1', 'qf2', 'sf1', 'sf2', 'third', 'final']
    pi, qf1, qf2 = page['series'][:3]
    assert pi == {'id': None, 'round': 'pi', 'label': 'Play-in', 'home': 'CCC', 'away': 'DDD', 'score': [80, 70], 'winner': 'CCC',
                  'best_of': 1, 'gamecode': 17, 'date': '2018-10-17', 'replay': False}
    assert qf1 == {'id': 'qf1', 'round': 'qf', 'label': 'Quarterfinal 1', 'home': 'AAA', 'away': 'FFF', 'score': [2, 2],
                   'winner': None, 'best_of': 5, 'gamecode': None, 'date': None, 'replay': False}
    assert (qf2['score'], qf2['winner']) == ([3, 1], 'BBB') and page['format']['qf'] == 'best_of_5'
    assert page['series'][-1] == {'id': 'final', 'round': 'final', 'label': 'Final', 'home': 'AAA', 'away': 'BBB',
                                  'score': [90, 85], 'winner': 'AAA', 'best_of': 1, 'gamecode': 16, 'date': '2018-10-16',
                                  'replay': True}
    # the Series page takes the numbering of this season from its dashboard
    other = {'qf3': {'round': 'qf', 'high_seed': {'team': 'FFF'}, 'low_seed': {'team': 'AAA'}}}
    put(data / 'archive' / '2018' / 'dashboard.json', {'series': other})
    assert bs.main([]) == 0
    assert [(e['id'], e['home']) for e in read(root, 2018)['series'][1:3]] == [('qf2', 'BBB'), ('qf3', 'AAA')]


def test_the_current_season_so_far(root):
    assert bs.main([]) == 0
    page = read(root, 2020)
    assert (page['status'], page['prev'], page['next']) == ('playing', 2018, None)
    assert (page['champion'], page['runner_up'], page['final'], page['series']) == (None, None, None, [])
    assert page['format'] == {'teams': 4, 'groups': 1, 'top16': False, 'playin': False, 'qf': None, 'final_four': False}
    assert [(r['pos'], r['code'], r['w'], r['finish']) for r in page['standings']['RS'][0]['rows']] == [
        (1, 'AAA', 6, 'playing'), (2, 'BBB', 4, 'playing'), (3, 'CCC', 2, 'playing'), (4, 'DDD', 0, 'playing')]
    assert 'best record so far, 6-0' in page['summary'][0]['text']
    assert all(g['replay'] for games in page['best_games'].values() for g in games)     # the files come later


def test_level_teams_are_named_in_the_order_of_the_latest_official_table(root):
    level = [(a, b, 80, 70) for a in ('AAA', 'BBB') for b in ('CCC', 'DDD', 'EEE')] * 2
    write(root, 2020, after(2020, level, 1, 'RS') + after(2020, [('CCC', 'DDD', 75, 70), ('CCC', 'EEE', 75, 70)] * 2, 13, 'RS'))
    for order in (['BBB', 'AAA'], ['AAA', 'BBB']):
        put(root / 'standings_2020.json', {'rounds': {
            '9': [{'code': t, 'position': i, 'wins': 1, 'losses': 0} for i, t in enumerate(order[::-1], 1)],
            '10': [{'code': t, 'position': i, 'wins': 6, 'losses': 0} for i, t in enumerate(order, 1)]}})
        assert bs.main([]) == 0
        assert read(root, 2020)['summary'][0]['text'].startswith('{t:%s} and {t:%s} share the best record' % tuple(order))


def test_between_the_semifinals_and_the_final(root):
    write(root, 2020, regular(2020) + after(2020, SEMIS))
    put(root / 'docs' / 'data' / 'series' / '2020.json',
        {'season': 2020, 'series': {k: FINAL_FOUR[k] for k in ('sf1', 'sf2')}})
    assert bs.main([]) == 0
    page = read(root, 2020)
    assert (page['status'], page['champion'], page['final']) == ('playing', None, None)
    assert [(e['id'], e['winner']) for e in page['series']] == [('sf1', 'AAA'), ('sf2', 'BBB')]
    assert not any('title' in f['text'] or f['kind'] == 'title' for f in page['summary'])
    assert {r['code']: r['finish'] for r in page['ratings']} == {'AAA': 'playing', 'BBB': 'playing', 'CCC': 'ff', 'DDD': 'ff'}


def test_the_current_season_with_a_champion_is_done(root):
    write(root, 2020, regular(2020) + after(2020, SEMIS + LAST))
    assert bs.main([]) == 0
    page = read(root, 2020)
    assert (page['status'], page['champion']) == ('done', 'AAA') and read(root, 'index')['seasons'][0]['status'] == 'done'
    assert page['standings']['RS'][0]['rows'][0]['w'] == 6      # from the season's own file


def test_before_the_first_game_there_is_no_page(root):
    (root / 'data_cache' / 'player_games_2020.csv').unlink()
    put(out(root) / '2020.json', {})
    assert bs.main([]) == 0
    index = read(root, 'index')
    assert (index['season'], index['current']) == (2018, None) and [r['season'] for r in index['seasons']] == [2018, 2017, 2016]
    assert '2020.json' not in files(root) and read(root, 2018)['next'] is None


@pytest.mark.parametrize('broken', ['player_games', 'coaches'])
def test_completed_season_without_data_is_an_error(root, capsys, broken):
    (root / 'data_cache' / f"{broken}_2018.{'csv' if broken == 'player_games' else 'json'}").unlink()
    assert bs.main([]) == 1 and not out(root).exists()
    assert '2018' in capsys.readouterr().err


@pytest.mark.parametrize('played', [regular(2018), regular(2018) + after(2018, SEMIS)], ids=['regular season', 'semifinals'])
def test_completed_season_without_a_final_is_an_error(root, capsys, played):
    write(root, 2018, played)
    assert bs.main([]) == 1 and not out(root).exists()
    err = capsys.readouterr().err
    assert '2018' in err and 'final' in err


def test_the_stopped_season_needs_no_final(root, monkeypatch):
    monkeypatch.setattr(clubs, 'STOPPED', 2018)
    write(root, 2018, regular(2018))
    (root / 'docs' / 'data' / 'series' / '2018.json').unlink()
    assert bs.main([]) == 0
    page = read(root, 2018)
    assert (page['status'], page['champion'], page['series'], page['notes']) == ('stopped', None, [], [{'key': 'stopped'}])
    assert {r['finish'] for r in page['ratings']} == {'stopped'} and page['leaders']['pts'] and page['standings']['RS']


def test_annulled_results_and_a_penalty(root, monkeypatch):
    monkeypatch.setattr(clubs, 'VOID', {2018: {'DDD'}})
    monkeypatch.setattr(clubs, 'PENALTIES', {(2018, 'BBB'): 2})
    write(root, 2018, regular(2018) + after(2018, [('AAA', 'CCC', 90, 80), ('BBB', 'EEE', 85, 70), ('AAA', 'BBB', 90, 85)]))
    assert bs.main([]) == 0
    page = read(root, 2018)
    assert page['notes'] == [{'key': 'annulled', 'teams': ['DDD']}, {'key': 'penalty', 'team': 'BBB', 'wins': 2}]
    assert page['standings']['expelled'] == [{'code': 'DDD', 'w': 0, 'l': 6}]
    assert 'DDD' not in [r['code'] for r in page['ratings'] + page['standings']['RS'][0]['rows']]
    assert page['format']['teams'] == 4 and read(root, 'index')['seasons'][1]['games'] == 9
    assert page['min_gp'] == 4      # AAA played 8 with the annulled ones


@pytest.mark.parametrize('games', [None, 0, 9])
def test_too_few_games_of_the_current_season_keep_the_old_files(root, capsys, games):
    schedule(root, 12)
    assert bs.main([]) == 0
    before = files(root)
    path = root / 'data_cache' / 'player_games_2020.csv'
    path.unlink() if games is None else write(root, 2020, [r for r in regular(2020) if r['gamecode'] <= games])
    capsys.readouterr()
    assert bs.main([]) == 0 and files(root) == before
    assert f'WARNING 2020: box scores of {games or 0} games, but 12 played in the schedule' in capsys.readouterr().out


def test_a_few_games_behind_the_schedule_still_builds(root):
    schedule(root, 12)
    write(root, 2020, [r for r in regular(2020) if r['gamecode'] <= 10])        # 83%
    assert bs.main([]) == 0 and read(root, 'index')['seasons'][0]['games'] == 10


@pytest.mark.parametrize('season, code', [(2020, 0), (2018, 1)])
@pytest.mark.parametrize('change', [lambda t: t.replace(',RS,', ',XX,'), lambda t: '',
                                    lambda t: re.sub(r',True,90,80,', ',True,,80,', t)],
                         ids=['phase', 'unreadable', 'score'])
def test_only_a_completed_season_may_fail_the_refresh(root, capsys, season, code, change):
    assert bs.main([]) == 0
    before = files(root)
    path = root / 'data_cache' / f'player_games_{season}.csv'
    path.write_text(change(path.read_text()))
    assert bs.main([]) == code and files(root) == before
    err = capsys.readouterr().err
    assert str(season) in err and 'nothing written' in err


def test_current_season_without_coach_codes_still_builds(root):
    (root / 'data_cache' / 'coaches_2020.json').unlink()
    assert bs.main([]) == 0 and read(root, 2020)['ratings']


@pytest.mark.parametrize('text', [None, '{', '{"cols": [], "games": []}', '{"cols": [], "games": {}}'])
def test_a_season_without_readable_totals_has_no_three_point_share(root, capsys, text):
    path = root / 'data_cache' / 'team_totals_2017.json'
    path.unlink() if text is None else path.write_text(text, encoding='utf-8')
    assert bs.main([]) == 0
    out_text = capsys.readouterr().out
    assert 'WARNING 2017: no three-point share' in out_text and 'team_totals_2017.json' in out_text
    assert ('team_totals_2017.json is missing or has no games' if text is None or text.endswith('{}}') else 'is not readable') in out_text
    assert 'leaves out' not in out_text
    assert read(root, 2017)['trend']['fg3_rate'] == {'v': None, 'prev': 33.33333, 'diff': None}
    assert read(root, 2018)['trend']['fg3_rate'] == {'v': 33.33333, 'prev': None, 'diff': None}


def test_games_left_out_of_the_three_point_share_are_counted_in_a_warning(root, capsys):
    totals(root, 2017, regular(2017) + after(2017, SEMIS + LAST), leave_out=(1, 2, 13))   # 13 is a Final Four game
    path = root / 'data_cache' / 'team_totals_2017.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    del data['games']['3']['AAA']       # one team of a game is enough to leave it out
    path.write_text(json.dumps(data), encoding='utf-8')
    assert bs.main([]) == 0
    out_text = capsys.readouterr().out
    assert 'WARNING 2017: the three-point share leaves out 3 game(s) without team totals' in out_text
    assert out_text.count('leaves out') == 1
    assert read(root, 2017)['trend']['fg3_rate']['v'] == 33.33333


@pytest.mark.parametrize('content', [None, '', '[]', '{"rounds": {"1": [{"team": 1}]}}'])
def test_missing_or_broken_side_files_leave_gaps(root, capsys, content):
    data = root / 'docs' / 'data'
    paths = [root / 'data_cache' / 'final_standings.json', root / 'standings_2020.json', data / 'current' / 'pace.json',
             data / 'impact' / '2018.json']
    for p in paths:
        p.unlink() if content is None else p.write_text(content)
    assert bs.main([]) == 0
    text = capsys.readouterr().out
    assert all(p.name in text for p in paths) and 'WARNING 2018: no official table' in text
    for s in (2018, 2020):
        page = read(root, s)
        assert page['standings'] == {'RS': [], 'TS': [], 'expelled': []} and page['format']['teams'] is None
        assert page['trend']['pace'] == {'v': None, 'prev': None, 'diff': None}
        assert page['trend']['pts']['v'] == 81.25       # from the box scores without pace.json
        assert page['trend']['fg3_rate']['v'] is not None and page['leaders']['pts'] and page['ratings']
    assert read(root, 2018)['leaders']['impact'] == [] and read(root, 2017)['leaders']['impact']


def test_an_impact_row_without_a_number_is_left_out_with_a_warning(root, capsys):
    put(root / 'docs' / 'data' / 'impact' / '2018.json', {'rows': [
        {'code': 'AAA0', 'rapm': None, 'wins': 1.0, 'q': True}, {'code': 'BBB0', 'rapm': 4.5, 'wins': 1.25, 'q': True}]})
    assert bs.main([]) == 0
    assert [r['code'] for r in read(root, 2018)['leaders']['impact']] == ['BBB0']
    text = capsys.readouterr().out
    assert 'WARNING' in text and '2018.json' in text and 'AAA0' in text
    assert build_clubs.main([]) == 0


@pytest.mark.parametrize('position', [None, '2'])
def test_a_table_with_a_position_that_is_no_number_is_left_out_with_a_warning(root, capsys, position):
    def rows(key, wins, losses):
        return [{'code': t, key: position if t == 'BBB' else i, wins: 4 - i, losses: i - 1} for i, t in enumerate(POINTS, 1)]
    final = json.loads((root / 'data_cache' / 'final_standings.json').read_text())
    for r in final['2018']['RS']:
        r['pos'] = position if r['code'] == 'BBB' else r['pos']
    put(root / 'data_cache' / 'final_standings.json', final)
    put(root / 'standings_2020.json', {'rounds': {'12': rows('position', 'wins', 'losses')}})
    assert bs.main([]) == 0
    text = capsys.readouterr().out
    assert 'final_standings.json' in text and 'standings_2020.json' in text and 'WARNING 2018: no official table' in text
    assert read(root, 2018)['standings']['RS'] == read(root, 2020)['standings']['RS'] == []
    assert read(root, 2017)['standings']['RS'] and read(root, 2018)['ratings']
    assert build_clubs.main([]) == 0


@pytest.mark.parametrize('games', [[], None])
def test_a_one_game_series_without_its_game_is_left_out_with_a_warning(root, capsys, games):
    entries = {**FINAL_FOUR, 'third': {**FINAL_FOUR['third'], 'games': games}}
    put(root / 'docs' / 'data' / 'series' / '2018.json', {'season': 2018, 'series': entries})
    assert bs.main([]) == 0
    assert [e['id'] for e in read(root, 2018)['series']] == ['sf1', 'sf2', 'final']
    text = capsys.readouterr().out
    assert 'WARNING' in text and '2018.json' in text and 'third' in text
    assert build_clubs.main([]) == 0


def test_a_missing_series_file_is_a_warning(root, capsys):
    (root / 'docs' / 'data' / 'series' / '2018.json').unlink()
    assert bs.main([]) == 0
    page = read(root, 2018)
    assert page['series'] == [] and page['champion'] == 'AAA' and 'WARNING 2018: no playoff series' in capsys.readouterr().out


# ── the committed files ──

def load(*path):
    with open(os.path.join(DATA, *path), encoding='utf-8') as f:
        return json.load(f)


@pytest.fixture(scope='module')
def built():
    """(index, {season: page}) as the site serves them."""
    index = load('season_pages', 'index.json')
    return index, {r['season']: load('season_pages', f"{r['season']}.json") for r in index['seasons']}


def test_every_listed_season_has_a_file(built):
    index, pages = built
    order = [r['season'] for r in index['seasons']]
    second = [f"{index['suproleague']['season']}s.json"] if 'suproleague' in index else []
    assert sorted(os.listdir(os.path.join(DATA, 'season_pages'))) == sorted([f'{s}.json' for s in order] + second + ['index.json'])
    assert order == sorted(order, reverse=True) and index['season'] == order[0] and index['current'] in (None, order[0])
    for r in index['seasons']:
        page = pages[r['season']]
        assert list(page) == KEYS and [page[k] for k in ('season', 'status', 'champion')] == [r[k] for k in ('season', 'status', 'champion')]
    assert [pages[s]['prev'] for s in order] == order[1:] + [None] and [pages[s]['next'] for s in order] == [None] + order[:-1]


def test_files_are_small_and_complete(built):
    for s in built[1]:
        path = os.path.join(DATA, 'season_pages', f'{s}.json')
        text = open(path, encoding='utf-8').read()
        assert os.path.getsize(path) < 40_000 and 'NaN' not in text and 'Infinity' not in text, s


def test_every_team_season_is_that_of_the_club_pages(built):
    club_index = load('clubs', 'index.json')
    club = {(c['c'], r['season']): r for c in club_index['clubs'] for r in load('clubs', f"{c['c']}.json")['seasons']
            if r['season'] in COMPLETED_SEASONS}
    keys = ('w', 'l', 'rating', 'rank', 'finish')
    mine = {(r['code'], s): tuple(r[k] for k in keys) for s, p in built[1].items() for r in p['ratings']}
    mine.update({(r['code'], s): (r['w'], r['l'], None, None, 'expelled') for s, p in built[1].items()
                 for r in p['standings']['expelled']})
    assert {k: v for k, v in mine.items() if k[1] in COMPLETED_SEASONS} == {k: tuple(r[x] for x in keys) for k, r in club.items()}


def test_trends_are_those_of_the_pace_page(built):
    league = {r['season']: r for r in load('current', 'pace.json')['league']}
    for s, page in built[1].items():
        if s in COMPLETED_SEASONS:
            assert (page['trend']['pace']['v'], page['trend']['pts']['v']) == (league[s]['pace'], league[s]['pts_per_game']), s


def test_series_are_those_of_the_series_page(built):
    for s, page in built[1].items():
        if s not in COMPLETED_SEASONS:
            continue
        lines = [e for e in page['series'] if e['id']]
        if s == clubs.STOPPED:
            assert page['series'] == [] and page['final'] is None
            continue
        source = load('series', f'{s}.json')['series']
        assert {(e['round'], e['home'], e['away'], e['winner']) for e in lines} == {
            (e['round'], e['high_seed']['team'], e['low_seed']['team'], e['winner']) for e in source.values()}, s
        assert len({e['id'] for e in lines}) == len(lines) and all(e['id'].startswith(e['round']) for e in lines), s
        assert bool([e for e in page['series'] if e['round'] == 'pi']) == page['format']['playin'], s
        last = page['series'][-1]
        assert (last['id'], last['winner'], last['gamecode']) == ('final', page['champion'], page['final']['gamecode'])
        assert sorted(last['score'], reverse=True) == page['final']['score']


def test_replay_links_have_a_file(built):
    for s, page in built[1].items():
        if s in COMPLETED_SEASONS:
            games = [g for found in page['best_games'].values() for g in found] + page['series'] + [page['final'] or {}]
            for g in games:
                if g.get('replay'):
                    assert os.path.exists(os.path.join(DATA, str(s), f"{g['gamecode']}.json")), (s, g['gamecode'])


def test_players_of_the_summary_are_among_the_scoring_leaders(built):
    for page in built[1].values():
        told = set(re.findall(r'\{p:(\w+)\}', ' '.join(f['text'] for f in page['summary'])))
        assert told <= {p['code'] for p in page['leaders']['pts']}
