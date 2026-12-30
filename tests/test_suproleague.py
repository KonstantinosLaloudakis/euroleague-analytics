"""The SuproLeague of 2000-01: the committed files in data_cache/suproleague/ and the rules that read them."""
import glob
import json
import os
import re
import shutil
from pathlib import Path

import pandas as pd
import pytest

import club_story
import clubs
import coach_pages
import fetch_birth_dates
import fetch_suproleague
import player_games
import season_formats
import season_story
import seasons
import series_history
import suproleague
from season_config import BOX_SEASONS, CURRENT_SEASON

ROOT = Path(__file__).resolve().parent.parent
CACHE = str(ROOT / 'data_cache')
SEASON = season_formats.SPLIT_EUROPE

# our code -> the league has him born on another day than FIBA; FIBA's day stands (fetch_birth_dates.FIXED)
OTHER_BIRTH_DATE = {'AXU', 'APD', 'KNI', 'AWK', 'BEZ', 'AQM', 'AWO', 'AEV', 'AYW', 'AXT'}
# Haris Brkic left Buducnost for Partizan in the season
IN_BOTH_COMPETITIONS = {'AEV'}
OVERTIME = {3217, 3219, 3319, 3233, 3320, 3329, 3243, 3364, 3298, 3299}      # FIBA's game ids
BROKEN_MINUTES = {3243, 3252, 3392}

GROUPS = {
    'A': [('PAN', 13), ('CSK', 12), ('SPL', 12), ('UKS', 11), ('BER', 9), ('ASV', 9), ('LIE', 7), ('WRO', 7),
          ('SIE', 6), ('RAA', 4)],
    'B': [('TEL', 15), ('IST', 13), ('PAR', 11), ('IRA', 10), ('PES', 9), ('PAU', 9), ('OOS', 8), ('MES', 7),
          ('LEV', 6), ('LUL', 2)],
}


@pytest.fixture(scope='module')
def rows():
    return suproleague.load(CACHE)


@pytest.fixture(scope='module')
def games():
    return suproleague.games(CACHE)


@pytest.fixture(scope='module')
def people():
    return suproleague.people(CACHE)


@pytest.fixture(scope='module')
def league():
    paths = player_games.of_seasons(sorted(glob.glob(os.path.join(CACHE, 'player_games_*.csv'))), BOX_SEASONS)
    return pd.concat([pd.read_csv(p, dtype=player_games.DTYPES, usecols=['season', 'team', 'player_id']) for p in paths])


def _by_fiba(games):
    return {g['fiba']: g for g in games}


def test_points_equal_the_score_except_in_the_listed_games(rows):
    teams = rows.groupby(['gamecode', 'team'])[['pts', 'team_pts']].agg({'pts': 'sum', 'team_pts': 'first'})
    assert len(teams) == 426
    missed = teams[teams['pts'] != teams['team_pts']]
    assert set(missed.index.get_level_values('gamecode')) == set(suproleague.INCOMPLETE)
    assert set(missed.index.get_level_values('team')) == {'SIE'}
    assert len(missed) == 13 == len(suproleague.INCOMPLETE)


def test_groups_are_complete(games):
    table = suproleague.tables(CACHE)['RS']
    assert {g: [(r['code'], r['w']) for r in table if r['group'] == g] for g in 'AB'} == GROUPS
    assert [r['pos'] for r in table] == list(range(1, 11)) * 2
    for g in 'AB':
        group = [r for r in table if r['group'] == g]
        assert {r['w'] + r['l'] for r in group} == {18}
        assert sum(r['w'] for r in group) == sum(r['l'] for r in group)


def test_every_club_has_a_name_and_a_colour(games):
    js = (ROOT / 'docs' / 'constants.js').read_text(encoding='utf-8')
    for block in ('TEAM_NAMES', 'TEAM_COLORS'):
        codes = set(re.findall(r"\b([A-Z]{3}):'", js.split(f'const {block}', 1)[1].split('};', 1)[0]))
        assert {g['home'] for g in games} <= codes, block


