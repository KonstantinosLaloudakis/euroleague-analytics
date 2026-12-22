"""The playoff bracket is built from the league's real round names (PI, PO, FF)."""
import copy
import json
from pathlib import Path

import pandas as pd
import pytest

import playoff_bracket as pb

ROOT = Path(__file__).resolve().parent.parent
SCHEDULE = json.loads((ROOT / 'data_cache' / 'schedule_2025.json').read_text(encoding='utf-8'))
DASH = json.loads((ROOT / 'docs' / 'data' / 'archive' / '2025' / 'dashboard.json').read_text(encoding='utf-8'))
SEEDED = DASH['teams'][:10]
INFO = {int(r['gamecode'].split('_')[1]): {'round': r['round'], 'date': r['date']} for r in SCHEDULE}


def results():
    pg = pd.read_csv(ROOT / 'data_cache' / 'player_games_2025.csv')
    home = pg[pg['home']].drop_duplicates('gamecode').sort_values('gamecode')
    return [{'GameCode': int(r.gamecode), 'LocalTeam': r.team, 'RoadTeam': r.opp, 'LocalScore': int(r.team_pts),
             'RoadScore': int(r.opp_pts), 'Winner': r.team if r.won else r.opp} for r in home.itertuples()]


GAMES = results()


def row(gc, home, away, hs, as_):
    return {'GameCode': gc, 'LocalTeam': home, 'RoadTeam': away, 'LocalScore': hs, 'RoadScore': as_,
            'Winner': home if hs > as_ else away}


def bracket_games(b):
    out = [g for g in b['play_in'].values() if g] + [g for q in b['qf'].values() for g in q['games']]
    return out + [g for g in b['sf'].values() if g] + ([b['final']['game']] if b['final']['game'] else [])


def without_dates(b):
    b = copy.deepcopy(b)
    for g in bracket_games(b):
        g['date'] = ''
    return b


EXPECTED = without_dates(DASH['playoff_results'])


def test_league_schedule_uses_po_and_ff():
    assert {r['round'] for r in SCHEDULE} == {'RS', 'PI', 'PO', 'FF'}


def test_real_season_with_the_leagues_round_names():
    b = pb.build_playoff_results(GAMES, SEEDED, INFO)
    assert without_dates(b) == EXPECTED
    games = bracket_games(b)
    assert len(games) == 22
    for g in games:
        assert g['date'] == INFO[g['gamecode']]['date'] and pb.parse_date(g['date'])


@pytest.mark.parametrize('info', [
    {},
    {gc: i for gc, i in INFO.items() if i['round'] == 'RS'},                # schedule read before the playoffs
    {gc: {'round': '', 'date': ''} for gc in INFO},
])
def test_without_playoff_rounds_the_codes_decide(info):
    assert pb.build_playoff_results(GAMES, SEEDED, info) == EXPECTED


def test_old_round_names_still_work():
    old = {gc: dict(i, round={'PO': 'QF', 'FF': 'F' if gc == 406 else 'SF'}.get(i['round'], i['round']))
           for gc, i in INFO.items()}
    assert without_dates(pb.build_playoff_results(GAMES, SEEDED, old)) == EXPECTED


@pytest.mark.parametrize('rounds', ['FF', '', 'F'])
@pytest.mark.parametrize('third, final', [(406, 407), (407, 406)])
def test_third_place_game_is_never_the_final(rounds, third, final):
    games = [g for g in GAMES if g['GameCode'] < 406]
    games += [row(third, 'ULK', 'PAM', 80, 70), row(final, 'OLY', 'MAD', 92, 85)]
    info = {**INFO, 406: {'round': rounds, 'date': 'May 24, 2026'}, 407: {'round': rounds, 'date': 'May 24, 2026'}}
    b = pb.build_playoff_results(games, SEEDED, info)
    assert b['final']['game']['gamecode'] == final and b['final']['winner'] == 'OLY'
    assert b['sf']['sf1']['gamecode'] == 404 and b['sf']['sf2']['gamecode'] == 405


