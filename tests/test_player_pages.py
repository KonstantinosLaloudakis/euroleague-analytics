import copy
import json
from pathlib import Path

import pandas as pd
import pytest

import coach_pages
import player_games
from fetch_player_career_stats import career_summary
from player_pages import (
    FINDER_COLS, FINDER_TEAM_COLS, GAME_COLS, box_season_row, fill_gaps, find_aliases, finder_season,
    finder_team_season, game_file, season_mismatches,
)
from season_config import COMPLETED_SEASONS

ROOT = Path(__file__).resolve().parent.parent


def _g(**kw):
    base = dict(season=2008, gamecode=1, date='2008-10-20', phase='RS', round=1, team='IST', opp='BAR',
                home=True, won=True, team_pts=80, opp_pts=70, player_id='P1', player_name='DOE, JOHN',
                starter=True, minutes=20.5, pts=10, fg2m=3, fg2a=4, fg3m=0, fg3a=0, ftm=1, fta=2, oreb=1,
                dreb=2, reb=3, ast=2, stl=1, tov=1, blk=0, blk_against=0, pf=2, fd=1, pir=12, plus_minus=5)
    base.update(kw)
    return base


def _df(*rows):
    return pd.DataFrame([_g(**r) for r in rows], columns=player_games.COLUMNS)


NAMES = {'IST': 'Istanbul', 'LIE': 'Liege'}


def test_career_summary_matches_previous_inline_result():
    def s(sc, gp, ppg, apg, rpg, spg, m2, a2):
        return dict(season_code=sc, gp=gp, ppg=ppg, rpg=rpg, oreb=1.0, dreb=2.0, apg=apg, spg=spg, bpg=0.5,
                    tpg=1.0, fg2_pct=None, fg3_pct=None, ft_pct=None, pir=10.0, fg2_made=m2, fg2_att=a2,
                    fg3_made=1.0, fg3_att=0.0, ft_made=None, ft_att=None)
    seasons = [s('E2009', 10, 10.0, 2.0, 4.0, 1.0, 3.0, 6.0), s('E2008', 20, 20.0, 4.0, 5.0, 0.5, 5.0, 8.0)]
    c = career_summary(seasons)
    assert c['gp'] == 30
    assert c['total_pts'] == 500.0 and c['total_ast'] == 100.0
    assert c['total_reb'] == 140.0 and c['total_stl'] == 20.0
    assert c['ppg'] == 16.7 and c['apg'] == 3.3 and c['rpg'] == 4.7 and c['spg'] == 0.7
    assert c['fg2_pct'] == round((30 + 100) / (60 + 160) * 100, 1)
    assert c['fg3_pct'] is None and c['ft_pct'] is None


def _api_row(season, gp, ppg, **kw):
    row = dict.fromkeys(('rpg', 'oreb', 'dreb', 'apg', 'spg', 'bpg', 'tpg', 'pir', 'fg2_pct', 'fg3_pct', 'ft_pct', 'fg2_made',
                         'fg2_att', 'fg3_made', 'fg3_att', 'ft_made', 'ft_att'), 1.0)
    return {**row, 'season': f'{season}-0', 'season_code': f'E{season}', 'team_code': 'IST', 'team_name': 'Istanbul',
            'gp': gp, 'ppg': ppg, **kw}


def test_a_league_row_gets_the_exact_totals_of_its_games_and_keeps_its_averages():
    games = _df(*[dict(player_id='AAA', season=2024, gamecode=n, pts=11 if n == 1 else 10) for n in range(1, 4)])
    api = _api_row(2024, 3, 10.3)
    players = {'AAA': {'name': 'A', 'seasons': [api], 'career': {}}}
    out, report = fill_gaps(players, games, {2024: NAMES})
    row = out['AAA']['seasons'][0]
    assert row['tot']['ppg'] == 31 and out['AAA']['career']['total_pts'] == 31        # not 30.9
    assert {k: v for k, v in row.items() if k != 'tot'} == api and report == []
    assert 'tot' not in players['AAA']['seasons'][0]        # the input stays as it was