def test_tied_clubs_are_ordered_by_the_games_among_them():
    def game(home, away, hs, as_):
        return {'home': home, 'away': away, 'score': [hs, as_], 'phase': 'RS', 'group': 'A'}
    # AAA and BBB have 2 wins each; BBB won their game, AAA has by far the better difference
    made = [game('BBB', 'AAA', 71, 70), game('AAA', 'CCC', 100, 50), game('AAA', 'DDD', 100, 50),
            game('BBB', 'CCC', 70, 69), game('DDD', 'BBB', 90, 60), game('CCC', 'DDD', 80, 70)]
    assert [r['code'] for r in suproleague.standings(made)['RS']][:2] == ['BBB', 'AAA']


def test_format(games):
    assert [g['gamecode'] for g in games] == list(range(1001, 1214))
    assert [g['date'] for g in games] == sorted(g['date'] for g in games)
    assert sum(g['phase'] == 'RS' for g in games) == 180
    assert {g['round'] for g in games if g['phase'] == 'RS'} == set(range(1, 19))
    series = {}
    for g in games:
        if g['phase'] == 'PO':
            key = (g['round'] > 21, frozenset((g['home'], g['away'])))
            series.setdefault(key, []).append((g['round'], g['home'] if g['score'][0] > g['score'][1] else g['away']))
    assert [sum(last == quarter for quarter, _ in series) for last in (False, True)] == [8, 4]
    for (quarter, _), played in series.items():
        first = 22 if quarter else 19
        assert [r for r, _ in played] == list(range(first, first + len(played)))
        winners = [w for _, w in played]
        assert max(winners.count(w) for w in winners) == 2 and len(played) <= 3
    finals = [g for g in games if g['phase'] == 'FF']
    assert len(finals) == 4 and {g['round'] for g in finals} == {25}
    assert all(g['group'] in ('A', 'B') if g['phase'] == 'RS' else g['group'] is None for g in games)


def test_the_final(rows, games, people):
    final = games[-1]
    assert (final['date'], final['home'], final['away'], final['score']) == ('2001-05-13', 'TEL', 'PAN', [81, 67])
    code, = [c for c, p in people.items() if p['name'] == 'BODIROGA, DEJAN']
    assert people[code]['known']
    line = rows[(rows['gamecode'] == final['gamecode']) & (rows['player_id'] == code)].iloc[0]
    assert (line['team'], line['pts'], line['reb']) == ('PAN', 27, 8)


def test_overtime_games(rows, games):
    assert {g['fiba'] for g in games if g['ot']} == OVERTIME
    by_code = {g['gamecode']: g['ot'] for g in games}
    assert (rows['ot'] == rows['gamecode'].map(by_code)).all()


def test_people(rows, people, league):
    assert len(people) == 261      # Rowan is left out until his games turn up
    assert set(people) == set(rows['player_id'])
    assert len({p['fiba'] for p in people.values()}) == 261
    known = {c for c, p in people.items() if p['known']}
    assert len(known) == 152
    codes = set(league['player_id'])
    assert known <= codes
    for code in set(people) - known:
        assert code == f"F{people[code]['fiba']}" and code not in codes
    names = rows.drop_duplicates(['player_id', 'player_name'])
    assert dict(zip(names['player_id'], names['player_name'])) == {c: p['name'] for c, p in people.items()}


def test_arthur_long_is_the_baskonia_player(rows, people, league):
    assert people['BTZ']['fiba'] == 125890 and people['BTZ']['known']
    assert 'F125890' not in people
    assert set(rows[rows['player_id'] == 'BTZ']['team']) == {'ASV'}
    ours = league[league['player_id'] == 'BTZ']
    assert set(ours[ours['season'] == SEASON + 2]['team']) == {'BAS'}


def test_nobody_else_played_in_both_competitions(people, league):
    in_season = set(league[league['season'] == SEASON]['player_id'])
    assert set(people) & in_season == IN_BOTH_COMPETITIONS


