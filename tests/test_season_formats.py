"""How each season was played: the table and what the stages, series and season pages make of it."""
import json
from pathlib import Path

import pandas as pd
import pytest

import build_coaches
import clubs
import coach_pages as cp
import player_games
import season_formats as sf
import season_config
import seasons
import series_history as sh

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / 'data_cache'
_cache = {}


def box(season):
    if season not in _cache:
        _cache[season] = pd.read_csv(CACHE / f'player_games_{season}.csv', dtype=player_games.DTYPES, usecols=sh.USECOLS)
    return _cache[season]


def game(season, gc, phase, rnd, home, away, home_won):
    """The box rows of one game, five players a side."""
    pts = (80, 70) if home_won else (70, 80)
    rows = []
    for team, opp, at_home, own, other in ((home, away, True, *pts), (away, home, False, *pts[::-1])):
        for i in range(5):
            rows.append({'season': season, 'gamecode': gc, 'date': f'{season + 1}-01-{gc:02d}', 'phase': phase, 'round': rnd,
                         'team': team, 'opp': opp, 'home': at_home, 'won': own > other, 'team_pts': own, 'opp_pts': other,
                         'starter': True, 'minutes': 40.0, **{c: 0 for c in cp.BOX}})
    return rows


def final_series(results, start=20, season=2000):
    """VIR hosts BAS; results = one letter per game, the winner's first."""
    return [row for i, w in enumerate(results)
            for row in game(season, start + i, 'PO', 22, 'VIR', 'BAS', w == 'V')]


def stages(rows):
    tg = cp.team_games(pd.DataFrame(rows))
    return {t: cp.STAGES[g['stage'].max()] for t, g in tg.groupby('team')}, tg


# ── the table ──

def test_the_table():
    assert sf.SERIES_FINAL == season_config.FIRST_BOX_SEASON == 2000
    assert [sf.playoff_round(2000, 'PO', r) for r in (11, 13, 14, 16, 17, 21, 22, 26)] == [
        'r16', 'r16', 'qf', 'qf', 'sf', 'sf', 'final', 'final']
    assert sf.playoff_round(2000, 'PO', 10) is None and sf.playoff_round(2000, 'PO', 27) is None
    assert sf.playoff_round(2000, 'RS', 12) is None
    assert sf.playoff_round(2007, 'PO', 12) == 'qf' and sf.playoff_round(2007, 'FF', 22) is None
    assert [sf.wins_needed(2000, r) for r in ('r16', 'qf', 'sf', 'final')] == [2, 2, 3, 3]
    assert sf.wins_needed(2004, 'qf') is None and sf.wins_needed(2000, None) is None
    years = range(2000, 2027)
    assert [s for s in years if not sf.has_quarterfinals(s)] == [2001, 2002, 2003]
    assert [s for s in years if not sf.has_third_place(s)] == [2000, 2001]
    assert [s for s in years if sf.third_place_required(s)] == [2002, 2003, 2004, 2005, 2006]
    assert [s for s in years if not sf.has_final_four(s)] == [2000]
    assert [s for s in years if sf.has_top16(s)] == list(range(2001, 2016))
    assert clubs.LAST_TOP16 == 2015


def test_the_site_has_the_same_seasons():
    js = (ROOT / 'docs' / 'constants.js').read_text(encoding='utf-8')
    assert f'const FIRST_BOX_SEASON = {season_config.FIRST_BOX_SEASON};' in js
    assert f'const FIRST_PBP_SEASON = {season_config.FIRST_SEASON};' in js
    assert f'const SERIES_FINAL = {sf.SERIES_FINAL};' in js


# ── stages of 2000-01 ──

def playoffs_2000(final):
    rows = []
    for gc, rnd, loser in ((1, 11, 'R16'), (2, 12, 'R16'), (3, 14, 'QFL'), (4, 15, 'QFL'), (5, 17, 'SFL'), (6, 17, 'SFL'),
                           (7, 17, 'SFL')):
        rows += game(2000, gc, 'PO', rnd, 'BAS', loser, True)
    return rows + final_series(final)


def test_stages_of_the_series_season():
    finish, tg = stages(playoffs_2000('BVVBV'))
    assert finish == {'R16': 'ts', 'QFL': 'po', 'SFL': 'ff', 'BAS': 'final', 'VIR': 'title'}
    mine = tg[(tg['team'] == 'VIR')]
    assert len(mine) == 5 and set(mine['stage']) == {cp.STAGES.index('title')} and not mine['won'].all()
    lost = tg[(tg['team'] == 'BAS') & (tg['opp'] == 'VIR')]
    assert set(lost['stage']) == {cp.STAGES.index('final')}


