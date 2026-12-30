"""Wording shared by the club stories and the season summaries. Their texts carry tokens the page fills in: {t:CODE} a club,
{p:code} a player, {c:code} a coach, {s:2012} a season."""
from season_config import season_label

WORDS = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten']


def since(first_season):
    """'since 1991-92'."""
    return f'since {season_label(first_season)}'


def _s(season):
    return '{s:%d}' % season


def _t(code):
    return '{t:%s}' % code


def _n(n):
    return WORDS[n] if n < len(WORDS) else str(n)


def _nth(n):
    """1 -> '1st', 12 -> '12th'."""
    return f"{n}{'th' if n % 100 in (11, 12, 13) else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _count(n, word):
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def _and(items):
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def _wl(r):
    return f"{r['w']}-{r['l']}"
