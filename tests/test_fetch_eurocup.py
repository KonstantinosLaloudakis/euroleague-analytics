"""fetch_eurocup with a fake `get`: no network."""
import json

import pandas as pd
import pytest
import requests

import fetch_eurocup
from player_games import COLUMNS, DTYPES, LINE_FIXES, STAT_COLUMNS
from season_config import CURRENT_SEASON

PAST = CURRENT_SEASON - 3


class Answer:
    def __init__(self, body, status=200):
        self.body, self.status_code = body, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))

    def json(self):
        return self.body


def game(code, local=('AAA', 'Alpha', 10), road=('BBB', 'Beta', 8), played=True, phase='RS', rnd=3,
         date='2013-01-05T20:00:00'):
    sides = {side: {'club': {'code': c, 'name': n}, 'score': s} for side, (c, n, s) in (('local', local),
                                                                                        ('road', road))}
    return {'gameCode': code, 'played': played, 'date': date, 'phaseType': {'code': phase}, 'round': rnd, **sides}


def player(code, team, points, seconds=1200):
    stats = {src[0].lower() + src[1:]: 0.0 for src in STAT_COLUMNS.values()}
    stats.update(points=float(points), timePlayed=float(seconds), startFive=True, plusMinus=1.0)
    return {'player': {'person': {'code': code, 'name': f'NAME, {code}'}, 'club': {'code': team}}, 'stats': stats}


def stats(local=('AAA', 10), road=('BBB', 8), players=None, total=None):
    """Two players with minutes a side and one without."""
    out = {}
    for side, (team, points) in (('local', local), ('road', road)):
        people = (players or {}).get(side) or [player(f'{team}1', team, points - 2), player(f'{team}2', team, 2),
                                               player(f'{team}3', team, 0, seconds=0)]
        totals = {src[0].lower() + src[1:]: 0.0 for src in STAT_COLUMNS.values()}
        totals['points'] = float((total or {}).get(side, points))
        out[side] = {'players': people, 'total': totals}
    return out


class League:
    """`get` for a games list and the stats of its games, per season; keeps what was asked."""

    def __init__(self, lists, boxes=None, refuse=None, total=None, down=False, broken=False):
        self.lists, self.boxes, self.refuse, self.total, self.down = lists, boxes or {}, refuse, total, down
        self.broken, self.asked = broken, []

    def __call__(self, url, params=None, headers=None, timeout=None):
        assert headers['User-Agent'] == 'stats-client/1.0'
        self.asked.append(url)
        parts = url.split('/seasons/U')[1].split('/')
        season = int(parts[0])
        if self.refuse and url.endswith(self.refuse):
            return Answer(None, 403)
        if self.down or self.broken and parts[-1] == 'stats':
            return Answer(None, 500)
        if parts[-1] == 'games':
            games = self.lists[season]
            page = games[params['offset']:params['offset'] + params['limit']]
            return Answer({'total': self.total or len(games), 'data': page})
        return Answer(self.boxes.get((season, int(parts[2]))) or stats())


def run(league, root, season=PAST):
    return fetch_eurocup.fetch_season(season, str(root), get=league, sleep=lambda s: None)


def table(root, season=PAST):
    return pd.read_csv(root / 'eurocup' / f'player_games_{season}.csv', dtype=DTYPES)


def files(root):
    return {p.name: p.read_bytes() for p in (root / 'eurocup').iterdir()}


def test_rows_of_a_game(tmp_path):
    league = League({PAST: [game(1, phase='TS', rnd=4), game(2, played=False)]})
    assert run(league, tmp_path) == []
    rows = table(tmp_path)
    assert list(rows.columns) == COLUMNS
    assert list(rows['player_id']) == ['AAA1', 'AAA2', 'BBB1', 'BBB2']          # AAA3 and BBB3 did not play
    first, last = rows.iloc[0], rows.iloc[-1]
    assert (first['team'], first['opp'], bool(first['home']), bool(first['won'])) == ('AAA', 'BBB', True, True)
    assert (last['team'], last['opp'], bool(last['home']), bool(last['won'])) == ('BBB', 'AAA', False, False)
    assert (first['season'], first['gamecode'], first['date'], first['phase'], first['round']) == (
        PAST, 1, '2013-01-05', 'TS', 4)
    assert (first['team_pts'], first['opp_pts'], first['pts'], first['minutes']) == (10, 8, 8, 20.0)
    assert len(league.asked) == 2


