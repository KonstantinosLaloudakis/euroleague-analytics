"""fetch_game_info.py: arena, crowd and quarter scores of every game from the league's games list."""
import json
import os
from pathlib import Path

import pandas as pd
import pytest
import requests

import fetch_game_info as fgi
from season_config import BOX_SEASONS, CURRENT_SEASON

CACHE = str(Path(__file__).resolve().parent.parent / 'data_cache')


def _side(quarters, score=None, extra=None):
    partials = {f'partials{i}': q for i, q in enumerate(quarters, 1)}
    if extra:
        partials['extraPeriods'] = {'1': extra}
    return {'score': sum(quarters) + (extra or 0) if score is None else score, 'partials': partials}


def _game(code, played=True, audience=5000, capacity=8000, local=None, road=None):
    return {'gameCode': code, 'played': played, 'audience': audience,
            'venue': {'name': 'O\'Hall', 'code': 'AAA', 'capacity': capacity},
            'local': local or _side([20, 21, 22, 23]), 'road': road or _side([10, 11, 12, 13])}


def _payload(*games, total=None):
    return {'total': len(games) if total is None else total, 'data': list(games)}


def test_rows():
    out = fgi.rows(_payload(
        _game(6, local=_side([20, 20, 20, 20], score=81)),                                  # they do not add up
        _game(5, local=_side([20, 20, 20, 20], extra=9), road=_side([20, 20, 20, 20], extra=4)),
        _game(3, audience=None),
        _game(2, audience=0, capacity=0),
        _game(4, played=False),
        _game(1)))
    assert list(out.columns) == fgi.COLUMNS
    assert out['gamecode'].tolist() == [1, 2, 3, 5, 6]          # played games, by code
    out = out.set_index('gamecode')
    assert out.loc[1, ['arena', 'arena_code', 'capacity', 'crowd']].tolist() == ['O\'Hall', 'AAA', 8000, 5000]
    assert out.loc[1, 'h1':'a4'].tolist() == [20, 21, 22, 23, 10, 11, 12, 13]
    assert out.loc[2, ['capacity', 'crowd']].isna().all() and pd.isna(out.loc[3, 'crowd'])
    assert out.loc[5, 'h1':'a4'].tolist() == [20] * 8           # overtime: less than the final score
    assert out.loc[6, 'h1':'a4'].isna().all()                   # both sides' cells


@pytest.mark.parametrize('audience', [-1, 0, 30001])
def test_an_impossible_crowd_is_not_known_and_said(capsys, audience):
    out = fgi.rows(_payload(_game(7, audience=audience), _game(8, audience=30000), _game(9, audience=None)))
    assert out['crowd'].isna().tolist() == [True, False, True] and out.loc[1, 'crowd'] == 30000
    said = capsys.readouterr().out.splitlines()
    assert said == [f'WARNING game 7: a crowd of {audience} is not from 1 to 30,000, taken as not known']


@pytest.mark.parametrize('games', [
    [_game(1), _game(1)], [_game(1), _game(None)], [{k: v for k, v in _game(1).items() if k != 'gameCode'}]])
def test_a_list_with_an_odd_game_code_is_not_stored(tmp_path, games):
    fgi.store(CURRENT_SEASON, _payload(_game(1)), str(tmp_path))
    before = _file(tmp_path).read_bytes()
    with pytest.raises(ValueError, match='code'):
        fgi.store(CURRENT_SEASON, _payload(*games), str(tmp_path))
    assert _file(tmp_path).read_bytes() == before


@pytest.mark.parametrize('partials', [None, 'missing', {'partials1': 20}])
def test_a_game_without_its_quarters_keeps_its_row(partials):
    odd = _game(1)
    if partials == 'missing':
        del odd['local']['partials']
    else:
        odd['local']['partials'] = partials
    out = fgi.rows(_payload(odd, _game(2))).set_index('gamecode')
    assert out.loc[1, 'h1':'a4'].isna().all() and out.loc[1, 'crowd'] == 5000
    assert out.loc[2, 'h1':'a4'].notna().all()


@pytest.mark.parametrize('venue', [None, 'O\'Hall'])
def test_an_odd_venue_gives_an_empty_arena(venue):
    out = fgi.rows(_payload({**_game(1), 'venue': venue}))
    assert out.loc[0, ['arena', 'arena_code', 'capacity']].isna().all() and out.loc[0, 'crowd'] == 5000


class _Answer:
    def __init__(self, payload, status=200):
        self.payload, self.status_code = payload, status

    def raise_for_status(self):
        if self.status_code != 200:
            raise requests.HTTPError(f'HTTP {self.status_code}')

    def json(self):
        return self.payload


@pytest.fixture
def league(monkeypatch):
    """The league, answering with `answers` in turn; the requests made and the seconds waited are noted."""
    class League:
        answers, offsets, waits = [], [], []

        def get(self, url, params, headers, timeout):
            assert f'/seasons/E{CURRENT_SEASON}/games' in url and params['limit'] == 500
            self.offsets.append(params['offset'])
            answer = self.answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

    fake = League()
    fake.answers, fake.offsets, fake.waits = [], [], []
    monkeypatch.setattr(fgi.requests, 'get', fake.get)
    monkeypatch.setattr(fgi.time, 'sleep', fake.waits.append)
    return fake


