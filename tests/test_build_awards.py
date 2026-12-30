import json
import os

import pytest

import awards_history
import build_awards as ba
import fetch_birth_dates
import season_config
from tests.test_build_clubs import coach_file, game, put, round_robin, write

DATA = os.path.join(os.path.dirname(__file__), '..', 'docs', 'data')


def winner(code, club='AAA', name='Some Name', confirmed=True):
    return (name, code, club, 'https://example.org', confirmed)


def season_winners(mvp='AAA0'):
    """AAA0 is in every player list; X1 coaches the home side of every game (round robin: every club)."""
    return {'mvp': [winner(mvp)], 'f4mvp': [winner('AAA1')], 'first': [winner('AAA0'), winner('BBB0', 'BBB')],
            'defender': [winner('AAA1')], 'rising': [winner('AAA1')], 'scorer': [winner('AAA0', confirmed=False)],
            'coach': [winner('X1')]}


def final_four(season):
    """AAA wins the title against CCC."""
    return [r for gc, (a, b) in enumerate((('AAA', 'BBB'), ('CCC', 'BBB'), ('AAA', 'CCC')), 7)
            for r in game(season, gc, a, b, 80, 75, phase='FF')]


def impact(root, season):
    put(root / 'docs' / 'data' / 'impact' / f'{season}.json',
        {'rows': [{'code': c, 'rapm': r, 'drapm': r / 2, 'q': True, 'gp': 7}
                  for c, r in (('AAA0', 4.0), ('AAA1', 1.0), ('BBB0', 6.0))]})


@pytest.fixture
def winners(monkeypatch):
    w = {2004: {'mvp': [winner(None, 'Old Club', 'Nobody Known')]}, 2018: season_winners(), 2020: season_winners()}
    monkeypatch.setattr(awards_history, 'WINNERS', w)
    return w


@pytest.fixture
def root(tmp_path, monkeypatch, winners):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ba, 'BOX_SEASONS', [2016, 2018, 2020])
    monkeypatch.setattr(ba, 'CURRENT_SEASON', 2020)
    (tmp_path / 'data_cache').mkdir()
    (tmp_path / 'docs' / 'data').mkdir(parents=True)
    for s in (2016, 2018):
        write(tmp_path, s, round_robin(s) + final_four(s))
        coach_file(tmp_path, s, 9)
        impact(tmp_path, s)
    write(tmp_path, 2020, round_robin(2020))
    coach_file(tmp_path, 2020)
    impact(tmp_path, 2020)
    put(tmp_path / 'data_cache' / 'birth_dates.json', {'AAA1': {'name': 'x', 'birthDate': '2000-01-01'}})
    return tmp_path


def out(root):
    return root / 'docs' / 'data' / 'awards'


def read(root, name):
    return json.loads((out(root) / name).read_text(encoding='utf-8'))


def stamps(root):
    return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in out(root).iterdir()}


def test_the_index(root):
    assert ba.main([]) == 0
    d = read(root, 'index.json')
    assert list(d) == ['first', 'numbers_from', 'not_awarded', 'rs_trophy', 'rows', 'titles', 'names', 'early']
    assert (d['first'], d['numbers_from'], d['not_awarded']) == (2004, 2016, [2019])
    assert d['rs_trophy'] == ba.awards.RS_TROPHY
    assert d['rows'][0] == {'s': 2020, 'a': 'mvp', 'n': 'AAA, P0', 'c': 'AAA0', 't': 'AAA'}
    assert [r['a'] for r in d['rows'] if r['s'] == 2018] == [
        'mvp', 'f4mvp', 'first', 'first', 'defender', 'rising', 'scorer', 'coach']
    assert d['rows'][-1] == {'s': 2004, 'a': 'mvp', 'n': 'Nobody Known', 'c': None, 't': 'Old Club'}
    assert [r['a'] for r in d['rows'] if r.get('one')] == ['scorer', 'scorer']
    assert d['rows'][7]['n'] == 'John Smith'                                            # the coach pages' form
    assert d['titles'] == {'AAA0': [[2016, 'AAA'], [2018, 'AAA']], 'AAA1': [[2016, 'AAA'], [2018, 'AAA']]}
    assert d['names'] == {'AAA0': 'AAA, P0', 'AAA1': 'AAA, P1'}


