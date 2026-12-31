"""Home Court: its About section and the figures quoted there."""
import json
import re
from math import comb, erfc, hypot
from pathlib import Path

import pytest

import build_home_court as bh
import home_court as hc
from calculate_elo import ELO_HCA
from season_config import FIRST_BOX_SEASON, season_label
from simulate_monte_carlo import HCA_PTS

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


@pytest.fixture(scope='module')
def stored():
    """The games of the stored files, for the figures the page's file does not hold."""
    loaded = bh.load(str(DOCS.parent / 'data_cache'))
    if not loaded:
        pytest.skip('the box scores of the season being played are behind its schedule')
    return loaded[0]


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
    assert ROWS[hc.NO_CROWDS]['known'] < 25
    assert (f'{season_label(hc.NO_CROWDS)} is shown all the same, from the fewer than 1 game in 4 that report one'
            in text)


def test_the_seasons_without_a_crowd_figure_are_those_of_the_data():
    unknown = [season_label(s) for s, r in ROWS.items() if r['crowd'] is None and s <= last()]
    assert (f'A season shows "not known" when fewer than half of its crowds are known ({" and ".join(unknown)}).'
            in section())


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


def short(code):
    return {'Cibona Zagreb': 'Cibona'}.get(hc.team_name(code), hc.team_name(code))


def beyond(rows):
    return [r for r in rows if abs(r['v']) > r['e']]


def sides(rows):
    """The clubs of `rows` as About names them with their direction."""
    bigger, smaller = ([short(r['c']) for r in rows if (r['v'] > 0) == up] for up in (True, False))
    return f'{" and ".join(bigger)} with a bigger home edge, {" and ".join(smaller)} with a smaller one'


def at_least(k, n):
    """How often luck alone puts k or more of n clubs beyond their range."""
    return 1 - sum(comb(n, i) * .05 ** i * .95 ** (n - i) for i in range(k))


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
    out = beyond(DATA['clubs'])
    assert (f"there are {len(DATA['clubs'])} such clubs, and {len(out)} are further from the league than their range: "
            f'{sides(out)}.') in text
    assert len(out) == 2 and round(10 * at_least(2, len(DATA['clubs']))) == 4
    assert 'Luck alone gives two or more such clubs about four times in ten.' in text


def test_the_range_is_explained_with_that_of_the_average(stored):
    games = stored[stored['season'] <= last()]
    new = hc._home_edge(hc.new_games(games, DATA['current']))
    v, e = round(new['v'], 1), round(new['e'], 1)
    assert (f'{v:.1f} ±{e:.1f} means that the true figure is very likely between {v - e:.1f} and {v + e:.1f} '
            '(19 times in 20)') in section()


def test_the_clubs_since_the_league_alone(stored):
    text = section()
    to = season(CLUBS.search(text)[2])
    rows = hc.club_edges(stored[(stored['season'] >= FIRST_BOX_SEASON) & (stored['season'] <= to)])
    out = beyond(rows)
    assert (f'Since {season_label(FIRST_BOX_SEASON)} alone, {len(out)} of {len(rows)} clubs are beyond their range: '
            f'{sides(out)}.') in text
    # as far out as these two, luck would put less than one club in five such lists
    for code in ('CIB', 'CSK'):
        r = next(r for r in out if r['c'] == code)
        assert len(rows) * erfc(1.96 * abs(r['v']) / r['e'] / 2 ** .5) < .2, code
    assert (f"Cibona and {hc.team_name('CSK')} are further out than luck usually gives, so some clubs' home edge may "
            'really differ.') in text


def test_the_1990s_speak_against_a_fortress_in_zagreb(stored):
    games = hc._edge_games(hc._league(stored[stored['season'] < FIRST_BOX_SEASON])).reset_index(drop=True)
    value, width = hc.fit(games, {'CIB': games['home'] == 'CIB'})['CIB']
    assert value < 0 and abs(value) <= width
    assert (f"But in the 1990s Cibona's edge was, over {(games['home'] == 'CIB').sum()} home games and within its range, "
            'if anything smaller than the average, so the page names no fortress.') in section()


def test_the_season_without_crowds_settles_nothing():
    closed, around = DATA['spans']['closed'], DATA['spans']['around']
    assert around['win'] - closed['win'] > hypot(closed['win_e'], around['win_e'])
    assert 0 < around['v'] - closed['v'] <= hypot(closed['e'], around['e'])
    said = ('The fall in wins is more than luck explains, the fall in points is not, so that season does not settle '
            'whether crowds matter.')
    assert said in section() and said in DATA['parts']['closed']['text']


def test_a_model_setting_is_not_an_average_margin():
    wp = json.loads((DOCS.parent / 'wp_model_coefs.json').read_text(encoding='utf-8'))
    assert (f"a model's setting is not an average margin: the win probability formula gives the home team "
            f"{wp['home']:.1f} points before the game, the season simulation {HCA_PTS:g} points and the Elo ratings "
            f'{ELO_HCA} extra rating points') in section()


def test_the_older_entry_claims_no_cause():
    assert 'and what is left over.' in ABOUT and 'crowd/travel' not in ABOUT


def test_the_season_being_played_is_said_to_be_where_it_is():
    assert ('The season being played is in the season-by-season chart and table (marked "so far"), in the games '
            "abroad, in this season's crowds and in the largest crowds. The averages, the points breakdown, the crowd "
            'comparison and the clubs use finished seasons only.') in section()


def test_the_short_wording():
    text = section()
    for quoted in ('shows what playing at home is worth since 1991-92, and how many come to watch.',
                   "Clubs meet different opponents.", 'all worked out at once. Rating the clubs first would not work',
                   'Every game counts, playoffs and games abroad too; only the Final Four does not.',
                   'Whether the home edge changes abroad is worked out from the group-stage games only.',
                   'They did so mostly because they could not play at home.'):
        assert quoted in text, quoted
    assert 'whole numbers' not in text and 'One chart shows' not in text


def test_the_rules_are_those_of_the_build():
    text = section()
    for quoted in (f'at least {hc.MIN_KNOWN}% of the crowds are known', f'at least {hc.MIN_HOME_CROWDS} known home crowds',
                   f'at least {hc.MIN_CLUB_GAMES} home games', f'{hc.MIN_SEASON_CROWDS} home games with a known crowd',
                   f'without {season_label(hc.NO_CROWDS)} and {season_label(hc.NO_CROWDS + 1)}',
                   f'Since {season_label(FIRST_BOX_SEASON)} only', f'{ELO_HCA} extra rating points', 'This page changes none'):
        assert quoted in text, quoted


def test_what_the_text_must_not_say():
    text = section()
    assert 'crowds do not matter' not in text and 'luck alone gives' not in text
    assert 'referee' not in text
