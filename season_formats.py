"""How each season's competition was played, where it differs from today's (pure functions). Seasons are start years.

`coach_pages` (stages), `series_history` (series), `seasons` (season pages) and `clubs` read it instead of assuming one
format.
"""
SERIES_FINAL = 2000         # the one season with a final series and no Final Four
SPLIT_EUROPE = 2000         # some of Europe's best clubs played in a rival competition, the SuproLeague
# its playoff games all have phase PO; the round number tells the stage
FINAL_SERIES_ROUNDS = {'r16': range(11, 14), 'qf': range(14, 17), 'sf': range(17, 22), 'final': range(22, 27)}
FINAL_SERIES_WINS = {'r16': 2, 'qf': 2, 'sf': 3, 'final': 3}
NO_QUARTERFINALS = (2001, 2002, 2003)       # the Top 16 group winners went to the Final Four
NO_THIRD_PLACE = (2000, 2001)
LAST_SURE_THIRD_PLACE = 2006     # later it was not always played (2025-26 had none)
FIRST_TOP16 = 2001
LAST_TOP16 = 2015           # the last season with a second group stage


def playoff_round(season, phase, rnd):
    """'r16', 'qf', 'sf', 'final' or None. The Final Four is not told by round (`coach_pages.final_game`)."""
    if phase != 'PO':
        return None
    if season != SERIES_FINAL:
        return 'qf'
    return next((k for k, rounds in FINAL_SERIES_ROUNDS.items() if rnd in rounds), None)


def wins_needed(season, round):
    """Wins that decide a series of this round; None where the games themselves tell."""
    return FINAL_SERIES_WINS.get(round) if season == SERIES_FINAL else None


def has_quarterfinals(season):
    return season not in NO_QUARTERFINALS


def has_third_place(season):
    """False where the format had no such game. It was also not played in every other season."""
    return season not in NO_THIRD_PLACE


def third_place_required(season):
    """A finished season must have the game."""
    return has_third_place(season) and season <= LAST_SURE_THIRD_PLACE


def has_final_four(season):
    return season != SERIES_FINAL


def has_top16(season):
    return FIRST_TOP16 <= season <= LAST_TOP16
