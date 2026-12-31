"""Fouls Drawn: its About section and the figures quoted there, all from finished seasons and the fixed figures."""
import json
from pathlib import Path

import pandas as pd
import pytest

import fouls_drawn as fdr
from season_config import FIRST_SEASON, season_label
from tests.test_about_home_court import section

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / 'docs'
ABOUT = (DOCS / 'about.html').read_text(encoding='utf-8')
DATA = DOCS / 'data' / 'fouls_drawn'
INDEX = json.loads((DATA / 'index.json').read_text(encoding='utf-8'))
FIRST, LAST = INDEX['span']['from'], INDEX['span']['to']
# The season About takes as its example of the minimum: finished, so its file no longer moves.
EXAMPLE = 2025


def season_file(season):
    return json.loads((DATA / f'{season}.json').read_text(encoding='utf-8'))


def text():
    return section('fouls-drawn')


def has(*quoted):
    said = text()
    for q in quoted:
        assert q in said, q


def test_about_has_the_section_listed_and_linked():
    contents = ABOUT.split('id="about-contents"')[1].split('</nav>')[0]
    assert contents.count('href="#fouls-drawn"') == 1
    pages = ABOUT.split('id="dashboard-pages"')[1].split('</ul>')[0]
    line = next(li for li in pages.split('<li>') if '<span class="metric-name">Fouls Drawn</span>' in li)
    assert 'href="fouls-drawn.html"' in line and 'href="#fouls-drawn"' in line
    assert 'href="fouls-drawn.html"' in ABOUT.split('id="fouls-drawn">')[1].split('<p class="about-back">')[0]


def test_the_note_of_the_page_is_said_in_its_words():
    page = (DOCS / 'fouls-drawn.js').read_text(encoding='utf-8')
    for words in ('the numbers cannot separate them', 'Expected from role', 'Led to free throws', 'More columns'):
        assert words in page + (DOCS / 'fouls-drawn.html').read_text(encoding='utf-8'), words
        has(words)


def test_the_minimum():
    has(f'{fdr.MIN_PER_GAME} minutes for each game of the club that played most',
        f'at least {fdr.MIN_GAMES} games',
        f"In {season_label(EXAMPLE)} that was {season_file(EXAMPLE)['min']} minutes",
        f'A career needs {fdr.CAREER_MINUTES:,} minutes')


def test_the_luck_range_is_read_with_an_example():
    """The figures as the page shows them (fouls-drawn-core.js, `rates` and `luck`)."""
    p = next(p for p in season_file(EXAMPLE)['players'] if p['n'] == 'HIFI, NADIR')
    q, s = p['fd'] / p['m'], p['s']
    spread = max(0, s[0] - 2 * q * s[1] + q * q * s[2])
    rate = f'{q * 40:.1f}'
    margin = f"{1.96 * (spread * p['g'] / (p['g'] - 1)) ** 0.5 / p['m'] * 40:.1f}"
    has(f'Nadir Hifi\'s {rate} ±{margin} in {season_label(EXAMPLE)} means that the true figure is very likely '
        f'between {float(rate) - float(margin):.1f} and {float(rate) + float(margin):.1f} (19 times in 20)')


def test_the_role():
    fit = INDEX['fit']
    has(f"the finished seasons {season_label(FIRST)} to {season_label(LAST)} ({fit['n']:,} player-seasons)",
        'two-point shots, three-point shots, assists, turnovers and offensive rebounds',
        f"about {round(100 * fit['r2'])}% of the differences between players")


def test_how_it_lasts():
    repeat, top = INDEX['repeat'], INDEX['top']
    meaning = '1 means that one season tells the next exactly, and 0 means no connection'
    has(meaning, f"({repeat['fd']['n']:,} pairs of seasons)",
        f"Assists - {repeat['ast']['r']:.2f}", f"Fouls drawn - {repeat['fd']['r']:.2f}",
        f"Points - {repeat['pts']['r']:.2f}",
        f"Fouls drawn beyond the role - {repeat['diff']['r']:.2f}",
        f"Offensive fouls drawn - {repeat['off']['r']:.2f} (since {season_label(FIRST_SEASON)}, "
        f"{repeat['off']['n']:,} pairs)",
        f"Three-point percentage - {repeat['fg3']['r']:.2f} ({fdr.MIN_FG3A} or more attempts in both seasons, "
        f"{repeat['fg3']['n']:,} pairs)",
        f"after a change of club the figure for fouls drawn is {repeat['moved']['r']:.2f} ({repeat['moved']['n']:,} pairs)",
        'Of the five players fouled most per 40 minutes each season, those listed again the next season had been '
        f"{top['now']:.1f} fouls per 40 minutes above the league and were still {top['next']:.1f} above.",
        f"That was {top['n']} of {top['of']}")
    assert top['above'] == top['n']
    has('every one of them was still above the league')


