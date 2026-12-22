import json

import pytest

import fetch_coaches as fc


class Resp:
    def __init__(self, payload, status=200, headers=None):
        self.payload, self.status_code, self.headers = payload, status, headers or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)

    def json(self):
        return self.payload


class Session:
    """Answers with the queued responses, then with `default`."""

    def __init__(self, default=None, queue=()):
        self.default, self.queue, self.calls = default, list(queue), []

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls.append((url, params))
        return self.queue.pop(0) if self.queue else Resp(self.default)


def stats(ka, ca, kb, cb):
    return {'local': {'coach': {'code': ka, 'name': ca}}, 'road': {'coach': {'code': kb, 'name': cb}}}


GAME = stats('WBC', 'OBRADOVIC,  ZELJKO', 'WAF', 'MESSINA, ETTORE')
ENTRY = {'ka': 'WBC', 'kb': 'WAF', 'ca': 'OBRADOVIC, ZELJKO', 'cb': 'MESSINA, ETTORE'}


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    slept = []
    monkeypatch.setattr(fc.time, 'sleep', slept.append)
    monkeypatch.setattr(fc, 'pbp_gamecodes', lambda s: [1, 2])
    monkeypatch.setattr(fc, 'CURRENT_SEASON', 2020)
    return slept


def read(tmp_path, season):
    return json.loads((tmp_path / f'coaches_{season}.json').read_text(encoding='utf-8'))


def test_parse_game():
    assert fc.parse_game(GAME) == ENTRY
    assert fc.parse_game({'local': {'coach': None}}) == {'ka': '', 'kb': '', 'ca': '', 'cb': ''}


def test_fetch_season_is_incremental(tmp_path):
    s = Session(GAME)
    assert fc.fetch_season(2019, str(tmp_path), session=s) == 2
    assert read(tmp_path, 2019) == {'1': ENTRY, '2': ENTRY}
    assert s.calls[0][0].endswith('/seasons/E2019/games/1/stats')
    assert fc.fetch_season(2019, str(tmp_path), session=s) == 0 and len(s.calls) == 2


def test_entry_without_code_is_refetched(tmp_path):
    old = {'a': 'OLY', 'b': 'PAN', 'ca': 'X, Y', 'cb': 'Z, W'}
    (tmp_path / 'coaches_2019.json').write_text(json.dumps({'1': old, '2': ENTRY}))
    s = Session(GAME)
    assert fc.fetch_season(2019, str(tmp_path), session=s) == 1
    assert len(s.calls) == 1 and read(tmp_path, 2019)['1'] == ENTRY


def test_unknown_coach_refetched_in_the_current_season_only(tmp_path):
    cached = {'1': dict(ENTRY, kb='', cb=''), '2': ENTRY}
    for season in (2019, 2020):
        (tmp_path / f'coaches_{season}.json').write_text(json.dumps(cached))
    past, cur = Session(GAME), Session(GAME)
    assert fc.fetch_season(2019, str(tmp_path), session=past) == 0 and past.calls == []
    assert fc.fetch_season(2020, str(tmp_path), session=cur) == 1 and len(cur.calls) == 1
    assert read(tmp_path, 2020)['1'] == ENTRY


def test_429_waits_for_retry_after(quick):
    s = Session(GAME, [Resp(None, 429, {'Retry-After': '290'})])
    assert fc._get_json(s, 'u') == GAME
    assert quick == [291] and len(s.calls) == 2


def test_failed_game_is_left_for_the_next_run(tmp_path):
    s = Session(GAME, [Resp(None, 500)] * fc.TRIES)
    assert fc.fetch_season(2019, str(tmp_path), session=s) == 1
    assert list(read(tmp_path, 2019)) == ['2']


def test_people_merge(tmp_path):
    (tmp_path / 'coach_people.json').write_text(json.dumps({'OLD': {'name': 'A, B', 'country': '', 'born': ''}}))
    row = {'person': {'code': 'WBC', 'name': 'OBRADOVIC, ZELJKO', 'country': {'name': 'Serbia'},
                      'birthDate': '1960-03-09T00:00:00'}}
    s = Session(None, [Resp({'data': [row, {'person': {}}]}), Resp([row])])
    people = fc.fetch_people([2019, 2020], str(tmp_path), session=s)
    assert people['WBC'] == {'name': 'OBRADOVIC, ZELJKO', 'country': 'Serbia', 'born': '1960-03-09'}
    assert 'OLD' in people and json.loads((tmp_path / 'coach_people.json').read_text()) == people
