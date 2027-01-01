"""About: the EuroCup table of the career pages, and the page's constants for it."""
import re
from pathlib import Path

from season_config import FIRST_EUROCUP_SEASON, FIRST_FIBA_SEASON, FIRST_BOX_SEASON, season_label

DOCS = Path(__file__).resolve().parent.parent / 'docs'
ABOUT = (DOCS / 'about.html').read_text(encoding='utf-8')
CONSTANTS = (DOCS / 'constants.js').read_text(encoding='utf-8')


def constant(name):
    return int(re.search(rf'^const {name} = (\d+);', CONSTANTS, re.M).group(1))


def part():
    careers = ABOUT.split('id="player-career-pages">')[1].split('<div class="about-section"')[0]
    return careers.split('id="eurocup-seasons"')[1].split('<h4')[0]


def test_the_pages_first_season_is_the_pipelines():
    assert constant('FIRST_EUROCUP_SEASON') == FIRST_EUROCUP_SEASON
    assert FIRST_EUROCUP_SEASON <= constant('LAST_ULEB_SEASON')     # the card's note counts on it


def test_what_the_table_is_and_since_when():
    said = part()
    assert '>EuroCup seasons</h4>' in said
    assert 'a second table of those seasons' in said and 'Europe&rsquo;s second competition' in said
    assert f'from {season_label(FIRST_EUROCUP_SEASON)}' in said
    assert f'Until {season_label(constant("LAST_ULEB_SEASON"))} it was called the ULEB Cup' in said


def test_that_older_players_may_miss_the_table():
    assert ('For players of the 1990s and the SuproLeague the table shows where the two sets of records can be matched '
            'with certainty.') in ' '.join(part().split())


def test_that_it_counts_nowhere_else_and_why_the_others_do():
    said = part()
    assert 'count nowhere else' in said
    assert (f'The SuproLeague and the seasons {season_label(FIRST_FIBA_SEASON)} to {FIRST_BOX_SEASON - 1}-{FIRST_BOX_SEASON} '
            'do count, because they were the top competition') in said


def test_where_the_data_is_from():
    assert 'the league&rsquo;s own statistics of each game' in part()
