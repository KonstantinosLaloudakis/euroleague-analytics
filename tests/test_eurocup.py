import json
import os
import sys
from pathlib import Path

import pandas as pd
import pytest

import eurocup
import player_games
from build_player_pages import build, strip_box_rows
from player_pages import find_aliases
from season_config import BOX_SEASONS, CURRENT_SEASON
sys.path.insert(0, os.path.dirname(__file__))
from test_build_player_pages import _g, _setup  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'docs' / 'data'


def _cup(tmp_path, season, rows, clubs=None):
    folder = tmp_path / 'cache' / 'eurocup'
    folder.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([_g(**{'season': season, 'team': 'AAA', **r}) for r in rows], columns=player_games.COLUMNS).to_csv(
        folder / f'player_games_{season}.csv', index=False)
    (folder / f'clubs_{season}.json').write_text(
        json.dumps(clubs or {'AAA': 'Alpha Sponsor', 'BBB': 'Beta'}), encoding='utf-8')


def _same(tmp_path, pairs):
    (tmp_path / 'cache' / 'eurocup' / 'same_person.json').write_text(
        json.dumps({f: {'code': code, 'name': 'N', 'born': '1970-01-01', 'why': 'name and birth date'}
                    for f, code in pairs.items()}), encoding='utf-8')


def _careers(tmp_path, required=(2005,), **kw):
    return eurocup.careers(str(tmp_path / 'cache'), required=list(required), **kw)


def test_two_clubs_in_a_season_give_one_row(tmp_path):
    _cup(tmp_path, 2005, [{'gamecode': 1, 'date': '2005-11-01', 'pts': 10},
                          {'gamecode': 2, 'date': '2006-01-01', 'team': 'BBB', 'pts': 5}])
    player = _careers(tmp_path)['P1']
    [row] = player['seasons']
    assert (row['season_code'], row['team_code'], row['team_name']) == ('E2005', 'AAA;BBB', 'Alpha Sponsor / Beta')
    assert (row['gp'], row['ppg']) == (2, 7.5)
    assert player['career']['gp'] == 2 and player['career']['total_pts'] == 15


def test_seasons_are_newest_first_with_the_names_of_their_year(tmp_path):
    _cup(tmp_path, 2004, [{}], {'AAA': 'Old Name'})
    _cup(tmp_path, 2005, [{}], {'AAA': 'New Name'})
    player = _careers(tmp_path, (2004, 2005))['P1']
    assert [(r['season_code'], r['team_name']) for r in player['seasons']] == \
        [('E2005', 'New Name'), ('E2004', 'Old Name')]
    assert player['career']['gp'] == 2


def test_career_percentages_come_from_the_sums(tmp_path):
    # 1 of 2 from three over two seasons; the per-game averages rounded to 2 decimals would give 45.5
    _cup(tmp_path, 2004, [{'gamecode': g, 'fg3m': int(g == 1), 'fg3a': int(g == 1), 'ftm': 0, 'fta': 0}
                          for g in range(1, 8)])
    _cup(tmp_path, 2005, [{'gamecode': g, 'fg3m': 0, 'fg3a': int(g == 1), 'ftm': 0, 'fta': 0} for g in range(1, 10)])
    career = _careers(tmp_path, (2004, 2005))['P1']['career']
    assert (career['fg2_pct'], career['fg3_pct'], career['ft_pct']) == (75.0, 50.0, None)


def test_club_names_are_stripped(tmp_path):
    _cup(tmp_path, 2005, [{}], {'AAA': 'Alpha '})
    assert _careers(tmp_path)['P1']['seasons'][0]['team_name'] == 'Alpha'


def test_career_averages_come_from_the_sums(tmp_path):
    # 29 points in 6 games and 34 in 7: the rows say 4.8 and 4.9, which would weigh to 4.9; 63 in 13 is 4.8
    _cup(tmp_path, 2004, [{'gamecode': g, 'pts': 4 if g == 1 else 5} for g in range(1, 7)])
    _cup(tmp_path, 2005, [{'gamecode': g, 'pts': 4 if g == 1 else 5} for g in range(1, 8)])
    assert _careers(tmp_path, (2004, 2005))['P1']['career']['ppg'] == 4.8


def test_a_career_average_counts_the_games_that_have_the_figure(tmp_path):
    _cup(tmp_path, 2005, [{'gamecode': 1, 'reb': 6}, {'gamecode': 2, 'reb': None}, {'gamecode': 3, 'reb': 3}])
    player = _careers(tmp_path)['P1']
    assert (player['seasons'][0]['rpg'], player['career']['rpg']) == (4.5, 4.5)        # 9 in 2, not in 3