def test_old_totals_of_a_league_row_are_replaced_and_a_season_without_games_keeps_its_average():
    games = _df(dict(player_id='AAA', season=2024, gamecode=1, pts=12))
    seasons = [_api_row(2024, 1, 12.0, tot={'ppg': 5}), _api_row(2023, 10, 4.0)]
    out, _ = fill_gaps({'AAA': {'name': 'A', 'seasons': seasons, 'career': {}}}, games, {2024: NAMES})
    assert out['AAA']['seasons'][0]['tot']['ppg'] == 12 and 'tot' not in out['AAA']['seasons'][1]
    assert out['AAA']['career']['total_pts'] == 52


def test_career_percentages_of_a_league_row_come_from_its_games_not_its_rounded_averages():
    games = _df(dict(player_id='AAA', season=2024, gamecode=1, fg3m=1, fg3a=1),
                dict(player_id='AAA', season=2024, gamecode=2, fg3m=2, fg3a=6))
    api = _api_row(2024, 2, 10.0, fg3_made=1.5, fg3_att=1.8, fg3_pct=83.6)
    out, _ = fill_gaps({'AAA': {'name': 'A', 'seasons': [api], 'career': {}}}, games, {2024: NAMES})
    row = out['AAA']['seasons'][0]
    assert (row['tot']['fg3_made'], row['tot']['fg3_att']) == (3, 7)
    assert (row['tot']['fg2_made'], row['tot']['fg2_att'], row['tot']['ft_made'], row['tot']['ft_att']) == (6, 8, 2, 4)
    assert out['AAA']['career']['fg3_pct'] == 42.9        # not 83.3
    assert (row['fg3_pct'], row['fg3_made'], row['fg3_att']) == (83.6, 1.5, 1.8)        # the season row stays


def test_a_row_without_exact_totals_still_adds_its_average_times_games():
    exact = _api_row(2024, 2, 10.0, fg2_made=9.0, fg2_att=9.0, tot={'fg2_made': 3, 'fg2_att': 7})
    rounded = _api_row(2023, 10, 4.0, fg2_made=2.0, fg2_att=3.0)
    assert career_summary([exact, rounded])['fg2_pct'] == round((3 + 20) / (7 + 30) * 100, 1)


def test_no_attempts_give_no_career_percentage():
    games = _df(dict(player_id='AAA', season=2024, fg3m=0, fg3a=0))
    row = box_season_row(games, 2024, NAMES)
    assert (row['tot']['fg3_att'], career_summary([row])['fg3_pct']) == (0, None)


def test_published_career_percentages_are_those_of_the_published_games():
    data = ROOT / 'docs' / 'data'
    players = json.loads((data / 'current' / 'player_career_stats.json').read_text(encoding='utf-8'))['players']
    wrong, exact = [], 0
    for code, player in players.items():
        if not all('tot' in s for s in player['seasons']):
            continue
        exact += 1
        log = json.loads((data / 'players' / f'{code}.json').read_text(encoding='utf-8'))
        games = [g for rows in log['seasons'].values() for g in rows]
        for kind in ('fg2', 'fg3', 'ft'):
            made, att = (sum(g[i] or 0 for g in games) for i in (log['cols'].index(f'{kind}{c}') for c in 'ma'))
            want = round(made / att * 100, 1) if att else None
            if player['career'][f'{kind}_pct'] != want:
                wrong.append((code, kind, player['career'][f'{kind}_pct'], want))
    assert wrong == []
    assert exact > 0.99 * len(players)


def _six_and_seven_games():
    """29 points in 6 games and 34 in 7: the rows say 4.8 and 4.9, which would weigh to 4.9; 63 in 13 is 4.8."""
    return _df(*[dict(player_id='AAA', season=season, gamecode=n, pts=4 if n == 1 else 5, pir=4 if n == 1 else 5)
                 for season, games in ((2023, 6), (2024, 7)) for n in range(1, games + 1)])


