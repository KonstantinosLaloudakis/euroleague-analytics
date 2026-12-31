import json
import os
import re

import pandas as pd
import pytest

import build_clubs as bc
import clubs
import team_highs
import team_totals
from season_config import COMPLETED_SEASONS

DATA = os.path.join(os.path.dirname(__file__), '..', 'docs', 'data')
TEAMS = ['AAA', 'BBB', 'CCC']


def side(season, gc, team, opp, home, pts, opp_pts, phase='RS'):
    """One team's box score: two players who share the points; the first has the made shots."""
    rows = []
    for i, p in enumerate((pts - pts // 3, pts // 3)):
        row = {c: 0 for c in bc.USECOLS}
        row.update(season=season, gamecode=gc, date=f'{season}-10-{gc:02d}', phase=phase, round=gc, team=team, opp=opp,
                   home=home, won=pts > opp_pts, team_pts=pts, opp_pts=opp_pts, starter=i == 0, minutes=100.0,
                   player_id=f'{team}{i}', player_name=f'{team}, P{i}', pts=p, pir=p - 10, reb=5, ast=3, stl=2, blk=1,
                   fg2m=(20, 0)[i], fg2a=(40, 0)[i], fg3m=(5, 0)[i], fg3a=(20, 0)[i], ftm=(9, 0)[i], fta=(10, 0)[i],
                   oreb=(10, 0)[i], dreb=(20, 0)[i], tov=(12, 0)[i])
        rows.append(row)
    return rows


def game(season, gc, home, away, hp, ap, phase='RS'):
    return side(season, gc, home, away, True, hp, ap, phase) + side(season, gc, away, home, False, ap, hp, phase)


def round_robin(season):
    """AAA scores 90 in every game, BBB 85, CCC 80."""
    points = dict(zip(TEAMS, (90, 85, 80)))
    pairs = [(a, b) for a in TEAMS for b in TEAMS if a != b]
    return [r for gc, (a, b) in enumerate(pairs, 1) for r in game(season, gc, a, b, points[a], points[b])]


def write(root, season, rows):
    pd.DataFrame(rows, columns=bc.USECOLS).to_csv(root / 'data_cache' / f'player_games_{season}.csv', index=False)


def put(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj), encoding='utf-8')


def coach_file(root, season, n=6):
    put(root / 'data_cache' / f'coaches_{season}.json',
        {str(gc): {'ka': 'X1', 'kb': 'Y1', 'ca': 'SMITH, JOHN', 'cb': 'ROE, ANN'} for gc in range(1, n + 1)})


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(bc, 'BOX_SEASONS', [2016, 2017, 2018, 2020])
    monkeypatch.setattr(bc, 'CURRENT_SEASON', 2020)
    (tmp_path / 'data_cache').mkdir()
    for s in (2016, 2017, 2018, 2020):
        write(tmp_path, s, round_robin(s))
        coach_file(tmp_path, s)
    put(tmp_path / 'data_cache' / 'final_standings.json',
        {'2018': {'RS': [{'group': 'A', 'pos': 1, 'code': 'AAA', 'w': 4, 'l': 0}]}})
    put(tmp_path / 'standings_2020.json', {'season': 2020, 'rounds': {
        '9': [{'code': 'AAA', 'position': 3, 'wins': 1, 'losses': 0}],
        '10': [{'code': 'AAA', 'position': 2, 'wins': 1, 'losses': 0}, {'code': 'BBB', 'position': 1, 'wins': 1, 'losses': 0}]}})
    data = tmp_path / 'docs' / 'data'
    put(data / 'series' / 'index.json', {'seasons': [{'season': 2017, 'played': False}]})
    put(data / 'impact' / '2018.json', {'rows': [{'code': 'AAA0', 'rapm': 4.5, 'wins': 1.25, 'q': True}]})
    put(data / '2018' / '1.json', {})
    return tmp_path


def out(root):
    return root / 'docs' / 'data' / 'clubs'


def read(root, name):
    return json.loads((out(root) / name).read_text(encoding='utf-8'))


def files(root):
    return {str(p.relative_to(out(root))).replace('\\', '/'): p.stat().st_mtime_ns for p in out(root).rglob('*.json')}


def test_writes_every_file_once_and_removes_stale_ones(root, capsys):
    for stale in ('GON.json', 'GON/2018.json', 'AAA/2011.json'):
        put(out(root) / stale, {})
    assert bc.main([]) == 0
    first = files(root)
    assert set(first) == {'index.json'} | {f'{t}.json' for t in TEAMS} | {
        f'{t}/{s}.json' for t in TEAMS for s in (2016, 2017, 2018, 2020)}
    assert not (out(root) / 'GON').exists()
    assert bc.main([]) == 0 and files(root) == first
    assert '0 file(s) changed, 0 removed' in capsys.readouterr().out


def test_index(root):
    assert bc.main([]) == 0
    index = read(root, 'index.json')
    assert index['season'] == 2020 and index['seasons'] == [2016, 2017, 2018, 2020] and index['current'] == TEAMS
    assert index['clubs'][0] == {'c': 'AAA', 'f': 2016, 'l': 2020, 'n': 4, 'gp': 16, 'w': 16, 'l_': 0, 'ff': 0, 'fi': 0,
                                 'ti': 0, 'et': 0, 'a': True}


def test_list_order_is_titles_finals_final_fours_wins(root):
    rows = round_robin(2018)
    # CCC wins the title in a season with four clubs, AAA is fourth
    write(root, 2018, rows + game(2018, 7, 'CCC', 'AAA', 90, 80, 'FF') + game(2018, 8, 'BBB', 'DDD', 90, 80, 'FF')
          + game(2018, 9, 'AAA', 'DDD', 90, 80, 'FF') + game(2018, 10, 'CCC', 'BBB', 90, 80, 'FF'))
    assert bc.main([]) == 0
    assert [(c['c'], c['ti'], c['fi'], c['ff']) for c in read(root, 'index.json')['clubs']] == [
        ('CCC', 1, 1, 1), ('BBB', 0, 1, 1), ('AAA', 0, 0, 1), ('DDD', 0, 0, 1)]
    assert read(root, 'DDD.json')['active'] is False


def test_club_file(root):
    assert bc.main([]) == 0
    club = read(root, 'AAA.json')
    assert list(club) == ['code', 'active', 'first', 'last', 'totals', 'earlier', 'story', 'best', 'seasons', 'leaders',
                          'records', 'coaches', 'players']
    assert club['totals']['w'] == 16 and club['active'] and club['first'] == 2016 and club['earlier'] == []
    assert sorted(club['best']) == [2016, 2017, 2018]       # not the season in progress
    now, last = club['seasons'][:2]
    assert (now['season'], now['finish'], now['place'], now['group']) == (2020, 'playing', 2, 'Regular Season')
    assert (last['season'], last['place'], last['group']) == (2018, 1, 'A') and club['seasons'][2]['place'] is None
    assert last['rating'] == round(last['rating'], 2)
    assert last['top'] == {'code': 'AAA0', 'name': 'AAA, P0', 'pts': 60.0, 'pir': 50.0}
    assert last['coaches'] == [{'code': 'X1', 'name': 'John Smith', 'gp': 2, 'w': 2},
                               {'code': 'Y1', 'name': 'Ann Roe', 'gp': 2, 'w': 2}]
    assert [(c['code'], c['name'], c['gp']) for c in club['coaches']] == [('X1', 'John Smith', 8), ('Y1', 'Ann Roe', 8)]


def finder(root, season=2018):
    """The Game Finder's team files of one round robin, the file build_player_pages.py writes."""
    games = pd.DataFrame(round_robin(season)).drop_duplicates(['gamecode', 'team'])
    cols = {'team': 'team', 'opp': 'opp', 'gc': 'gamecode', 'date': 'date', 'ph': 'phase', 'home': 'home',
            'tp': 'team_pts', 'op': 'opp_pts'}
    data = {c: games[source].tolist() for c, source in cols.items()}
    data.update({c: [0] * len(games) for c in ('ot', 'stl', 'blk', 'pir', 'fg3m', 'reb')})
    data['ast'] = [20 + gc for gc in data['gc']]
    put(root / 'docs' / 'data' / 'finder' / 'index.json', {'seasons': [season]})
    put(root / 'docs' / 'data' / 'finder' / 'teams' / f'{season}.json',
        {'season': season, 'cols': list(data), 'data': list(data.values())})


def test_a_club_file_has_the_best_team_games(root):
    finder(root)
    assert bc.main([]) == 0
    best = read(root, 'AAA.json')['records']['team_games']
    assert best == team_highs.club_bests(team_highs.load(str(root / 'docs' / 'data')))['AAA']
    assert best['all']['ast'] == {'v': 25, 'n': 1, 'season': 2018, 'gamecode': 5, 'date': '2018-10-05', 'opp': 'CCC',
                                  'home': False, 'score': [90, 80], 'ot': 0}
    assert best['home']['ast']['v'] == 22 and best['home']['pts']['n'] == 2 and 'blk' not in best['all']


def test_without_the_finder_files_the_club_pages_are_still_built(root, capsys):
    assert bc.main([]) == 0
    assert read(root, 'AAA.json')['records']['team_games'] == {}
    assert 'no best team games' in capsys.readouterr().err


def test_team_stats_use_the_official_totals(root):
    pg = pd.DataFrame(round_robin(2018))
    box = pg.groupby(['gamecode', 'team'])[list(team_totals.COLS[1:8]) + ['oreb', 'dreb', 'tov']].sum()
    games = {}
    for (gc, team), r in box.iterrows():
        points = int(pg[(pg['gamecode'] == gc) & (pg['team'] == team)]['team_pts'].iloc[0])
        extra = {'oreb': 30} if team == 'AAA' else {}
        games.setdefault(int(gc), {})[team] = {**{c: 0 for c in team_totals.COLS}, **{c: int(v) for c, v in r.items()},
                                               'pts': points, **extra}
    team_totals.save(2018, games, str(root / 'data_cache'))
    assert bc.main([]) == 0
    a, b = read(root, 'AAA/2018.json')['stats'], read(root, 'AAA/2017.json')['stats']
    assert a['oreb_rate']['v'] == 60.0 and b['oreb_rate']['v'] == 33.3      # 30 + 20 rebounds; the players have 10 + 20
    assert a['efg'] == b['efg'] and a['pace']['v'] < b['pace']['v']


def test_every_token_of_a_story_has_a_name(root):
    # a title won under one coach, and two scorers level at the top
    put(root / 'docs' / 'data' / 'series' / 'index.json',
        {'seasons': [{'season': 2018, 'champion': 'AAA', 'runner_up': 'BBB', 'score': [90, 80]}]})
    rows = round_robin(2018) + [r for i, g in enumerate([('AAA', 'CCC'), ('BBB', 'DDD'), ('CCC', 'DDD'), ('AAA', 'BBB')], 7)
                                for r in game(2018, i, *g, 90, 80, 'FF')]
    write(root, 2018, rows)
    put(root / 'data_cache' / 'coaches_2018.json', {
        str(gc): {'ka': 'X1' if h == 'AAA' else '', 'kb': 'X1' if a == 'AAA' else '', 'ca': 'SMITH, JOHN', 'cb': 'SMITH, JOHN'}
        for gc, h, a in {(r['gamecode'], r['team'], r['opp']) for r in rows if r['home']}})
    for s in (2016, 2017, 2018, 2020):
        path = root / 'data_cache' / f'player_games_{s}.csv'
        d = pd.read_csv(path)
        d['pts'] = d['team_pts'] // 2
        d.to_csv(path, index=False)
    assert bc.main([]) == 0
    club = read(root, 'AAA.json')
    text = ' '.join(f['text'] for f in club['story'])
    assert '90-80' in text and '{c:X1}' in text
    assert club['players'] == {'AAA0': 'AAA, P0', 'AAA1': 'AAA, P1'}
    assert set(re.findall(r'\{p:(\w+)\}', text)) == set(club['players'])
    assert set(re.findall(r'\{c:(\w+)\}', text)) <= {c['code'] for c in club['coaches']}


def test_team_season_file(root):
    put(root / 'docs' / 'data' / 'series' / '2018.json', {'season': 2018, 'series': {
        'qf1': {'id': 'qf1', 'round': 'qf', 'high_seed': {'team': 'AAA'}, 'low_seed': {'team': 'CCC'}},
        'qf2': {'id': 'qf2', 'round': 'qf', 'high_seed': {'team': 'BBB'}, 'low_seed': {'team': 'DDD'}}}})
    assert bc.main([]) == 0
    page = read(root, 'AAA/2018.json')
    assert list(page) == ['code', 'season', 'row', 'prev', 'next', 'series', 'roster', 'stats', 'games']
    assert (page['code'], page['season'], page['prev'], page['next'], page['series']) == ('AAA', 2018, 2017, 2020, ['qf1'])
    assert page['row'] == read(root, 'AAA.json')['seasons'][1]
    assert page['roster'][0] == {
        'code': 'AAA0', 'name': 'AAA, P0', 'gp': 4, 'gs': 4, 'min': 400.0, 'pts': 240, 'reb': 20, 'ast': 12, 'stl': 8,
        'tov': 48, 'blk': 4, 'pir': 200, 'fg2': 50.0, 'fg3': 25.0, 'ft': 90.0, 'impact': 4.5, 'wins': 1.25, 'shared': False}
    other = page['roster'][1]
    assert [other[k] for k in ('fg2', 'fg3', 'ft', 'impact', 'wins')] == [None] * 5
    assert page['games'][0] == {'gc': 1, 'date': '2018-10-01', 'phase': 'RS', 'round': 1, 'opp': 'BBB', 'home': True,
                                'pf': 90, 'pa': 85, 'won': True, 'ot': 0, 'void': False, 'replay': True}
    assert [g['replay'] for g in page['games'][1:]] == [False] * 3
    assert sum(p['pts'] for p in page['roster']) == sum(g['pf'] for g in page['games'])
    first, last = read(root, 'AAA/2016.json'), read(root, 'AAA/2020.json')
    assert all(g['replay'] for g in last['games'])      # the files of this season come later
    assert first['prev'] is None and last['next'] is None and last['series'] == []


def test_series_links_use_the_ids_of_the_dashboard(root):
    """The Series page takes the numbering of these seasons from their dashboard."""
    entry = {'round': 'qf', 'high_seed': {'team': 'AAA'}, 'low_seed': {'team': 'CCC'}}
    swapped = {'round': 'qf', 'high_seed': {'team': 'CCC'}, 'low_seed': {'team': 'AAA'}}
    data = root / 'docs' / 'data'
    for s in (2018, 2020):
        put(data / 'series' / f'{s}.json', {'season': s, 'series': {'qf1': {'id': 'qf1', **entry}, 'third': {
            'id': 'third', **entry, 'round': 'third'}}})
    dash = {'series': {'qf1': {'round': 'qf', 'high_seed': None, 'low_seed': {'team': None}}, 'qf3': {'id': 'qf3', **swapped}}}
    put(data / 'archive' / '2018' / 'dashboard.json', dash)
    put(data / 'current' / 'dashboard.json', {'season': 2020, **dash})
    assert bc.main([]) == 0
    assert read(root, 'AAA/2018.json')['series'] == read(root, 'AAA/2020.json')['series'] == ['qf3', 'third']
    put(data / 'current' / 'dashboard.json', {'season': 2018, **dash})      # still last season's
    assert bc.main([]) == 0 and read(root, 'AAA/2020.json')['series'] == ['qf1', 'third']


@pytest.mark.parametrize('broken', ['player_games', 'coaches'])
def test_completed_season_without_data_is_an_error(root, capsys, broken):
    (root / 'data_cache' / f"{broken}_2018.{'csv' if broken == 'player_games' else 'json'}").unlink()
    assert bc.main([]) == 1 and not out(root).exists()
    assert '2018' in capsys.readouterr().err


def test_before_the_first_game_last_season_stays_the_latest(root, capsys):
    (root / 'data_cache' / 'player_games_2020.csv').unlink()
    assert bc.main([]) == 0 and '2020: no games yet' in capsys.readouterr().out
    index = read(root, 'index.json')
    assert index['season'] == 2018 and index['current'] == [] and all(c['a'] for c in index['clubs'])
    assert read(root, 'AAA.json')['active'] and read(root, 'AAA/2018.json')['next'] is None


def schedule(root, played, left=2):
    put(root / 'schedule_2020.json', [{'gamecode': f'E2020_{gc}', 'round': 'RS', 'played': 'true' if gc <= played else 'false',
                                       'homecode': 'AAA', 'awaycode': 'BBB'} for gc in range(1, played + left + 1)])


@pytest.mark.parametrize('games', [None, 0, 3, 4])
def test_too_few_games_of_the_current_season_keep_the_old_files(root, capsys, games):
    schedule(root, 6)
    assert bc.main([]) == 0
    before = files(root)
    path = root / 'data_cache' / 'player_games_2020.csv'
    path.unlink() if games is None else write(root, 2020, [r for r in round_robin(2020) if r['gamecode'] <= games])
    capsys.readouterr()
    assert bc.main([]) == 0 and files(root) == before
    assert f'WARNING 2020: box scores of {games or 0} games, but 6 played in the schedule' in capsys.readouterr().out


def test_a_few_games_behind_the_schedule_still_builds(root):
    schedule(root, 6)
    write(root, 2020, [r for r in round_robin(2020) if r['gamecode'] <= 5])     # 83%
    assert bc.main([]) == 0
    assert sum(len(read(root, f'{t}/2020.json')['games']) for t in TEAMS) == 10


@pytest.mark.parametrize('content', [None, '[]', '{'])
def test_no_guard_without_played_games_in_the_schedule(root, content):
    (root / 'data_cache' / 'player_games_2020.csv').unlink()
    if content is None:
        schedule(root, 0)
    else:
        (root / 'schedule_2020.json').write_text(content)
    assert bc.main([]) == 0 and read(root, 'index.json')['season'] == 2018


@pytest.mark.parametrize('season, code', [(2020, 0), (2018, 1)])
@pytest.mark.parametrize('change', [lambda t: t.replace(',RS,', ',XX,'), lambda t: '',
                                    lambda t: re.sub(r',True,90,80,', ',True,,80,', t)],
                         ids=['phase', 'unreadable', 'score'])
def test_only_a_completed_season_may_fail_the_refresh(root, capsys, season, code, change):
    assert bc.main([]) == 0
    before = files(root)
    path = root / 'data_cache' / f'player_games_{season}.csv'
    path.write_text(change(path.read_text()))
    assert bc.main([]) == code and files(root) == before
    err = capsys.readouterr().err
    assert str(season) in err and 'nothing written' in err


def test_current_season_without_coach_codes_is_a_warning(root, capsys):
    (root / 'data_cache' / 'coaches_2020.json').unlink()
    assert bc.main([]) == 0 and 'WARNING 2020: no coach codes' in capsys.readouterr().out
    assert read(root, 'AAA/2020.json')['row']['coaches'] == []


@pytest.mark.parametrize('content', [None, '', '[]', '{"rounds": {"1": [{"team": 1}]}}'])
def test_missing_or_broken_side_files_leave_gaps(root, capsys, content):
    data = root / 'docs' / 'data'
    paths = [root / 'data_cache' / 'final_standings.json', root / 'standings_2020.json', data / 'series' / 'index.json',
             data / 'impact' / '2018.json']
    for p in paths:
        p.unlink() if content is None else p.write_text(content)
    assert bc.main([]) == 0
    seasons = read(root, 'AAA.json')['seasons']
    assert len(seasons) == 4 and all(r['place'] is None and r['group'] is None for r in seasons)
    assert read(root, 'AAA/2018.json')['roster'][0]['impact'] is None
    text = capsys.readouterr().out
    assert all(p.name in text for p in paths)


def test_annulled_games(root, monkeypatch):
    monkeypatch.setattr(clubs, 'VOID', {2018: {'CCC'}})
    assert bc.main([]) == 0
    page = read(root, 'AAA/2018.json')
    assert page['row']['gp'] == 2 and page['row']['teams'] == 2
    assert [g['void'] for g in page['games']] == ['CCC' == g['opp'] for g in page['games']]
    assert page['roster'][0]['gp'] == 4         # as on the Careers pages
    assert page['stats']['ortg']['teams'] == 2
    gone = read(root, 'CCC/2018.json')
    assert gone['row']['finish'] == 'expelled' and all(g['void'] for g in gone['games'])
    assert gone['stats']['ortg']['v'] and gone['stats']['ortg']['rank'] is None and gone['stats']['ortg']['teams'] is None
    assert 2018 not in read(root, 'CCC.json')['best']


# ── the committed files ──

@pytest.fixture(scope='module')
def built():
    """(index, {code: club}, {(code, season): team-season}) as the site serves them."""
    def load(*parts):
        with open(os.path.join(DATA, 'clubs', *parts), encoding='utf-8') as f:
            return json.load(f)
    index = load('index.json')
    pages = {c['c']: load(f"{c['c']}.json") for c in index['clubs']}
    return index, pages, {(t, r['season']): load(t, f"{r['season']}.json") for t, p in pages.items() for r in p['seasons']}


def test_every_linked_season_has_a_file(built):
    index, pages, seasons = built
    assert {c for c in os.listdir(os.path.join(DATA, 'clubs')) if '.' not in c} == set(pages)
    for t, p in pages.items():
        assert {(t, s) for s in p['best']} <= set(seasons)
        assert sorted(os.listdir(os.path.join(DATA, 'clubs', t))) == sorted(f"{r['season']}.json" for r in p['seasons'])
    for (t, s), p in seasons.items():
        assert {(t, n) for n in (p['prev'], p['next']) if n} <= set(seasons)
        assert (p['code'], p['season'], p['row']['season']) == (t, s, s)


def test_titles_are_the_champions_of_the_series_page(built):
    with open(os.path.join(DATA, 'series', 'index.json'), encoding='utf-8') as f:
        champions = {(r['champion'], r['season']) for r in json.load(f)['seasons'] if r.get('champion')}
    _, pages, _ = built
    titles = {(t, r['season']) for t, p in pages.items() for r in p['seasons'] if r['finish'] == 'title'}
    assert {x for x in titles if x[1] in COMPLETED_SEASONS} == {x for x in champions if x[1] in COMPLETED_SEASONS}


def test_season_rows_add_up_to_the_totals(built):
    index, pages, seasons = built
    for c in index['clubs']:
        rows = [r for r in pages[c['c']]['seasons'] if r['finish'] != 'expelled']
        assert (c['gp'], c['w'], c['l_']) == tuple(sum(r[k] for r in rows) for k in ('gp', 'w', 'l'))
        for r in rows:
            games = [g for g in seasons[c['c'], r['season']]['games'] if not g['void']]
            assert (r['gp'], r['w']) == (len(games), sum(g['won'] for g in games))


def test_roster_points_are_the_team_points(built):
    # The league's box scores of these seasons leave out a player with points. At the season rollover, add the clubs of the
    # newly completed season here when its box scores are incomplete too.
    short = {('BAM', 2007): 2, ('LIE', 2007): 2, ('PAN', 2007): 2, ('ZAL', 2009): 1, ('OLY', 2010): 14, ('UNK', 2011): 2}
    found = {k: sum(g['pf'] for g in p['games']) - sum(r['pts'] for r in p['roster'])
             for k, p in built[2].items() if k[1] in COMPLETED_SEASONS}
    assert {k: v for k, v in found.items() if v} == short


def test_story_names(built):
    for p in built[1].values():
        text = ' '.join(f['text'] for f in p['story'])
        assert set(re.findall(r'\{p:(\w+)\}', text)) == set(p['players'])
        assert set(re.findall(r'\{c:(\w+)\}', text)) <= {c['code'] for c in p['coaches'] if c['name']}
