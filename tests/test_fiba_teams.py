"""FIBA's seasons on the club, season, series, awards, head-to-head and On this day data."""
import json

import pandas as pd
import pytest

import build_awards as ba
import build_clubs as bc
import build_rivalry_notes
import build_round_hooks
import build_seasons as bs
import build_series
import club_history
import fiba_seasons
import player_games
import rivalry_notes
import round_hooks
from page_data import DATA_DIR
from season_config import FIBA_SEASONS, FIRST_BOX_SEASON, season_label
from tests.test_fiba_players import OLD_ROWS, OLD_SEASON, PEOPLE, PLACEHOLDERS, _game, _old_row, _row, _write_fiba
from tests.test_supro_teams import _data, _offline, _run, root  # noqa: F401 - `root` is a fixture

CHAMPIONS = dict(zip(FIBA_SEASONS, ['PAR', 'LMG', 'JOV', 'MAD', 'PAN', 'OLY', 'VIR', 'ZAL', 'PAN']))
ONLY_FIBA = 17


def _clubs():
    return {r['c']: _data('clubs', f"{r['c']}.json") for r in _data('clubs', 'index.json')['clubs']}


def _team_season(code, season):
    return _data('clubs', code, f'{season}.json')


# ── the committed files (FIBA's seasons are over, so these numbers cannot move) ──

def test_nine_seasons_in_both_indexes():
    for name in ('season_pages', 'series'):
        index = _data(name, 'index.json')
        years = [r['season'] for r in index['seasons']]
        assert years == sorted(set(years), reverse=True) and set(FIBA_SEASONS) < set(years)
        assert {r['season']: r['champion'] for r in index['seasons'] if r['season'] in FIBA_SEASONS} == CHAMPIONS
        assert index['suproleague']['champion'] == 'TEL'
        for s in FIBA_SEASONS:
            assert _data(name, f'{s}.json')['season'] == s


def test_panathinaikos():
    pan = _data('clubs', 'PAN.json')
    won = [r['season'] for r in pan['seasons'] if r['finish'] == 'title' and r['season'] < 2025]
    assert len(won) == 7 and {1995, 1999} <= set(won)
    assert not {1996, 2000} & {e['year'] for e in pan['earlier']}
    for code, club in _clubs().items():
        counted = [r['season'] + 1 for r in club['seasons'] if r['finish'] == 'title']
        years = counted + [e['year'] for e in club['earlier']]
        assert len(years) == len(set(years)), code
        assert {e['year'] for e in club_history.earlier(code)} <= set(years), code


def test_seventeen_new_clubs():
    new = {c: club for c, club in _clubs().items() if all(r['season'] in FIBA_SEASONS for r in club['seasons'])}
    assert len(new) == ONLY_FIBA
    for code, club in new.items():
        for r in club['seasons']:
            assert _team_season(code, r['season'])['code'] == code
    guildford = next(c for c in new.values() if c['totals'] == {
        'seasons': 1, 'gp': 14, 'w': 0, 'l': 14, 'po': [0, 0], 'ff': 0, 'finals': 0, 'titles': 0})
    assert guildford['coaches'] == [] and guildford['seasons'][0]['coaches'] == []


def test_ulker_and_fenerbahce_in_1998():
    assert [r['season'] for r in _data('clubs', 'UKS.json')['seasons'] if r['season'] == 1998]
    assert [r['season'] for r in _data('clubs', 'ULK.json')['seasons'] if r['season'] == 1998]


def test_season_page_1999():
    page = _data('season_pages', '1999.json')
    assert (page['champion'], page['prev'], page['next']) == ('PAN', 1998, FIRST_BOX_SEASON)
    tables = page['standings']['RS']
    assert [len(t['rows']) for t in tables] == [6] * 4 and page['standings']['TS'] == []
    assert all(r['w'] + r['l'] == 16 for t in tables for r in t['rows'])
    assert [x['round'] for x in page['series']].count('r16') == 8
    assert [x['round'] for x in page['series']].count('qf') == 4
    assert page['final']['score'] == [73, 67] and page['final']['replay'] is False
    assert page['trend'] == {}
    assert page['leaders']['pir'] == page['leaders']['blk'] == page['leaders']['impact'] == []
    assert page['leaders']['pts'] and page['best_games']['pts'] and page['best_games']['pir'] == []
    assert page['format'] == {'r16': 'best_of_3', 'teams': 24, 'groups': 4, 'top16': False, 'playin': False,
                              'qf': 'best_of_3', 'final_four': True}
    assert [n['key'] for n in page['notes']] == ['fiba', 'fiba_missing', 'two_stages']
    assert page['summary']


