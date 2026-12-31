"""One person, one player code: the reviewed `player_games.CODE_FIXES` and the stored files they were applied to."""
import glob
import itertools
import os
import re

import pandas as pd
import pytest

import fetch_all_seasons
from fetch_player_career_stats import normalize_name
from player_games import CODE_FIXES, DTYPES, LINE_FIXES, NO_TIME, STAT_COLUMNS, fix_code, fix_codes, game_rows

ROOT = os.path.join(os.path.dirname(__file__), '..')
RAW = [('data_cache/pbp_{}.csv', 'PLAYER_ID'), ('data/shot_data_{0}_{0}.csv', 'ID_PLAYER'),
       ('data_cache/player_games_{}.csv', 'player_id')]


def test_fix_code_only_in_its_season_and_keeps_the_prefix():
    assert fix_code(2008, 'TGY', prefix='') == 'THY' and fix_code(2008, 'PTGY') == 'PTHY'
    assert fix_code(2008, 'PTGY      ') == 'PTHY'
    assert fix_code(2009, 'TGY') == 'TGY' and fix_code(2008, 'PJDQ ') == 'PJDQ '
    assert fix_code(2007, '1') == 'P000668'         # play-by-play and shots: codes without P there are strays
    assert fix_code(2007, '1', prefix='') == '000668'
    assert pd.isna(fix_code(2007, float('nan')))


def test_fix_codes_returns_the_frame_with_the_column_fixed():
    df = pd.DataFrame({'PLAYER_ID': ['PTGY', 'PJDQ', None], 'x': [1, 2, 3]})
    out = fix_codes(df, 2008, 'PLAYER_ID')
    assert list(out['PLAYER_ID'][:2]) == ['PTHY', 'PJDQ'] and pd.isna(out['PLAYER_ID'][2])
    assert list(df['PLAYER_ID'][:1]) == ['PTGY']
    assert fix_codes(None, 2008, 'PLAYER_ID') is None and fix_codes(pd.DataFrame(), 2008, 'PLAYER_ID').empty


def test_box_scores_are_saved_under_the_main_code():
    base = {'Home': 1, 'Team': 'PAR', 'Player': 'MILOSEVIC, STRAHINJA', 'IsStarter': 0, 'Minutes': '14:08', 'Plusminus': 0}
    stats = {src: 0 for src in STAT_COLUMNS.values()}
    box = pd.DataFrame([{**base, **stats, 'Player_ID': 'PTGY'}, {**base, **stats, 'Player_ID': 'Total', 'Points': 70},
                        {**base, **stats, 'Home': 0, 'Team': 'XXX', 'Player_ID': 'Total', 'Points': 60}])
    assert list(game_rows(box, 2008, 12, {})['player_id']) == ['THY']
    assert list(game_rows(box, 2010, 12, {})['player_id']) == ['TGY']


def _box(gamecode_player, minutes, **stats):
    base = {'Home': 1, 'Team': 'OLY', 'IsStarter': 0, 'Plusminus': 0, **{src: 0 for src in STAT_COLUMNS.values()}}
    return pd.DataFrame([{**base, 'Player_ID': gamecode_player, 'Player': 'X, Y', 'Minutes': minutes, **stats},
                         {**base, 'Player_ID': 'Total', 'Points': 70},
                         {**base, 'Home': 0, 'Team': 'XXX', 'Player_ID': 'Total', 'Points': 60}])


def test_a_game_noted_under_a_teammate_goes_to_the_one_who_played_it():
    rows = game_rows(_box('PTFS', '07:40', Points=4), 2007, 219, {})
    assert rows[['player_id', 'player_name', 'pts']].values.tolist() == [['AOU', 'SHARP, DERRICK', 4]]
    assert list(game_rows(_box('PTFS', '07:40', Points=4), 2007, 8, {})['player_id']) == ['TFS']      # his own games stay
    df = pd.DataFrame({'Gamecode': [219, 219, 8], 'PLAYER_ID': ['PTFS ', 'PAPB', 'PTFS'], 'PLAYER': ['FIZER, MARCUS', 'V', 'F']})
    out = fix_codes(df, 2007, 'PLAYER_ID')
    assert out['PLAYER_ID'].tolist() == ['PAOU', 'PAPB', 'PTFS'] and out['PLAYER'].tolist() == ['SHARP, DERRICK', 'V', 'F']
    assert fix_codes(df, 2008, 'PLAYER_ID').equals(df) and df['PLAYER_ID'][0] == 'PTFS '


