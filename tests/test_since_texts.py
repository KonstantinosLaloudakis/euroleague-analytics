"""The pages that reach back to 2000-01 say so: a leftover "2007-08" there needs a reason below."""
import re
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parent.parent / 'docs'
SWITCHED = [
    'player.html', 'player.js', 'career-data.js', 'career-games.js', 'career-jumps.js', 'compare.html', 'compare.js',
    'finder.html', 'finder.js', 'finder-core.js', 'finder-streaks.js', 'finder-tables.js', 'clubs.html', 'clubs.js',
    'clubs-core.js', 'club-ui.js', 'seasons.html', 'seasons.js', 'seasons-core.js', 'season-replay.js', 'series.html',
    'series.js', 'series-core.js', 'coaches.html', 'coaches.js', 'coaches-core.js', 'greatest-teams.html',
    'greatest-teams.js', 'greatest-teams-core.js', 'records.html', 'records.js', 'awards.html', 'awards.js',
    'awards-core.js', 'honours.js', 'index.html', 'hub-hooks.js', 'nav.js', 'playoffs.html', 'team.js',
]
OLD = re.compile(r'2007(?:-|–|&ndash;)08|since 2007\b|from 2007\b|\b20 seasons')
PERCENTILES = 'percentiles come from seasons with play-by-play'
FOOTER = 'the footer of the analytics pages'
# (file, part of the line): why it stays
KEPT = {
    ('player.js', "'All seasons since 2007-08'"): PERCENTILES,
    ('compare.js', "'All seasons since 2007-08'"): PERCENTILES,
    ('player.js', 'Points per 40 minutes on court'): 'the scoring clock needs play-by-play',
    ('index.html', 'Independent analytics for 20 seasons'): 'the analytics need play-by-play',
    ('nav.js', 'Drama and comebacks since 2007-08'): 'Game Control needs play-by-play',
    ('records.html', 'game-winners since 2007-08'): 'those tabs need play-by-play',
    ('playoffs.html', '20 seasons · 5,000+ games'): FOOTER,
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
