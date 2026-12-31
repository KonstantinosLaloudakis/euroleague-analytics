import json
import os

import pytest

import aging
import build_aging as ba
from season_config import CURRENT_SEASON as NOW, FIRST_FIBA_SEASON, FIRST_SEASON
from tests.test_build_clubs import coach_file, put, side, write

SEASONS = [2016, 2017, 2018]
CURRENT = 2018
BORN = range(1978, 2000)        # one player of each club born in each of these years
LEFT = 1990                     # AAA's player of this year plays in the first season only


def players(season, gc, team, opp, home, phase):
    out = []
    for year in BORN:
        if season - year < 19 or (team == 'AAA' and year == LEFT and season > SEASONS[0]):
            continue
        row = side(season, gc, team, opp, home, 80 if home else 70, 70 if home else 80, phase)[0]
        row.update(player_id=f'{team}{year}', player_name=f'{team}, {year}', minutes=250.0, pts=50 + year % 7)
        out.append(row)
    return out


def games(season, n=1, final=False):
    rows = [r for gc in range(1, n + 1) for r in players(season, gc, 'AAA', 'BBB', True, 'RS')
            + players(season, gc, 'BBB', 'AAA', False, 'RS')]
    # a champion takes two semifinals and the game between their winners
    four = [(7, 'AAA', 'CCC'), (8, 'BBB', 'DDD'), (9, 'AAA', 'BBB')] if final else []
    return rows + [r for gc, a, b in four for r in side(season, gc, a, b, True, 70, 60, 'FF')
                   + side(season, gc, b, a, False, 60, 70, 'FF')]


def season_files(root, season, rows):
    write(root, season, rows)
    coach_file(root, season, 10)


def ratings(root, season):
    put(root / 'docs' / 'data' / 'impact' / f'{season}.json',
        {'rows': [{'code': f'{t}{y}', 'rapm': (y % 5) / 2} for t in ('AAA', 'BBB') for y in BORN]})


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ba, 'BOX_SEASONS', SEASONS)
    monkeypatch.setattr(ba, 'CURRENT_SEASON', CURRENT)
    (tmp_path / 'data_cache').mkdir()
    for s in SEASONS:
        season_files(tmp_path, s, games(s, final=s != CURRENT))
        ratings(tmp_path, s)
    put(tmp_path / 'data_cache' / 'birth_dates.json',
        {f'{t}{y}': {'name': '', 'birthDate': f'{y}-05-05T00:00:00'} for t in ('AAA', 'BBB') for y in BORN})
    return tmp_path


def out(root):
    return root / 'docs' / 'data' / 'aging.json'


def read(root):
    return json.loads(out(root).read_text(encoding='utf-8'))


def test_the_file(root):
    assert ba.main([]) == 0
    d = read(root)
    assert list(d) == ['current', 'first', 'rows', 'ten', 'ages', 'curves', 'best', 'skills', 'eras', 'back', 'lists',
                       'by_age', 'min_games', 'clubs', 'unknown', 'lede', 'parts']
    assert (d['current'], d['first'], [r['s'] for r in d['rows']]) == (CURRENT, 2016, SEASONS)
    assert [c['c'] for c in d['rows'][0]['ch']] == ['AAA'] and d['rows'][-1]['ch'] == []
    assert d['ten'] == ['AAA', 'BBB', 'CCC', 'DDD'] and d['ages'] == list(range(20, 37))
    assert d['min_games'] == aging.MIN_GAMES
    assert list(d['curves']) == ['min', 'pts', 'impact'] and d['curves']['min']['v'][7] == 0
    assert list(d['lists']) == ['play', 'pts10', 'pts20', 'pts30', 'reb10', 'ast10']
    assert d['clubs']['s'] == CURRENT and d['unknown'] == {'players': 8, 'games': 24}    # the Final Fours' players


def test_a_player_has_the_name_careers_uses(root):
    put(root / 'docs' / 'data' / 'current' / 'player_career_stats.json', {'players': {'AAA1997': {'name': 'ONE, NAME'}}})
    assert ba.main([]) == 0
    d = read(root)
    found = {r['n'] for r in d['by_age'] + [r for m in d['lists'].values() for l in m.values() for r in l]
             if r['c'] == 'AAA1997'}
    assert found == {'ONE, NAME'}


def test_a_second_run_writes_nothing(root, capsys):
    ba.main([])
    before = os.stat(out(root)).st_mtime_ns
    capsys.readouterr()
    assert ba.main([]) == 0
    assert os.stat(out(root)).st_mtime_ns == before and 'unchanged' in capsys.readouterr().out


def test_the_season_being_played_changes_no_sentence_and_no_curve(root):
    ba.main([])
    before = read(root)
    season_files(root, CURRENT, games(CURRENT, 3))
    assert ba.main([]) == 0
    after = read(root)
    assert after['lists'] != before['lists']
    for key in ('curves', 'best', 'skills', 'eras', 'back', 'by_age', 'lede', 'parts'):
        assert after[key] == before[key], key


