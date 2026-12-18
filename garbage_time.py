"""Garbage time: the minutes played after a game is decided.

A game enters garbage time at the first row where the trailing side's win probability is under GT_WP
and it trails by GT_MARGIN or more, with time left; it stays there to the end of the game. The
margin floor keeps close finishes out: every close game's last seconds fall under GT_WP.
"""
import numpy as np

import wp_model_utils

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
    """The ML win-probability model for team A (home side, Elo difference 0), as Big Moments calls it.

    Raises RuntimeError when the model file is missing: no analytic fallback."""
    if wp_model_utils._load_model() is None:
        raise RuntimeError(f"Garbage time needs the win-probability model ({wp_model_utils.MODEL_PATH}); "
                           "run train_wp_model.py")
    from big_moments import wp_batch   # late: big_moments -> lineup_rebuild -> lineup_utils -> here
    return lambda m, s: wp_batch(m, s, np.zeros(len(m)))
