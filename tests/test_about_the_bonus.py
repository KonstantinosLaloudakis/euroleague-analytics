"""The Bonus: its About section and the figures quoted there."""
import json
from pathlib import Path

import pytest

import clubs
import team_fouls as tf
from season_config import season_label
from tests.test_about_home_court import section

DOCS = Path(__file__).resolve().parent.parent / 'docs'
ABOUT = (DOCS / 'about.html').read_text(encoding='utf-8')
DATA = DOCS / 'data' / 'team_fouls'
INDEX = json.loads((DATA / 'index.json').read_text(encoding='utf-8'))
# The season About takes as its example of the mark: finished, so its file no longer moves.
EXAMPLE = 2025

# Not in the data files: checked once by hand on 2026-12-31 over the seasons HAND_SEASONS, and left as they are.
HAND_SEASONS = (2007, 2025)
HAND = {'quality': '+0.045 ±0.008', 'game': '+0.041 ±0.009', 'quarter': '+0.014 ±0.011', 'margin': '0.41',
        'late': '0.99'}
"""How: the first three are the step at the limit on the attacks of `limit`, with effects for season, quarter and minute
plus, in turn, both team-seasons; game and defence; game, quarter and defence (ranges by game). `margin` and `late`
correlate team-season balances (quarters 1 to 4) with the point difference, and with the balances without the last 2
minutes of the 4th quarter."""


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
    for words in ('From the fifth on, a foul by the defence on a player who is not shooting brings two free throws.',
                  'an offensive rebound keeps it going',
                  'already has four or more fouls in the quarter as the other team’s attack starts'):
        assert words in page, words
        has(words.replace('’', "'"))


def test_offensive_fouls():
    has('Offensive fouls count towards the four, but bring no free throws.')


def test_the_seasons_are_those_of_the_fixed_figures():
    span = INDEX['span']
    has(f"the finished seasons {season_label(span['from'])} to {season_label(span['to'])}: {span['games']:,} games",
        f"games of {season_label(min(clubs.VOID))} that were later annulled",
        f"worked out once, on the seasons {season_label(HAND_SEASONS[0])} to {season_label(HAND_SEASONS[1])}")


def test_the_free_throws_by_foul():
    share = [f['share'] for f in INDEX['fts']]
    reach = INDEX['reach']
    has(f"Of the personal fouls that are a team's fourth foul of a quarter, {share[tf.LIMIT - 1]:.0f}% bring two or "
        f"more free throws; of those that are its fifth, {share[tf.LIMIT]:.0f}%.",
        f"in {reach['all']:.0f}% of quarters, typically with about {round(reach['left'] / 60)} minutes left")


def test_the_step_and_where_there_is_none():
    limit = INDEX['limit']
    low, high = limit['v'] - limit['e'], limit['v'] + limit['e']
    has(f"{limit['v']:.3f} ±{limit['e']:.3f} points more",
        f'Luck alone could put it anywhere from about {low:.3f} to {high:.3f}. That does not cover the doubts below.',
        f'From three fouls to four the step is {step(3)}',
        f'From none to one it is {step(0)}, from one to two {step(1)} and from two to three {step(2)}',
        f'From four fouls to five it is {step(4)}',
        'We find no step below the limit, where the rule changes nothing, so the limit itself is the likely reason.',
        'the drop from four fouls to five')
    assert all(abs(s['v']) <= s['e'] for s in INDEX['steps'][:tf.LIMIT - 1])
    assert 'very likely' not in text()


def test_what_weakens_it():
    has(f"both teams are, the figure is {HAND['quality']}", f"Within one game, against the same defence, it is {HAND['game']}",
        f"Within a single quarter it is only {HAND['quarter']}", 'leans low', 'We do not know why.',
        'Overtime, so that games compare',
        f'the last {tf.LATE_LEFT // 60} minutes of the 4th quarter',
        f'attacks that start with {tf.SHORT_LEFT} seconds or less left in a quarter',
        'because teams then play and foul in another way')