def test_career_averages_of_league_rows_come_from_the_games_not_the_rounded_averages():
    seasons = [_api_row(2024, 7, 4.9, pir=4.9), _api_row(2023, 6, 4.8, pir=4.8)]
    out, _ = fill_gaps({'AAA': {'name': 'A', 'seasons': seasons, 'career': {}}}, _six_and_seven_games(), {})
    career = out['AAA']['career']
    assert (career['ppg'], career['pir']) == (4.8, 4.8)
    assert career['ppg'] == round(career['total_pts'] / career['gp'], 1)
    assert [(s['ppg'], s['pir']) for s in out['AAA']['seasons']] == [(4.9, 4.9), (4.8, 4.8)]        # the rows stay
    assert career['rpg'] == 3.0 and out['AAA']['seasons'][0]['tot']['rpg'] == 21        # the row says 1.0


def test_career_averages_mix_rows_with_and_without_exact_totals():
    exact = _api_row(2024, 3, 10.3, oreb=1.0, tot={'ppg': 31, 'oreb': 9})
    rounded = _api_row(2023, 10, 4.0, oreb=2.0)
    career = career_summary([exact, rounded])
    assert (career['ppg'], career['oreb']) == (5.5, 2.2)        # 29 / 13; the averages alone give 1.8


def _league_row_with_box_games(league_gp, pts, **kw):
    games = _df(*[dict(player_id='AAA', season=2024, gamecode=n, pts=p, **kw) for n, p in enumerate(pts, 1)])
    players = {'AAA': {'name': 'A', 'seasons': [_api_row(2024, league_gp, 10.0)], 'career': {}}}
    return fill_gaps(players, games, {})[0]


@pytest.mark.parametrize('league_gp, pts', [(1, (10, 20)),           # the league's figures lag a game
                                            (3, (10, 20))])          # it counts a game the box scores lack
def test_a_sum_is_divided_by_the_box_games_it_covers_and_gp_stays_the_leagues(league_gp, pts):
    player = _league_row_with_box_games(league_gp, pts)['AAA']
    row = player['seasons'][0]
    assert (row['tot_gp'], row['gp'], row['ppg']) == (2, league_gp, 10.0)
    assert (player['career']['gp'], player['career']['ppg']) == (league_gp, 15.0)


def test_the_box_game_count_goes_when_the_league_has_caught_up():
    lagging = _league_row_with_box_games(1, (10, 20))
    lagging['AAA']['seasons'][0]['gp'] = 2
    games = _df(dict(player_id='AAA', season=2024, gamecode=1), dict(player_id='AAA', season=2024, gamecode=2))
    player = fill_gaps(lagging, games, {})[0]['AAA']
    assert 'tot_gp' not in player['seasons'][0] and player['career']['ppg'] == 10.0


def test_a_season_the_league_has_no_row_for_is_divided_as_before():
    out, _ = fill_gaps({}, _df(dict(player_id='AAA', season=2024, pts=10),
                               dict(player_id='AAA', season=2024, gamecode=2, pts=20)), {})
    assert 'tot_gp' not in out['AAA']['seasons'][0] and out['AAA']['career']['ppg'] == 15.0


def test_records_count_the_leagues_games_for_a_row_with_another_box_count():
    from player_pages import records_rankings
    games = _df(*[dict(player_id='AAA', season=2024, gamecode=n, stl=None if n == 1 else 1) for n in range(1, 22)])
    row = _api_row(2024, 20, 10.0, spg=1.0)
    players = fill_gaps({'AAA': {'name': 'A', 'seasons': [row], 'career': {}}}, games, {})[0]
    assert players['AAA']['seasons'][0]['have'] == {'spg': 20}
    assert (players['AAA']['career']['gp'], players['AAA']['career']['spg']) == (20, 1.0)
    lists = records_rankings(players)
    assert lists['career']['0']['defense']['avg'] == [['AAA', 1.0, 19]]        # one of the league's 20 lacks it
    assert lists['season']['defense'][0][4] == 19
    whole = fill_gaps({'AAA': {'name': 'A', 'seasons': [_api_row(2024, 20, 10.0)], 'career': {}}},
                      _df(*[dict(player_id='AAA', season=2024, gamecode=n) for n in range(1, 22)]), {})[0]
    assert records_rankings(whole)['career']['0']['scoring']['avg'] == [['AAA', 10.0]]        # no third value


