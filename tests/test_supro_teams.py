"""The SuproLeague on the club, season, series, awards, head-to-head and On this day data."""
import json
import os
import re

import pandas as pd
import pytest

import awards_history
import club_story
import build_awards as ba
import build_clubs as bc
import build_rivalry_notes
import build_round_hooks
import build_seasons as bs
import build_series
import clubs
import player_games
import round_hooks
import suproleague
from page_data import DATA_DIR
from tests.test_build_clubs import coach_file, write
from tests.test_build_seasons import LAST, SEMIS, after, regular

S = suproleague.SEASON
NEW_CLUBS = ['SPL', 'IRA', 'LEV', 'RAA', 'LUL']


def _data(*path):
    with open('/'.join((DATA_DIR.replace('\\', '/'),) + path), encoding='utf-8') as f:
        return json.load(f)


# ── the committed files (2000-01 is over, so these numbers cannot move) ──────

def test_maccabi():
    club = _data('clubs', 'TEL.json')
    row = next(r for r in club['seasons'] if r['season'] == S)
    assert (row['comp'], row['finish'], row['place'], row['group']) == ('S', 'title', 1, 'B')
    table = next(r for r in suproleague.tables('data_cache')['RS'] if r['code'] == 'TEL')
    assert (table['w'], table['l']) == (15, 3)
    assert not [e for e in club['earlier'] if e['year'] == S + 1]
    counted = [r['season'] + 1 for r in club['seasons'] if r['finish'] == 'title']
    years = counted + [e['year'] for e in club['earlier']]
    assert years.count(S + 1) == 1
    assert club['totals']['titles'] == len(counted)
    page = _data('clubs', 'TEL', f'{S}.json')
    assert page['row']['comp'] == 'S' and page['series'][-1] == 'final'
    assert [g['gc'] > suproleague.AFTER for g in page['games']] == [True] * len(page['games'])


def test_two_champions_of_2000():
    for name in ('season_pages', 'series'):
        index = _data(name, 'index.json')
        assert [r['champion'] for r in index['seasons'] if r['season'] == S] == ['VIR']
        assert (index['suproleague']['champion'], index['suproleague']['comp']) == ('TEL', 'S')
        assert not any('comp' in r for r in index['seasons'])
    titles = _data('awards', 'index.json')['titles']
    held = [t for won in titles.values() for t in won if t[0] == S]
    assert {tuple(t[1:]) for t in held} == {('VIR',), ('TEL', 'S')}
    for won in titles.values():
        assert len([t for t in won if t[0] == S]) <= 1
    assert all(code in _data('awards', 'index.json')['names'] for code in titles)


def test_five_new_clubs():
    index = {c['c']: c for c in _data('clubs', 'index.json')['clubs']}
    for code in NEW_CLUBS:
        club = _data('clubs', f'{code}.json')
        # FIBA's seasons, before the data, can come first
        assert [(r['season'], r.get('comp')) for r in club['seasons'] if r['season'] >= S] == [(S, 'S')], code
        assert (index[code]['f'], index[code]['n']) == (club['seasons'][-1]['season'], len(club['seasons'])), code


def test_a_supro_club_that_reached_the_quarterfinals_is_told_so():
    """It had a Final Four: its stage before that is no "playoffs"."""
    supro, league = {'season': S, 'comp': 'S'}, {'season': S + 1}
    assert club_story._stage('po', supro) == 'the quarterfinals'
    assert club_story._stage('po', supro, supro) == 'the quarterfinals'
    assert club_story._stage('po', league) == 'the playoffs'
    assert club_story._stage('po', supro, league) == 'the playoffs'


def test_fenerbahce_has_no_supro_season():
    assert not [r for r in _data('clubs', 'ULK.json')['seasons'] if r.get('comp') or r['season'] == S]
    assert [r['comp'] for r in _data('clubs', 'UKS.json')['seasons'] if r['season'] == S] == ['S']


def test_roster_of_a_player_in_both_competitions():
    for code in ('BUD', 'PAR'):
        assert next(p for p in _data('clubs', code, f'{S}.json')['roster'] if p['code'] == 'AEV')['shared'], code


def test_siena_has_no_team_figures():
    page = _data('clubs', 'SIE', f'{S}.json')
    assert {v['v'] for v in page['stats'].values()} == {None}
    assert page['row']['rating'] is not None