def test_who_is_fouled():
    t = INDEX['target']
    three, four = t['share'][3], t['share'][4]
    at = t['steps'][tf.LIMIT - 1]
    others = [abs(s[p]['v']) for s in t['steps'] if s is not at for p in ('Guard', 'Center')]
    model = json.loads((DOCS.parent / 'position_model.json').read_text(encoding='utf-8'))
    assert (three['k'], four['k'], at['a']) == (3, 4, 3) and (t['agree'], t['season']) == (model['agree'], model['season'])
    assert model['swapped'] < 1
    has(f"{three['Guard']}% are on guards when it has three fouls in the quarter and {four['Guard']}% when it has four",
        f"Centers go from {three['Center']}% to {four['Center']}%, forwards from {three['Forward']}% to {four['Forward']}%",
        f"from {t['n']:,} fouls",
        f"share falls by {-at['Guard']['v']} ±{at['Guard']['e']} points and the centers' rises by {at['Center']['v']} "
        f"±{at['Center']['e']}", f'No other step is larger than {max(others)}.',
        'Set against who was on court, guards are fouled less and centers more', 'two of the 19 seasons do not show it',
        f'every one of the seasons {season_label(HAND_SEASONS[0])} to {season_label(HAND_SEASONS[1])}, checked once',
        f"On players of {season_label(t['season'])} left out of the fit", f"for {t['agree']:.0f}%", 'We have not tested that.')


def test_the_size_of_the_balance():
    spread, v = INDEX['spread'], INDEX['limit']['v']
    has(f"between {spread['lo']:.1f} and +{spread['hi']:.1f} attacks a game",
        f"about {abs(spread['lo'] * v):.1f} points a game lost and {spread['hi'] * v:.1f} gained",
        f"Without the last {tf.LATE_LEFT // 60} minutes of the 4th quarter the balances hardly change (correlation {HAND['late']})")


def test_how_far_the_balance_repeats():
    repeat = INDEX['repeat']
    meaning = '1 means it repeats exactly and 0 means no link'
    has(meaning, f"the correlation is {repeat['half']:.2f}",
        f"the next it is {repeat['next']['r']:.2f} ({repeat['next']['n']:,} pairs",
        f"moderate (correlation {HAND['margin']})", 'proves nothing')
    said = text()
    assert said.count(meaning) == 1 and said.index(meaning) < said.index(f"(correlation {HAND['margin']})")
    assert said.index(meaning) < said.index(f"(correlation {HAND['late']})")


def test_the_coaches():
    carry = INDEX['carry']
    club, same, new = carry['club'], carry['same'], carry['new']
    has(f"at least {tf.MIN_STINT} games",
        f"for the same club use every coach with {tf.MIN_STINT} or more games at a club in a season",
        f"all {club['coaches']} coaches with {tf.MIN_STINT} or more games in a season at two or more clubs",
        f"the {len(INDEX['coaches'])} with {tf.MIN_COACH} or more such games at two or more clubs",
        f"the {same['r']:.2f} overstates the coach's part",
        f"with the same coach: {same['r']:.2f} ({same['n']} pairs",
        f"with a new coach: {new['r']:.2f} ({new['n']} pairs",
        f"Same coach, another club - {club['r']:.2f}, luck range {club['lo']:.2f} to {club['hi']:.2f} "
        f"({club['pairs']} pairs of clubs")
    assert text().lower().count('another club') == 1


def test_the_mark_and_its_example():
    teams = json.loads((DATA / f'{EXAMPLE}.json').read_text(encoding='utf-8'))['teams'].values()
    clear = sum(abs(t['net']) > t['ci'] for t in teams)
    marked = sum(bool(t.get('beyond')) for t in teams)
    assert 0 < marked < clear
    has('can go to fewer teams than have a range clear of 0',
        f'In {season_label(EXAMPLE)}, {clear} of {len(teams)} teams had a range clear of 0, and {marked} got the mark.',
        f'before a team has played {tf.MIN_MARK} games')


@pytest.mark.parametrize('words', ['costs games', 'undisciplined', 'smart', 'his teams', 'possession'])
def test_words_the_section_never_uses(words):
    assert words not in text().lower()