def test_the_details(root):
    assert ba.main([]) == 0
    d = read(root, 'details.json')
    assert list(d) == ['2018', '2020']                      # no numbers for 2004, no winners for 2016
    s = d['2018']
    assert set(s['lists']) == {'pir', 'young', 'pts', 'f4', 'impact', 'def', 'clubs'}
    assert [r['c'] for r in s['lists']['impact']['top']] == ['BBB0', 'AAA0', 'AAA1']
    assert s['lists']['pir']['n'] == 6 and s['lists']['young']['n'] == 1
    win = s['win']
    assert list(win) == ['mvp', 'f4mvp', 'first', 'defender', 'rising', 'scorer', 'coach']
    assert set(win['mvp'][0]) == {'gp', 'pir', 'impact'} and win['mvp'][0]['gp'] == 4
    assert win['mvp'][0]['impact'] == [4.0, 2] and win['first'][1]['impact'] == [6.0, 1]
    assert set(win['defender'][0]) == {'gp', 'def'} and win['defender'][0]['def'] == [0.5, 3]
    assert set(win['rising'][0]) == {'gp', 'young'} and win['rising'][0]['young'][1] == 1
    assert set(win['scorer'][0]) == {'gp', 'pts'} and win['scorer'][0]['pts'][1] == 1
    assert set(win['f4mvp'][0]) == {'gp', 'f4', 'pts'} and win['f4mvp'][0]['gp'] == 2
    coach = win['coach'][0]
    assert list(coach) == ['w', 'l', 'finish', 'rating', 'place', 'of']
    assert (coach['w'], coach['l'], coach['finish'], coach['place'], coach['of']) == (6, 0, 'title', 1, 3)
    assert s['lists']['clubs']['top'][0] == {'t': 'AAA', 'w': 6, 'l': 0, 'v': coach['rating']}
    assert d['2020']['win']['f4mvp'] == [{'gp': 0}]         # no Final Four yet: no value, no place


def test_a_season_without_winners_gives_neither_rows_nor_details(root, winners):
    del winners[2020]
    assert ba.main([]) == 0
    assert 2020 not in {r['s'] for r in read(root, 'index.json')['rows']}
    assert list(read(root, 'details.json')) == ['2018']


def test_a_second_run_leaves_the_files_alone(root, capsys):
    assert ba.main([]) == 0
    before = stamps(root)
    capsys.readouterr()
    assert ba.main([]) == 0 and stamps(root) == before
    assert '0 file(s) changed' in capsys.readouterr().out


@pytest.mark.parametrize('award, code', [('mvp', 'BBB0'), ('coach', 'NOBODY')])
def test_a_wrong_code_writes_nothing(root, winners, capsys, award, code):
    winners[2018][award] = [winner(code)]
    assert ba.main([]) == 1 and not out(root).exists()
    err = capsys.readouterr().err
    assert '2018' in err and 'Some Name' in err and 'nothing written' in err


@pytest.mark.parametrize('trouble', ['wrong code', 'unreadable', 'lost'])
def test_trouble_with_the_current_season_keeps_the_files(root, winners, trouble):
    assert ba.main([]) == 0
    before = stamps(root)
    box = root / 'data_cache' / 'player_games_2020.csv'
    if trouble == 'wrong code':
        winners[2020]['mvp'] = [winner('BBB0')]
    elif trouble == 'unreadable':
        box.write_text('')
    else:
        box.unlink()
        put(root / 'schedule_2020.json', [{'gamecode': i, 'round': 'RS', 'played': True} for i in range(1, 7)])
    assert ba.main([]) == 0 and stamps(root) == before


def test_a_completed_season_without_box_scores_is_an_error(root):
    (root / 'data_cache' / 'player_games_2018.csv').unlink()
    assert ba.main([]) == 1 and not out(root).exists()


def test_a_missing_impact_file_leaves_impact_out(root, capsys):
    (root / 'docs' / 'data' / 'impact' / '2018.json').unlink()
    assert ba.main([]) == 0
    s = read(root, 'details.json')['2018']
    assert not {'impact', 'def'} & set(s['lists'])
    assert 'impact' not in s['win']['mvp'][0] and s['win']['defender'] == [{'gp': 6}]
    assert 'WARNING' in capsys.readouterr().out


def test_an_impact_row_without_a_rating_drops_only_that_player(root, capsys):
    path = root / 'docs' / 'data' / 'impact' / '2018.json'
    d = json.loads(path.read_text(encoding='utf-8'))
    d['rows'][2]['drapm'] = None                                    # BBB0
    put(path, d)
    assert ba.main([]) == 0
    s = read(root, 'details.json')['2018']
    assert [r['c'] for r in s['lists']['impact']['top']] == ['AAA0', 'AAA1']
    assert s['win']['mvp'][0]['impact'] == [4.0, 1]
    assert 'BBB0' in capsys.readouterr().out