def test_known_players_agree_on_the_birth_date(people):
    with open(os.path.join(CACHE, 'birth_dates.json'), encoding='utf-8') as f:
        ours = json.load(f)
    # we have no birth date for Arthur Long: FIBA's stands in the SuproLeague's file
    assert {c for c, p in people.items() if p['known'] and c not in ours} == {'BTZ'}
    assert people['BTZ']['born'] == '1972-10-01'
    for code, p in people.items():
        if p['known'] and code in ours:
            assert p['born'] == ours[code]['birthDate'][:10], code
    other = {c for c, p in people.items() if p.get('why', '').startswith('The league has him born ')}
    assert not [c for c, p in people.items() if p.get('why', '').startswith('FIBA has him born ')]   # not reviewed
    assert other == OTHER_BIRTH_DATE
    for code in other:
        p, (_, day, registered) = people[code], fetch_birth_dates.FIXED[code]
        assert p['why'].split()[-1] == registered != p['born'] == day, code


def test_the_reason_of_a_corrected_date():
    player = {'firstName': 'Raimonds', 'lastName': 'Miglienieks', 'dateOfBirth': '1970-07-16'}
    ours = {'AYW': ('MIGLIENIKS, RAIMONDS', '1970-07-16')}
    people, _ = fetch_suproleague.build_people({104677: player}, {104677: ([{}], None)}, ours)
    assert people['AYW']['why'] == 'The league has him born 1970-08-17'


def test_missing_is_empty(rows, games):
    for column in ('pir', 'plus_minus', 'fd', 'blk_against', 'starter'):
        assert rows[column].isna().all(), column
    fouls = rows.groupby(['gamecode', 'team'])['pf'].agg(['count', 'sum', 'size'])
    assert not ((fouls['count'] > 0) & (fouls['sum'] == 0)).any()
    assert (fouls['count'] == 0).sum() == 16
    by_fiba = _by_fiba(games)
    broken = {by_fiba[i]['gamecode'] for i in BROKEN_MINUTES}
    assert rows[rows['gamecode'].isin(broken)]['minutes'].isna().all()
    others = rows[~rows['gamecode'].isin(broken)]
    assert others['minutes'].isna().sum() == 4       # their rows stay: each has a figure
    assert (others['minutes'].dropna() > 0).all()


def test_shooting_adds_up(rows):
    assert (rows['pts'] == 2 * rows['fg2m'] + 3 * rows['fg3m'] + rows['ftm']).all()
    assert (rows['reb'] == rows['oreb'] + rows['dreb']).all()


def test_columns_and_types(rows):
    assert list(rows.columns) == player_games.COLUMNS + ['ot']
    for column in ('season', 'gamecode', 'round', 'pts', 'pir', 'plus_minus', 'ot'):
        assert str(rows[column].dtype) == 'Int64', column
    assert str(rows['starter'].dtype) == 'boolean'
    assert set(rows['season']) == {SEASON}
    some = suproleague.load(CACHE, usecols=['pts', 'gamecode', 'ot'])
    assert list(some.columns) == ['gamecode', 'pts', 'ot']


def test_load_without_the_folder_is_none(tmp_path):
    assert suproleague.load(str(tmp_path)) is None
    assert suproleague.games(str(tmp_path)) == []
    assert suproleague.people(str(tmp_path)) == {}
    assert suproleague.tables(str(tmp_path)) == {}


def _copy(tmp_path):
    shutil.copytree(os.path.join(CACHE, 'suproleague'), tmp_path / 'suproleague')
    return tmp_path / 'suproleague'


@pytest.mark.parametrize('name', ['games.json', 'player_games.csv', 'people.json'])
def test_load_with_one_file_missing_names_it(tmp_path, name):
    folder = _copy(tmp_path)
    (folder / name).unlink()
    for read in (suproleague.load, suproleague.games, suproleague.people, suproleague.tables):
        with pytest.raises(ValueError, match=name):
            read(str(tmp_path))


@pytest.mark.parametrize('name, text', [('games.json', b'[{'), ('people.json', b'\xff\xfe'),
                                        ('player_games.csv', b''), ('player_games.csv', b'a,b\n1,2\n')])
def test_load_with_an_unreadable_file_names_it(tmp_path, name, text):
    (_copy(tmp_path) / name).write_bytes(text)
    with pytest.raises(ValueError, match=name):
        suproleague.load(str(tmp_path))


def test_is_supro():
    assert suproleague.is_supro(SEASON, 1001)
    assert not suproleague.is_supro(SEASON, 169)
    assert not suproleague.is_supro(SEASON + 1, 1001)