@pytest.mark.parametrize('empty', [True, False])
def test_a_season_that_has_not_started(root, empty):
    path = root / 'data_cache' / f'player_games_{CURRENT}.csv'
    path.unlink()
    if empty:
        write(root, CURRENT, [])
    assert ba.main([]) == 0
    d = read(root)
    assert d['current'] is None and [r['s'] for r in d['rows']] == SEASONS[:2] and d['clubs']['s'] == 2017


def stops(root, capsys, message, code=1):
    out(root).write_text('old', encoding='utf-8')
    assert ba.main([]) == code
    assert out(root).read_text(encoding='utf-8') == 'old'
    found = capsys.readouterr()
    assert message in found.out + found.err


def test_a_missing_completed_season_stops_the_build(root, capsys):
    (root / 'data_cache' / 'player_games_2016.csv').unlink()
    stops(root, capsys, 'player_games_2016.csv is missing')


def test_a_completed_season_without_ratings_stops_the_build(root, capsys):
    (root / 'docs' / 'data' / 'impact' / '2017.json').unlink()
    stops(root, capsys, 'no impact ratings of 2017')


def test_the_season_being_played_needs_no_ratings(root):
    (root / 'docs' / 'data' / 'impact' / f'{CURRENT}.json').unlink()
    assert ba.main([]) == 0


def test_a_broken_current_season_keeps_the_old_file(root, capsys):
    (root / 'data_cache' / f'player_games_{CURRENT}.csv').write_text('{', encoding='utf-8')
    stops(root, capsys, f'player_games_{CURRENT}.csv', code=0)


def test_an_unknown_phase_of_the_current_season_keeps_the_old_file(root, capsys):
    season_files(root, CURRENT, [{**r, 'phase': 'XX'} for r in games(CURRENT)])
    stops(root, capsys, 'XX', code=0)


def test_box_scores_behind_the_schedule_keep_the_old_file(root, capsys):
    put(root / f'schedule_{CURRENT}.json', [{'played': 'true'}] * 9)
    stops(root, capsys, f'WARNING {CURRENT}', code=0)


def test_without_birth_dates_the_old_file_stays(root, capsys):
    (root / 'data_cache' / 'birth_dates.json').unlink()
    stops(root, capsys, 'WARNING', code=0)


def test_a_broken_fiba_folder_stops_the_build(root, capsys):
    (root / 'data_cache' / 'fiba').mkdir()
    stops(root, capsys, 'games.json')


# ── the real files ──

ROOT = os.path.join(os.path.dirname(__file__), '..')
CACHE, DATA = os.path.join(ROOT, 'data_cache'), os.path.join(ROOT, 'docs', 'data')
PINNED = 2025       # the reference figures are of the seasons to this one; later seasons are left out of `payload`


def rows_to_pinned():
    loaded = ba.load_rows(CACHE)
    if not loaded:
        pytest.skip(f'the box scores of {NOW} are behind its schedule, so nothing is loaded')
    pg, champions, _ = loaded
    pg = pg[pg['season'] <= PINNED]
    return pg.assign(born=pg['player_id'].map(ba.birth_dates(CACHE))), champions


def built(pg, champions):
    finished = sorted(int(s) for s in pg['season'].unique())
    return json.loads(json.dumps(ba.build(pg, champions, None, ba.load_ratings(finished, DATA))))


@pytest.fixture(scope='module')
def real():
    return rows_to_pinned()


@pytest.fixture(scope='module')
def payload(real):
    return built(*real)


@pytest.fixture(scope='module')
def committed():
    with open(os.path.join(DATA, 'aging.json'), encoding='utf-8') as f:
        return json.load(f)


def test_the_real_files_are_skipped_while_box_scores_are_behind(monkeypatch):
    monkeypatch.setattr(ba, 'load_rows', lambda cache_dir: None)
    with pytest.raises(pytest.skip.Exception, match='behind its schedule'):
        rows_to_pinned()


# The figures below are not exact: the league adds and corrects birth dates overnight, and a few of them move a figure a
# little. A changed method (who is compared, how ages or weights are counted) moves it by much more.
def near(value, abs_):
    return pytest.approx(value, abs=abs_)