def test_season_page_1991():
    page = _data('season_pages', '1991.json')
    assert page['prev'] is None and page['next'] == 1992
    assert [len(t['rows']) for t in page['standings']['RS']] == [8, 8]
    assert 'r16' not in page['format'] and 'r16' not in [x['round'] for x in page['series']]
    notes = {n['key']: n for n in page['notes']}
    assert notes['no_box'] == {'key': 'no_box', 'team': 'PAR', 'games': 2}
    assert [n['team'] for n in page['notes'] if n['key'] == 'incomplete'] == ['ARI', 'DHE']
    assert [n['why'] for n in page['notes'] if n['key'] == 'incomplete'] == [
        'FIBA has no figures for one of the club’s players',
        'FIBA has no figures for Marco de Waard, one of the club’s players']
    assert 'two_stages' not in notes


def test_season_2000_has_no_new_comparison():
    page = _data('season_pages', f'{FIRST_BOX_SEASON}.json')
    assert page['prev'] == FIRST_BOX_SEASON - 1
    assert page['trend'] and all(t['prev'] is None and t['diff'] is None for t in page['trend'].values())
    supro = _data('season_pages', f'{FIRST_BOX_SEASON}s.json')
    assert supro['prev'] is None and supro['next'] is None


def test_rosters_have_no_invented_zero():
    figures = ['pts', 'reb', 'ast', 'stl', 'tov', 'blk', 'pir']
    games = fiba_seasons.load('data_cache')
    have = games.groupby(['season', 'team', 'player_id'])[figures].count()
    total = games.groupby(['season', 'team', 'player_id'])[figures].sum()
    checked = 0
    for code, club in _clubs().items():
        for r in club['seasons']:
            if r['season'] not in FIBA_SEASONS:
                continue
            for p in _team_season(code, r['season'])['roster']:
                key = (r['season'], code, p['code'])
                assert p['blk'] is None and p['pir'] is None and p['gs'] is None
                for k in figures:
                    assert p[k] == (int(total.at[key, k]) if have.at[key, k] else None), (key, k)
                    partial = 0 < have.at[key, k] < p['gp']
                    assert p.get('have', {}).get(k) == (have.at[key, k] if partial else None), (key, k)
                checked += 1
    assert checked > 2000


def test_club_leaders_are_the_sums_of_the_games():
    early = fiba_seasons.load('data_cache')
    mad = _data('clubs', 'MAD.json')
    old = early[early['team'] == 'MAD'].groupby('player_id')[['pts', 'reb', 'ast']].sum()
    later = pd.concat([pd.read_csv(f'data_cache/player_games_{r["season"]}.csv', dtype=player_games.DTYPES)
                       for r in mad['seasons'] if r['season'] >= FIRST_BOX_SEASON and r['season'] < 2025])
    later = later[later['team'] == 'MAD'].groupby('player_id')[['pts', 'reb', 'ast']].sum()
    for stat in ('pts', 'reb', 'ast'):
        for row in mad['leaders'][stat]:
            if row['l'] < 2025:
                want = sum(t.at[row['code'], stat] for t in (old, later) if row['code'] in t.index)
                assert row['v'] == want, (stat, row['code'])


def test_a_club_season_with_an_empty_log_says_why():
    row = _team_season('BAR', 1996)
    assert 'Ramon Rivas' in row['row']['incomplete']
    assert all(s['v'] is None for s in row['stats'].values())
    assert 'incomplete' not in _team_season('OLY', 1996)['row']


def test_the_final_four_and_round_of_16_of_a_club():
    oly = _team_season('OLY', 1996)
    assert oly['series'][0].startswith('r') and oly['series'][-1] == 'final'
    assert [g['replay'] for g in oly['games']] == [False] * len(oly['games'])


