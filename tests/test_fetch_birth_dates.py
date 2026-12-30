import json
import os

import pytest

import fetch_birth_dates as fb
import fetch_coaches as fc
from tests.test_fetch_coaches import Resp, Session

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD = {'AAA': {'name': 'OLD, ONE', 'birthDate': '1990-01-02T00:00:00'}}


def person(code, born, name='NEW, ONE'):
    return {'person': {'code': code, 'name': name, 'birthDate': born}}


def people(*rows):
    return Session({'data': list(rows)})


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(fc.time, 'sleep', lambda s: None)


@pytest.fixture
def path(tmp_path, monkeypatch):
    monkeypatch.setattr(fb, 'FIXED', {}, raising=False)     # the made-up files count their own people only
    p = tmp_path / 'birth_dates.json'
    p.write_text(json.dumps(OLD), encoding='utf-8')
    return p


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def test_new_codes_are_appended_in_order_of_code(path):
    s = people(person('ZZZ', '2001-05-06T00:00:00', 'LAST,  X'), person('BBB', '2000-03-04T00:00:00'))
    assert fb.fetch([2019], str(path), session=s) == 2
    d = read(path)
    assert list(d) == ['AAA', 'BBB', 'ZZZ']
    assert d['ZZZ'] == {'name': 'LAST, X', 'birthDate': '2001-05-06T00:00:00'}
    url, params = s.calls[0]
    assert url.endswith('/seasons/E2019/people') and params == {'personType': 'J', 'limit': 1000}


def test_another_date_corrects_the_stored_one(path):
    assert fb.fetch([2019], str(path), session=people(person('AAA', '1991-01-02T00:00:00'))) == 1
    assert read(path)['AAA'] == {'name': 'OLD, ONE', 'birthDate': '1991-01-02T00:00:00'}


@pytest.mark.parametrize('born', [None, '', 'unknown'])
def test_a_person_without_a_birth_date_changes_nothing(path, born):
    before = path.read_bytes()
    s = people(person('AAA', born), person('BBB', born), {'person': {}})
    assert fb.fetch([2019], str(path), session=s) == 0 and path.read_bytes() == before


def test_running_twice_does_not_rewrite_the_file(path):
    s = people(person('BBB', '2000-03-04T00:00:00'))
    assert fb.fetch([2019], str(path), session=s) == 1
    written = path.stat().st_mtime_ns, path.read_bytes()
    assert fb.fetch([2019, 2020], str(path), session=s) == 0
    assert (path.stat().st_mtime_ns, path.read_bytes()) == written


def test_a_failed_request_keeps_the_file_and_warns(path, capsys):
    before = path.read_bytes()
    good = Resp({'data': [person('BBB', '2000-03-04T00:00:00')]})
    s = Session(None, [good] + [Resp(None, 500)] * fc.TRIES)
    assert fb.fetch([2019, 2020], str(path), session=s) == 0 and path.read_bytes() == before
    assert 'WARNING' in capsys.readouterr().out


def test_main_returns_0_when_the_request_fails_or_is_limited(path, capsys):
    before = path.read_bytes()
    for resp in (Resp(None, 500), Resp(None, 429, {'Retry-After': '600'})):
        assert fb.main([], str(path), session=Session(None, [resp] * fc.TRIES)) == 0
        assert path.read_bytes() == before and 'WARNING' in capsys.readouterr().out


def test_main_takes_the_current_season_or_all(path, monkeypatch):
    monkeypatch.setattr(fb, 'CURRENT_SEASON', 2020)
    monkeypatch.setattr(fb, 'ALL_SEASONS', [2019, 2020])
    for args, seasons in (([], ['E2020']), (['--all'], ['E2019', 'E2020'])):
        s = people()
        assert fb.main(args, str(path), session=s) == 0
        assert [u.split('/')[-2] for u, _ in s.calls] == seasons


def kept(path, before):
    return path.read_bytes() == before and not [f for f in os.listdir(path.parent) if f.endswith('.tmp')]


@pytest.mark.parametrize('content', ['[]', '"x"', '{"BBB": "x"}', '{"AAA": null, "BBB": 1}'])
def test_a_file_of_the_wrong_shape_is_kept_and_warns(tmp_path, capsys, content):
    p = tmp_path / 'birth_dates.json'
    p.write_text(content, encoding='utf-8')
    before = p.read_bytes()
    s = people(person('AAA', '2000-03-04T00:00:00'), person('BBB', '2000-03-04T00:00:00'))
    assert fb.main([], str(p), session=s) == 0 and kept(p, before)
    assert 'WARNING' in capsys.readouterr().out


@pytest.mark.parametrize('answer', ['text', 5, [1], {'data': 5}, {'data': ['x']}, {'data': [{'person': ['x']}]},
                                    {'data': [{'person': {'code': 'BBB', 'birthDate': '2000-01-01', 'name': 5}}]},
                                    {'data': [{'person': {'code': ['B'], 'birthDate': '2000-01-01'}}]}])
def test_an_answer_of_the_wrong_shape_keeps_the_file_and_warns(path, capsys, answer):
    before = path.read_bytes()
    assert fb.main([], str(path), session=Session(answer)) == 0 and kept(path, before)
    assert 'WARNING' in capsys.readouterr().out