def test_a_reviewed_line_without_playing_time_is_kept():
    row = game_rows(_box('PJUO', 'DNP', Points=14, Assistances=4), 2010, 127, {}).iloc[0]
    assert (row['player_id'], row['pts'], row['ast'], row['minutes']) == ('JUO', 14, 4, 34.8)
    row = game_rows(_box('PAPH', '', Points=2), 2007, 209, {}).iloc[0]
    assert row['pts'] == 2 and pd.isna(row['minutes'])          # the league has no time for him anywhere
    assert game_rows(_box('PJUO', 'DNP'), 2010, 128, {}).empty   # anybody else who did not play has no row


def test_stored_box_scores_have_the_reviewed_lines():
    for (season, gamecode, code), minutes in NO_TIME.items():
        g = pd.read_csv(os.path.join(ROOT, f'data_cache/player_games_{season}.csv'), dtype=DTYPES)
        g = g[g['gamecode'] == gamecode]
        mine = g[g['player_id'] == code]
        assert len(mine) == 1 and mine['minutes'].notna().all() == (minutes is not None), (season, gamecode, code)
        assert (g.groupby('team')['pts'].sum() == g.groupby('team')['team_pts'].first()).all(), (season, gamecode)


@pytest.mark.parametrize('season', sorted({s for s, _, _ in LINE_FIXES}))
def test_stored_files_have_no_game_under_a_teammate(season):
    for pattern, col in RAW:
        path = os.path.join(ROOT, pattern.format(season))
        if os.path.exists(path):
            game = 'gamecode' if col == 'player_id' else 'Gamecode'
            df = pd.read_csv(path, usecols=[game, col], dtype={col: str})
            for (s, gc, old), (new, _) in LINE_FIXES.items():
                if s == season:
                    codes = set(df.loc[df[game] == gc, col].dropna().str.strip().str.replace(r'^P', '', regex=True))
                    assert old not in codes and new in codes, path


def test_a_completed_season_is_downloaded_with_the_fixes(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    class Pbp:
        def get_game_play_by_play_data_range_seasons(self, a, b):
            return pd.DataFrame({'Season': [a], 'PLAYER_ID': ['PTGY']})
    fetch_all_seasons.fetch_completed_season(2008, Pbp(), cache_dir=str(tmp_path))
    assert list(pd.read_csv(tmp_path / 'pbp_2008.csv')['PLAYER_ID']) == ['PTHY']


@pytest.mark.parametrize('season', sorted({s for s, _ in CODE_FIXES}))
def test_stored_files_have_no_stray_code(season):
    strays = {c for s, c in CODE_FIXES if s == season}
    for pattern, col in RAW:
        path = os.path.join(ROOT, pattern.format(season))
        if os.path.exists(path):
            codes = pd.read_csv(path, usecols=[col], dtype=str)[col].dropna().str.strip()
            assert not strays & (set(codes) | set(codes.str.replace(r'^P', '', regex=True))), path


def test_no_roster_lists_one_person_twice():
    """Same name, same team and season, two codes, never in one game: one person. Add the stray code to CODE_FIXES when
    the league's v2 game stats show that game under the other code."""
    found = []
    for path in sorted(glob.glob(os.path.join(ROOT, 'data_cache', 'player_games_*.csv'))):
        if not re.search(r'player_games_\d{4}\.csv$', path):
            continue
        df = pd.read_csv(path, dtype=DTYPES, usecols=['season', 'gamecode', 'team', 'player_id', 'player_name'])
        df['key'] = df['player_name'].map(normalize_name)
        for (s, t, key), g in df.groupby(['season', 'team', 'key']):
            games = g.groupby('player_id')['gamecode'].agg(set)
            found += [(s, t, key, a, b) for a, b in itertools.combinations(games.index, 2) if not games[a] & games[b]]
    assert found == []


def test_about_counts_the_corrected_lines():
    with open(os.path.join(ROOT, 'docs', 'about.html'), encoding='utf-8') as f:
        about = f.read()
    assert (len(NO_TIME), len(LINE_FIXES), sum(m is None for m in NO_TIME.values())) == (7, 2, 3)
    assert 'Nine lines of the league' in about and 'Seven players have figures but no playing time' in about
    assert 'three of them have no minutes here either. Two games were noted under a teammate' in about