def test_partizan_counts_the_games_without_a_box_score():
    par = _team_season('PAR', 1991)
    blank = fiba_seasons.load('data_cache', placeholders=True)
    blank = blank[blank['player_id'].isna() & (blank['team'] == 'PAR')]
    assert len(blank) == 2
    assert set(blank['gamecode']) <= {g['gc'] for g in par['games']}
    assert par['row']['gp'] == len(par['games'])
    assert max(p['gp'] for p in par['roster']) <= par['row']['gp'] - 2


def test_season_leaders_of_the_nine_have_the_games_in_the_figure():
    for season in FIBA_SEASONS:
        page = _data('season_pages', f'{season}.json')
        for stat, rows in page['leaders'].items():
            for r in rows:
                assert r.get('have', {}).get(stat, r['gp']) >= page['min_gp'], (season, stat, r['name'])


def test_player_titles_include_the_nine():
    index = _data('awards', 'index.json')
    assert index['numbers_from'] == FIBA_SEASONS[0]
    for s, champion in CHAMPIONS.items():
        winners = {c for c, won in index['titles'].items() if [s, champion] in won}
        roster = _team_season(champion, s)['roster']
        # a player who also played for another club that season counts only if the champion was the last one
        assert {p['code'] for p in roster if not p['shared']} <= winners <= {p['code'] for p in roster}, s
        assert winners <= set(index['names']), s
    for won in index['titles'].values():
        assert won == sorted(won, key=lambda t: t[0])


def test_on_this_day_and_hooks_reach_back():
    days = _data('current', 'on_this_day.json').values()
    old = [g for d in days for g in d['games'] if g['season'] in FIBA_SEASONS]
    assert old and all(g['pir'] is None and 'comp' not in g for g in old)
    assert _data('current', 'rivalry_notes.json')['since'] == '1991-92'
    hooks = _data('current', 'round_hooks.json')       # a season without games yet has the empty shape, without `since`
    assert hooks.get('since') == (FIBA_SEASONS[0] if hooks['phase'] else None)


# ── made-up data ─────────────────────────────────────────────────────────────

def _made_up(folder, old):
    cache = folder / 'cache'
    cache.mkdir(parents=True)
    league = [_row(), _row(player_id='P2', player_name='ROE, RICHARD', team='BAR', opp='PAN', home=False, won=False,
                           team_pts=70, opp_pts=80)]
    pd.DataFrame(league, columns=player_games.COLUMNS).to_csv(cache / f'player_games_{FIRST_BOX_SEASON}.csv',
                                                              index=False)
    if old:
        _write_fiba(cache, OLD_ROWS + PLACEHOLDERS, PEOPLE, [_game(1), _game(2, 'BAR', 'PAN'), _game(3)])
    return str(cache / 'player_games_*.csv')


@pytest.mark.parametrize('old, first, meetings', [(True, OLD_SEASON, 3), (False, FIRST_BOX_SEASON, 1)])
def test_since_follows_the_data(tmp_path, monkeypatch, old, first, meetings):
    since = season_label(first)
    for module in (build_rivalry_notes, build_round_hooks):
        monkeypatch.setattr(module, 'BOX_SEASONS', [FIRST_BOX_SEASON])
        monkeypatch.setattr(module, 'CURRENT_SEASON', FIRST_BOX_SEASON)
    monkeypatch.setattr(build_round_hooks, 'fetch_birthdays', lambda *a, **k: [])
    csv = _made_up(tmp_path, old)
    schedule = tmp_path / 'schedule.json'
    schedule.write_text('[]', encoding='utf-8')
    assert build_rivalry_notes.main(csv, str(tmp_path / 'notes.json'), str(schedule)) == 0
    assert build_round_hooks.main(csv, str(tmp_path / 'out'), str(tmp_path / 'roster.json'), get=_offline) == 0
    notes = json.loads((tmp_path / 'notes.json').read_text(encoding='utf-8'))
    pair = notes['pairs']['BAR-PAN']
    assert (notes['since'], pair['meetings']) == (since, meetings)
    text = ' '.join(f['text'] for f in pair['facts'])
    assert f'since {since}' in text
    hooks = json.loads((tmp_path / 'out' / 'round_hooks.json').read_text(encoding='utf-8'))
    assert hooks.get('since') == (first if old else None)