def test_a_pir_leader_counts_the_games_with_a_pir():
    club = _data('clubs', 'PAN.json')
    mine = [p for r in club['seasons'] if not r.get('comp') and r['season'] >= S      # FIBA's games have no PIR
            for p in _data('clubs', 'PAN', f"{r['season']}.json")['roster']]
    for leader in club['leaders']['pir']:
        assert leader['gp'] == sum(p['gp'] for p in mine if p['code'] == leader['code']), leader['name']


def test_season_page_2000s():
    page = _data('season_pages', f'{S}s.json')
    assert (page['season'], page['comp'], page['champion'], page['prev'], page['next']) == (S, 'S', 'TEL', None, None)
    assert [len(g['rows']) for g in page['standings']['RS']] == [10, 10] and not page['standings']['TS']
    rounds = [s['round'] for s in page['series']]
    assert (rounds.count('r16'), rounds.count('qf')) == (8, 4)
    assert page['final']['score'] == [81, 67] and page['final']['winner'] == 'TEL'
    assert page['trend'] == {} and page['leaders']['pir'] == [] and page['leaders']['impact'] == []
    assert page['leaders']['pts'] and page['best_games']['pir'] == [] and page['best_games']['pts']
    assert page['best_games']['pts'][0]['pir'] is None
    assert [n['key'] for n in page['notes']] == ['supro_missing', 'no_team_figures']
    assert not any(line['replay'] for line in page['series'])


def test_season_page_2000_is_the_euroleague():
    page = _data('season_pages', f'{S}.json')
    assert page['champion'] == 'VIR' and 'comp' not in page and page['prev'] == S - 1 and page['next'] == S + 1


def test_series_file_2000s():
    f = _data('series', f'{S}s.json')
    assert (f['season'], f['comp']) == (S, 'S')
    assert sorted(f['series']) == sorted([f'r{i}' for i in range(1, 9)] + [f'qf{i}' for i in range(1, 5)]
                                         + ['sf1', 'sf2', 'final', 'third'])


def test_head_to_head_words():
    pair = _data('current', 'rivalry_notes.json')['pairs']['PAN-TEL']
    assert pair['supro'] > 0
    final = [f['text'] for f in pair['facts'] if '2001' in f['text'] and 'final' in f['text'].lower()]
    assert final
    for text in (f['text'] for f in pair['facts']):
        assert not re.search(r'2001 (EuroLeague )?final', text), text
    assert any('2001 SuproLeague final' in t for t in final)
    big = next(f['text'] for f in pair['facts'] if f['type'] == 'big_games' and 'Final Four' in f['text'])
    assert 'EuroLeague and SuproLeague' in big


def test_on_this_day_has_no_zero_pir():
    day = _data('current', 'on_this_day.json')['05-13']
    supro = [g for g in day['games'] if g.get('comp') == 'S']
    assert supro and all(g['pir'] is None for g in supro)
    assert any(g['name'] == 'BODIROGA, DEJAN' and g['pts'] == 27 for g in supro)
    for d in _data('current', 'on_this_day.json').values():
        assert all(g['pir'] != 0 or not g.get('comp') for g in d['games'])


# ── made-up data ─────────────────────────────────────────────────────────────

def test_the_newer_season_comes_first_between_competitions():
    rows = [{'season': S + 3, 'finish': 'ff', 'rating': 1.0}, {'season': S + 1, 'finish': 'ff', 'rating': 2.0},
            {'season': S, 'comp': 'S', 'finish': 'ff', 'rating': 9.0}, {'season': S + 2, 'finish': 'title', 'rating': 0.0}]
    assert clubs.best(rows) == [S + 2, S + 1, S + 3, S]


