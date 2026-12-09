import json

from export_dashboard_data import (build_highlights, safe_build_highlights, export_recaps_and_highlights,
                                   build_latest_round, downsample_wp, build_game_story)


def _teams():
    return [
        {'team': 'AAA', 'elo': 1500, 'position': 1},
        {'team': 'BBB', 'elo': 1400, 'position': 2},
        {'team': 'CCC', 'elo': 1550, 'position': 3},
        {'team': 'DDD', 'elo': 1350, 'position': 4},
    ]


def _oracle(preds):
    return {'round': 13, 'predictions': preds}


def _call(**kw):
    args = dict(teams=[], oracle={}, game_control={}, mvp=[], player_stats=[],
                recaps={}, career_codes=set(), season=2026, round_num=12)
    args.update(kw)
    return build_highlights(**args)


def test_headline_picks_max_combined_elo():
    preds = [
        {'Round': 13, 'Local': 'AAA', 'Road': 'BBB', 'HomeWinProb': 50.0},
        {'Round': 13, 'Local': 'CCC', 'Road': 'AAA', 'HomeWinProb': 60.0},
        {'Round': 13, 'Local': 'BBB', 'Road': 'DDD', 'HomeWinProb': 50.0},
    ]
    h = _call(teams=_teams(), oracle=_oracle(preds))
    assert h['headline_matchup'] == {'round': 13, 'home': 'CCC', 'away': 'AAA'}


def test_headline_tie_breaks_on_closest_to_50():
    teams = [{'team': t, 'elo': 1500, 'position': i} for i, t in enumerate('ABCD', 1)]
    preds = [
        {'Round': 13, 'Local': 'A', 'Road': 'B', 'HomeWinProb': 80.0},
        {'Round': 13, 'Local': 'C', 'Road': 'D', 'HomeWinProb': 45.0},
    ]
    h = _call(teams=teams, oracle=_oracle(preds))
    assert h['headline_matchup'] == {'round': 13, 'home': 'C', 'away': 'D'}


def test_headline_none_without_fixtures():
    assert _call(teams=_teams(), oracle=_oracle([]))['headline_matchup'] is None
    assert _call(teams=_teams(), oracle={})['headline_matchup'] is None


def test_game_of_round_copied_with_season():
    gc = {'game_of_round': {'gamecode': 112, 'round': 12, 'home': 'ZAL', 'away': 'MUN',
                            'home_score': 117, 'away_score': 114, 'drama': 12.5,
                            'wp_curve': [[0, 0.5]]}}
    h = _call(game_control=gc)
    g = h['game_of_round']
    assert {k: g[k] for k in ('season', 'gamecode', 'round', 'home', 'away', 'home_score',
                              'away_score')} == {
        'season': 2026, 'gamecode': 112, 'round': 12, 'home': 'ZAL', 'away': 'MUN',
        'home_score': 117, 'away_score': 114}


def test_standings_leader():
    assert _call(teams=_teams())['standings_leader'] == 'AAA'


def _mvp():
    return [{'player': 'ONE, A'}, {'player': 'TWO, B'}, {'player': 'THREE, C'}]


def _stats():
    return [{'name': 'ONE, A', 'code': '1'}, {'name': 'TWO, B', 'code': '2'},
            {'name': 'THREE, C', 'code': '3'}]


def test_mvp_top2_skips_players_without_career_page():
    h = _call(mvp=_mvp(), player_stats=_stats(), career_codes={'1', '3'})
    assert h['mvp_top2'] == [{'name': 'ONE, A', 'code': '1'}, {'name': 'THREE, C', 'code': '3'}]


def test_mvp_top2_none_when_fewer_than_two():
    assert _call(mvp=_mvp(), player_stats=_stats(), career_codes={'2'})['mvp_top2'] is None


def _game(home, away, hp, ap, hr, ar, top):
    return {'home': home, 'away': away, 'homePts': hp, 'awayPts': ap,
            'homeRoster': [{'name': n} for n in hr], 'awayRoster': [{'name': n} for n in ar],
            'topPerformer': top}