def test_an_unfinished_final_leaves_both_in_the_semifinals():
    finish, _ = stages(playoffs_2000('BVVB'))
    assert finish['VIR'] == finish['BAS'] == 'ff'


def test_a_round_outside_the_table_is_an_error():
    with pytest.raises(ValueError) as e:
        stages(game(2000, 1, 'PO', 27, 'VIR', 'BAS', True))
    assert e.value.seasons == [2000]


def test_the_committed_season_2000():
    pg, codes = build_coaches.load(str(CACHE), [2000], season_config.CURRENT_SEASON)
    tg = cp.add_coaches(cp.team_games(pg), codes)
    rows = {t: r[0] for t, r in clubs.season_rows(tg, {}, season_config.CURRENT_SEASON, set()).items()}
    reached = clubs.STAGES.index('ff')
    assert {t for t, r in rows.items() if clubs.STAGES.index(r['reached']) >= reached} == {'VIR', 'BAS', 'FOR', 'AEK'}
    assert [rows[t]['finish'] for t in ('VIR', 'BAS', 'FOR', 'AEK')] == ['title', 'final', 'ff', 'ff']
    for r in rows.values():
        assert sum(r['home']) + sum(r['away']) == r['gp']
    split = cp._splits(tg[tg['team'] == 'VIR'])
    assert split['home'][0] + split['away'][0] == rows['VIR']['gp']


# ── series ──

def test_series_of_2000():
    series = sh.season_series(box(2000), True)
    assert list(series) == [f'r{i}' for i in range(1, 9)] + ['qf1', 'qf2', 'qf3', 'qf4', 'sf1', 'sf2', 'final']
    final = series['final']
    assert final['format'] == 'best_of_5' and final['winner'] == 'VIR' and final['high_seed']['team'] == 'VIR'
    assert final['wins'] == {'high': 3, 'low': 2}
    for s in ('sf1', 'sf2'):
        assert series[s]['format'] == 'best_of_5' and sorted(series[s]['wins'].values()) == [0, 3]
    assert series['r1']['label'] == 'Round of 16' and series['r1']['round'] == 'r16' and series['r1']['format'] == 'best_of_3'
    for slot, e in series.items():
        assert e['id'] == slot and e['status'] == 'completed'
        assert e['games'][0]['home'] == e['high_seed']['team']
    for i in range(1, 5):
        assert [series[f'r{j}']['winner'] for j in (2 * i - 1, 2 * i)] == [
            series[f'qf{i}']['high_seed']['team'], series[f'qf{i}']['low_seed']['team']]
    for s, qfs in (('sf1', ('qf1', 'qf4')), ('sf2', ('qf2', 'qf3'))):
        assert [series[q]['winner'] for q in qfs] == [series[s]['high_seed']['team'], series[s]['low_seed']['team']]
    assert series['sf1']['games'][0]['gamecode'] < series['sf2']['games'][0]['gamecode']
    assert sh.index_row(2000, series, False) == {
        'season': 2000, 'champion': 'VIR', 'runner_up': 'BAS', 'score': [3, 2], 'best_of': 5, 'dash': False}


def test_series_of_2000_part_way():
    pg = box(2000)
    series = sh.season_series(pg[pg['gamecode'] < 169], False)
    assert series['final']['winner'] is None and series['final']['status'] == 'in_progress'
    with pytest.raises(ValueError):
        sh.season_series(pg[pg['gamecode'] < 169], True)


@pytest.mark.parametrize('season,slots,form', [
    (2001, ['sf1', 'sf2', 'final'], None), (2002, ['sf1', 'sf2', 'final', 'third'], None),
    (2003, ['sf1', 'sf2', 'final', 'third'], None),
    *[(s, ['qf1', 'qf2', 'qf3', 'qf4', 'sf1', 'sf2', 'final', 'third'], 'best_of_3') for s in (2004, 2005, 2006)]])
def test_series_of_the_early_seasons(season, slots, form):
    series = sh.season_series(box(season), True)
    assert list(series) == slots and all(e['status'] == 'completed' for e in series.values())
    if form:
        assert {series[f'qf{i}']['format'] for i in range(1, 5)} == {form}
    assert 'best_of' not in sh.index_row(season, series, False)


def test_a_missing_game_of_a_completed_season_is_an_error():
    pg = box(2007)
    qf = sh.season_series(pg, True)['qf1']
    with pytest.raises(ValueError):
        sh.season_series(pg[~pg['gamecode'].isin([g['gamecode'] for g in qf['games']])], True)
    pg = box(2002)
    third = sh.season_series(pg, True)['third']['games'][0]['gamecode']
    with pytest.raises(ValueError):
        sh.season_series(pg[pg['gamecode'] != third], True)