def test_two_league_codes_of_one_person_give_one_table(tmp_path):
    _cup(tmp_path, 2005, [{'player_id': 'OWN', 'gamecode': 1}, {'player_id': 'OTHER', 'gamecode': 2}])
    _cup(tmp_path, 2004, [{'player_id': 'OTHER', 'gamecode': 1}])
    _same(tmp_path, {'OWN': 'OTHER'})
    found = _careers(tmp_path, (2004, 2005))
    assert list(found) == ['OWN'] and found['OWN']['career']['gp'] == 3
    assert [(r['season_code'], r['gp']) for r in found['OWN']['seasons']] == [('E2005', 2), ('E2004', 1)]


def test_a_joined_f_code_gets_the_other_codes_games(tmp_path):
    _cup(tmp_path, 2005, [{'player_id': 'ABC'}])
    _same(tmp_path, {'F1': 'ABC'})
    assert list(_careers(tmp_path)) == ['F1']


def test_an_alias_of_the_build_is_followed(tmp_path):
    _cup(tmp_path, 2005, [{'player_id': 'P9'}])
    assert list(_careers(tmp_path, aliases={'P9': 'P1'})) == ['P1']


def test_an_alias_wins_over_a_join(tmp_path):
    _cup(tmp_path, 2005, [{'player_id': 'P9'}])
    _same(tmp_path, {'F1': 'P9'})
    assert list(_careers(tmp_path, aliases={'P9': 'P1'})) == ['P1']


def test_a_missing_finished_season_gives_nothing(tmp_path, capsys):
    assert _careers(tmp_path) is None                               # no folder
    _cup(tmp_path, 2005, [{}])
    assert _careers(tmp_path, (2004, 2005)) is None
    assert '2004' in capsys.readouterr().out
    os.remove(tmp_path / 'cache' / 'eurocup' / 'clubs_2005.json')
    assert _careers(tmp_path) is None


def test_a_missing_current_season_does_not(tmp_path, monkeypatch):
    monkeypatch.setattr(eurocup, 'EUROCUP_SEASONS', [2004, 2005])
    monkeypatch.setattr(eurocup, 'CURRENT_SEASON', 2005)
    _cup(tmp_path, 2004, [{}])
    assert list(eurocup.careers(str(tmp_path / 'cache'))) == ['P1']     # nothing of 2005 yet
    os.remove(tmp_path / 'cache' / 'eurocup' / 'player_games_2004.csv')
    assert eurocup.careers(str(tmp_path / 'cache')) is None


def _files(folder):
    return {str(p.relative_to(folder)): p.read_bytes() for p in sorted(folder.rglob('*.json'))
            if p.relative_to(folder).parts[0] not in ('careers', 'cache')}


def _career(tmp_path, code='P1'):
    return json.loads((tmp_path / 'careers' / f'{code}.json').read_text(encoding='utf-8'))


def _built(tmp_path, rows, cup=None, **setup):
    kw = _setup(tmp_path, rows)
    if cup is not None:
        _cup(tmp_path, 2005, cup)
    build(**kw, eurocup_seasons=[2005])
    return kw


def test_build_adds_the_key_to_the_career_file_and_nowhere_else(tmp_path):
    without, with_ = tmp_path / 'without', tmp_path / 'with'
    without.mkdir(), with_.mkdir()
    _built(without, [{}])
    _built(with_, [{}], [{}, {'player_id': 'ONLY', 'player_name': 'CUP, ONLY'}])
    assert _files(without) == _files(with_)
    assert {'records.json', 'index.json', 'search.json', 'career.json'} < set(_files(with_))
    assert [r['season_code'] for r in _career(with_)['eurocup']['seasons']] == ['E2005']
    plain = _career(with_)
    del plain['eurocup']
    assert plain == _career(without)
    assert sorted(os.listdir(with_ / 'careers')) == ['P1.json']


def test_build_follows_its_aliases(tmp_path):
    _built(tmp_path, [{'player_id': 'P9', 'player_name': 'Doe, John'}], [{'player_id': 'P9'}])
    assert _career(tmp_path)['eurocup']['career']['gp'] == 1


def test_build_keeps_the_published_key_without_the_folder(tmp_path, capsys):
    kw = _built(tmp_path, [{}], [{}])
    before = (tmp_path / 'careers' / 'P1.json').read_bytes()
    folder = tmp_path / 'cache' / 'eurocup'
    for path in folder.iterdir():
        path.unlink()
    folder.rmdir()
    capsys.readouterr()
    build(**kw, eurocup_seasons=[2005])
    assert (tmp_path / 'careers' / 'P1.json').read_bytes() == before
    assert len([line for line in capsys.readouterr().out.splitlines() if 'EuroCup' in line]) == 1