class _Html(_Answer):
    """A page where JSON was expected."""
    def json(self):
        return json.loads('<html>')


def _run(tmp_path):
    assert fgi.main(['--cache-dir', str(tmp_path)]) == 0


def _file(tmp_path):
    return tmp_path / f'game_info_{CURRENT_SEASON}.csv'


def _store(league, tmp_path, *games):
    league.answers.append(_Answer(_payload(*games)))
    _run(tmp_path)
    return _file(tmp_path).read_bytes()


@pytest.mark.parametrize('failure', [requests.ConnectionError('down'), _Answer({}, status=429), _Answer({'no': 'data'})])
def test_a_failed_request_keeps_the_file(league, tmp_path, capsys, failure):
    before = _store(league, tmp_path, _game(1))
    league.answers += [failure, failure]
    _run(tmp_path)
    assert _file(tmp_path).read_bytes() == before and 'WARNING' in capsys.readouterr().out
    assert league.waits == [5] and len(league.offsets) <= 3


def test_one_retry(league, tmp_path):
    league.answers += [requests.ConnectionError('down'), _Answer(_payload(_game(1)))]
    _run(tmp_path)
    assert fgi.load(CURRENT_SEASON, str(tmp_path))['gamecode'].tolist() == [1] and league.waits == [5]


@pytest.mark.parametrize('answer', [
    _Html(None),
    _Answer(_payload(_game(1), None)),                      # an entry that is not a game
    _Answer(_payload(_game(1), {**_game(2), 'local': None})),
])
def test_a_surprise_in_an_answer_keeps_the_file(league, tmp_path, capsys, answer):
    before = _store(league, tmp_path, _game(1))
    league.answers += [answer, answer]
    _run(tmp_path)
    assert _file(tmp_path).read_bytes() == before and 'WARNING' in capsys.readouterr().out


def test_a_shorter_answer_keeps_the_file(league, tmp_path, capsys):
    before = _store(league, tmp_path, _game(1), _game(2))
    for short in (_payload(_game(1)), _payload()):
        league.answers.append(_Answer(short))
        _run(tmp_path)
        assert _file(tmp_path).read_bytes() == before and 'WARNING' in capsys.readouterr().out


def test_an_answer_short_of_its_total_is_not_stored(league, tmp_path, capsys):
    league.answers += [_Answer(_payload(_game(1), total=3)), _Answer(_payload(total=3))]
    _run(tmp_path)
    assert not _file(tmp_path).exists() and 'WARNING' in capsys.readouterr().out


def test_two_pages(league, tmp_path):
    league.answers += [_Answer(_payload(_game(1), _game(2), total=3)), _Answer(_payload(_game(3), total=3))]
    _run(tmp_path)
    assert league.offsets == [0, 2]
    assert fgi.load(CURRENT_SEASON, str(tmp_path))['gamecode'].tolist() == [1, 2, 3]


def test_nothing_is_written_when_nothing_changes(league, tmp_path):
    _store(league, tmp_path, _game(1))
    os.utime(_file(tmp_path), (0, 0))
    _store(league, tmp_path, _game(1))
    assert _file(tmp_path).stat().st_mtime == 0
    _store(league, tmp_path, _game(1, audience=6000))
    assert _file(tmp_path).stat().st_mtime > 0


def test_saved_lists_need_no_request(league, tmp_path):
    saved = tmp_path / 'saved'
    saved.mkdir()
    (saved / f'E{BOX_SEASONS[0]}_games.json').write_text(json.dumps(_payload(_game(1))), encoding='utf-8')
    assert fgi.main(['--from-saved', str(saved), '--cache-dir', str(tmp_path)]) == 0
    assert fgi.load(BOX_SEASONS[0], str(tmp_path))['gamecode'].tolist() == [1] and not league.offsets


def test_load(tmp_path):
    assert fgi.load(2000, str(tmp_path)) is None
    (tmp_path / 'game_info_2000.csv').write_text('gamecode,arena\n1,Hall\n', encoding='utf-8')
    with pytest.raises(ValueError):
        fgi.load(2000, str(tmp_path))


def test_the_stored_seasons():
    for s in BOX_SEASONS:
        box_file = f'{CACHE}/player_games_{s}.csv'
        if s == CURRENT_SEASON and not (os.path.isfile(box_file) and os.path.isfile(fgi.path(s, CACHE))):
            continue                                # after a rollover, until the new season has both
        info = fgi.load(s, CACHE)
        box = pd.read_csv(box_file, usecols=['gamecode'])['gamecode'].unique()
        if s != CURRENT_SEASON:                     # tonight's games can be in one of the two only
            assert set(box) <= set(info['gamecode']), s
    known = {s: int(fgi.load(s, CACHE)['crowd'].notna().sum()) for s in (2000, 2005, 2025)}
    assert known == {2000: 158, 2005: 11, 2025: 390}