# ── Two competitions in one season ───────────────────────────────────────────

S = suproleague.COMP


def _stats_table():
    return suproleague.load(CACHE, usecols=clubs.USECOLS + ['stl', 'blk', 'ot'])


@pytest.fixture(scope='module')
def supro():
    """(player-games, team-games, club rows, series) of the SuproLeague."""
    pg = _stats_table()
    tg = coach_pages.add_coaches(coach_pages.team_games(pg, comp=S), {})
    tables = {str(SEASON): suproleague.tables(CACHE)}
    rows = clubs.season_rows(tg, tables, CURRENT_SEASON, [], comp=S)
    return pg, tg, rows, series_history.season_series(pg, True, comp=S)


@pytest.fixture(scope='module')
def euro():
    """The same for the league's table of that season, without `comp`."""
    pg = pd.read_csv(os.path.join(CACHE, f'player_games_{SEASON}.csv'), dtype=player_games.DTYPES,
                     usecols=clubs.USECOLS + ['stl', 'blk'])
    tg = coach_pages.add_coaches(coach_pages.team_games(pg), {})
    rows = clubs.season_rows(tg, {}, CURRENT_SEASON, [])
    return pg, tg, rows, series_history.season_series(pg, True)


def test_supro_stages(supro):
    reached = {}
    for code, (r,) in supro[2].items():
        assert r['comp'] == S and r['season'] == SEASON and r['finish'] == r['reached']
        reached.setdefault(r['reached'], set()).add(code)
    assert reached['title'] == {'TEL'} and reached['final'] == {'PAN'} and reached['ff'] == {'IST', 'CSK'}
    assert [len(reached[k]) for k in ('po', 'ts', 'rs')] == [4, 8, 4]
    tel, = supro[2]['TEL']
    assert (tel['place'], tel['group']) == (1, 'B')


def test_supro_series(supro):
    series = supro[3]
    r16, qf = [f'r{i}' for i in range(1, 9)], [f'qf{i}' for i in range(1, 5)]
    assert list(series) == r16 + qf + ['sf1', 'sf2', 'final', 'third']
    for slot in r16 + qf:
        e = series[slot]
        assert (e['format'], max(e['wins'].values()), e['status']) == ('best_of_3', 2, 'completed'), slot
    teams = {slot: {e['high_seed']['team'], e['low_seed']['team']} for slot, e in series.items()}
    for i, slot in enumerate(qf):
        assert teams[slot] == {series[f'r{2 * i + 1}']['winner'], series[f'r{2 * i + 2}']['winner']}
    assert teams['sf1'] == {series['qf1']['winner'], series['qf4']['winner']}

    def score(e):
        g, = e['games']
        loser = g['away'] if e['winner'] == g['home'] else g['home']
        return (e['winner'], max(g['home_score'], g['away_score']), min(g['home_score'], g['away_score']), loser)
    assert {score(series['sf1']), score(series['sf2'])} == {('TEL', 86, 80, 'CSK'), ('PAN', 74, 66, 'IST')}
    assert score(series['third']) == ('IST', 91, 85, 'CSK')
    assert score(series['final']) == ('TEL', 81, 67, 'PAN')
    row = series_history.index_row(SEASON, series, False, comp=S)
    assert (row['comp'], row['champion'], row['runner_up'], row['score']) == (S, 'TEL', 'PAN', [81, 67])


def test_supro_series_players_have_points_and_no_pir(supro):
    best = supro[3]['final']['players']['PAN'][0]
    assert 'BODIROGA' in best['name'] and best['pts'] == 27.0 and best['pir'] is None
    for e in supro[3].values():
        for players in e['players'].values():
            assert players and all(p['pir'] is None for p in players)
            assert [p['pts'] for p in players] == sorted((p['pts'] for p in players), reverse=True)


def test_overtime_of_the_game_with_wrong_minutes(supro, games):
    by_fiba = _by_fiba(games)
    tg = supro[1]
    assert list(tg[tg['gamecode'] == by_fiba[3243]['gamecode']]['ot']) == [1, 1]
    assert list(tg[tg['gamecode'] == by_fiba[3252]['gamecode']]['ot']) == [0, 0]
    assert tg[tg['gamecode'] == by_fiba[3243]['gamecode']]['rotation'].isna().all()


