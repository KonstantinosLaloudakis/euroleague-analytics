import json
import os
import sys
from pathlib import Path

import pandas as pd

import eurocup
import player_games
from build_player_pages import build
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


def test_published_eurocup_percentages_are_those_of_the_box_scores():
    folder = ROOT / 'data_cache' / 'eurocup'
    games = pd.concat([pd.read_csv(p, dtype=player_games.DTYPES) for p in sorted(folder.glob('player_games_*.csv'))])
    joined = {v['code']: ours for ours, v in json.loads((folder / 'same_person.json').read_text(encoding='utf-8')).items()}
    games['player_id'] = games['player_id'].replace(joined)
    cols = ['fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta']
    careers = games.groupby('player_id')[cols].sum()
    seasons = games.groupby(['player_id', 'season'])[cols].sum()

    def wrong(block, sums):
        return [kind for kind in ('fg2', 'fg3', 'ft') if block[f'{kind}_pct'] !=
                (round(float(sums[f'{kind}m']) / float(sums[f'{kind}a']) * 100, 1) if sums[f'{kind}a'] else None)]

    bad_careers, bad_seasons = [], []
    for code, p in _published().items():
        if 'eurocup' not in p:
            continue
        if wrong(p['eurocup']['career'], careers.loc[code]):
            bad_careers.append(code)
        bad_seasons += [(code, r['season_code']) for r in p['eurocup']['seasons']
                        if wrong(r, seasons.loc[(code, int(r['season_code'][1:]))])]
    assert not bad_seasons, f'{len(bad_seasons)} season rows: {bad_seasons[:5]}'
    assert not bad_careers, f'{len(bad_careers)} careers: {bad_careers[:5]}'


def test_joined_codes_are_career_files_used_once():
    same = json.loads((ROOT / 'data_cache' / 'eurocup' / 'same_person.json').read_text(encoding='utf-8'))
    careers = {p.stem for p in (DATA / 'careers').glob('*.json')}
    codes = [v['code'] for v in same.values()]
    assert same and set(same) <= careers
    assert len(set(codes)) == len(codes) and not careers & set(codes)
