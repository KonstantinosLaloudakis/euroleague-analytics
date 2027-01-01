"""Single source of truth for which EuroLeague season the pipeline processes.

Bump CURRENT_SEASON each autumn when the new season tips off, or set the
EUROLEAGUE_SEASON env var for a one-off run against another season.
Seasons are identified by their start year (2026 = 2026-27).
"""
import os

FIRST_SEASON = 2007          # play-by-play and everything built from it
FIRST_BOX_SEASON = 2000      # box scores only before FIRST_SEASON
FIRST_FIBA_SEASON = 1991     # FIBA ran the competition before FIRST_BOX_SEASON
FIRST_EUROCUP_SEASON = 2002  # the second competition (the ULEB Cup at first), fetch_eurocup.py
CURRENT_SEASON = int(os.environ.get('EUROLEAGUE_SEASON', '2026'))

ALL_SEASONS = list(range(FIRST_SEASON, CURRENT_SEASON + 1))
COMPLETED_SEASONS = list(range(FIRST_SEASON, CURRENT_SEASON))
# for the pages switched to the box-score seasons by name; everything else stays with the two lists above
BOX_SEASONS = list(range(FIRST_BOX_SEASON, CURRENT_SEASON + 1))
COMPLETED_BOX_SEASONS = list(range(FIRST_BOX_SEASON, CURRENT_SEASON))
EARLY_SEASONS = list(range(FIRST_BOX_SEASON, FIRST_SEASON))   # fetched once, by hand (--early)
FIBA_SEASONS = list(range(FIRST_FIBA_SEASON, FIRST_BOX_SEASON))     # FIBA's data, fetched once, by hand
EUROCUP_SEASONS = list(range(FIRST_EUROCUP_SEASON, CURRENT_SEASON + 1))


def season_label(season=None):
    """2026 -> '2026-27'"""
    s = CURRENT_SEASON if season is None else season
    return f"{s}-{str(s + 1)[-2:]}"


def season_code(season=None):
    """2026 -> 'E2026' (API season code)"""
    s = CURRENT_SEASON if season is None else season
    return f"E{s}"