def test_siena_has_results_but_no_team_averages(supro):
    tg = supro[1]
    siena = tg[tg['team'] == 'SIE']
    assert len(siena) == 18 and siena['margin'].notna().all()
    for stat in ('pace', 'ortg', 'drtg', 'efg', 'fg3_rate', 'ast_rate', 'tov_rate', 'oreb_rate', 'fta_rate', 'pf_rate',
                 'rotation'):
        assert siena[stat].isna().all(), stat
    against = tg[tg['opp'] == 'SIE']
    assert against['efg'].notna().all() and against['fg3_rate'].notna().all()
    assert against[['pace', 'ortg', 'oreb_rate', 'tov_rate']].isna().all().all()
    stats = clubs.team_stats(tg)
    assert all(s == {'v': None, 'rank': None, 'teams': None} for s in stats[SEASON, 'SIE'].values())
    assert stats[SEASON, 'TEL']['efg']['teams'] == 19
    row, = supro[2]['SIE']
    assert row['gp'] == 18 and row['w'] == 6 and row['rating'] is not None
    top = clubs.top_player(clubs.rosters(supro[0])[SEASON, 'SIE'])
    assert top['pir'] is None and top['pts'] > 0


def test_supro_missing_is_not_zero(supro):
    pg, tg = supro[0], supro[1]
    for players in clubs.rosters(pg).values():
        assert all(p['pir'] is None and p['gs'] is None for p in players)
        assert all(p['min'] is None or p['min'] > 0 for p in players)
    fouls = pg.groupby(['gamecode', 'team'])['pf'].count()
    none = tg.set_index(['gamecode', 'team']).loc[fouls[fouls == 0].index]
    assert none['pf_rate'].isna().all()


def test_supro_season(supro):
    pg, tg, rows, series = supro
    tables = {str(SEASON): suproleague.tables(CACHE)}
    assert seasons.format_facts(SEASON, tables, series, comp=S) == {
        'r16': 'best_of_3', 'teams': 20, 'groups': 2, 'top16': False, 'playin': False, 'qf': 'best_of_3',
        'final_four': True}
    final = seasons.final(SEASON, pg, tg, comp=S)
    assert (final['winner'], final['loser'], final['score'], final['ot']) == ('TEL', 'PAN', [81, 67], 0)
    assert 'best_of' not in final
    leaders = seasons.leaders(pg, tg, [], SEASON)
    assert leaders['pir'] == [] and leaders['pts']
    best = seasons.best_games(pg, SEASON, comp=S)
    assert best['pir'] == [] and len(best['pts']) == 5 and all(g['pir'] is None for g in best['pts'])
    row = seasons.index_row(SEASON, tg, rows, final, leaders, CURRENT_SEASON, comp=S)
    assert (row['comp'], row['status'], row['champion'], row['teams'], row['games']) == (S, 'done', 'TEL', 20, 213)
    assert seasons.notes(SEASON, rows, comp=S) == [{'key': 'supro_missing'}, {'key': 'no_team_figures', 'teams': ['SIE']}]


def test_euroleague_2000_is_as_before(euro):
    pg, tg, rows, series = euro
    assert rows['VIR'][0]['finish'] == 'title' and all('comp' not in r for rs in rows.values() for r in rs)
    final = series['final']
    assert (final['winner'], final['format']) == ('VIR', 'best_of_5')
    assert 'comp' not in series_history.index_row(SEASON, series, False)
    done = seasons.final(SEASON, pg, tg)
    assert done['best_of'] == 5
    assert 'comp' not in seasons.index_row(SEASON, tg, rows, done, seasons.leaders(pg, tg, [], SEASON), CURRENT_SEASON)
    assert {'key': 'split_europe'} in seasons.notes(SEASON, rows)
    assert all('pir' not in g for g in seasons.best_games(pg, SEASON)['pts'])
    told = {f['kind']: f['text'] for f in season_story.summary(_story_data(SEASON, rows, done, pg, tg))}
    assert told['title'].endswith('3-2 in the final series.')


