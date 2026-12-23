import json
import os
import sys

import pandas as pd
import pytest

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, ROOT)
import fetch_final_standings as ffs
from season_config import COMPLETED_SEASONS, CURRENT_SEASON

# Results the league annulled (expelled clubs), and places where the table differs from the results as played
VOID = {2021: {'CSK', 'UNK', 'DYR'}}
EXCEPTIONS = {(2022, 'RS', 'PAN'): {'played': (11, 23), 'official_wins': 9}}   # two wins taken off


def _team(code, position, won, lost, group):
    return {'position': position, 'gamesWon': won, 'gamesLost': lost, 'groupName': group, 'club': {'code': code}}


PAYLOAD = {'teams': [_team('BAR', 2, 7, 3, 'Group B'), _team('OLY', 2, 6, 4, 'Group A'),
                     _team('CSK', 1, 9, 1, 'Group B'), _team('MAD', 1, 8, 2, 'Group A')]}


def test_parse_sorts_by_group_and_place():
    assert ffs.parse(PAYLOAD) == [
        {'group': 'Group A', 'pos': 1, 'code': 'MAD', 'w': 8, 'l': 2},
        {'group': 'Group A', 'pos': 2, 'code': 'OLY', 'w': 6, 'l': 4},
        {'group': 'Group B', 'pos': 1, 'code': 'CSK', 'w': 9, 'l': 1},
        {'group': 'Group B', 'pos': 2, 'code': 'BAR', 'w': 7, 'l': 3}]


@pytest.mark.parametrize('payload', [{}, {'teams': []}])
def test_parse_refuses_an_empty_table(payload):
    with pytest.raises(ValueError):
        ffs.parse(payload)


def _cache(tmp_path, season, phases):
    """A player_games CSV with one game per (phase, round)."""
    rows = [{'phase': p, 'round': r} for p, r in phases]
    pd.DataFrame(rows).to_csv(tmp_path / f'player_games_{season}.csv', index=False)


def test_last_rounds_come_from_the_csv(tmp_path):
    _cache(tmp_path, 2012, [('RS', 1), ('RS', 10), ('TS', 11), ('TS', 24), ('PO', 25)])
    _cache(tmp_path, 2016, [('RS', 30), ('PO', 31)])
    assert ffs.last_rounds(2012, str(tmp_path)) == {'RS': 10, 'TS': 24}
    assert ffs.last_rounds(2016, str(tmp_path)) == {'RS': 30}


def _run(tmp_path, argv=(), fail=()):
    asked = []

    def get(season, rnd):
        asked.append((season, rnd))
        if (season, rnd) in fail:
            raise OSError('boom')
        return PAYLOAD
    code = ffs.main(list(argv), path=str(tmp_path / 'final.json'), cache_dir=str(tmp_path), get=get,
                    seasons=[2012, 2016])
    return code, sorted(asked)


@pytest.fixture
def caches(tmp_path):
    _cache(tmp_path, 2012, [('RS', 10), ('TS', 24)])
    _cache(tmp_path, 2016, [('RS', 30)])
    return tmp_path


def test_main_writes_every_season_then_skips_them(caches):
    assert _run(caches) == (0, [(2012, 10), (2012, 24), (2016, 30)])
    data = json.loads((caches / 'final.json').read_text())
    assert list(data) == ['2012', '2016'] and list(data['2012']) == ['RS', 'TS'] and list(data['2016']) == ['RS']
    assert data['2016']['RS'] == ffs.parse(PAYLOAD)
    assert _run(caches) == (0, [])
    assert _run(caches, ['--season', '2016']) == (0, [(2016, 30)])


def test_a_failed_request_leaves_the_file_as_it_was(caches):
    path = caches / 'final.json'
    path.write_text('{"2016":{"RS":[]}}')
    assert _run(caches, fail={(2012, 24)})[0] == 1
    assert path.read_text() == '{"2016":{"RS":[]}}'


def test_only_completed_seasons(caches):
    with pytest.raises(SystemExit):
        _run(caches, ['--season', str(CURRENT_SEASON)])


# --- the committed file

def _committed():
    with open(os.path.join(ROOT, 'data_cache', 'final_standings.json'), encoding='utf-8') as f:
        return json.load(f)


def _records(season):
    """{phase: {team: (wins, losses)}} of the regular season and Top 16 as played, annulled games left out."""
    games = pd.read_csv(os.path.join(ROOT, 'data_cache', f'player_games_{season}.csv'),
                        usecols=['gamecode', 'phase', 'team', 'opp', 'won'])
    games = games[games['phase'].isin(['RS', 'TS'])].drop_duplicates(['gamecode', 'team'])
    void = VOID.get(season, set())
    games = games[~games['team'].isin(void) & ~games['opp'].isin(void)]
    return {phase: {team: (int(g['won'].sum()), int((~g['won']).sum())) for team, g in of.groupby('team')}
            for phase, of in games.groupby('phase')}


def test_covers_every_completed_season():
    assert sorted(map(int, _committed())) == COMPLETED_SEASONS


@pytest.mark.parametrize('season', COMPLETED_SEASONS)
def test_matches_the_results_as_played(season):
    tables, played = _committed()[str(season)], _records(season)
    assert set(tables) == set(played)
    for phase, rows in tables.items():
        codes = [r['code'] for r in rows]
        assert len(codes) == len(set(codes))
        # an expelled club is left out of the table or listed with no games
        table = {r['code']: (r['w'], r['l']) for r in rows
                 if not (r['code'] in VOID.get(season, set()) and (r['w'], r['l']) == (0, 0))}
        expected = dict(played[phase])
        for (s, p, code), e in EXCEPTIONS.items():
            if (s, p) == (season, phase):
                assert expected.pop(code) == e['played']
                assert table.pop(code)[0] == e['official_wins']
        assert table == expected
        if len({r['group'] for r in rows}) == 1:
            assert rows[0]['group'] == 'Regular Season'
