"""How each season's competition was played, where it differs from today's (pure functions). Seasons are start years.

`coach_pages` (stages), `series_history` (series), `seasons` (season pages) and `clubs` read it instead of assuming one
format.

`comp` picks the competition of `SPLIT_EUROPE`: None = the EuroLeague, 'S' = the SuproLeague (`suproleague.COMP`), whose
playoffs were two rounds of best-of-3 series and a Final Four of single games.

FIBA's seasons (`season_config.FIBA_SEASONS`, before SERIES_FINAL) need no `comp`: best-of-3 series and a Final Four of
single games with a third-place game, and from 1996-97 a round of 16 before the quarterfinals.
"""
from season_config import FIBA_SEASONS, FIRST_BOX_SEASON

SERIES_FINAL = 2000         # the one season with a final series and no Final Four
SPLIT_EUROPE = 2000         # some of Europe's best clubs played in a rival competition, the SuproLeague
# its playoff games all have phase PO; the round number tells the stage
FINAL_SERIES_ROUNDS = {'r16': range(11, 14), 'qf': range(14, 17), 'sf': range(17, 22), 'final': range(22, 27)}
FINAL_SERIES_WINS = {'r16': 2, 'qf': 2, 'sf': 3, 'final': 3}
SUPRO_ROUNDS = {'r16': range(19, 22), 'qf': range(22, 25)}     # of its phase PO; the Final Four has phase FF
SUPRO_WINS = 2
FIBA_ROUND_OF_16 = range(1996, FIRST_BOX_SEASON)      # FIBA's seasons with a round of 16
# their playoff games have phase PO, too; the Final Four has phase FF
FIBA_ROUNDS = {'qf': range(15, 18)}
FIBA_ROUNDS_WITH_16 = {'r16': range(17, 20), 'qf': range(20, 23)}
FIBA_WINS = 2
FIBA_RENAMED = FIBA_ROUND_OF_16[0]      # FIBA's European League was called the EuroLeague from this season on
NO_QUARTERFINALS = (2001, 2002, 2003)       # the Top 16 group winners went to the Final Four
NO_THIRD_PLACE = (2000, 2001)
LAST_SURE_THIRD_PLACE = 2006     # later it was not always played (2025-26 had none)
FIRST_TOP16 = 2001
LAST_TOP16 = 2015           # the last season with a second group stage


def _of(rounds, rnd):
    return next((k for k, found in rounds.items() if rnd in found), None)


def _fiba_rounds(season):
    return FIBA_ROUNDS_WITH_16 if season in FIBA_ROUND_OF_16 else FIBA_ROUNDS


def playoff_round(season, phase, rnd, comp=None):
    """'r16', 'qf', 'sf', 'final' or None. The Final Four is not told by round (`coach_pages.final_game`)."""
    if phase != 'PO':
        return None
    if comp:
        return _of(SUPRO_ROUNDS, rnd)
    if season in FIBA_SEASONS:
        return _of(_fiba_rounds(season), rnd)
    if season != SERIES_FINAL:
        return 'qf'
    return _of(FINAL_SERIES_ROUNDS, rnd)


def wins_needed(season, round, comp=None):
    """Wins that decide a series of this round; None where the games themselves tell."""
    if comp:
        return SUPRO_WINS if round in SUPRO_ROUNDS else None
    if season in FIBA_SEASONS:
        return FIBA_WINS if round in _fiba_rounds(season) else None
    return FINAL_SERIES_WINS.get(round) if season == SERIES_FINAL else None


def has_round_of_16(season, comp=None):
    """A round of 16 played as series, before the quarterfinals."""
    return bool(comp) or season == SERIES_FINAL or season in FIBA_ROUND_OF_16


def has_quarterfinals(season, comp=None):
    return bool(comp) or season not in NO_QUARTERFINALS


def has_third_place(season, comp=None):
    """False where the format had no such game. It was also not played in every other season."""
    return bool(comp) or season not in NO_THIRD_PLACE


def third_place_required(season, comp=None):
    """A finished season must have the game."""
    return has_third_place(season, comp) and season <= LAST_SURE_THIRD_PLACE


def has_final_four(season, comp=None):
    return bool(comp) or season != SERIES_FINAL


def has_top16(season):
    return FIRST_TOP16 <= season <= LAST_TOP16