def test_top_performers_latest_round_sorted_by_pir_with_team_and_score():
    recaps = {'rounds': {
        '11': [_game('X', 'Y', 1, 2, ['OLD'], ['OLD2'],
                     {'name': 'OLD', 'pts': 1, 'reb': 1, 'ast': 1, 'pir': 99})],
        '12': [
            _game('DUB', 'IST', 80, 75, ['MUSA'], ['KOS'],
                  {'name': 'MUSA', 'pts': 14, 'reb': 6, 'ast': 7, 'pir': 27}),
            _game('ZAL', 'MUN', 117, 114, ['Z1'], ['M1'],
                  {'name': 'M1', 'pts': 30, 'reb': 2, 'ast': 3, 'pir': 35}),
        ]}}
    tp = _call(recaps=recaps)['top_performers']
    assert tp['round'] == 12
    assert [p['name'] for p in tp['players']] == ['M1', 'MUSA']
    assert tp['players'][0] == {'name': 'M1', 'team': 'MUN', 'pts': 30, 'reb': 2, 'ast': 3,
                                'pir': 35, 'game': {'home': 'ZAL', 'away': 'MUN',
                                                    'home_score': 117, 'away_score': 114}}
    assert tp['players'][1]['team'] == 'DUB'


def test_all_sections_none_on_empty_inputs():
    h = _call()
    assert h == {'season': 2026, 'round': 12, 'headline_matchup': None, 'game_of_round': None,
                 'standings_leader': None, 'mvp_top2': None, 'top_performers': None,
                 'latest_round': None}


def test_output_is_json_serializable():
    h = _call(teams=_teams(), game_control={'game_of_round': {'gamecode': 1, 'round': 1, 'home': 'A',
               'away': 'B', 'home_score': 1, 'away_score': 2}}, mvp=_mvp(),
              player_stats=_stats(), career_codes={'1', '2'})
    json.dumps(h, ensure_ascii=False)


def test_safe_build_highlights_returns_all_null_on_failure(tmp_path):
    # teams=5 is not iterable -> build_highlights raises; wrapper must swallow it
    out = safe_build_highlights(str(tmp_path), 5, None, None, None, None, {}, 2026, 12)
    assert out == {'season': 2026, 'round': 12, 'headline_matchup': None,
                   'game_of_round': None, 'standings_leader': None,
                   'mvp_top2': None, 'top_performers': None, 'latest_round': None}


def test_safe_build_highlights_tolerates_bad_player_index(tmp_path):
    (tmp_path / 'player_index.json').write_text('[1, 2]', encoding='utf-8')
    out = safe_build_highlights(str(tmp_path), [], None, None, [], {}, {}, 2026, 3)
    assert out['season'] == 2026 and out['round'] == 3


def test_recaps_failure_still_writes_highlights_then_raises(tmp_path):
    import pytest

    def boom():
        raise RuntimeError("recaps broke")

    with pytest.raises(RuntimeError, match="recaps broke"):
        export_recaps_and_highlights(str(tmp_path), boom, [], None, None, [], {}, 2026, 12)
    written = json.loads((tmp_path / 'highlights.json').read_text(encoding='utf-8'))
    assert written['season'] == 2026 and written['round'] == 12
    assert not (tmp_path / 'game_recaps.json').exists()


# ── latest round / wp / story ───────────────────────────────────────────────
def _rg(code, h='AAA', a='BBB', hp=80, ap=70):
    return {'gameCode': code, 'home': h, 'away': a, 'homePts': hp, 'awayPts': ap}


def test_latest_round_picks_latest_played():
    recaps = {'rounds': {'13': [_rg(1)], '14': [_rg(2), _rg(3, 'C', 'D', 60, 61)], '15': []}}
    lr = build_latest_round(recaps)
    assert lr['round'] == 14 and len(lr['games']) == 2
    assert lr['games'][1] == {'gamecode': 3, 'home': 'C', 'away': 'D',
                              'home_score': 60, 'away_score': 61}