def test_a_league_row_says_when_its_box_scores_miss_a_figure():
    games = _df(dict(player_id='AAA', season=2024, gamecode=1, reb=5),
                dict(player_id='AAA', season=2024, gamecode=2, reb=None))
    players = {'AAA': {'name': 'A', 'seasons': [_api_row(2024, 2, 10.0, rpg=4.9)], 'career': {}}}
    out, _ = fill_gaps(players, games, {})
    row = out['AAA']['seasons'][0]
    assert (row['have'], row['rpg'], out['AAA']['career']['rpg']) == ({'rpg': 1}, 4.9, 5.0)        # not 2.5
    again, _ = fill_gaps(out, _df(dict(player_id='AAA', season=2024, gamecode=1),
                                  dict(player_id='AAA', season=2024, gamecode=2)), {})
    assert 'have' not in again['AAA']['seasons'][0]        # the corrected box scores take it away


def test_published_career_averages_are_the_published_games_divided_by_their_number():
    data = ROOT / 'docs' / 'data'
    players = json.loads((data / 'current' / 'player_career_stats.json').read_text(encoding='utf-8'))['players']
    columns = {'ppg': 'pts', 'rpg': 'reb', 'oreb': 'oreb', 'dreb': 'dreb', 'apg': 'ast', 'spg': 'stl', 'bpg': 'blk',
               'tpg': 'tov', 'pir': 'pir'}
    wrong = []
    for code, player in players.items():
        log = json.loads((data / 'players' / f'{code}.json').read_text(encoding='utf-8'))
        games = [g for rows in log['seasons'].values() for g in rows]
        for key, col in columns.items():
            have = [g[log['cols'].index(col)] for g in games if g[log['cols'].index(col)] is not None]
            want = round(sum(have) / len(have), 1) if have else None
            if player['career'][key] != want:
                wrong.append((code, key, player['career'][key], want))
    assert wrong == []


def test_published_career_totals_are_the_sums_of_the_published_games():
    data = Path(__file__).resolve().parents[1] / 'docs' / 'data'
    players = json.loads((data / 'current' / 'player_career_stats.json').read_text(encoding='utf-8'))['players']
    wrong = []
    for code, player in players.items():
        log = json.loads((data / 'players' / f'{code}.json').read_text(encoding='utf-8'))
        games = [g for rows in log['seasons'].values() for g in rows]
        for total, col in (('total_pts', 'pts'), ('total_reb', 'reb'), ('total_ast', 'ast'), ('total_stl', 'stl')):
            i = log['cols'].index(col)
            have = [g[i] for g in games if g[i] is not None]
            if player['career'][total] != (sum(have) if have else None):
                wrong.append((code, total, player['career'][total], sum(have)))
    assert wrong == []


def test_the_career_2p_card_says_makes_over_attempts_not_gp_weighted():
    js = (ROOT / 'docs' / 'records.js').read_text(encoding='utf-8')
    card = next(line for line in js.splitlines() if "key: 'efficiency'" in line)
    assert "avgLabel: 'Career Avg 2P%', avgSub: 'All makes ÷ all attempts'" in card


def test_no_text_says_career_figures_are_gp_weighted():
    for page in ('records.js', 'about.html'):
        text = (ROOT / 'docs' / page).read_text(encoding='utf-8')
        assert 'GP-weighted' not in text and 'season&rsquo;s average by its games' not in text, page


def test_box_season_row_basic():
    df = _df({'pts': 10, 'fg2m': 3, 'fg2a': 4}, {'gamecode': 2, 'date': '2008-10-27', 'pts': 20,
                                                  'fg2m': 1, 'fg2a': 2})
    r = box_season_row(df, 2008, NAMES)
    assert r['gp'] == 2 and r['ppg'] == 15.0
    assert r['fg2_made'] == 2.0 and r['fg2_att'] == 3.0 and r['fg2_pct'] == 66.7
    assert r['season'] == '2008-09' and r['season_code'] == 'E2008' and r['source'] == 'box'


def test_box_season_row_traded():
    df = _df({}, {'gamecode': 2, 'date': '2008-10-27', 'team': 'LIE'})
    r = box_season_row(df, 2008, NAMES)
    assert r['team_code'] == 'IST;LIE' and r['team_name'] == 'Istanbul / Liege' and r['gp'] == 2