def test_an_on_this_day_game_without_pir_is_ordered_by_points():
    games = pd.DataFrame([
        {'date': '2001-05-13', 'season': S, 'gamecode': 1200, 'player_id': 'A', 'player_name': 'A', 'team': 'TEL',
         'opp': 'PAN', 'pts': 27, 'reb': 8, 'ast': 1, 'pir': None, 'team_pts': 81, 'opp_pts': 67},
        {'date': '2003-05-13', 'season': 2002, 'gamecode': 3, 'player_id': 'B', 'player_name': 'B', 'team': 'BAR',
         'opp': 'PAN', 'pts': 10, 'reb': 1, 'ast': 1, 'pir': 30, 'team_pts': 80, 'opp_pts': 60},
        {'date': '2002-05-13', 'season': 2001, 'gamecode': 4, 'player_id': 'C', 'player_name': 'C', 'team': 'BAR',
         'opp': 'PAN', 'pts': 10, 'reb': 1, 'ast': 1, 'pir': 20, 'team_pts': 80, 'opp_pts': 60}])
    found = round_hooks.on_this_day(games, [])['05-13']['games']
    assert [(g['player_id'], g['pir'], g.get('comp')) for g in found] == [('B', 30, None), ('A', None, 'S'),
                                                                          ('C', 20, None)]


# ── without the folder, and with half of one ─────────────────────────────────

OPTED_IN = (ba, bc, bs, build_series, build_rivalry_notes, build_round_hooks)


@pytest.fixture
def root(tmp_path, monkeypatch):
    """A made-up league of two completed seasons (the season of the split among them) and one being played."""
    monkeypatch.chdir(tmp_path)
    for module in OPTED_IN:
        monkeypatch.setattr(module, 'BOX_SEASONS', [S, 2001, 2002])
    for module in (ba, bc, bs, build_series, build_rivalry_notes, build_round_hooks):
        monkeypatch.setattr(module, 'CURRENT_SEASON', 2002)
    monkeypatch.setattr(awards_history, 'WINNERS', {})
    (tmp_path / 'data_cache').mkdir()
    for s in (S, 2001):
        write(tmp_path, s, regular(s) + after(s, SEMIS + LAST))
    write(tmp_path, 2002, regular(2002))
    for s in (S, 2001, 2002):
        coach_file(tmp_path, s, 16)
    (tmp_path / 'schedule.json').write_text('[]', encoding='utf-8')
    return tmp_path


def _run(root):
    cache, data = str(root / 'data_cache'), root / 'docs' / 'data'
    csv = str(root / 'data_cache' / 'player_games_*.csv')
    common = ['--cache-dir', cache, '--data-dir', str(data)]
    assert build_series.main(['--cache-dir', cache, '--archive-dir', str(data / 'archive'), '--out', str(data / 'series')]) == 0
    assert bc.main(common) == 0 and bs.main(common) == 0 and ba.main(common) == 0
    assert build_rivalry_notes.main(csv, str(data / 'current' / 'rivalry_notes.json'), str(root / 'schedule.json')) == 0
    assert build_round_hooks.main(csv, str(data / 'current'), str(root / 'roster.json'), get=_offline) == 0


def _offline(*a, **k):
    raise OSError('no network')


def test_builds_without_the_folder(root):
    """No `comp`, no `suproleague` key, no 2000s file: the builders that opt in write what they wrote before."""
    data = root / 'docs' / 'data'
    (data / 'series').mkdir(parents=True)
    (data / 'series' / f'{S}s.json').write_text('{}', encoding='utf-8')       # of a build that had the folder
    _run(root)
    written = {p.relative_to(data).as_posix(): p.read_bytes() for p in data.rglob('*.json')}
    assert {'series/index.json', 'clubs/index.json', 'season_pages/index.json', 'awards/index.json',
            'current/rivalry_notes.json', 'current/round_hooks.json', 'current/on_this_day.json'} <= set(written)
    assert not [n for n in written if f'{S}s.json' in n]
    for name, content in written.items():
        for mark in (b'"comp"', b'suproleague', b'"supro"', b'SuproLeague'):
            assert mark not in content, (name, mark)


@pytest.mark.parametrize('run', [
    lambda common, root: build_series.main(['--cache-dir', common[1], '--out', str(root / 'out')]),
    lambda common, root: bc.main(common), lambda common, root: bs.main(common), lambda common, root: ba.main(common),
    lambda common, root: build_rivalry_notes.load_games(str(root / 'data_cache' / 'player_games_*.csv')),
    lambda common, root: build_round_hooks.main(str(root / 'data_cache' / 'player_games_*.csv'), str(root / 'out'))],
    ids=['series', 'clubs', 'seasons', 'awards', 'rivalry_notes', 'round_hooks'])
