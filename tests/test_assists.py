import json
import os

import pandas as pd
import pytest

import assists
import scouting

ROOT = os.path.join(os.path.dirname(__file__), '..')
COLS = ['Gamecode', 'NUMBEROFPLAY', 'CODETEAM', 'PLAYER_ID', 'PLAYER', 'PLAYTYPE']


def pbp(*rows, gc=1):
    """Rows (team, player, playtype[, gamecode]) in file order; NUMBEROFPLAY = the row's place."""
    return pd.DataFrame([(r[3] if len(r) > 3 else gc, i, r[0], f'P{r[1]}' if r[1] else '', f'NAME, {r[1]}', r[2])
                         for i, r in enumerate(rows)], columns=COLS)


A = ('OLY', 'A', '2FGM')
AS = ('OLY', 'B', 'AS')
OTHER = ('PAN', 'X', 'D')


# ── Which assist belongs to which basket ─────────────────────────────────────

@pytest.mark.parametrize('rows, expected', [
    ([A, AS], [(0, 1)]),                                        # after
    ([A, ('PAN', 'Z', 'AS')], [(0, None)]),                     # by the other team
    ([('PAN', 'Z', 'AS'), A], [(1, None)]),                     # the same, just before
    ([AS, A], [(1, 0)]),                                        # just before
    ([A, OTHER, OTHER, AS], [(0, 3)]),                          # third row after
    ([A, OTHER, OTHER, OTHER, AS], [(0, None)]),                # fourth is too far
    ([A, ('OLY', 'C', '3FGM'), AS], [(0, None), (1, 2)]),       # another basket between
    ([A, ('OLY', 'B', 'AS', 2)], [(0, None)]),                  # another game
    ([A, AS, ('OLY', 'C', '2FGM')], [(0, 1), (2, None)]),       # each assist once
    ([A, ('OLY', 'A', 'AS')], [(0, 1)]),                        # a pair with himself is still a link here
    ([('OLY', 'A', 'AS'), A], [(1, None)]),                     # but not from the row before
    ([('OLY', 'A', 'LAYUPMD'), AS, ('OLY', 'C', 'DUNK'), AS], [(0, 1), (2, 3)]),
    ([('OLY', '', '2FGM'), AS], []),                            # a basket without a code
])
def test_links(rows, expected):
    assert scouting.links(pbp(*rows)) == expected


@pytest.mark.parametrize('season', [2007, 2025])
def test_the_scouting_roles_are_unchanged(season):
    frame = pd.read_csv(os.path.join(ROOT, 'data_cache', f'pbp_{season}.csv'), low_memory=False,
                        usecols=['Gamecode', 'CODETEAM', 'PLAYER_ID', 'PLAYTYPE'])
    with open(os.path.join(ROOT, 'data_cache', f'roles_{season}.json'), encoding='utf-8') as f:
        stored = json.load(f)
    got = scouting.assisted(frame)
    # the league still corrects old games now and then, and the roles files wait for --all
    assert len([p for p in set(got) | set(stored) if got.get(p) != stored.get(p)]) <= 5


# ── One season's file ────────────────────────────────────────────────────────

def test_zone_of():
    assert [assists.zone_of(z, s) for z, s in (('rim', 'middle'), ('three', 'corner'), ('three', 'above'),
                                              ('mid', 'left'))] == ['rim', 'corner', 'above', 'mid']


def test_pairs_zones_and_a_basket_without_a_shot_row():
    rows = pbp(('OLY', 'A', '2FGM'), AS, ('OLY', 'A', '3FGM'), AS, ('OLY', 'A', '2FGM'), AS,
               ('OLY', 'C', '2FGM'), ('PAN', 'X', '2FGM'))
    shots = {(1, 0, 'A'): ('rim', 1.5), (1, 2, 'A'): ('corner', 1.2), (1, 6, 'C'): ('mid', 0.9),
             (1, 7, 'X'): ('rim', 1.3)}                              # row 4 has no shot row
    f = assists.season_file(2025, rows, shots, False)
    assert f['season'] == 2025 and f['min'] == 60 and f['players'] == {}
    assert f['teams'] == {'OLY': {'players': {'A': 1, 'B': 1}, 'pairs': [['B', 'A', 1, 1, 0, 0, 1, 1]],
                                  'zones': [1, 1, 0, 0, 1], 'exp': 1.35}}
    assert f['names'] == {'A': 'NAME, A', 'B': 'NAME, B'}
    assert f['league'] == {'assisted': [1, 1, 0, 0, 1], 'baskets': [2, 1, 0, 1, 1], 'worth': [1.5, 1.2, None, None],
                           'exp': 1.35, 'unassisted': 1.1}


def test_a_pair_without_a_known_passer_is_left_out():
    rows = pbp(A, ('OLY', 'A', 'AS'), ('OLY', 'C', '2FGM'), ('OLY', '', 'AS'))
    shots = {(1, 0, 'A'): ('rim', 1.5), (1, 2, 'C'): ('mid', 0.9)}
    f = assists.season_file(2025, rows, shots, False)
    assert f['teams'] == {}
    # still baskets, but neither assisted nor known to be without an assist
    assert f['league']['baskets'] == [1, 0, 0, 1, 0]
    assert f['league']['assisted'] == [0] * 5 and f['league']['unassisted'] is None and f['league']['exp'] is None


def many(passer, team, n, gc=1):
    return [r for _ in range(n) for r in ((team, 'S', '2FGM', gc), (team, passer, 'AS', gc))]