def test_box_season_row_zero_attempts():
    r = box_season_row(_df({}), 2008, NAMES)
    assert r['fg3_pct'] is None and r['fg3_att'] == 0.0


def _career_player():
    api = dict(season='2009-10', season_code='E2009', team_code='IST', team_name='Istanbul', gp=10, ppg=8.0,
               rpg=2.0, oreb=1.0, dreb=1.0, apg=1.0, spg=0.5, bpg=0.1, tpg=1.0, fg2_pct=50.0, fg3_pct=None,
               ft_pct=75.0, pir=7.0, fg2_made=2.0, fg2_att=4.0, fg3_made=0.0, fg3_att=0.0, ft_made=1.5,
               ft_att=2.0)
    return {'P1': {'name': 'DOE, JOHN', 'image': 'x', 'position': '', 'nationality': '', 'seasons': [api],
                   'career': career_summary([api])}}


def _two_seasons():
    return _df({}, {'gamecode': 2, 'date': '2008-10-27'},
               {'season': 2009, 'gamecode': 3, 'date': '2009-10-20'})


def test_fill_gaps_adds_only_missing_season():
    players = _career_player()
    api_row = copy.deepcopy(players['P1']['seasons'][0])
    out, report = fill_gaps(players, _two_seasons(), {2008: NAMES, 2009: NAMES})
    seasons = out['P1']['seasons']
    assert [s['season_code'] for s in seasons] == ['E2009', 'E2008']
    added = {k: seasons[0].pop(k) for k in ('tot', 'tot_gp')}
    assert seasons[0] == api_row and added['tot_gp'] == 1        # only what its box scores say is added
    assert seasons[1]['source'] == 'box' and seasons[1]['gp'] == 2
    assert out['P1']['career']['gp'] == 12
    assert report == [{'code': 'P1', 'season': 'E2008'}]


def test_fill_gaps_new_player():
    out, report = fill_gaps({}, _df({}), {2008: NAMES})
    p = out['P1']
    assert p['image'] is None and p['position'] == '' and len(p['seasons']) == 1
    assert p['name'] == 'DOE, JOHN' and p['career']['gp'] == 1
    assert report == [{'code': 'P1', 'season': 'E2008'}]


def test_fill_gaps_does_not_mutate_input():
    players = _career_player()
    before = copy.deepcopy(players)
    fill_gaps(players, _two_seasons(), {})
    assert players == before


def test_fill_gaps_idempotent():
    once, _ = fill_gaps(_career_player(), _two_seasons(), {2008: NAMES})
    twice, report = fill_gaps(once, _two_seasons(), {2008: NAMES})
    assert twice == once and report == []


def test_find_aliases():
    career = {'THY': {'name': 'MILOSEVIC, STRAHINJA'}, 'P1': {'name': 'DOE, JOHN'}}
    box = {'TGY': 'MILOŠEVIĆ, STRAHINJA', 'P1': 'MILOSEVIC, STRAHINJA', 'ZZZ': 'NOBODY, X'}
    assert find_aliases(box, career) == {'TGY': 'THY'}


def test_game_file_shape():
    df = _df({'gamecode': 5, 'date': '2008-11-01', 'minutes': 20.456, 'won': False},
             {'gamecode': 2, 'date': '2008-10-20'},
             {'season': 2009, 'gamecode': 9, 'date': '2009-10-20'},
             {'player_id': 'P2', 'gamecode': 3})
    f = game_file('P1', df)
    assert f['code'] == 'P1' and f['cols'] == GAME_COLS
    assert list(f['seasons']) == ['2008', '2009']
    rows = f['seasons']['2008']
    assert [r[0] for r in rows] == [2, 5]
    r = dict(zip(GAME_COLS, rows[1]))
    assert r['home'] == 1 and r['won'] == 0 and r['st'] == 1 and r['min'] == 20.46 and r['pm'] == 5


def test_find_aliases_keeps_namesakes_apart():
    career = {'LRU': {'name': 'SIMONOVIC, MARKO', 'seasons': []}}
    assert find_aliases({'012711': 'SIMONOVIC, MARKO'}, career) == {}


