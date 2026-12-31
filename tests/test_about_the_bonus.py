"""The Bonus: its About section and the figures quoted there."""
import json
from pathlib import Path

import pytest

import team_fouls as tf
from season_config import season_label
from tests.test_about_home_court import section

DOCS = Path(__file__).resolve().parent.parent / 'docs'
ABOUT = (DOCS / 'about.html').read_text(encoding='utf-8')
DATA = DOCS / 'data' / 'team_fouls'
INDEX = json.loads((DATA / 'index.json').read_text(encoding='utf-8'))
# The season About takes as its example of the mark: finished, so its file no longer moves.
EXAMPLE = 2025

# Not in the data files. Checked once by hand on 2026-12-31, over the finished seasons then (2007-08 to 2025-26):
# the step at the limit allowing for both teams' quality, within one game and within a single quarter; the correlation
# of a team-season's balance with its point difference; and of the balances with those without the last two minutes.
HAND = {'quality': '+0.045', 'game': '+0.041', 'quarter': '+0.014 ±0.011', 'margin': '0.41', 'late': '0.99'}


def text():
    return section('the-bonus')


def has(*quoted):
    said = text()
    for q in quoted:
        assert q in said, q


def signed(v, nd=3):
    return f'{"-" if v < 0 else "+"}{abs(v):.{nd}f}'


def step(a):
    s = INDEX['steps'][a]
    assert s['a'] == a
    return f"{signed(s['v'])} ±{s['e']:.3f}"


def test_about_has_the_section_listed_and_linked():
    contents = ABOUT.split('id="about-contents"')[1].split('</nav>')[0]
    assert contents.count('href="#the-bonus"') == 1
    pages = ABOUT.split('id="dashboard-pages"')[1].split('</ul>')[0]
    line = next(li for li in pages.split('<li>') if '<span class="metric-name">The Bonus</span>' in li)
    assert 'href="the-bonus.html"' in line and 'href="#the-bonus"' in line
    assert 'href="the-bonus.html"' in ABOUT.split('id="the-bonus">')[1].split('<p class="about-back">')[0]


def test_the_rule_is_said_in_the_words_of_the_page():
    page = (DOCS / 'the-bonus.js').read_text(encoding='utf-8')
    for words in ('From the fifth on, a foul on a player who is not shooting brings two free throws.',
                  'an offensive rebound keeps it going',
                  'already has four or more fouls in the quarter as the other team’s attack starts'):
        assert words in page, words
        has(words.replace('’', "'"))


def test_the_seasons_are_those_of_the_fixed_figures():
    span = INDEX['span']
    has(f"the finished seasons {season_label(span['from'])} to {season_label(span['to'])}: {span['games']:,} games")


def test_the_free_throws_by_foul():
    share = [f['share'] for f in INDEX['fts']]
    reach = INDEX['reach']
    has(f"{share[tf.LIMIT - 1]:.0f}% of fourth fouls and {share[tf.LIMIT]:.0f}% of fifth fouls",
        f"in {reach['all']:.0f}% of quarters, typically with about {round(reach['left'] / 60)} minutes left")


def test_the_step_and_where_there_is_none():
    limit = INDEX['limit']
    low, high = limit['v'] - limit['e'], limit['v'] + limit['e']
    has(f"{limit['v']:.3f} ±{limit['e']:.3f} points more",
        f'very likely between {low:.3f} and {high:.3f} (19 times in 20)',
        f'From three fouls to four the step is {step(3)}',
        f'From none to one it is {step(0)}, from one to two {step(1)} and from two to three {step(2)}',
        f'From four fouls to five it is {step(4)}')


def test_what_weakens_it():
    has(f"both teams are, the figure is {HAND['quality']}", f"Within one game it is {HAND['game']}",
        f"Within a single quarter it is only {HAND['quarter']}", 'leans low', 'We do not know why.')


def test_the_size_of_the_balance():
    spread, v = INDEX['spread'], INDEX['limit']['v']
    has(f"between {spread['lo']:.1f} and +{spread['hi']:.1f} attacks a game",
        f"about {abs(spread['lo'] * v):.1f} points a game lost and {spread['hi'] * v:.1f} gained",
        f"the order of the teams is nearly the same (correlation {HAND['late']})")


def test_how_far_the_balance_repeats():
    repeat = INDEX['repeat']
    has(f"the correlation is {repeat['half']:.2f}",
        f"the next it is {repeat['next']['r']:.2f} ({repeat['next']['n']:,} pairs",
        f"moderate (correlation {HAND['margin']})", 'proves nothing')


def test_the_coaches():
    carry = INDEX['carry']
    club, same, new = carry['club'], carry['same'], carry['new']
    has(f"at least {tf.MIN_STINT} games", f"at least {tf.MIN_COACH} such games at two or more clubs: "
        f"{len(INDEX['coaches'])} coaches",
        f"with the same coach: {same['r']:.2f} ({same['n']} pairs",
        f"with a new coach: {new['r']:.2f} ({new['n']} pairs",
        f"at another club: {club['r']:.2f}, luck range {club['lo']:.2f} to {club['hi']:.2f} "
        f"({club['pairs']} pairs of clubs, {club['coaches']} coaches)")


def test_the_mark_and_its_example():
    teams = json.loads((DATA / f'{EXAMPLE}.json').read_text(encoding='utf-8'))['teams'].values()
    clear = sum(abs(t['net']) > t['ci'] for t in teams)
    marked = sum(bool(t.get('beyond')) for t in teams)
    assert 0 < marked < clear
    has(f'In {season_label(EXAMPLE)}, {clear} of {len(teams)} teams had a range clear of 0, and {marked} got the mark.',
        f'before a team has played {tf.MIN_MARK} games')


@pytest.mark.parametrize('words', ['costs games', 'undisciplined', 'smart', 'his teams', 'possession'])
def test_words_the_section_never_uses(words):
    assert words not in text().lower()