def test_third_place_played_and_final_not():
    games = [g for g in GAMES if g['GameCode'] < 406] + [row(406, 'PAM', 'ULK', 80, 70)]
    b = pb.build_playoff_results(games, SEEDED, INFO)
    assert b['final'] == {'game': None, 'winner': None}
    assert b['sf']['sf1'] and b['sf']['sf2']


def test_semifinals_played_final_not():
    b = pb.build_playoff_results([g for g in GAMES if g['GameCode'] < 406], SEEDED, INFO)
    assert b['sf']['sf1']['winner'] == 'OLY' and b['sf']['sf2']['winner'] == 'MAD'
    assert b['final'] == {'game': None, 'winner': None}


def test_one_semifinal_played():
    b = pb.build_playoff_results([g for g in GAMES if g['GameCode'] < 405], SEEDED, INFO)
    assert b['sf']['sf1'] and b['sf']['sf2'] is None and b['final']['game'] is None


def test_quarterfinals_under_way():
    b = pb.build_playoff_results([g for g in GAMES if g['GameCode'] <= 395], SEEDED, INFO)
    assert b['qf']['1v8']['series'] == [3, 0] and b['qf']['1v8']['winner'] == 'OLY'
    assert b['qf']['2v7']['series'] == [1, 2] and b['qf']['2v7']['winner'] is None
    assert b['sf'] == {'sf1': None, 'sf2': None} and b['final']['game'] is None


def test_play_in_only_and_nothing_yet():
    b = pb.build_playoff_results([g for g in GAMES if g['GameCode'] <= 382], SEEDED, INFO)
    assert b['play_in']['game_a'] and b['play_in']['game_b'] and b['play_in']['game_c'] is None
    assert b['qf']['2v7']['lower_seed'] == 'PAN' and b['qf']['1v8']['lower_seed'] is None
    assert pb.build_playoff_results([g for g in GAMES if g['GameCode'] <= 380], SEEDED, INFO) is None


def test_unplayed_games_are_left_out():
    games = [g for g in GAMES if g['GameCode'] < 404] + [row(404, 'OLY', 'ULK', 0, 0)]
    assert pb.build_playoff_results(games, SEEDED, INFO)['sf']['sf1'] is None


def test_quarterfinal_that_fits_no_seeds_is_reported(capsys):
    pb.build_playoff_results(GAMES + [row(396, 'OLY', 'ZAL', 80, 70)], SEEDED, INFO)
    assert '1 quarterfinal game(s) match no pair of seeds' in capsys.readouterr().out


def test_schedule_info(tmp_path):
    f = tmp_path / 's.xml'
    f.write_text('<schedule><item><gamecode>E2026_384</gamecode><round>PO</round><date>Apr 27, 2027</date></item>'
                 '<item><gamecode>E2026_385</gamecode></item><item><round>PO</round></item></schedule>')
    assert pb.schedule_info(f) == {384: {'round': 'PO', 'date': 'Apr 27, 2027'}, 385: {'round': '', 'date': ''}}
    assert pb.schedule_info(tmp_path / 'missing.xml') == {}
    f.write_text('<schedule><item>')
    assert pb.schedule_info(f) == {}


def test_newest_first_across_months_and_formats():
    games = [{'date': d, 'gamecode': gc} for d, gc in
             [('Apr 28, 2026', 384), ('May 5, 2026', 392), ('May 22, 2026', 404), ('May 22, 2026', 405),
              ('', 1), ('2026-05-24', 406), ('Apr 30, 2026', 388)]]
    assert [g['gamecode'] for g in pb.newest_first(games)] == [406, 405, 404, 392, 388, 384, 1]


def test_export_uses_the_shared_bracket():
    src = (ROOT / 'export_dashboard_data.py').read_text(encoding='utf-8')
    assert 'def build_playoff_results' not in src and 'playoff_bracket.build_playoff_results(' in src
    assert 'playoff_bracket.newest_first(' in src and '\nimport playoff_bracket\n' in src