def test_find_aliases_skips_name_colliding_between_career_players():
    career = {'A': {'name': 'SMITH, JOHN'}, 'B': {'name': 'Smith, John'}}
    assert find_aliases({'X': 'SMITH, JOHN'}, career) == {}


def test_season_mismatches_matching_and_mismatching():
    # P1 plays 2 games in 2008: pts 10 and 10 -> ppg 10.0, rpg 3.0, apg 2.0
    games = _df({}, {'gamecode': 2, 'date': '2008-10-27'},
                {'player_id': 'P2', 'player_name': 'ROE, RICHARD'},
                {'player_id': 'P3', 'player_name': 'NEW, NINA'})

    def api(gp, ppg, rpg, apg):
        return {'name': 'X', 'seasons': [dict(season_code='E2008', gp=gp, ppg=ppg, rpg=rpg, apg=apg)]}
    players = {'P1': api(2, 10.05, 3.0, 2.0), 'P2': api(1, 14.0, 3.0, 2.0)}
    out = season_mismatches(games, players)
    assert [(m['code'], m['field']) for m in out] == [('P2', 'ppg')]
    assert out[0]['box'] == 10.0 and out[0]['api'] == 14.0 and out[0]['diff'] == 4.0
    players['P1'] = api(3, 10.0, 3.0, 2.0)
    assert [(m['code'], m['field']) for m in season_mismatches(games, players)] == [
        ('P1', 'gp'), ('P2', 'ppg')]


def test_finder_season_is_column_major_and_ordered():
    sg = _df(dict(player_id='B', gamecode=2, date='2008-10-21', minutes=20.5),
             dict(player_id='A', gamecode=2, date='2008-10-21', minutes=30.0),
             dict(player_id='C', gamecode=1, date='2008-10-20', minutes=0.99))
    f = finder_season(2008, sg)
    assert f['season'] == 2008 and f['cols'] == FINDER_COLS
    assert len(f['data']) == len(FINDER_COLS)
    assert all(len(col) == 3 for col in f['data'])
    p = f['data'][FINDER_COLS.index('p')]
    assert p == ['C', 'A', 'B']                     # date, then gamecode, then team, then code
    sec = f['data'][FINDER_COLS.index('sec')]
    assert sec == [59, 1800, 1230] and all(isinstance(s, int) for s in sec)
    home = f['data'][FINDER_COLS.index('home')]
    assert set(home) <= {0, 1}


def _rec_player(name, gp, seasons, **career):
    return {'name': name, 'seasons': seasons, 'career': {'gp': gp, **career}}


def _rec_season(season, gp, **vals):
    return {'season': season, 'team_code': 'OLY', 'team_name': 'Olympiacos', 'gp': gp, **vals}


def test_records_rankings_filters_rounding_and_players():
    from player_pages import records_rankings
    players = {
        'A': _rec_player('A, A', 120, [_rec_season('2020-21', 30, ppg=20.0, pir=18.0)],
                         total_pts=2400.5, ppg=20.0, pir=18.0),
        'B': _rec_player('B, B', 60, [_rec_season('2021-22', 14, ppg=30.0)], total_pts=1000.4, ppg=16.7),
        'C': _rec_player('C, C', 0, [], total_pts=None),
    }
    r = records_rankings(players)
    assert r['min_gp_options'] == [0, 50, 100, 200]
    # Totals round halves up like Math.round; PIR is not rounded.
    assert r['career']['0']['scoring']['career'] == [['A', 2401], ['B', 1000]]
    assert r['career']['100']['scoring']['career'] == [['A', 2401]]
    assert r['career']['200']['scoring']['career'] == []
    assert r['career']['0']['efficiency']['career'] == [['A', 18.0]]
    # Seasons need 15+ GP: B's 14-game season is out.
    assert r['season']['scoring'] == [['A', '2020-21', 'OLY', 'Olympiacos', 30, 20.0]]
    # Players are only those listed somewhere: [name, seasons, career GP].
    assert r['players'] == {'A': ['A, A', 1, 120], 'B': ['B, B', 1, 60]}