def test_a_failed_write_leaves_the_file_and_no_tmp(path, monkeypatch, capsys):
    before = path.read_bytes()

    def fail(*a):
        raise PermissionError('locked')
    monkeypatch.setattr(fb.os, 'replace', fail)
    assert fb.fetch([2019], str(path), session=people(person('BBB', '2000-03-04T00:00:00'))) == 0
    assert kept(path, before) and 'WARNING' in capsys.readouterr().out


def test_load_skips_blank_and_unreadable_dates(path):
    path.write_text(json.dumps({**OLD, 'BBB': {'name': 'B', 'birthDate': ''}, 'CCC': {'name': 'C', 'birthDate': None},
                                'DDD': {'name': 'D'}, 'EEE': {'name': 'E', 'birthDate': 'soon'}}))
    assert fb.load(str(path)) == {'AAA': '1990-01-02'}


def test_load_of_a_missing_or_broken_file_is_empty_and_warns(tmp_path, capsys):
    assert fb.load(str(tmp_path / 'none.json')) == {}
    (tmp_path / 'bad.json').write_text('{')
    assert fb.load(str(tmp_path / 'bad.json')) == {}
    assert capsys.readouterr().out.count('WARNING') == 2


def test_an_unreadable_file_is_not_overwritten(tmp_path, capsys):
    p = tmp_path / 'birth_dates.json'
    p.write_text('{')
    assert fb.main([], str(p), session=people(person('BBB', '2000-03-04T00:00:00'))) == 0
    assert p.read_text() == '{' and 'WARNING' in capsys.readouterr().out


@pytest.mark.parametrize('born', ['1900-01-01', '1968-10-01', '2005-10-02', '2030-01-01'])
def test_a_date_giving_an_impossible_age_is_not_stored_and_replaces_nothing(path, born):
    before = path.read_bytes()
    s = people(person('AAA', born + 'T00:00:00'), person('BBB', born + 'T00:00:00'))
    assert fb.fetch([2019], str(path), session=s) == 0 and path.read_bytes() == before


@pytest.mark.parametrize('born', ['1968-10-02', '2005-10-01'])        # 50 and 14 on 1 October 2019
def test_the_ages_at_the_ends_are_stored(path, born):
    assert fb.fetch([2019], str(path), session=people(person('BBB', born + 'T00:00:00'))) == 1
    assert read(path)['BBB']['birthDate'] == born + 'T00:00:00'


# ── corrections ──

def test_a_corrected_date_survives_a_fetch(monkeypatch):
    monkeypatch.setattr(fb, 'FIXED', {'AWO': fb.FIXED['AWO']})
    data = {'AWO': {'name': 'PACHULIA, ZAZA', 'birthDate': '1984-02-10T00:00:00'}}
    assert fb._merge(data, {'AWO': ('PACHULIA, ZAZA', '1984-10-02')}) == 0
    assert data['AWO']['birthDate'][:10] == '1984-02-10'


@pytest.mark.parametrize('add_only', [False, True])
def test_the_corrections_are_put_in_even_when_nobody_was_fetched(add_only):
    data = {'AWO': {'name': 'PACHULIA, ZAZA', 'birthDate': '1984-10-02T00:00:00'}}
    assert fb._merge(data, {}, add_only) == len(fb.FIXED)
    assert {c: data[c]['birthDate'][:10] for c in ('AWO', '000936')} == {'AWO': '1984-02-10', '000936': '1992-05-20'}


def test_the_corrections():
    assert len(fb.FIXED) == 27
    for code, (name, day, league) in fb.FIXED.items():
        assert day != league and fb._day(day) == day and (league is None) == (code == '000936'), code
    born = fb.load(os.path.join(ROOT, 'data_cache', 'birth_dates.json'))
    assert all(born[code] == day for code, (_, day, _) in fb.FIXED.items())


# ── birth countries and nationalities ──

def born_in(code, birth=None, nat=None, born='2000-03-04T00:00:00', name='NEW, ONE'):
    """One person with the league's two countries; None = not given."""
    p = person(code, born, name)
    for key, value in (('birthCountry', birth), ('country', nat)):
        p['person'][key] = None if value is None else {'code': value, 'name': 'x'}
    return p


@pytest.fixture
def origins(path):
    return path.parent / 'origins.json'          # beside the birth dates, unless another path is given


def test_countries_of_everyone_with_a_code_from_the_same_request(path, origins):
    s = people(born_in('ZZZ', 'UK ', 'ENG', born=None, name='LAST,  X'), born_in('BBB'), {'person': {}})
    fb.fetch([2019], str(path), session=s)
    assert len(s.calls) == 1
    assert list(read(origins)) == ['BBB', 'ZZZ']
    assert read(origins)['ZZZ'] == {'name': 'LAST, X', 'birth': 'UK ', 'nat': 'ENG'}     # raw, as the league has them
    assert read(origins)['BBB'] == {'name': 'NEW, ONE', 'birth': '', 'nat': ''}