def test_plus_minus_nobody_has_is_missing(tmp_path):
    people = {'local': [player('A', 'AAA', 10)], 'road': [player('B', 'BBB', 8)]}
    for side in people.values():
        side[0]['stats']['plusMinus'] = 0.0             # not recorded: a decided game cannot have only zeros
    run(League({PAST: [game(1), game(2)]}, {(PAST, 1): stats(players=people)}), tmp_path)
    rows = table(tmp_path).set_index('gamecode')
    assert rows.loc[1, 'plus_minus'].isna().all() and (rows.loc[2, 'plus_minus'] == 1).all()


def test_one_pause_before_every_request(tmp_path):
    league = League({PAST: [game(1), game(2)]})
    pauses = []
    fetch_eurocup.fetch_season(PAST, str(tmp_path), get=league, sleep=pauses.append)
    assert [p for p in pauses if p] == [1.0] * len(league.asked)


def test_every_request_asks_for_json_in_the_address(tmp_path):
    league = League({PAST: [game(1), game(2)]})
    sent = []

    def get(url, params=None, **kwargs):
        sent.append(params)
        return league(url, params=params, **kwargs)
    run(get, tmp_path)
    assert len(sent) == 3 and all(p['format'] == 'json' for p in sent)
    assert (sent[0]['limit'], sent[0]['offset']) == (fetch_eurocup.LIMIT, 0)


def test_a_wrong_total_is_refused(tmp_path):
    league = League({PAST: [game(1), game(2), game(3)]},
                    {(PAST, 2): stats(total={'local': 11}),             # the players have 10
                     (PAST, 3): stats(road=('BBB', 9))})                # the games list says 8
    assert run(league, tmp_path) == [2, 3]
    assert set(table(tmp_path)['gamecode']) == {1}
    assert len(league.asked) == 4                       # the answer will not change: not asked again


def test_a_reviewed_score_difference_takes_the_lists_score(tmp_path):
    assert (2004, 14) in fetch_eurocup.SCORE_DIFFERENCES
    games = [game(code, local=('AAA', 'Alpha', 83), road=('BBB', 'Beta', 84)) for code in (14, 15)]
    box = stats(local=('AAA', 85), road=('BBB', 74))        # the players: 85 of 83, and 74 of 84 (a line missing)
    assert run(League({2004: games}, {(2004, 14): box, (2004, 15): box}), tmp_path, 2004) == [15]   # 15 is not listed
    rows = table(tmp_path, 2004)
    assert set(rows['gamecode']) == {14}
    home, road = rows[rows['team'] == 'AAA'], rows[rows['team'] == 'BBB']
    assert set(zip(home['team_pts'], home['opp_pts'], home['won'])) == {(83, 84, False)}
    assert set(zip(road['team_pts'], road['opp_pts'], road['won'])) == {(84, 83, True)}
    assert (home['pts'].sum(), road['pts'].sum()) == (85, 74)          # the players keep their points


@pytest.mark.parametrize('box', [{}, stats(local=('AAA', 0)), dict(stats(), local={'players': [], 'total': {'points': 85.0}})])
def test_a_blank_game_is_refused_even_when_listed(tmp_path, box):
    league = League({2004: [game(14)]}, {(2004, 14): box or {'local': {}, 'road': {}}})
    assert run(league, tmp_path, 2004) == [14]


def test_a_forfeit_is_not_asked_for(tmp_path, capsys):
    league = League({2008: [game(71), game(72, local=('AAA', 'Alpha', 20), road=('BBB', 'Beta', 0))]})
    argv = ['--cache-dir', str(tmp_path), '--from', '2008', '--to', '2008']
    assert fetch_eurocup.main(argv, get=league, sleep=lambda s: None) == 0
    assert not any(url.endswith('/games/72/stats') for url in league.asked)
    out = capsys.readouterr().out
    assert 'EuroCup 2008: 1 played games' in out and 'failed' not in out
    assert set(table(tmp_path, 2008)['gamecode']) == {71}


def test_a_reviewed_line_without_playing_time_is_kept(tmp_path):
    people = {'local': [player('009299', 'AAA', 19, seconds=0), player('X', 'AAA', 10)]}
    box = stats(local=('AAA', 29), players=people)
    games = [game(code, local=('AAA', 'Alpha', 29)) for code in (106, 107)]
    assert run(League({2024: games}, {(2024, 106): box, (2024, 107): box}), tmp_path, 2024) == []
    rows = table(tmp_path, 2024)
    listed = rows[rows['player_id'] == '009299']
    assert list(listed['gamecode']) == [106]                    # the same line in another game gets no row
    assert listed['pts'].iloc[0] == 19 and pd.isna(listed['minutes'].iloc[0])