def test_records_rankings_ties_follow_javascript_key_order():
    from player_pages import records_rankings
    # JSON.parse puts integer-like keys first (ascending), then the rest in file order; a stable sort keeps that.
    players = {'Z': _rec_player('Z, Z', 100, [], ppg=10.0), '7': _rec_player('S, S', 100, [], ppg=10.0),
               '3': _rec_player('T, T', 100, [], ppg=10.0), 'X': _rec_player('X, X', 100, [], ppg=10.0)}
    assert [c for c, _ in records_rankings(players)['career']['0']['scoring']['avg']] == ['3', '7', 'Z', 'X']


def _summed(name, games=25, **sums):
    """A career of one season with exact sums behind the averages, its career block made as the build makes it."""
    keys = ('ppg', 'rpg', 'apg', 'spg', 'pir', 'fg2_made', 'fg2_att')
    row = dict.fromkeys(('oreb', 'dreb', 'bpg', 'tpg', 'fg2_pct', 'fg3_pct', 'ft_pct', 'fg3_made', 'fg3_att',
                         'ft_made', 'ft_att'))
    row.update(_rec_season('2020-21', games, **{k: 1.0 for k in keys}), tot={k: sums.get(k, games) for k in keys})
    return {'name': name, 'seasons': [row], 'career': career_summary([row])}


def test_record_averages_are_ranked_by_their_exact_values_not_the_shown_ones():
    from player_pages import records_rankings
    low = dict(ppg=249, rpg=249, apg=249, spg=249, pir=249, fg2_made=2499, fg2_att=5000)       # shown 10.0 and 50.0
    high = dict(ppg=251, rpg=251, apg=251, spg=251, pir=251, fg2_made=2501, fg2_att=5000)
    lists = records_rankings({'A': _summed('A', **low), 'B': _summed('B', **high)})['career']['0']
    for cat in ('scoring', 'playmaking', 'rebounding', 'defense'):
        assert [c for c, _ in lists[cat]['avg']] == ['B', 'A'], cat
    assert lists['efficiency']['avg'] == [['B', 50.0], ['A', 50.0]]        # 2P%: makes over attempts
    assert lists['efficiency']['career'] == [['B', 10.0], ['A', 10.0]]     # PIR


def test_record_averages_that_are_truly_equal_keep_the_code_order_and_the_cut_takes_the_higher():
    from player_pages import records_rankings
    same = records_rankings({'A': _summed('A', ppg=249), 'B': _summed('B', games=50, ppg=498)})
    assert [c for c, _ in same['career']['0']['scoring']['avg']] == ['A', 'B']
    players = {f'P{i:02d}': _summed(f'P{i}', ppg=500) for i in range(24)}
    players.update(Y=_summed('Y', ppg=249), Z=_summed('Z', ppg=251))        # both shown 10.0, one place left
    assert records_rankings(players)['career']['0']['scoring']['avg'][-1] == ['Z', 10.0]


def test_records_rankings_keeps_top_25():
    from player_pages import records_rankings
    players = {f'P{i:02d}': _rec_player(f'P{i}', 100, [], ppg=float(i)) for i in range(30)}
    avg = records_rankings(players)['career']['0']['scoring']['avg']
    assert len(avg) == 25 and avg[0] == ['P29', 29.0] and avg[-1] == ['P05', 5.0]


def _team_rows(gamecode=1, season=2008, minutes=(100.0, 100.0), teams=('IST', 'BAR'), date='2008-10-20'):
    """One game, two players a team; the home side scored 85, one point more than its players."""
    rows = []
    for team, opp, home, m in ((teams[0], teams[1], True, minutes[0]), (teams[1], teams[0], False, minutes[1])):
        for i in (1, 2):
            rows.append(dict(season=season, gamecode=gamecode, date=date, team=team, opp=opp, home=home, won=home,
                             team_pts=85 if home else 70, opp_pts=70 if home else 85, player_id=f'{team}{i}',
                             minutes=m, pts=42 if home else 35, reb=3 * i, ast=i, fg3m=i))
    return rows


def _column(f, name):
    return f['data'][f['cols'].index(name)]


