"""European champions before 2000-01, where the box scores of this site start.

Source: Wikipedia's "EuroLeague Championship Game", list of title holders (no second independent source could be opened).
Only clubs that also played since 2007-08 are listed. The titles of 2000-01 to 2006-07 are counted from the box scores
(they agree with the `winner` of each season in the league's own API). With FIBA's data (`data_cache/fiba/`) those of
1991-92 to 1999-2000 are counted from the games as well, and the entries for them here are left out.

In 2000-01 two competitions crowned a champion: Virtus Bologna won the EuroLeague, counted from the box scores, and
Maccabi the FIBA SuproLeague, which is listed here and marked.
"""

# team code -> seasons won, by start year
EARLIER_TITLES = {
    'MAD': [1963, 1964, 1966, 1967, 1973, 1977, 1979, 1994],
    'CSK': [1960, 1962, 1968, 1970],
    'PAN': [1995, 1999],
    'TEL': [1976, 1980, 2000],
    'OLY': [1996],
    'MIL': [1965, 1986, 1987],
    'VIR': [1997],
    'CTU': [1981, 1982],
    'CIB': [1984, 1985],
    'JOV': [1993],
    'ZAL': [1998],
    'ROM': [1983],
    'PAR': [1991],
    'LMG': [1992],
}
NOTES = {('TEL', 2000): 'SuproLeague'}


def earlier(code):
    """[{year, note}] of the club's titles not counted from the box scores, oldest first; `year` = the year the title was won."""
    return [{'year': s + 1, 'note': NOTES.get((code, s))} for s in EARLIER_TITLES.get(code, [])]
