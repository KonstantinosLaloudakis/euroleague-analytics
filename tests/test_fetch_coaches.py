import json
from datetime import datetime, timezone

import pandas as pd
import pytest

import fetch_coaches as fc


class Resp:
    def __init__(self, payload, status=200, headers=None, text=None):
        self.payload, self.status_code, self.headers, self.text = payload, status, headers or {}, text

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
    monkeypatch.setattr(fc, 'season_gamecodes', lambda s, d: [1, 2])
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


def test_season_gamecodes_join_play_by_play_and_box_scores(tmp_path, monkeypatch):
    monkeypatch.undo()
    monkeypatch.setattr(fc, 'pbp_source', lambda s: str(tmp_path / f'pbp_{s}.csv'))
    assert fc.season_gamecodes(2019, str(tmp_path)) == []
    pd.DataFrame({'Gamecode': [3, 1, 1]}).to_csv(tmp_path / 'pbp_2019.csv', index=False)
    assert fc.season_gamecodes(2019, str(tmp_path)) == [1, 3]
    pd.DataFrame({'gamecode': [2, 3]}).to_csv(tmp_path / 'player_games_2019.csv', index=False)
    assert fc.season_gamecodes(2019, str(tmp_path)) == [1, 2, 3]


def test_retry_after_seconds_date_or_junk():
    now = datetime(2026, 12, 22, 10, 0, 0, tzinfo=timezone.utc)
    assert fc.retry_after('290', now) == 290 and fc.retry_after('99999', now) == fc.MAX_WAIT
    assert fc.retry_after('Tue, 22 Dec 2026 10:02:00 GMT', now) == 120
    assert fc.retry_after('Tue, 22 Dec 2026 09:00:00 GMT', now) == 0
    for junk in (None, '', 'soon', 'nan'):
        assert fc.retry_after(junk, now) == fc.DEFAULT_WAIT


LIMITED = {'status': 429, 'headers': {'Retry-After': '290'}}


def test_default_run_stops_within_the_budget_and_keeps_what_it_has(tmp_path, monkeypatch, quick, capsys):
    monkeypatch.setattr(fc, 'season_gamecodes', lambda s, d: list(range(1, 11)))
    s = Session(None, [Resp(GAME)] + [Resp(None, **LIMITED)] * 100)
    fc.main([], str(tmp_path), s)       # returns: exit code 0
    assert sum(quick) <= fc.WAIT_BUDGET + 5
    assert len(s.calls) == 3            # one game, one wait, stopped at the second limit; no people request
    assert read(tmp_path, 2020) == {'1': ENTRY}
    assert 'stopped early' in capsys.readouterr().out


def test_default_run_recovers_from_one_wait(tmp_path, quick):
    s = Session({'data': []}, [Resp(None, **LIMITED), Resp(GAME), Resp(GAME)])
    fc.main([], str(tmp_path), s)
    assert list(read(tmp_path, 2020)) == ['1', '2'] and 291 in quick


def test_a_wait_over_the_budget_is_not_started(tmp_path, quick):
    fc.main([], str(tmp_path), Session(None, [Resp(None, 429, {'Retry-After': '600'})]))
    assert quick == []


def test_slow_failures_spend_the_budget_too(tmp_path, monkeypatch):
    clock = iter(range(0, 100000, 20))          # every look at the clock is 20 s later
    monkeypatch.setattr(fc.time, 'monotonic', lambda: next(clock))
    monkeypatch.setattr(fc, 'season_gamecodes', lambda s, d: list(range(1, 200)))
    s = Session(None, [Resp(None, 500)] * 1000)
    fc.main([], str(tmp_path), s)
    assert len(s.calls) <= fc.WAIT_BUDGET / 20 + 1


@pytest.mark.parametrize('args', [['--season', '2020'], ['--all']])
def test_season_and_all_wait_as_long_as_it_takes(tmp_path, monkeypatch, quick, args):
    monkeypatch.setattr(fc, 'ALL_SEASONS', [2020])
    s = Session({'data': []}, [Resp(None, **LIMITED), Resp(None, **LIMITED), Resp(GAME)] * 2)
    fc.main(args, str(tmp_path), s)
    assert list(read(tmp_path, 2020)) == ['1', '2'] and quick.count(291) == 4


def test_people_merge(tmp_path):
    (tmp_path / 'coach_people.json').write_text(json.dumps({'OLD': {'name': 'A, B', 'country': '', 'born': ''}}))
    row = {'person': {'code': 'WBC', 'name': 'OBRADOVIC, ZELJKO', 'country': {'name': 'Serbia'},
                      'birthDate': '1960-03-09T00:00:00'}}
    s = Session(None, [Resp({'data': [row, {'person': {}}]}), Resp([row])])
    people = fc.fetch_people([2019, 2020], str(tmp_path), session=s)
    assert people['WBC'] == {'name': 'OBRADOVIC, ZELJKO', 'country': 'Serbia', 'born': '1960-03-09'}
    assert 'OLD' in people and json.loads((tmp_path / 'coach_people.json').read_text()) == people


def person(code, name, country='', born=''):
    return {'person': {'code': code, 'name': name, 'country': {'name': country}, 'birthDate': born}}


def test_add_only_keeps_what_the_people_file_has(tmp_path):
    old = {'WBC': {'name': 'OBRADOVIC, ZELJKO', 'country': 'Serbia', 'born': '1960-03-09'}}
    (tmp_path / 'coach_people.json').write_text(json.dumps(old))
    s = Session({'data': [person('WBC', 'OTHER, NAME', 'Greece', '1950-01-01'), person('NEW', 'NEW, ONE')]})
    people = fc.fetch_people([2001], str(tmp_path), session=s, add_only=True)
    assert people == {**old, 'NEW': {'name': 'NEW, ONE', 'country': '', 'born': ''}}
    assert json.loads((tmp_path / 'coach_people.json').read_text()) == people


@pytest.mark.parametrize('args, seasons', [(['--early'], list(range(2000, 2007))), (['--season', '2004'], [2004])])
def test_early_seasons_add_people_only_and_pause_a_second(tmp_path, monkeypatch, quick, args, seasons):
    old = {'WBC': {'name': 'KEPT, NAME', 'country': '', 'born': ''}}
    (tmp_path / 'coach_people.json').write_text(json.dumps(old))
    s = Session(dict(GAME, data=[person('WBC', 'OTHER, NAME')]), [Resp(None, **LIMITED), Resp(None, 500)])
    fc.main(args, str(tmp_path), s)
    assert [y for y in range(2000, 2027) if (tmp_path / f'coaches_{y}.json').exists()] == seasons
    assert json.loads((tmp_path / 'coach_people.json').read_text()) == old
    assert quick[0] == 291 and min(quick) >= 1.0        # no limit on waiting, never two requests in a second
