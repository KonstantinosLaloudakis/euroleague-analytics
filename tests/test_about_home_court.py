"""Home Court: its About section and the figures quoted there."""
import json
import re
from pathlib import Path

import pytest

import home_court as hc
from calculate_elo import ELO_HCA
from season_config import FIRST_BOX_SEASON, season_label

DOCS = Path(__file__).resolve().parent.parent / 'docs'
ABOUT = (DOCS / 'about.html').read_text(encoding='utf-8')
DATA = json.loads((DOCS / 'data' / 'home_court.json').read_text(encoding='utf-8'))
# the figures of the league: the SuproLeague has a row of its own
ROWS = {r['s']: r for r in DATA['rows'] if 'comp' not in r}
NAMED = re.compile(r'completed seasons from (\d{4}-\d\d) to (\d{4}-\d\d), without')
CLUBS = re.compile(r'completed seasons from (\d{4}-\d\d) to (\d{4}-\d\d) there are')


def section(name='home-court'):
    """The text of an About section, without markup."""
    html = ABOUT.split(f'<div class="about-section" id="{name}">')[1].split('<p class="about-back">')[0]
    text = re.sub(r'<[^>]+>', '', html).replace('&rsquo;', "'").replace('&mdash;', '-').replace('&plusmn;', '±')
    text = text.replace('&ldquo;', '"').replace('&rdquo;', '"').replace('&minus;', '-')
    return re.sub(r'\s+', ' ', text)


def label(season):
    """As About writes it: 1999-2000 in full."""
    return f'{season}-{season + 1}' if str(season + 1).endswith('00') and season < 2000 else season_label(season)


def season(text):
    return next(s for s in ROWS if season_label(s) == text)


def pooled(seasons):
    """(games, home wins in %, points a game) of the home edge in these seasons."""
    n = sum(ROWS[s]['n'] for s in seasons)
    return n, *(sum(ROWS[s]['n'] * ROWS[s][k] for s in seasons) / n for k in ('win', 'v'))


def last():
    """The last season the averages of the text name."""
    first, to = NAMED.search(section()).groups()
    assert season(first) == FIRST_BOX_SEASON
    return season(to)


def test_about_has_the_section_listed_and_linked():
    contents = ABOUT.split('id="about-contents"')[1].split('</nav>')[0]
    assert contents.count('href="#home-court"') == 1
    pages = ABOUT.split('id="dashboard-pages"')[1].split('</ul>')[0]
    line = next(li for li in pages.split('<li>') if '<span class="metric-name">Home Court</span>' in li)
    assert 'href="home-court.html"' in line and 'href="#home-court"' in line
    assert 'href="home-court.html"' in ABOUT.split('id="home-court">')[1].split('<p class="about-back">')[0]


def test_each_part_of_about_that_lists_the_older_pages_names_it():
    assert section('nineties').count('Home Court') == 1
    assert section('early-seasons').count('Home Court') == 2      # the SuproLeague's part is inside it


def test_the_averages_are_those_of_the_named_seasons():
    n, win, v = pooled([s for s in ROWS if FIRST_BOX_SEASON <= s <= last() and s != hc.NO_CROWDS])
    _, _, old = pooled([s for s in ROWS if s < FIRST_BOX_SEASON])
    text = section()
    assert f'home teams won {win:.0f}% of {n:,} games, by {v:.1f} points a game' in text
    assert f"In the seasons {label(min(ROWS))} to {label(FIRST_BOX_SEASON - 1)} it was {old:.1f} points" in text


def test_the_season_without_crowds_and_what_it_is_compared_with():
    a, b = hc.NO_CROWDS - hc.AROUND, hc.NO_CROWDS + 2
    text = section()
    assert f'{season_label(hc.NO_CROWDS)} is left out of these averages' in text
    assert (f'{season_label(a)} to {season_label(hc.NO_CROWDS - 1)} and {season_label(b)} to '
            f'{season_label(b + hc.AROUND - 1)}') in text
    assert ROWS[hc.NO_CROWDS]['known'] < 25 and 'Fewer than 1 game in 4' in text


def test_the_seasons_without_a_crowd_figure_are_those_of_the_data():
    unknown = [season_label(s) for s, r in ROWS.items() if r['crowd'] is None and s <= last()]
    assert f"{' and '.join(unknown)} have too few known crowds" in section()


def test_the_games_abroad_are_those_up_to_the_named_season():
    text = section()
    found = re.search(r'From (\d{4}-\d\d) to (\d{4}-\d\d), (\d+) clubs played (\d+) home games in another country '
                      r'and won (\d+)', text)
    first, to = season(found[1]), season(found[2])
    rows = [r for r in DATA['abroad']['rows'] if first <= r['s'] <= to]
    assert first == min(ROWS)
    assert [int(x) for x in found.groups()[2:]] == [len({r['c'] for r in rows}), sum(r['n'] for r in rows),
                                                    sum(r['w'] for r in rows)]
    for unsure in ('Budapest, Sarajevo and all but one game in Vienna in 1999-2000', 'Thessaloniki and Pesaro in 1996-97',
                   "Maccabi's game in Treviso in 2002-03", 'no second source'):
        assert unsure in text, unsure


def test_the_clubs_are_those_of_the_named_seasons():
    """The list holds every finished season, so once a later one is finished it is not the one About names, and is not
    checked until About is updated (season-rollover.md)."""
    text = section()
    first, to = CLUBS.search(text).groups()
    latest = max(s for s in ROWS if s != DATA['current'])
    assert season(first) == min(ROWS)
    if season(to) != latest:
        assert season(to) < latest
        pytest.skip("About's clubs are from before the latest finished season")
    out = [hc.team_name(c['c']) for c in DATA['clubs'] if abs(c['v']) > c['e']]
    assert len(out) == 1, 'the sentence names one club'
    assert (f"there are {len(DATA['clubs'])} such clubs, and only {out[0]} is further from the league than its "
            'range') in text
    assert hc._whole(.05 * len(DATA['clubs'])) == 1 and 'luck alone would put about one club that far out' in text


def test_the_rules_are_those_of_the_build():
    text = section()
    for quoted in (f'at least {hc.MIN_KNOWN}% of the crowds are known', f'at least {hc.MIN_HOME_CROWDS} known home crowds',
                   f'at least {hc.MIN_CLUB_GAMES} home games', f'{hc.MIN_SEASON_CROWDS} home games with a known crowd',
                   f'without {season_label(hc.NO_CROWDS)} and {season_label(hc.NO_CROWDS + 1)}',
                   f'Since {season_label(FIRST_BOX_SEASON)} only', f'{ELO_HCA} extra points', 'This page changes none',
                   'about 95 of 100 such samples'):
        assert quoted in text, quoted


def test_what_the_text_must_not_say():
    text = section()
    assert 'crowds do not matter' not in text and 'luck alone gives' not in text
    assert 'referee' not in text