@pytest.mark.parametrize('fault', [{'clubs': {'AAA': None}}, {'rows': [{'team': None}]}], ids=['name', 'code'])
def test_odd_eurocup_data_never_stops_the_build(tmp_path, capsys, fault):
    kw = _built(tmp_path, [{}], [{}])
    published = (tmp_path / 'careers' / 'P1.json').read_bytes()
    _cup(tmp_path, CURRENT_SEASON, fault.get('rows', [{}]), fault.get('clubs'))
    for name in ('records.json', 'index.json', 'search.json'):
        (tmp_path / name).unlink()
    capsys.readouterr()
    report = build(**kw, eurocup_seasons=[2005])
    assert not report['error'] and report['careers_unchanged'] == 1
    assert (tmp_path / 'careers' / 'P1.json').read_bytes() == published
    assert all((tmp_path / name).exists() for name in ('records.json', 'index.json', 'search.json'))
    assert 'WARNING' in capsys.readouterr().out


# ── on the published data ─────────────────────────────────────────────────────
def _published():
    return {p.stem: json.loads(p.read_text(encoding='utf-8')) for p in (DATA / 'careers').glob('*.json')}


def test_published_careers_are_the_career_data_plus_the_eurocup():
    players = json.loads((DATA / 'current' / 'player_career_stats.json').read_text(encoding='utf-8'))['players']
    published = _published()
    assert {code: {k: v for k, v in p.items() if k != 'eurocup'} for code, p in published.items()} == players


def test_published_eurocup_rows_are_one_a_season_and_add_up():
    cups = {code: p['eurocup'] for code, p in _published().items() if 'eurocup' in p}
    assert cups
    for code, cup in cups.items():
        seasons = [r['season_code'] for r in cup['seasons']]
        assert seasons == sorted(set(seasons), reverse=True), code
        assert cup['career']['gp'] == sum(r['gp'] for r in cup['seasons']) > 0, code


def _box_scores():
    """The EuroCup's rows under the codes of the career files: the joined ones and the builder's aliases."""
    folder = ROOT / 'data_cache' / 'eurocup'
    games = pd.concat([pd.read_csv(p, dtype=player_games.DTYPES) for p in sorted(folder.glob('player_games_*.csv'))])
    joined = {v['code']: ours for ours, v in json.loads((folder / 'same_person.json').read_text(encoding='utf-8')).items()}
    league = pd.concat([pd.read_csv(p, dtype=player_games.DTYPES) for p in
                        player_games.of_seasons(sorted(map(str, (ROOT / 'data_cache').glob('player_games_*.csv'))),
                                                BOX_SEASONS)])
    latest = league.sort_values(['date', 'gamecode'], kind='stable').drop_duplicates('player_id', keep='last')
    career = json.loads((DATA / 'current' / 'player_career_stats.json').read_text(encoding='utf-8'))
    players, _ = strip_box_rows(career['players'], career['index'])
    aliases = find_aliases(dict(zip(latest['player_id'], latest['player_name'])), players)
    games['player_id'] = games['player_id'].replace({**joined, **aliases})
    return games


def test_published_eurocup_figures_are_those_of_the_box_scores():
    games = _box_scores()
    averages = {'ppg': 'pts', 'rpg': 'reb', 'oreb': 'oreb', 'dreb': 'dreb', 'apg': 'ast', 'spg': 'stl',
                'bpg': 'blk', 'tpg': 'tov', 'pir': 'pir'}
    shots = ['fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta']
    cols = [*averages.values(), *shots]
    sums_of = lambda keys: (games.groupby(keys)[cols].sum().to_dict('index'),
                            games.groupby(keys)[cols].count().to_dict('index'), games.groupby(keys).size().to_dict())
    careers, seasons = sums_of('player_id'), sums_of(['player_id', 'season'])

    def expected(key, found):
        sums, counts, size = (d[key] for d in found)
        out = {'gp': size}
        out.update({k: round(float(sums[c]) / counts[c], 1) if counts[c] else None for k, c in averages.items()})
        out.update({f'{k}_pct': round(float(sums[f'{k}m']) / float(sums[f'{k}a']) * 100, 1) if sums[f'{k}a'] else None
                    for k in ('fg2', 'fg3', 'ft')})
        return out

    bad = []
    for code, p in _published().items():
        if 'eurocup' not in p:
            continue
        want = expected(code, careers)
        want.update({f'total_{k}': int(careers[0][code][c]) for k, c in
                     (('pts', 'pts'), ('ast', 'ast'), ('reb', 'reb'), ('stl', 'stl'))})
        bad += [(code, 'career', k) for k, v in p['eurocup']['career'].items() if v != want[k]]
        for r in p['eurocup']['seasons']:
            want = expected((code, int(r['season_code'][1:])), seasons)
            bad += [(code, r['season_code'], k) for k, v in want.items() if r[k] != v]
    assert not bad, f'{len(bad)} figures: {bad[:8]}'


def test_joined_codes_are_career_files_used_once():
    same = json.loads((ROOT / 'data_cache' / 'eurocup' / 'same_person.json').read_text(encoding='utf-8'))
    careers = {p.stem for p in (DATA / 'careers').glob('*.json')}
    codes = [v['code'] for v in same.values()]
    assert same and set(same) <= careers
    assert len(set(codes)) == len(codes) and not careers & set(codes)