def test_a_series_round_outside_the_table_is_an_error():
    pg = box(2000).copy()
    pg.loc[pg['gamecode'] == 169, 'round'] = 27
    with pytest.raises(ValueError, match='round') as e:
        sh.season_series(pg, False)
    assert e.value.seasons == [2000]


@pytest.mark.parametrize('season', [2000, 2007])
def test_winners_that_are_not_in_the_next_round_are_an_error(season):
    pg = box(season).copy()
    semifinal = sh.season_series(pg, True)['sf1']
    team = semifinal['high_seed']['team']
    games = pg['gamecode'].isin([g['gamecode'] for g in semifinal['games']])
    for column in ('team', 'opp'):
        pg.loc[games & (pg[column] == team), column] = 'ZZZ'
    with pytest.raises(ValueError, match='quarterfinals won by .* but the next round has .*ZZZ'):
        sh.season_series(pg, False)


# ── season pages ──

def test_final_of_2000():
    pg, codes = build_coaches.load(str(CACHE), [2000], season_config.CURRENT_SEASON)
    tg = cp.add_coaches(cp.team_games(pg), codes)
    assert seasons.final(2000, pg, tg) == {'winner': 'VIR', 'loser': 'BAS', 'score': [3, 2], 'date': '2001-05-10',
                                           'gamecode': 169, 'ot': 0, 'best_of': 5}


def test_format_of_the_early_seasons():
    tables = json.loads((CACHE / 'final_standings.json').read_text(encoding='utf-8'))

    def fmt(s):
        return seasons.format_facts(s, tables, sh.season_series(box(s), True))
    old, next_ = fmt(2000), fmt(2001)
    assert (old['top16'], old['qf'], old['final_four'], old['r16']) == (False, 'best_of_3', False, 'best_of_3')
    assert (next_['top16'], next_['qf'], next_['final_four']) == (True, None, True)
    assert 'r16' not in next_ and 'r16' not in fmt(2007)


def test_the_round_of_16_comes_first():
    lines = seasons.playoffs(list(sh.season_series(box(2000), True).values()), [])
    assert [r['round'] for r in lines] == ['r16'] * 8 + ['qf'] * 4 + ['sf'] * 2 + ['final']
    assert lines[0]['label'] == 'Round of 16' and lines[-1]['score'] == [3, 2] and lines[-1]['best_of'] == 5


# ── the second competition of 2000-01 ──

def test_the_table_of_the_second_competition():
    assert [sf.playoff_round(2000, 'PO', r, comp='S') for r in (19, 21, 22, 24)] == ['r16', 'r16', 'qf', 'qf']
    assert sf.playoff_round(2000, 'PO', 18, comp='S') is None and sf.playoff_round(2000, 'PO', 25, comp='S') is None
    assert sf.playoff_round(2000, 'FF', 25, comp='S') is None
    assert [sf.wins_needed(2000, r, comp='S') for r in ('r16', 'qf', 'sf', 'final')] == [2, 2, None, None]
    for has in (sf.has_final_four, sf.has_third_place, sf.third_place_required, sf.has_quarterfinals):
        assert has(2000, comp='S') is True, has.__name__
    assert not sf.has_final_four(2000) and not sf.has_third_place(2000) and not sf.third_place_required(2000)


# ── the seasons FIBA ran ──

def test_formats_of_the_nineties():
    early, late = range(1991, 1996), range(1996, 2000)
    assert list(early) + list(late) == season_config.FIBA_SEASONS
    for s in early:
        assert [sf.playoff_round(s, 'PO', r) for r in (15, 16, 17)] == ['qf'] * 3
        assert sf.playoff_round(s, 'PO', 14) is None and sf.playoff_round(s, 'PO', 18) is None
        assert (sf.wins_needed(s, 'r16'), sf.wins_needed(s, 'qf')) == (None, 2), s
        assert not sf.has_round_of_16(s)
    for s in late:
        assert [sf.playoff_round(s, 'PO', r) for r in (17, 19, 20, 22)] == ['r16', 'r16', 'qf', 'qf']
        assert sf.playoff_round(s, 'PO', 16) is None and sf.playoff_round(s, 'PO', 23) is None
        assert (sf.wins_needed(s, 'r16'), sf.wins_needed(s, 'qf')) == (2, 2), s
        assert sf.has_round_of_16(s)
    for s in season_config.FIBA_SEASONS:
        assert sf.wins_needed(s, 'sf') is None and sf.wins_needed(s, 'final') is None
        assert sf.playoff_round(s, 'FF', 18) is None
        for has in (sf.has_quarterfinals, sf.has_third_place, sf.third_place_required, sf.has_final_four):
            assert has(s), (s, has.__name__)
        assert not sf.has_top16(s)
    assert [s for s in range(2000, 2027) if sf.has_round_of_16(s)] == [2000]
    assert sf.has_round_of_16(2000, comp='S')
