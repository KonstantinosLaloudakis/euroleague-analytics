"""Where the outputs of a round live.

Every refresh writes its ratings, forecasts and charts tagged with the round
(`adjusted_ratings_R19.json`, `playoff_matrix_R19.png`). They are kept together in
outputs/rounds/, away from the scripts; at the season rollover the folder's files go to
archive/{year}/.
"""
import os

ROUNDS_DIR = os.path.join('outputs', 'rounds')


def round_path(name):
    """Path of a round output, for reading it."""
    return os.path.join(ROUNDS_DIR, name)


def round_out(name):
    """Path of a round output, for writing it: makes the folder when it is missing."""
    os.makedirs(ROUNDS_DIR, exist_ok=True)
    return round_path(name)