def test_the_origins_path_is_an_argument(path, tmp_path):
    other = tmp_path / 'other.json'
    fb.main([], str(path), session=people(born_in('BBB', 'LTU', 'LTU')), origins_path=str(other))
    assert list(read(other)) == ['BBB'] and not (tmp_path / 'origins.json').exists()
    assert fb.ORIGINS_PATH == os.path.join('data_cache', 'origins.json')


def test_a_changed_country_is_corrected_and_a_blank_one_keeps_the_known(path, origins):
    fb.fetch([2019], str(path), session=people(born_in('BBB', 'LTU', 'LTU'), born_in('CCC', 'ESP', 'ESP')))
    later = people(born_in('BBB', 'LAT', '', name=''), born_in('CCC', ' ', None))
    fb.fetch([2020], str(path), session=later)
    assert read(origins) == {'BBB': {'name': 'NEW, ONE', 'birth': 'LAT', 'nat': 'LTU'},
                             'CCC': {'name': 'NEW, ONE', 'birth': 'ESP', 'nat': 'ESP'}}


def test_a_blank_in_a_later_season_of_the_same_run_keeps_the_known(path, origins):
    s = Session(None, [Resp({'data': [born_in('BBB', 'LTU', 'LTU')]}), Resp({'data': [born_in('BBB', '', 'LAT')]})])
    fb.fetch([2019, 2020], str(path), session=s)
    assert read(origins)['BBB'] == {'name': 'NEW, ONE', 'birth': 'LTU', 'nat': 'LAT'}


def test_a_person_the_answer_does_not_list_stays(path, origins):
    fb.fetch([2019], str(path), session=people(born_in('BBB', 'LTU', 'LTU')))
    fb.fetch([2020], str(path), session=people(born_in('CCC', 'ESP', 'ESP')))
    assert list(read(origins)) == ['BBB', 'CCC']


def test_a_second_run_does_not_rewrite_the_countries(path, origins):
    s = people(born_in('BBB', 'LTU', 'LTU'))
    fb.fetch([2019], str(path), session=s)
    written = origins.stat().st_mtime_ns, origins.read_bytes()
    fb.fetch([2019, 2020], str(path), session=s)
    assert (origins.stat().st_mtime_ns, origins.read_bytes()) == written


def test_a_failed_request_leaves_both_files(path, origins):
    origins.write_text('{}', encoding='utf-8')
    before = path.read_bytes(), origins.read_bytes()
    s = Session(None, [Resp({'data': [born_in('BBB', 'LTU')]})] + [Resp(None, 500)] * fc.TRIES)
    fb.fetch([2019, 2020], str(path), session=s)
    assert (path.read_bytes(), origins.read_bytes()) == before


@pytest.mark.parametrize('content', ['{', '[]', '{"BBB": 1}'])
def test_trouble_with_the_countries_file_does_not_stop_the_birth_dates(path, origins, capsys, content):
    origins.write_text(content, encoding='utf-8')
    assert fb.fetch([2019], str(path), session=people(born_in('BBB', 'LTU'))) == 1
    assert origins.read_text(encoding='utf-8') == content and 'BBB' in read(path)
    assert 'origins.json kept as it is' in capsys.readouterr().out


def test_trouble_with_the_birth_dates_does_not_stop_the_countries(path, origins, capsys):
    path.write_text('{', encoding='utf-8')
    assert fb.fetch([2019], str(path), session=people(born_in('BBB', 'LTU'))) == 0
    assert path.read_text(encoding='utf-8') == '{' and read(origins)['BBB']['birth'] == 'LTU'
    assert 'birth_dates.json kept as it is' in capsys.readouterr().out


def test_add_only_keeps_every_person_the_files_have(path):
    origins = path.parent / 'origins.json'
    origins.write_text(json.dumps({'AAA': {'name': 'OLD, ONE', 'birth': 'USA', 'nat': ''}}), encoding='utf-8')
    other = {'person': {'code': 'AAA', 'name': 'OTHER, NAME', 'birthDate': '1970-01-01T00:00:00',
                        'birthCountry': {'code': 'GRE'}, 'country': {'code': 'GRE'}}}
    s = people(other, person('BBB', '1980-03-04T00:00:00'))
    assert fb.fetch([2001], str(path), session=s, add_only=True) == 1
    assert read(path)['AAA'] == OLD['AAA'] and read(path)['BBB']['birthDate'] == '1980-03-04T00:00:00'
    assert read(origins)['AAA'] == {'name': 'OLD, ONE', 'birth': 'USA', 'nat': ''} and 'BBB' in read(origins)


def test_early_seasons_add_only_without_a_wait_limit_a_second_apart(path, monkeypatch):
    slept = []
    monkeypatch.setattr(fc.time, 'sleep', slept.append)
    s = Session({'data': [person('AAA', '1970-01-01T00:00:00')]}, [Resp(None, 429, {'Retry-After': '600'})])
    assert fb.main(['--early'], str(path), session=s) == 0
    assert [url.split('/')[-2] for url, _ in s.calls[1:]] == [f'E{y}' for y in range(2000, 2007)]
    assert read(path) == OLD and slept == [601] + [1.0] * 7