def test_the_euroleagues_fixes_stay_out(tmp_path):
    people = {'local': [player('LGQ', 'AAA', 0, seconds=0), player('X', 'AAA', 10)]}
    run(League({2007: [game(32)]}, {(2007, 32): stats(players=people)}), tmp_path, 2007)
    assert 'LGQ' not in set(table(tmp_path, 2007)['player_id'])          # NO_TIME would give a row
    for i, (season, gamecode, code) in enumerate(LINE_FIXES):
        people = {'local': [player(code, 'AAA', 10)]}
        root = tmp_path / str(i)
        run(League({season: [game(gamecode)]}, {(season, gamecode): stats(players=people)}), root, season)
        assert code in set(table(root, season)['player_id'])


@pytest.mark.parametrize('trouble', [{'down': True}, {'total': 5}])
def test_a_failed_list_keeps_the_file(tmp_path, capsys, trouble):
    run(League({CURRENT_SEASON: [game(1)]}), tmp_path, CURRENT_SEASON)
    before = files(tmp_path)
    league = League({CURRENT_SEASON: [game(1), game(2)]}, **trouble)
    assert fetch_eurocup.main(['--cache-dir', str(tmp_path)], get=league, sleep=lambda s: None) == 0
    assert files(tmp_path) == before
    assert 'WARNING' in capsys.readouterr().out
    assert not any(url.endswith('/stats') for url in league.asked)


def test_no_file_shrinks(tmp_path):
    run(League({CURRENT_SEASON: [game(1), game(2)]}), tmp_path, CURRENT_SEASON)
    before = files(tmp_path)
    league = League({CURRENT_SEASON: [game(1, local=('AAA', 'Renamed', 10)), game(2, played=False)]})
    assert fetch_eurocup.main(['--cache-dir', str(tmp_path)], get=league, sleep=lambda s: None) == 0
    assert files(tmp_path) == before and len(league.asked) == 1


def test_club_names_are_the_seasons(tmp_path):
    for season, name in ((PAST, 'BC Triumph Lyubertsy'), (PAST + 1, 'Zenit St Petersburg')):
        run(League({season: [game(1, local=('DYR', name, 10))]}, {(season, 1): stats(local=('DYR', 10))}),
            tmp_path, season)
    for season, name in ((PAST, 'BC Triumph Lyubertsy'), (PAST + 1, 'Zenit St Petersburg')):
        clubs = json.loads((tmp_path / 'eurocup' / f'clubs_{season}.json').read_text(encoding='utf-8'))
        assert clubs == {'BBB': 'Beta', 'DYR': name}


def test_a_club_struck_from_the_list_keeps_its_name(tmp_path):
    run(League({CURRENT_SEASON: [game(1), game(2, local=('CCC', 'Gamma', 10))]},
               {(CURRENT_SEASON, 2): stats(local=('CCC', 10))}), tmp_path, CURRENT_SEASON)
    run(League({CURRENT_SEASON: [game(2, local=('DDD', 'Delta', 10)), game(1, local=('AAA', 'Alpha Two', 10))]}),
        tmp_path, CURRENT_SEASON)
    clubs = json.loads((tmp_path / 'eurocup' / f'clubs_{CURRENT_SEASON}.json').read_text(encoding='utf-8'))
    assert clubs == {'AAA': 'Alpha Two', 'BBB': 'Beta', 'CCC': 'Gamma', 'DDD': 'Delta'}


@pytest.mark.parametrize('side', ['local', 'road'])
@pytest.mark.parametrize('club', [(None, 'Alpha'), ('ZZZ', None), ('ZZZ', ' '), ('', 'Alpha')])
def test_a_listed_game_without_a_club_code_or_name_is_refused(tmp_path, side, club):
    sides = {side: (*club, 10 if side == 'local' else 8)}
    league = League({PAST: [game(1), game(2, **sides)]})
    assert run(league, tmp_path) == [2]
    assert set(table(tmp_path)['gamecode']) == {1}
    clubs = json.loads((tmp_path / 'eurocup' / f'clubs_{PAST}.json').read_text(encoding='utf-8'))
    assert clubs == {'AAA': 'Alpha', 'BBB': 'Beta'}


@pytest.mark.parametrize('side', ['local', 'road'])
@pytest.mark.parametrize('code', [None, ''])
def test_a_box_score_without_a_club_code_is_refused(tmp_path, side, code):
    box = stats()
    for p in box[side]['players']:
        p['player']['club']['code'] = code
    assert run(League({PAST: [game(1), game(2)]}, {(PAST, 2): box}), tmp_path) == [2]
    assert set(table(tmp_path)['gamecode']) == {1}