def test_a_half_present_folder_stops_the_build(root, run, capsys):
    folder = root / 'data_cache' / suproleague.FOLDER
    folder.mkdir()
    (folder / 'games.json').write_text('[]', encoding='utf-8')
    common = ['--cache-dir', str(root / 'data_cache'), '--data-dir', str(root / 'out')]
    try:
        result = run(common, root)
    except ValueError as e:
        assert 'player_games.csv' in str(e)
    else:
        assert result == 1 and 'player_games.csv' in capsys.readouterr().err
    assert not (root / 'out').exists()


def test_a_club_gets_only_its_own_competitions_final():
    league = {S: {'winner': 'AAA'}, S + 1: {'winner': 'CCC'}}
    supro = {'winner': 'DDD'}
    assert bc._own_finals([{'season': S + 1}, {'season': S}], (league, supro)) == league
    assert bc._own_finals([{'season': S, 'comp': 'S'}], (league, supro)) == {S: supro, S + 1: {'winner': 'CCC'}}
    assert S not in bc._own_finals([{'season': S, 'comp': 'S'}], (league, None))


@pytest.mark.parametrize('code, kind, rival, other', [('PAN', 'final', 'TEL', 'VIR'), ('VIR', 'title', 'BAS', 'TEL')])
def test_the_2000_01_story_names_the_right_opponent(code, kind, rival, other):
    told = [f for f in _data('clubs', f'{code}.json')['story'] if f['season'] == S]
    # a story may drop a sentence as history grows; what it says of 2000-01 must be of the club's own competition
    assert all('{t:%s}' % other not in f['text'] for f in told)
    assert all('{t:%s}' % rival in f['text'] for f in told if f['kind'] == kind)
    if code == 'VIR':                                     # a title is always told
        assert [f['kind'] for f in told] == ['title']


# every published file: what the SuproLeague's data does not have is null there, never a zero
MISSING = ('pir', 'pm', 'plus_minus', 'st', 'starter', 'gs', 'fd', 'blk_against')


def _supro_objects(node, supro=False, season=False):
    """(the object or columnar row, its path is the SuproLeague's) for every one that is."""
    if isinstance(node, dict):
        supro = supro or node.get('comp') == 'S'
        season = season or node.get('season') == S
        code = node.get('gamecode', node.get('gc'))
        here = supro or (season and isinstance(code, int) and code > suproleague.AFTER)
        if here:
            yield node
        cols = node.get('cols')
        if isinstance(cols, list) and 'gc' in cols:
            yield from _supro_rows(node, season)
            return
        for key, value in node.items():
            yield from _supro_objects(value, here, season or key == str(S))
    elif isinstance(node, list):
        for value in node:
            yield from _supro_objects(value, supro, season)


def _supro_rows(node, season):
    """Rows of the columnar files: finder/{season}.json and teams (`data` by column or by row), players' game logs."""
    cols = node['cols']
    if 'data' in node:
        table = node['data']
        rows = zip(*table) if len(table) == len(cols) else table
        rows = list(rows) if season else []
    else:
        rows = node.get('seasons', {}).get(str(S), [])
    for row in rows:
        found = dict(zip(cols, row))
        if found['gc'] > suproleague.AFTER:
            yield found


def test_no_zero_for_missing():
    seen, files = 0, 0
    for folder, _, names in os.walk(DATA_DIR):
        for name in (n for n in names if n.endswith('.json')):
            path = os.path.join(folder, name)
            with open(path, encoding='utf-8') as f:
                text = f.read()
            # a file that holds one of the season's rows marks it, or is the season's, or has it under the key "2000"
            if '"comp"' not in text and f'"{S}"' not in text and name not in (f'{S}.json', f'{S}s.json'):
                continue
            for found in _supro_objects(json.loads(text), season=name in (f'{S}.json', f'{S}s.json')):
                seen += 1
                for key in MISSING:
                    # a list under such a key is a leaderboard, not a figure
                    assert found.get(key) is None or isinstance(found[key], list), (path, key, found[key])
                for key in ('min', 'sec'):
                    assert found.get(key) != 0, (path, key)
            files += 1
    assert seen > 8000, (seen, files)     # box rows twice (game log, Finder), teams and pages
