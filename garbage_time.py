"""Garbage time: the minutes played after a game is decided.

A game enters garbage time at the first row where the trailing side's win probability is under GT_WP
and it trails by GT_MARGIN or more, with time left; it stays there to the end of the game. The
margin floor keeps close finishes out: every close game's last seconds fall under GT_WP.
"""
import numpy as np

from wp_model_utils import load_coefs, predict_wp_batch

GT_WP = 0.005
GT_MARGIN = 15


def flags(margins, secs_left, wp_fn):
    """Per row, True from the first qualifying row to the end of the game.

    margins: team-A margin after each row; secs_left: seconds left as the model expects;
    wp_fn(margins, secs_left) -> team-A win probability per row."""
    m = np.asarray(margins, dtype=float)
    s = np.asarray(secs_left, dtype=float)
    if m.size == 0:
        return np.zeros(0, dtype=bool)
    wp = np.asarray(wp_fn(m, s), dtype=float)
    trailing = np.minimum(wp, 1.0 - wp)
    qualifies = (trailing < GT_WP) & (np.abs(m) >= GT_MARGIN) & (s > 0)
    return np.logical_or.accumulate(qualifies)


def model_wp():
    """The win-probability formula for team A (home side) with two equal teams: a decided game does not depend on who
    was the favourite. Raises when the coefficients are missing, before anything is written."""
    load_coefs()
    return predict_wp_batch