def test_only_the_current_season_is_refreshed(tmp_path):
    for season in (PAST, CURRENT_SEASON):
        run(League({season: [game(1)]}), tmp_path, season)
        league = League({season: [game(1)]})
        run(league, tmp_path, season)
        assert len(league.asked) == (2 if season == CURRENT_SEASON else 1)
    assert sorted(p.name for p in (tmp_path / 'eurocup').glob('*_fetched.json')) == [
        f'player_games_{CURRENT_SEASON}_fetched.json']


@pytest.mark.parametrize('by_hand', [False, True])
def test_refused_stops(tmp_path, capsys, by_hand):
    league = League({s: [game(1), game(2), game(3)] for s in (PAST, PAST + 1, CURRENT_SEASON)},
                    refuse='/games/2/stats')
    argv = ['--cache-dir', str(tmp_path)] + (['--from', str(PAST), '--to', str(PAST + 1)] if by_hand else [])
    assert fetch_eurocup.main(argv, get=league, sleep=lambda s: None) == (1 if by_hand else 0)
    assert league.asked[-1].endswith('/games/2/stats') and len(league.asked) == 3
    assert set(table(tmp_path, PAST if by_hand else CURRENT_SEASON)['gamecode']) == {1}     # what came is kept
    assert '403' in capsys.readouterr().out


def test_by_hand_failed_games_are_listed(tmp_path, capsys):
    league = League({PAST: [game(1), game(2)]}, {(PAST, 2): stats(total={'local': 11})})
    argv = ['--cache-dir', str(tmp_path), '--from', str(PAST), '--to', str(PAST)]
    assert fetch_eurocup.main(argv, get=league, sleep=lambda s: None) == 1
    assert f'{PAST}: failed games [2]' in capsys.readouterr().out


class Clock:
    """Seconds that pass in `sleep` and in each request (`takes`: 30 = the request hangs to its timeout)."""

    def __init__(self, league, takes):
        self.now, self.league, self.takes = 0.0, league, takes

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds

    def get(self, *args, **kwargs):
        self.now += self.takes
        return self.league(*args, **kwargs)


def night(clock, root):
    return fetch_eurocup.main(['--cache-dir', str(root)], get=clock.get, sleep=clock.sleep, clock=clock)


@pytest.mark.parametrize('takes', [0.5, 30])
def test_a_night_with_failing_stats_ends_in_five_minutes(tmp_path, capsys, takes):
    run(League({CURRENT_SEASON: [game(1)]}), tmp_path, CURRENT_SEASON)
    before = table(tmp_path, CURRENT_SEASON)
    clock = Clock(League({CURRENT_SEASON: [game(c) for c in range(1, 41)]}, broken=True), takes)
    assert night(clock, tmp_path) == 0
    assert clock.now <= 300
    assert table(tmp_path, CURRENT_SEASON).equals(before)
    assert 'WARNING' in capsys.readouterr().out


def test_a_night_that_runs_out_of_time_keeps_what_came(tmp_path, capsys):
    clock = Clock(League({CURRENT_SEASON: [game(c) for c in range(1, 41)]}), 29)        # 30 s a game
    assert night(clock, tmp_path) == 0
    assert clock.now <= 300
    assert list(table(tmp_path, CURRENT_SEASON)['gamecode'].unique()) == list(range(1, 8))
    assert 'time is used up' in capsys.readouterr().out


def test_a_normal_night_gets_every_game(tmp_path):
    clock = Clock(League({CURRENT_SEASON: [game(c) for c in range(1, 41)]}), 2)
    assert night(clock, tmp_path) == 0
    assert table(tmp_path, CURRENT_SEASON)['gamecode'].nunique() == 40


def test_by_hand_asks_a_failing_game_five_times(tmp_path):
    league = League({PAST: [game(1)]}, broken=True)
    clock = Clock(league, 30)
    argv = ['--cache-dir', str(tmp_path), '--from', str(PAST), '--to', str(PAST)]
    assert fetch_eurocup.main(argv, get=clock.get, sleep=clock.sleep, clock=clock) == 1
    assert sum(url.endswith('/stats') for url in league.asked) == 5


@pytest.mark.parametrize('trouble', [{'broken': True}, {'boxes': {(CURRENT_SEASON, 1): stats(total={'local': 11})}}])
def test_a_failed_refetch_keeps_the_stored_rows(tmp_path, capsys, trouble):
    run(League({CURRENT_SEASON: [game(1)]}), tmp_path, CURRENT_SEASON)
    before = table(tmp_path, CURRENT_SEASON)
    league = League({CURRENT_SEASON: [game(1)]}, **trouble)
    assert run(league, tmp_path, CURRENT_SEASON) == []
    assert any(url.endswith('/stats') for url in league.asked)
    assert table(tmp_path, CURRENT_SEASON).equals(before)
    assert 'refetch failed, keeping cached rows' in capsys.readouterr().out