def test_the_three_kinds():
    kinds = INDEX['kinds']
    has(f"about {round(100 * kinds['ft'])}% of drawn fouls bring the player free throws, "
        f"{round(100 * kinds['off'])}% are offensive fouls by an opponent",
        f"since {season_label(FIRST_SEASON)}",
        f'A career\'s three kinds count only seasons since {season_label(FIRST_SEASON)}, so for a career that began '
        'earlier they need not add up to the figure per 40 minutes.',
        'We have no counts of fouls drawn for the 1990s or the SuproLeague.')


def test_no_split_for_two_games():
    gaps = {s for s in range(FIRST_SEASON, LAST + 1) if any(p['k'] is None for p in season_file(s)['players'])}
    assert gaps == {2012, 2018}
    first, second = (season_label(s) for s in sorted(gaps))
    has(f'One game of {first} and one of {second} have no play-by-play')


def offensive_share(season):
    split = [p['k'] for p in season_file(season)['players'] if p['k'] is not None]
    return 100 * sum(k[1] for k in split) / sum(map(sum, split))


def test_offensive_fouls_rose():
    """Over all players of each season file. The change is where every later season is above every earlier one."""
    share = {s: offensive_share(s) for s in range(FIRST_SEASON, LAST + 1)}
    change = 2017
    before = [v for s, v in share.items() if s < change]
    since = [v for s, v in share.items() if s >= change]
    assert max(before) < min(since)
    has(f'between {min(before):.1f}% and {max(before):.1f}% of all drawn fouls in each season from '
        f'{season_label(FIRST_SEASON)} to {season_label(change - 1)}',
        f'between {min(since):.1f}% and {max(since):.1f}% in each finished season since')


def test_one_foul_in_twenty_is_missing_at_the_start():
    """How it was found: every foul drawn is a foul the other side committed, so the box scores' fouls drawn (`fd`) were
    set against their fouls committed (`pf`), season by season. In 2000-01 and 2001-02 the first are about 95% of the
    second, in the later finished seasons 98.7% to 99.8% (some fouls, like technicals, have nobody who drew them)."""
    ratio = {}
    for s in range(FIRST, LAST + 1):
        pg = pd.read_csv(ROOT / 'data_cache' / f'player_games_{s}.csv', usecols=['minutes', 'fd', 'pf'])
        pg = pg[pg['minutes'] > 0]
        ratio[s] = pg['fd'].sum() / pg['pf'].sum()
    later = [v for s, v in ratio.items() if s > FIRST + 1]
    usual = sum(later) / len(later)
    for s in (FIRST, FIRST + 1):
        assert round(1 / (1 - ratio[s] / usual)) in range(18, 24), (s, ratio[s])
    assert min(later) > 0.98
    has(f'In {season_label(FIRST)} and {season_label(FIRST + 1)} about one drawn foul in twenty is missing, so totals and '
        'figures per 40 minutes are a little low, also in careers that include them. The difference from the role is less '
        'affected, because it is measured against the same season\'s league.')


def differs(p):
    """Whether the difference from the role is larger than the luck range (fouls-drawn-core.js, `luck`)."""
    q, s = p['fd'] / p['m'], p['s']
    spread = max(0, s[0] - 2 * q * s[1] + q * q * s[2])
    return abs(q * 40 - p['exp']) > 1.96 * (spread * p['g'] / (p['g'] - 1)) ** 0.5 / p['m'] * 40


def test_why_there_is_no_mark():
    careers = [p for p in json.loads((DATA / 'career.json').read_text(encoding='utf-8'))['players'] if p['exp'] is not None]
    assert sum(map(differs, careers)) > len(careers) / 2
    listed = [p for s in range(FIRST, LAST + 1) for p in season_file(s)['players'] if p['exp'] is not None]
    assert round(10 * sum(map(differs, listed)) / len(listed)) == 4
    has('for most careers', 'about four in ten listed players of a finished season', 'Beyond chance')


@pytest.mark.parametrize('words', ['flop', 'earns', 'sells', 'protected', 'gets the calls', 'should', 'deserve'])
def test_words_the_section_never_uses(words):
    assert words not in text().lower()