def test_two_clubs_keep_their_pairs_and_one_line_counts_both():
    rows = pbp(*many('B', 'OLY', 40), *many('B', 'PAN', 25, gc=2))
    shots = {(1, i, 'S'): ('rim', 2.0) for i in range(0, 80, 2)}
    shots.update({(2, i, 'S'): ('mid', 1.0) for i in range(80, 130, 2)})
    f = assists.season_file(2025, rows, shots, False)
    assert f['teams']['OLY']['pairs'] == [['B', 'S', 40, 0, 0, 0, 0, 0]]
    assert f['teams']['PAN']['pairs'] == [['B', 'S', 0, 0, 0, 25, 0, 0]]
    assert f['players'] == {'B': {'t': ['OLY', 'PAN'], 'zones': [40, 0, 0, 25, 0], 'exp': round(105 / 65, 3)}}


def test_the_order_of_the_games_in_the_file_changes_nothing():
    # the nightly fetch moves a game it fetches again to the end
    first = pbp(*many('C', 'OLY', 1), *many('B', 'OLY', 1))
    second = pbp(*many('B', 'PAN', 2, gc=2))
    second.loc[second['PLAYTYPE'] == 'AS', 'PLAYER'] = 'NAME, B JR'
    shots = {(1, 0, 'S'): ('rim', 1.5), (1, 2, 'S'): ('mid', 0.9), (2, 0, 'S'): ('rim', 1.4)}
    f = assists.season_file(2025, pd.concat([first, second], ignore_index=True), shots, False)
    moved = assists.season_file(2025, pd.concat([second, first], ignore_index=True), shots, False)
    assert json.dumps(moved) == json.dumps(f)
    assert [p[0] for p in f['teams']['OLY']['pairs']] == ['B', 'C']          # a tie goes by code
    assert f['names']['B'] == 'NAME, B JR'                                   # the later game's spelling


def test_a_two_club_players_clubs_follow_the_game_codes():
    shots = {}
    rows = pd.concat([pbp(*many('B', 'PAN', 30, gc=2)), pbp(*many('B', 'OLY', 30))], ignore_index=True)
    assert assists.season_file(2025, rows, shots, False)['players']['B']['t'] == ['OLY', 'PAN']


def test_passers_under_the_bar_stay_in_the_club_line():
    rows = pbp(*many('B', 'OLY', 60), *many('C', 'OLY', 59))
    shots = {(1, i, 'S'): ('rim', 1.0) for i in range(0, 238, 2)}
    f = assists.season_file(2025, rows, shots, False)
    assert list(f['players']) == ['B']
    assert f['teams']['OLY']['zones'] == [119, 0, 0, 0, 0]
    assert [p[0] for p in f['teams']['OLY']['pairs']] == ['B', 'C']          # most first


def test_no_shot_at_all_gives_counts_and_no_value():
    f = assists.season_file(2025, pbp(*many('B', 'OLY', 60)), {}, False)
    assert f['players']['B'] == {'t': ['OLY'], 'zones': [0, 0, 0, 0, 60], 'exp': None}


@pytest.mark.parametrize('games, open_, expected', [
    (1, True, 20), (12, True, 20), (19, True, 30), (30, True, 47), (38, True, 60), (44, True, 60),
    (1, False, 60), (41, False, 60)])
def test_the_listing_bar(games, open_, expected):
    assert assists.min_assists(games, open_) == expected


def test_the_bar_of_a_season_being_played_uses_the_games_of_the_busiest_club():
    rows = [r for gc in range(1, 31) for r in many('B', 'OLY', 1, gc=gc)]
    assert assists.season_file(2025, pbp(*rows), {}, True)['min'] == 47
    assert assists.season_file(2025, pbp(*rows), {}, False)['min'] == 60


# ── Across seasons ───────────────────────────────────────────────────────────

def season(s, players, exp=1.2):
    return {'season': s, 'league': {'exp': exp},
            'players': {p: {'t': t, 'zones': [60, 0, 0, 0, 0], 'exp': e} for p, (t, e) in players.items()}}


def test_lasting_splits_stayers_from_movers():
    # against the league the stayers keep their number and the movers turn it round
    first = {p: (['OLY'], e) for p, e in zip('abc', (1.1, 1.2, 1.3))}
    first.update({p: (['OLY'], e) for p, e in zip('def', (1.1, 1.2, 1.3))})
    second = {p: (['OLY'], e) for p, e in zip('abc', (1.3, 1.4, 1.5))}
    second.update({p: (['PAN'], e) for p, e in zip('def', (1.5, 1.4, 1.3))})
    first['g'] = (['OLY', 'PAN'], 1.0)      # two clubs in a season: not used
    second['g'] = (['OLY'], 1.9)
    files = [season(2024, second, 1.4), season(2023, first)]
    assert assists.lasting(files, None) == {'same': [1.0, 3], 'moved': [-1.0, 3]}
    assert assists.lasting(files, 2024) == {'same': [None, 0], 'moved': [None, 0]}     # not over yet


def test_lasting_needs_60_in_both_and_consecutive_seasons():
    one = {p: (['OLY'], e) for p, e in zip('abc', (1.1, 1.2, 1.3))}
    few = season(2023, one)
    few['players']['a']['zones'] = [59, 0, 0, 0, 0]
    assert assists.lasting([few, season(2024, one)], None)['same'] == [None, 2]
    assert assists.lasting([season(2022, one), season(2024, one)], None)['same'] == [None, 0]


def test_index_file():
    index = assists.index_file([season(2024, {}), season(2023, {})], True)
    assert index == {'season': 2024, 'open': True, 'seasons': [2023, 2024],
                     'lasting': {'same': [None, 0], 'moved': [None, 0]}}
