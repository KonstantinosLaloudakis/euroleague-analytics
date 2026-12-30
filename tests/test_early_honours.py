"""Greatest Teams, Awards, rivalry notes and hooks since 2000-01."""
import json
from pathlib import Path

import pandas as pd

import build_greatest_teams
import build_rivalry_notes
import build_round_hooks
import fiba_seasons
import greatest_teams
import player_games
import rivalry_notes
from season_config import (BOX_SEASONS, COMPLETED_SEASONS, CURRENT_SEASON, FIRST_BOX_SEASON, FIRST_FIBA_SEASON,
                           season_label)

ROOT = Path(__file__).resolve().parents[1]


def data(*parts):
    return json.loads((ROOT / 'docs/data').joinpath(*parts).read_text(encoding='utf-8'))


def box(seasons):
    return pd.concat([pd.read_csv(ROOT / f'data_cache/player_games_{s}.csv', dtype=player_games.DTYPES)
                      for s in seasons if (ROOT / f'data_cache/player_games_{s}.csv').exists()], ignore_index=True)


# ── Greatest Teams ──

def test_greatest_teams_leaves_2000_01_out_of_rows_and_of_the_odds(tmp_path, monkeypatch):
    assert greatest_teams.LEFT_OUT == {2000}
    asked = []
    real = greatest_teams.gap_sd
    monkeypatch.setattr(greatest_teams, 'gap_sd',
                        lambda tg, seasons: asked.append((set(tg['season']), set(seasons))) or real(tg, seasons))
    monkeypatch.chdir(ROOT)
    out = tmp_path / 'gt.json'
    assert build_greatest_teams.main(['--out', str(out)]) == 0
    (rows_of, sd_of), = asked
    assert 2000 not in rows_of | sd_of and {2001, COMPLETED_SEASONS[-1]} <= sd_of
    built = json.loads(out.read_text(encoding='utf-8'))
    assert built == data('greatest_teams.json')
    assert built['seasons'][0] == 2001 and built['seasons'][1] >= COMPLETED_SEASONS[-1]
    assert not [r for r in built['teams'] if r['s'] == 2000]
    assert ('TEL', 2004) in [(r['t'], r['s']) for r in built['teams'][:10]]


# ── Awards ──

def test_awards_have_our_numbers_since_2004_05_and_titles_since_2000_01():
    index, details = data('awards', 'index.json'), data('awards', 'details.json')
    assert index['numbers_from'] == FIRST_FIBA_SEASON
    held = [(s, club) for won in index['titles'].values() for s, club, *_ in won]
    first = min(s for s, _ in held)
    assert first == FIRST_FIBA_SEASON
    assert {club for s, club in held if s == FIRST_BOX_SEASON} == {'VIR', 'TEL'}       # two competitions
    for season in ('2004', '2005', '2006'):
        for award in ('mvp', 'first', 'second'):
            for x in details[season]['win'][award]:
                assert x['pir'] and 'impact' not in x, (season, award)
        assert 'impact' not in details[season]['lists'] and 'def' not in details[season]['lists']


def test_every_winner_has_a_code_with_a_game_for_his_club():
    index = data('awards', 'index.json')
    assert not [r for r in index['rows'] if not r['c']]
    assert {r['c'] for r in index['rows'] if r['n'] == 'PARKER, ANTHONY'} == {'AOW'}
    pg = box(range(2004, 2007))
    played = set(zip(pg[pg['minutes'] > 0]['season'], pg[pg['minutes'] > 0]['player_id'], pg[pg['minutes'] > 0]['team']))
    early = [r for r in index['rows'] if r['s'] < 2007 and r['a'] != 'coach']
    assert early and not [r for r in early if (r['s'], r['c'], r['t']) not in played]


# ── Rivalry notes and hooks ──

def test_rivalry_notes_count_from_the_first_box_season():
    reaches = lambda s: rivalry_notes._may_predate_data(pd.DataFrame({'season': [s, CURRENT_SEASON]}))
    assert reaches(FIRST_BOX_SEASON) and not reaches(FIRST_BOX_SEASON + 1) and not reaches(2007)


def test_the_built_notes_use_no_plus_minus_and_keep_ulker_apart():
    built = data('current', 'rivalry_notes.json')
    assert built['since'] == season_label(FIRST_FIBA_SEASON)
    pg = box(BOX_SEASONS).drop(columns='plus_minus')
    everything = fiba_seasons.with_rows(pg, ROOT / 'data_cache', placeholders=True)
    a, b = 'OLY', 'ULK'
    entry, _ = rivalry_notes.pair_notes(everything, a, b, CURRENT_SEASON, set(pg[pg['season'] == CURRENT_SEASON]['player_id']))
    if f'{a}-{b}' in built['pairs']:         # only pairs of this season's clubs are built
        assert entry == built['pairs'][f'{a}-{b}']
    assert rivalry_notes.meetings(pg, a, b)['season'].min() >= 2006          # Fenerbahce's first season
    assert not rivalry_notes.meetings(pg, a, 'UKS').empty                    # Ulker played them before
    texts = [f['text'] for p in built['pairs'].values() for f in p['facts']]
    assert texts and not [t for t in texts if 'since 2007-08' in t]


def test_rivalry_notes_and_hooks_read_the_early_box_scores(tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(player_games, 'of_seasons', lambda paths, seasons: asked.append(list(seasons)) or [])
    build_rivalry_notes.main(out_path=str(tmp_path / 'r.json'), schedule_path=str(ROOT / f'schedule_{CURRENT_SEASON}.json'))
    build_round_hooks.main(out_dir=str(tmp_path))
    assert asked == [BOX_SEASONS, BOX_SEASONS]


def test_on_this_day_reaches_back_before_2007():
    days = data('current', 'on_this_day.json')
    assert min(g['season'] for d in days.values() for g in d['games']) < 2007
