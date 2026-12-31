"""The pages that reach back to 2000-01 say so: a leftover "2007-08" there needs a reason below."""
import re
from pathlib import Path

import pytest

import clubs
import fiba_seasons
import suproleague
from page_data import load_games
from season_config import BOX_SEASONS, CURRENT_SEASON, FIRST_BOX_SEASON, FIRST_FIBA_SEASON, season_label

DOCS = Path(__file__).resolve().parent.parent / 'docs'
SWITCHED = [
    'player.html', 'player.js', 'career-data.js', 'career-games.js', 'career-jumps.js', 'compare.html', 'compare.js',
    'finder.html', 'finder.js', 'finder-core.js', 'finder-streaks.js', 'finder-tables.js', 'clubs.html', 'clubs.js',
    'clubs-core.js', 'club-ui.js', 'seasons.html', 'seasons.js', 'seasons-core.js', 'season-replay.js', 'series.html',
    'series.js', 'series-core.js', 'coaches.html', 'coaches.js', 'coaches-core.js', 'greatest-teams.html',
    'greatest-teams.js', 'greatest-teams-core.js', 'records.html', 'records.js', 'awards.html', 'awards.js',
    'awards-core.js', 'honours.js', 'index.html', 'hub-hooks.js', 'nav.js', 'playoffs.html', 'team.js',
    'how-players-age.html', 'how-players-age.js', 'how-players-age-core.js',
    'home-court.html', 'home-court.js', 'home-court-core.js',
    'fouls-drawn.html', 'fouls-drawn.js', 'fouls-drawn-core.js',
]
OLD = re.compile(r'2007(?:-|–|&ndash;)08|since 2007\b|from 2007\b|\b20 seasons')
PERCENTILES = 'percentiles come from seasons with play-by-play'
# (file, part of the line): why it stays
KEPT = {
    ('player.js', "'All seasons since 2007-08'"): PERCENTILES,
    ('compare.js', "'All seasons since 2007-08'"): PERCENTILES,
    ('player.js', 'Points per 40 minutes on court'): 'the scoring clock needs play-by-play',
    ('nav.js', 'Drama and comebacks since 2007-08'): 'Game Control needs play-by-play',
    ('records.html', 'game-winners since 2007-08'): 'those tabs need play-by-play',
}


def _lines(name):
    return (DOCS / name).read_text(encoding='utf-8').splitlines()


@pytest.mark.parametrize('name', SWITCHED)
def test_no_old_first_season_is_left(name):
    left = [line.strip() for line in _lines(name)
            if OLD.search(line) and not any(f == name and part in line for f, part in KEPT)]
    assert left == []


def test_every_kept_line_is_still_there():
    gone = [(name, part) for name, part in KEPT if not any(part in line and OLD.search(line) for line in _lines(name))]
    assert gone == []


# The data now starts in 1991-92: a page that still says "2000-01" needs a reason below. A name of the SuproLeague's
# season says which competition is meant, not since when the data goes, and is left out before the search; after
# "since", "from" or "to" it does say since when, and stays in.
SINCE_BOX = re.compile(r'2000(?:-|–|&ndash;|/)(?:20)?01|since 2000\b|from 2000\b', re.I)
SUPRO_NAME = re.compile(r'(?<!since the )(?<!from the )(?<!to the )(?:SuproLeague of 2000-01|2000-01 SuproLeague)', re.I)
COACHES = 'FIBA names no coaches'
AVERAGES = "the league averages stand on the league's team totals, which FIBA's seasons do not have"
COMMENT = 'a comment about the code, not text of a page'
FOULS = 'fouls drawn are in no box score of the seasons before'
KEPT_BOX = {
    ('README.md', 'head coach since 2000-01'): COACHES,
    ('coaches.html', 'head coach since 2000-01'): COACHES,
    ('fouls-drawn.html', 'fouled most in the EuroLeague since 2000-01'): FOULS,
    ('how-the-game-changed.html', 'since 2000-01'): AVERAGES,
    ('how-the-game-changed.js', '2000-01: many of Europe'): AVERAGES,
    ('nav.js', 'League trends and averages since 2000-01'): AVERAGES,
    ('clubs-core.js', "the SuproLeague's or the 2000-01 EuroLeague's"): COMMENT,
    ('constants.js', 'before 2000-01'): COMMENT,
    ('constants.js', '2000-01 had two top competitions'): COMMENT,
}
ROOT = DOCS.parent
# About has its own list, in test_about_early.py
TEXTS = [p for p in sorted([*DOCS.glob('*.html'), *DOCS.glob('*.js')]) if p.name != 'about.html'] + [
    ROOT / 'README.md', ROOT / 'make_og_image.py']


def covers(text, part, match):
    """Whether `match`, found in `text`, lies inside an occurrence of `part`."""
    return any(at.start() <= match.start() and match.end() <= at.start() + len(part)
               for at in re.finditer(f'(?={re.escape(part)})', text))


def unexcused(text, pattern, parts):
    """The matches of `pattern` in `text` that none of the kept pieces `parts` covers."""
    return [m for m in pattern.finditer(text) if not any(covers(text, part, m) for part in parts)]