def test_a_player_of_the_first_season_may_have_older_games():
    early = pd.DataFrame({'season': [FIRST_BOX_SEASON]})
    assert rivalry_notes._may_predate_data(early)
    with rivalry_notes.data_from(pd.DataFrame({'season': [FIBA_SEASONS[0], FIRST_BOX_SEASON]})):
        assert not rivalry_notes._may_predate_data(early)
        assert rivalry_notes._may_predate_data(pd.DataFrame({'season': [FIBA_SEASONS[0]]}))
    assert rivalry_notes._may_predate_data(early)


def test_no_record_of_a_shot_count_is_claimed_over_a_game_with_an_unknown_one():
    def game(season, gc, team, opp, won, fg3a, pts=80):
        return _old_row(season=season, gamecode=gc, date=f'{season}-11-{gc:02d}', team=team, opp=opp, won=won,
                        home=won, team_pts=pts if won else 70, opp_pts=70 if won else pts, fg3a=fg3a, fg3m=fg3a,
                        pts=pts if won else 70, player_id=team)

    def facts(first_fg3a):
        rows = [r for gc in range(1, 7)
                for r in (game(OLD_SEASON, gc, 'PAN', 'BAR', True, first_fg3a if gc == 1 else 5),
                          game(OLD_SEASON, gc, 'BAR', 'PAN', False, 4))]
        rows += [game(FIRST_BOX_SEASON, 1, 'PAN', 'BAR', True, 30, 90), game(FIRST_BOX_SEASON, 1, 'BAR', 'PAN', False, 4)]
        games = pd.DataFrame(rows, columns=player_games.COLUMNS)
        found = rivalry_notes._team_record_facts(rivalry_notes.meetings(games, 'BAR', 'PAN'), games, 'BAR', 'PAN')
        return ' '.join(f['text'] for f in found)

    assert '30 three-point attempts' in facts(6)
    assert 'three-point' not in facts(None)


def test_an_on_this_day_game_of_the_nineties_has_no_pir_and_may_lack_a_figure():
    games = pd.DataFrame([_old_row(pts=27, reb=None, date='1995-05-13'),
                          _row(date='2003-05-13', player_id='B', pts=10, pir=30)], columns=player_games.COLUMNS)
    found = round_hooks.on_this_day(games, [])['05-13']['games']
    assert [(g['player_id'], g['pir'], g['reb']) for g in found] == [('B', 30, 3), ('P1', None, None)]


def test_builds_without_the_folder(root):  # noqa: F811
    data = root / 'docs' / 'data'
    for name in ('series', 'season_pages'):
        (data / name).mkdir(parents=True)
        (data / name / f'{FIBA_SEASONS[0]}.json').write_text('{}', encoding='utf-8')      # of a build with the folder
    _run(root)
    for path in data.rglob('*.json'):
        text = path.read_text(encoding='utf-8')
        assert not path.name.startswith(str(FIBA_SEASONS[0])), path
        for mark in ('"incomplete"', '"have"', '"since":1', '"no_box"', 'FIBA', '1991'):
            assert mark not in text, (path.name, mark)


@pytest.mark.parametrize('run', [
    lambda common, root: build_series.main(['--cache-dir', common[1], '--out', str(root / 'out')]),
    lambda common, root: bc.main(common), lambda common, root: bs.main(common), lambda common, root: ba.main(common),
    lambda common, root: build_rivalry_notes.load_games(str(root / 'data_cache' / 'player_games_*.csv')),
    lambda common, root: build_round_hooks.main(str(root / 'data_cache' / 'player_games_*.csv'), str(root / 'out'))],
    ids=['series', 'clubs', 'seasons', 'awards', 'rivalry_notes', 'round_hooks'])
def test_a_half_present_folder_stops_every_builder(root, run, capsys):  # noqa: F811
    folder = root / 'data_cache' / fiba_seasons.FOLDER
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


def test_a_single_supro_series_is_named_by_its_season_when_the_data_is_older():
    from tests.test_rivalry_notes import by_type, facts_for, frame, game, supro_game
    po = [supro_game(i, f'2001-04-0{i}', 'AAA', 'BBB', 80, 70, phase='PO') for i in (1, 2)]
    games = frame(game(1, '1996-01-01', 'AAA', 'BBB', 80, 70, season=1995), *po)
    with rivalry_notes.data_from(games):
        text = by_type(facts_for(games), 'big_games')['text']
    assert f"since {season_label(1995)}, in the {season_label(2000)} SuproLeague (" in text, text