def test_latest_round_none_without_games():
    assert build_latest_round({}) is None
    assert build_latest_round({'rounds': {'1': []}}) is None


def test_downsample_keeps_endpoints_and_caps():
    curve = [[i / 199, 0.123456 + i / 1000] for i in range(200)]
    out = downsample_wp(curve)
    assert len(out) <= 60
    assert out[0] == [0.0, 0.123]
    assert out[-1] == [1.0, round(0.123456 + 0.199, 3)]
    assert downsample_wp(None) is None
    assert downsample_wp([]) is None
    assert downsample_wp([[0, 0.5], [1, 0.6]]) == [[0, 0.5], [1, 0.6]]


def _gor(home='AAA', away='BBB', hs=80, as_=70, curve=None):
    return {'gamecode': 5, 'round': 14, 'home': home, 'away': away,
            'home_score': hs, 'away_score': as_, 'winner': home if hs > as_ else away,
            'wp_curve': curve}


def _gw(**kw):
    rec = {'season': 2026, 'gamecode': 5, 'player': 'P1', 'player_name': 'HAYES-DAVIS, NIGEL',
           'team': 'AAA', 'shot': '3PT', 'clock': '00:01', 'buzzer': True}
    rec.update(kw)
    return {'all': [rec]}


def test_story_winner():
    s = build_game_story(_gor(), None, _gw(), 2026)
    assert s == {'type': 'winner', 'player': 'P1', 'player_name': 'HAYES-DAVIS, NIGEL',
                 'team': 'AAA', 'shot': '3PT', 'clock': '00:01', 'buzzer': True}


def test_story_winner_requires_season_and_gamecode_match():
    assert build_game_story(_gor(), None, _gw(season=2025), 2026)['type'] == 'margin'
    assert build_game_story(_gor(), None, _gw(gamecode=6), 2026)['type'] == 'margin'


def test_story_winner_beats_comeback():
    gor = _gor(hs=70, as_=80)  # away wins after being down to 10% -> also a comeback
    s = build_game_story(gor, [[0, 0.9], [1, 0.0]], _gw(team='BBB'), 2026)
    assert s['type'] == 'winner'


def test_story_comeback_away_winner():
    gor = _gor(hs=70, as_=80)
    s = build_game_story(gor, [[0, 0.5], [0.5, 0.9], [1, 0.0]], None, 2026)
    assert s == {'type': 'comeback', 'team': 'BBB', 'min_wp': 10}


def test_story_margin():
    gor = _gor(hs=80, as_=70)
    s = build_game_story(gor, [[0, 0.5], [0.5, 0.4], [1, 1.0]], {'all': []}, 2026)
    assert s == {'type': 'margin', 'team': 'AAA', 'margin': 10}


def test_story_none_without_gor():
    assert build_game_story(None, None, None, 2026) is None


def test_game_of_round_keeps_existing_keys():
    curve = [[i / 99, 0.5] for i in range(100)]
    gc = {'game_of_round': _gor(curve=curve)}
    h = _call(game_control=gc, game_winners=_gw())
    g = h['game_of_round']
    for k in ('season', 'gamecode', 'round', 'home', 'away', 'home_score', 'away_score'):
        assert k in g
    assert len(g['wp']) <= 60 and g['story']['type'] == 'winner'


def test_export_passes_game_winners(tmp_path):
    (tmp_path / 'game_winners.json').write_text(json.dumps(_gw()), encoding='utf-8')
    gc = {'game_of_round': _gor(curve=[[0, 0.5], [1, 1.0]])}
    export_recaps_and_highlights(str(tmp_path), lambda: {'rounds': {'14': [_rg(5)]}}, [], None,
                                 gc, [], {}, 2026, 14)
    written = json.loads((tmp_path / 'highlights.json').read_text(encoding='utf-8'))
    assert written['game_of_round']['story']['type'] == 'winner'
    assert written['latest_round']['round'] == 14
