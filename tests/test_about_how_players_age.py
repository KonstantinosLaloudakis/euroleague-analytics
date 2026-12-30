"""How Players Age: its About section and the figures quoted there."""
import json
import re
from pathlib import Path

import pytest

import aging
from fetch_birth_dates import FIXED
from season_config import season_label
from seasons import shown

DOCS = Path(__file__).resolve().parent.parent / 'docs'
ABOUT = (DOCS / 'about.html').read_text(encoding='utf-8')
DATA = json.loads((DOCS / 'data' / 'aging.json').read_text(encoding='utf-8'))
NAMED = re.compile(r'completed seasons from (\d{4}-\d\d) to (\d{4}-\d\d)')
# The second method (each player against his own average) is not built. Its figures, each against 27, were worked out
# once by hand (2026-12-30: the spec's "Two biases" and .superpowers/sdd/age/d2.txt and min_eras.py); no test can check
# them.
SECOND_AT_35 = '16%'
SECOND_AT_20 = '2.2'
SECOND_AT_33 = {'pts': '11%', 'blk': '23%'}
# Minutes a game of the players of 27 in the first and the last period, also by hand (min_eras.py).
AT_27 = ('28.0', '22.4')


def section(name='how-players-age'):
    """The text of an About section, without markup."""
    html = ABOUT.split(f'<div class="about-section" id="{name}">')[1].split('<p class="about-back">')[0]
    text = re.sub(r'<[^>]+>', '', html).replace('&rsquo;', "'").replace('&mdash;', '-').replace('&plusmn;', '±')
    return re.sub(r'\s+', ' ', text)


def named():
    """The rows of the file for the two seasons the text names."""
    by_label = {season_label(r['s']): r for r in DATA['rows']}
    first, last = NAMED.search(section()).groups()
    return by_label[first], by_label[last]


def test_about_has_the_section_listed_and_linked():
    contents = ABOUT.split('id="about-contents"')[1].split('</nav>')[0]
    assert contents.count('href="#how-players-age"') == 1
    pages = ABOUT.split('id="dashboard-pages"')[1].split('</ul>')[0]
    line = next(li for li in pages.split('<li>') if '<span class="metric-name">How Players Age</span>' in li)
    assert 'href="how-players-age.html"' in line and 'href="#how-players-age"' in line
    assert 'href="how-players-age.html"' in ABOUT.split('id="how-players-age">')[1].split('<p class="about-back">')[0]


def test_the_ages_and_shares_are_those_of_the_named_seasons():
    a, b = named()
    assert a['s'] == DATA['first']
    text = section()
    for quoted in (f"the average age went from {shown(a['avg'])} to {shown(b['avg'])}",
                   f"players up to 24 went from {shown(a['u24'])}% to {shown(b['u24'])}%",
                   f"players of 30 and over from {shown(a['o30'])}% to {shown(b['o30'])}%"):
        assert quoted in text, quoted


def test_the_figures_of_the_curves_are_those_of_the_data():
    """The curves and `back` hold every finished season, so once a later one is finished they are not those About
    names, and are not checked until About is updated (season-rollover.md)."""
    latest = max(r['s'] for r in DATA['rows'] if r['s'] != DATA['current'])
    if named()[1]['s'] != latest:
        assert named()[1]['s'] < latest
        pytest.skip("About's figures are from before the latest finished season")
    less = int(100 * (1 - DATA['back']['gone'] / DATA['back']['stay']) + 0.5)
    at_35 = int(abs(DATA['curves']['pts']['v'][DATA['ages'].index(35)]) + 0.5)
    at_20 = shown(abs(DATA['curves']['min']['v'][DATA['ages'].index(20)]))
    text = section()
    assert f'scored {less}% fewer points per minute than those who did' in text
    assert f"at 35, a fall of {SECOND_AT_35} of the league's rate from age {aging.PEAK}, not {at_35}%" in text
    assert (f'at 20 the charts show {at_20} minutes a game less than at {aging.PEAK}, the second way only '
            f'{SECOND_AT_20} less') in text
    assert 'So do not rely on how big the rise at the left of the charts looks.' in text
    skills = {s['k']: int(abs(s['v']) + 0.5) for s in DATA['skills']}
    at_33 = int(abs(DATA['curves']['pts']['v'][DATA['ages'].index(33)]) + 0.5)
    assert skills['pts'] == at_33
    assert (f"At 33 the charts show points per minute down {at_33}% and blocks down {skills['blk']}%; the second way "
            f"shows {SECOND_AT_33['pts']} and {SECOND_AT_33['blk']}.") in text


def test_the_rules_are_those_of_the_build():
    text = section()
    none_from_the_league = sum(league is None for _, _, league in FIXED.values())
    for quoted in (f'at least {aging.MIN_MINUTES} minutes in both', f'{aging.DRAWS:,} times',
                   f'at least {aging.MIN_GAMES} games', f'ages {aging.AGES[0]} to {aging.AGES[-1]}',
                   f'Age {aging.PEAK} is', f'corrected {len(FIXED)} of them',
                   f'For {len(FIXED) - none_from_the_league}, FIBA and Wikidata agree'):
        assert quoted in text, quoted
    assert none_from_the_league == 1 and 'Enes Kanter' in text


def test_what_the_page_leaves_to_each_part():
    text = section()
    assert '&ldquo;What fades most&rdquo; and the three periods are made the same way' in text
    assert 'The periods compare minutes a game and points per minute.' in text
    assert f'{AT_27[0]} minutes a game in the seasons 1991-92 to 2003-04, against {AT_27[1]} in' in text
    assert 'does not say why the fall in minutes is smaller now' in text
    assert 'the best years may have moved within that time' in text
    assert 'The second way sees only players who stayed, so the truth probably lies between the two.' in text
    assert 'fades first' not in ABOUT
    assert 'The season being played is in the youngest and oldest lists' in text
    assert 'in the youngest and oldest lists only when a second source has the same day' in text
    assert 'does not say how big' not in text


def test_the_early_seasons_say_that_birth_dates_were_corrected():
    early = ABOUT.split('id="early-seasons">')[1].split('id="suproleague"')[0]
    assert 'birth dates, <a href="#how-players-age">a few of them corrected</a>' in early