def test_finder_team_season_sums_players_and_keeps_the_official_score():
    f = finder_team_season(2008, _df(*_team_rows()))
    assert f['season'] == 2008 and f['cols'] == FINDER_TEAM_COLS and len(f['data']) == len(FINDER_TEAM_COLS)
    assert _column(f, 'team') == ['IST', 'BAR']                 # one row a team, home first
    assert _column(f, 'opp') == ['BAR', 'IST']
    assert _column(f, 'home') == [1, 0] and _column(f, 'won') == [1, 0]
    assert _column(f, 'tp') == [85, 70] and _column(f, 'op') == [70, 85]      # IST's players have 84
    assert _column(f, 'reb') == [9, 9] and _column(f, 'ast') == [3, 3] and _column(f, 'fg3m') == [3, 3]
    assert all(type(v) is int for v in _column(f, 'reb') + _column(f, 'gc') + _column(f, 'ot'))


def test_finder_team_season_takes_the_official_totals():
    cols = [c for c in FINDER_TEAM_COLS if c in player_games.STAT_COLUMNS]
    ist = {**dict.fromkeys(player_games.STAT_COLUMNS, 0), 'pts': 85, 'reb': 12, 'tov': 4, 'fg3m': 5}
    bar = {**ist, 'pts': 71}                                    # not this game's score: the players are added up
    f = finder_team_season(2008, _df(*_team_rows()), {1: {'IST': ist, 'BAR': bar}})
    assert _column(f, 'reb') == [12, 9] and _column(f, 'tov') == [4, 2] and _column(f, 'fg3m') == [5, 3]
    assert all(type(v) is int for c in cols for v in _column(f, c))
    assert _column(f, 'tp') == [85, 70]


def test_finder_team_season_orders_by_date_then_gamecode():
    rows = (_team_rows(gamecode=3, date='2008-10-27') + _team_rows(gamecode=2, teams=('PAN', 'OLY'))
            + _team_rows(gamecode=1))
    f = finder_team_season(2008, _df(*rows))
    assert _column(f, 'gc') == [1, 1, 2, 2, 3, 3]
    assert _column(f, 'team') == ['IST', 'BAR', 'PAN', 'OLY', 'IST', 'BAR']


@pytest.mark.parametrize('minutes,ot', [((100.0, 100.0), 0), ((112.5, 112.5), 1), ((112.5, 107.5), 1),
                                        ((125.0, 100.0), 0)])
def test_finder_team_season_counts_overtimes(minutes, ot):
    # two players a team, so the team totals are twice these; the shorter total counts, as in coach_pages
    f = finder_team_season(2008, _df(*_team_rows(minutes=minutes)))
    assert _column(f, 'ot') == [ot, ot]


def test_finder_team_season_leaves_out_annulled_games():
    rows = (_team_rows(gamecode=1, season=2021, teams=('CSK', 'BAR'))
            + _team_rows(gamecode=2, season=2021, teams=('PAN', 'CSK'))
            + _team_rows(gamecode=3, season=2021, teams=('PAN', 'BAR')))
    f = finder_team_season(2021, _df(*rows))
    assert _column(f, 'gc') == [3, 3]


def test_finder_team_overtimes_match_coach_pages():
    season = COMPLETED_SEASONS[-1]
    games = pd.read_csv(ROOT / 'data_cache' / f'player_games_{season}.csv', dtype=player_games.DTYPES)
    f = finder_team_season(season, games)
    got = dict(zip(zip(_column(f, 'gc'), _column(f, 'team')), _column(f, 'ot')))
    tg = coach_pages.team_games(games[coach_pages.USECOLS])
    want = {(int(g), t): int(o) for g, t, o in zip(tg['gamecode'], tg['team'], tg['ot'])}
    assert got == want and any(got.values())


@pytest.mark.parametrize('old, later, name', [('AFS', '014728', 'BALDWIN, PATRICK'), ('JMJ', '007398', 'POPOVIC, PETAR')])
def test_find_aliases_keeps_the_early_namesakes_apart(old, later, name):
    assert find_aliases({old: name}, {later: {'name': name}}) == {}