def birth_dates(root, born):
    put(root / 'data_cache' / 'birth_dates.json', {c: {'name': 'x', 'birthDate': d} for c, d in born.items()})


def test_early_are_the_honoured_players_who_were_old_enough_before_the_numbers(root, winners):
    # the numbers start in 2016 here: 18 by the summer of 2016 = born before 1 July 1998; no birth date counts too.
    # coaches and the winner without a code are not players
    birth_dates(root, {'AAA0': '1998-06-30', 'AAA1': '1998-07-01', 'X1': '1960-01-01'})
    assert ba.main([]) == 0
    assert read(root, 'index.json')['early'] == ['AAA0', 'BBB0']


def test_a_winner_without_a_birth_date_has_no_young_number(root):
    birth_dates(root, {'AAA0': '1990-01-01'})
    assert ba.main([]) == 0
    s = read(root, 'details.json')['2018']
    assert s['win']['rising'] == [{'gp': 4}]                        # missing, not a null place
    assert 'young' in s['lists']


@pytest.mark.parametrize('content', [None, 'not json'])
def test_without_birth_dates_there_is_no_young_list(root, capsys, content):
    path = root / 'data_cache' / 'birth_dates.json'
    if content is None:
        path.unlink()
    else:
        path.write_text(content)
    assert ba.main([]) == 0
    s = read(root, 'details.json')['2018']
    assert 'young' not in s['lists'] and s['win']['rising'] == [{'gp': 4}]
    assert 'no birth dates' in capsys.readouterr().out
    assert read(root, 'index.json')['early'] == ['AAA0', 'AAA1', 'BBB0']


def test_a_season_with_only_the_top_scorer(root, winners):
    winners[2020] = {'scorer': [winner('AAA0')]}
    assert ba.main([]) == 0
    assert [r['a'] for r in read(root, 'index.json')['rows'] if r['s'] == 2020] == ['scorer']
    assert list(read(root, 'details.json')['2020']['win']) == ['scorer']


# ── the committed files (completed seasons only) ──

def load(*p):
    with open(os.path.join(DATA, *p), encoding='utf-8') as f:
        return json.load(f)


def real(details):
    return {int(s): v for s, v in details.items() if int(s) in season_config.COMPLETED_SEASONS}


@pytest.fixture(scope='module')
def built():
    return load('awards', 'index.json'), real(load('awards', 'details.json'))


def test_the_index_is_small(built):
    assert os.path.getsize(os.path.join(DATA, 'awards', 'index.json')) < 80_000
    index, _ = built
    assert all(c in index['names'] for c in index['titles'])
    assert [r['s'] for r in index['rows']] == sorted((r['s'] for r in index['rows']), reverse=True)


def test_every_top_scorer_led_in_points(built):
    _, details = built
    assert set(details) >= set(range(2007, 2026)) - {2019}
    for s, d in details.items():
        assert d['win']['scorer'][0]['pts'][1] == 1, s


def test_every_rising_star_is_young_enough(built):
    # by age; one without enough games has no place (Bitadze 2018-19)
    index, details = built
    born = fetch_birth_dates.load(os.path.join(DATA, '..', '..', 'data_cache', 'birth_dates.json'))
    stars = [r for r in index['rows'] if r['a'] == 'rising' and r['s'] in details]
    assert len(stars) >= 18                                 # 2007-08 to 2025-26 without 2019-20
    for r in stars:
        assert born[r['c']] > f"{r['s'] - 22}-07-01", r


def test_the_seasons_whose_mvp_led_in_pir(built):
    _, details = built
    led = {s for s, d in details.items() if s <= 2025 and d['win']['mvp'][0]['pir'][1] == 1}
    assert led == {2011, 2015, 2017, 2021, 2022, 2025}


def test_real_titles(built):
    index, _ = built
    code = {n: c for c, n in index['names'].items()}
    won = lambda name: [s for s, *_ in index['titles'][code[name]] if s <= 2025]
    assert won('SPANOULIS, VASSILIS') == [2008, 2011, 2012]
    assert won('SLOUKAS, KOSTAS') == [2011, 2012, 2016, 2023]
    assert won('DONCIC, LUKA') == [2017]
    assert not [c for c, t in index['titles'].items() if 2019 in {s for s, *_ in t}]      # no champion that season


def test_real_early_players(built):
    # Arlauckas was old enough to have played before 1991-92; the whole careers of Navarro, Fotsis, Jasikevicius,
    # Diamantidis and Doncic are in the data
    index, _ = built
    assert 'F105071' in index['early']
    assert not {'ADI', 'BEZ', 'ADG', 'JKO', '005929'} & set(index['early'])
    assert index['early'] == sorted(index['early'])
