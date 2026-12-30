import json
import math
import os

import pytest

import build_starts as bs
from season_config import COMPLETED_SEASONS, FIRST_BOX_SEASON
from tests.test_build_clubs import coach_file, game, put, round_robin, schedule, write
from tests.test_build_greatest_teams import current, final_four

DATA = os.path.join(os.path.dirname(__file__), '..', 'docs', 'data')
INDEX = ['first', 'last', 'min_left', 'min_similar', 'stopped', 'seasons', 'teams', 'now', 'curve']


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(bs, 'BOX_SEASONS', [2015, 2016, 2018, 2020])
    monkeypatch.setattr(bs, 'CURRENT_SEASON', 2020)
    (tmp_path / 'data_cache').mkdir()
    (tmp_path / 'docs' / 'data').mkdir(parents=True)
    for s in (2015, 2016, 2018):
        write(tmp_path, s, round_robin(s) + final_four(s, 7))
        coach_file(tmp_path, s, 9)
    write(tmp_path, 2020, current())
    coach_file(tmp_path, 2020, 18)
    return tmp_path


def out(root):
    return root / 'docs' / 'data' / 'starts'


def read(root, name='index'):
    return json.loads((out(root) / f'{name}.json').read_text(encoding='utf-8'))


def snapshot(root):
    return {f.name: (f.read_bytes(), f.stat().st_mtime_ns) for f in out(root).iterdir()}


def test_the_files(root, capsys):
    assert bs.main([]) == 0
    assert sorted(os.listdir(out(root))) == ['2015.json', '2016.json', '2018.json', '2020.json', 'index.json']
    s = read(root, 2016)
    assert list(s) == ['season', 'teams'] and s['season'] == 2016
    a = s['teams'][0]
    assert list(a) == ['t', 'w', 'o', 'd'] and a['t'] == 'AAA'
    assert a['w'] == 'WWWW' and len(a['o']) == len(a['d']) == 4         # the Final Four is left out
    d = read(root)
    assert list(d) == INDEX
    assert (d['first'], d['last'], d['min_left'], d['min_similar'], d['stopped']) == (3, 0, 8, 5, 2019)
    assert d['seasons'] == [2016, 2018] and d['curve'] == []            # 2015 is before the sample, 2020 is open
    assert d['teams'][0] == {'s': 2016, 't': 'AAA', 'r': 'WWWW', 'f': 'title'}
    assert len(d['teams']) == 6
    assert d['now']['season'] == 2020 and [t['t'] for t in d['now']['teams']] == ['AAA', 'BBB', 'CCC']
    assert len(d['now']['teams'][0]['r']) == 12
    assert capsys.readouterr().out.startswith('6 team-seasons')


def test_the_current_season_joins_once_it_has_a_champion(root):
    write(root, 2020, current() + final_four(2020, 19))
    coach_file(root, 2020, 21)
    assert bs.main([]) == 0
    d = read(root)
    assert d['now'] is None and d['seasons'] == [2016, 2018, 2020]
    assert [t['f'] for t in d['teams'] if t['s'] == 2020 and t['t'] == 'AAA'] == ['title']


def test_before_the_first_game_now_is_null(root):
    (root / 'data_cache' / 'player_games_2020.csv').unlink()
    assert bs.main([]) == 0
    assert read(root)['now'] is None and not (out(root) / '2020.json').exists()


def test_a_second_run_changes_no_bytes(root, capsys):
    assert bs.main([]) == 0
    before = snapshot(root)
    capsys.readouterr()
    assert bs.main([]) == 0 and snapshot(root) == before
    assert '0 files changed' in capsys.readouterr().out


def test_a_completed_season_without_box_scores_writes_nothing(root, capsys):
    (root / 'data_cache' / 'player_games_2018.csv').unlink()
    assert bs.main([]) == 1 and not out(root).exists()
    err = capsys.readouterr().err
    assert '2018' in err and 'nothing written' in err


@pytest.mark.parametrize('content', [None, ''])
def test_trouble_with_the_current_season_keeps_the_old_files(root, content):
    schedule(root, 18)
    assert bs.main([]) == 0
    before = snapshot(root)
    lost = root / 'data_cache' / 'player_games_2020.csv'
    lost.unlink() if content is None else lost.write_text(content)
    assert bs.main([]) == 0 and snapshot(root) == before


# ── the committed files ──

def load(*p):
    with open(os.path.join(DATA, *p), encoding='utf-8') as f:
        return json.load(f)


def test_every_season_page_has_its_file():
    for row in load('season_pages', 'index.json')['seasons']:
        if row['season'] < FIRST_BOX_SEASON:      # FIBA's seasons have no starts
            continue
        s = load('starts', f"{row['season']}.json")
        assert s['season'] == row['season'] and s['teams']
        assert all(len(t['w']) == len(t['o']) == len(t['d']) for t in s['teams'])


def test_the_early_seasons_have_their_files():
    for s in range(2000, 2007):
        assert load('starts', f'{s}.json')['teams']


def test_the_committed_index():
    d = load('starts', 'index.json')
    assert d['last'] >= 20 and [p['n'] for p in d['curve']] == list(range(1, 21))
    # a percentile bootstrap range need not contain the point value
    assert all(lo <= hi and all(map(math.isfinite, (share, lo, hi)))
               for p in d['curve'] for share, lo, hi in (p['rec'], p['net']))
    assert d['seasons'] == sorted({t['s'] for t in d['teams']}) and d['seasons'][0] == 2016


def test_after_the_last_game_the_ratings_equal_the_club_pages():
    # teams without playoff games: the club page's means are over the same games
    seen = 0
    for season in COMPLETED_SEASONS:
        for t in load('starts', f'{season}.json')['teams']:
            page = load('clubs', t['t'], f'{season}.json')
            if page['row']['finish'] == 'rs':
                seen += 1
                assert (t['o'][-1], t['d'][-1]) == (page['stats']['ortg']['v'], page['stats']['drtg']['v']), (season, t['t'])
    assert seen
