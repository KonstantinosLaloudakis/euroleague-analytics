"""How the Game Changed: its About section, the figures quoted there, and the link from Pace."""
import json
import re
from pathlib import Path

import pytest

from league_history import LINE_MOVED
from player_games import FORFEITS
from season_config import season_label
from seasons import shown

DOCS = Path(__file__).resolve().parent.parent / 'docs'
ABOUT = (DOCS / 'about.html').read_text(encoding='utf-8')
NAMED = re.compile(r'completed seasons from (\d{4}-\d\d) to (\d{4}-\d\d)')


def section():
    """The text of About's section, without markup."""
    html = ABOUT.split('<div class="about-section" id="how-the-game-changed">')[1].split('<p class="about-back">')[0]
    text = re.sub(r'<[^>]+>', '', html).replace('&rsquo;', "'").replace('&mdash;', '-').replace('&ndash;', '-')
    return re.sub(r'\s+', ' ', text)


def test_about_has_the_section_listed_beside_pace_and_linked():
    assert '<h3>How the Game Changed</h3>' in ABOUT
    contents = ABOUT.split('id="about-contents"')[1].split('</nav>')[0]
    assert contents.index('href="#pace-and-possessions"') < contents.index('href="#how-the-game-changed"') < contents.index('href="#possession-starts"')
    pages = ABOUT.split('id="dashboard-pages"')[1].split('</ul>')[0]
    line = next(li for li in pages.split('<li>') if '<span class="metric-name">How the Game Changed</span>' in li)
    assert 'href="how-the-game-changed.html"' in line and 'href="#how-the-game-changed"' in line


def test_pace_links_to_the_page_once_beside_how_possessions_start():
    html = (DOCS / 'pace.html').read_text(encoding='utf-8')
    assert html.count('href="how-the-game-changed.html"') == 1
    sub = html.split('id="pace-sub">')[1].split('</p>')[0]
    assert 'href="possession-starts.html"' in sub and 'href="how-the-game-changed.html"' in sub


def test_the_claims_are_no_firmer_than_the_evidence():
    text = section()
    assert 'The play-in, playoffs and Final Four are left out: they are usually slower, and not every team plays them.' in text      # not slower in 2017-18
    assert 'not in how teams played' not in text
    # under All-Time Records' minimum of games some names do change, so only "most" holds
    assert 'most names at the top of career points and of points a game in a season stayed the same' in text


def test_the_quoted_figures_are_those_of_the_data():
    """The season being played changes none of them; once a later season is finished, About still reads true because it
    names its seasons, and the figures are not checked until it does."""
    data = json.loads((DOCS / 'data' / 'league_history.json').read_text(encoding='utf-8'))
    rows = [r for r in data['rows'] if r['s'] != data['current']]
    text = section()
    first, last = NAMED.search(text).groups()
    assert first == season_label(rows[0]['s'])
    if last != season_label(rows[-1]['s']):
        assert last < season_label(rows[-1]['s'])
        pytest.skip("About's figures are from before the latest finished season")
    a, b = rows[0], rows[-1]
    by_season = {r['s']: r for r in rows}
    low = min(rows, key=lambda r: r['pts'])
    before, moved = shown(by_season[LINE_MOVED - 1]['sh3']), shown(by_season[LINE_MOVED]['sh3'])
    back = next(r['s'] for r in rows if r['s'] > LINE_MOVED and shown(r['sh3']) > before)

    def change(key, unit=''):
        return f"from {shown(a[key])}{unit} to {shown(b[key])}{unit}"

    for quoted in (f"points a team a game went {change('pts')}", f"threes {change('sh3', '%')} of all shots",
                   f"baskets with an assist {change('astp', '%')}",
                   f"players with 30 or more minutes {change('n30')} a team a game",
                   f"fell from {before}% to {moved}% of shots in {season_label(LINE_MOVED)} and were back above the old level in {season_label(back)}",
                   f"since {season_label(low['s'])}, the lowest-scoring"):
        assert quoted in text, quoted
    assert data['parts']['scoring']['note'].split(' of the rise')[0].lower() in text.lower()      # "about 70%"
    assert len(FORFEITS) == 2 and 'two forfeited games' in text