def test_the_real_file(payload):
    rows = {r['s']: r for r in payload['rows']}
    assert [r['s'] for r in payload['rows']] == sorted(rows) and payload['first'] == FIRST_FIBA_SEASON
    for s, avg, u24, o30, n35 in [(1991, 26.70, 40.9, 24.1, 5), (2002, 26.53, 34.0, 20.0, 3), (2025, 29.17, 12.3, 43.0, 22)]:
        r = rows[s]
        assert r['avg'] == near(avg, .03) and r['n35'] == near(n35, 1), s
        assert (r['u24'], r['o30']) == (near(u24, .3), near(o30, .3)), s
    c = payload['curves']
    assert (c['min']['n'], c['pts']['n'], c['impact']['n']) == (near(3241, 20), near(3241, 20), near(2001, 15))

    def at(k, age):
        return c[k]['v'][age - 20]

    assert at('min', 35) == near(-7.79, .15) and at('pts', 33) == near(-19.1, .5)
    assert at('impact', 31) == near(-0.98, .05) and payload['best'] == [24, 29]
    assert [k['k'] for k in payload['skills']] == ['blk', 'fta', 'pts', 'stl', 'reb', 'ast', 'fg3a']
    first = {k: (v['young'][0]['c'], v['young'][0]['y'], v['young'][0]['d']) for k, v in payload['lists'].items()}
    assert first == {'play': ('009033', 15, 157), 'pts10': ('BED', 16, 151), 'pts20': ('AWO', 17, 47),
                     'pts30': ('005929', 18, 283), 'reb10': ('F117737', 17, 174), 'ast10': ('005929', 17, 347)}


def test_shares_add_up_to_all_minutes(payload):
    for r in payload['rows']:
        assert r['u24'] + r['mid'] + r['o30'] == pytest.approx(100, abs=.2), r['s']


def test_the_other_reference_figures(payload):
    assert payload['ten'] == ['BAR', 'BAS', 'IST', 'MAD', 'MIL', 'OLY', 'PAN', 'TEL', 'ULK', 'ZAL']
    assert [(e['from'], e['to']) for e in payload['eras']] == [(1991, 2003), (2004, 2014), (2015, 2025)]
    assert [e['n'] for e in payload['eras']] == [near(885, 10), near(906, 10), near(1251, 10)]
    assert [e['min']['v'] for e in payload['eras']] == [near(-7.59, .25), near(-3.53, .25), near(-3.43, .25)]
    assert payload['back']['gone'] / payload['back']['stay'] == pytest.approx(0.94, abs=.005)
    by_age = {r['age']: (r['c'], r['s'], r['ppg']) for r in payload['by_age']}
    assert by_age[18][1:] == (2017, 16.0) and by_age[34][1:] == (1991, 33.6) and by_age[38][1:] == (2003, 16.7)
    assert payload['unknown']['players'] == near(16, 4) and payload['unknown']['games'] == near(46, 20)
    assert [c.get('comp') for c in next(r for r in payload['rows'] if r['s'] == 2000)['ch']] == [None, 'S']


def test_without_fiba_it_starts_with_the_league(monkeypatch):
    monkeypatch.setattr(ba, 'load_fiba', lambda *a: None)
    d = built(*rows_to_pinned())
    assert d['first'] == d['rows'][0]['s'] == FIRST_FIBA_SEASON + 9
    assert [(e['from'], e['to']) for e in d['eras']] == [(2000, 2003), (2004, 2014), (2015, PINNED)]
    assert all(p['text'] for p in d['parts'].values())


def test_without_either_folder_it_still_builds(monkeypatch):
    monkeypatch.setattr(ba, 'load_fiba', lambda *a: None)
    monkeypatch.setattr(ba, 'load_supro', lambda *a: None)
    d = built(*rows_to_pinned())
    assert d['first'] == d['rows'][0]['s'] == FIRST_FIBA_SEASON + 9
    assert [(e['from'], e['to']) for e in d['eras']] == [(2000, 2003), (2004, 2014), (2015, PINNED)]
    assert all(p['text'] for p in d['parts'].values())


def test_the_committed_file_is_that_of_the_data(real, committed):
    """Up to PINNED; the seasons after it are only in the file."""
    fresh = built(*real)

    def no_ten(rows):
        return [{k: v for k, v in r.items() if k != 'ten'} for r in rows]

    # `ten` of every season changes when one of the clubs misses a season, so it is checked against the file's own clubs
    mine = [r for r in committed['rows'] if r['s'] <= PINNED]
    assert no_ten(mine) == no_ten(fresh['rows'])
    averages = aging.club_average(real[0], committed['ten'])
    assert {r['s']: r['ten'] for r in mine if 'ten' in r} == {s: a for s, a in averages.items() if s >= FIRST_SEASON}
    found = aging.findings(committed)
    assert (committed['lede'], committed['parts']) == (found['lede'], found['parts'])
    assert committed['first'] == fresh['first'] and committed['ages'] == list(range(20, 37))
    # the season before: after a rollover, until the file is rebuilt
    assert committed['current'] in (None, NOW - 1, NOW) and committed['rows'][-1]['s'] <= NOW
    assert all(('ten' in r) == (r['s'] >= FIRST_SEASON) for r in committed['rows'])