def _story_data(season, rows, final, pg, tg, comp=None):
    data = {'season': season, 'status': 'done', 'teams': seasons.teams(season, rows), 'finals': {season: final},
            'scorers': seasons.scorers(pg, tg, season), 'regular': {}}
    return {**data, 'comp': comp} if comp else data


def _club(code, supro):
    pg, tg, rows, series = supro
    f = series_history.index_row(SEASON, series, False, comp=S)
    finals = {SEASON: {'winner': f['champion'], 'loser': f['runner_up'], 'score': f['score']}}
    club = {'code': code, 'rows': rows[code], 'leaders': clubs.leaders(pg, code), 'finals': finals,
            'current': CURRENT_SEASON, 'active': False, 'names': {}}
    return {x['kind']: x['text'] for x in club_story.story(club)}


def test_story_words_by_competition(supro):
    out = next(c for c, (r,) in sorted(supro[2].items()) if r['reached'] == 'ts')
    told = _club(out, supro)['furthest']
    assert 'in the {s:%d} SuproLeague' % SEASON in told and 'the round of 16' in told and 'EuroLeague' not in told
    assert _club('PAN', supro)['final'].endswith(
        'the final in the {s:%d} SuproLeague, losing 81-67 to {t:TEL}.' % SEASON)
    assert _club('CSK', supro)['ff'].endswith('Final Four since 2000-01 in the {s:%d} SuproLeague.' % SEASON)
    summary = season_story.summary(_story_data(SEASON, supro[2], seasons.final(SEASON, supro[0], supro[1], comp=S),
                                               supro[0], supro[1], comp=S))
    told = {f['kind']: f['text'] for f in summary}
    assert told['title'] == '{t:TEL} won the 2000-01 SuproLeague, beating {t:PAN} 81-67 in the final.'
    assert 'final' not in told and 'led the SuproLeague in scoring' in told['scorer']


@pytest.mark.parametrize('name, text', [
    ('games.json', '{}'), ('games.json', '[1]'), ('games.json', '[{"gamecode": 1001}]'),
    ('people.json', '[]'), ('people.json', '{"AAA": 1}'), ('people.json', '{"AAA": {"name": "X"}}')])
def test_load_with_a_file_of_the_wrong_shape_names_it(tmp_path, name, text):
    (_copy(tmp_path) / name).write_text(text, encoding='utf-8')
    for read in (suproleague.load, suproleague.games, suproleague.people, suproleague.tables):
        with pytest.raises(ValueError, match=name):
            read(str(tmp_path))


def test_a_row_of_a_game_that_is_not_in_the_list_names_the_file(tmp_path):
    path = _copy(tmp_path) / 'games.json'
    path.write_text(json.dumps(json.loads(path.read_text(encoding='utf-8'))[:-1]), encoding='utf-8')
    with pytest.raises(ValueError, match=r'player_games\.csv.*1213'):
        suproleague.load(str(tmp_path))


def test_roster_minutes_say_how_many_games_have_them(supro, euro):
    rosters = clubs.rosters(supro[0])
    plotski, = [p for p in rosters[SEASON, 'RAA'] if 'PLOTSKI' in p['name']]
    assert round(plotski['min'] / plotski['min_gp'], 1) == 11.0 and round(plotski['min'] / plotski['gp'], 1) == 5.5
    everyone = [p for players in rosters.values() for p in players]
    assert all(p['min_gp'] < p['gp'] for p in everyone if 'min_gp' in p) and any('min_gp' in p for p in everyone)
    assert all('min_gp' not in p for players in clubs.rosters(euro[0]).values() for p in players)


def test_the_crowds(games, tmp_path):
    crowds = suproleague.crowds(CACHE)
    assert list(crowds.columns) == ['season', 'gamecode', 'arena', 'city', 'crowd']
    assert list(zip(crowds['season'], crowds['gamecode'])) == [(SEASON, g['gamecode']) for g in games]
    assert (crowds['crowd'].dropna() > 0).all()             # a crowd of 0 is not known
    final_four = {g['gamecode'] for g in games if g['phase'] == 'FF'}
    assert crowds.loc[~crowds['gamecode'].isin(final_four), 'crowd'].notna().sum() == 203
    assert suproleague.crowds(str(tmp_path)).empty