def unneeded(texts, pattern, parts):
    """The pieces of `parts` without which every match in `texts` is still covered."""
    return [part for part in parts
            if not any(covers(text, part, m) for text in texts
                       for m in unexcused(text, pattern, [p for p in parts if p != part]))]


def _since_box(path):
    """[(line, its matches without a reason)], the lines with such a match only."""
    parts = [part for name, part in KEPT_BOX if name == path.name]
    found = []
    for line in path.read_text(encoding='utf-8').splitlines():
        if unexcused(SUPRO_NAME.sub('', line), SINCE_BOX, parts):
            found.append(line.strip())
    return found


@pytest.mark.skipif(FIRST_FIBA_SEASON >= FIRST_BOX_SEASON, reason='without FIBA\'s seasons the data starts in 2000-01')
@pytest.mark.parametrize('path', TEXTS, ids=lambda p: p.name)
def test_no_later_first_season_is_left(path):
    assert _since_box(path) == []


def test_every_kept_box_line_is_still_needed():
    gone = []
    for path in TEXTS:
        lines = [SUPRO_NAME.sub('', line) for line in path.read_text(encoding='utf-8').splitlines()]
        parts = [part for name, part in KEPT_BOX if name == path.name]
        gone += [(path.name, part) for part in unneeded(lines, SINCE_BOX, parts)]
    assert gone == []
    assert {name for name, _ in KEPT_BOX} <= {p.name for p in TEXTS}


@pytest.mark.parametrize('line', [
    'Every season since 2000-01', 'Every season since 2000–01', 'since 2000&ndash;01', 'since 2000/01',
    'in the seasons 2000-2001 and later', 'Since 2000, every game', 'FROM 2000 on',
    'every season since the SuproLeague of 2000-01', 'from the 2000-01 SuproLeague on',
    'back to the SuproLeague of 2000-01'])
def test_a_later_first_season_is_seen(line):
    assert unexcused(SUPRO_NAME.sub('', line), SINCE_BOX, [])


@pytest.mark.parametrize('line', ['the clubs of the SuproLeague of 2000-01', 'the 2000-01 SuproLeague is not the league',
                                  'since 2007-08', 'since 1991-92'])
def test_a_name_of_the_second_competition_is_no_first_season(line):
    assert not unexcused(SUPRO_NAME.sub('', line), SINCE_BOX, [])


def test_a_kept_piece_excuses_only_what_it_holds():
    lines = ['every head coach since 2000-01, and every player since 2000-01']
    assert len(unexcused(lines[0], SINCE_BOX, ['head coach since 2000-01'])) == 1
    assert unneeded(lines, SINCE_BOX, ['head coach since 2000-01', 'before 2000-01']) == ['before 2000-01']
    assert unneeded(lines, SINCE_BOX, ['coach since 2000-01', 'since 2000-01']) == ['coach since 2000-01']


def test_the_first_season_is_the_same_in_the_files_and_both_languages():
    js = (DOCS / 'constants.js').read_text(encoding='utf-8')
    first = min((g['season'] for g in fiba_seasons.games(str(ROOT / 'data_cache'))), default=FIRST_BOX_SEASON)
    assert first == FIRST_FIBA_SEASON == int(re.search(r'const FIRST_FIBA_SEASON = (\d+)', js)[1])


SINCE_EARLIER = re.compile(r'since (19\d\d)(?=-|–|&ndash;)', re.I)


@pytest.mark.parametrize('path', TEXTS, ids=lambda p: p.name)
def test_no_text_reaches_back_further_than_the_data(path):
    """Without FIBA's seasons (FIRST_FIBA_SEASON set to FIRST_BOX_SEASON) these are the texts to change back."""
    assert [line.strip() for line in path.read_text(encoding='utf-8').splitlines()
            if any(int(y) < FIRST_FIBA_SEASON for y in SINCE_EARLIER.findall(line))] == []


FOOTER = re.compile(r'<div>Every season since (\S+) · ([\d,]+)\+ games · Updated daily</div>')


def test_the_footers_and_the_preview_say_the_same_games():
    """The number counts the games of the box scores, the SuproLeague's and FIBA's, rounded down."""
    cache = str(ROOT / 'data_cache')
    said = {m.groups() for p in DOCS.glob('*.html') for m in FOOTER.finditer(p.read_text(encoding='utf-8'))}
    assert len(said) == 1
    since, games = said.pop()
    count = int(games.replace(',', ''))
    pg, _, _ = load_games(cache, BOX_SEASONS, CURRENT_SEASON, clubs.USECOLS)
    total = (len(pg[['season', 'gamecode']].drop_duplicates()) + len(suproleague.games(cache))
             + len(fiba_seasons.games(cache)))
    assert since == season_label(FIRST_FIBA_SEASON)
    assert count <= total and count % 500 == 0      # no floor: new games must not fail it mid-season
    og = (ROOT / 'make_og_image.py').read_text(encoding='utf-8')
    assert f"Every season since {since}  |  {games}+ games" in og
